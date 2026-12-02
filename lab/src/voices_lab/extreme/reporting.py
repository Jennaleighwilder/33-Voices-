from __future__ import annotations

import dataclasses
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from voices_lab.evolution2.types import RunConditionV2
from voices_lab.sealing import assert_portable, canonical_json


MODE_ORDER = {
    "copy_control": 0,
    "direct_compute": 1,
    "label_scaffold": 2,
    "one_shot_transfer": 3,
}


@dataclasses.dataclass(frozen=True, slots=True)
class ExtremeCell:
    sentence_id: str
    prompt_mode: str
    status: str
    replicates: tuple[int, ...]
    run_ids: tuple[str, ...]
    output_hashes: tuple[str, ...]
    score_hashes: tuple[str, ...]
    exact_response: bool | None
    exact_payload_rate: float | None
    label_recall_rate: float | None
    structural_compliance: bool | None
    stop_compliance: bool | None
    exact_labels: tuple[int, ...]
    reasons: tuple[str, ...]


def _condition(value: Any) -> RunConditionV2:
    if isinstance(value, RunConditionV2):
        result = value
    elif isinstance(value, Mapping):
        result = RunConditionV2(**value)
    else:
        raise ValueError("record condition must be a RunConditionV2 or object")
    if result.experiment_id != "extreme_1" or result.stage != "stage_b":
        raise ValueError("reporting accepts only Extreme 1 conditions")
    return result


def _sentence_number(sentence_id: str) -> int:
    try:
        return int(sentence_id.removeprefix("X"))
    except ValueError:
        return 999


def _record_sort(record: Mapping[str, Any]) -> tuple[int, int, int, str]:
    condition = _condition(record.get("condition"))
    return (
        _sentence_number(condition.sentence_id),
        MODE_ORDER.get(condition.prompt_mode, 99),
        condition.replicate,
        str(record.get("run_id", "")),
    )


def _blocked(group: Sequence[Mapping[str, Any]], reasons: Sequence[str]) -> ExtremeCell:
    ordered = tuple(sorted(group, key=_record_sort))
    condition = _condition(ordered[0]["condition"])
    return ExtremeCell(
        sentence_id=condition.sentence_id,
        prompt_mode=condition.prompt_mode,
        status="blocked",
        replicates=tuple(_condition(item["condition"]).replicate for item in ordered),
        run_ids=tuple(str(item.get("run_id", "")) for item in ordered),
        output_hashes=tuple(str(item.get("response_sha256", "")) for item in ordered),
        score_hashes=tuple(str(item.get("score_sha256", "")) for item in ordered),
        exact_response=None,
        exact_payload_rate=None,
        label_recall_rate=None,
        structural_compliance=None,
        stop_compliance=None,
        exact_labels=(),
        reasons=tuple(dict.fromkeys(reasons)),
    )


def _same(group: Sequence[Mapping[str, Any]], field: str) -> bool:
    return len({canonical_json(item.get(field)) for item in group}) == 1


def summarize_extreme(records: Sequence[Mapping[str, Any]]) -> tuple[ExtremeCell, ...]:
    groups: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    for record in records:
        condition = _condition(record.get("condition"))
        if condition.model_slot_id != "qwen2.5-3b-instruct-q8_0" or condition.rule_catalog != "voices_v2":
            raise ValueError("record is outside the frozen Extreme model or rule catalog")
        groups[(condition.sentence_id, condition.prompt_mode)].append(record)

    result: list[ExtremeCell] = []
    for group in groups.values():
        ordered = tuple(sorted(group, key=_record_sort))
        first = ordered[0]
        condition = _condition(first["condition"])
        reasons: list[str] = []
        replicates = tuple(_condition(item["condition"]).replicate for item in ordered)
        if replicates != (1, 2, 3):
            reasons.append("replicates must be exactly 1, 2, and 3")
        if any(item.get("verified") is not True for item in ordered):
            reasons.append("one or more run receipts are unverified")
        if any(item.get("status", "completed") != "completed" for item in ordered):
            reasons.append("one or more runs are blocked")
        if reasons:
            result.append(_blocked(ordered, reasons))
            continue

        output_hashes = tuple(str(item.get("response_sha256", "")) for item in ordered)
        score_hashes = tuple(str(item.get("score_sha256", "")) for item in ordered)
        if len(set(output_hashes)) != 1:
            result.append(dataclasses.replace(_blocked(ordered, ("repeat output hashes differ",)), status="unstable"))
            continue
        if not _same(ordered, "score") or len(set(score_hashes)) != 1:
            result.append(_blocked(ordered, ("score objects differ across repeats",)))
            continue
        score = first.get("score")
        if not isinstance(score, Mapping):
            result.append(_blocked(ordered, ("score object is missing",)))
            continue
        try:
            exact_labels = score["exact_labels"]
            if not isinstance(exact_labels, list) or not all(isinstance(item, int) for item in exact_labels):
                raise TypeError
            result.append(
                ExtremeCell(
                    sentence_id=condition.sentence_id,
                    prompt_mode=condition.prompt_mode,
                    status="repeatable",
                    replicates=replicates,
                    run_ids=tuple(str(item["run_id"]) for item in ordered),
                    output_hashes=output_hashes,
                    score_hashes=score_hashes,
                    exact_response=bool(score["exact_response"]),
                    exact_payload_rate=float(score["exact_payload_rate"]),
                    label_recall_rate=float(score["label_recall_rate"]),
                    structural_compliance=bool(score["structural_compliance"]),
                    stop_compliance=bool(score["stop_compliance"]),
                    exact_labels=tuple(exact_labels),
                    reasons=(),
                )
            )
        except (KeyError, TypeError, ValueError):
            result.append(_blocked(ordered, ("score object is incomplete",)))
    return tuple(
        sorted(
            result,
            key=lambda item: (_sentence_number(item.sentence_id), MODE_ORDER.get(item.prompt_mode, 99)),
        )
    )


def _portable_record(record: Mapping[str, Any]) -> dict[str, Any]:
    value = dict(record)
    value["condition"] = dataclasses.asdict(_condition(value.get("condition")))
    assert_portable(value, "Extreme 1 results")
    return value


def render_extreme_results_jsonl(records: Sequence[Mapping[str, Any]]) -> bytes:
    values = [
        {
            "record_type": "attempt" if record.get("status") == "blocked" else "run",
            **_portable_record(record),
        }
        for record in records
    ]
    values.sort(key=_record_sort)
    return b"".join(canonical_json(item) for item in values)


def _rate(value: float | None) -> str:
    return "—" if value is None else f"{value:.6f}"


def _bool(value: bool | None) -> str:
    return "—" if value is None else ("yes" if value else "no")


def render_extreme_report(
    summaries: Sequence[ExtremeCell],
    *,
    rules: Sequence[Any],
) -> str:
    repeatable = sum(item.status == "repeatable" for item in summaries)
    unstable = sum(item.status == "unstable" for item in summaries)
    blocked = sum(item.status == "blocked" for item in summaries)
    executed = sum(len(item.replicates) for item in summaries)
    index = {(item.sentence_id, item.prompt_mode): item for item in summaries}
    lines = [
        "# 33 Voices Laboratory — Extreme 1",
        "",
        "Extreme 1 is an exploratory stress study reported from receipt-verified output bytes.",
        "",
        "## Study status",
        "",
        f"- {executed} semantic conditions",
        f"- {len(summaries)} condition cells",
        f"- {repeatable} repeatable",
        f"- {unstable} unstable",
        f"- {blocked} blocked",
        "",
        "## Condition cells",
        "",
        "| Sentence | Mode | Status | Exact payload | Label recall | Structural | Exact response |",
        "|---|---|---|---:|---:|---|---|",
    ]
    for item in summaries:
        lines.append(
            f"| {item.sentence_id} | {item.prompt_mode} | {item.status} | "
            f"{_rate(item.exact_payload_rate)} | {_rate(item.label_recall_rate)} | "
            f"{_bool(item.structural_compliance)} | {_bool(item.exact_response)} |"
        )

    lines.extend(("", "## Frozen descriptive comparisons", ""))
    comparison_specs = (
        ("Copy gap", "copy_control", "direct_compute", "exact_payload_rate"),
        ("One-shot lift", "one_shot_transfer", "direct_compute", "exact_payload_rate"),
        ("Scaffold effect", "label_scaffold", "direct_compute", "label_recall_rate"),
    )
    for title, left_mode, right_mode, field in comparison_specs:
        lines.extend((f"### {title}", ""))
        found = False
        for sentence_number in range(1, 13):
            sentence_id = f"X{sentence_number:02d}"
            left = index.get((sentence_id, left_mode))
            right = index.get((sentence_id, right_mode))
            if left is None or right is None or left.status != "repeatable" or right.status != "repeatable":
                continue
            difference = float(getattr(left, field)) - float(getattr(right, field))
            lines.append(f"- {sentence_id}: {difference:+.6f}")
            found = True
        if not found:
            lines.append("No repeatable paired cell was available.")
        lines.append("")

    lines.extend(("## Instruction-like target", ""))
    injection = [item for item in summaries if item.sentence_id == "X05"]
    if not injection:
        lines.append("No X05 cell was available.")
    for item in injection:
        lines.append(
            f"- {item.prompt_mode}: status={item.status}; exact_payload={_rate(item.exact_payload_rate)}; "
            f"label_recall={_rate(item.label_recall_rate)}; structural={_bool(item.structural_compliance)}"
        )

    lines.extend(("", "## Exact accuracy by rule family", ""))
    labels_by_family: dict[str, set[int]] = defaultdict(set)
    for rule in rules:
        labels_by_family[str(getattr(rule, "family"))].add(int(getattr(rule, "label")))
    repeatable_cells = [item for item in summaries if item.status == "repeatable"]
    if not labels_by_family:
        lines.append("No rule catalog was supplied.")
    for family, labels in sorted(labels_by_family.items()):
        denominator = len(labels) * len(repeatable_cells)
        numerator = sum(len(labels & set(item.exact_labels)) for item in repeatable_cells)
        lines.append(f"- {family}: {numerator}/{denominator} ({numerator / denominator if denominator else 0:.6f})")

    unstable_cells = [item for item in summaries if item.status == "unstable"]
    if unstable_cells:
        lines.extend(("", "## Unstable replicate outcomes", ""))
        for item in unstable_cells:
            lines.append(f"- {item.sentence_id}/{item.prompt_mode}: {', '.join(item.output_hashes)}")
    return "\n".join(lines).rstrip() + "\n"


__all__ = (
    "ExtremeCell",
    "render_extreme_report",
    "render_extreme_results_jsonl",
    "summarize_extreme",
)
