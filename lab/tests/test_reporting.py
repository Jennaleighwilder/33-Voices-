from __future__ import annotations

import dataclasses
import json
import unittest

from voices_lab.reporting import (
    ConditionSummary,
    adjudicate_hypotheses,
    render_report,
    render_results_jsonl,
    summarize_conditions,
)
from voices_lab.types import RuleSpec


SIZES = ("135m", "360m", "1.7b")
WEIGHTS = ("base", "instruct")
TASKS = ("answers_present", "answers_withheld")
ENVELOPES = ("raw", "instruction")


def record(
    replicate,
    output_hash="a" * 64,
    *,
    engine="0.40.19",
    host="sha256:" + "b" * 64,
    load_duration=None,
    transport_duration=None,
    eval_count=25,
    status="completed",
):
    if load_duration is None:
        load_duration = replicate * 10
    if transport_duration is None:
        transport_duration = replicate * 20
    return {
        "run_id": f"run-{replicate}",
        "status": status,
        "condition": {
            "experiment_id": "evolution_1",
            "model_slot_id": "smollm2-135m-base-q8_0",
            "task_mode": "answers_present",
            "envelope": "raw",
            "replicate": replicate,
        },
        "model": {
            "size": "135m",
            "weight_type": "base",
            "ollama_digest": "c" * 64,
        },
        "request": {"prompt_sha256": "d" * 64, "options": {"seed": 33}},
        "runtime": {
            "engine_version": engine,
            "host_fingerprint": host,
            "model_digest": "c" * 64,
            "prompt_sha256": "d" * 64,
            "response_sha256": output_hash,
            "done_reason": "stop",
            "prompt_eval_count": 50,
            "eval_count": eval_count,
            "load_duration": load_duration,
            "eval_duration": replicate * 30,
            "transport_duration_ns": transport_duration,
        },
        "score": {
            "exact_response": True,
            "exact_labels": [1],
            "exact_payload_rate": 1.0,
            "label_recall_rate": 1.0,
            "structural_compliance": True,
            "stop_compliance": True,
            "extra_nonempty_lines": 0,
        },
    }


def summary_matrix(kind="observed"):
    summaries = []
    for size_index, size in enumerate(SIZES):
        for weight in WEIGHTS:
            for task in TASKS:
                for envelope in ENVELOPES:
                    if kind == "observed":
                        base = 0.1 + size_index * 0.1
                        rate = base + (0.2 if weight == "instruct" else 0.0)
                        if task == "answers_present":
                            rate += 0.1
                        structural = weight == "instruct" and size_index > 0
                        output_hash = (size + weight + task + envelope).encode().hex().ljust(64, "0")[:64]
                    elif kind == "not_observed":
                        base = 0.8 - size_index * 0.1
                        rate = base - (0.2 if weight == "instruct" else 0.0)
                        if task == "answers_present":
                            rate -= 0.1
                        structural = weight == "base"
                        output_hash = (size + weight + task).encode().hex().ljust(64, "0")[:64]
                    elif kind == "mixed":
                        rate = 0.5
                        rate += 0.1 if (task == "answers_present") == (size_index % 2 == 0) else -0.1
                        rate += 0.1 if (weight == "instruct") == (envelope == "raw") else -0.1
                        structural = (weight == "instruct") == (size_index % 2 == 0)
                        output_hash = (size + weight + task + envelope).encode().hex().ljust(64, "0")[:64]
                    else:
                        raise AssertionError(kind)
                    summaries.append(
                        ConditionSummary(
                            model_slot_id=f"smollm2-{size}-{weight}-q8_0",
                            size=size,
                            weight_type=weight,
                            task_mode=task,
                            envelope=envelope,
                            status="repeatable",
                            replicates=(1, 2, 3),
                            output_hashes=(output_hash, output_hash, output_hash),
                            output_sha256=output_hash,
                            exact_response=False,
                            exact_payload_rate=rate,
                            structural_compliance=structural,
                            reasons=(),
                        )
                    )
    return tuple(summaries)


class ReportingTests(unittest.TestCase):
    def test_identical_hashes_are_repeatable_and_timing_differences_are_ignored(self):
        summary = summarize_conditions(tuple(record(index) for index in (1, 2, 3)))[0]

        self.assertEqual("repeatable", summary.status)
        self.assertEqual("a" * 64, summary.output_sha256)
        self.assertTrue(summary.exact_response)
        self.assertEqual(1.0, summary.exact_payload_rate)

    def test_differing_repeat_is_unstable_and_not_majority_collapsed(self):
        records = (record(1), record(2), record(3, "e" * 64))

        summary = summarize_conditions(records)[0]

        self.assertEqual("unstable", summary.status)
        self.assertIsNone(summary.output_sha256)
        self.assertIsNone(summary.exact_payload_rate)
        self.assertIsNone(summary.structural_compliance)
        self.assertEqual(("a" * 64, "a" * 64, "e" * 64), summary.output_hashes)

    def test_differing_output_is_unstable_even_when_output_metadata_also_differs(self):
        records = (record(1), record(2), record(3, "e" * 64, eval_count=26))

        summary = summarize_conditions(records)[0]

        self.assertEqual("unstable", summary.status)
        self.assertEqual(("repeat output hashes differ",), summary.reasons)

    def test_missing_or_explicitly_blocked_repeats_are_blocked_without_imputation(self):
        for records in (
            (record(1), record(2)),
            (record(1), record(2), record(3, status="blocked")),
        ):
            with self.subTest(records=len(records)):
                summary = summarize_conditions(records)[0]
                self.assertEqual("blocked", summary.status)
                self.assertIsNone(summary.exact_payload_rate)
                self.assertIsNone(summary.output_sha256)

    def test_engine_or_host_fingerprint_mismatch_blocks_repeatability(self):
        cases = (
            (record(1), record(2, engine="0.41.0"), record(3)),
            (record(1), record(2, host="sha256:" + "f" * 64), record(3)),
        )
        for records in cases:
            with self.subTest():
                summary = summarize_conditions(records)[0]
                self.assertEqual("blocked", summary.status)
                self.assertTrue(summary.reasons)

    def test_observed_not_observed_and_mixed_rules_follow_frozen_definitions(self):
        observed = {item.hypothesis_id: item for item in adjudicate_hypotheses(summary_matrix("observed"))}
        not_observed = {item.hypothesis_id: item for item in adjudicate_hypotheses(summary_matrix("not_observed"))}
        mixed = {item.hypothesis_id: item for item in adjudicate_hypotheses(summary_matrix("mixed"))}

        self.assertEqual({"observed"}, {item.status for item in observed.values()})
        self.assertEqual({"not observed"}, {item.status for item in not_observed.values()})
        self.assertEqual("mixed", mixed["H1"].status)
        self.assertEqual("mixed", mixed["H2"].status)
        self.assertEqual("mixed", mixed["H3"].status)
        self.assertEqual("mixed", mixed["H4"].status)
        self.assertEqual("observed", mixed["H5"].status)

    def test_any_blocked_condition_makes_each_dependent_hypothesis_partial(self):
        summaries = list(summary_matrix("observed"))
        summaries[4] = dataclasses.replace(
            summaries[4],
            status="blocked",
            output_sha256=None,
            exact_response=None,
            exact_payload_rate=None,
            structural_compliance=None,
            reasons=("missing replicate",),
        )

        results = adjudicate_hypotheses(tuple(summaries))

        self.assertEqual({"[PARTIAL]"}, {item.status for item in results})

    def test_partial_hypotheses_retain_every_available_comparison(self):
        summaries = list(summary_matrix("observed"))
        summaries[0] = dataclasses.replace(
            summaries[0],
            status="unstable",
            output_sha256=None,
            exact_response=None,
            exact_payload_rate=None,
            structural_compliance=None,
            reasons=("repeat output hashes differ",),
        )

        results = {item.hypothesis_id: item for item in adjudicate_hypotheses(tuple(summaries))}

        self.assertEqual("[PARTIAL]", results["H1"].status)
        self.assertEqual(11, len(results["H1"].details))
        self.assertEqual("[PARTIAL]", results["H2"].status)
        self.assertEqual(11, len(results["H2"].details))
        self.assertEqual("[PARTIAL]", results["H3"].status)
        self.assertEqual(2, len(results["H3"].details))
        self.assertEqual(6, len(results["H3"].details[1]["comparisons"]))
        self.assertEqual("[PARTIAL]", results["H5"].status)
        self.assertEqual(11, len(results["H5"].details))

    def test_results_jsonl_is_canonical_and_sorted_by_frozen_factor_order(self):
        records = [
            record(3),
            record(1),
            record(2),
        ]

        rendered = render_results_jsonl(records)
        decoded = [json.loads(line) for line in rendered.decode().splitlines()]

        self.assertTrue(rendered.endswith(b"\n"))
        self.assertEqual([1, 2, 3], [item["condition"]["replicate"] for item in decoded])
        self.assertNotIn(b": ", rendered)

    def test_report_contains_cell_table_paired_differences_and_required_terminology(self):
        summaries = summary_matrix("observed")
        hypotheses = adjudicate_hypotheses(summaries)

        report = render_report(summaries, hypotheses)

        self.assertIn("pilot copy", report)
        self.assertIn("answers-present", report)
        self.assertIn("answers-withheld", report)
        self.assertIn("## Study status", report)
        self.assertIn("72 run bundles", report)
        self.assertIn("24 condition cells", report)
        self.assertIn("24 repeatable", report)
        self.assertIn("0 unstable", report)
        self.assertIn("0 blocked", report)
        self.assertIn("## Condition cells", report)
        self.assertIn("| Size | Weight | Task | Envelope |", report)
        self.assertIn("## Paired differences", report)
        self.assertIn("exact_payload_difference", report)
        self.assertIn("H1", report)
        self.assertIn("observed", report)

    def test_report_preserves_unstable_runs_rule_families_and_model_provenance(self):
        records = (record(1), record(2), record(3, "e" * 64))
        summaries = summarize_conditions(records)
        hypotheses = adjudicate_hypotheses(summaries)
        rules = (RuleSpec(1, "identity", "copy", "identity", "text"),)
        metadata = (
            {
                "slot_id": "smollm2-135m-base-q8_0",
                "repo_id": "HuggingFaceTB/SmolLM2-135M",
                "source_revision": "1" * 40,
                "parameter_count": 134515008,
                "ollama_digest": "c" * 64,
                "template_sha256": "d" * 64,
                "default_stops": [],
                "observed_at": "2026-12-01T00:00:00Z",
            },
        )

        report = render_report(
            summaries,
            hypotheses,
            records=records,
            rules=rules,
            model_metadata=metadata,
        )

        self.assertIn("## Unstable replicate outcomes", report)
        self.assertIn("e" * 64, report)
        self.assertIn("## Exact accuracy by rule family", report)
        self.assertIn("## Model sources and supplemental runtime metadata", report)
        self.assertIn("134515008", report)
        self.assertIn("voices-lab.score.v2", report)


if __name__ == "__main__":
    unittest.main()
