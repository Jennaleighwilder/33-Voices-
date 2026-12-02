from __future__ import annotations

from voices_lab.evolution2.types import RunConditionV2

from .config import ExtremeDesign


def enumerate_extreme(design: ExtremeDesign) -> tuple[RunConditionV2, ...]:
    conditions = tuple(
        RunConditionV2(
            experiment_id=design.experiment_id,
            stage="stage_b",
            model_slot_id=design.model.slot_id,
            sentence_id=sentence_id,
            rule_catalog="voices_v2",
            prompt_mode=prompt_mode,
            replicate=replicate,
        )
        for sentence_id in design.sentence_ids
        for prompt_mode in design.prompt_modes
        for replicate in range(1, design.replicates + 1)
    )
    if len(conditions) != 144 or len(set(conditions)) != 144:
        raise ValueError("Extreme 1 must enumerate exactly 144 unique conditions")
    return conditions


__all__ = ("enumerate_extreme",)
