from __future__ import annotations

import dataclasses
import importlib
import unittest
from collections import Counter
from pathlib import Path

from voices_lab.evolution2.config import load_experiment_v2
from voices_lab.evolution2.types import SelectionDecisionV2


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = load_experiment_v2(ROOT / "lab" / "experiments" / "evolution_2.json")
INVENTORY = {
    model.slot_id: {
        "slot_id": model.slot_id,
        "family": model.family,
        "tier": model.tier,
        "runtime_name": model.runtime_name,
        "verified": True,
        "model_identity_sha256": f"{index:x}" * 64,
    }
    for index, model in enumerate(EXPERIMENT.models, 1)
}


def selected_decisions() -> tuple[SelectionDecisionV2, ...]:
    return tuple(
        SelectionDecisionV2(
            family=family,
            status="selected",
            selected_slot_id=next(model.slot_id for model in EXPERIMENT.models if model.family == family and model.tier == "small"),
            small_slot_id=next(model.slot_id for model in EXPERIMENT.models if model.family == family and model.tier == "small"),
            medium_slot_id=next(model.slot_id for model in EXPERIMENT.models if model.family == family and model.tier == "medium"),
            label_recall_min=0.9,
            exact_payload_min=0.25,
            source_run_ids=(),
            source_receipt_sha256=(),
            source_response_sha256=(),
            source_score_sha256=(),
            reason="small tier met frozen thresholds",
        )
        for family in ("Llama", "Qwen", "Gemma")
    )


class EvolutionTwoMatrixTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.evolution2.matrix")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.evolution2.matrix is missing: {exc}")

    def test_stage_a_enumerates_72_unique_deterministic_conditions(self) -> None:
        matrix = self.api()
        first = matrix.enumerate_stage_a(EXPERIMENT, INVENTORY)
        second = matrix.enumerate_stage_a(EXPERIMENT, dict(reversed(tuple(INVENTORY.items()))))

        self.assertEqual(first, second)
        self.assertEqual(72, len(first))
        self.assertEqual(72, len(set(first)))
        self.assertEqual({"stage_a"}, {item.stage for item in first})
        self.assertEqual(24, len(Counter((item.model_slot_id, item.sentence_id, item.prompt_mode) for item in first)))
        self.assertEqual({"voices_v1"}, {item.rule_catalog for item in first if item.sentence_id == "E1"})
        self.assertEqual({"voices_v2"}, {item.rule_catalog for item in first if item.sentence_id == "T01"})
        self.assertEqual(("llama-3.2-1b-instruct-q8_0", "E1", "copy_control", 1), (first[0].model_slot_id, first[0].sentence_id, first[0].prompt_mode, first[0].replicate))
        self.assertEqual(("gemma-3-4b-it-q8_0", "T01", "direct_compute", 3), (first[-1].model_slot_id, first[-1].sentence_id, first[-1].prompt_mode, first[-1].replicate))

    def test_stage_b_has_180_semantic_conditions_18_reused_and_162_new(self) -> None:
        matrix = self.api()
        stage_a = matrix.enumerate_stage_a(EXPERIMENT, INVENTORY)
        stage_b = matrix.enumerate_stage_b(EXPERIMENT, selected_decisions())
        reusable = tuple(item for item in stage_b if item.sentence_id == "T01" and item.prompt_mode in {"copy_control", "direct_compute"})
        new = tuple(item for item in stage_b if item not in reusable)

        self.assertEqual(180, len(stage_b))
        self.assertEqual(180, len(set(stage_b)))
        self.assertEqual(18, len(reusable))
        self.assertEqual(162, len(new))
        self.assertEqual(234, len(stage_a) + len(new))
        self.assertEqual({"stage_b"}, {item.stage for item in stage_b})

    def test_v2_run_id_binds_condition_and_all_identity_hashes(self) -> None:
        matrix = self.api()
        condition = matrix.enumerate_stage_a(EXPERIMENT, INVENTORY)[0]
        values = {
            "task_prompt_sha256": "1" * 64,
            "model_identity_sha256": "2" * 64,
            "decoding_settings_sha256": "3" * 64,
            "native_template_sha256": "4" * 64,
            "default_stop_sha256": "5" * 64,
        }
        baseline = matrix.make_run_id_v2(condition, **values)

        self.assertTrue(baseline.startswith("evolution_2-"))
        for key in values:
            changed = dict(values)
            changed[key] = "a" * 64
            self.assertNotEqual(baseline, matrix.make_run_id_v2(condition, **changed), key)
        self.assertNotEqual(baseline, matrix.make_run_id_v2(dataclasses.replace(condition, replicate=2), **values))

    def test_enumeration_rejects_missing_or_unverified_inventory(self) -> None:
        matrix = self.api()
        missing = dict(INVENTORY)
        missing.pop(EXPERIMENT.models[0].slot_id)
        with self.assertRaisesRegex(ValueError, "missing model identities"):
            matrix.enumerate_stage_a(EXPERIMENT, missing)

        unverified = {key: dict(value) for key, value in INVENTORY.items()}
        unverified[EXPERIMENT.models[0].slot_id]["verified"] = False
        with self.assertRaisesRegex(ValueError, "unverified model identity"):
            matrix.enumerate_stage_a(EXPERIMENT, unverified)


if __name__ == "__main__":
    unittest.main()
