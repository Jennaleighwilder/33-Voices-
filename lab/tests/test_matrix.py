from __future__ import annotations

import dataclasses
import unittest
from collections import Counter
from pathlib import Path

from voices_lab.config import load_experiment
from voices_lab.matrix import enumerate_conditions, make_run_id


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = load_experiment(ROOT / "lab" / "experiments" / "evolution_1.json")
INVENTORY = {model.runtime_name: "a" * 64 for model in EXPERIMENT.models}


class MatrixTests(unittest.TestCase):
    def test_enumerates_exactly_72_unique_deterministically_sorted_conditions(self):
        first = enumerate_conditions(EXPERIMENT, INVENTORY)
        second = enumerate_conditions(EXPERIMENT, dict(reversed(tuple(INVENTORY.items()))))

        self.assertEqual(first, second)
        self.assertEqual(72, len(first))
        self.assertEqual(72, len(set(first)))
        self.assertEqual(72, len({make_run_id(item) for item in first}))
        self.assertEqual(
            ("smollm2-135m-base-q8_0", "answers_present", "raw", 1),
            (first[0].model_slot_id, first[0].task_mode, first[0].envelope, first[0].replicate),
        )
        self.assertEqual(
            ("smollm2-1.7b-instruct-q8_0", "answers_withheld", "instruction", 3),
            (first[-1].model_slot_id, first[-1].task_mode, first[-1].envelope, first[-1].replicate),
        )

    def test_has_24_factor_combinations_with_replicates_one_through_three(self):
        conditions = enumerate_conditions(EXPERIMENT, INVENTORY)
        groups = Counter(
            (item.model_slot_id, item.task_mode, item.envelope) for item in conditions
        )

        self.assertEqual(24, len(groups))
        self.assertEqual({3}, set(groups.values()))
        for key in groups:
            self.assertEqual(
                [1, 2, 3],
                [
                    item.replicate
                    for item in conditions
                    if (item.model_slot_id, item.task_mode, item.envelope) == key
                ],
            )

    def test_model_slots_pair_exactly_with_inventory_and_missing_identity_fails(self):
        conditions = enumerate_conditions(EXPERIMENT, INVENTORY)
        expected_slots = {model.slot_id for model in EXPERIMENT.models}

        self.assertEqual(expected_slots, {item.model_slot_id for item in conditions})
        missing = dict(INVENTORY)
        missing.pop(EXPERIMENT.models[0].runtime_name)
        with self.assertRaisesRegex(ValueError, "missing model identities"):
            enumerate_conditions(EXPERIMENT, missing)

    def test_prompt_model_or_settings_change_changes_run_id(self):
        condition = enumerate_conditions(EXPERIMENT, INVENTORY)[0]
        baseline = make_run_id(
            condition,
            prompt_sha256="1" * 64,
            model_identity_sha256="2" * 64,
            settings_sha256="3" * 64,
        )

        self.assertNotEqual(
            baseline,
            make_run_id(condition, prompt_sha256="4" * 64, model_identity_sha256="2" * 64, settings_sha256="3" * 64),
        )
        self.assertNotEqual(
            baseline,
            make_run_id(condition, prompt_sha256="1" * 64, model_identity_sha256="5" * 64, settings_sha256="3" * 64),
        )
        self.assertNotEqual(
            baseline,
            make_run_id(condition, prompt_sha256="1" * 64, model_identity_sha256="2" * 64, settings_sha256="6" * 64),
        )
        self.assertNotEqual(baseline, make_run_id(dataclasses.replace(condition, replicate=2), prompt_sha256="1" * 64, model_identity_sha256="2" * 64, settings_sha256="3" * 64))


if __name__ == "__main__":
    unittest.main()
