from __future__ import annotations

import dataclasses
import importlib
import json
import unittest

from voices_lab.evolution2.types import (
    ConditionReferenceV2,
    RunConditionV2,
    SelectionDecisionV2,
)
from voices_lab.types import RuleSpec


FAMILIES = (
    ("Llama", "llama-small", "llama-medium"),
    ("Qwen", "qwen-small", "qwen-medium"),
    ("Gemma", "gemma-small", "gemma-medium"),
)
SENTENCES = ("T01", "T02", "T03", "T04", "T05")


def condition(
    slot: str,
    replicate: int,
    *,
    stage: str = "stage_a",
    sentence: str = "T01",
    mode: str = "direct_compute",
) -> RunConditionV2:
    return RunConditionV2(
        experiment_id="evolution_2",
        stage=stage,
        model_slot_id=slot,
        sentence_id=sentence,
        rule_catalog="voices_v1" if sentence == "E1" else "voices_v2",
        prompt_mode=mode,
        replicate=replicate,
    )


def run_records(
    slot: str,
    family: str,
    tier: str,
    *,
    stage: str = "stage_a",
    sentence: str = "T01",
    mode: str = "direct_compute",
    payload: float = 0.25,
    recall: float = 0.75,
    structural: bool = True,
    exact: bool = False,
    hashes: tuple[str, ...] = ("a" * 64, "a" * 64, "a" * 64),
    count: int = 3,
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for replicate in range(1, count + 1):
        score = {
            "exact_response": exact,
            "exact_payload_rate": payload,
            "label_recall_rate": recall,
            "structural_compliance": structural,
            "stop_compliance": True,
            "exact_labels": [1, 2] if payload else [],
        }
        records.append(
            {
                "run_id": f"run-{stage}-{slot}-{sentence}-{mode}-{replicate}",
                "verified": True,
                "condition": condition(
                    slot,
                    replicate,
                    stage=stage,
                    sentence=sentence,
                    mode=mode,
                ),
                "model": {"slot_id": slot, "family": family, "tier": tier},
                "receipt_sha256": f"{replicate:x}" * 64,
                "response_sha256": hashes[replicate - 1],
                "score_sha256": "b" * 64,
                "score": score,
                "runtime": {
                    "engine_version": "0.40.19",
                    "execution_fingerprint": "sha256:" + "c" * 64,
                    "model_digest": "d" * 64,
                    "prompt_sha256": "e" * 64,
                    "done_reason": "stop",
                    "prompt_eval_count": 100,
                    "eval_count": 50,
                },
                "request": {"raw": False, "options": {"seed": 33}},
            }
        )
    return records


def selections(*, blocked_family: str | None = None) -> tuple[SelectionDecisionV2, ...]:
    result = []
    for family, small, medium in FAMILIES:
        blocked = family == blocked_family
        result.append(
            SelectionDecisionV2(
                family=family,
                status="blocked" if blocked else "selected",
                selected_slot_id=None if blocked else small,
                small_slot_id=small,
                medium_slot_id=medium,
                label_recall_min=0.9,
                exact_payload_min=0.25,
                source_run_ids=(f"source-{family}",),
                source_receipt_sha256=("1" * 64,),
                source_response_sha256=("2" * 64,),
                source_score_sha256=("3" * 64,),
                reason="fixture",
            )
        )
    return tuple(result)


def summary(
    reporting,
    *,
    stage: str,
    slot: str,
    family: str,
    tier: str,
    sentence: str,
    mode: str,
    payload: float,
    recall: float,
    structural: bool,
    exact: bool = False,
    status: str = "repeatable",
):
    hashes = ("a" * 64,) * 3
    return reporting.ConditionSummaryV2(
        stage=stage,
        model_slot_id=slot,
        family=family,
        tier=tier,
        sentence_id=sentence,
        rule_catalog="voices_v1" if sentence == "E1" else "voices_v2",
        prompt_mode=mode,
        status=status,
        source_kind="executed",
        replicates=(1, 2, 3),
        run_ids=("r1", "r2", "r3"),
        output_hashes=hashes,
        score_hashes=("b" * 64,) * 3,
        exact_response=exact if status == "repeatable" else None,
        exact_payload_rate=payload if status == "repeatable" else None,
        label_recall_rate=recall if status == "repeatable" else None,
        structural_compliance=structural if status == "repeatable" else None,
        stop_compliance=True if status == "repeatable" else None,
        exact_labels=(1, 2) if status == "repeatable" else (),
        reasons=() if status == "repeatable" else ("fixture unavailable",),
    )


def complete_summaries(reporting, direction: str):
    if direction not in {"observed", "not observed", "mixed"}:
        raise AssertionError(direction)
    result = []
    for family_index, (family, small, medium) in enumerate(FAMILIES):
        for tier, slot in (("small", small), ("medium", medium)):
            direct_payload = 0.20 + (0.05 if tier == "medium" else 0.0)
            direct_structural = tier == "medium"
            if direction == "not observed":
                direct_payload = 0.30 - (0.05 if tier == "medium" else 0.0)
                direct_structural = tier == "small"
            elif direction == "mixed" and family_index == 1:
                direct_payload = 0.30 - (0.05 if tier == "medium" else 0.0)
                direct_structural = tier == "small"
            for sentence in ("E1", "T01"):
                result.append(
                    summary(
                        reporting,
                        stage="stage_a",
                        slot=slot,
                        family=family,
                        tier=tier,
                        sentence=sentence,
                        mode="direct_compute",
                        payload=direct_payload,
                        recall=0.8,
                        structural=direct_structural,
                    )
                )
                copy_delta = 0.10
                if direction == "not observed" or (direction == "mixed" and family_index == 0):
                    copy_delta = -0.10
                result.append(
                    summary(
                        reporting,
                        stage="stage_a",
                        slot=slot,
                        family=family,
                        tier=tier,
                        sentence=sentence,
                        mode="copy_control",
                        payload=direct_payload + copy_delta,
                        recall=0.8,
                        structural=direct_structural,
                    )
                )
        for sentence_index, sentence in enumerate(SENTENCES):
            direct_payload = 0.20
            direct_recall = 0.70
            direct_structural = False
            result.append(
                summary(
                    reporting,
                    stage="stage_b",
                    slot=small,
                    family=family,
                    tier="small",
                    sentence=sentence,
                    mode="direct_compute",
                    payload=direct_payload,
                    recall=direct_recall,
                    structural=direct_structural,
                    exact=direction == "observed" and family_index == 0 and sentence_index < 4,
                )
            )
            scaffold_delta = 0.10
            one_shot_delta = 0.10
            scaffold_structural = True
            if direction == "not observed":
                scaffold_delta = -0.10
                one_shot_delta = -0.10
                scaffold_structural = False
                direct_structural = True
            elif direction == "mixed" and sentence_index == 0:
                scaffold_delta = -0.10
                one_shot_delta = -0.10
            result.append(
                summary(
                    reporting,
                    stage="stage_b",
                    slot=small,
                    family=family,
                    tier="small",
                    sentence=sentence,
                    mode="label_scaffold",
                    payload=direct_payload,
                    recall=direct_recall + scaffold_delta,
                    structural=scaffold_structural,
                )
            )
            result.append(
                summary(
                    reporting,
                    stage="stage_b",
                    slot=small,
                    family=family,
                    tier="small",
                    sentence=sentence,
                    mode="one_shot_transfer",
                    payload=direct_payload + one_shot_delta,
                    recall=direct_recall,
                    structural=False,
                )
            )
    return tuple(result)


class EvolutionTwoReportingTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.evolution2.reporting")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.evolution2.reporting is missing: {exc}")

    def test_summaries_pin_repeatable_unstable_blocked_and_referenced_cells(self) -> None:
        reporting = self.api()
        repeatable = reporting.summarize_conditions_v2(
            run_records("llama-small", "Llama", "small"), ()
        )[0]
        unstable_records = run_records(
            "llama-small",
            "Llama",
            "small",
            hashes=("a" * 64, "a" * 64, "f" * 64),
        )
        unstable_records[2]["runtime"]["done_reason"] = "length"
        unstable_records[2]["runtime"]["eval_count"] = 51
        unstable = reporting.summarize_conditions_v2(unstable_records, ())[0]
        blocked = reporting.summarize_conditions_v2(
            run_records("llama-small", "Llama", "small", count=2), ()
        )[0]

        source = run_records("llama-small", "Llama", "small")
        references = tuple(
            ConditionReferenceV2(
                condition=dataclasses.replace(record["condition"], stage="stage_b"),
                source_stage="stage_a",
                source_run_id=str(record["run_id"]),
                receipt_sha256=str(record["receipt_sha256"]),
                response_sha256=str(record["response_sha256"]),
                score_sha256=str(record["score_sha256"]),
            )
            for record in source
        )
        referenced = next(
            item
            for item in reporting.summarize_conditions_v2(source, references)
            if item.stage == "stage_b"
        )

        self.assertEqual("repeatable", repeatable.status)
        self.assertEqual("unstable", unstable.status)
        self.assertEqual(("a" * 64, "a" * 64, "f" * 64), unstable.output_hashes)
        self.assertEqual("blocked", blocked.status)
        self.assertEqual("referenced", referenced.source_kind)
        self.assertEqual(tuple(record["run_id"] for record in source), referenced.run_ids)

    def test_h1_through_h4_cover_observed_not_observed_and_mixed(self) -> None:
        reporting = self.api()
        for direction in ("observed", "not observed", "mixed"):
            with self.subTest(direction=direction):
                results = {
                    item.hypothesis_id: item.status
                    for item in reporting.adjudicate_hypotheses_v2(
                        complete_summaries(reporting, direction), selections()
                    )
                }
                self.assertEqual(
                    {"H1": direction, "H2": direction, "H3": direction, "H4": direction},
                    {key: results[key] for key in ("H1", "H2", "H3", "H4")},
                )

    def test_h1_through_h4_partial_and_blocked_retain_available_differences(self) -> None:
        reporting = self.api()
        values = list(complete_summaries(reporting, "observed"))
        for index, item in enumerate(values):
            if item.stage == "stage_a" and item.model_slot_id == "llama-small" and item.sentence_id == "E1" and item.prompt_mode == "copy_control":
                values[index] = dataclasses.replace(
                    item,
                    status="unstable",
                    exact_payload_rate=None,
                    label_recall_rate=None,
                    structural_compliance=None,
                    exact_response=None,
                    reasons=("repeat output hashes differ",),
                )
            if item.stage == "stage_a" and item.model_slot_id == "llama-medium" and item.sentence_id == "T01" and item.prompt_mode == "direct_compute":
                values[index] = dataclasses.replace(item, status="blocked", exact_payload_rate=None, label_recall_rate=None, structural_compliance=None, exact_response=None, reasons=("missing",))
            if item.stage == "stage_b" and item.model_slot_id == "llama-small" and item.sentence_id == "T01" and item.prompt_mode == "direct_compute":
                values[index] = dataclasses.replace(item, status="blocked", exact_payload_rate=None, label_recall_rate=None, structural_compliance=None, exact_response=None, reasons=("missing",))

        partial = {
            item.hypothesis_id: item
            for item in reporting.adjudicate_hypotheses_v2(tuple(values), selections())
        }
        self.assertEqual({"[PARTIAL]"}, {partial[key].status for key in ("H1", "H2", "H3", "H4")})
        self.assertEqual(10, len(partial["H1"].details))
        self.assertEqual(2, len(partial["H2"].details))
        self.assertEqual(14, len(partial["H3"].details))
        self.assertEqual(14, len(partial["H4"].details))

        blocked = reporting.adjudicate_hypotheses_v2((), selections())
        self.assertEqual({"[BLOCKED]"}, {item.status for item in blocked})

    def test_h5_four_of_five_complete_failure_partial_and_blocked(self) -> None:
        reporting = self.api()
        observed = {item.hypothesis_id: item for item in reporting.adjudicate_hypotheses_v2(complete_summaries(reporting, "observed"), selections())}
        failed = {item.hypothesis_id: item for item in reporting.adjudicate_hypotheses_v2(complete_summaries(reporting, "not observed"), selections())}
        incomplete = tuple(
            item
            for item in complete_summaries(reporting, "not observed")
            if not (item.stage == "stage_b" and item.sentence_id == "T05" and item.prompt_mode == "direct_compute")
        )
        partial = {item.hypothesis_id: item for item in reporting.adjudicate_hypotheses_v2(incomplete, selections())}
        no_evaluable = tuple(item for item in incomplete if not (item.stage == "stage_b" and item.prompt_mode == "direct_compute"))
        blocked = {item.hypothesis_id: item for item in reporting.adjudicate_hypotheses_v2(no_evaluable, selections())}

        self.assertEqual("observed", observed["H5"].status)
        self.assertEqual("not observed", failed["H5"].status)
        self.assertEqual("[PARTIAL]", partial["H5"].status)
        self.assertEqual("[BLOCKED]", blocked["H5"].status)

    def test_results_and_report_preserve_counts_hashes_rule_families_and_unstable_outcomes(self) -> None:
        reporting = self.api()
        records = run_records("llama-small", "Llama", "small")
        rendered = reporting.render_results_jsonl_v2(tuple(reversed(records)), ())
        decoded = [json.loads(line) for line in rendered.decode().splitlines()]
        self.assertTrue(rendered.endswith(b"\n"))
        self.assertEqual([1, 2, 3], [item["condition"]["replicate"] for item in decoded])

        summaries = list(complete_summaries(reporting, "observed"))
        unstable = dataclasses.replace(
            summaries[0],
            status="unstable",
            output_hashes=("a" * 64, "a" * 64, "f" * 64),
            exact_response=None,
            exact_payload_rate=None,
            label_recall_rate=None,
            structural_compliance=None,
            stop_compliance=None,
            reasons=("repeat output hashes differ",),
        )
        summaries[0] = unstable
        hypotheses = reporting.adjudicate_hypotheses_v2(tuple(summaries), selections())
        report = reporting.render_report_v2(
            tuple(summaries),
            hypotheses,
            selections=selections(),
            rules=(RuleSpec(1, "identity", "copy", "identity", "text"),),
            model_metadata=({"slot_id": "llama-small", "repository_id": "official/repo"},),
        )

        for phrase in (
            "## Study status",
            "executed conditions",
            "## Condition cells",
            "## Paired differences",
            "## Selection source hashes",
            "## Exact accuracy by rule family",
            "## Unstable replicate outcomes",
            "copy gap",
            "scaffold",
            "one-shot",
            "official/repo",
            "f" * 64,
        ):
            self.assertIn(phrase, report)
        self.assertNotIn("encoder collapse", report.lower())
        self.assertNotIn("retry-loop dos", report.lower())

    def test_blocked_attempt_is_labeled_as_attempt_in_results(self) -> None:
        reporting = self.api()
        record = run_records("gemma-medium", "Gemma", "medium", count=1)[0]
        record.update(
            status="blocked",
            score=None,
            attempt={"schema": "voices-lab.attempt.v2", "reason_code": "prediction_aborted_token_repeat_limit"},
        )

        decoded = json.loads(reporting.render_results_jsonl_v2((record,), ()).decode())

        self.assertEqual("attempt", decoded["record_type"])
        self.assertEqual("blocked", decoded["status"])


if __name__ == "__main__":
    unittest.main()
