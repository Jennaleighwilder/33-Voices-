from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from voices_lab.artifacts import ArtifactStore, CompletedRunBundle
from voices_lab.evolution2.types import RunConditionV2
from voices_lab.sealing import canonical_json


def create_publication(root: Path) -> None:
    condition = RunConditionV2(
        experiment_id="extreme_1",
        stage="stage_b",
        model_slot_id="qwen2.5-3b-instruct-q8_0",
        sentence_id="X01",
        rule_catalog="voices_v2",
        prompt_mode="copy_control",
        replicate=1,
    )
    model = {"slot_id": "qwen2.5-3b-instruct-q8_0", "family": "Qwen", "tier": "medium"}
    score = {
        "exact_response": False,
        "exact_payload_rate": 1 / 33,
        "label_recall_rate": 1.0,
        "structural_compliance": True,
        "stop_compliance": True,
        "exact_labels": [1],
    }
    store = ArtifactStore(root / "runs", attempts_root=root / "attempts")
    store.write_completed(
        CompletedRunBundle(
            run_id="extreme_1-test",
            condition=condition,
            model=model,
            prompt=b"prompt",
            request={"model": "test"},
            response=b"response",
            runtime={"done_reason": "stop"},
            score=score,
        )
    )
    (root / "rules").mkdir(parents=True)
    (root / "experiment.json").write_bytes(canonical_json({"schema": "voices-lab.extreme.v1"}))
    (root / "sentences.json").write_bytes(canonical_json({"schema": "voices-lab.extreme.sentences.v1"}))
    (root / "model_identity.json").write_bytes(canonical_json(model))
    (root / "rules" / "voices_v2.json").write_bytes(canonical_json({"schema": "voices-lab.rules.v2"}))
    result = {
        "record_type": "run",
        "run_id": "extreme_1-test",
        "status": "completed",
        "verified": True,
        "condition": {
            "experiment_id": "extreme_1",
            "stage": "stage_b",
            "model_slot_id": "qwen2.5-3b-instruct-q8_0",
            "sentence_id": "X01",
            "rule_catalog": "voices_v2",
            "prompt_mode": "copy_control",
            "replicate": 1,
        },
        "model": model,
        "request": {"model": "test"},
        "runtime": {"done_reason": "stop"},
        "score": score,
        "receipt_sha256": "a" * 64,
        "response_sha256": "b" * 64,
        "score_sha256": "c" * 64,
    }
    (root / "results.jsonl").write_bytes(canonical_json(result))
    (root / "report.md").write_text("# Extreme 1\n\nExploratory observed results.\n", encoding="utf-8")


class ExtremePublicationTests(unittest.TestCase):
    def test_manifest_verifies_and_detects_run_mutation(self) -> None:
        from voices_lab.extreme.publication import seal_extreme_publication, verify_extreme_publication

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            create_publication(root)
            manifest = seal_extreme_publication(root, expected_conditions=1)
            self.assertGreater(len(manifest.entries), 8)
            self.assertTrue(verify_extreme_publication(root, expected_conditions=1).valid)
            response = root / "runs" / "extreme_1-test" / "response.txt"
            response.write_bytes(response.read_bytes() + b"mutation")
            self.assertFalse(verify_extreme_publication(root, expected_conditions=1).valid)

    def test_structure_rejects_forbidden_mechanistic_copy_and_wrong_count(self) -> None:
        from voices_lab.extreme.publication import seal_extreme_publication

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            create_publication(root)
            (root / "report.md").write_text("encoder collapse", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "forbidden report language"):
                seal_extreme_publication(root, expected_conditions=1)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            create_publication(root)
            with self.assertRaisesRegex(ValueError, "exactly 2 semantic conditions"):
                seal_extreme_publication(root, expected_conditions=2)


if __name__ == "__main__":
    unittest.main()
