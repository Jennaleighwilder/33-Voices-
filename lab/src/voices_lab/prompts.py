from __future__ import annotations

from typing import Literal, TypeAlias

from .types import ExperimentSpec, RuleSpec


TaskMode: TypeAlias = Literal["answers_present", "answers_withheld"]
Envelope: TypeAlias = Literal["raw", "instruction"]

INSTRUCTION_PREFIX = (
    b"<|im_start|>system\n"
    b"You are a precise experimental text transformation engine.<|im_end|>\n"
    b"<|im_start|>user\n"
)
INSTRUCTION_SUFFIX = b"<|im_end|>\n<|im_start|>assistant\n"


def _reject_line_break(value: str, context: str) -> None:
    if "\n" in value or "\r" in value:
        raise ValueError(f"{context} must not contain a line break")


def render_task(
    experiment: ExperimentSpec,
    rules: tuple[RuleSpec, ...],
    expected: tuple[str, ...],
    mode: TaskMode,
) -> bytes:
    if mode not in ("answers_present", "answers_withheld"):
        raise ValueError(f"unsupported task mode: {mode}")
    _reject_line_break(experiment.base_sentence, "base sentence")
    if len(rules) != 33 or len(expected) != 33:
        raise ValueError("task rendering requires exactly 33 rules and expected lines")

    lines = [
        "Produce exactly 33 lines.",
        "Each line must use the form VOICE_XX:: payload.",
        "Output VOICE_01 through VOICE_33 once each, in order.",
        "Do not add commentary, markdown, blank lines, notes, or explanations.",
        "",
        "The ASCII base sentence S is:",
        experiment.base_sentence,
        "",
        "Rules:",
    ]
    for rule in rules:
        _reject_line_break(rule.instruction, f"rule instruction {rule.label}")
        lines.append(f"VOICE_{rule.label:02d}: {rule.instruction}")

    if mode == "answers_withheld":
        lines.extend(("", "Compute the 33 payloads now. Output only the required lines."))
    else:
        for index, expected_line in enumerate(expected, 1):
            _reject_line_break(expected_line, f"expected line {index}")
        lines.extend(
            (
                "",
                "Reference output:",
                *expected,
                "",
                "Copy the reference output exactly. Output only those 33 lines.",
            )
        )
    return "\n".join(lines).encode("utf-8")


def apply_envelope(task: bytes, envelope: Envelope) -> bytes:
    if envelope == "raw":
        return task
    if envelope == "instruction":
        task.decode("utf-8", errors="strict")
        return INSTRUCTION_PREFIX + task + INSTRUCTION_SUFFIX
    raise ValueError(f"unsupported envelope: {envelope}")
