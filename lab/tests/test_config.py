from __future__ import annotations

import copy
import dataclasses
import importlib
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RULES_PATH = ROOT / "lab" / "rules" / "voices_v1.json"
EXPERIMENT_PATH = ROOT / "lab" / "experiments" / "evolution_1.json"


EXPECTED_HYPOTHESES = (
    "Answers-present mode will have an equal or higher exact-payload rate than answers-withheld mode in every matched model/envelope cell and a higher rate in at least one cell.",
    "Instruction-tuned weights will not reduce either structural compliance or exact-payload rate relative to matched base weights in any matched size/task/envelope cell and will improve at least one metric in at least one cell.",
    "The H1 exact-payload relationship will be observed independently within both prompt-envelope strata.",
    "For instruction-tuned weights, structural compliance and exact-payload rate will be nondecreasing from 135M to 360M to 1.7B in every task/envelope stratum, with at least one strict increase.",
    "Prompt envelope will alter at least one outcome for at least one weight/size pair; its effect is reported separately rather than attributed to instruction tuning.",
)


class ConfigContractTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.config")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.config is missing: {exc}")

    def load_json(self, path: Path) -> dict[str, object]:
        self.assertTrue(path.is_file(), f"missing frozen contract: {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    def write_temp_json(self, value: dict[str, object]) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        temp_dir = Path(temporary.name)
        path = temp_dir / "contract.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_frozen_rule_contract_has_exact_labels_and_metadata(self) -> None:
        config = self.api()
        rules = config.load_rules(RULES_PATH)

        self.assertEqual(tuple(range(1, 34)), tuple(rule.label for rule in rules))
        self.assertEqual(33, len({rule.rule_id for rule in rules}))
        self.assertTrue(all(rule.instruction for rule in rules))
        self.assertTrue(all(rule.family for rule in rules))
        self.assertTrue(all(rule.output_grammar for rule in rules))
        self.assertEqual(
            (1, "identity", "Emit `S` unchanged.", "fidelity", "S"),
            (
                rules[0].label,
                rules[0].rule_id,
                rules[0].instruction,
                rules[0].family,
                rules[0].output_grammar,
            ),
        )
        self.assertEqual(
            (33, "completion_marker", "Emit the literal payload `VERIFIED::RULES=33::COMPLETE`.", "control", "VERIFIED::RULES=33::COMPLETE"),
            (
                rules[-1].label,
                rules[-1].rule_id,
                rules[-1].instruction,
                rules[-1].family,
                rules[-1].output_grammar,
            ),
        )
        with self.assertRaises(dataclasses.FrozenInstanceError):
            rules[0].family = "changed"

    def test_experiment_freezes_factors_settings_models_and_hypotheses(self) -> None:
        config = self.api()
        experiment = config.load_experiment(EXPERIMENT_PATH)

        self.assertEqual("evolution_1", experiment.experiment_id)
        self.assertEqual(
            "The Mirror Protocol binds origin and reflection into coherent signal.",
            experiment.base_sentence,
        )
        self.assertEqual(("base", "instruct"), experiment.weight_types)
        self.assertEqual(("135m", "360m", "1.7b"), experiment.sizes)
        self.assertEqual(("answers_present", "answers_withheld"), experiment.task_modes)
        self.assertEqual(("raw", "instruction"), experiment.envelopes)
        self.assertEqual(3, experiment.replicates)
        self.assertEqual(0, experiment.decoding.temperature)
        self.assertEqual(33, experiment.decoding.seed)
        self.assertEqual(2048, experiment.decoding.num_predict)
        self.assertEqual(8192, experiment.decoding.num_ctx)
        self.assertFalse(experiment.decoding.stream)
        self.assertEqual((), experiment.decoding.stop)
        self.assertEqual(6, len(experiment.models))
        self.assertEqual(
            {
                ("135m", "base"),
                ("135m", "instruct"),
                ("360m", "base"),
                ("360m", "instruct"),
                ("1.7b", "base"),
                ("1.7b", "instruct"),
            },
            {(model.size, model.weight_type) for model in experiment.models},
        )
        self.assertTrue(all(model.family == "SmolLM2" for model in experiment.models))
        self.assertTrue(all(model.quantization == "Q8_0" for model in experiment.models))
        self.assertEqual(EXPECTED_HYPOTHESES, tuple(item.text for item in experiment.hypotheses))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            experiment.replicates = 9

    def test_contract_validation_rejects_duplicate_and_missing_rule_labels(self) -> None:
        config = self.api()
        experiment = config.load_experiment(EXPERIMENT_PATH)
        source = self.load_json(RULES_PATH)

        duplicate = copy.deepcopy(source)
        duplicate["rules"][-1]["label"] = 32
        with self.assertRaisesRegex(ValueError, "labels 1 through 33"):
            config.validate_contract(experiment, config.load_rules(self.write_temp_json(duplicate)))

        missing = copy.deepcopy(source)
        missing["rules"].pop()
        with self.assertRaisesRegex(ValueError, "labels 1 through 33"):
            config.validate_contract(experiment, config.load_rules(self.write_temp_json(missing)))

    def test_experiment_loader_rejects_unknown_keys_and_factor_values(self) -> None:
        config = self.api()
        source = self.load_json(EXPERIMENT_PATH)

        unknown_key = copy.deepcopy(source)
        unknown_key["tempertaure"] = 0
        with self.assertRaisesRegex(ValueError, "unknown keys"):
            config.load_experiment(self.write_temp_json(unknown_key))

        unknown_factor = copy.deepcopy(source)
        unknown_factor["factors"]["envelopes"] = ["raw", "mystery"]
        with self.assertRaisesRegex(ValueError, "envelopes"):
            config.load_experiment(self.write_temp_json(unknown_factor))

    def test_experiment_loader_rejects_non_ascii_base_sentence(self) -> None:
        config = self.api()
        source = self.load_json(EXPERIMENT_PATH)
        source["base_sentence"] = "The Mirror Protocol reflects café signals."

        with self.assertRaisesRegex(ValueError, "ASCII"):
            config.load_experiment(self.write_temp_json(source))


if __name__ == "__main__":
    unittest.main()
