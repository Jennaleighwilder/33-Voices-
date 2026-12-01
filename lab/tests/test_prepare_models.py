from __future__ import annotations

import dataclasses
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "lab" / "scripts" / "prepare_models.py"
TWELVE_GIB = 12 * 1024**3
SCRATCH_ROOT = PurePosixPath(
    "/private/tmp/model-build-scratch/voices-lab-e1.ABC123"
)
_PREPARE_MODELS = None


class ModelPreparationTests(unittest.TestCase):
    def api(self):
        global _PREPARE_MODELS
        if _PREPARE_MODELS is not None:
            return _PREPARE_MODELS
        if not SCRIPT.is_file():
            self.fail(f"model preparation script is missing: {SCRIPT}")
        spec = importlib.util.spec_from_file_location("prepare_models", SCRIPT)
        if spec is None or spec.loader is None:
            self.fail("could not load model preparation script")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        _PREPARE_MODELS = module
        return _PREPARE_MODELS

    def fake_fetch(self, repo_id: str) -> dict[str, object]:
        index = [item["repo_id"] for item in self.api().OFFICIAL_MODELS].index(repo_id) + 1
        return {
            "sha": format(index, "x") * 40,
            "siblings": [
                {
                    "rfilename": "model.safetensors",
                    "lfs": {
                        "sha256": str(index) * 64,
                        "size": index * 1000,
                    },
                },
                {"rfilename": "config.json"},
            ],
        }

    def resolved_manifest(self):
        api = self.api()
        return api.resolve_manifest(
            fetch_model=self.fake_fetch,
            resolve_git=lambda _url: "f" * 40,
        )

    def test_resolver_freezes_six_official_sources_and_one_converter(self) -> None:
        manifest = self.resolved_manifest()

        self.assertEqual("voices-lab.model-sources.v1", manifest.schema)
        self.assertEqual("https://github.com/ggml-org/llama.cpp.git", manifest.converter_url)
        self.assertEqual("f" * 40, manifest.converter_revision)
        self.assertEqual("0.36.0", manifest.huggingface_hub_version)
        self.assertEqual("3.31.10", manifest.cmake_version)
        self.assertEqual("/opt/homebrew/bin/python3", manifest.remote_python)
        self.assertEqual("3.14.3", manifest.remote_python_version)
        self.assertEqual(6, len(manifest.models))
        self.assertEqual(6, len({model.repo_id for model in manifest.models}))
        self.assertEqual(6, len({model.runtime_name for model in manifest.models}))
        self.assertEqual(
            {
                ("135m", "base"),
                ("135m", "instruct"),
                ("360m", "base"),
                ("360m", "instruct"),
                ("1.7b", "base"),
                ("1.7b", "instruct"),
            },
            {(model.size, model.weight_type) for model in manifest.models},
        )
        for model in manifest.models:
            self.assertTrue(model.repo_id.startswith("HuggingFaceTB/SmolLM2-"))
            self.assertRegex(model.source_revision, r"^[0-9a-f]{40}$")
            self.assertEqual("Q8_0", model.quantization)
            self.assertEqual(1, len(model.source_files))
            self.assertEqual("model.safetensors", model.source_files[0].path)
            self.assertRegex(model.source_files[0].sha256, r"^[0-9a-f]{64}$")
            self.assertEqual("", model.gguf_sha256)
            self.assertEqual("", model.ollama_digest)

    def test_manifest_round_trip_is_canonical_and_strict(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "manifest.json"
            api.write_manifest(path, manifest)
            first = path.read_bytes()
            loaded = api.read_manifest(path)
            api.write_manifest(path, loaded)
            second = path.read_bytes()

        self.assertEqual(first, second)
        self.assertTrue(first.endswith(b"\n"))
        self.assertEqual(manifest, loaded)
        value = json.loads(first)
        value["unexpected"] = True
        with tempfile.TemporaryDirectory() as temporary:
            bad = Path(temporary) / "bad.json"
            bad.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unknown keys"):
                api.read_manifest(bad)

    def test_plan_stops_before_download_when_free_space_is_below_12_gib(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()

        with self.assertRaisesRegex(api.InsufficientDiskSpace, "12 GiB"):
            api.plan_build(manifest, TWELVE_GIB - 1, SCRATCH_ROOT)

    def test_plan_is_sequential_scoped_and_never_removes_existing_models(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()

        steps = api.plan_build(manifest, TWELVE_GIB, SCRATCH_ROOT)

        self.assertEqual(6, len(steps))
        self.assertEqual([model.slot_id for model in manifest.models], [step.slot_id for step in steps])
        self.assertEqual(6, len({step.scratch_path for step in steps}))
        for step in steps:
            self.assertEqual(SCRATCH_ROOT, step.scratch_path.parent)
            self.assertEqual(step.scratch_path, step.cleanup_target)
            flat = "\n".join(" ".join(command) for command in step.commands)
            self.assertNotIn("ollama rm", flat)
            self.assertFalse(any(command[0] == "rm" for command in step.commands))
            self.assertIn(step.runtime_name, flat)
            self.assertIn(step.source_revision, flat)
            self.assertIn(manifest.converter_revision, flat)

    def test_plan_rejects_nonofficial_or_unsafe_slot_ids_before_build_or_cleanup(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        bad_model = dataclasses.replace(manifest.models[0], slot_id="../../outside")
        bad_manifest = dataclasses.replace(
            manifest,
            models=(bad_model, *manifest.models[1:]),
        )

        with self.assertRaisesRegex(ValueError, "official model slots"):
            api.plan_build(bad_manifest, TWELVE_GIB, SCRATCH_ROOT)

    def test_model_creation_uses_ollama_cli_not_gui_launcher(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()

        steps = api.plan_build(manifest, TWELVE_GIB, SCRATCH_ROOT)
        create_commands = [
            command
            for step in steps
            for command in step.commands
            if len(command) >= 2 and command[1] == "create"
        ]

        self.assertEqual(6, len(create_commands))
        self.assertTrue(
            all(
                command[0] == "/Applications/Ollama.app/Contents/Resources/ollama"
                for command in create_commands
            )
        )
        self.assertNotIn(
            "/Applications/Ollama.app/Contents/MacOS/Ollama",
            {command[0] for command in create_commands},
        )

    def test_model_download_excludes_unused_onnx_exports(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()

        steps = api.plan_build(manifest, TWELVE_GIB, SCRATCH_ROOT)
        downloads = [
            command
            for step in steps
            for command in step.commands
            if len(command) >= 2 and command[1] == "download"
        ]

        self.assertEqual(6, len(downloads))
        for command in downloads:
            self.assertIn("--exclude", command)
            self.assertIn("onnx/*", command)

    def test_toolchain_uses_pinned_cmake_from_disposable_venv(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()

        commands = api._toolchain_commands(manifest, SCRATCH_ROOT)
        flattened = [tuple(command) for command in commands]

        self.assertIn(
            (str(SCRATCH_ROOT / "venv" / "bin" / "pip"), "install", "cmake==3.31.10"),
            flattened,
        )
        cmake_commands = [command for command in flattened if command[0].endswith("/bin/cmake")]
        self.assertEqual(2, len(cmake_commands))
        self.assertTrue(all(command[0] == str(SCRATCH_ROOT / "venv" / "bin" / "cmake") for command in cmake_commands))
        self.assertIn(
            (
                "/opt/homebrew/bin/python3",
                "-c",
                "import sys; assert sys.version_info[:3] == (3, 14, 3), sys.version",
            ),
            flattened,
        )
        self.assertIn(
            ("/opt/homebrew/bin/python3", "-m", "venv", str(SCRATCH_ROOT / "venv")),
            flattened,
        )
        self.assertNotIn("git clone", "\n".join(" ".join(command) for command in flattened))
        self.assertIn(
            (
                "git",
                "-C",
                str(SCRATCH_ROOT / "llama.cpp"),
                "fetch",
                "--depth",
                "1",
                "origin",
                manifest.converter_revision,
            ),
            flattened,
        )

    def test_execute_preserves_failed_scratch_and_reports_exact_path(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        built: list[PurePosixPath] = []
        cleaned: list[PurePosixPath] = []

        def fail_first(step):
            built.append(step.scratch_path)
            raise RuntimeError("conversion failed")

        with self.assertRaises(api.BuildFailure) as captured:
            api.execute_build(
                manifest,
                TWELVE_GIB,
                SCRATCH_ROOT,
                build_one=fail_first,
                cleanup=cleaned.append,
            )

        self.assertEqual([SCRATCH_ROOT / manifest.models[0].slot_id], built)
        self.assertEqual([], cleaned)
        self.assertEqual(built[0], captured.exception.scratch_path)
        self.assertIn(str(built[0]), str(captured.exception))

    def test_execute_cleans_only_each_successful_child_and_returns_inventory(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        cleaned: list[PurePosixPath] = []

        def succeed(step):
            model = next(item for item in manifest.models if item.slot_id == step.slot_id)
            return api.BuildReceipt(
                slot_id=step.slot_id,
                runtime_name=step.runtime_name,
                source_revision=step.source_revision,
                source_file_hashes=tuple((item.path, item.sha256) for item in model.source_files),
                converter_revision=manifest.converter_revision,
                gguf_sha256="a" * 64,
                ollama_digest="b" * 64,
                quantization="Q8_0",
                parameter_count=134515008,
                registered_template="{{ .Prompt }}",
                default_stops=(),
            )

        inventory = api.execute_build(
            manifest,
            TWELVE_GIB,
            SCRATCH_ROOT,
            build_one=succeed,
            cleanup=cleaned.append,
        )

        self.assertEqual(6, len(inventory.receipts))
        self.assertTrue(all(item.parameter_count == 134515008 for item in inventory.receipts))
        self.assertTrue(all(item.registered_template == "{{ .Prompt }}" for item in inventory.receipts))
        self.assertTrue(all(item.default_stops == () for item in inventory.receipts))
        self.assertEqual(tuple(SCRATCH_ROOT / model.slot_id for model in manifest.models), tuple(cleaned))
        self.assertTrue(all(path.parent == SCRATCH_ROOT for path in cleaned))
        self.assertEqual(tuple(model.slot_id for model in manifest.models), tuple(item.slot_id for item in inventory.receipts))

    def test_build_receipt_rejects_identity_or_hash_drift(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        model = manifest.models[0]
        step = api.plan_build(manifest, TWELVE_GIB, SCRATCH_ROOT)[0]
        receipt = api.BuildReceipt(
            slot_id=model.slot_id,
            runtime_name=model.runtime_name,
            source_revision=model.source_revision,
            source_file_hashes=(("model.safetensors", model.source_files[0].sha256),),
            converter_revision=manifest.converter_revision,
            gguf_sha256="a" * 64,
            ollama_digest="b" * 64,
            quantization="Q8_0",
        )

        api.validate_receipt(step, receipt, manifest)
        with self.assertRaisesRegex(ValueError, "converter revision"):
            api.validate_receipt(step, dataclasses.replace(receipt, converter_revision="0" * 40), manifest)
        with self.assertRaisesRegex(ValueError, "source file hashes"):
            api.validate_receipt(
                step,
                dataclasses.replace(receipt, source_file_hashes=(("model.safetensors", "0" * 64),)),
                manifest,
            )

        frozen_manifest = dataclasses.replace(
            manifest,
            models=(
                dataclasses.replace(
                    model,
                    gguf_sha256="c" * 64,
                    ollama_digest="d" * 64,
                ),
                *manifest.models[1:],
            ),
        )
        frozen_step = api.plan_build(frozen_manifest, TWELVE_GIB, SCRATCH_ROOT)[0]
        with self.assertRaisesRegex(ValueError, "frozen GGUF"):
            api.validate_receipt(frozen_step, receipt, frozen_manifest)
        with self.assertRaisesRegex(ValueError, "frozen Ollama"):
            api.validate_receipt(
                frozen_step,
                dataclasses.replace(receipt, gguf_sha256="c" * 64),
                frozen_manifest,
            )

    def test_receipt_directory_round_trips_for_resume(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        model = manifest.models[0]
        receipt = api.BuildReceipt(
            slot_id=model.slot_id,
            runtime_name=model.runtime_name,
            source_revision=model.source_revision,
            source_file_hashes=tuple((item.path, item.sha256) for item in model.source_files),
            converter_revision=manifest.converter_revision,
            gguf_sha256="a" * 64,
            ollama_digest="b" * 64,
            quantization="Q8_0",
        )

        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            api._write_receipt_durable(directory, receipt)
            loaded = api._read_receipts(directory)

        self.assertEqual((receipt,), loaded)

    def test_remote_execution_writes_each_receipt_before_exact_cleanup(self) -> None:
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
                        "model_info": {"general.parameter_count": 134515008},
                        "template": "{{ .Prompt }}",
                        "parameters": "",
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
            TWELVE_GIB,
            SCRATCH_ROOT,
            Path("receipts"),
            run_remote=run_remote,
            write_receipt=write_receipt,
        )

        self.assertEqual(6, len(inventory.receipts))
        for model in manifest.models:
            receipt_event = ("receipt", model.slot_id)
            cleanup_event = ("cleanup", str(SCRATCH_ROOT / model.slot_id))
            self.assertLess(events.index(receipt_event), events.index(cleanup_event))
        self.assertEqual(
            {str(SCRATCH_ROOT / model.slot_id) for model in manifest.models},
            {value for event, value in events if event == "cleanup"},
        )

    def test_remote_execution_refuses_an_existing_runtime_name(self) -> None:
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
                TWELVE_GIB,
                SCRATCH_ROOT,
                Path("receipts"),
                run_remote=run_remote,
                write_receipt=lambda _directory, _receipt: None,
            )

    def test_execute_cli_requires_manifest_host_receipts_and_completed_output(self) -> None:
        api = self.api()

        args = api._parse_args(
            [
                "execute",
                "--manifest",
                "source.json",
                "--ssh-host",
                "test-host",
                "--receipts-dir",
                "receipts",
                "--completed-manifest",
                "completed.json",
            ]
        )

        self.assertEqual("execute", args.command)
        self.assertEqual(Path("source.json"), args.manifest)
        self.assertEqual(Path("receipts"), args.receipts_dir)
        self.assertEqual(Path("completed.json"), args.completed_manifest)

        resumed = api._parse_args(
            [
                "resume",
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
            ]
        )
        self.assertEqual("resume", resumed.command)
        self.assertEqual(SCRATCH_ROOT, resumed.scratch_root)

    def test_remote_resume_validates_toolchain_without_reinstalling_it(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        commands = []
        registered = set()

        def run_remote(_host, command, *, input_text=None):
            del input_text
            command = tuple(command)
            commands.append(command)
            if command[:4] == ("git", "-C", str(SCRATCH_ROOT / "llama.cpp"), "rev-parse"):
                return manifest.converter_revision + "\n"
            if command[:2] == (api.OLLAMA, "create"):
                registered.add(command[2])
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
                        "model_info": {"general.parameter_count": 134515008},
                        "template": "{{ .Prompt }}",
                        "parameters": "",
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

        api.execute_remote(
            manifest,
            "test-host",
            TWELVE_GIB,
            SCRATCH_ROOT,
            Path("receipts"),
            run_remote=run_remote,
            write_receipt=lambda _directory, _receipt: None,
            prepare_toolchain=False,
        )

        flattened = "\n".join(" ".join(command) for command in commands)
        self.assertIn("pip check", flattened)
        self.assertIn("llama-quantize", flattened)
        self.assertNotIn(" pip install ", " " + flattened + " ")
        self.assertNotIn(" git init", " " + flattened)
        self.assertNotIn(" git fetch", " " + flattened)

    def test_remote_resume_skips_only_receipted_model_with_matching_live_digest(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()
        first_model = manifest.models[0]
        first_step = api.plan_build(manifest, TWELVE_GIB, SCRATCH_ROOT)[0]
        completed = api.BuildReceipt(
            slot_id=first_model.slot_id,
            runtime_name=first_model.runtime_name,
            source_revision=first_model.source_revision,
            source_file_hashes=tuple(
                (item.path, item.sha256) for item in first_model.source_files
            ),
            converter_revision=manifest.converter_revision,
            gguf_sha256="a" * 64,
            ollama_digest="b" * 64,
            quantization="Q8_0",
        )
        api.validate_receipt(first_step, completed, manifest)
        commands = []
        registered = {first_model.runtime_name: "b" * 64}

        def run_remote(_host, command, *, input_text=None):
            del input_text
            command = tuple(command)
            commands.append(command)
            if command[:4] == ("git", "-C", str(SCRATCH_ROOT / "llama.cpp"), "rev-parse"):
                return manifest.converter_revision + "\n"
            if command[:2] == (api.OLLAMA, "create"):
                registered[command[2]] = "b" * 64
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
                        "model_info": {"general.parameter_count": 134515008},
                        "template": "{{ .Prompt }}",
                        "parameters": "",
                    }
                )
            if command[0] == "curl" and command[-1].endswith("/api/tags"):
                return json.dumps(
                    {
                        "models": [
                            {"name": name + ":latest", "digest": "sha256:" + digest}
                            for name, digest in sorted(registered.items())
                        ]
                    }
                )
            return ""

        inventory = api.execute_remote(
            manifest,
            "test-host",
            TWELVE_GIB,
            SCRATCH_ROOT,
            Path("receipts"),
            run_remote=run_remote,
            write_receipt=lambda _directory, _receipt: None,
            prepare_toolchain=False,
            completed_receipts=(completed,),
        )

        self.assertEqual(tuple(model.slot_id for model in manifest.models), tuple(
            receipt.slot_id for receipt in inventory.receipts
        ))
        model_commands = [
            command
            for command in commands
            if any(first_model.slot_id in argument for argument in command)
        ]
        self.assertEqual([], model_commands)
        self.assertNotIn(
            ("rm", "-rf", "--", str(first_step.cleanup_target)),
            commands,
        )

    def test_remote_resume_rejects_a_converter_checkout_at_the_wrong_commit(self) -> None:
        api = self.api()
        manifest = self.resolved_manifest()

        def run_remote(_host, command, *, input_text=None):
            del input_text
            command = tuple(command)
            if command[0] == "curl":
                return json.dumps({"models": []})
            if command[:4] == ("git", "-C", str(SCRATCH_ROOT / "llama.cpp"), "rev-parse"):
                return "0" * 40 + "\n"
            return ""

        with self.assertRaisesRegex(ValueError, "active converter checkout"):
            api.execute_remote(
                manifest,
                "test-host",
                TWELVE_GIB,
                SCRATCH_ROOT,
                Path("receipts"),
                run_remote=run_remote,
                write_receipt=lambda _directory, _receipt: None,
                prepare_toolchain=False,
            )


if __name__ == "__main__":
    unittest.main()
