from __future__ import annotations

import dataclasses
import hashlib
import importlib
import unittest
from pathlib import Path

from voices_lab.evolution2.config import load_rules_v2, load_sentences_v2
from voices_lab.evolution2.oracle import expected_by_sentence, render_expected_v2


ROOT = Path(__file__).resolve().parents[2]
RULES_PATH = ROOT / "lab" / "rules" / "voices_v2.json"
RULES = load_rules_v2(RULES_PATH)
SENTENCES = load_sentences_v2(ROOT / "lab" / "sentences" / "evolution_2.json")
EXPECTED = expected_by_sentence(RULES, SENTENCES)["T01"]
RAW = render_expected_v2(EXPECTED)
RULE_CATALOG_SHA256 = hashlib.sha256(RULES_PATH.read_bytes()).hexdigest()
EXPECTED_RESPONSE_SHA256 = hashlib.sha256(RAW).hexdigest()


class EvolutionTwoScoringTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.evolution2.scoring")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.evolution2.scoring is missing: {exc}")

    def test_score_wrapper_preserves_v1_metrics_and_adds_exact_provenance(self) -> None:
        score = self.api().score_response_v2(
            RAW,
            EXPECTED,
            sentence_id="T01",
            rule_catalog_sha256=RULE_CATALOG_SHA256,
            prompt_mode="direct_compute",
        )

        self.assertTrue(score["exact_response"])
        self.assertTrue(score["structural_compliance"])
        self.assertEqual(33, score["exact_payload_count"])
        self.assertEqual(
            {
                "sentence_id": "T01",
                "rule_catalog_sha256": RULE_CATALOG_SHA256,
                "prompt_mode": "direct_compute",
                "expected_response_sha256": EXPECTED_RESPONSE_SHA256,
            },
            {key: score[key] for key in ("sentence_id", "rule_catalog_sha256", "prompt_mode", "expected_response_sha256")},
        )
        self.assertEqual(
            dataclasses.asdict(importlib.import_module("voices_lab.scoring").score_response(RAW, EXPECTED)),
            {key: value for key, value in score.items() if key not in {"sentence_id", "rule_catalog_sha256", "prompt_mode", "expected_response_sha256"}},
        )

    def test_score_wrapper_rejects_invalid_provenance(self) -> None:
        scoring = self.api()
        with self.assertRaisesRegex(ValueError, "sentence_id"):
            scoring.score_response_v2(RAW, EXPECTED, sentence_id="", rule_catalog_sha256=RULE_CATALOG_SHA256, prompt_mode="direct_compute")
        with self.assertRaisesRegex(ValueError, "rule_catalog_sha256"):
            scoring.score_response_v2(RAW, EXPECTED, sentence_id="T01", rule_catalog_sha256="not-a-hash", prompt_mode="direct_compute")
        with self.assertRaisesRegex(ValueError, "prompt_mode"):
            scoring.score_response_v2(RAW, EXPECTED, sentence_id="T01", rule_catalog_sha256=RULE_CATALOG_SHA256, prompt_mode="mystery")


if __name__ == "__main__":
    unittest.main()
