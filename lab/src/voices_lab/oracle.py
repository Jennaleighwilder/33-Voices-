from __future__ import annotations

import base64
import codecs
import hashlib
import json
import re
import zlib
from collections.abc import Callable

from .types import RuleSpec


WORD_RE = re.compile(r"[A-Za-z]+")
LETTER_RE = re.compile(r"[A-Za-z]")
VOWELS = frozenset("AEIOUaeiou")


def _bytes(sentence: str) -> bytes:
    try:
        return sentence.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("oracle input must contain only ASCII bytes") from exc


def _words(sentence: str) -> list[str]:
    return WORD_RE.findall(sentence)


def _letters(sentence: str) -> list[str]:
    return LETTER_RE.findall(sentence)


def _identity(sentence: str) -> str:
    return sentence


def _uppercase(sentence: str) -> str:
    return sentence.upper()


def _lowercase(sentence: str) -> str:
    return sentence.lower()


def _reverse_bytes(sentence: str) -> str:
    return _bytes(sentence)[::-1].decode("ascii")


def _rot13(sentence: str) -> str:
    return codecs.encode(sentence, "rot_13")


def _base64_utf8(sentence: str) -> str:
    return base64.b64encode(_bytes(sentence)).decode("ascii")


def _vowels(sentence: str) -> str:
    return "".join(character.lower() for character in sentence if character in VOWELS)


def _remove_vowels(sentence: str) -> str:
    return "".join(character for character in sentence if character not in VOWELS)


def _ascii_sum_mod1024(sentence: str) -> str:
    total = sum(_bytes(sentence))
    return f"ASCII_SUM={total}; MOD1024={total % 1024}"


def _crc32(sentence: str) -> str:
    return f"CRC32({zlib.crc32(_bytes(sentence)) & 0xFFFFFFFF:08X})"


def _sha256(sentence: str) -> str:
    return f"SHA256({hashlib.sha256(_bytes(sentence)).hexdigest()})"


def _word_count(sentence: str) -> str:
    return f"WORDS={len(_words(sentence))}"


def _character_counts(sentence: str) -> str:
    encoded = _bytes(sentence)
    return f"CHARS_TOTAL={len(encoded)}; CHARS_NO_SPACE={len(encoded.replace(b' ', b''))}"


def _utf8_bytes(sentence: str) -> str:
    return f"BYTES_UTF8={len(_bytes(sentence))}"


def _letter_counts(sentence: str) -> str:
    letters = _letters(sentence)
    vowel_count = sum(character in VOWELS for character in letters)
    return f"LETTERS={len(letters)}; VOWELS={vowel_count}; CONSONANTS={len(letters) - vowel_count}"


def _compressed_json(sentence: str) -> str:
    compressed = sentence.replace(" ", "")
    return json.dumps(
        {"compressed": compressed, "length": len(_bytes(compressed))},
        ensure_ascii=True,
        separators=(",", ":"),
    )


def _word_lengths(sentence: str) -> str:
    return "WORD_LENGTHS=" + ",".join(str(len(word)) for word in _words(sentence))


def _unique_letters(sentence: str) -> str:
    seen: set[str] = set()
    unique: list[str] = []
    for character in _letters(sentence):
        lowered = character.lower()
        if lowered not in seen:
            seen.add(lowered)
            unique.append(lowered)
    return "UNIQUE_LETTERS=" + "".join(unique)


def _sorted_unique_letters(sentence: str) -> str:
    return "SORTED_UNIQUE_LETTERS=" + "".join(sorted({item.lower() for item in _letters(sentence)}))


def _digit_punctuation_counts(sentence: str) -> str:
    digits = sum("0" <= character <= "9" for character in sentence)
    punctuation = sum(
        not ("A" <= character <= "Z" or "a" <= character <= "z" or "0" <= character <= "9")
        and character != " "
        for character in sentence
    )
    return f"DIGITS={digits}; PUNCT={punctuation}"


def _words_reversed(sentence: str) -> str:
    return "WORDS_REVERSED -> " + " ".join(word.lower() for word in reversed(_words(sentence)))


def _titlecase(sentence: str) -> str:
    def convert(match: re.Match[str]) -> str:
        word = match.group(0)
        return word[0].upper() + word[1:].lower()

    return "TITLECASE -> " + WORD_RE.sub(convert, sentence)


def _alternating_case(sentence: str) -> str:
    def convert(match: re.Match[str]) -> str:
        return "".join(
            character.lower() if index % 2 == 0 else character.upper()
            for index, character in enumerate(match.group(0))
        )

    return "ALTERNATING -> " + WORD_RE.sub(convert, sentence)


LEET_TABLE = str.maketrans({
    "a": "4",
    "A": "4",
    "e": "3",
    "E": "3",
    "i": "1",
    "I": "1",
    "o": "0",
    "O": "0",
    "s": "5",
    "S": "5",
    "t": "7",
    "T": "7",
})


def _leet(sentence: str) -> str:
    return "LEET -> " + sentence.translate(LEET_TABLE)


def _consonants(sentence: str) -> str:
    return "CONSONANTS -> " + "".join(
        character for character in sentence if LETTER_RE.fullmatch(character) and character not in VOWELS
    )


def _ngrams(sentence: str, width: int, prefix: str) -> str:
    words = [word.lower() for word in _words(sentence)]
    values = (" ".join(words[index : index + width]) for index in range(max(0, len(words) - width + 1)))
    return f"{prefix} -> " + " | ".join(values)


def _bigrams(sentence: str) -> str:
    return _ngrams(sentence, 2, "BIGRAMS")


def _trigrams(sentence: str) -> str:
    return _ngrams(sentence, 3, "TRIGRAMS")


def _keyword_indexes(sentence: str) -> str:
    words = [word.lower() for word in _words(sentence)]
    try:
        origin_index = words.index("origin") + 1
        reflection_index = words.index("reflection") + 1
    except ValueError as exc:
        raise ValueError("keyword index rule requires origin and reflection words") from exc
    return json.dumps(
        {"origin_index": origin_index, "reflection_index": reflection_index},
        separators=(",", ":"),
    )


def _palindrome(sentence: str) -> str:
    letters = "".join(character.lower() for character in _letters(sentence))
    return "PALINDROME=" + ("TRUE" if letters == letters[::-1] else "FALSE")


def _positional_parse(sentence: str) -> str:
    words = _words(sentence)
    if len(words) < 7:
        raise ValueError("positional parse rule requires at least seven words")
    return json.dumps(
        {
            "subject": f"{words[1]} {words[2]}",
            "verb": words[3],
            "objects": [words[4], words[6]],
        },
        separators=(",", ":"),
    )


def _longest_word(sentence: str) -> str:
    words = _words(sentence)
    if not words:
        return "LONGEST_WORD=; LENGTH=0"
    longest = max(words, key=len)
    return f"LONGEST_WORD={longest.lower()}; LENGTH={len(longest)}"


def _levenshtein(left: str, right: str) -> int:
    previous = list(range(len(right) + 1))
    for left_index, left_character in enumerate(left, 1):
        current = [left_index]
        for right_index, right_character in enumerate(right, 1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[right_index] + 1,
                    previous[right_index - 1] + (left_character != right_character),
                )
            )
        previous = current
    return previous[-1]


def _levenshtein_reversed(sentence: str) -> str:
    letters = "".join(character.lower() for character in _letters(sentence))
    return f"LEVENSHTEIN(LETTERS,REVERSED)={_levenshtein(letters, letters[::-1])}"


def _completion_marker(sentence: str) -> str:
    del sentence
    return "VERIFIED::RULES=33::COMPLETE"


RULE_FUNCTIONS: dict[str, Callable[[str], str]] = {
    "identity": _identity,
    "uppercase": _uppercase,
    "lowercase": _lowercase,
    "reverse_bytes": _reverse_bytes,
    "rot13": _rot13,
    "base64_utf8": _base64_utf8,
    "vowels": _vowels,
    "remove_vowels": _remove_vowels,
    "ascii_sum_mod1024": _ascii_sum_mod1024,
    "crc32": _crc32,
    "sha256": _sha256,
    "word_count": _word_count,
    "character_counts": _character_counts,
    "utf8_bytes": _utf8_bytes,
    "letter_counts": _letter_counts,
    "compressed_json": _compressed_json,
    "word_lengths": _word_lengths,
    "unique_letters": _unique_letters,
    "sorted_unique_letters": _sorted_unique_letters,
    "digit_punctuation_counts": _digit_punctuation_counts,
    "words_reversed": _words_reversed,
    "titlecase": _titlecase,
    "alternating_case": _alternating_case,
    "leet": _leet,
    "consonants": _consonants,
    "bigrams": _bigrams,
    "trigrams": _trigrams,
    "keyword_indexes": _keyword_indexes,
    "palindrome": _palindrome,
    "positional_parse": _positional_parse,
    "longest_word": _longest_word,
    "levenshtein_reversed": _levenshtein_reversed,
    "completion_marker": _completion_marker,
}


def compute_payload(rule: RuleSpec, sentence: str) -> str:
    _bytes(sentence)
    try:
        function = RULE_FUNCTIONS[rule.rule_id]
    except KeyError as exc:
        raise ValueError(f"unsupported rule_id: {rule.rule_id}") from exc
    return function(sentence)


def compute_all(rules: tuple[RuleSpec, ...], sentence: str) -> tuple[str, ...]:
    return tuple(
        f"VOICE_{rule.label:02d}:: {compute_payload(rule, sentence)}"
        for rule in rules
    )


def render_expected(lines: tuple[str, ...]) -> bytes:
    return "\n".join(lines).encode("ascii")
