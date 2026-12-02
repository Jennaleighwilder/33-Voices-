from __future__ import annotations

import json
import re

from voices_lab.oracle import compute_payload
from voices_lab.types import RuleSpec

from .types import SentenceSpecV2


WORD_RE = re.compile(r"[A-Za-z]+")


def _ascii_words(sentence: str) -> list[str]:
    try:
        sentence.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("oracle input must contain only ASCII bytes") from exc
    return [word.lower() for word in WORD_RE.findall(sentence)]


def _repeated_word_indexes(sentence: str) -> str:
    words = _ascii_words(sentence)
    counts = {word: words.count(word) for word in words}
    repeated = tuple(dict.fromkeys(word for word in words if counts[word] > 1))
    if len(repeated) != 1:
        raise ValueError("repeated word rule requires exactly one repeated word")
    word = repeated[0]
    indexes = [index for index, candidate in enumerate(words, 1) if candidate == word]
    return json.dumps({"word": word, "indexes": indexes}, separators=(",", ":"))


def _generic_positional_parse(sentence: str) -> str:
    words = _ascii_words(sentence)
    if len(words) < 6:
        raise ValueError("generic positional parse rule requires at least six words")
    return json.dumps(
        {
            "head": f"{words[0]} {words[1]}",
            "pivot": words[3],
            "tail": [words[5], words[-1]],
        },
        separators=(",", ":"),
    )


V2_RULE_FUNCTIONS = {
    "repeated_word_indexes": _repeated_word_indexes,
    "generic_positional_parse": _generic_positional_parse,
}


def compute_payload_v2(rule: RuleSpec, sentence: str) -> str:
    function = V2_RULE_FUNCTIONS.get(rule.rule_id)
    if function is not None:
        return function(sentence)
    return compute_payload(rule, sentence)


def compute_all_v2(rules: tuple[RuleSpec, ...], sentence: str) -> tuple[str, ...]:
    return tuple(
        f"VOICE_{rule.label:02d}:: {compute_payload_v2(rule, sentence)}"
        for rule in rules
    )


def expected_by_sentence(
    rules: tuple[RuleSpec, ...],
    sentences: tuple[SentenceSpecV2, ...],
) -> dict[str, tuple[str, ...]]:
    return {item.sentence_id: compute_all_v2(rules, item.text) for item in sentences}


def render_expected_v2(lines: tuple[str, ...]) -> bytes:
    return "\n".join(lines).encode("ascii")
