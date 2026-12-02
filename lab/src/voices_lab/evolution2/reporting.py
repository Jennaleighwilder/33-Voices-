from __future__ import annotations

import dataclasses
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from voices_lab.sealing import assert_portable, canonical_json

from .types import ConditionReferenceV2, RunConditionV2, SelectionDecisionV2


STAGE_ORDER = {"stage_a": 0, "stage_b": 1}
FAMILY_ORDER = {"Llama": 0, "Qwen": 1, "Gemma": 2}
TIER_ORDER = {"small": 0, "medium": 1}
SENTENCE_ORDER = {"E1": 0, "T01": 1, "T02": 2, "T03": 3, "T04": 4, "T05": 5}
MODE_ORDER = {
    "copy_control": 0,
    "direct_compute": 1,
    "label_scaffold": 2,
    "one_shot_transfer": 3,
}
TARGET_SENTENCES = ("T01", "T02", "T03", "T04", "T05")


@dataclasses.dataclass(frozen=True, slots=True)
class ConditionSummaryV2:
    stage: str
    model_slot_id: str
    family: str
    tier: str
    sentence_id: str
    rule_catalog: str
    prompt_mode: str
    status: str
    source_kind: str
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


@dataclasses.dataclass(frozen=True, slots=True)
class HypothesisResultV2:
    hypothesis_id: str
    status: str
    details: tuple[dict[str, Any], ...]


def _condition(value: Any) -> RunConditionV2:
    if isinstance(value, RunConditionV2):
        return value
    if not isinstance(value, Mapping):
        raise ValueError("record condition must be a RunConditionV2 or object")
    expected = {
        "experiment_id",
        "stage",
        "model_slot_id",
        "sentence_id",
        "rule_catalog",
        "prompt_mode",
        "replicate",
    }
    if set(value) != expected:
        raise ValueError("record condition has missing or unknown keys")
    return RunConditionV2(**value)


def _cell_key(condition: RunConditionV2) -> tuple[str, str, str, str, str]:
    return (
        condition.stage,
        condition.model_slot_id,
        condition.sentence_id,
        condition.rule_catalog,
        condition.prompt_mode,
    )


def _summary_sort_key(summary: ConditionSummaryV2) -> tuple[int, int, int, int, int, str]:
    return (
        STAGE_ORDER.get(summary.stage, 99),
        FAMILY_ORDER.get(summary.family, 99),
        TIER_ORDER.get(summary.tier, 99),
        SENTENCE_ORDER.get(summary.sentence_id, 99),
        MODE_ORDER.get(summary.prompt_mode, 99),
        summary.model_slot_id,
    )


def _record_sort_key(record: Mapping[str, Any]) -> tuple[int, int, int, int, str]:
    condition = _condition(record.get("condition"))
    return (
        STAGE_ORDER.get(condition.stage, 99),
        SENTENCE_ORDER.get(condition.sentence_id, 99),
        MODE_ORDER.get(condition.prompt_mode, 99),
        condition.replicate,
        str(record.get("run_id", "")),
    )


def _reference_records(
    records: Sequence[Mapping[str, Any]],
    references: Sequence[ConditionReferenceV2],
) -> tuple[dict[str, Any], ...]:
    by_run_id: dict[str, Mapping[str, Any]] = {}
    for record in records:
        run_id = record.get("run_id")
        if not isinstance(run_id, str) or not run_id:
            raise ValueError("run record must contain a nonempty run_id")
        if run_id in by_run_id:
            raise ValueError(f"duplicate run_id: {run_id}")
        by_run_id[run_id] = record

    derived: list[dict[str, Any]] = []
    seen: set[RunConditionV2] = set()
    for reference in references:
        if reference.condition in seen:
            raise ValueError(f"duplicate condition reference: {reference.condition}")
        seen.add(reference.condition)
        if reference.source_stage != "stage_a" or reference.condition.stage != "stage_b":
            raise ValueError("condition reference must bind Stage B to Stage A")
        source = by_run_id.get(reference.source_run_id)
        if source is None:
            raise ValueError(f"reference source run is missing: {reference.source_run_id}")
        source_condition = _condition(source.get("condition"))
        if source_condition.stage != "stage_a" or dataclasses.replace(
            source_condition, stage="stage_b"
        ) != reference.condition:
            raise ValueError("reference semantic condition differs from its source")
        hashes = {
            "receipt_sha256": reference.receipt_sha256,
            "response_sha256": reference.response_sha256,
            "score_sha256": reference.score_sha256,
        }
        if any(source.get(field) != value for field, value in hashes.items()):
            raise ValueError("reference source hashes differ from the verified run")
        value = dict(source)
        value.update(hashes)
        value["condition"] = reference.condition
        value["_source_kind"] = "referenced"
        derived.append(value)
    return tuple(derived)


def _blocked_summary(
    group: Sequence[Mapping[str, Any]],
    reasons: Sequence[str],
) -> ConditionSummaryV2:
    ordered = tuple(sorted(group, key=_record_sort_key))
    first = ordered[0]
    condition = _condition(first["condition"])
    model = first.get("model")
    if not isinstance(model, Mapping):
        raise ValueError("run record must contain model identity")
    return ConditionSummaryV2(
        stage=condition.stage,
        model_slot_id=condition.model_slot_id,
        family=str(model.get("family", "")),
        tier=str(model.get("tier", "")),
        sentence_id=condition.sentence_id,
        rule_catalog=condition.rule_catalog,
        prompt_mode=condition.prompt_mode,
        status="blocked",
        source_kind=str(first.get("_source_kind", "executed")),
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


def _same(group: Sequence[Mapping[str, Any]], getter) -> bool:
    return len({canonical_json(getter(item)) for item in group}) == 1


def summarize_conditions_v2(
    records: Sequence[Mapping[str, Any]],
    references: Sequence[ConditionReferenceV2],
) -> tuple[ConditionSummaryV2, ...]:
    expanded = [dict(record, _source_kind="executed") for record in records]
    expanded.extend(_reference_records(records, references))
    groups: dict[tuple[str, str, str, str, str], list[Mapping[str, Any]]] = defaultdict(list)
    for record in expanded:
        condition = _condition(record.get("condition"))
        if condition.experiment_id != "evolution_2":
            raise ValueError("reporting accepts only Evolution 2 conditions")
        groups[_cell_key(condition)].append(record)

    summaries: list[ConditionSummaryV2] = []
    for group in groups.values():
        ordered = tuple(sorted(group, key=_record_sort_key))
        first = ordered[0]
        condition = _condition(first["condition"])
        model = first.get("model")
        if not isinstance(model, Mapping):
            raise ValueError("run record must contain model identity")
        expected_model = (
            str(model.get("slot_id", "")),
            str(model.get("family", "")),
            str(model.get("tier", "")),
        )
        if expected_model[0] != condition.model_slot_id or not all(expected_model):
            raise ValueError("run model identity does not match its condition")

        reasons: list[str] = []
        replicates = tuple(_condition(item["condition"]).replicate for item in ordered)
        if replicates != (1, 2, 3):
            reasons.append("replicates must be exactly 1, 2, and 3")
        if any(item.get("verified") is not True for item in ordered):
            reasons.append("one or more run receipts are unverified")
        if any(item.get("status", "completed") != "completed" for item in ordered):
            reasons.append("one or more runs are blocked")
        if any(
            (
                str(item.get("model", {}).get("slot_id", "")),
                str(item.get("model", {}).get("family", "")),
                str(item.get("model", {}).get("tier", "")),
            )
            != expected_model
            for item in ordered
            if isinstance(item.get("model"), Mapping)
        ):
            reasons.append("model identity differs across repeats")
        source_kinds = {str(item.get("_source_kind", "executed")) for item in ordered}
        if len(source_kinds) != 1:
            reasons.append("executed and referenced records overlap")
        if reasons:
            summaries.append(_blocked_summary(ordered, reasons))
            continue

        identity_fields = (
            "engine_version",
            "execution_fingerprint",
            "model_digest",
            "prompt_sha256",
        )
        if all(isinstance(item.get("runtime"), Mapping) for item in ordered):
            for field in identity_fields:
                if not _same(ordered, lambda item, field=field: item["runtime"].get(field)):
                    reasons.append(f"runtime {field} differs across repeats")
            if not _same(ordered, lambda item: item.get("request")):
                reasons.append("request settings differ across repeats")
        if reasons:
            summaries.append(_blocked_summary(ordered, reasons))
            continue

        output_hashes = tuple(str(item.get("response_sha256", "")) for item in ordered)
        score_hashes = tuple(str(item.get("score_sha256", "")) for item in ordered)
        if len(set(output_hashes)) != 1:
            unstable = dataclasses.replace(
                _blocked_summary(ordered, ("repeat output hashes differ",)),
                status="unstable",
            )
            summaries.append(unstable)
            continue
        outcome_fields = ("done_reason", "prompt_eval_count", "eval_count")
        if all(isinstance(item.get("runtime"), Mapping) for item in ordered):
            for field in outcome_fields:
                if not _same(ordered, lambda item, field=field: item["runtime"].get(field)):
                    reasons.append(f"runtime {field} differs across repeats")
        if reasons:
            summaries.append(_blocked_summary(ordered, reasons))
            continue
        if not _same(ordered, lambda item: item.get("score")) or len(set(score_hashes)) != 1:
            summaries.append(_blocked_summary(ordered, ("score objects differ across repeats",)))
            continue
        score = first.get("score")
        if not isinstance(score, Mapping):
            summaries.append(_blocked_summary(ordered, ("score object is missing",)))
            continue
        try:
            exact_response = bool(score["exact_response"])
            exact_payload_rate = float(score["exact_payload_rate"])
            label_recall_rate = float(score["label_recall_rate"])
            structural = bool(score["structural_compliance"])
            stop = bool(score["stop_compliance"])
            exact_labels_value = score["exact_labels"]
            if not isinstance(exact_labels_value, list) or not all(
                isinstance(item, int) for item in exact_labels_value
            ):
                raise TypeError
        except (KeyError, TypeError, ValueError):
            summaries.append(_blocked_summary(ordered, ("score object is incomplete",)))
            continue
        summaries.append(
            ConditionSummaryV2(
                stage=condition.stage,
                model_slot_id=condition.model_slot_id,
                family=expected_model[1],
                tier=expected_model[2],
                sentence_id=condition.sentence_id,
                rule_catalog=condition.rule_catalog,
                prompt_mode=condition.prompt_mode,
                status="repeatable",
                source_kind=source_kinds.pop(),
                replicates=replicates,
                run_ids=tuple(str(item["run_id"]) for item in ordered),
                output_hashes=output_hashes,
                score_hashes=score_hashes,
                exact_response=exact_response,
                exact_payload_rate=exact_payload_rate,
                label_recall_rate=label_recall_rate,
                structural_compliance=structural,
                stop_compliance=stop,
                exact_labels=tuple(exact_labels_value),
                reasons=(),
            )
        )
    return tuple(sorted(summaries, key=_summary_sort_key))


def _index(
    summaries: Sequence[ConditionSummaryV2],
) -> dict[tuple[str, str, str, str], ConditionSummaryV2]:
    result: dict[tuple[str, str, str, str], ConditionSummaryV2] = {}
    for item in summaries:
        key = (item.stage, item.model_slot_id, item.sentence_id, item.prompt_mode)
        if key in result:
            raise ValueError(f"duplicate condition summary: {key}")
        result[key] = item
    return result


def _direction(values: Sequence[float]) -> str:
    if all(value >= 0 for value in values) and any(value > 0 for value in values):
        return "observed"
    if all(value <= 0 for value in values) and any(value < 0 for value in values):
        return "not observed"
    return "mixed"


def _paired_status(details: Sequence[Any], total: int, values: Sequence[float]) -> str:
    if not details:
        return "[BLOCKED]"
    if len(details) < total:
        return "[PARTIAL]"
    return _direction(values)


def _repeatable(
    index: Mapping[tuple[str, str, str, str], ConditionSummaryV2],
    stage: str,
    slot: str,
    sentence: str,
    mode: str,
) -> ConditionSummaryV2 | None:
    value = index.get((stage, slot, sentence, mode))
    return value if value is not None and value.status == "repeatable" else None


def _validate_selections(
    selections: Sequence[SelectionDecisionV2],
) -> tuple[SelectionDecisionV2, ...]:
    values = tuple(selections)
    if tuple(item.family for item in values) != ("Llama", "Qwen", "Gemma"):
        raise ValueError("selections must cover Llama, Qwen, and Gemma in order")
    if any(item.status not in {"selected", "blocked"} for item in values):
        raise ValueError("selection status must be selected or blocked")
    return values


def adjudicate_hypotheses_v2(
    summaries: Sequence[ConditionSummaryV2],
    selections: Sequence[SelectionDecisionV2],
) -> tuple[HypothesisResultV2, ...]:
    index = _index(summaries)
    decisions = _validate_selections(selections)

    h1_details: list[dict[str, Any]] = []
    h1_values: list[float] = []
    for decision in decisions:
        for tier, slot in (("small", decision.small_slot_id), ("medium", decision.medium_slot_id)):
            for sentence in ("E1", "T01"):
                copy = _repeatable(index, "stage_a", slot, sentence, "copy_control")
                direct = _repeatable(index, "stage_a", slot, sentence, "direct_compute")
                if copy is None or direct is None:
                    continue
                difference = float(copy.exact_payload_rate) - float(direct.exact_payload_rate)
                h1_values.append(difference)
                h1_details.append(
                    {
                        "family": decision.family,
                        "tier": tier,
                        "model_slot_id": slot,
                        "sentence_id": sentence,
                        "copy_control": copy.exact_payload_rate,
                        "direct_compute": direct.exact_payload_rate,
                        "exact_payload_difference": difference,
                    }
                )

    h2_details: list[dict[str, Any]] = []
    h2_values: list[float] = []
    for decision in decisions:
        small = _repeatable(index, "stage_a", decision.small_slot_id, "T01", "direct_compute")
        medium = _repeatable(index, "stage_a", decision.medium_slot_id, "T01", "direct_compute")
        if small is None or medium is None:
            continue
        payload = float(medium.exact_payload_rate) - float(small.exact_payload_rate)
        structural = int(bool(medium.structural_compliance)) - int(bool(small.structural_compliance))
        h2_values.extend((payload, float(structural)))
        h2_details.append(
            {
                "family": decision.family,
                "small_slot_id": decision.small_slot_id,
                "medium_slot_id": decision.medium_slot_id,
                "exact_payload_difference": payload,
                "structural_difference": structural,
            }
        )

    h3_details: list[dict[str, Any]] = []
    h3_values: list[float] = []
    h4_details: list[dict[str, Any]] = []
    h4_values: list[float] = []
    for decision in decisions:
        if decision.status != "selected" or decision.selected_slot_id is None:
            continue
        slot = decision.selected_slot_id
        for sentence in TARGET_SENTENCES:
            direct = _repeatable(index, "stage_b", slot, sentence, "direct_compute")
            scaffold = _repeatable(index, "stage_b", slot, sentence, "label_scaffold")
            if direct is not None and scaffold is not None:
                recall = float(scaffold.label_recall_rate) - float(direct.label_recall_rate)
                structural = int(bool(scaffold.structural_compliance)) - int(
                    bool(direct.structural_compliance)
                )
                h3_values.extend((recall, float(structural)))
                h3_details.append(
                    {
                        "family": decision.family,
                        "model_slot_id": slot,
                        "sentence_id": sentence,
                        "label_recall_difference": recall,
                        "structural_difference": structural,
                    }
                )
            one_shot = _repeatable(index, "stage_b", slot, sentence, "one_shot_transfer")
            if direct is not None and one_shot is not None:
                payload = float(one_shot.exact_payload_rate) - float(direct.exact_payload_rate)
                h4_values.append(payload)
                h4_details.append(
                    {
                        "family": decision.family,
                        "model_slot_id": slot,
                        "sentence_id": sentence,
                        "exact_payload_difference": payload,
                    }
                )

    h5_details: list[dict[str, Any]] = []
    h5_evaluable = 0
    h5_observed = False
    h5_complete = all(item.status == "selected" for item in decisions)
    for decision in decisions:
        if decision.status != "selected" or decision.selected_slot_id is None:
            h5_complete = False
            continue
        cells = [
            _repeatable(index, "stage_b", decision.selected_slot_id, sentence, "direct_compute")
            for sentence in TARGET_SENTENCES
        ]
        evaluable = [cell for cell in cells if cell is not None]
        h5_evaluable += len(evaluable)
        exact_count = sum(bool(cell.exact_response) for cell in evaluable)
        unavailable = tuple(
            sentence for sentence, cell in zip(TARGET_SENTENCES, cells) if cell is None
        )
        if unavailable:
            h5_complete = False
        if len(evaluable) == 5 and exact_count >= 4:
            h5_observed = True
        h5_details.append(
            {
                "family": decision.family,
                "model_slot_id": decision.selected_slot_id,
                "evaluable_sentence_count": len(evaluable),
                "exact_response_count": exact_count,
                "unavailable_sentence_ids": unavailable,
            }
        )
    if h5_observed:
        h5_status = "observed"
    elif h5_complete:
        h5_status = "not observed"
    elif h5_evaluable:
        h5_status = "[PARTIAL]"
    else:
        h5_status = "[BLOCKED]"

    return (
        HypothesisResultV2("H1", _paired_status(h1_details, 12, h1_values), tuple(h1_details)),
        HypothesisResultV2("H2", _paired_status(h2_details, 3, h2_values), tuple(h2_details)),
        HypothesisResultV2("H3", _paired_status(h3_details, 15, h3_values), tuple(h3_details)),
        HypothesisResultV2("H4", _paired_status(h4_details, 15, h4_values), tuple(h4_details)),
        HypothesisResultV2("H5", h5_status, tuple(h5_details)),
    )


def _portable_record(record: Mapping[str, Any]) -> dict[str, Any]:
    value = dict(record)
    condition = _condition(value.get("condition"))
    value["condition"] = dataclasses.asdict(condition)
    value.pop("_source_kind", None)
    assert_portable(value, "Evolution 2 results")
    return value


def render_results_jsonl_v2(
    records: Sequence[Mapping[str, Any]],
    references: Sequence[ConditionReferenceV2],
) -> bytes:
    values: list[dict[str, Any]] = []
    for record in records:
        record_type = "attempt" if record.get("status") == "blocked" else "run"
        values.append({"record_type": record_type, **_portable_record(record)})
    for reference in references:
        value = {"record_type": "reference", **dataclasses.asdict(reference)}
        assert_portable(value, "Evolution 2 references")
        values.append(value)
    values.sort(
        key=lambda item: (
            STAGE_ORDER.get(str(item["condition"].get("stage", "")), 99),
            str(item["condition"].get("model_slot_id", "")),
            SENTENCE_ORDER.get(str(item["condition"].get("sentence_id", "")), 99),
            MODE_ORDER.get(str(item["condition"].get("prompt_mode", "")), 99),
            int(item["condition"].get("replicate", 0)),
            str(item.get("run_id", item.get("source_run_id", ""))),
        )
    )
    return b"".join(canonical_json(item) for item in values)


def _display(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


def render_report_v2(
    summaries: Sequence[ConditionSummaryV2],
    hypotheses: Sequence[HypothesisResultV2],
    *,
    selections: Sequence[SelectionDecisionV2],
    rules: Sequence[Any] = (),
    model_metadata: Sequence[Mapping[str, Any]] = (),
) -> str:
    executed = sum(len(item.replicates) for item in summaries if item.source_kind == "executed")
    referenced = sum(len(item.replicates) for item in summaries if item.source_kind == "referenced")
    repeatable = sum(item.status == "repeatable" for item in summaries)
    unstable = sum(item.status == "unstable" for item in summaries)
    blocked = sum(item.status == "blocked" for item in summaries)
    lines = [
        "# 33 Voices Laboratory — Evolution 2",
        "",
        "This report describes the preregistered cross-family transfer study from verified bytes.",
        "",
        "## Study status",
        "",
        f"- {executed} executed conditions",
        f"- {referenced} sealed Stage A reference records",
        f"- {len(summaries)} condition cells",
        f"- {repeatable} repeatable",
        f"- {unstable} unstable",
        f"- {blocked} blocked",
        "",
        "## Hypothesis results",
        "",
        "| Hypothesis | Frozen comparison | Status |",
        "|---|---|---|",
    ]
    labels = {
        "H1": "copy gap",
        "H2": "capacity tier",
        "H3": "scaffold",
        "H4": "one-shot transfer",
        "H5": "four-of-five direct computation",
    }
    for result in hypotheses:
        lines.append(f"| {result.hypothesis_id} | {labels[result.hypothesis_id]} | {result.status} |")

    lines.extend(("", "## Condition cells", "", "| Stage | Family | Tier | Sentence | Mode | Source | Status | Exact payload | Label recall | Structural | Exact response |", "|---|---|---|---|---|---|---|---:|---:|---|---|"))
    for item in sorted(summaries, key=_summary_sort_key):
        lines.append(
            f"| {item.stage} | {item.family} | {item.tier} | {item.sentence_id} | "
            f"{item.prompt_mode} | {item.source_kind} | {item.status} | "
            f"{_display(item.exact_payload_rate)} | {_display(item.label_recall_rate)} | "
            f"{_display(item.structural_compliance)} | {_display(item.exact_response)} |"
        )

    lines.extend(("", "## Paired differences", ""))
    for result in hypotheses:
        lines.append(f"### {result.hypothesis_id} — {labels[result.hypothesis_id]}")
        lines.append("")
        if not result.details:
            lines.append("No paired comparison was evaluable.")
        else:
            for detail in result.details:
                lines.append(f"- `{canonical_json(detail).decode().strip()}`")
        lines.append("")

    lines.extend(("## Selection source hashes", ""))
    for decision in selections:
        lines.append(
            f"- {decision.family}: status={decision.status}; selected={_display(decision.selected_slot_id)}; "
            f"runs={','.join(decision.source_run_ids)}; receipts={','.join(decision.source_receipt_sha256)}; "
            f"responses={','.join(decision.source_response_sha256)}; scores={','.join(decision.source_score_sha256)}"
        )

    lines.extend(("", "## Exact accuracy by rule family", ""))
    labels_by_family: dict[str, set[int]] = defaultdict(set)
    for rule in rules:
        family = str(getattr(rule, "family", "unknown"))
        label = int(getattr(rule, "label"))
        labels_by_family[family].add(label)
    repeatable_summaries = [item for item in summaries if item.status == "repeatable"]
    if not labels_by_family:
        lines.append("No rule catalog was supplied.")
    for family, family_labels in sorted(labels_by_family.items()):
        denominator = len(family_labels) * len(repeatable_summaries)
        numerator = sum(
            len(family_labels & set(item.exact_labels)) for item in repeatable_summaries
        )
        rate = numerator / denominator if denominator else 0.0
        lines.append(f"- {family}: {numerator}/{denominator} ({rate:.6f})")

    unstable_cells = [item for item in summaries if item.status == "unstable"]
    if unstable_cells:
        lines.extend(("", "## Unstable replicate outcomes", ""))
        for item in unstable_cells:
            lines.append(
                f"- {item.stage}/{item.model_slot_id}/{item.sentence_id}/{item.prompt_mode}: "
                + ", ".join(item.output_hashes)
            )

    lines.extend(("", "## Model sources and runtime metadata", ""))
    if not model_metadata:
        lines.append("No model metadata was supplied.")
    for item in model_metadata:
        assert_portable(dict(item), "Evolution 2 model metadata")
        lines.append(f"- `{canonical_json(dict(item)).decode().strip()}`")
    return "\n".join(lines).rstrip() + "\n"
