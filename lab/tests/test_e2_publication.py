from __future__ import annotations

import importlib
import json
import tempfile
import unittest
from pathlib import Path

from voices_lab.sealing import canonical_json, seal_directory
from voices_lab.evolution2.types import RunConditionV2


BUNDLE_FILES = (
    "condition.json",
    "model.json",
    "prompt.txt",
    "request.json",
    "response.txt",
    "runtime.json",
    "score.json",
    "receipt.json",
)


def write_bundle(path: Path, label: str) -> None:
    path.mkdir(parents=True)
    for name in BUNDLE_FILES:
        target = path / name
        if name.endswith(".json"):
            target.write_bytes(canonical_json({"label": label, "file": name}))
        else:
            target.write_text(f"{label}:{name}\n", encoding="utf-8")


def selection_payload(stage_a_hash: str) -> dict[str, object]:
    values = []
    for family, small, medium in (
        ("Llama", "llama-small", "llama-medium"),
        ("Qwen", "qwen-small", "qwen-medium"),
        ("Gemma", "gemma-small", "gemma-medium"),
    ):
        values.append(
            {
                "family": family,
                "status": "selected",
                "selected_slot_id": small,
                "small_slot_id": small,
                "medium_slot_id": medium,
                "label_recall_min": 0.9,
                "exact_payload_min": 0.25,
                "source_run_ids": [f"source-{family}"],
                "source_receipt_sha256": ["1" * 64],
                "source_response_sha256": ["2" * 64],
                "source_score_sha256": ["3" * 64],
                "reason": "fixture",
            }
        )
    return {
        "schema": "voices-lab.selection.v2",
        "stage_a_manifest_sha256": stage_a_hash,
        "selections": values,
    }


def create_publication(
    root: Path,
    *,
    stage_a_runs: int = 72,
    stage_a_attempts: int = 0,
    stage_b_runs: int = 162,
) -> None:
    publication = importlib.import_module("voices_lab.evolution2.publication")
    stage_a = root / "stage_a"
    (stage_a / "runs").mkdir(parents=True)
    for index in range(stage_a_runs):
        write_bundle(stage_a / "runs" / f"a-{index:03d}", f"stage-a-{index}")
    if stage_a_attempts:
        for index in range(stage_a_runs, stage_a_runs + stage_a_attempts):
            attempt = stage_a / "attempts" / f"a-{index:03d}" / "001-fixture.json"
            attempt.parent.mkdir(parents=True)
            attempt.write_bytes(
                canonical_json(
                    {
                        "schema": "voices-lab.attempt.v2",
                        "run_id": f"a-{index:03d}",
                        "error_class": "OllamaTransportError",
                        "error_sha256": "a" * 64,
                        "reason_code": "prediction_aborted_token_repeat_limit",
                        "detail_sha256": "b" * 64,
                        "http_status": 500,
                        "endpoint": "/api/generate",
                        "retry": 1,
                        "started_at": "2026-12-02T08:00:00Z",
                        "ended_at": "2026-12-02T08:00:03Z",
                    }
                )
            )
    (stage_a / "results.jsonl").write_text("{}\n" * 72, encoding="utf-8")
    (stage_a / "report.md").write_text("# Stage A\n", encoding="utf-8")
    seal_directory(stage_a)

    stage_a_hash = publication.file_sha256(stage_a / "SHA256SUMS")
    (root / "selection.json").write_bytes(canonical_json(selection_payload(stage_a_hash)))

    stage_b = root / "stage_b"
    (stage_b / "runs").mkdir(parents=True)
    for index in range(stage_b_runs):
        write_bundle(stage_b / "runs" / f"b-{index:03d}", f"stage-b-{index}")
    references = [
        {
            "condition": {"stage": "stage_b", "replicate": index % 3 + 1},
            "source_stage": "stage_a",
            "source_run_id": f"a-{index:03d}",
            "receipt_sha256": "4" * 64,
            "response_sha256": "5" * 64,
            "score_sha256": "6" * 64,
        }
        for index in range(18)
    ]
    (stage_b / "references.json").write_bytes(
        canonical_json({"schema": "voices-lab.references.v2", "references": references})
    )
    (stage_b / "metadata.json").write_bytes(
        canonical_json(
            {
                "schema": "voices-lab.stage-b-metadata.v2",
                "selection_sha256": publication.file_sha256(root / "selection.json"),
            }
        )
    )
    (stage_b / "results.jsonl").write_text("{}\n" * 180, encoding="utf-8")
    (stage_b / "report.md").write_text("# Stage B\n", encoding="utf-8")
    seal_directory(stage_b)

    (root / "rules").mkdir()
    for relative, value in (
        ("experiment.json", {"schema": "voices-lab.experiment.v2"}),
        ("sentences.json", {"schema": "voices-lab.sentences.v2"}),
        ("rules/voices_v1.json", {"schema": "voices-lab.rules.v1"}),
        ("rules/voices_v2.json", {"schema": "voices-lab.rules.v2"}),
        ("model_sources.json", {"schema": "voices-lab.model-sources.v1"}),
        ("execution_identity.json", {"schema": "voices-lab.execution-identity.v2"}),
    ):
        (root / relative).write_bytes(canonical_json(value))
    (root / "results.jsonl").write_text("{}\n" * 252, encoding="utf-8")
    (root / "report.md").write_text("# Evolution 2\n", encoding="utf-8")


class EvolutionTwoPublicationTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.evolution2.publication")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.evolution2.publication is missing: {exc}")

    def test_publication_refuses_wrong_stage_counts(self) -> None:
        publication = self.api()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            create_publication(root, stage_b_runs=161)
            with self.assertRaisesRegex(ValueError, "162"):
                publication.seal_evolution2_publication(root)

    def test_classified_attempts_complete_stage_a_semantic_count(self) -> None:
        publication = self.api()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            create_publication(root, stage_a_runs=69, stage_a_attempts=3)
            manifest = publication.seal_evolution2_publication(root)

            self.assertTrue(manifest.entries)
            self.assertTrue(publication.verify_evolution2_publication(root).valid)

    def test_classified_attempt_reader_binds_latest_receipt_to_planned_condition(self) -> None:
        publication = self.api()
        condition = RunConditionV2(
            "evolution_2",
            "stage_a",
            "gemma-medium",
            "T01",
            "voices_v2",
            "direct_compute",
            1,
        )
        with tempfile.TemporaryDirectory() as temporary:
            stage = Path(temporary)
            directory = stage / "attempts" / "run-gemma"
            directory.mkdir(parents=True)
            for retry in (1, 2):
                (directory / f"{retry:03d}-fixture.json").write_bytes(
                    canonical_json(
                        {
                            "schema": "voices-lab.attempt.v2",
                            "run_id": "run-gemma",
                            "error_class": "OllamaTransportError",
                            "error_sha256": "a" * 64,
                            "reason_code": "prediction_aborted_token_repeat_limit",
                            "detail_sha256": "b" * 64,
                            "http_status": 500,
                            "endpoint": "/api/generate",
                            "retry": retry,
                            "started_at": "2026-12-02T08:00:00Z",
                            "ended_at": "2026-12-02T08:00:03Z",
                        }
                    )
                )

            records = publication.read_classified_attempt_records(
                stage,
                ({"run_id": "run-gemma", "condition": condition},),
                {
                    "gemma-medium": {
                        "slot_id": "gemma-medium",
                        "family": "Gemma",
                        "tier": "medium",
                    }
                },
            )

        self.assertEqual(1, len(records))
        self.assertEqual("blocked", records[0]["status"])
        self.assertTrue(records[0]["verified"])
        self.assertEqual(2, records[0]["attempt"]["retry"])
        self.assertEqual(condition, records[0]["condition"])
        self.assertRegex(records[0]["attempt_sha256"], r"^[0-9a-f]{64}$")

    def test_nested_dependencies_and_root_manifest_verify(self) -> None:
        publication = self.api()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            create_publication(root)
            publication.seal_evolution2_publication(root)
            self.assertTrue(publication.verify_evolution2_publication(root).valid)

    def test_each_nested_mutation_independently_breaks_verification(self) -> None:
        publication = self.api()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            create_publication(root)
            publication.seal_evolution2_publication(root)
            targets = (
                root / "stage_a" / "runs" / "a-000" / "response.txt",
                root / "stage_a" / "SHA256SUMS",
                root / "selection.json",
                root / "stage_b" / "runs" / "b-000" / "response.txt",
                root / "stage_b" / "references.json",
                root / "stage_b" / "SHA256SUMS",
            )
            for target in targets:
                with self.subTest(target=target.relative_to(root)):
                    original = target.read_bytes()
                    target.write_bytes(original + b"mutation")
                    self.assertFalse(publication.verify_evolution2_publication(root).valid)
                    target.write_bytes(original)
                    self.assertTrue(publication.verify_evolution2_publication(root).valid)

    def test_root_seal_covers_nested_manifests_and_selection(self) -> None:
        publication = self.api()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            create_publication(root)
            manifest = publication.seal_evolution2_publication(root)
            names = {item.path for item in manifest.entries}

        self.assertIn("stage_a/SHA256SUMS", names)
        self.assertIn("selection.json", names)
        self.assertIn("stage_b/SHA256SUMS", names)
        self.assertNotIn("SHA256SUMS", names)


if __name__ == "__main__":
    unittest.main()
