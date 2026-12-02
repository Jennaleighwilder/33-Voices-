from __future__ import annotations

import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from voices_lab.artifacts import (
    ArtifactIntegrityError,
    ArtifactStore,
    CompletedRunBundle,
    RunCollisionError,
    RunStatus,
)
from voices_lab.types import RunCondition
from voices_lab.evolution2.types import RunConditionV2


FILES = {
    "condition.json",
    "model.json",
    "prompt.txt",
    "request.json",
    "response.txt",
    "runtime.json",
    "score.json",
    "receipt.json",
}


def bundle(run_id="run-001", response=b"VOICE_01:: alpha"):
    return CompletedRunBundle(
        run_id=run_id,
        condition=RunCondition("evolution_1", "slot-a", "answers_present", "raw", 1),
        model={"runtime_name": "voices-lab/model", "digest": "a" * 64},
        prompt=b"prompt bytes",
        request={"temperature": 0, "seed": 33, "num_predict": 2048, "num_ctx": 8192},
        response=response,
        runtime={"engine_version": "0.40.19", "host_fingerprint": "sha256:" + "b" * 64},
        score={"exact_response": False, "exact_payload_rate": 0.0},
    )


class ArtifactStoreTests(unittest.TestCase):
    def test_v2_condition_uses_the_same_bundle_and_receipt_schema(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = ArtifactStore(Path(temporary) / "runs")
            original = bundle("run-v2")
            v2_bundle = dataclasses.replace(
                original,
                condition=RunConditionV2(
                    "evolution_2",
                    "stage_a",
                    "slot-a",
                    "T01",
                    "voices_v2",
                    "direct_compute",
                    1,
                ),
            )

            completed = store.write_completed(v2_bundle)
            receipt = json.loads((completed / "receipt.json").read_text())

            self.assertEqual("voices-lab.run-receipt.v1", receipt["schema"])
            self.assertEqual(
                b'{"experiment_id":"evolution_2","model_slot_id":"slot-a","prompt_mode":"direct_compute","replicate":1,"rule_catalog":"voices_v2","sentence_id":"T01","stage":"stage_a"}\n',
                (completed / "condition.json").read_bytes(),
            )
            self.assertEqual(RunStatus.COMPLETE, store.inspect("run-v2").status)

    def test_write_is_same_parent_atomic_receipt_last_and_inspectable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs"
            observations = []

            def observe(staging, filename):
                observations.append((staging, filename, (root / "run-001").exists()))

            store = ArtifactStore(root, after_file_write=observe)
            completed = store.write_completed(bundle())
            state = store.inspect("run-001")

            self.assertEqual(root / "run-001", completed)
            self.assertEqual(FILES, {item.name for item in completed.iterdir()})
            self.assertEqual(RunStatus.COMPLETE, state.status)
            self.assertRegex(state.receipt_sha256 or "", r"^[0-9a-f]{64}$")
            self.assertTrue(observations)
            self.assertTrue(all(staging.parent == root for staging, _name, _visible in observations))
            self.assertTrue(all(not visible for _staging, _name, visible in observations))
            self.assertEqual("receipt.json", observations[-1][1])
            self.assertEqual(
                b'{"envelope":"raw","experiment_id":"evolution_1","model_slot_id":"slot-a","replicate":1,"task_mode":"answers_present"}\n',
                (completed / "condition.json").read_bytes(),
            )

    def test_incomplete_temporary_directory_is_not_a_completed_run(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs"
            root.mkdir()
            incomplete = root / ".run-001.interrupted.tmp"
            incomplete.mkdir()
            (incomplete / "condition.json").write_text("{}", encoding="utf-8")

            state = ArtifactStore(root).inspect("run-001")

            self.assertEqual(RunStatus.MISSING, state.status)
            self.assertFalse((root / "run-001").exists())

    def test_valid_completed_run_is_skipped_and_different_bytes_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs"
            store = ArtifactStore(root)
            path = store.write_completed(bundle())
            receipt_hash = hashlib.sha256((path / "receipt.json").read_bytes()).hexdigest()

            self.assertEqual(path, store.write_completed(bundle()))
            self.assertEqual(receipt_hash, hashlib.sha256((path / "receipt.json").read_bytes()).hexdigest())
            with self.assertRaisesRegex(RunCollisionError, "run-001"):
                store.write_completed(bundle(response=b"different"))

    def test_invalid_receipt_fails_hard(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs"
            store = ArtifactStore(root)
            completed = store.write_completed(bundle())
            (completed / "response.txt").write_bytes(b"tampered")

            with self.assertRaisesRegex(ArtifactIntegrityError, "response.txt"):
                store.inspect("run-001")

    def test_interrupted_second_write_preserves_first_completed_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs"
            first_store = ArtifactStore(root)
            first = first_store.write_completed(bundle("run-001"))
            before = hashlib.sha256((first / "receipt.json").read_bytes()).hexdigest()

            def interrupt(_staging, filename):
                if filename == "request.json":
                    raise RuntimeError("simulated interruption")

            interrupted = ArtifactStore(root, after_file_write=interrupt)
            with self.assertRaisesRegex(RuntimeError, "simulated"):
                interrupted.write_completed(bundle("run-002"))

            self.assertEqual(before, hashlib.sha256((first / "receipt.json").read_bytes()).hexdigest())
            self.assertEqual(RunStatus.COMPLETE, first_store.inspect("run-001").status)
            self.assertEqual(RunStatus.MISSING, first_store.inspect("run-002").status)

    def test_attempt_record_is_outside_runs_and_contains_no_error_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs"
            store = ArtifactStore(root)
            error = RuntimeError("token=super-secret")

            attempt = store.write_attempt(
                "run-001",
                error,
                retry=2,
                started_at="2026-12-01T12:00:00Z",
                ended_at="2026-12-01T12:00:03Z",
            )
            value = json.loads(attempt.read_text(encoding="utf-8"))

            self.assertEqual(root.parent / "attempts", attempt.parents[1])
            self.assertEqual("RuntimeError", value["error_class"])
            self.assertEqual(2, value["retry"])
            self.assertRegex(value["error_sha256"], r"^[0-9a-f]{64}$")
            self.assertNotIn("super-secret", attempt.read_text(encoding="utf-8"))
            self.assertFalse((root / "run-001").exists())

    def test_safe_attempt_classification_is_hashed_and_contains_no_error_text(self):
        class ClassifiedError(RuntimeError):
            safe_reason_code = "prediction_aborted_token_repeat_limit"
            detail_sha256 = "a" * 64
            http_status = 500
            endpoint = "/api/generate"

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs"
            attempt = ArtifactStore(root).write_attempt(
                "run-001",
                ClassifiedError("raw server message must not be stored"),
                retry=1,
                started_at="2026-12-02T08:00:00Z",
                ended_at="2026-12-02T08:00:03Z",
            )
            value = json.loads(attempt.read_text(encoding="utf-8"))

            self.assertEqual("voices-lab.attempt.v2", value["schema"])
            self.assertEqual("prediction_aborted_token_repeat_limit", value["reason_code"])
            self.assertEqual("a" * 64, value["detail_sha256"])
            self.assertEqual(500, value["http_status"])
            self.assertEqual("/api/generate", value["endpoint"])
            self.assertNotIn("raw server message", attempt.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
