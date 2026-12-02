from __future__ import annotations

import dataclasses
import hashlib
import json
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from voices_lab.artifacts import ArtifactStore
from voices_lab.sealing import (
    MANIFEST_NAME,
    Manifest,
    VerificationResult,
    canonical_json,
    seal_directory,
    verify_manifest,
    verify_nested_manifests,
)

from .types import ConditionReferenceV2, RunConditionV2, SelectionDecisionV2


BUNDLE_FILES = frozenset(
    {
        "condition.json",
        "model.json",
        "prompt.txt",
        "request.json",
        "response.txt",
        "runtime.json",
        "score.json",
        "receipt.json",
    }
)
ROOT_FILES = frozenset(
    {
        "experiment.json",
        "sentences.json",
        "selection.json",
        "model_sources.json",
        "execution_identity.json",
        "results.jsonl",
        "report.md",
        MANIFEST_NAME,
    }
)
STAGE_A_FILES = frozenset({"results.jsonl", "report.md", MANIFEST_NAME})
STAGE_B_FILES = frozenset(
    {"references.json", "metadata.json", "results.jsonl", "report.md", MANIFEST_NAME}
)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid or missing JSON object: {path}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"JSON evidence must be an object: {path}")
    return value


def require_stage_a_manifest(publication_root: Path) -> Path:
    path = publication_root / "stage_a" / MANIFEST_NAME
    if not path.is_file():
        raise ValueError("Stage A manifest is required before selection")
    result = verify_manifest(publication_root / "stage_a")
    if not result.valid:
        raise ValueError(f"Stage A manifest does not verify: {dataclasses.asdict(result)}")
    return path


def require_selection(publication_root: Path) -> Path:
    path = publication_root / "selection.json"
    if not path.is_file():
        raise ValueError("selection receipt is required before Stage B")
    require_stage_a_manifest(publication_root)
    value = _read_object(path)
    if value.get("schema") != "voices-lab.selection.v2":
        raise ValueError("selection receipt schema is invalid")
    actual = file_sha256(publication_root / "stage_a" / MANIFEST_NAME)
    if value.get("stage_a_manifest_sha256") != actual:
        raise ValueError("selection does not bind the exact Stage A manifest")
    return path


def selection_decisions(publication_root: Path) -> tuple[SelectionDecisionV2, ...]:
    value = _read_object(require_selection(publication_root))
    items = value.get("selections")
    if not isinstance(items, list):
        raise ValueError("selection receipt has no selections list")
    decisions: list[SelectionDecisionV2] = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("selection decision must be an object")
        try:
            decisions.append(
                SelectionDecisionV2(
                    family=str(item["family"]),
                    status=str(item["status"]),
                    selected_slot_id=(
                        str(item["selected_slot_id"])
                        if item.get("selected_slot_id") is not None
                        else None
                    ),
                    small_slot_id=str(item["small_slot_id"]),
                    medium_slot_id=str(item["medium_slot_id"]),
                    label_recall_min=float(item["label_recall_min"]),
                    exact_payload_min=float(item["exact_payload_min"]),
                    source_run_ids=tuple(str(value) for value in item["source_run_ids"]),
                    source_receipt_sha256=tuple(
                        str(value) for value in item["source_receipt_sha256"]
                    ),
                    source_response_sha256=tuple(
                        str(value) for value in item["source_response_sha256"]
                    ),
                    source_score_sha256=tuple(
                        str(value) for value in item["source_score_sha256"]
                    ),
                    reason=str(item["reason"]),
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("selection decision is incomplete") from exc
    if tuple(item.family for item in decisions) != ("Llama", "Qwen", "Gemma"):
        raise ValueError("selection receipt must cover Llama, Qwen, and Gemma in order")
    return tuple(decisions)


def write_selection_receipt(
    publication_root: Path,
    decisions: Sequence[SelectionDecisionV2],
) -> Path:
    stage_manifest = require_stage_a_manifest(publication_root)
    payload = {
        "schema": "voices-lab.selection.v2",
        "stage_a_manifest_sha256": file_sha256(stage_manifest),
        "selections": [dataclasses.asdict(item) for item in decisions],
    }
    path = publication_root / "selection.json"
    encoded = canonical_json(payload)
    if path.exists() and path.read_bytes() != encoded:
        raise ValueError("selection receipt already exists with different bytes")
    path.write_bytes(encoded)
    return path


def _line_count(path: Path) -> int:
    try:
        return len(path.read_text(encoding="utf-8").splitlines())
    except (FileNotFoundError, UnicodeDecodeError) as exc:
        raise ValueError(f"missing or invalid result stream: {path}") from exc


def _run_directories(path: Path) -> tuple[Path, ...]:
    if not path.is_dir():
        raise ValueError(f"publication run directory is missing: {path}")
    result = tuple(sorted((item for item in path.iterdir() if item.is_dir()), key=lambda item: item.name))
    unexpected = sorted(item.name for item in path.iterdir() if not item.is_dir())
    if unexpected:
        raise ValueError(f"unexpected files in run root: {unexpected}")
    for run in result:
        names = {item.name for item in run.iterdir() if item.is_file()}
        if names != BUNDLE_FILES or any(item.is_dir() or item.is_symlink() for item in run.iterdir()):
            raise ValueError(f"run bundle has missing or unexpected files: {run.name}")
    return result


def _attempt_directories(path: Path) -> tuple[Path, ...]:
    if not path.exists():
        return ()
    if not path.is_dir():
        raise ValueError(f"publication attempt directory is invalid: {path}")
    result = tuple(sorted((item for item in path.iterdir() if item.is_dir()), key=lambda item: item.name))
    unexpected = sorted(item.name for item in path.iterdir() if not item.is_dir())
    if unexpected:
        raise ValueError(f"unexpected files in attempt root: {unexpected}")
    for directory in result:
        files = tuple(sorted(directory.iterdir(), key=lambda item: item.name))
        if not files or any(not item.is_file() or item.is_symlink() for item in files):
            raise ValueError(f"attempt evidence has missing or unexpected entries: {directory.name}")
        retries: set[int] = set()
        for item in files:
            value = _read_object(item)
            if value.get("schema") not in {"voices-lab.attempt.v1", "voices-lab.attempt.v2"}:
                raise ValueError(f"attempt evidence schema is invalid: {item}")
            if value.get("run_id") != directory.name:
                raise ValueError(f"attempt evidence run ID mismatch: {item}")
            retry = value.get("retry")
            if not isinstance(retry, int) or retry < 1 or retry in retries:
                raise ValueError(f"attempt evidence retry is invalid: {item}")
            retries.add(retry)
            if value.get("schema") == "voices-lab.attempt.v2":
                if (
                    value.get("reason_code") != "prediction_aborted_token_repeat_limit"
                    or not isinstance(value.get("detail_sha256"), str)
                    or len(value["detail_sha256"]) != 64
                    or value.get("http_status") != 500
                    or value.get("endpoint") != "/api/generate"
                ):
                    raise ValueError(f"classified attempt evidence is invalid: {item}")
    return result


def _reference_count(path: Path) -> int:
    value = _read_object(path)
    if value.get("schema") != "voices-lab.references.v2" or not isinstance(
        value.get("references"), list
    ):
        raise ValueError("Stage B references file is invalid")
    return len(value["references"])


def _expected_counts(publication_root: Path) -> tuple[int, int, int]:
    decisions = selection_decisions(publication_root)
    selected = sum(
        item.status == "selected" and item.selected_slot_id is not None for item in decisions
    )
    return selected * 60, selected * 6, selected * 54


def _validate_exact_children(path: Path, allowed_files: frozenset[str]) -> None:
    names = {item.name for item in path.iterdir() if item.is_file()}
    if names != allowed_files:
        raise ValueError(
            f"directory has missing or unexpected files: {path}; "
            f"expected={sorted(allowed_files)} actual={sorted(names)}"
        )
    directories = {item.name for item in path.iterdir() if item.is_dir()}
    if directories not in ({"runs"}, {"runs", "attempts"}):
        raise ValueError(f"directory has missing or unexpected subdirectories: {path}")


def validate_publication_structure(publication_root: Path) -> dict[str, int]:
    root = publication_root.resolve()
    require_selection(root)
    stage_b_manifest = root / "stage_b" / MANIFEST_NAME
    if not stage_b_manifest.is_file():
        raise ValueError("Stage B manifest is required before root publication")
    nested = verify_nested_manifests(root, ("stage_a", "stage_b"))
    if not nested.valid:
        raise ValueError(f"nested manifests do not verify: {dataclasses.asdict(nested)}")

    metadata = _read_object(root / "stage_b" / "metadata.json")
    if metadata.get("schema") != "voices-lab.stage-b-metadata.v2":
        raise ValueError("Stage B metadata schema is invalid")
    if metadata.get("selection_sha256") != file_sha256(root / "selection.json"):
        raise ValueError("Stage B metadata does not bind the exact selection receipt")

    root_files = {item.name for item in root.iterdir() if item.is_file()}
    if root_files != ROOT_FILES and root_files != ROOT_FILES - {MANIFEST_NAME}:
        raise ValueError("publication root has missing or unexpected files")
    root_dirs = {item.name for item in root.iterdir() if item.is_dir()}
    if root_dirs != {"rules", "stage_a", "stage_b"}:
        raise ValueError("publication root has missing or unexpected directories")
    rule_files = {item.name for item in (root / "rules").iterdir() if item.is_file()}
    if rule_files != {"voices_v1.json", "voices_v2.json"}:
        raise ValueError("publication rule directory is incomplete or unexpected")

    _validate_exact_children(root / "stage_a", STAGE_A_FILES)
    _validate_exact_children(root / "stage_b", STAGE_B_FILES)
    stage_a_run_ids = {item.name for item in _run_directories(root / "stage_a" / "runs")}
    stage_b_run_ids = {item.name for item in _run_directories(root / "stage_b" / "runs")}
    stage_a_attempt_ids = {
        item.name for item in _attempt_directories(root / "stage_a" / "attempts")
    }
    stage_b_attempt_ids = {
        item.name for item in _attempt_directories(root / "stage_b" / "attempts")
    }
    stage_a_runs = len(stage_a_run_ids)
    stage_b_runs = len(stage_b_run_ids)
    stage_a_semantic = len(stage_a_run_ids | stage_a_attempt_ids)
    stage_b_new_semantic = len(stage_b_run_ids | stage_b_attempt_ids)
    stage_b_semantic, reference_count, expected_new = _expected_counts(root)
    actual_references = _reference_count(root / "stage_b" / "references.json")
    if stage_a_semantic != 72:
        raise ValueError(
            "Stage A publication requires exactly 72 completed or classified conditions; "
            f"found {stage_a_semantic}"
        )
    if stage_b_new_semantic != expected_new:
        raise ValueError(
            "Stage B publication requires exactly "
            f"{expected_new} new completed or classified conditions; found {stage_b_new_semantic}"
        )
    if actual_references != reference_count:
        raise ValueError(
            f"Stage B publication requires exactly {reference_count} references; found {actual_references}"
        )
    if _line_count(root / "stage_a" / "results.jsonl") != 72:
        raise ValueError("Stage A results must contain exactly 72 records")
    if _line_count(root / "stage_b" / "results.jsonl") != stage_b_semantic:
        raise ValueError(f"Stage B results must contain exactly {stage_b_semantic} records")
    combined = 72 + stage_b_semantic
    if _line_count(root / "results.jsonl") != combined:
        raise ValueError(f"combined results must contain exactly {combined} records")
    return {
        "stage_a_runs": stage_a_runs,
        "stage_a_blocked": len(stage_a_attempt_ids - stage_a_run_ids),
        "stage_b_runs": stage_b_runs,
        "stage_b_blocked": len(stage_b_attempt_ids - stage_b_run_ids),
        "stage_b_references": actual_references,
        "stage_b_semantic": stage_b_semantic,
        "combined_semantic": combined,
    }


def seal_evolution2_publication(publication_root: Path) -> Manifest:
    validate_publication_structure(publication_root)
    return seal_directory(publication_root)


def _merge_results(*results: VerificationResult) -> VerificationResult:
    return VerificationResult(
        valid=all(item.valid for item in results),
        missing=tuple(value for item in results for value in item.missing),
        changed=tuple(value for item in results for value in item.changed),
        unexpected=tuple(value for item in results for value in item.unexpected),
        errors=tuple(value for item in results for value in item.errors),
    )


def verify_evolution2_publication(publication_root: Path) -> VerificationResult:
    root = publication_root.resolve()
    nested = verify_nested_manifests(root, ("stage_a", "stage_b"))
    dependency_errors: list[str] = []
    try:
        validate_publication_structure(root)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        dependency_errors.append(str(exc))
    dependencies = VerificationResult(
        valid=not dependency_errors,
        missing=(),
        changed=(),
        unexpected=(),
        errors=tuple(dependency_errors),
    )
    root_result = verify_manifest(root)
    return _merge_results(nested, dependencies, root_result)


def read_verified_run_records(stage_root: Path) -> tuple[dict[str, Any], ...]:
    runs = stage_root / "runs"
    store = ArtifactStore(runs, attempts_root=stage_root / "attempts")
    records: list[dict[str, Any]] = []
    if not runs.is_dir():
        return ()
    for path in sorted((item for item in runs.iterdir() if item.is_dir()), key=lambda item: item.name):
        state = store.inspect(path.name)
        condition_value = _read_object(path / "condition.json")
        condition = RunConditionV2(**condition_value)
        response_sha256 = file_sha256(path / "response.txt")
        score_sha256 = file_sha256(path / "score.json")
        records.append(
            {
                "run_id": path.name,
                "status": "completed",
                "verified": True,
                "condition": condition,
                "model": _read_object(path / "model.json"),
                "request": _read_object(path / "request.json"),
                "runtime": _read_object(path / "runtime.json"),
                "score": _read_object(path / "score.json"),
                "receipt_sha256": state.receipt_sha256,
                "response_sha256": response_sha256,
                "score_sha256": score_sha256,
            }
        )
    return tuple(records)


def read_classified_attempt_records(
    stage_root: Path,
    planned_records: Sequence[Mapping[str, Any]],
    model_identities: Mapping[str, Mapping[str, Any]],
) -> tuple[dict[str, Any], ...]:
    planned = {str(item["run_id"]): item for item in planned_records}
    runs = stage_root / "runs"
    completed = {
        item.name for item in runs.iterdir() if runs.is_dir() and item.is_dir()
    } if runs.is_dir() else set()
    records: list[dict[str, Any]] = []
    for directory in _attempt_directories(stage_root / "attempts"):
        if directory.name in completed:
            continue
        plan = planned.get(directory.name)
        if plan is None:
            raise ValueError(f"attempt evidence has an unplanned run ID: {directory.name}")
        values: list[tuple[Path, dict[str, Any]]] = [
            (item, _read_object(item))
            for item in sorted(directory.iterdir(), key=lambda item: item.name)
        ]
        latest_path, latest = max(values, key=lambda item: int(item[1]["retry"]))
        if latest.get("schema") != "voices-lab.attempt.v2":
            continue
        condition_value = plan.get("condition")
        condition = (
            condition_value
            if isinstance(condition_value, RunConditionV2)
            else RunConditionV2(**condition_value)
        )
        identity = model_identities.get(condition.model_slot_id)
        if identity is None:
            raise ValueError(f"classified attempt model identity is missing: {directory.name}")
        records.append(
            {
                "run_id": directory.name,
                "status": "blocked",
                "verified": True,
                "condition": condition,
                "model": dict(identity),
                "attempt": latest,
                "attempt_sha256": file_sha256(latest_path),
                "attempt_history_sha256": [
                    file_sha256(path) for path, _value in values
                ],
            }
        )
    return tuple(sorted(records, key=lambda item: str(item["run_id"])))


def copy_verified_run_bundles(records: Sequence[Mapping[str, Any]], destination: Path, source: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for record in records:
        run_id = str(record["run_id"])
        source_path = source / "runs" / run_id
        target = destination / run_id
        if target.exists():
            if any(file_sha256(target / name) != file_sha256(source_path / name) for name in BUNDLE_FILES):
                raise ValueError(f"published run bundle already differs: {run_id}")
            continue
        shutil.copytree(source_path, target)


def copy_attempt_evidence(destination: Path, source: Path) -> None:
    source_root = source / "attempts"
    directories = _attempt_directories(source_root)
    if not directories:
        return
    destination.mkdir(parents=True, exist_ok=True)
    for source_path in directories:
        target = destination / source_path.name
        if target.exists():
            source_files = {item.name: file_sha256(item) for item in source_path.iterdir()}
            target_files = {item.name: file_sha256(item) for item in target.iterdir()}
            if source_files != target_files:
                raise ValueError(f"published attempt evidence already differs: {source_path.name}")
            continue
        shutil.copytree(source_path, target)
