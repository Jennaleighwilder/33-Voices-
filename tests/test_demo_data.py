from __future__ import annotations

import hashlib
import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_demo_data.py"


def load_builder():
    spec = importlib.util.spec_from_file_location("build_demo_data", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load demo data builder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DemoDataTests(unittest.TestCase):
    def extreme_record(
        self,
        sentence_id: str,
        prompt_mode: str,
        replicate: int,
        *,
        response_sha256: str = "a" * 64,
        exact_payload_rate: float = 1.0,
    ) -> dict[str, object]:
        score = {
            "exact_response": exact_payload_rate == 1.0,
            "exact_payload_rate": exact_payload_rate,
            "label_recall_rate": 1.0,
            "structural_compliance": True,
            "stop_compliance": True,
            "exact_labels": list(range(1, 34)) if exact_payload_rate == 1.0 else [1, 33],
        }
        encoded = json.dumps(score, sort_keys=True, separators=(",", ":")).encode()
        return {
            "record_type": "run",
            "run_id": f"run-{sentence_id}-{prompt_mode}-{replicate}",
            "verified": True,
            "condition": {
                "experiment_id": "extreme_1",
                "stage": "stage_b",
                "model_slot_id": "qwen2.5-3b-instruct-q8_0",
                "sentence_id": sentence_id,
                "rule_catalog": "voices_v2",
                "prompt_mode": prompt_mode,
                "replicate": replicate,
            },
            "response_sha256": response_sha256,
            "score_sha256": hashlib.sha256(encoded).hexdigest(),
            "score": score,
        }

    def test_extreme_cell_summary_keeps_repeatable_and_unstable_outcomes_distinct(self) -> None:
        builder = load_builder()
        records = [
            self.extreme_record("X01", "copy_control", replicate)
            for replicate in (1, 2, 3)
        ]
        records.extend(
            self.extreme_record("X02", "direct_compute", replicate, response_sha256=digest)
            for replicate, digest in zip((1, 2, 3), ("1" * 64, "2" * 64, "2" * 64))
        )

        cells = builder.summarize_extreme_records(records)

        self.assertEqual(("repeatable", "unstable"), tuple(cell["status"] for cell in cells))
        self.assertEqual(1.0, cells[0]["exact_payload_rate"])
        self.assertIsNone(cells[1]["exact_payload_rate"])
        self.assertEqual([1, 2, 3], cells[1]["replicates"])

    def test_sealed_replays_are_bound_to_source_receipts_and_hashes(self) -> None:
        builder = load_builder()
        payload = builder.build_demo_data(ROOT, require_extreme=False)

        self.assertEqual("33-voices.demo.v1", payload["schema"])
        self.assertEqual(6, len(payload["replays"]))
        self.assertEqual(12, len(payload["presets"]))
        self.assertEqual(33, len(payload["rules"]))
        self.assertEqual(["evolution_2", "extreme_1"], payload["source_studies"])
        self.assertEqual("sealed", payload["extreme_study"]["status"])
        self.assertEqual(144, payload["extreme_study"]["semantic_conditions"])
        self.assertEqual(48, payload["extreme_study"]["condition_cells"])
        self.assertEqual(40, payload["extreme_study"]["repeatable"])
        self.assertEqual(7, payload["extreme_study"]["unstable"])
        self.assertEqual(1, payload["extreme_study"]["blocked"])
        self.assertEqual(tuple(range(1, 34)), tuple(item["label"] for item in payload["rules"]))
        self.assertEqual(
            ("copy_control", "direct_compute", "label_scaffold", "one_shot_transfer", "direct_compute", "one_shot_transfer"),
            tuple(item["prompt_mode"] for item in payload["replays"]),
        )
        self.assertEqual(
            (None, None, None, None, "extreme_1", "extreme_1"),
            tuple(item.get("study") for item in payload["replays"]),
        )
        for replay in payload["replays"]:
            self.assertEqual("sealed_replay", replay["kind"])
            source = ROOT / replay["source_path"]
            self.assertTrue(source.is_dir())
            response = (source / "response.txt").read_bytes()
            receipt = (source / "receipt.json").read_bytes()
            self.assertEqual(hashlib.sha256(response).hexdigest(), replay["response_sha256"])
            self.assertEqual(hashlib.sha256(receipt).hexdigest(), replay["receipt_sha256"])
            self.assertEqual(response.decode("utf-8"), replay["response"])
            self.assertEqual(33, len(replay["expected_lines"]))
            self.assertNotIn("live_inference", replay)

    def test_render_is_deterministic_and_matches_checked_in_data(self) -> None:
        builder = load_builder()
        first = builder.render_demo_data(builder.build_demo_data(ROOT, require_extreme=False))
        second = builder.render_demo_data(builder.build_demo_data(ROOT, require_extreme=False))
        self.assertEqual(first, second)
        self.assertEqual(first, (ROOT / "site" / "demo-data.json").read_bytes())
        self.assertEqual(first, json.dumps(json.loads(first), sort_keys=True, separators=(",", ":")).encode() + b"\n")

    def test_manifest_lookup_rejects_unlisted_or_changed_file(self) -> None:
        builder = load_builder()
        manifest = {"runs/test/response.txt": "a" * 64}
        with self.assertRaisesRegex(ValueError, "not listed"):
            builder.require_manifested(manifest, "runs/test/score.json", b"score")
        with self.assertRaisesRegex(ValueError, "hash differs"):
            builder.require_manifested(manifest, "runs/test/response.txt", b"response")


if __name__ == "__main__":
    unittest.main()
