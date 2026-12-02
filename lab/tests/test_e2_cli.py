from __future__ import annotations

import importlib
import unittest
from types import SimpleNamespace
from unittest import mock

from voices_lab.evolution2.types import RunConditionV2, SelectionDecisionV2


def decisions(experiment):
    result = []
    for family in ("Llama", "Qwen", "Gemma"):
        small = next(item for item in experiment.models if item.family == family and item.tier == "small")
        medium = next(item for item in experiment.models if item.family == family and item.tier == "medium")
        result.append(
            SelectionDecisionV2(
                family=family,
                status="selected",
                selected_slot_id=small.slot_id,
                small_slot_id=small.slot_id,
                medium_slot_id=medium.slot_id,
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


def inventory(experiment):
    return {
        model.slot_id: {
            "verified": True,
            "slot_id": model.slot_id,
            "family": model.family,
            "tier": model.tier,
            "runtime_name": model.runtime_name,
            "model_identity_sha256": "a" * 64,
            "native_template_sha256": "b" * 64,
            "default_stop_sha256": "c" * 64,
        }
        for model in experiment.models
    }


def stage_a_sources(selected):
    records = []
    for decision in selected:
        assert decision.selected_slot_id is not None
        for mode in ("copy_control", "direct_compute"):
            for replicate in (1, 2, 3):
                records.append(
                    {
                        "run_id": f"source-{decision.family}-{mode}-{replicate}",
                        "verified": True,
                        "condition": RunConditionV2(
                            experiment_id="evolution_2",
                            stage="stage_a",
                            model_slot_id=decision.selected_slot_id,
                            sentence_id="T01",
                            rule_catalog="voices_v2",
                            prompt_mode=mode,
                            replicate=replicate,
                        ),
                        "model": {
                            "slot_id": decision.selected_slot_id,
                            "family": decision.family,
                            "tier": "small",
                        },
                        "receipt_sha256": f"{replicate:x}" * 64,
                        "response_sha256": "d" * 64,
                        "score_sha256": "e" * 64,
                        "score": {
                            "label_recall_rate": 1.0,
                            "exact_payload_rate": 0.5,
                            "structural_compliance": True,
                        },
                    }
                )
    return tuple(records)


class EvolutionTwoCliTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.evolution2.cli")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.evolution2.cli is missing: {exc}")

    def test_exact_command_surface_has_no_destructive_flags(self) -> None:
        cli = self.api()
        parser = cli.build_parser()
        subparsers = next(
            action for action in parser._actions if action.__class__.__name__ == "_SubParsersAction"
        )
        self.assertEqual(
            {
                "validate-spec",
                "generate-gold",
                "inventory-models",
                "dry-run",
                "run",
                "report-stage-a",
                "seal-stage-a",
                "select",
                "report-stage-b",
                "seal-stage-b",
                "publish",
                "verify",
            },
            set(subparsers.choices),
        )
        help_text = "\n".join(parser_.format_help() for parser_ in subparsers.choices.values())
        for forbidden in ("--force", "--overwrite", "--delete", "private-key"):
            self.assertNotIn(forbidden, help_text)

    def test_dry_run_plans_72_stage_a_and_180_stage_b_semantic_conditions(self) -> None:
        cli = self.api()
        design = cli.load_design(cli.DEFAULT_EXPERIMENT)
        model_inventory = inventory(design.experiment)

        stage_a = cli.build_dry_run_plan(design, model_inventory, "stage_a")
        selected = decisions(design.experiment)
        sources = stage_a_sources(selected)
        stage_b = cli.build_dry_run_plan(
            design,
            model_inventory,
            "stage_b",
            selections=selected,
            source_records=sources,
        )

        self.assertEqual(72, len(stage_a["conditions"]))
        self.assertEqual(72, len({item["run_id"] for item in stage_a["conditions"]}))
        self.assertEqual(180, len(stage_b["conditions"]))
        self.assertEqual(18, len(stage_b["references"]))
        self.assertEqual(162, len(stage_b["new_conditions"]))
        rendered = repr(stage_b).lower()
        self.assertNotIn("ssh_host", rendered)
        self.assertNotIn("private key", rendered)

    def test_failed_required_run_makes_command_nonzero(self) -> None:
        cli = self.api()
        with mock.patch.object(cli, "execute_stage", return_value=1):
            status = cli.main(["run", "--stage", "stage_a", "--ssh-host", "test-host"])
        self.assertEqual(1, status)

    def test_canonical_comparison_accepts_serialized_sequence_types(self) -> None:
        cli = self.api()
        self.assertTrue(
            cli._canonical_equal(
                {"exact_labels": (1, 2), "missing_labels": ()},
                {"exact_labels": [1, 2], "missing_labels": []},
            )
        )
        self.assertFalse(cli._canonical_equal({"exact_labels": (1,)}, {"exact_labels": [2]}))

    def test_stage_order_refuses_selection_and_stage_b_before_dependencies(self) -> None:
        publication = importlib.import_module("voices_lab.evolution2.publication")
        with self.assertRaisesRegex(ValueError, "Stage A manifest"):
            publication.require_stage_a_manifest(publication.Path("missing"))
        with self.assertRaisesRegex(ValueError, "selection"):
            publication.require_selection(publication.Path("missing"))


if __name__ == "__main__":
    unittest.main()
