from __future__ import annotations

import copy
import dataclasses
import importlib
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT_PATH = ROOT / "lab" / "experiments" / "evolution_2.json"
SENTENCES_PATH = ROOT / "lab" / "sentences" / "evolution_2.json"
RULES_V1_PATH = ROOT / "lab" / "rules" / "voices_v1.json"
RULES_V2_PATH = ROOT / "lab" / "rules" / "voices_v2.json"

EXPECTED_MODELS = (
    (
        "llama-3.2-1b-instruct-q8_0",
        "Llama",
        "small",
        "meta-llama/Llama-3.2-1B-Instruct",
        "voices-lab/e2-llama-3.2-1b-instruct-q8_0",
    ),
    (
        "llama-3.2-3b-instruct-q8_0",
        "Llama",
        "medium",
        "meta-llama/Llama-3.2-3B-Instruct",
        "voices-lab/e2-llama-3.2-3b-instruct-q8_0",
    ),
    (
        "qwen2.5-1.5b-instruct-q8_0",
        "Qwen",
        "small",
        "Qwen/Qwen2.5-1.5B-Instruct",
        "voices-lab/e2-qwen2.5-1.5b-instruct-q8_0",
    ),
    (
        "qwen2.5-3b-instruct-q8_0",
        "Qwen",
        "medium",
        "Qwen/Qwen2.5-3B-Instruct",
        "voices-lab/e2-qwen2.5-3b-instruct-q8_0",
    ),
    (
        "gemma-3-1b-it-q8_0",
        "Gemma",
        "small",
        "google/gemma-3-1b-it",
        "voices-lab/e2-gemma-3-1b-it-q8_0",
    ),
    (
        "gemma-3-4b-it-q8_0",
        "Gemma",
        "medium",
        "google/gemma-3-4b-it",
        "voices-lab/e2-gemma-3-4b-it-q8_0",
    ),
)

EXPECTED_SENTENCES = (
    ("W01", "example", "Seven copper lanterns mark seven quiet boats before dawn."),
    ("T01", "target", "Four silver rivers cross four old valleys before sunrise."),
    ("T02", "target", "Signal 27 returns through amber gates, signal fades twice."),
    ("T03", "target", "Mirrors catch bright storms; mirrors guide calm birds above."),
    ("T04", "target", "At noon twelve quiet engines align; quiet bells answer west."),
    ("T05", "target", "Echoes from red rooms meet blue roads; echoes return."),
)


class EvolutionTwoConfigTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.evolution2.config")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.evolution2.config is missing: {exc}")

    def load_json(self, path: Path) -> dict[str, object]:
        self.assertTrue(path.is_file(), f"missing frozen contract: {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    def write_temp_json(self, value: dict[str, object]) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "contract.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_frozen_experiment_has_six_official_slots_and_exact_controls(self) -> None:
        config = self.api()
        experiment = config.load_experiment_v2(EXPERIMENT_PATH)

        self.assertEqual("voices-lab.experiment.v2", experiment.schema)
        self.assertEqual("evolution_2", experiment.experiment_id)
        self.assertEqual("E1", experiment.bridge_sentence_id)
        self.assertEqual(
            "The Mirror Protocol binds origin and reflection into coherent signal.",
            experiment.bridge_sentence,
        )
        self.assertEqual(("E1", "T01"), experiment.stage_a_sentence_ids)
        self.assertEqual(("copy_control", "direct_compute"), experiment.stage_a_prompt_modes)
        self.assertEqual(("T01", "T02", "T03", "T04", "T05"), experiment.stage_b_sentence_ids)
        self.assertEqual(
            ("copy_control", "direct_compute", "label_scaffold", "one_shot_transfer"),
            experiment.stage_b_prompt_modes,
        )
        self.assertEqual(3, experiment.replicates)
        self.assertEqual((0, 33, 2048, 16384, False, ()), dataclasses.astuple(experiment.decoding))
        self.assertEqual(0.90, experiment.selection_label_recall_min)
        self.assertEqual(0.25, experiment.selection_exact_payload_min)
        self.assertEqual(
            EXPECTED_MODELS,
            tuple(
                (model.slot_id, model.family, model.tier, model.repository_id, model.runtime_name)
                for model in experiment.models
            ),
        )
        self.assertTrue(all(model.weight_type == "instruct" for model in experiment.models))
        self.assertTrue(all(model.quantization == "Q8_0" for model in experiment.models))
        self.assertEqual(("H1", "H2", "H3", "H4", "H5"), tuple(item.hypothesis_id for item in experiment.hypotheses))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            experiment.replicates = 9

    def test_sentence_set_has_one_example_and_five_valid_targets(self) -> None:
        config = self.api()
        sentences = config.load_sentences_v2(SENTENCES_PATH)

        self.assertEqual(EXPECTED_SENTENCES, tuple((item.sentence_id, item.role, item.text) for item in sentences))
        self.assertEqual(1, sum(item.role == "example" for item in sentences))
        self.assertEqual(5, sum(item.role == "target" for item in sentences))
        for item in sentences:
            self.assertEqual(item.text, item.text.encode("ascii").decode("ascii"))
            self.assertTrue(item.text.endswith("."))

    def test_v2_catalog_replaces_only_rules_28_and_30(self) -> None:
        config = self.api()
        rules_v1 = config.load_rules_v2(RULES_V1_PATH, expected_schema="voices-lab.rules.v1")
        rules_v2 = config.load_rules_v2(RULES_V2_PATH)

        self.assertEqual(tuple(range(1, 34)), tuple(rule.label for rule in rules_v2))
        changed = tuple(
            label
            for label, (v1, v2) in enumerate(zip(rules_v1, rules_v2), 1)
            if v1 != v2
        )
        self.assertEqual((28, 30), changed)
        self.assertEqual("repeated_word_indexes", rules_v2[27].rule_id)
        self.assertEqual('{"word":"<word>","indexes":[<one-based indexes>]}', rules_v2[27].output_grammar)
        self.assertEqual("generic_positional_parse", rules_v2[29].rule_id)
        self.assertEqual(
            '{"head":"<words 1-2>","pivot":"<word 4>","tail":["<word 6>","<final word>"]}',
            rules_v2[29].output_grammar,
        )

        experiment = config.load_experiment_v2(EXPERIMENT_PATH)
        sentences = config.load_sentences_v2(SENTENCES_PATH)
        config.validate_contract_v2(experiment, sentences, rules_v1, rules_v2)

    def test_unknown_keys_duplicate_ids_and_invalid_ascii_are_rejected(self) -> None:
        config = self.api()

        experiment_source = self.load_json(EXPERIMENT_PATH)
        unknown = copy.deepcopy(experiment_source)
        unknown["tempertaure"] = 0
        with self.assertRaisesRegex(ValueError, "unknown keys"):
            config.load_experiment_v2(self.write_temp_json(unknown))

        duplicate_model = copy.deepcopy(experiment_source)
        duplicate_model["models"][1]["slot_id"] = duplicate_model["models"][0]["slot_id"]
        with self.assertRaisesRegex(ValueError, "slot_id.*unique"):
            config.load_experiment_v2(self.write_temp_json(duplicate_model))

        invalid_repeats = copy.deepcopy(experiment_source)
        invalid_repeats["factors"]["replicates"] = 2
        with self.assertRaisesRegex(ValueError, "replicates must be 3"):
            config.load_experiment_v2(self.write_temp_json(invalid_repeats))

        invalid_mode = copy.deepcopy(experiment_source)
        invalid_mode["stages"]["stage_b"]["prompt_modes"][-1] = "mystery"
        with self.assertRaisesRegex(ValueError, "stage_b prompt_modes"):
            config.load_experiment_v2(self.write_temp_json(invalid_mode))

        sentence_source = self.load_json(SENTENCES_PATH)
        duplicate_sentence = copy.deepcopy(sentence_source)
        duplicate_sentence["sentences"][1]["sentence_id"] = "W01"
        with self.assertRaisesRegex(ValueError, "sentence_id.*unique"):
            config.load_sentences_v2(self.write_temp_json(duplicate_sentence))

        invalid_ascii = copy.deepcopy(sentence_source)
        invalid_ascii["sentences"][0]["text"] = "Seven café lanterns mark seven quiet boats before dawn."
        with self.assertRaisesRegex(ValueError, "ASCII"):
            config.load_sentences_v2(self.write_temp_json(invalid_ascii))

        rules_source = self.load_json(RULES_V2_PATH)
        duplicate_rule = copy.deepcopy(rules_source)
        duplicate_rule["rules"][1]["rule_id"] = duplicate_rule["rules"][0]["rule_id"]
        with self.assertRaisesRegex(ValueError, "rule_id.*unique"):
            config.load_rules_v2(self.write_temp_json(duplicate_rule))


if __name__ == "__main__":
    unittest.main()
