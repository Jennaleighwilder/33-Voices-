from __future__ import annotations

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


if __name__ == "__main__":
    unittest.main()
