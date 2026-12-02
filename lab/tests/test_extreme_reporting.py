from __future__ import annotations

import dataclasses
import json
import unittest

from voices_lab.evolution2.types import RunConditionV2


def record(
    sentence_id: str,
    mode: str,
    replicate: int,
    *,
    response_hash: str = "a" * 64,
    exact_labels: tuple[int, ...] = (1, 2),
    status: str = "completed",
) -> dict[str, object]:
    condition = RunConditionV2(
        experiment_id="extreme_1",
        stage="stage_b",
        model_slot_id="qwen2.5-3b-instruct-q8_0",
        sentence_id=sentence_id,
        rule_catalog="voices_v2",
        prompt_mode=mode,
        replicate=replicate,
    )
    value: dict[str, object] = {
        "run_id": f"run-{sentence_id}-{mode}-{replicate}",
        "status": status,
        "verified": True,
        "condition": condition,
        "model": {
            "slot_id": "qwen2.5-3b-instruct-q8_0",
            "family": "Qwen",
            "tier": "medium",
        },
    }
    if status == "completed":
        value.update(
            request={"mode": mode},
            runtime={
                "engine_version": "0.40.19",
                "execution_fingerprint": "sha256:" + "b" * 64,
                "model_digest": "c" * 64,
                "prompt_sha256": "d" * 64,
                "done_reason": "stop",
                "prompt_eval_count": 100,
                "eval_count": 200,
            },
            score={
                "exact_response": len(exact_labels) == 33,
                "exact_payload_rate": len(exact_labels) / 33,
                "label_recall_rate": 1.0,
                "structural_compliance": True,
                "stop_compliance": True,
                "exact_labels": list(exact_labels),
            },
            receipt_sha256="e" * 64,
            response_sha256=response_hash,
            score_sha256="f" * 64,
        )
    else:
        value.update(attempt={"reason_code": "prediction_aborted_token_repeat_limit"})
    return value


class ExtremeReportingTests(unittest.TestCase):
    def test_repeatable_unstable_and_blocked_cells_are_not_collapsed(self) -> None:
        from voices_lab.extreme.reporting import summarize_extreme

        records = [record("X01", "copy_control", replicate) for replicate in (1, 2, 3)]
        records.extend(
            record("X02", "direct_compute", replicate, response_hash=hash_value)
            for replicate, hash_value in zip((1, 2, 3), ("1" * 64, "2" * 64, "2" * 64))
        )
        records.extend(
            record("X03", "label_scaffold", replicate, status="blocked")
            for replicate in (1, 2, 3)
        )

        summaries = summarize_extreme(records)

        self.assertEqual(("repeatable", "unstable", "blocked"), tuple(item.status for item in summaries))
        self.assertEqual((1, 2, 3), summaries[0].replicates)
        self.assertEqual(("1" * 64, "2" * 64, "2" * 64), summaries[1].output_hashes)
        self.assertIsNone(summaries[2].exact_payload_rate)

    def test_report_is_descriptive_and_contains_frozen_comparisons(self) -> None:
        from voices_lab.extreme.reporting import render_extreme_report, summarize_extreme

        records = []
        for mode, labels in (
            ("copy_control", tuple(range(1, 34))),
            ("direct_compute", (1, 33)),
            ("label_scaffold", (1, 2, 33)),
            ("one_shot_transfer", tuple(range(1, 12))),
        ):
            records.extend(record("X05", mode, replicate, exact_labels=labels) for replicate in (1, 2, 3))
        report = render_extreme_report(summarize_extreme(records), rules=())
        lowered = report.lower()

        self.assertIn("exploratory", lowered)
        self.assertIn("copy gap", lowered)
        self.assertIn("one-shot lift", lowered)
        self.assertIn("scaffold effect", lowered)
        self.assertIn("instruction-like target", lowered)
        for forbidden in ("encoder collapse", "retry-loop dos", "clip-text-encoder"):
            self.assertNotIn(forbidden, lowered)

    def test_results_jsonl_is_portable_and_deterministic(self) -> None:
        from voices_lab.extreme.reporting import render_extreme_results_jsonl

        records = [record("X01", "copy_control", replicate) for replicate in (3, 1, 2)]
        first = render_extreme_results_jsonl(records)
        second = render_extreme_results_jsonl(tuple(reversed(records)))

        self.assertEqual(first, second)
        values = [json.loads(line) for line in first.splitlines()]
        self.assertEqual((1, 2, 3), tuple(item["condition"]["replicate"] for item in values))
        self.assertTrue(all(item["record_type"] == "run" for item in values))
        self.assertEqual("extreme_1", values[0]["condition"]["experiment_id"])


if __name__ == "__main__":
    unittest.main()
