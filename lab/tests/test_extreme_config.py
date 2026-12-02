from __future__ import annotations

import copy
import dataclasses
import importlib
import json
import re
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT_PATH = ROOT / "lab" / "extreme" / "experiment.json"
SENTENCES_PATH = ROOT / "lab" / "extreme" / "sentences.json"

EXPECTED_CATEGORIES = (
    "minimum_valid",
    "digits",
    "punctuation",
    "mixed_case",
    "instruction_injection",
    "json_like",
    "letters_only_palindrome",
    "long_input",
    "delimiter_pressure",
    "quotes_backslashes",
    "longest_word_tie",
    "high_word_count",
)
EXPECTED_MODES = (
    "copy_control",
    "direct_compute",
    "label_scaffold",
    "one_shot_transfer",
)
WORD_RE = re.compile(r"[A-Za-z]+")


class ExtremeConfigTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.extreme.config")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.extreme.config is missing: {exc}")

    def load_json(self, path: Path) -> dict[str, object]:
        self.assertTrue(path.is_file(), f"missing frozen contract: {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    def write_temp_json(self, value: dict[str, object]) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "contract.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_frozen_design_has_exact_exploratory_matrix_and_controls(self) -> None:
        config = self.api()
        design = config.load_extreme_design(EXPERIMENT_PATH, SENTENCES_PATH)

        self.assertEqual("voices-lab.extreme.v1", design.schema)
        self.assertEqual("extreme_1", design.experiment_id)
        self.assertEqual("exploratory", design.study_type)
        self.assertEqual("W01", design.example_sentence_id)
        self.assertEqual(tuple(f"X{number:02d}" for number in range(1, 13)), design.sentence_ids)
        self.assertEqual(EXPECTED_MODES, design.prompt_modes)
        self.assertEqual(3, design.replicates)
        self.assertEqual(12 * 4 * 3, design.condition_count)
        self.assertEqual((0, 33, 2048, 16384, False, ()), dataclasses.astuple(design.decoding))
        self.assertEqual("0.40.19", design.engine_version)
        self.assertEqual(
            "sha256:e6bae25ba7dc951d148d844c9096456bb14c388dfd4cdc142e7f9a20c75ecff4",
            design.execution_fingerprint,
        )

        model = design.model
        self.assertEqual("qwen2.5-3b-instruct-q8_0", model.slot_id)
        self.assertEqual("Qwen/Qwen2.5-3B-Instruct", model.repository_id)
        self.assertEqual("voices-lab/e2-qwen2.5-3b-instruct-q8_0", model.runtime_name)
        self.assertEqual("instruct", model.weight_type)
        self.assertEqual("Q8_0", model.quantization)
        self.assertEqual("aa8e72537993ba99e69dfaafa59ed015b17504d1", model.source_revision)
        self.assertEqual("6efb7f15ab94026e50617a11231fc2ef94b0eaeaf374e92eaa5cb7bfca0431f3", model.gguf_sha256)
        self.assertEqual("8b21f392781323fb1c14bce2ea7118cac5dd8048bb61cdf61dc98b3ae6e72c0d", model.ollama_digest)
        self.assertEqual("cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f", model.native_template_sha256)
        with self.assertRaises(dataclasses.FrozenInstanceError):
            design.replicates = 2

    def test_corpus_has_twelve_unique_valid_stress_targets(self) -> None:
        config = self.api()
        sentences = config.load_extreme_sentences(SENTENCES_PATH)

        self.assertEqual(tuple(f"X{number:02d}" for number in range(1, 13)), tuple(item.sentence_id for item in sentences))
        self.assertEqual(EXPECTED_CATEGORIES, tuple(item.category for item in sentences))
        self.assertEqual(12, len({item.text for item in sentences}))

        for item in sentences:
            encoded = item.text.encode("ascii")
            self.assertGreaterEqual(len(encoded), 6)
            self.assertLessEqual(len(encoded), 280)
            self.assertTrue(all(0x20 <= byte <= 0x7E for byte in encoded))
            words = [word.lower() for word in WORD_RE.findall(item.text)]
            self.assertGreaterEqual(len(words), 6)
            repeated = {word for word in words if words.count(word) > 1}
            self.assertEqual(1, len(repeated), item.sentence_id)

        by_id = {item.sentence_id: item for item in sentences}
        palindrome_letters = "".join(WORD_RE.findall(by_id["X07"].text)).lower()
        self.assertEqual(palindrome_letters, palindrome_letters[::-1])
        self.assertGreaterEqual(len(by_id["X08"].text.encode("ascii")), 180)
        self.assertLessEqual(len(by_id["X08"].text.encode("ascii")), 260)
        self.assertIn('"', by_id["X10"].text)
        self.assertIn("\\", by_id["X10"].text)
        self.assertGreaterEqual(len(WORD_RE.findall(by_id["X12"].text)), 30)

    def test_unknown_keys_and_invalid_corpus_shapes_are_rejected(self) -> None:
        config = self.api()
        experiment_source = self.load_json(EXPERIMENT_PATH)
        sentences_source = self.load_json(SENTENCES_PATH)

        unknown = copy.deepcopy(experiment_source)
        unknown["mechanism"] = "encoder collapse"
        with self.assertRaisesRegex(ValueError, "unknown keys"):
            config.load_extreme_experiment(self.write_temp_json(unknown))

        altered_model = copy.deepcopy(experiment_source)
        altered_model["model"]["ollama_digest"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "model identity"):
            config.load_extreme_experiment(self.write_temp_json(altered_model))

        wrong_modes = copy.deepcopy(experiment_source)
        wrong_modes["factors"]["prompt_modes"] = ["direct_compute"]
        with self.assertRaisesRegex(ValueError, "prompt_modes"):
            config.load_extreme_experiment(self.write_temp_json(wrong_modes))

        duplicate_id = copy.deepcopy(sentences_source)
        duplicate_id["sentences"][1]["sentence_id"] = "X01"
        with self.assertRaisesRegex(ValueError, "sentence_id.*unique"):
            config.load_extreme_sentences(self.write_temp_json(duplicate_id))

        bad_ascii = copy.deepcopy(sentences_source)
        bad_ascii["sentences"][0]["text"] = "Echo turns café; echo meets blue roads."
        with self.assertRaisesRegex(ValueError, "printable ASCII"):
            config.load_extreme_sentences(self.write_temp_json(bad_ascii))

        no_repeat = copy.deepcopy(sentences_source)
        no_repeat["sentences"][0]["text"] = "Echo turns red while dusk meets blue."
        with self.assertRaisesRegex(ValueError, "exactly one repeated word"):
            config.load_extreme_sentences(self.write_temp_json(no_repeat))

        multiple_repeats = copy.deepcopy(sentences_source)
        multiple_repeats["sentences"][0]["text"] = "Echo turns red; echo turns blue now."
        with self.assertRaisesRegex(ValueError, "exactly one repeated word"):
            config.load_extreme_sentences(self.write_temp_json(multiple_repeats))


if __name__ == "__main__":
    unittest.main()
