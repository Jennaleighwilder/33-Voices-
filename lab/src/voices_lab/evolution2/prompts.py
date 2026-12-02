from __future__ import annotations

from voices_lab.types import RuleSpec

from .types import ExperimentSpecV2, SentenceSpecV2


FORMAT_LINES = (
    "Produce exactly 33 lines.",
    "Each line must use the form VOICE_XX:: payload.",
    "Output VOICE_01 through VOICE_33 once each, in order.",
    "Do not add commentary, markdown, blank lines, notes, or explanations.",
)
EXAMPLE_SEPARATOR = "=== END WORKED EXAMPLE; ANSWER THE FOLLOWING TARGET ONLY ==="


def _reject_line_break(value: str, context: str) -> None:
    if "\n" in value or "\r" in value:
        raise ValueError(f"{context} must not contain a line break")


def _rule_catalog_name(rules: tuple[RuleSpec, ...]) -> str:
    rule_ids = {rule.rule_id for rule in rules}
    if {"repeated_word_indexes", "generic_positional_parse"}.issubset(rule_ids):
        return "voices-lab.rules.v2"
    if {"keyword_indexes", "positional_parse"}.issubset(rule_ids):
        return "voices-lab.rules.v1"
    raise ValueError("rules do not match a supported catalog")


def _rule_lines(rules: tuple[RuleSpec, ...]) -> list[str]:
    if len(rules) != 33 or tuple(rule.label for rule in rules) != tuple(range(1, 34)):
        raise ValueError("task rendering requires rules 1 through 33 in order")
    lines = [f"Rule catalog: {_rule_catalog_name(rules)}", "Rules:"]
    for rule in rules:
        _reject_line_break(rule.instruction, f"rule instruction {rule.label}")
        lines.append(f"VOICE_{rule.label:02d}: {rule.instruction}")
    return lines


def _sentences_by_id(
    experiment: ExperimentSpecV2,
    sentences: tuple[SentenceSpecV2, ...],
) -> dict[str, str]:
    values = {item.sentence_id: item.text for item in sentences}
    values[experiment.bridge_sentence_id] = experiment.bridge_sentence
    return values


def _validate_expected(expected: dict[str, tuple[str, ...]], sentence_id: str) -> tuple[str, ...]:
    try:
        lines = expected[sentence_id]
    except KeyError as exc:
        raise ValueError(f"expected output is missing {sentence_id}") from exc
    if len(lines) != 33:
        raise ValueError(f"expected output for {sentence_id} must contain exactly 33 lines")
    for index, line in enumerate(lines, 1):
        _reject_line_break(line, f"expected line {index}")
        if not line.startswith(f"VOICE_{index:02d}:: "):
            raise ValueError(f"expected output for {sentence_id} has an invalid label at line {index}")
    return lines


def render_task_v2(
    experiment: ExperimentSpecV2,
    rules: tuple[RuleSpec, ...],
    sentences: tuple[SentenceSpecV2, ...],
    sentence_id: str,
    prompt_mode: str,
    expected: dict[str, tuple[str, ...]],
) -> bytes:
    permitted_modes = set(experiment.stage_a_prompt_modes) | set(experiment.stage_b_prompt_modes)
    if prompt_mode not in permitted_modes:
        raise ValueError(f"unsupported prompt_mode: {prompt_mode}")
    sentence_values = _sentences_by_id(experiment, sentences)
    try:
        target_sentence = sentence_values[sentence_id]
    except KeyError as exc:
        raise ValueError(f"unknown sentence_id: {sentence_id}") from exc
    _reject_line_break(target_sentence, "target sentence")

    lines = list(FORMAT_LINES)
    if prompt_mode == "one_shot_transfer":
        if sentence_id in {experiment.bridge_sentence_id, "W01"}:
            raise ValueError("one_shot_transfer requires a scored target sentence")
        worked_lines = _validate_expected(expected, "W01")
        worked_sentence = sentence_values["W01"]
        lines.extend(("", *_rule_lines(rules)))
        lines.extend(
            (
                "",
                "Worked example sentence:",
                f"W01: {worked_sentence}",
                "",
                "Worked example output:",
                *worked_lines,
                "",
                EXAMPLE_SEPARATOR,
                "",
                "Target sentence:",
                f"{sentence_id}: {target_sentence}",
                "",
                "Final instruction:",
                "Compute and output only the target's 33 lines.",
            )
        )
        return "\n".join(lines).encode("utf-8")

    lines.extend(("", "Target sentence:", f"{sentence_id}: {target_sentence}", "", *_rule_lines(rules), ""))
    if prompt_mode == "copy_control":
        target_expected = _validate_expected(expected, sentence_id)
        lines.extend(("Target reference output:", *target_expected))
        final = "Copy the target reference exactly and output only those 33 lines."
    elif prompt_mode == "direct_compute":
        lines.append("No target answers are provided.")
        final = "Compute and output only the target's 33 lines."
    elif prompt_mode == "label_scaffold":
        lines.extend(("Target output scaffold:", *(f"VOICE_{label:02d}::" for label in range(1, 34))))
        final = "Fill the scaffold and output only the target's 33 completed lines."
    else:
        raise ValueError(f"unsupported prompt_mode: {prompt_mode}")
    lines.extend(("", "Final instruction:", final))
    return "\n".join(lines).encode("utf-8")
