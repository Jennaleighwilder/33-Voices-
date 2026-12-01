from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from voices_lab.cli import (
    _design,
    _filter_conditions,
    _inventory_map,
    _model_identities,
    _remote_host_fingerprint,
    _run_exit_code,
    _write_report_outputs,
    build_parser,
    main,
)
from voices_lab.matrix import enumerate_conditions
from voices_lab.runner import RunOutcomeStatus


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = ROOT / "lab" / "experiments" / "evolution_1.json"
MODEL_SOURCES = ROOT / "lab" / "model_sources" / "evolution_1.json"


class CliTests(unittest.TestCase):
    def test_authenticated_execution_fingerprint_depends_on_the_remote_key_not_alias(self):
        completed = SimpleNamespace(
            stdout="256 SHA256:remote-key-material server (ED25519)\n"
        )
        with mock.patch("voices_lab.cli.subprocess.run", return_value=completed):
            first = _remote_host_fingerprint("alias-one")
            second = _remote_host_fingerprint("alias-two")

        self.assertEqual(first, second)
        self.assertRegex(first, r"^sha256:[0-9a-f]{64}$")

    def test_attempt_failure_makes_the_run_command_nonzero(self):
        completed = SimpleNamespace(status=RunOutcomeStatus.COMPLETED)
        failed = SimpleNamespace(status=RunOutcomeStatus.ATTEMPT_FAILED)

        self.assertEqual(0, _run_exit_code((completed,)))
        self.assertEqual(1, _run_exit_code((completed, failed)))

    def test_dry_run_json_returns_72_records_without_private_connection_data(self):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = main(
                [
                    "dry-run",
                    "--json",
                    "--experiment",
                    str(EXPERIMENT),
                    "--model-sources",
                    str(MODEL_SOURCES),
                ]
            )

        records = json.loads(stdout.getvalue())
        self.assertEqual(0, status)
        self.assertEqual(72, len(records))
        self.assertEqual(72, len({item["run_id"] for item in records}))
        rendered = stdout.getvalue().lower()
        self.assertNotIn("operator@", rendered)
        self.assertNotIn("private key", rendered)
        self.assertNotIn("api_token", rendered)
        self.assertEqual("", stderr.getvalue())

    def test_invalid_spec_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as temporary:
            bad = Path(temporary) / "bad.json"
            bad.write_text('{"schema":"wrong"}', encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                status = main(["validate-spec", "--experiment", str(bad)])

        self.assertNotEqual(0, status)
        self.assertIn("error", stderr.getvalue().lower())

    def test_published_experiment_validates_with_its_sealed_rule_catalog(self):
        published = ROOT / "lab" / "published" / "evolution_1" / "experiment.json"
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            status = main(["validate-spec", "--experiment", str(published)])

        self.assertEqual(0, status, stderr.getvalue())

    def test_all_required_commands_exist_and_no_destructive_overwrite_flags_exist(self):
        parser = build_parser()
        help_text = parser.format_help()
        subparsers = next(
            action for action in parser._actions if action.__class__.__name__ == "_SubParsersAction"
        )
        self.assertEqual(
            {"validate-spec", "generate-gold", "inventory-models", "dry-run", "run", "score", "report", "seal", "verify"},
            set(subparsers.choices),
        )
        all_help = help_text + "\n".join(item.format_help() for item in subparsers.choices.values())
        self.assertNotIn("--force", all_help)
        self.assertNotIn("--overwrite", all_help)
        self.assertNotIn("--delete", all_help)
        self.assertNotIn("private-key", all_help)

    def test_run_filters_select_one_explicit_condition(self):
        parser = build_parser()
        args = parser.parse_args(
            [
                "run",
                "--ssh-host",
                "test-host",
                "--model-slot",
                "smollm2-135m-base-q8_0",
                "--task-mode",
                "answers_present",
                "--envelope",
                "raw",
                "--replicate",
                "1",
            ]
        )
        experiment, _rules, _expected = _design(EXPERIMENT)
        identities = _model_identities(MODEL_SOURCES)
        conditions = enumerate_conditions(experiment, _inventory_map(identities))

        selected = _filter_conditions(
            conditions,
            model_slot=args.model_slot,
            task_mode=args.task_mode,
            envelope=args.envelope,
            replicate=args.replicate,
        )

        self.assertEqual(1, len(selected))
        self.assertEqual("smollm2-135m-base-q8_0", selected[0].model_slot_id)
        self.assertEqual("answers_present", selected[0].task_mode)
        self.assertEqual("raw", selected[0].envelope)
        self.assertEqual(1, selected[0].replicate)

    def test_run_filters_reject_an_empty_selection(self):
        experiment, _rules, _expected = _design(EXPERIMENT)
        identities = _model_identities(MODEL_SOURCES)
        conditions = enumerate_conditions(experiment, _inventory_map(identities))

        with self.assertRaisesRegex(ValueError, "selected no conditions"):
            _filter_conditions(
                conditions,
                model_slot="missing-model",
                task_mode=None,
                envelope=None,
                replicate=None,
            )

    def test_report_outputs_require_72_records_and_write_canonical_files(self):
        records = []
        for size in ("135m", "360m", "1.7b"):
            for weight in ("base", "instruct"):
                slot = f"smollm2-{size}-{weight}-q8_0"
                for task in ("answers_present", "answers_withheld"):
                    for envelope in ("raw", "instruction"):
                        output_hash = (size + weight + task + envelope).encode().hex().ljust(64, "0")[:64]
                        for replicate in (1, 2, 3):
                            records.append(
                                {
                                    "run_id": f"run-{len(records) + 1:02d}",
                                    "status": "completed",
                                    "condition": {
                                        "experiment_id": "evolution_1",
                                        "model_slot_id": slot,
                                        "task_mode": task,
                                        "envelope": envelope,
                                        "replicate": replicate,
                                    },
                                    "model": {
                                        "size": size,
                                        "weight_type": weight,
                                        "ollama_digest": "a" * 64,
                                    },
                                    "request": {"options": {"seed": 33}},
                                    "runtime": {
                                        "engine_version": "0.40.19",
                                        "host_fingerprint": "sha256:" + "b" * 64,
                                        "model_digest": "a" * 64,
                                        "prompt_sha256": "c" * 64,
                                        "response_sha256": output_hash,
                                        "done_reason": "stop",
                                        "prompt_eval_count": 10,
                                        "eval_count": 20,
                                    },
                                    "score": {
                                        "exact_response": False,
                                        "label_recall_rate": 0.0,
                                        "exact_payload_rate": 0.0,
                                        "structural_compliance": False,
                                        "stop_compliance": False,
                                    },
                                }
                            )

        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            summary = _write_report_outputs(records, output)
            results = (output / "results.jsonl").read_bytes()
            report = (output / "report.md").read_text(encoding="utf-8")

        self.assertEqual(72, summary["runs"])
        self.assertEqual(24, summary["conditions"])
        self.assertEqual(5, len(summary["hypotheses"]))
        self.assertEqual(72, len(results.splitlines()))
        self.assertIn("# 33 Voices Laboratory — Evolution 1", report)

        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "exactly 72"):
                _write_report_outputs(records[:-1], Path(temporary))

        duplicate = list(records)
        duplicate[-1] = {
            **duplicate[-1],
            "condition": {**duplicate[-1]["condition"], "replicate": 2},
        }
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "replicates"):
                _write_report_outputs(duplicate, Path(temporary))

    def test_seal_refuses_an_incomplete_study_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "report.md").write_text("incomplete\n", encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                status = main(["seal", str(root)])

        self.assertNotEqual(0, status)
        self.assertIn("publication", stderr.getvalue().lower())


if __name__ == "__main__":
    unittest.main()
