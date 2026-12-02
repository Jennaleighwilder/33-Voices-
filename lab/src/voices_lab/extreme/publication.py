from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from voices_lab.artifacts import ArtifactStore
from voices_lab.evolution2.publication import (
    copy_attempt_evidence,
    copy_verified_run_bundles,
    read_classified_attempt_records,
    read_verified_run_records,
)
from voices_lab.evolution2.scoring import score_response_v2
from voices_lab.scoring import SCORE_SCHEMA
from voices_lab.sealing import Manifest, VerificationResult, canonical_json, seal_directory, verify_manifest

from .config import load_extreme_experiment
from .reporting import render_extreme_report, render_extreme_results_jsonl, summarize_extreme


ROOT_FILES = {
    "experiment.json",
    "sentences.json",
    "model_identity.json",
    "results.jsonl",
    "report.md",
    "SHA256SUMS",
}
FORBIDDEN_REPORT_LANGUAGE = (
    "encoder collapse",
    "retry-loop dos",
    "clip-text-encoder",
)


def _write_exact(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != payload:
        raise ValueError(f"refusing to replace different publication bytes: {path}")
    path.write_bytes(payload)


def _canonical_equal(left: Any, right: Any) -> bool:
    if dataclasses.is_dataclass(left):
        left = dataclasses.asdict(left)
    if dataclasses.is_dataclass(right):
        right = dataclasses.asdict(right)
    return canonical_json(left) == canonical_json(right)


def _validate_completed_records(
    design: Any,
    identity: Mapping[str, Any],
    runs_root: Path,
    completed: tuple[dict[str, Any], ...],
    planned: Mapping[str, Mapping[str, Any]],
) -> None:
    for record in completed:
        run_id = str(record["run_id"])
        plan = planned.get(run_id)
        if plan is None or not _canonical_equal(record["condition"], plan["condition"]):
            raise ValueError(f"completed run is outside the frozen Extreme matrix: {run_id}")
        if not _canonical_equal(record.get("model"), identity):
            raise ValueError(f"completed run model identity differs: {run_id}")
        condition = record["condition"]
        prompt = design.prompts[condition]
        run_path = runs_root / "runs" / run_id
        if (run_path / "prompt.txt").read_bytes() != prompt:
            raise ValueError(f"completed run prompt differs: {run_id}")
        wanted_request = {
            "model": identity["runtime_name"],
            "prompt": prompt.decode("utf-8"),
            "raw": False,
            "stream": False,
            "options": {
                "temperature": design.contract.decoding.temperature,
                "seed": design.contract.decoding.seed,
                "num_predict": design.contract.decoding.num_predict,
                "num_ctx": design.contract.decoding.num_ctx,
            },
        }
        if not _canonical_equal(record.get("request"), wanted_request):
            raise ValueError(f"completed run request differs: {run_id}")
        response = (run_path / "response.txt").read_bytes()
        runtime = record.get("runtime")
        if not isinstance(runtime, Mapping):
            raise ValueError(f"completed run runtime is missing: {run_id}")
        checks = {
            "engine_version": identity["engine_version"],
            "execution_fingerprint": identity["execution_fingerprint"],
            "model_digest": identity["ollama_digest"],
            "native_template_sha256": identity["native_template_sha256"],
            "default_stop_sha256": identity["default_stop_sha256"],
            "prompt_sha256": hashlib.sha256(prompt).hexdigest(),
            "response_sha256": hashlib.sha256(response).hexdigest(),
        }
        for field, wanted in checks.items():
            if runtime.get(field) != wanted:
                raise ValueError(f"completed run runtime {field} differs: {run_id}")
        if not isinstance(runtime.get("ollama"), Mapping) or runtime["ollama"].get("done") is not True:
            raise ValueError(f"completed run is not affirmatively complete: {run_id}")
        wanted_score = {
            "schema": SCORE_SCHEMA,
            **score_response_v2(
                response,
                design.expected[condition.sentence_id],
                sentence_id=condition.sentence_id,
                rule_catalog_sha256=design.rule_hash,
                prompt_mode=condition.prompt_mode,
            ),
        }
        if not _canonical_equal(record.get("score"), wanted_score):
            raise ValueError(f"completed run score differs from response bytes: {run_id}")


def publish_extreme_study(
    design: Any,
    identity: dict[str, Any],
    runs_root: Path,
    publication_root: Path,
) -> dict[str, Any]:
    from .cli import condition_record
    from .matrix import enumerate_extreme

    plan_records = tuple(
        condition_record(design, identity, condition)
        for condition in enumerate_extreme(design.contract)
    )
    planned = {str(item["run_id"]): item for item in plan_records}
    completed = read_verified_run_records(runs_root)
    blocked = read_classified_attempt_records(
        runs_root,
        plan_records,
        {design.contract.model.slot_id: identity},
    )
    records = (*completed, *blocked)
    actual = {str(item["run_id"]) for item in records}
    if actual != set(planned):
        raise ValueError(
            "Extreme publication matrix is incomplete; "
            f"missing={len(set(planned) - actual)} unexpected={len(actual - set(planned))}"
        )
    _validate_completed_records(design, identity, runs_root, completed, planned)
    summaries = summarize_extreme(records)
    if len(summaries) != 48:
        raise ValueError(f"Extreme publication requires exactly 48 condition cells; found {len(summaries)}")

    frozen = load_extreme_experiment(design.experiment_path)
    sentences_path = (design.experiment_path.parent / frozen.sentences_file).resolve()
    rules_path = (design.experiment_path.parent / frozen.rules_file).resolve()
    copy_verified_run_bundles(completed, publication_root / "runs", runs_root)
    copy_attempt_evidence(publication_root / "attempts", runs_root)
    _write_exact(publication_root / "experiment.json", design.experiment_path.read_bytes())
    _write_exact(publication_root / "sentences.json", sentences_path.read_bytes())
    _write_exact(publication_root / "rules" / "voices_v2.json", rules_path.read_bytes())
    _write_exact(publication_root / "model_identity.json", canonical_json(identity))
    _write_exact(publication_root / "results.jsonl", render_extreme_results_jsonl(records))
    _write_exact(
        publication_root / "report.md",
        render_extreme_report(summaries, rules=design.rules).encode("utf-8"),
    )
    manifest = seal_extreme_publication(publication_root)
    verification = verify_extreme_publication(publication_root)
    if not verification.valid:
        raise ValueError(f"sealed Extreme publication does not verify: {dataclasses.asdict(verification)}")
    return {
        "completed": len(completed),
        "blocked": len(blocked),
        "condition_cells": len(summaries),
        "repeatable": sum(item.status == "repeatable" for item in summaries),
        "unstable": sum(item.status == "unstable" for item in summaries),
        "manifest_entries": len(manifest.entries),
    }


def _result_lines(path: Path) -> tuple[dict[str, object], ...]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        values = tuple(json.loads(line) for line in lines)
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Extreme results JSONL is invalid or missing") from exc
    if not all(isinstance(item, dict) for item in values):
        raise ValueError("Extreme results JSONL must contain objects")
    return values


def validate_extreme_publication(root: Path, *, expected_conditions: int = 144) -> dict[str, int]:
    root = root.resolve()
    files = {item.name for item in root.iterdir() if item.is_file()}
    if files not in (ROOT_FILES, ROOT_FILES - {"SHA256SUMS"}):
        raise ValueError(f"publication root has missing or unexpected files: {sorted(files)}")
    directories = {item.name for item in root.iterdir() if item.is_dir()}
    if directories not in ({"rules", "runs"}, {"rules", "runs", "attempts"}):
        raise ValueError(f"publication root has missing or unexpected directories: {sorted(directories)}")
    if {item.name for item in (root / "rules").iterdir() if item.is_file()} != {"voices_v2.json"}:
        raise ValueError("publication rule directory is incomplete or unexpected")

    report = (root / "report.md").read_text(encoding="utf-8").lower()
    if any(value in report for value in FORBIDDEN_REPORT_LANGUAGE):
        raise ValueError("forbidden report language is present")

    results = _result_lines(root / "results.jsonl")
    if len(results) != expected_conditions:
        raise ValueError(
            f"Extreme publication requires exactly {expected_conditions} semantic conditions; found {len(results)}"
        )
    result_ids = {str(item.get("run_id", "")) for item in results}
    if len(result_ids) != expected_conditions or "" in result_ids:
        raise ValueError("Extreme result run IDs are empty or duplicated")

    runs_root = root / "runs"
    run_ids = {item.name for item in runs_root.iterdir() if item.is_dir()}
    store = ArtifactStore(runs_root, attempts_root=root / "attempts")
    for run_id in sorted(run_ids):
        store.inspect(run_id)
    attempt_ids = (
        {item.name for item in (root / "attempts").iterdir() if item.is_dir()}
        if (root / "attempts").is_dir()
        else set()
    )
    semantic_ids = run_ids | (attempt_ids - run_ids)
    if semantic_ids != result_ids:
        raise ValueError("Extreme run/attempt directories do not match results JSONL")
    if len(semantic_ids) != expected_conditions:
        raise ValueError(
            f"Extreme publication requires exactly {expected_conditions} semantic conditions; found {len(semantic_ids)}"
        )
    return {
        "completed": len(run_ids),
        "blocked": len(attempt_ids - run_ids),
        "semantic_conditions": len(semantic_ids),
    }


def seal_extreme_publication(root: Path, *, expected_conditions: int = 144) -> Manifest:
    validate_extreme_publication(root, expected_conditions=expected_conditions)
    return seal_directory(root)


def verify_extreme_publication(root: Path, *, expected_conditions: int = 144) -> VerificationResult:
    manifest = verify_manifest(root)
    errors: list[str] = []
    try:
        validate_extreme_publication(root, expected_conditions=expected_conditions)
    except (OSError, ValueError, RuntimeError) as exc:
        errors.append(str(exc))
    return VerificationResult(
        valid=manifest.valid and not errors,
        missing=manifest.missing,
        changed=manifest.changed,
        unexpected=manifest.unexpected,
        errors=(*manifest.errors, *errors),
    )


__all__ = (
    "publish_extreme_study",
    "seal_extreme_publication",
    "validate_extreme_publication",
    "verify_extreme_publication",
)
