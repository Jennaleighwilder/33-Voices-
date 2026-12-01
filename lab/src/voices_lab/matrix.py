from __future__ import annotations

import dataclasses
import hashlib
import re
from collections.abc import Mapping
from typing import Any

from .sealing import canonical_json
from .types import DecodingSpec, ExperimentSpec, RunCondition


def _inventory_names(inventory: Any) -> set[str]:
    if isinstance(inventory, Mapping):
        return {str(name) for name in inventory}
    models = getattr(inventory, "models", None)
    if models is None:
        raise TypeError("inventory must be a mapping or expose a models collection")
    names: set[str] = set()
    for model in models:
        if isinstance(model, Mapping):
            name = model.get("runtime_name") or model.get("name") or model.get("model")
        else:
            name = (
                getattr(model, "runtime_name", None)
                or getattr(model, "name", None)
                or getattr(model, "model", None)
            )
        if name:
            names.add(str(name).removesuffix(":latest"))
    return names


def enumerate_conditions(experiment: ExperimentSpec, inventory: Any) -> tuple[RunCondition, ...]:
    names = _inventory_names(inventory)
    expected = {model.runtime_name for model in experiment.models}
    missing = sorted(expected - names)
    if missing:
        raise ValueError(f"inventory is missing model identities: {missing}")
    conditions: list[RunCondition] = []
    for model in experiment.models:
        for task_mode in experiment.task_modes:
            for envelope in experiment.envelopes:
                for replicate in range(1, experiment.replicates + 1):
                    conditions.append(
                        RunCondition(
                            experiment_id=experiment.experiment_id,
                            model_slot_id=model.slot_id,
                            task_mode=task_mode,
                            envelope=envelope,
                            replicate=replicate,
                        )
                    )
    if len(conditions) != 72 or len(set(conditions)) != 72:
        raise ValueError("Evolution 1 must enumerate exactly 72 unique run conditions")
    return tuple(conditions)


def _optional_sha256(value: str, context: str) -> str:
    if value and not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"{context} must be empty or a lowercase SHA-256")
    return value


def make_run_id(
    condition: RunCondition,
    *,
    prompt_sha256: str = "",
    model_identity_sha256: str = "",
    settings_sha256: str = "",
) -> str:
    payload = {
        "condition": dataclasses.asdict(condition),
        "prompt_sha256": _optional_sha256(prompt_sha256, "prompt_sha256"),
        "model_identity_sha256": _optional_sha256(
            model_identity_sha256, "model_identity_sha256"
        ),
        "settings_sha256": _optional_sha256(settings_sha256, "settings_sha256"),
    }
    digest = hashlib.sha256(canonical_json(payload)).hexdigest()
    prefix = re.sub(r"[^A-Za-z0-9._-]+", "-", condition.experiment_id).strip("-")
    return f"{prefix}-{digest}"


def model_identity_sha256(identity: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(dict(identity))).hexdigest()


def settings_sha256(settings: DecodingSpec) -> str:
    return hashlib.sha256(canonical_json(dataclasses.asdict(settings))).hexdigest()
