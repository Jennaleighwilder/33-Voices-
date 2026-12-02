from __future__ import annotations

import dataclasses
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from voices_lab.sealing import canonical_json

from .types import (
    ConditionReferenceV2,
    ExperimentSpecV2,
    RunConditionV2,
    SelectionDecisionV2,
)


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _condition(value: Any) -> RunConditionV2:
    if isinstance(value, RunConditionV2):
        return value
    if not isinstance(value, Mapping):
        raise ValueError("record condition must be a RunConditionV2 or object")
    required = {"experiment_id", "stage", "model_slot_id", "sentence_id", "rule_catalog", "prompt_mode", "replicate"}
    if set(value) != required:
        raise ValueError("record condition has missing or unknown keys")
    return RunConditionV2(**value)


def _hash(record: Mapping[str, Any], field: str) -> str:
    value = record.get(field)
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise ValueError(f"{field} must be a lowercase SHA-256")
    return value


def _validate_record(
    experiment: ExperimentSpecV2,
    record: Mapping[str, Any],
    *,
    allowed_modes: set[str],
) -> RunConditionV2:
    condition = _condition(record.get("condition"))
    if condition.experiment_id != experiment.experiment_id or condition.stage != "stage_a":
        raise ValueError("selection records must be Evolution 2 Stage A conditions")
    if condition.prompt_mode not in allowed_modes:
        raise ValueError(f"invalid Stage A prompt mode: {condition.prompt_mode}")
    if record.get("verified") is not True:
        raise ValueError(f"unverified receipt for {record.get('run_id', '<unknown>')}")
    if not isinstance(record.get("run_id"), str) or not record["run_id"]:
        raise ValueError("run_id must be a nonempty string")
    for field in ("receipt_sha256", "response_sha256", "score_sha256"):
        _hash(record, field)
    model = record.get("model")
    if not isinstance(model, Mapping):
        raise ValueError("run record must contain model identity")
    expected_model = next((item for item in experiment.models if item.slot_id == condition.model_slot_id), None)
    if expected_model is None:
        raise ValueError(f"unknown model slot: {condition.model_slot_id}")
    if model.get("slot_id") != expected_model.slot_id or model.get("family") != expected_model.family or model.get("tier") != expected_model.tier:
        raise ValueError("cross-family model substitution")
    return condition


def _cell(records: Sequence[Mapping[str, Any]]) -> tuple[str, tuple[Mapping[str, Any], ...], Mapping[str, Any] | None]:
    ordered = tuple(sorted(records, key=lambda item: _condition(item["condition"]).replicate))
    replicates = tuple(_condition(item["condition"]).replicate for item in ordered)
    if replicates != (1, 2, 3):
        return "unavailable", ordered, None
    responses = {str(item["response_sha256"]) for item in ordered}
    scores = {canonical_json(item.get("score")) for item in ordered}
    score_hashes = {str(item["score_sha256"]) for item in ordered}
    if len(responses) != 1 or len(scores) != 1 or len(score_hashes) != 1:
        return "unstable", ordered, None
    score = ordered[0].get("score")
    if not isinstance(score, Mapping):
        return "unavailable", ordered, None
    try:
        float(score["label_recall_rate"])
        float(score["exact_payload_rate"])
    except (KeyError, TypeError, ValueError):
        return "unavailable", ordered, None
    return "repeatable", ordered, score


def _source_fields(records: Sequence[Mapping[str, Any]]) -> dict[str, tuple[str, ...]]:
    return {
        "source_run_ids": tuple(str(item["run_id"]) for item in records),
        "source_receipt_sha256": tuple(str(item["receipt_sha256"]) for item in records),
        "source_response_sha256": tuple(str(item["response_sha256"]) for item in records),
        "source_score_sha256": tuple(str(item["score_sha256"]) for item in records),
    }


def select_boundaries(
    experiment: ExperimentSpecV2,
    records: Sequence[Mapping[str, Any]],
) -> tuple[SelectionDecisionV2, ...]:
    if experiment.selection_label_recall_min != 0.9 or experiment.selection_exact_payload_min != 0.25:
        raise ValueError("selection threshold drift")
    seen: set[RunConditionV2] = set()
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for record in records:
        condition = _validate_record(experiment, record, allowed_modes=set(experiment.stage_a_prompt_modes))
        if condition in seen:
            raise ValueError(f"duplicate condition: {condition}")
        seen.add(condition)
        if condition.sentence_id == "T01" and condition.rule_catalog == "voices_v2" and condition.prompt_mode == "direct_compute":
            groups[condition.model_slot_id].append(record)

    decisions: list[SelectionDecisionV2] = []
    for family in ("Llama", "Qwen", "Gemma"):
        small = next(item for item in experiment.models if item.family == family and item.tier == "small")
        medium = next(item for item in experiment.models if item.family == family and item.tier == "medium")
        small_status, small_records, small_score = _cell(groups.get(small.slot_id, ()))
        medium_status, medium_records, _medium_score = _cell(groups.get(medium.slot_id, ()))
        selected_slot: str | None = None
        status = "blocked"
        if small_status != "repeatable":
            reason = f"small tier is {small_status}; boundary selection is blocked"
            sources = (*small_records, *medium_records)
        else:
            assert small_score is not None
            passes = (
                float(small_score["label_recall_rate"]) >= experiment.selection_label_recall_min
                and float(small_score["exact_payload_rate"]) >= experiment.selection_exact_payload_min
            )
            if passes:
                status = "selected"
                selected_slot = small.slot_id
                reason = "small tier met frozen thresholds"
                sources = small_records
            elif medium_status == "repeatable":
                status = "selected"
                selected_slot = medium.slot_id
                reason = "small tier failed frozen thresholds and medium tier was repeatable"
                sources = (*small_records, *medium_records)
            else:
                reason = f"small tier failed frozen thresholds and medium tier is {medium_status}"
                sources = (*small_records, *medium_records)
        decisions.append(
            SelectionDecisionV2(
                family=family,
                status=status,
                selected_slot_id=selected_slot,
                small_slot_id=small.slot_id,
                medium_slot_id=medium.slot_id,
                label_recall_min=experiment.selection_label_recall_min,
                exact_payload_min=experiment.selection_exact_payload_min,
                reason=reason,
                **_source_fields(sources),
            )
        )
    return tuple(decisions)


def _source_index(
    stage_b_conditions: Sequence[RunConditionV2],
    source_records: Sequence[Mapping[str, Any]],
) -> dict[RunConditionV2, Mapping[str, Any]]:
    reusable = {
        condition
        for condition in stage_b_conditions
        if condition.stage == "stage_b" and condition.sentence_id == "T01" and condition.prompt_mode in {"copy_control", "direct_compute"}
    }
    if len(reusable) != len([item for item in stage_b_conditions if item.sentence_id == "T01" and item.prompt_mode in {"copy_control", "direct_compute"}]):
        raise ValueError("duplicate reusable Stage B condition")
    by_slot_families: dict[str, set[str]] = defaultdict(set)
    result: dict[RunConditionV2, Mapping[str, Any]] = {}
    for record in source_records:
        source = _condition(record.get("condition"))
        if source.stage != "stage_a" or source.sentence_id != "T01" or source.rule_catalog != "voices_v2" or source.prompt_mode not in {"copy_control", "direct_compute"}:
            continue
        if record.get("verified") is not True:
            raise ValueError("unverified Stage A reference source")
        for field in ("receipt_sha256", "response_sha256", "score_sha256"):
            _hash(record, field)
        model = record.get("model")
        if not isinstance(model, Mapping) or model.get("slot_id") != source.model_slot_id:
            raise ValueError("reference source model identity mismatch")
        by_slot_families[source.model_slot_id].add(str(model.get("family", "")))
        target = dataclasses.replace(source, stage="stage_b")
        if target not in reusable:
            continue
        if target in result:
            raise ValueError(f"duplicate condition reference source: {target}")
        result[target] = record
    if any(len(families) != 1 for families in by_slot_families.values()):
        raise ValueError("cross-family source substitution")
    if set(result) != reusable:
        raise ValueError("Stage A source semantic conditions do not cover every reusable Stage B condition")
    return result


def build_stage_b_references(
    stage_b_conditions: Sequence[RunConditionV2],
    source_records: Sequence[Mapping[str, Any]],
) -> tuple[ConditionReferenceV2, ...]:
    source_index = _source_index(stage_b_conditions, source_records)
    return tuple(
        ConditionReferenceV2(
            condition=condition,
            source_stage="stage_a",
            source_run_id=str(source_index[condition]["run_id"]),
            receipt_sha256=str(source_index[condition]["receipt_sha256"]),
            response_sha256=str(source_index[condition]["response_sha256"]),
            score_sha256=str(source_index[condition]["score_sha256"]),
        )
        for condition in stage_b_conditions
        if condition in source_index
    )


def validate_stage_b_references(
    references: Sequence[ConditionReferenceV2],
    stage_b_conditions: Sequence[RunConditionV2],
    source_records: Sequence[Mapping[str, Any]],
) -> None:
    expected = build_stage_b_references(stage_b_conditions, source_records)
    if tuple(references) != expected:
        raise ValueError("reference source hashes or semantic fields changed")
