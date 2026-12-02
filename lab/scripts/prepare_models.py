#!/usr/bin/env python3
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from pathlib import Path, PurePosixPath
from typing import Any


SCHEMA = "voices-lab.model-sources.v1"
CONVERTER_URL = "https://github.com/ggml-org/llama.cpp.git"
HUGGINGFACE_HUB_VERSION = "0.36.0"
CMAKE_VERSION = "3.31.10"
REMOTE_PYTHON = "/opt/homebrew/bin/python3"
REMOTE_PYTHON_VERSION = "3.14.3"
MINIMUM_FREE_BYTES = 12 * 1024**3
CONVERSION_WORKING_SET_MULTIPLIER = 3
CONVERSION_OVERHEAD_BYTES = 4 * 1024**3
UNUSED_WEIGHT_FORMATS = (
    "onnx/*",
    "*.bin",
    "*.pt",
    "*.pth",
    "*.gguf",
)
OLLAMA = "/Applications/Ollama.app/Contents/Resources/ollama"
DEFAULT_REMOTE_SCRATCH_PARENT = PurePosixPath("/private/tmp/model-build-scratch")
CHILD_CLEANUP_CODE = (
    "from pathlib import Path; import os, shutil, sys; "
    "root=Path(sys.argv[1]).resolve(strict=True); target=Path(sys.argv[2]); "
    "expected=root/sys.argv[3]; "
    "assert target==expected and not target.is_symlink(); "
    "resolved=target.resolve(strict=True); "
    "assert resolved.parent==root and resolved.stat().st_uid==os.geteuid(); "
    "shutil.rmtree(resolved)"
)
ROOT_CLEANUP_CODE = (
    "from pathlib import Path; import os, shutil, sys; "
    "root=Path(sys.argv[1]); parent=Path(sys.argv[2]).resolve(strict=True); "
    "assert root.parent==Path(sys.argv[2]) and not root.is_symlink(); "
    "resolved=root.resolve(strict=True); "
    "assert resolved.parent==parent and resolved.stat().st_uid==os.geteuid(); "
    "shutil.rmtree(resolved)"
)

OFFICIAL_MODELS = (
    {
        "slot_id": "smollm2-135m-base-q8_0",
        "repo_id": "HuggingFaceTB/SmolLM2-135M",
        "size": "135m",
        "weight_type": "base",
        "runtime_name": "voices-lab/e1-smollm2-135m-base-q8_0",
    },
    {
        "slot_id": "smollm2-135m-instruct-q8_0",
        "repo_id": "HuggingFaceTB/SmolLM2-135M-Instruct",
        "size": "135m",
        "weight_type": "instruct",
        "runtime_name": "voices-lab/e1-smollm2-135m-instruct-q8_0",
    },
    {
        "slot_id": "smollm2-360m-base-q8_0",
        "repo_id": "HuggingFaceTB/SmolLM2-360M",
        "size": "360m",
        "weight_type": "base",
        "runtime_name": "voices-lab/e1-smollm2-360m-base-q8_0",
    },
    {
        "slot_id": "smollm2-360m-instruct-q8_0",
        "repo_id": "HuggingFaceTB/SmolLM2-360M-Instruct",
        "size": "360m",
        "weight_type": "instruct",
        "runtime_name": "voices-lab/e1-smollm2-360m-instruct-q8_0",
    },
    {
        "slot_id": "smollm2-1.7b-base-q8_0",
        "repo_id": "HuggingFaceTB/SmolLM2-1.7B",
        "size": "1.7b",
        "weight_type": "base",
        "runtime_name": "voices-lab/e1-smollm2-1.7b-base-q8_0",
    },
    {
        "slot_id": "smollm2-1.7b-instruct-q8_0",
        "repo_id": "HuggingFaceTB/SmolLM2-1.7B-Instruct",
        "size": "1.7b",
        "weight_type": "instruct",
        "runtime_name": "voices-lab/e1-smollm2-1.7b-instruct-q8_0",
    },
)
EVOLUTION_2_OFFICIAL_MODELS = (
    {
        "slot_id": "llama-3.2-1b-instruct-q8_0",
        "repo_id": "meta-llama/Llama-3.2-1B-Instruct",
        "size": "1b",
        "weight_type": "instruct",
        "runtime_name": "voices-lab/e2-llama-3.2-1b-instruct-q8_0",
    },
    {
        "slot_id": "llama-3.2-3b-instruct-q8_0",
        "repo_id": "meta-llama/Llama-3.2-3B-Instruct",
        "size": "3b",
        "weight_type": "instruct",
        "runtime_name": "voices-lab/e2-llama-3.2-3b-instruct-q8_0",
    },
    {
        "slot_id": "qwen2.5-1.5b-instruct-q8_0",
        "repo_id": "Qwen/Qwen2.5-1.5B-Instruct",
        "size": "1.5b",
        "weight_type": "instruct",
        "runtime_name": "voices-lab/e2-qwen2.5-1.5b-instruct-q8_0",
    },
    {
        "slot_id": "qwen2.5-3b-instruct-q8_0",
        "repo_id": "Qwen/Qwen2.5-3B-Instruct",
        "size": "3b",
        "weight_type": "instruct",
        "runtime_name": "voices-lab/e2-qwen2.5-3b-instruct-q8_0",
    },
    {
        "slot_id": "gemma-3-1b-it-q8_0",
        "repo_id": "google/gemma-3-1b-it",
        "size": "1b",
        "weight_type": "instruct",
        "runtime_name": "voices-lab/e2-gemma-3-1b-it-q8_0",
    },
    {
        "slot_id": "gemma-3-4b-it-q8_0",
        "repo_id": "google/gemma-3-4b-it",
        "size": "4b",
        "weight_type": "instruct",
        "runtime_name": "voices-lab/e2-gemma-3-4b-it-q8_0",
    },
)
PANELS = {
    "evolution_1": OFFICIAL_MODELS,
    "evolution_2": EVOLUTION_2_OFFICIAL_MODELS,
}
PANEL_SCRATCH_PREFIXES = {
    "evolution_1": "voices-lab-e1.",
    "evolution_2": "voices-lab-e2.",
}


@dataclasses.dataclass(frozen=True, slots=True)
class SourceFile:
    path: str
    sha256: str
    size: int


@dataclasses.dataclass(frozen=True, slots=True)
class ModelSource:
    slot_id: str
    repo_id: str
    size: str
    weight_type: str
    quantization: str
    runtime_name: str
    source_revision: str
    source_files: tuple[SourceFile, ...]
    gguf_sha256: str
    ollama_digest: str


@dataclasses.dataclass(frozen=True, slots=True)
class ModelSourceManifest:
    schema: str
    converter_url: str
    converter_revision: str
    huggingface_hub_version: str
    cmake_version: str
    remote_python: str
    remote_python_version: str
    models: tuple[ModelSource, ...]


@dataclasses.dataclass(frozen=True, slots=True)
class BuildStep:
    slot_id: str
    runtime_name: str
    source_revision: str
    scratch_path: PurePosixPath
    cleanup_target: PurePosixPath
    commands: tuple[tuple[str, ...], ...]


@dataclasses.dataclass(frozen=True, slots=True)
class BuildReceipt:
    slot_id: str
    runtime_name: str
    source_revision: str
    source_file_hashes: tuple[tuple[str, str], ...]
    converter_revision: str
    gguf_sha256: str
    ollama_digest: str
    quantization: str
    parameter_count: int | None = None
    registered_template: str | None = None
    default_stops: tuple[str, ...] | None = None


@dataclasses.dataclass(frozen=True, slots=True)
class ModelInventory:
    receipts: tuple[BuildReceipt, ...]


class InsufficientDiskSpace(RuntimeError):
    pass


class BuildFailure(RuntimeError):
    def __init__(self, scratch_path: PurePosixPath, cause: Exception):
        self.scratch_path = scratch_path
        super().__init__(f"build failed; scratch preserved at {scratch_path}: {cause}")


def _hex(value: str, length: int, context: str) -> str:
    if not re.fullmatch(rf"[0-9a-f]{{{length}}}", value):
        raise ValueError(f"{context} must be {length} lowercase hexadecimal characters")
    return value


def _keys(value: dict[str, Any], expected: set[str], context: str) -> None:
    unknown = set(value) - expected
    missing = expected - set(value)
    if unknown:
        raise ValueError(f"{context} has unknown keys: {sorted(unknown)}")
    if missing:
        raise ValueError(f"{context} is missing keys: {sorted(missing)}")


def _default_fetch_model(repo_id: str) -> dict[str, Any]:
    encoded = urllib.parse.quote(repo_id, safe="/")
    request = urllib.request.Request(
        f"https://huggingface.co/api/models/{encoded}?blobs=true",
        headers={"User-Agent": "voices-lab/0.1"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        value = json.load(response)
    if not isinstance(value, dict):
        raise ValueError(f"Hugging Face returned a non-object for {repo_id}")
    return value


def _default_resolve_git(url: str) -> str:
    output = subprocess.check_output(["git", "ls-remote", url, "HEAD"], text=True, timeout=60)
    return output.split()[0]


def _resolve_manifest(
    official_models: Sequence[dict[str, str]],
    *,
    fetch_model: Callable[[str], dict[str, Any]] = _default_fetch_model,
    resolve_git: Callable[[str], str] = _default_resolve_git,
) -> ModelSourceManifest:
    converter_revision = _hex(resolve_git(CONVERTER_URL).strip().lower(), 40, "converter revision")
    models: list[ModelSource] = []
    for item in official_models:
        value = fetch_model(item["repo_id"])
        revision = _hex(str(value.get("sha", "")).lower(), 40, f"{item['repo_id']} revision")
        siblings = value.get("siblings")
        if not isinstance(siblings, list):
            raise ValueError(f"{item['repo_id']} API response has no siblings list")
        source_files: list[SourceFile] = []
        for sibling in siblings:
            if not isinstance(sibling, dict) or not str(sibling.get("rfilename", "")).endswith(".safetensors"):
                continue
            lfs = sibling.get("lfs")
            if not isinstance(lfs, dict):
                raise ValueError(f"{item['repo_id']} weight lacks an LFS hash")
            oid = str(lfs.get("sha256") or lfs.get("oid") or "")
            if oid.startswith("sha256:"):
                oid = oid.removeprefix("sha256:")
            source_files.append(
                SourceFile(
                    path=str(sibling["rfilename"]),
                    sha256=_hex(oid.lower(), 64, f"{item['repo_id']} source hash"),
                    size=int(lfs.get("size", 0)),
                )
            )
        if not source_files:
            raise ValueError(f"{item['repo_id']} exposes no hashed safetensors weights")
        models.append(
            ModelSource(
                slot_id=item["slot_id"],
                repo_id=item["repo_id"],
                size=item["size"],
                weight_type=item["weight_type"],
                quantization="Q8_0",
                runtime_name=item["runtime_name"],
                source_revision=revision,
                source_files=tuple(source_files),
                gguf_sha256="",
                ollama_digest="",
            )
        )
    return ModelSourceManifest(
        schema=SCHEMA,
        converter_url=CONVERTER_URL,
        converter_revision=converter_revision,
        huggingface_hub_version=HUGGINGFACE_HUB_VERSION,
        cmake_version=CMAKE_VERSION,
        remote_python=REMOTE_PYTHON,
        remote_python_version=REMOTE_PYTHON_VERSION,
        models=tuple(models),
    )


def resolve_manifest(
    *,
    fetch_model: Callable[[str], dict[str, Any]] = _default_fetch_model,
    resolve_git: Callable[[str], str] = _default_resolve_git,
) -> ModelSourceManifest:
    return _resolve_manifest(
        OFFICIAL_MODELS,
        fetch_model=fetch_model,
        resolve_git=resolve_git,
    )


def _panel_value(item: Any, name: str) -> str:
    if isinstance(item, dict):
        value = item.get(name)
    else:
        value = getattr(item, name, None)
    if not isinstance(value, str):
        raise ValueError(f"panel model {name} must be text")
    return value


def _validate_evolution_2_panel(panel: Sequence[Any]) -> None:
    expected = tuple(
        (
            item["slot_id"],
            item["repo_id"],
            item["weight_type"],
            "Q8_0",
            item["runtime_name"],
        )
        for item in EVOLUTION_2_OFFICIAL_MODELS
    )
    actual = tuple(
        (
            _panel_value(item, "slot_id"),
            _panel_value(item, "repository_id"),
            _panel_value(item, "weight_type"),
            _panel_value(item, "quantization"),
            _panel_value(item, "runtime_name"),
        )
        for item in panel
    )
    if actual != expected:
        raise ValueError("experiment does not contain the official Evolution 2 panel")


def resolve_manifest_for_panel(
    panel: Sequence[Any],
    *,
    fetch_model: Callable[[str], dict[str, Any]] = _default_fetch_model,
    resolve_git: Callable[[str], str] = _default_resolve_git,
) -> ModelSourceManifest:
    _validate_evolution_2_panel(panel)
    return _resolve_manifest(
        EVOLUTION_2_OFFICIAL_MODELS,
        fetch_model=fetch_model,
        resolve_git=resolve_git,
    )


def load_panel(panel_name: str, experiment_path: Path | None) -> tuple[Any, ...]:
    if panel_name == "evolution_1":
        return tuple(OFFICIAL_MODELS)
    if panel_name != "evolution_2":
        raise ValueError(f"unsupported model panel: {panel_name}")
    if experiment_path is None:
        raise ValueError("the evolution_2 panel requires --experiment")

    source_root = Path(__file__).resolve().parents[1] / "src"
    if str(source_root) not in sys.path:
        sys.path.insert(0, str(source_root))
    from voices_lab.evolution2.config import load_experiment_v2

    models = tuple(load_experiment_v2(experiment_path).models)
    _validate_evolution_2_panel(models)
    return models


def write_manifest(path: Path, manifest: ModelSourceManifest) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(dataclasses.asdict(manifest), sort_keys=True, indent=2) + "\n").encode("utf-8")
    path.write_bytes(encoded)


def read_manifest(path: Path) -> ModelSourceManifest:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("model manifest must be an object")
    _keys(
        value,
        {
            "schema",
            "converter_url",
            "converter_revision",
            "huggingface_hub_version",
            "cmake_version",
            "remote_python",
            "remote_python_version",
            "models",
        },
        "model manifest",
    )
    if value["schema"] != SCHEMA:
        raise ValueError(f"unsupported model manifest schema: {value['schema']}")
    models: list[ModelSource] = []
    for index, item in enumerate(value["models"], 1):
        if not isinstance(item, dict):
            raise ValueError(f"model {index} must be an object")
        _keys(
            item,
            {
                "slot_id",
                "repo_id",
                "size",
                "weight_type",
                "quantization",
                "runtime_name",
                "source_revision",
                "source_files",
                "gguf_sha256",
                "ollama_digest",
            },
            f"model {index}",
        )
        files: list[SourceFile] = []
        for file_index, source_file in enumerate(item["source_files"], 1):
            if not isinstance(source_file, dict):
                raise ValueError(f"model {index} source file {file_index} must be an object")
            _keys(source_file, {"path", "sha256", "size"}, f"model {index} source file {file_index}")
            files.append(
                SourceFile(
                    path=str(source_file["path"]),
                    sha256=_hex(str(source_file["sha256"]), 64, "source hash"),
                    size=int(source_file["size"]),
                )
            )
        models.append(
            ModelSource(
                slot_id=str(item["slot_id"]),
                repo_id=str(item["repo_id"]),
                size=str(item["size"]),
                weight_type=str(item["weight_type"]),
                quantization=str(item["quantization"]),
                runtime_name=str(item["runtime_name"]),
                source_revision=_hex(str(item["source_revision"]), 40, "source revision"),
                source_files=tuple(files),
                gguf_sha256=str(item["gguf_sha256"]),
                ollama_digest=str(item["ollama_digest"]),
            )
        )
    return ModelSourceManifest(
        schema=str(value["schema"]),
        converter_url=str(value["converter_url"]),
        converter_revision=_hex(str(value["converter_revision"]), 40, "converter revision"),
        huggingface_hub_version=str(value["huggingface_hub_version"]),
        cmake_version=str(value["cmake_version"]),
        remote_python=str(value["remote_python"]),
        remote_python_version=str(value["remote_python_version"]),
        models=tuple(models),
    )


def _validate_scratch_root(
    root: PurePosixPath,
    parent: PurePosixPath | None = None,
    panel_name: str | None = None,
) -> None:
    if not root.is_absolute() or ".." in root.parts:
        raise ValueError("scratch root must be an absolute normalized path")
    if parent is not None and (
        not parent.is_absolute() or ".." in parent.parts or root.parent != parent
    ):
        raise ValueError("scratch root is outside the supplied build parent")
    prefixes = (
        (PANEL_SCRATCH_PREFIXES[panel_name],)
        if panel_name is not None
        else tuple(PANEL_SCRATCH_PREFIXES.values())
    )
    if root.parent.name != "model-build-scratch" or not root.name.startswith(prefixes):
        boundary = panel_name or "official panel"
        raise ValueError(f"scratch root is outside the {boundary} build boundary")


def _official_panel_identity(models: Sequence[dict[str, str]]) -> tuple[tuple[str, ...], ...]:
    return tuple(
        (
            item["slot_id"],
            item["repo_id"],
            item["size"],
            item["weight_type"],
            item["runtime_name"],
            "Q8_0",
        )
        for item in models
    )


def _validate_official_models(manifest: ModelSourceManifest) -> str:
    actual = tuple(
        (
            model.slot_id,
            model.repo_id,
            model.size,
            model.weight_type,
            model.runtime_name,
            model.quantization,
        )
        for model in manifest.models
    )
    panel_name = next(
        (
            name
            for name, models in PANELS.items()
            if actual == _official_panel_identity(models)
        ),
        None,
    )
    if panel_name is None or any(
        re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,99}", model.slot_id) is None
        for model in manifest.models
    ):
        raise ValueError("manifest must contain the six official model slots exactly")
    return panel_name


def required_free_bytes(
    manifest: ModelSourceManifest,
    selected_slots: frozenset[str] | None = None,
) -> int:
    panel_name = _validate_official_models(manifest)
    models = manifest.models
    if selected_slots is not None:
        manifest_slots = {model.slot_id for model in models}
        unknown_selected = sorted(selected_slots - manifest_slots)
        if unknown_selected:
            raise ValueError(f"unknown selected model slots: {unknown_selected}")
        if not selected_slots:
            raise ValueError("selected model slots must not be empty")
        models = tuple(model for model in models if model.slot_id in selected_slots)
    if panel_name == "evolution_1":
        return MINIMUM_FREE_BYTES
    largest_source = max(
        (sum(source.size for source in model.source_files) for model in models),
        default=0,
    )
    return max(
        MINIMUM_FREE_BYTES,
        largest_source * CONVERSION_WORKING_SET_MULTIPLIER
        + CONVERSION_OVERHEAD_BYTES,
    )


def _model_commands(manifest: ModelSourceManifest, model: ModelSource, scratch: PurePosixPath) -> tuple[tuple[str, ...], ...]:
    root = scratch.parent
    converter = root / "llama.cpp"
    venv = root / "venv"
    source = scratch / "source"
    f16 = scratch / "model-f16.gguf"
    q8 = scratch / "model-q8_0.gguf"
    modelfile = scratch / "Modelfile"
    modelfile_code = "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('FROM '+sys.argv[2]+'\\n', encoding='utf-8')"
    source_hash_commands = tuple(
        ("shasum", "-a", "256", str(source / source_file.path))
        for source_file in model.source_files
    )
    show_payload = json.dumps({"model": model.runtime_name}, separators=(",", ":"))
    return (
        ("mkdir", "-p", str(scratch)),
        ("git", "-C", str(converter), "rev-parse", "--verify", manifest.converter_revision + "^{commit}"),
        (
            str(venv / "bin" / "hf"),
            "download",
            model.repo_id,
            "--revision",
            model.source_revision,
            "--exclude",
            *UNUSED_WEIGHT_FORMATS,
            "--local-dir",
            str(source),
        ),
        *source_hash_commands,
        (str(venv / "bin" / "python"), str(converter / "convert_hf_to_gguf.py"), str(source), "--outfile", str(f16), "--outtype", "f16"),
        (str(converter / "build" / "bin" / "llama-quantize"), str(f16), str(q8), "Q8_0"),
        ("shasum", "-a", "256", str(q8)),
        (str(venv / "bin" / "python"), "-c", modelfile_code, str(modelfile), str(q8)),
        (OLLAMA, "create", model.runtime_name, "-f", str(modelfile)),
        ("curl", "-fsS", "http://127.0.0.1:11434/api/tags"),
        (
            "curl",
            "-fsS",
            "-H",
            "Content-Type: application/json",
            "-d",
            show_payload,
            "http://127.0.0.1:11434/api/show",
        ),
    )


def plan_build(
    manifest: ModelSourceManifest,
    free_bytes: int,
    scratch_root: PurePosixPath,
    selected_slots: frozenset[str] | None = None,
) -> tuple[BuildStep, ...]:
    panel_name = _validate_official_models(manifest)
    minimum = required_free_bytes(manifest, selected_slots)
    if free_bytes < minimum:
        minimum_label = "12 GiB" if minimum == MINIMUM_FREE_BYTES else f"{minimum} bytes"
        raise InsufficientDiskSpace(
            f"model preparation requires at least {minimum_label} free; found {free_bytes} bytes"
        )
    _validate_scratch_root(scratch_root, panel_name=panel_name)
    models = manifest.models
    if panel_name == "evolution_2":
        models = tuple(
            sorted(
                models,
                key=lambda model: (
                    -sum(source.size for source in model.source_files),
                    model.slot_id,
                ),
            )
        )
    return tuple(
        BuildStep(
            slot_id=model.slot_id,
            runtime_name=model.runtime_name,
            source_revision=model.source_revision,
            scratch_path=scratch_root / model.slot_id,
            cleanup_target=scratch_root / model.slot_id,
            commands=_model_commands(manifest, model, scratch_root / model.slot_id),
        )
        for model in models
    )


def validate_receipt(step: BuildStep, receipt: BuildReceipt, manifest: ModelSourceManifest) -> None:
    model = next(item for item in manifest.models if item.slot_id == step.slot_id)
    if receipt.slot_id != model.slot_id or receipt.runtime_name != model.runtime_name:
        raise ValueError("receipt model identity does not match the build step")
    if receipt.source_revision != model.source_revision:
        raise ValueError("receipt source revision does not match the manifest")
    if receipt.converter_revision != manifest.converter_revision:
        raise ValueError("receipt converter revision does not match the manifest")
    expected_files = tuple((item.path, item.sha256) for item in model.source_files)
    if receipt.source_file_hashes != expected_files:
        raise ValueError("receipt source file hashes do not match the manifest")
    if receipt.quantization != "Q8_0":
        raise ValueError("receipt quantization must be Q8_0")
    _hex(receipt.gguf_sha256, 64, "GGUF hash")
    _hex(receipt.ollama_digest, 64, "Ollama digest")
    if model.gguf_sha256 and receipt.gguf_sha256 != model.gguf_sha256:
        raise ValueError("receipt GGUF hash differs from the frozen GGUF hash")
    if model.ollama_digest and receipt.ollama_digest != model.ollama_digest:
        raise ValueError("receipt Ollama digest differs from the frozen Ollama digest")
    if receipt.parameter_count is not None and receipt.parameter_count <= 0:
        raise ValueError("receipt parameter count must be positive")
    if receipt.registered_template is not None and not isinstance(receipt.registered_template, str):
        raise ValueError("receipt registered template must be text")


def execute_build(
    manifest: ModelSourceManifest,
    free_bytes: int,
    scratch_root: PurePosixPath,
    *,
    build_one: Callable[[BuildStep], BuildReceipt],
    cleanup: Callable[[PurePosixPath], None],
    completed_receipts: Sequence[BuildReceipt] = (),
    selected_slots: frozenset[str] | None = None,
) -> ModelInventory:
    completed = {receipt.slot_id: receipt for receipt in completed_receipts}
    if len(completed) != len(completed_receipts):
        raise ValueError("completed receipts contain duplicate model slots")
    manifest_slots = {model.slot_id for model in manifest.models}
    unknown_slots = sorted(set(completed) - manifest_slots)
    if unknown_slots:
        raise ValueError(f"completed receipts contain unknown model slots: {unknown_slots}")
    if selected_slots is not None:
        unknown_selected = sorted(selected_slots - manifest_slots)
        if unknown_selected:
            raise ValueError(f"unknown selected model slots: {unknown_selected}")
    receipts: list[BuildReceipt] = []
    for step in plan_build(manifest, free_bytes, scratch_root, selected_slots):
        if step.slot_id in completed:
            receipt = completed[step.slot_id]
            validate_receipt(step, receipt, manifest)
            receipts.append(receipt)
            continue
        if selected_slots is not None and step.slot_id not in selected_slots:
            continue
        try:
            receipt = build_one(step)
            validate_receipt(step, receipt, manifest)
            cleanup(step.cleanup_target)
        except Exception as exc:
            if isinstance(exc, BuildFailure):
                raise
            raise BuildFailure(step.scratch_path, exc) from exc
        receipts.append(receipt)
    return ModelInventory(receipts=tuple(receipts))


def _ssh(host: str, command: Sequence[str], *, input_text: str | None = None) -> str:
    result = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            host,
            shlex.join(command),
        ],
        input=input_text,
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout


def _remote_free_bytes(host: str, scratch_parent: PurePosixPath) -> int:
    output = _ssh(host, ("df", "-Pk", str(scratch_parent.parent)))
    fields = output.strip().splitlines()[-1].split()
    return int(fields[3]) * 1024


def _remote_allocated_bytes(
    host: str,
    scratch_root: PurePosixPath,
    panel_name: str,
    *,
    run_remote: Callable[..., str] = _ssh,
) -> int:
    _validate_scratch_root(scratch_root, panel_name=panel_name)
    output = run_remote(host, ("du", "-sk", str(scratch_root)))
    fields = output.strip().splitlines()[-1].split()
    if not fields or not fields[0].isdigit():
        raise ValueError("remote scratch allocation was not an integer KiB value")
    return int(fields[0]) * 1024


def _sha256_from_output(output: str, context: str) -> str:
    fields = output.strip().split()
    if not fields:
        raise ValueError(f"{context} returned no SHA-256")
    return _hex(fields[0].lower(), 64, context)


def _tags_payload(output: str) -> list[dict[str, Any]]:
    value = json.loads(output)
    if not isinstance(value, dict) or not isinstance(value.get("models"), list):
        raise ValueError("Ollama /api/tags returned an invalid payload")
    return [item for item in value["models"] if isinstance(item, dict)]


def _runtime_name(item: dict[str, Any]) -> str:
    return str(item.get("name") or item.get("model") or "").removesuffix(":latest")


def _runtime_digest(tags_output: str, runtime_name: str) -> str:
    matches = [item for item in _tags_payload(tags_output) if _runtime_name(item) == runtime_name]
    if len(matches) != 1:
        raise ValueError(f"Ollama tags did not contain exactly one {runtime_name} model")
    digest = str(matches[0].get("digest", ""))
    if digest.startswith("sha256:"):
        digest = digest.removeprefix("sha256:")
    return _hex(digest.lower(), 64, f"{runtime_name} Ollama digest")


def _write_receipt_durable(directory: Path, receipt: BuildReceipt) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f"{receipt.slot_id}.json"
    payload = (json.dumps(dataclasses.asdict(receipt), sort_keys=True, indent=2) + "\n").encode("utf-8")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{receipt.slot_id}.", suffix=".tmp", dir=directory
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
        directory_descriptor = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(directory_descriptor)
        finally:
            os.close(directory_descriptor)
    finally:
        if temporary.exists():
            temporary.unlink()


def _read_receipts(directory: Path) -> tuple[BuildReceipt, ...]:
    if not directory.exists():
        return ()
    receipts: list[BuildReceipt] = []
    expected_keys = {
        "slot_id",
        "runtime_name",
        "source_revision",
        "source_file_hashes",
        "converter_revision",
        "gguf_sha256",
        "ollama_digest",
        "quantization",
    }
    optional_keys = {"parameter_count", "registered_template", "default_stops"}
    for path in sorted(directory.glob("*.json")):
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError(f"receipt {path} must contain a JSON object")
        unknown = set(value) - expected_keys - optional_keys
        missing = expected_keys - set(value)
        if unknown or missing:
            raise ValueError(
                f"receipt {path} has unknown or missing keys: unknown={sorted(unknown)} missing={sorted(missing)}"
            )
        source_file_hashes = value["source_file_hashes"]
        if not isinstance(source_file_hashes, list) or not all(
            isinstance(item, list)
            and len(item) == 2
            and all(isinstance(part, str) for part in item)
            for item in source_file_hashes
        ):
            raise ValueError(f"receipt {path} has invalid source_file_hashes")
        receipts.append(
            BuildReceipt(
                slot_id=str(value["slot_id"]),
                runtime_name=str(value["runtime_name"]),
                source_revision=str(value["source_revision"]),
                source_file_hashes=tuple(
                    (str(item[0]), str(item[1])) for item in source_file_hashes
                ),
                converter_revision=str(value["converter_revision"]),
                gguf_sha256=str(value["gguf_sha256"]),
                ollama_digest=str(value["ollama_digest"]),
                quantization=str(value["quantization"]),
                parameter_count=(
                    int(value["parameter_count"]) if value.get("parameter_count") is not None else None
                ),
                registered_template=(
                    str(value["registered_template"])
                    if value.get("registered_template") is not None
                    else None
                ),
                default_stops=(
                    tuple(str(item) for item in value["default_stops"])
                    if value.get("default_stops") is not None
                    else None
                ),
            )
        )
    return tuple(receipts)


def execute_remote(
    manifest: ModelSourceManifest,
    host: str,
    free_bytes: int,
    scratch_root: PurePosixPath,
    receipts_dir: Path,
    *,
    run_remote: Callable[..., str] = _ssh,
    write_receipt: Callable[[Path, BuildReceipt], None] = _write_receipt_durable,
    prepare_toolchain: bool = True,
    completed_receipts: Sequence[BuildReceipt] = (),
    selected_slots: frozenset[str] | None = None,
) -> ModelInventory:
    steps = plan_build(manifest, free_bytes, scratch_root, selected_slots)
    manifest_slots = {model.slot_id for model in manifest.models}
    if selected_slots is not None:
        unknown_selected = sorted(selected_slots - manifest_slots)
        if unknown_selected:
            raise ValueError(f"unknown selected model slots: {unknown_selected}")
    initial_tags = run_remote(host, ("curl", "-fsS", "http://127.0.0.1:11434/api/tags"))
    existing = {_runtime_name(item) for item in _tags_payload(initial_tags)}
    completed_by_name = {receipt.runtime_name: receipt for receipt in completed_receipts}
    if len(completed_by_name) != len(completed_receipts):
        raise ValueError("completed receipts contain duplicate runtime names")
    for receipt in completed_receipts:
        step = next((item for item in steps if item.slot_id == receipt.slot_id), None)
        if step is None:
            raise ValueError(f"completed receipt has unknown model slot: {receipt.slot_id}")
        validate_receipt(step, receipt, manifest)
        live_digest = _runtime_digest(initial_tags, receipt.runtime_name)
        if live_digest != receipt.ollama_digest:
            raise ValueError(
                f"completed receipt digest does not match live Ollama model: {receipt.runtime_name}"
            )
    selected_runtime_names = {
        model.runtime_name
        for model in manifest.models
        if selected_slots is None or model.slot_id in selected_slots
    }
    collisions = sorted((existing & selected_runtime_names) - set(completed_by_name))
    if collisions:
        raise ValueError(f"target Ollama runtime names already exist: {collisions}")

    toolchain_commands = (
        _toolchain_commands(manifest, scratch_root)
        if prepare_toolchain
        else _toolchain_validation_commands(manifest, scratch_root)
    )
    for command in toolchain_commands:
        output = run_remote(host, command)
        if command[-2:] == ("rev-parse", "HEAD"):
            if output.strip() != manifest.converter_revision:
                raise ValueError("active converter checkout does not match the frozen revision")

    models = {model.slot_id: model for model in manifest.models}

    def build_one(step: BuildStep) -> BuildReceipt:
        model = models[step.slot_id]
        source_hashes: list[tuple[str, str]] = []
        gguf_hash = ""
        tags_output = ""
        show_output = ""
        for command in step.commands:
            output = run_remote(host, command)
            if command[0] == "shasum":
                if command[-1].endswith("model-q8_0.gguf"):
                    gguf_hash = _sha256_from_output(output, "GGUF hash")
                else:
                    source_file = next(
                        item for item in model.source_files if command[-1].endswith(item.path)
                    )
                    source_hashes.append(
                        (source_file.path, _sha256_from_output(output, f"{model.repo_id} source hash"))
                    )
            elif command[0] == "curl" and command[-1].endswith("/api/tags"):
                tags_output = output
            elif command[0] == "curl" and command[-1].endswith("/api/show"):
                show_output = output

        show_value = json.loads(show_output)
        if not isinstance(show_value, dict):
            raise ValueError(f"Ollama /api/show returned an invalid payload for {model.runtime_name}")
        model_info = show_value.get("model_info")
        parameter_count = (
            model_info.get("general.parameter_count") if isinstance(model_info, dict) else None
        )
        template = show_value.get("template")
        parameters = show_value.get("parameters")
        if not isinstance(parameter_count, int) or parameter_count <= 0:
            raise ValueError(f"Ollama /api/show omitted parameter count for {model.runtime_name}")
        if not isinstance(template, str):
            raise ValueError(f"Ollama /api/show omitted template for {model.runtime_name}")
        if parameters is not None and not isinstance(parameters, str):
            raise ValueError(f"Ollama /api/show returned invalid parameters for {model.runtime_name}")
        default_stops = tuple(
            match.group(1)
            for line in (parameters or "").splitlines()
            if (match := re.fullmatch(r'\s*stop\s+"(.*)"\s*', line)) is not None
        )
        receipt = BuildReceipt(
            slot_id=model.slot_id,
            runtime_name=model.runtime_name,
            source_revision=model.source_revision,
            source_file_hashes=tuple(source_hashes),
            converter_revision=manifest.converter_revision,
            gguf_sha256=gguf_hash,
            ollama_digest=_runtime_digest(tags_output, model.runtime_name),
            quantization=model.quantization,
            parameter_count=parameter_count,
            registered_template=template,
            default_stops=default_stops,
        )
        validate_receipt(step, receipt, manifest)
        write_receipt(receipts_dir, receipt)
        return receipt

    return execute_build(
        manifest,
        free_bytes,
        scratch_root,
        build_one=build_one,
        cleanup=lambda path: _cleanup_remote_child(
            manifest,
            host,
            scratch_root,
            path,
            run_remote=run_remote,
        ),
        completed_receipts=completed_receipts,
        selected_slots=selected_slots,
    )


def completed_manifest(
    manifest: ModelSourceManifest, inventory: ModelInventory
) -> ModelSourceManifest:
    receipts = {receipt.slot_id: receipt for receipt in inventory.receipts}
    if set(receipts) != {model.slot_id for model in manifest.models}:
        raise ValueError("model inventory does not cover the complete manifest")
    return dataclasses.replace(
        manifest,
        models=tuple(
            dataclasses.replace(
                model,
                gguf_sha256=receipts[model.slot_id].gguf_sha256,
                ollama_digest=receipts[model.slot_id].ollama_digest,
            )
            for model in manifest.models
        ),
    )


def _create_remote_scratch(
    host: str,
    scratch_parent: PurePosixPath,
    panel_name: str = "evolution_1",
) -> PurePosixPath:
    if not scratch_parent.is_absolute() or ".." in scratch_parent.parts:
        raise ValueError("scratch parent must be an absolute normalized path")
    if panel_name not in PANEL_SCRATCH_PREFIXES:
        raise ValueError(f"unsupported model panel: {panel_name}")
    _ssh(host, ("mkdir", "-p", str(scratch_parent)))
    output = _ssh(
        host,
        (
            "mktemp",
            "-d",
            str(scratch_parent / f"{PANEL_SCRATCH_PREFIXES[panel_name]}XXXXXX"),
        ),
    )
    scratch_root = PurePosixPath(output.strip())
    _validate_scratch_root(scratch_root, scratch_parent, panel_name)
    return scratch_root


def _cleanup_remote_child(
    manifest: ModelSourceManifest,
    host: str,
    scratch_root: PurePosixPath,
    target: PurePosixPath,
    *,
    run_remote: Callable[..., str] = _ssh,
) -> None:
    panel_name = _validate_official_models(manifest)
    _validate_scratch_root(scratch_root, panel_name=panel_name)
    official_slot_ids = tuple(item["slot_id"] for item in PANELS[panel_name])
    if target.parent != scratch_root or target.name not in official_slot_ids:
        raise ValueError("cleanup target is not an owned official model child")
    run_remote(
        host,
        (
            manifest.remote_python,
            "-c",
            CHILD_CLEANUP_CODE,
            str(scratch_root),
            str(target),
            target.name,
        ),
    )


def _cleanup_remote_root(
    host: str,
    scratch_root: PurePosixPath,
    scratch_parent: PurePosixPath,
    *,
    remote_python: str = REMOTE_PYTHON,
    panel_name: str | None = None,
) -> None:
    _validate_scratch_root(scratch_root, scratch_parent, panel_name)
    _ssh(
        host,
        (
            remote_python,
            "-c",
            ROOT_CLEANUP_CODE,
            str(scratch_root),
            str(scratch_parent),
        ),
    )


def _toolchain_commands(manifest: ModelSourceManifest, root: PurePosixPath) -> tuple[tuple[str, ...], ...]:
    converter = root / "llama.cpp"
    venv = root / "venv"
    cmake = venv / "bin" / "cmake"
    expected_python = tuple(int(item) for item in manifest.remote_python_version.split("."))
    version_check = (
        f"import sys; assert sys.version_info[:3] == {expected_python!r}, sys.version"
    )
    return (
        ("mkdir", "-p", str(root)),
        ("mkdir", "-p", str(converter)),
        ("git", "-C", str(converter), "init"),
        ("git", "-C", str(converter), "remote", "add", "origin", manifest.converter_url),
        (
            "git",
            "-C",
            str(converter),
            "fetch",
            "--depth",
            "1",
            "origin",
            manifest.converter_revision,
        ),
        ("git", "-C", str(converter), "checkout", "--detach", manifest.converter_revision),
        ("git", "-C", str(converter), "rev-parse", "HEAD"),
        (manifest.remote_python, "-c", version_check),
        (manifest.remote_python, "-m", "venv", str(venv)),
        (str(venv / "bin" / "pip"), "install", f"huggingface_hub=={manifest.huggingface_hub_version}"),
        (str(venv / "bin" / "pip"), "install", f"cmake=={manifest.cmake_version}"),
        (str(venv / "bin" / "pip"), "install", "-r", str(converter / "requirements.txt")),
        (str(cmake), "-S", str(converter), "-B", str(converter / "build"), "-DCMAKE_BUILD_TYPE=Release"),
        (str(cmake), "--build", str(converter / "build"), "--target", "llama-quantize", "-j", "2"),
    )


def _toolchain_validation_commands(
    manifest: ModelSourceManifest, root: PurePosixPath
) -> tuple[tuple[str, ...], ...]:
    _validate_scratch_root(root)
    converter = root / "llama.cpp"
    venv = root / "venv"
    expected_python = tuple(int(item) for item in manifest.remote_python_version.split("."))
    version_check = (
        f"import sys; assert sys.version_info[:3] == {expected_python!r}, sys.version"
    )
    return (
        (str(venv / "bin" / "python"), "-c", version_check),
        (
            "git",
            "-C",
            str(converter),
            "rev-parse",
            "HEAD",
        ),
        (str(venv / "bin" / "cmake"), "--version"),
        (str(venv / "bin" / "pip"), "check"),
        ("test", "-x", str(converter / "build" / "bin" / "llama-quantize")),
    )
def _dry_run(
    manifest: ModelSourceManifest,
    host: str,
    free_bytes: int,
    scratch_root: PurePosixPath,
) -> None:
    panel_name = _validate_official_models(manifest)
    _validate_scratch_root(scratch_root, panel_name=panel_name)
    for command in _toolchain_commands(manifest, scratch_root):
        print("ssh", shlex.quote(host), shlex.join(command))
    for step in plan_build(manifest, free_bytes, scratch_root):
        print(f"# build {step.slot_id} sequentially")
        for command in step.commands:
            print("ssh", shlex.quote(host), shlex.join(command))
        print(f"# cleanup only after local receipt: {step.cleanup_target}")


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    resolve = subparsers.add_parser("resolve")
    resolve.add_argument(
        "--panel",
        choices=tuple(PANELS),
        default="evolution_1",
    )
    resolve.add_argument("--experiment", type=Path)
    resolve.add_argument("--output", "--manifest", dest="output", type=Path, required=True)

    dry_run = subparsers.add_parser("dry-run")
    dry_run.add_argument(
        "--panel",
        choices=tuple(PANELS),
        default="evolution_1",
    )
    dry_run.add_argument("--manifest", type=Path, required=True)
    dry_run.add_argument("--ssh-host", default=os.environ.get("VOICES_LAB_SSH_TARGET"))
    dry_run.add_argument("--free-bytes", type=int)
    dry_scratch = dry_run.add_mutually_exclusive_group()
    dry_scratch.add_argument("--scratch-root", type=PurePosixPath)
    dry_scratch.add_argument(
        "--scratch-parent",
        type=PurePosixPath,
    )

    execute = subparsers.add_parser("execute")
    execute.add_argument(
        "--panel",
        choices=tuple(PANELS),
        default="evolution_1",
    )
    execute.add_argument("--manifest", type=Path, required=True)
    execute.add_argument("--ssh-host", required=True)
    execute.add_argument("--receipts-dir", type=Path, required=True)
    execute.add_argument("--completed-manifest", type=Path, required=True)
    execute.add_argument(
        "--scratch-parent",
        type=PurePosixPath,
        default=DEFAULT_REMOTE_SCRATCH_PARENT,
    )

    resume = subparsers.add_parser("resume")
    resume.add_argument(
        "--panel",
        choices=tuple(PANELS),
        default="evolution_1",
    )
    resume.add_argument("--manifest", type=Path, required=True)
    resume.add_argument("--ssh-host", required=True)
    resume.add_argument("--receipts-dir", type=Path, required=True)
    resume.add_argument("--completed-manifest", type=Path, required=True)
    resume.add_argument("--scratch-root", type=PurePosixPath, required=True)
    resume.add_argument("--only-slot", dest="only_slots", action="append", default=[])
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    if args.command == "resolve":
        panel = load_panel(args.panel, args.experiment)
        manifest = (
            resolve_manifest()
            if args.panel == "evolution_1"
            else resolve_manifest_for_panel(panel)
        )
        write_manifest(args.output, manifest)
        return 0
    if args.command == "dry-run":
        manifest = read_manifest(args.manifest)
        if _validate_official_models(manifest) != args.panel:
            raise ValueError("manifest does not match the selected panel")
        if not args.ssh_host:
            raise ValueError(
                "dry-run requires --ssh-host or VOICES_LAB_SSH_TARGET"
            )
        scratch_root = args.scratch_root
        if scratch_root is None:
            scratch_parent = args.scratch_parent or DEFAULT_REMOTE_SCRATCH_PARENT
            scratch_root = (
                scratch_parent / f"{PANEL_SCRATCH_PREFIXES[args.panel]}DRYRUN"
            )
        free_bytes = (
            args.free_bytes
            if args.free_bytes is not None
            else _remote_free_bytes(args.ssh_host, scratch_root.parent)
        )
        _dry_run(manifest, args.ssh_host, free_bytes, scratch_root)
        return 0
    if args.command in {"execute", "resume"}:
        manifest = read_manifest(args.manifest)
        if _validate_official_models(manifest) != args.panel:
            raise ValueError("manifest does not match the selected panel")
        scratch_parent = (
            args.scratch_parent if args.command == "execute" else args.scratch_root.parent
        )
        free_bytes = _remote_free_bytes(args.ssh_host, scratch_parent)
        if args.command == "resume":
            free_bytes += _remote_allocated_bytes(
                args.ssh_host,
                args.scratch_root,
                args.panel,
            )
        scratch_root = (
            _create_remote_scratch(args.ssh_host, scratch_parent, args.panel)
            if args.command == "execute"
            else args.scratch_root
        )
        _validate_scratch_root(scratch_root, panel_name=args.panel)
        selected_slots = (
            frozenset(args.only_slots)
            if args.command == "resume" and args.only_slots
            else None
        )
        try:
            inventory = execute_remote(
                manifest,
                args.ssh_host,
                free_bytes,
                scratch_root,
                args.receipts_dir,
                prepare_toolchain=args.command == "execute",
                completed_receipts=(
                    _read_receipts(args.receipts_dir) if args.command == "resume" else ()
                ),
                selected_slots=selected_slots,
            )
            inventory_slots = {receipt.slot_id for receipt in inventory.receipts}
            manifest_slots = {model.slot_id for model in manifest.models}
            if inventory_slots == manifest_slots:
                write_manifest(args.completed_manifest, completed_manifest(manifest, inventory))
            elif selected_slots is not None:
                print(
                    f"partial receipts captured for {len(inventory_slots)} of "
                    f"{len(manifest_slots)} models; scratch preserved at {scratch_root}"
                )
                return 0
            else:
                raise ValueError("model inventory did not cover the complete manifest")
        except Exception:
            print(f"build scratch preserved at {scratch_root}", file=sys.stderr)
            raise
        _cleanup_remote_root(
            args.ssh_host,
            scratch_root,
            scratch_parent,
            remote_python=manifest.remote_python,
            panel_name=args.panel,
        )
        return 0
    raise AssertionError(args.command)


if __name__ == "__main__":
    raise SystemExit(main())
