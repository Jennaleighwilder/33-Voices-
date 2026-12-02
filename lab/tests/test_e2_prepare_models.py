from __future__ import annotations

import dataclasses
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from unittest import mock

from voices_lab.evolution2.config import load_experiment_v2


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "lab" / "scripts" / "prepare_models.py"
EXPERIMENT = ROOT / "lab" / "experiments" / "evolution_2.json"
SCRATCH_ROOT = PurePosixPath(
    "/private/tmp/model-build-scratch/voices-lab-e2.ABC123"
)
GIB = 1024**3
_PREPARE_MODELS = None


class Evolution2ModelPreparationTests(unittest.TestCase):
    def api(self):
        global _PREPARE_MODELS
        if _PREPARE_MODELS is not None:
            return _PREPARE_MODELS
        spec = importlib.util.spec_from_file_location("prepare_models_e2", SCRIPT)
        if spec is None or spec.loader is None:
            self.fail("could not load model preparation script")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        _PREPARE_MODELS = module
        return module

    def experiment(self):
        return load_experiment_v2(EXPERIMENT)

    def fake_fetch(self, repo_id: str) -> dict[str, object]:
        repositories = [model.repository_id for model in self.experiment().models]
        index = repositories.index(repo_id) + 1
        return {
            "sha": format(index, "x") * 40,
            "siblings": [
                {
                    "rfilename": "model-00001-of-00001.safetensors",
                    "lfs": {"sha256": str(index) * 64, "size": index * GIB},
                },
                {
                    "rfilename": "pytorch_model.bin",
                    "lfs": {"sha256": "a" * 64, "size": index * GIB},
                },
                {"rfilename": "config.json"},
            ],
        }

    def resolved_manifest(self):
        api = self.api()
        return api.resolve_manifest_for_panel(
            self.experiment().models,
            fetch_model=self.fake_fetch,
            resolve_git=lambda _url: "f" * 40,
        )

    def test_resolves_the_exact_frozen_panel_and_only_hashed_safetensors(self) -> None:
        manifest = self.resolved_manifest()

        self.assertEqual(
            [
                (
                    model.slot_id,
                    model.repository_id,
                    model.runtime_name,
                )
                for model in self.experiment().models
            ],
            [
                (model.slot_id, model.repo_id, model.runtime_name)
                for model in manifest.models
            ],
        )
        self.assertEqual(6, len(manifest.models))
        self.assertTrue(all(model.quantization == "Q8_0" for model in manifest.models))
        self.assertTrue(
            all(
                tuple(item.path for item in model.source_files)
                == ("model-00001-of-00001.safetensors",)
                for model in manifest.models
            )
        )

    def test_plan_uses_q8_and_excludes_every_unused_weight_format(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()

        steps = api.plan_build(
            manifest,
            api.required_free_bytes(manifest),
            SCRATCH_ROOT,
        )
        self.assertEqual(6, len(steps))
        for step in steps:
            flat = tuple(token for command in step.commands for token in command)
            self.assertIn("Q8_0", flat)
            for pattern in api.UNUSED_WEIGHT_FORMATS:
                self.assertIn(pattern, flat)
            self.assertNotIn("ollama rm", " ".join(flat))

    def test_plan_builds_largest_sources_first_to_bound_peak_disk_use(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()

        steps = api.plan_build(
            manifest,
            api.required_free_bytes(manifest),
            SCRATCH_ROOT,
        )
        source_bytes = {
            model.slot_id: sum(item.size for item in model.source_files)
            for model in manifest.models
        }

        self.assertEqual(
            sorted(source_bytes.values(), reverse=True),
            [source_bytes[step.slot_id] for step in steps],
        )

    def test_disk_preflight_scales_from_largest_source_plus_conversion_overhead(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        largest_source = 6 * GIB
        required = largest_source * api.CONVERSION_WORKING_SET_MULTIPLIER + api.CONVERSION_OVERHEAD_BYTES

        self.assertEqual(required, api.required_free_bytes(manifest))
        with self.assertRaisesRegex(api.InsufficientDiskSpace, str(required)):
            api.plan_build(manifest, required - 1, SCRATCH_ROOT)
        self.assertEqual(6, len(api.plan_build(manifest, required, SCRATCH_ROOT)))

    def test_plan_refuses_any_nonofficial_panel_substitution(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        substituted = dataclasses.replace(
            manifest,
            models=(
                dataclasses.replace(manifest.models[0], repo_id="attacker/substitute"),
                *manifest.models[1:],
            ),
        )

        with self.assertRaisesRegex(ValueError, "official model slots"):
            api.plan_build(
                substituted,
                api.required_free_bytes(substituted),
                SCRATCH_ROOT,
            )

    def test_panel_cli_requires_the_frozen_experiment(self) -> None:
        api = self.api()
        panel = api.load_panel("evolution_2", EXPERIMENT)
        self.assertEqual(tuple(self.experiment().models), panel)

        with self.assertRaisesRegex(ValueError, "requires --experiment"):
            api.load_panel("evolution_2", None)
        with tempfile.TemporaryDirectory() as temporary:
            changed = Path(temporary) / "changed.json"
            value = json.loads(EXPERIMENT.read_text(encoding="utf-8"))
            value["models"][0]["runtime_name"] = "voices-lab/substitute"
            changed.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "official Evolution 2 panel"):
                api.load_panel("evolution_2", changed)

    def test_dry_run_accepts_exact_scratch_root_and_host_environment(self) -> None:
        api = self.api()
        with mock.patch.dict(
            api.os.environ,
            {"VOICES_LAB_SSH_TARGET": "test-host"},
            clear=False,
        ):
            args = api._parse_args(
                [
                    "dry-run",
                    "--panel",
                    "evolution_2",
                    "--manifest",
                    "source.json",
                    "--scratch-root",
                    str(SCRATCH_ROOT),
                ]
            )

        self.assertEqual("test-host", args.ssh_host)
        self.assertEqual(SCRATCH_ROOT, args.scratch_root)

    def test_resume_capacity_credits_preserved_exact_scratch_bytes(self) -> None:
        api = self.api()
        commands: list[tuple[str, ...]] = []

        allocated = api._remote_allocated_bytes(
            "test-host",
            SCRATCH_ROOT,
            "evolution_2",
            run_remote=lambda _host, command: (
                commands.append(tuple(command))
                or f"1400000\t{SCRATCH_ROOT}\n"
            ),
        )

        self.assertEqual(1_400_000 * 1024, allocated)
        self.assertEqual([("du", "-sk", str(SCRATCH_ROOT))], commands)
        with self.assertRaisesRegex(ValueError, "scratch root"):
            api._remote_allocated_bytes(
                "test-host",
                PurePosixPath("/private/tmp/not-owned"),
                "evolution_2",
                run_remote=lambda _host, _command: "1\t/private/tmp/not-owned\n",
            )

    def test_partial_resume_builds_only_selected_official_slots(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        selected = frozenset(
            {
                "qwen2.5-3b-instruct-q8_0",
                "gemma-3-1b-it-q8_0",
            }
        )
        completed_model = next(
            model for model in manifest.models if model.slot_id == "gemma-3-4b-it-q8_0"
        )
        completed = api.BuildReceipt(
            slot_id=completed_model.slot_id,
            runtime_name=completed_model.runtime_name,
            source_revision=completed_model.source_revision,
            source_file_hashes=tuple(
                (item.path, item.sha256) for item in completed_model.source_files
            ),
            converter_revision=manifest.converter_revision,
            gguf_sha256="a" * 64,
            ollama_digest="b" * 64,
            quantization="Q8_0",
        )
        built: list[str] = []
        cleaned: list[PurePosixPath] = []

        def build_one(step):
            built.append(step.slot_id)
            model = next(model for model in manifest.models if model.slot_id == step.slot_id)
            return api.BuildReceipt(
                slot_id=model.slot_id,
                runtime_name=model.runtime_name,
                source_revision=model.source_revision,
                source_file_hashes=tuple(
                    (item.path, item.sha256) for item in model.source_files
                ),
                converter_revision=manifest.converter_revision,
                gguf_sha256="c" * 64,
                ollama_digest="d" * 64,
                quantization="Q8_0",
            )

        inventory = api.execute_build(
            manifest,
            api.required_free_bytes(manifest),
            SCRATCH_ROOT,
            build_one=build_one,
            cleanup=cleaned.append,
            completed_receipts=(completed,),
            selected_slots=selected,
        )

        self.assertEqual(
            {
                "gemma-3-4b-it-q8_0",
                "qwen2.5-3b-instruct-q8_0",
                "gemma-3-1b-it-q8_0",
            },
            {receipt.slot_id for receipt in inventory.receipts},
        )
        self.assertEqual(
            [
                step.slot_id
                for step in api.plan_build(
                    manifest,
                    api.required_free_bytes(manifest),
                    SCRATCH_ROOT,
                )
                if step.slot_id in selected
            ],
            built,
        )
        self.assertEqual(
            [SCRATCH_ROOT / slot_id for slot_id in built],
            cleaned,
        )

        with self.assertRaisesRegex(ValueError, "unknown selected model slots"):
            api.execute_build(
                manifest,
                api.required_free_bytes(manifest),
                SCRATCH_ROOT,
                build_one=build_one,
                cleanup=cleaned.append,
                selected_slots=frozenset({"not-an-official-slot"}),
            )

    def test_partial_resume_cli_accepts_repeatable_official_slots(self) -> None:
        api = self.api()
        args = api._parse_args(
            [
                "resume",
                "--panel",
                "evolution_2",
                "--manifest",
                "source.json",
                "--ssh-host",
                "test-host",
                "--receipts-dir",
                "receipts",
                "--completed-manifest",
                "completed.json",
                "--scratch-root",
                str(SCRATCH_ROOT),
                "--only-slot",
                "qwen2.5-3b-instruct-q8_0",
                "--only-slot",
                "gemma-3-1b-it-q8_0",
            ]
        )

        self.assertEqual(
            ["qwen2.5-3b-instruct-q8_0", "gemma-3-1b-it-q8_0"],
            args.only_slots,
        )

    def test_partial_resume_preflight_uses_largest_selected_source(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        selected = frozenset(
            {
                "qwen2.5-1.5b-instruct-q8_0",
                "qwen2.5-3b-instruct-q8_0",
            }
        )
        selected_largest = max(
            sum(source.size for source in model.source_files)
            for model in manifest.models
            if model.slot_id in selected
        )
        required = (
            selected_largest * api.CONVERSION_WORKING_SET_MULTIPLIER
            + api.CONVERSION_OVERHEAD_BYTES
        )

        self.assertEqual(required, api.required_free_bytes(manifest, selected))
        with self.assertRaisesRegex(api.InsufficientDiskSpace, str(required)):
            api.plan_build(manifest, required - 1, SCRATCH_ROOT, selected)
        self.assertEqual(
            6,
            len(api.plan_build(manifest, required, SCRATCH_ROOT, selected)),
        )

    def test_remote_execution_refuses_preexisting_runtime_name(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        existing = manifest.models[0].runtime_name

        def run_remote(_host, command, *, input_text=None):
            del input_text
            if tuple(command)[0] == "curl":
                return json.dumps(
                    {"models": [{"name": existing + ":latest", "digest": "sha256:" + "c" * 64}]}
                )
            return ""

        with self.assertRaisesRegex(ValueError, "already exist"):
            api.execute_remote(
                manifest,
                "test-host",
                api.required_free_bytes(manifest),
                SCRATCH_ROOT,
                Path("receipts"),
                run_remote=run_remote,
                write_receipt=lambda _directory, _receipt: None,
            )

    def test_receipt_captures_template_and_default_stops_before_cleanup(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        events: list[tuple[str, str]] = []
        registered: set[str] = set()

        def run_remote(_host, command, *, input_text=None):
            del input_text
            command = tuple(command)
            if command[:2] == (api.OLLAMA, "create"):
                registered.add(command[2])
            if command[0] == manifest.remote_python and command[1:3] == ("-c", api.CHILD_CLEANUP_CODE):
                events.append(("cleanup", command[4]))
            if command[:4] == ("git", "-C", str(SCRATCH_ROOT / "llama.cpp"), "rev-parse"):
                return manifest.converter_revision + "\n"
            if command[0] == "shasum":
                path = command[-1]
                if path.endswith("model-q8_0.gguf"):
                    return "a" * 64 + "  " + path + "\n"
                model = next(item for item in manifest.models if item.slot_id in path)
                source = next(item for item in model.source_files if path.endswith(item.path))
                return source.sha256 + "  " + path + "\n"
            if command[0] == "curl" and command[-1].endswith("/api/show"):
                return json.dumps(
                    {
                        "details": {"quantization_level": "Q8_0"},
                        "model_info": {"general.parameter_count": 1_000_000_000},
                        "template": "{{ .Prompt }}",
                        "parameters": 'stop "<end>"\nstop "<turn>"',
                    }
                )
            if command[0] == "curl" and command[-1].endswith("/api/tags"):
                return json.dumps(
                    {
                        "models": [
                            {"name": name + ":latest", "digest": "sha256:" + "b" * 64}
                            for name in sorted(registered)
                        ]
                    }
                )
            return ""

        def write_receipt(_directory, receipt):
            events.append(("receipt", receipt.slot_id))

        inventory = api.execute_remote(
            manifest,
            "test-host",
            api.required_free_bytes(manifest),
            SCRATCH_ROOT,
            Path("receipts"),
            run_remote=run_remote,
            write_receipt=write_receipt,
        )

        self.assertEqual(6, len(inventory.receipts))
        for receipt in inventory.receipts:
            self.assertEqual("{{ .Prompt }}", receipt.registered_template)
            self.assertEqual(("<end>", "<turn>"), receipt.default_stops)
            cleanup = ("cleanup", str(SCRATCH_ROOT / receipt.slot_id))
            self.assertLess(events.index(("receipt", receipt.slot_id)), events.index(cleanup))

    def test_converter_checkout_and_cleanup_remain_exactly_guarded(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        commands = api._toolchain_commands(manifest, SCRATCH_ROOT)
        self.assertIn(
            ("git", "-C", str(SCRATCH_ROOT / "llama.cpp"), "checkout", "--detach", "f" * 40),
            commands,
        )
        self.assertIn("not target.is_symlink()", api.CHILD_CLEANUP_CODE)

        called: list[tuple[str, ...]] = []
        target = SCRATCH_ROOT / manifest.models[0].slot_id
        api._cleanup_remote_child(
            manifest,
            "test-host",
            SCRATCH_ROOT,
            target,
            run_remote=lambda _host, command: called.append(tuple(command)) or "",
        )
        self.assertEqual(str(target), called[0][4])
        with self.assertRaisesRegex(ValueError, "owned official model child"):
            api._cleanup_remote_child(
                manifest,
                "test-host",
                SCRATCH_ROOT,
                SCRATCH_ROOT / "not-official",
                run_remote=lambda _host, _command: "",
            )


if __name__ == "__main__":
    unittest.main()
