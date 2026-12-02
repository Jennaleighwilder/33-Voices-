from __future__ import annotations

import dataclasses
import hashlib
import re
from collections.abc import Mapping
from typing import Any

from voices_lab.sealing import canonical_json

from .types import ExperimentSpecV2, RunConditionV2, SelectionDecisionV2


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _inventory_record(inventory: Any, slot_id: str, runtime_name: str) -> Mapping[str, Any] | None:
    if isinstance(inventory, Mapping):
        value = inventory.get(slot_id, inventory.get(runtime_name))
        return value if isinstance(value, Mapping) else None
    models = getattr(inventory, "models", None)
    if models is None:
        raise TypeError("inventory must be a mapping or expose a models collection")
    for value in models:
        if isinstance(value, Mapping) and (value.get("slot_id") == slot_id or value.get("runtime_name") == runtime_name):
            return value
    return None


def _validate_inventory(experiment: ExperimentSpecV2, inventory: Any) -> None:
    missing: list[str] = []
    for model in experiment.models:
        record = _inventory_record(inventory, model.slot_id, model.runtime_name)
        if record is None:
            missing.append(model.slot_id)
            continue
        if record.get("verified") is not True:
            raise ValueError(f"unverified model identity: {model.slot_id}")
        comparisons = {
            "slot_id": model.slot_id,
            "family": model.family,
            "tier": model.tier,
            "runtime_name": model.runtime_name,
        }
        for field, wanted in comparisons.items():
            if record.get(field) != wanted:
                raise ValueError(f"model identity mismatch for {model.slot_id}: {field}")
        digest = record.get("model_identity_sha256")
        if not isinstance(digest, str) or SHA256_RE.fullmatch(digest) is None:
            raise ValueError(f"model identity hash is invalid for {model.slot_id}")
    if missing:
        raise ValueError(f"inventory is missing model identities: {missing}")


def enumerate_stage_a(experiment: ExperimentSpecV2, inventory: Any) -> tuple[RunConditionV2, ...]:
    _validate_inventory(experiment, inventory)
    result = tuple(
        RunConditionV2(
            experiment_id=experiment.experiment_id,
            stage="stage_a",
            model_slot_id=model.slot_id,
            sentence_id=sentence_id,
            rule_catalog="voices_v1" if sentence_id == experiment.bridge_sentence_id else "voices_v2",
            prompt_mode=prompt_mode,
            replicate=replicate,
        )
        for model in experiment.models
        for sentence_id in experiment.stage_a_sentence_ids
        for prompt_mode in experiment.stage_a_prompt_modes
        for replicate in range(1, experiment.replicates + 1)
    )
    if len(result) != 72 or len(set(result)) != 72:
        raise ValueError("Evolution 2 Stage A must enumerate exactly 72 unique conditions")
    return result


def enumerate_stage_b(
    experiment: ExperimentSpecV2,
    selections: tuple[SelectionDecisionV2, ...],
) -> tuple[RunConditionV2, ...]:
    by_family: dict[str, SelectionDecisionV2] = {}
    model_by_slot = {model.slot_id: model for model in experiment.models}
    for decision in selections:
        if decision.family in by_family:
            raise ValueError(f"duplicate family selection: {decision.family}")
        if decision.label_recall_min != 0.9 or decision.exact_payload_min != 0.25:
            raise ValueError("selection threshold drift")
        if decision.status not in {"selected", "blocked"}:
            raise ValueError(f"invalid selection status: {decision.status}")
        if decision.status == "selected":
            if decision.selected_slot_id not in model_by_slot:
                raise ValueError(f"unknown selected slot: {decision.selected_slot_id}")
            if model_by_slot[decision.selected_slot_id].family != decision.family:
                raise ValueError("cross-family selected slot")
        by_family[decision.family] = decision
    if tuple(by_family) != ("Llama", "Qwen", "Gemma"):
        raise ValueError("selections must cover Llama, Qwen, and Gemma in order")

    result = tuple(
        RunConditionV2(
            experiment_id=experiment.experiment_id,
            stage="stage_b",
            model_slot_id=decision.selected_slot_id,
            sentence_id=sentence_id,
            rule_catalog="voices_v2",
            prompt_mode=prompt_mode,
            replicate=replicate,
        )
        for decision in selections
        if decision.status == "selected" and decision.selected_slot_id is not None
        for sentence_id in experiment.stage_b_sentence_ids
        for prompt_mode in experiment.stage_b_prompt_modes
        for replicate in range(1, experiment.replicates + 1)
    )
    if len(set(result)) != len(result):
        raise ValueError("Stage B contains duplicate conditions")
    if all(item.status == "selected" for item in selections) and len(result) != 180:
        raise ValueError("complete Evolution 2 Stage B must enumerate 180 semantic conditions")
    return result


def _sha256(value: str, context: str) -> str:
    if SHA256_RE.fullmatch(value) is None:
        raise ValueError(f"{context} must be a lowercase SHA-256")
    return value


def make_run_id_v2(
    condition: RunConditionV2,
    *,
    task_prompt_sha256: str,
    model_identity_sha256: str,
    decoding_settings_sha256: str,
    native_template_sha256: str,
    default_stop_sha256: str,
) -> str:
    payload = {
        "condition": dataclasses.asdict(condition),
        "task_prompt_sha256": _sha256(task_prompt_sha256, "task_prompt_sha256"),
        "model_identity_sha256": _sha256(model_identity_sha256, "model_identity_sha256"),
        "decoding_settings_sha256": _sha256(decoding_settings_sha256, "decoding_settings_sha256"),
        "native_template_sha256": _sha256(native_template_sha256, "native_template_sha256"),
        "default_stop_sha256": _sha256(default_stop_sha256, "default_stop_sha256"),
    }
    digest = hashlib.sha256(canonical_json(payload)).hexdigest()
    prefix = re.sub(r"[^A-Za-z0-9._-]+", "-", condition.experiment_id).strip("-")
    return f"{prefix}-{digest}"
