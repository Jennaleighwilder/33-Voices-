from __future__ import annotations

import dataclasses
import importlib
import unittest
from pathlib import Path

from voices_lab.evolution2.config import load_experiment_v2
from voices_lab.evolution2.types import RunConditionV2


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = load_experiment_v2(ROOT / "lab" / "experiments" / "evolution_2.json")
MODEL = {model.slot_id: model for model in EXPERIMENT.models}


def condition(slot_id: str, replicate: int, *, prompt_mode: str = "direct_compute", stage: str = "stage_a") -> RunConditionV2:
    return RunConditionV2(
        experiment_id="evolution_2",
        stage=stage,
        model_slot_id=slot_id,
        sentence_id="T01",
        rule_catalog="voices_v2",
        prompt_mode=prompt_mode,
        replicate=replicate,
    )


def records_for(slot_id: str, *, label_recall: float, payload: float, unstable: bool = False, prompt_mode: str = "direct_compute") -> list[dict[str, object]]:
    model = MODEL[slot_id]
    result = []
    for replicate in range(1, 4):
        result.append(
            {
                "condition": condition(slot_id, replicate, prompt_mode=prompt_mode),
                "model": {"slot_id": slot_id, "family": model.family, "tier": model.tier},
                "run_id": f"run-{slot_id}-{prompt_mode}-{replicate}",
                "verified": True,
                "receipt_sha256": f"{replicate:x}" * 64,
                "response_sha256": (f"{replicate:x}" * 64) if unstable else "a" * 64,
                "score_sha256": "b" * 64,
                "score": {
                    "label_recall_rate": label_recall,
                    "exact_payload_rate": payload,
                    "structural_compliance": label_recall == 1.0,
                },
            }
        )
    return result


def all_pass_records() -> list[dict[str, object]]:
    result = []
    for model in EXPERIMENT.models:
        result.extend(records_for(model.slot_id, label_recall=1.0, payload=0.5))
    return result


def replace_family(records: list[dict[str, object]], family: str, replacement: list[dict[str, object]]) -> list[dict[str, object]]:
    family_slots = {model.slot_id for model in EXPERIMENT.models if model.family == family}
    return [record for record in records if record["condition"].model_slot_id not in family_slots] + replacement


class EvolutionTwoSelectionTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.evolution2.selection")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.evolution2.selection is missing: {exc}")

    def decision(self, records: list[dict[str, object]], family: str):
        return next(item for item in self.api().select_boundaries(EXPERIMENT, records) if item.family == family)

    def slots(self, family: str) -> tuple[str, str]:
        return tuple(model.slot_id for model in EXPERIMENT.models if model.family == family)  # type: ignore[return-value]

    def test_frozen_selection_rule_covers_every_boundary_status(self) -> None:
        base = all_pass_records()
        small, medium = self.slots("Llama")

        small_pass_medium_unavailable = replace_family(base, "Llama", records_for(small, label_recall=0.95, payload=0.25))
        decision = self.decision(small_pass_medium_unavailable, "Llama")
        self.assertEqual(("selected", small), (decision.status, decision.selected_slot_id))

        small_fail_medium_pass = replace_family(
            base,
            "Llama",
            records_for(small, label_recall=0.89, payload=0.5) + records_for(medium, label_recall=1.0, payload=0.5),
        )
        decision = self.decision(small_fail_medium_pass, "Llama")
        self.assertEqual(("selected", medium), (decision.status, decision.selected_slot_id))

        unavailable_small = replace_family(base, "Llama", records_for(medium, label_recall=1.0, payload=0.5))
        self.assertEqual(("blocked", None), (self.decision(unavailable_small, "Llama").status, self.decision(unavailable_small, "Llama").selected_slot_id))

        unstable_small = replace_family(
            base,
            "Llama",
            records_for(small, label_recall=1.0, payload=0.5, unstable=True) + records_for(medium, label_recall=1.0, payload=0.5),
        )
        self.assertEqual("blocked", self.decision(unstable_small, "Llama").status)

        unavailable_medium = replace_family(base, "Llama", records_for(small, label_recall=0.89, payload=0.5))
        self.assertEqual("blocked", self.decision(unavailable_medium, "Llama").status)

    def test_selection_rejects_duplicates_unverified_records_wrong_modes_and_threshold_drift(self) -> None:
        selection = self.api()
        records = all_pass_records()
        with self.assertRaisesRegex(ValueError, "duplicate condition"):
            selection.select_boundaries(EXPERIMENT, [*records, dict(records[0])])

        unverified = [dict(record) for record in records]
        unverified[0]["verified"] = False
        with self.assertRaisesRegex(ValueError, "unverified"):
            selection.select_boundaries(EXPERIMENT, unverified)

        wrong_mode = all_pass_records()
        wrong_mode[0] = dict(wrong_mode[0], condition=dataclasses.replace(wrong_mode[0]["condition"], prompt_mode="label_scaffold"))
        with self.assertRaisesRegex(ValueError, "prompt mode"):
            selection.select_boundaries(EXPERIMENT, wrong_mode)

        drifted = dataclasses.replace(EXPERIMENT, selection_exact_payload_min=0.3)
        with self.assertRaisesRegex(ValueError, "threshold"):
            selection.select_boundaries(drifted, records)

    def test_references_retain_stage_a_ids_and_all_three_hashes(self) -> None:
        matrix = importlib.import_module("voices_lab.evolution2.matrix")
        selection = self.api()
        decisions = selection.select_boundaries(EXPERIMENT, all_pass_records())
        stage_b = matrix.enumerate_stage_b(EXPERIMENT, decisions)
        source_records: list[dict[str, object]] = []
        for decision in decisions:
            assert decision.selected_slot_id is not None
            source_records.extend(records_for(decision.selected_slot_id, label_recall=1.0, payload=0.5, prompt_mode="copy_control"))
            source_records.extend(records_for(decision.selected_slot_id, label_recall=1.0, payload=0.5, prompt_mode="direct_compute"))

        references = selection.build_stage_b_references(stage_b, source_records)

        self.assertEqual(18, len(references))
        self.assertEqual({record["run_id"] for record in source_records}, {item.source_run_id for item in references})
        self.assertTrue(all(item.source_stage == "stage_a" for item in references))
        self.assertTrue(all(len(item.receipt_sha256) == len(item.response_sha256) == len(item.score_sha256) == 64 for item in references))

    def test_references_accept_the_complete_stage_a_record_superset(self) -> None:
        matrix = importlib.import_module("voices_lab.evolution2.matrix")
        selection = self.api()
        decisions = selection.select_boundaries(EXPERIMENT, all_pass_records())
        stage_b = matrix.enumerate_stage_b(EXPERIMENT, decisions)
        complete_stage_a: list[dict[str, object]] = []
        for model in EXPERIMENT.models:
            for mode in ("copy_control", "direct_compute"):
                complete_stage_a.extend(
                    records_for(model.slot_id, label_recall=1.0, payload=0.5, prompt_mode=mode)
                )
            w01 = records_for(model.slot_id, label_recall=1.0, payload=0.5)
            for record in w01:
                record["condition"] = dataclasses.replace(
                    record["condition"], sentence_id="W01", rule_catalog="voices_v1"
                )
            complete_stage_a.extend(w01)

        references = selection.build_stage_b_references(stage_b, complete_stage_a)

        selected_slots = {
            decision.selected_slot_id for decision in decisions if decision.selected_slot_id is not None
        }
        self.assertEqual(18, len(references))
        self.assertEqual(selected_slots, {item.condition.model_slot_id for item in references})

    def test_reference_validation_rejects_hash_changes_semantic_mismatch_and_cross_family_substitution(self) -> None:
        matrix = importlib.import_module("voices_lab.evolution2.matrix")
        selection = self.api()
        decisions = selection.select_boundaries(EXPERIMENT, all_pass_records())
        stage_b = matrix.enumerate_stage_b(EXPERIMENT, decisions)
        source_records: list[dict[str, object]] = []
        for decision in decisions:
            assert decision.selected_slot_id is not None
            source_records.extend(records_for(decision.selected_slot_id, label_recall=1.0, payload=0.5, prompt_mode="copy_control"))
            source_records.extend(records_for(decision.selected_slot_id, label_recall=1.0, payload=0.5, prompt_mode="direct_compute"))
        references = selection.build_stage_b_references(stage_b, source_records)

        changed_hash = (dataclasses.replace(references[0], response_sha256="f" * 64), *references[1:])
        with self.assertRaisesRegex(ValueError, "source hashes"):
            selection.validate_stage_b_references(changed_hash, stage_b, source_records)

        mismatched = [dict(record) for record in source_records]
        mismatched[0]["condition"] = dataclasses.replace(mismatched[0]["condition"], sentence_id="T02")
        with self.assertRaisesRegex(ValueError, "semantic condition"):
            selection.build_stage_b_references(stage_b, mismatched)

        cross_family = [dict(record) for record in source_records]
        cross_family[0]["model"] = dict(cross_family[0]["model"], family="Qwen")
        with self.assertRaisesRegex(ValueError, "cross-family"):
            selection.build_stage_b_references(stage_b, cross_family)


if __name__ == "__main__":
    unittest.main()
