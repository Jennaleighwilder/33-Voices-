from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voices_lab.artifacts import ArtifactStore
from voices_lab.cli import _remote_host_fingerprint, _utc_now
from voices_lab.config import load_rules
from voices_lab.matrix import model_identity_sha256, settings_sha256
from voices_lab.ollama import OllamaClient
from voices_lab.oracle import compute_all
from voices_lab.runner import RunOutcomeStatus
from voices_lab.scoring import SCORE_SCHEMA
from voices_lab.sealing import canonical_json, seal_directory
from voices_lab.transport import ManagedSshTunnel

from .config import (
    load_experiment_v2,
    load_rules_v2,
    load_sentences_v2,
    validate_contract_v2,
)
from .matrix import enumerate_stage_a, enumerate_stage_b, make_run_id_v2
from .oracle import expected_by_sentence, render_expected_v2
from .prompts import render_task_v2
from .publication import (
    copy_attempt_evidence,
    copy_verified_run_bundles,
    file_sha256,
    read_classified_attempt_records,
    read_verified_run_records,
    require_selection,
    require_stage_a_manifest,
    seal_evolution2_publication,
    selection_decisions,
    verify_evolution2_publication,
    write_selection_receipt,
)
from .reporting import (
    adjudicate_hypotheses_v2,
    render_report_v2,
    render_results_jsonl_v2,
    summarize_conditions_v2,
)
from .runner import RunnerV2
from .scoring import score_response_v2
from .selection import build_stage_b_references, select_boundaries
from .types import (
    ConditionReferenceV2,
    ExperimentSpecV2,
    RunConditionV2,
    SelectionDecisionV2,
    SentenceSpecV2,
)


LAB_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_EXPERIMENT = LAB_ROOT / "experiments" / "evolution_2.json"
DEFAULT_MODEL_SOURCES = LAB_ROOT / "model_sources" / "evolution_2.json"
DEFAULT_EXECUTION_IDENTITY = LAB_ROOT / "model_sources" / "evolution_2.execution.json"
DEFAULT_MODEL_RECEIPTS = LAB_ROOT / "runs" / "evolution_2" / "model_receipts"
DEFAULT_RUNS_ROOT = LAB_ROOT / "runs" / "evolution_2"
DEFAULT_PUBLICATION_ROOT = LAB_ROOT / "published" / "evolution_2"


@dataclass(frozen=True, slots=True)
class DesignV2:
    experiment_path: Path
    experiment: ExperimentSpecV2
    rules_by_catalog: dict[str, tuple[Any, ...]]
    rule_hashes: dict[str, str]
    sentences: tuple[SentenceSpecV2, ...]
    expected: dict[str, tuple[str, ...]]


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _canonical_equal(left: Any, right: Any) -> bool:
    return canonical_json(left) == canonical_json(right)


def _json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid or missing JSON object: {path}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"JSON file must contain an object: {path}")
    return value


def _write_exact(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != payload:
        raise ValueError(f"refusing to replace different evidence bytes: {path}")
    path.write_bytes(payload)


def load_design(path: Path) -> DesignV2:
    experiment = load_experiment_v2(path)
    rules_v1_path = (path.parent / experiment.rules_v1_file).resolve()
    rules_v2_path = (path.parent / experiment.rules_v2_file).resolve()
    sentences_path = (path.parent / experiment.sentences_file).resolve()
    rules_v1 = load_rules(rules_v1_path)
    rules_v2 = load_rules_v2(rules_v2_path)
    sentences = load_sentences_v2(sentences_path)
    validate_contract_v2(experiment, sentences, rules_v1, rules_v2)
    expected = {
        experiment.bridge_sentence_id: compute_all(rules_v1, experiment.bridge_sentence),
        **expected_by_sentence(rules_v2, sentences),
    }
    return DesignV2(
        experiment_path=path,
        experiment=experiment,
        rules_by_catalog={"voices_v1": rules_v1, "voices_v2": rules_v2},
        rule_hashes={
            "voices_v1": file_sha256(rules_v1_path),
            "voices_v2": file_sha256(rules_v2_path),
        },
        sentences=sentences,
        expected=expected,
    )


def _model_sources(path: Path) -> dict[str, dict[str, Any]]:
    value = _json(path)
    if not isinstance(value.get("models"), list):
        raise ValueError("model source manifest has no models list")
    result: dict[str, dict[str, Any]] = {}
    for item in value["models"]:
        if not isinstance(item, dict):
            raise ValueError("model source must be an object")
        slot = str(item.get("slot_id", ""))
        if not slot or slot in result:
            raise ValueError("model source slot is empty or duplicated")
        result[slot] = dict(item)
    return result


def load_model_identities(
    design: DesignV2,
    model_sources: Path,
    receipts_dir: Path,
    execution_identity: Path,
) -> dict[str, dict[str, Any]]:
    sources = _model_sources(model_sources)
    execution = _json(execution_identity)
    if execution.get("schema") != "voices-lab.execution-identity.v2":
        raise ValueError("Evolution 2 execution identity schema is invalid")
    engine_version = execution.get("engine_version")
    fingerprint = execution.get("execution_fingerprint", execution.get("host_fingerprint"))
    if not isinstance(engine_version, str) or not isinstance(fingerprint, str):
        raise ValueError("Evolution 2 execution identity is incomplete")
    if execution.get("model_sources_sha256") != file_sha256(model_sources):
        raise ValueError("execution identity does not bind the model source manifest")
    digests = execution.get("model_digests")
    if not isinstance(digests, list):
        raise ValueError("execution identity has no model digest list")
    execution_digests = {
        str(item.get("slot_id")): str(item.get("ollama_digest"))
        for item in digests
        if isinstance(item, dict)
    }

    result: dict[str, dict[str, Any]] = {}
    for model in design.experiment.models:
        source = sources.get(model.slot_id)
        if source is None:
            raise ValueError(f"model source is missing {model.slot_id}")
        if (
            source.get("repo_id") != model.repository_id
            or source.get("runtime_name") != model.runtime_name
            or source.get("quantization") != model.quantization
        ):
            raise ValueError(f"model source identity mismatch for {model.slot_id}")
        receipt = _json(receipts_dir / f"{model.slot_id}.json")
        if receipt.get("runtime_name") != model.runtime_name:
            raise ValueError(f"model receipt runtime mismatch for {model.slot_id}")
        if receipt.get("ollama_digest") != source.get("ollama_digest") or execution_digests.get(
            model.slot_id
        ) != source.get("ollama_digest"):
            raise ValueError(f"model digest mismatch for {model.slot_id}")
        template = receipt.get("registered_template")
        stops = receipt.get("default_stops")
        if not isinstance(template, str) or not isinstance(stops, list) or not all(
            isinstance(item, str) for item in stops
        ):
            raise ValueError(f"model receipt template or stops are incomplete for {model.slot_id}")
        identity = {
            **source,
            "family": model.family,
            "tier": model.tier,
            "repository_id": model.repository_id,
            "engine_version": engine_version,
            "execution_fingerprint": fingerprint,
            "parameter_count": receipt.get("parameter_count"),
            "native_template": template,
            "native_template_sha256": _sha256_bytes(template.encode("utf-8")),
            "default_stops": stops,
            "default_stop_sha256": _sha256_bytes(
                json.dumps(
                    stops,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ),
            "verified": True,
        }
        identity["model_identity_sha256"] = model_identity_sha256(identity)
        result[model.slot_id] = identity
    if set(result) != {item.slot_id for item in design.experiment.models}:
        raise ValueError("model identities do not cover the official panel")
    return result


def _identity_hash(identity: dict[str, Any]) -> str:
    value = identity.get("model_identity_sha256")
    if isinstance(value, str) and len(value) == 64:
        return value
    return model_identity_sha256(identity)


def _condition_record(design: DesignV2, inventory: dict[str, dict[str, Any]], condition: RunConditionV2) -> dict[str, Any]:
    identity = inventory[condition.model_slot_id]
    rules = design.rules_by_catalog[condition.rule_catalog]
    prompt = render_task_v2(
        design.experiment,
        rules,
        design.sentences,
        condition.sentence_id,
        condition.prompt_mode,
        design.expected,
    )
    prompt_hash = _sha256_bytes(prompt)
    identity_hash = _identity_hash(identity)
    settings_hash = settings_sha256(design.experiment.decoding)
    run_id = make_run_id_v2(
        condition,
        task_prompt_sha256=prompt_hash,
        model_identity_sha256=identity_hash,
        decoding_settings_sha256=settings_hash,
        native_template_sha256=str(identity["native_template_sha256"]),
        default_stop_sha256=str(identity["default_stop_sha256"]),
    )
    return {
        "condition": dataclasses.asdict(condition),
        "run_id": run_id,
        "task_prompt_sha256": prompt_hash,
        "model_identity_sha256": identity_hash,
        "decoding_settings_sha256": settings_hash,
        "native_template_sha256": identity["native_template_sha256"],
        "default_stop_sha256": identity["default_stop_sha256"],
    }


def build_dry_run_plan(
    design: DesignV2,
    inventory: dict[str, dict[str, Any]],
    stage: str,
    *,
    selections: tuple[SelectionDecisionV2, ...] = (),
    source_records: tuple[dict[str, Any], ...] = (),
) -> dict[str, Any]:
    if stage == "stage_a":
        conditions = enumerate_stage_a(design.experiment, inventory)
        references: tuple[ConditionReferenceV2, ...] = ()
    elif stage == "stage_b":
        conditions = enumerate_stage_b(design.experiment, selections)
        references = build_stage_b_references(conditions, source_records)
    else:
        raise ValueError(f"unsupported stage: {stage}")
    reference_conditions = {item.condition for item in references}
    records = tuple(_condition_record(design, inventory, condition) for condition in conditions)
    new_records = tuple(
        record
        for record, condition in zip(records, conditions)
        if condition not in reference_conditions
    )
    return {
        "stage": stage,
        "conditions": records,
        "references": tuple(dataclasses.asdict(item) for item in references),
        "new_conditions": new_records,
    }


def _add_design(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--experiment", type=Path, default=DEFAULT_EXPERIMENT)
    parser.add_argument("--model-sources", type=Path, default=DEFAULT_MODEL_SOURCES)
    parser.add_argument("--model-receipts", type=Path, default=DEFAULT_MODEL_RECEIPTS)
    parser.add_argument("--execution-identity", type=Path, default=DEFAULT_EXECUTION_IDENTITY)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voices-lab.evolution2",
        description="33 Voices Evolution 2 laboratory",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate-spec")
    validate.add_argument("--experiment", type=Path, default=DEFAULT_EXPERIMENT)
    gold = commands.add_parser("generate-gold")
    gold.add_argument("--experiment", type=Path, default=DEFAULT_EXPERIMENT)
    inventory = commands.add_parser("inventory-models")
    _add_design(inventory)
    inventory.add_argument("--ssh-host", required=True)
    dry_run = commands.add_parser("dry-run")
    _add_design(dry_run)
    dry_run.add_argument("--stage", choices=("stage_a", "stage_b"), required=True)
    dry_run.add_argument("--publication-root", type=Path, default=DEFAULT_PUBLICATION_ROOT)
    dry_run.add_argument("--json", action="store_true")
    run = commands.add_parser("run")
    _add_design(run)
    run.add_argument("--stage", choices=("stage_a", "stage_b"), required=True)
    run.add_argument("--ssh-host", required=True)
    run.add_argument("--runs-root", type=Path, default=DEFAULT_RUNS_ROOT)
    run.add_argument("--publication-root", type=Path, default=DEFAULT_PUBLICATION_ROOT)
    run.add_argument("--resume", action="store_true")
    run.add_argument("--max-runs", type=int)
    run.add_argument("--model-slot")
    run.add_argument("--sentence-id")
    run.add_argument("--prompt-mode")
    run.add_argument("--replicate", type=int)
    for name in ("report-stage-a", "seal-stage-a", "select", "report-stage-b", "seal-stage-b", "publish"):
        command = commands.add_parser(name)
        _add_design(command)
        command.add_argument("--runs-root", type=Path, default=DEFAULT_RUNS_ROOT)
        command.add_argument("--publication-root", type=Path, default=DEFAULT_PUBLICATION_ROOT)
    verify = commands.add_parser("verify")
    verify.add_argument("path", type=Path, nargs="?", default=DEFAULT_PUBLICATION_ROOT)
    return parser


def _print(value: Any) -> None:
    print(json.dumps(value, sort_keys=True, separators=(",", ":")))


def _load_operational(args: argparse.Namespace) -> tuple[DesignV2, dict[str, dict[str, Any]]]:
    design = load_design(args.experiment)
    identities = load_model_identities(
        design,
        args.model_sources,
        args.model_receipts,
        args.execution_identity,
    )
    return design, identities


def _stage_context(
    stage: str,
    publication_root: Path,
) -> tuple[tuple[SelectionDecisionV2, ...], tuple[dict[str, Any], ...]]:
    if stage == "stage_a":
        return (), ()
    require_selection(publication_root)
    return selection_decisions(publication_root), read_verified_run_records(publication_root / "stage_a")


def _filtered_conditions(args: argparse.Namespace, conditions: tuple[RunConditionV2, ...]) -> tuple[RunConditionV2, ...]:
    result = tuple(
        item
        for item in conditions
        if (args.model_slot is None or item.model_slot_id == args.model_slot)
        and (args.sentence_id is None or item.sentence_id == args.sentence_id)
        and (args.prompt_mode is None or item.prompt_mode == args.prompt_mode)
        and (args.replicate is None or item.replicate == args.replicate)
    )
    if not result:
        raise ValueError("run filters selected no conditions")
    return result


def execute_stage(args: argparse.Namespace) -> int:
    design, identities = _load_operational(args)
    selections, sources = _stage_context(args.stage, args.publication_root)
    conditions = (
        enumerate_stage_a(design.experiment, identities)
        if args.stage == "stage_a"
        else enumerate_stage_b(design.experiment, selections)
    )
    if args.stage == "stage_b":
        references = build_stage_b_references(conditions, sources)
        referenced = {item.condition for item in references}
        conditions = tuple(item for item in conditions if item not in referenced)
    conditions = _filtered_conditions(args, conditions)
    store = ArtifactStore(
        args.runs_root / args.stage / "runs",
        attempts_root=args.runs_root / args.stage / "attempts",
    )
    fingerprint = _remote_host_fingerprint(args.ssh_host)
    expected_fingerprints = {str(item["execution_fingerprint"]) for item in identities.values()}
    if expected_fingerprints != {fingerprint}:
        raise ValueError("authenticated execution-body fingerprint changed")
    with ManagedSshTunnel(args.ssh_host) as tunnel:
        client = OllamaClient(tunnel.base_url, timeout=600)
        runner_identities = {
            slot: {
                key: value
                for key, value in identity.items()
                if key != "model_identity_sha256"
            }
            for slot, identity in identities.items()
        }
        runner = RunnerV2(
            experiment=design.experiment,
            rules_by_catalog=design.rules_by_catalog,
            sentences=design.sentences,
            expected=design.expected,
            rule_catalog_sha256=design.rule_hashes,
            model_identities=runner_identities,
            adapter=client,
            store=store,
            execution_fingerprint=lambda: fingerprint,
            now=_utc_now,
        )
        outcomes = runner.run_batch(
            conditions,
            resume=args.resume,
            max_runs=args.max_runs,
        )
    _print({"outcomes": [{"run_id": item.run_id, "status": item.status.value} for item in outcomes]})
    return 1 if any(item.status is RunOutcomeStatus.ATTEMPT_FAILED for item in outcomes) else 0


def _validate_record_ids(
    design: DesignV2,
    identities: dict[str, dict[str, Any]],
    stage: str,
    records: tuple[dict[str, Any], ...],
    selections: tuple[SelectionDecisionV2, ...] = (),
    source_records: tuple[dict[str, Any], ...] = (),
) -> None:
    plan = build_dry_run_plan(
        design,
        identities,
        stage,
        selections=selections,
        source_records=source_records,
    )
    expected = {str(item["run_id"]) for item in plan["new_conditions"]}
    actual = {str(item["run_id"]) for item in records}
    if expected != actual:
        raise ValueError(
            f"{stage} run matrix mismatch; missing={sorted(expected - actual)} "
            f"unexpected={sorted(actual - expected)}"
        )


def _validate_verified_records(
    design: DesignV2,
    identities: dict[str, dict[str, Any]],
    stage_root: Path,
    records: tuple[dict[str, Any], ...],
) -> None:
    for record in records:
        condition_value = record.get("condition")
        condition = (
            condition_value
            if isinstance(condition_value, RunConditionV2)
            else RunConditionV2(**condition_value)
        )
        planned = _condition_record(design, identities, condition)
        run_id = str(record.get("run_id", ""))
        if planned["run_id"] != run_id:
            raise ValueError(f"run identity differs from frozen inputs: {run_id}")
        identity = {
            key: value
            for key, value in identities[condition.model_slot_id].items()
            if key != "model_identity_sha256"
        }
        wanted_model = {
            **identity,
            "model_identity_sha256": str(
                identities[condition.model_slot_id]["model_identity_sha256"]
            ),
        }
        if record.get("model") != wanted_model:
            raise ValueError(f"run model identity differs from the frozen panel: {run_id}")
        rules = design.rules_by_catalog[condition.rule_catalog]
        prompt = render_task_v2(
            design.experiment,
            rules,
            design.sentences,
            condition.sentence_id,
            condition.prompt_mode,
            design.expected,
        )
        run_path = stage_root / "runs" / run_id
        if (run_path / "prompt.txt").read_bytes() != prompt:
            raise ValueError(f"run prompt differs from the frozen renderer: {run_id}")
        wanted_request = {
            "model": identity["runtime_name"],
            "prompt": prompt.decode("utf-8"),
            "raw": False,
            "stream": False,
            "options": {
                "temperature": design.experiment.decoding.temperature,
                "seed": design.experiment.decoding.seed,
                "num_predict": design.experiment.decoding.num_predict,
                "num_ctx": design.experiment.decoding.num_ctx,
            },
        }
        if record.get("request") != wanted_request:
            raise ValueError(f"run request differs from frozen native-template controls: {run_id}")
        response = (run_path / "response.txt").read_bytes()
        runtime = record.get("runtime")
        if not isinstance(runtime, dict):
            raise ValueError(f"run runtime record is missing: {run_id}")
        runtime_checks = {
            "engine_version": identity["engine_version"],
            "execution_fingerprint": identity["execution_fingerprint"],
            "model_digest": identity["ollama_digest"],
            "native_template_sha256": identity["native_template_sha256"],
            "default_stop_sha256": identity["default_stop_sha256"],
            "prompt_sha256": _sha256_bytes(prompt),
            "response_sha256": _sha256_bytes(response),
        }
        for field, wanted in runtime_checks.items():
            if runtime.get(field) != wanted:
                raise ValueError(f"run runtime {field} differs from frozen bytes: {run_id}")
        ollama = runtime.get("ollama")
        if not isinstance(ollama, dict) or ollama.get("done") is not True:
            raise ValueError(f"run runtime is not affirmatively complete: {run_id}")
        wanted_score = {
            "schema": SCORE_SCHEMA,
            **score_response_v2(
                response,
                design.expected[condition.sentence_id],
                sentence_id=condition.sentence_id,
                rule_catalog_sha256=design.rule_hashes[condition.rule_catalog],
                prompt_mode=condition.prompt_mode,
            ),
        }
        if not _canonical_equal(record.get("score"), wanted_score):
            raise ValueError(f"run score differs from receipt-verified response bytes: {run_id}")


def _read_stage_records(
    design: DesignV2,
    identities: dict[str, dict[str, Any]],
    stage_root: Path,
    stage: str,
    *,
    selections: tuple[SelectionDecisionV2, ...] = (),
    source_records: tuple[dict[str, Any], ...] = (),
) -> tuple[
    tuple[dict[str, Any], ...],
    tuple[dict[str, Any], ...],
    tuple[dict[str, Any], ...],
]:
    completed = read_verified_run_records(stage_root)
    plan = build_dry_run_plan(
        design,
        identities,
        stage,
        selections=selections,
        source_records=source_records,
    )
    blocked = read_classified_attempt_records(
        stage_root,
        plan["new_conditions"],
        identities,
    )
    return completed, blocked, (*completed, *blocked)


def _model_metadata(identities: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], ...]:
    return tuple(
        {
            key: value
            for key, value in identity.items()
            if key
            in {
                "slot_id",
                "family",
                "tier",
                "repository_id",
                "source_revision",
                "source_files",
                "gguf_sha256",
                "ollama_digest",
                "parameter_count",
                "native_template_sha256",
                "default_stops",
                "engine_version",
                "execution_fingerprint",
            }
        }
        for identity in identities.values()
    )


def _report_stage_a(args: argparse.Namespace) -> dict[str, Any]:
    design, identities = _load_operational(args)
    completed, blocked, records = _read_stage_records(
        design,
        identities,
        args.runs_root / "stage_a",
        "stage_a",
    )
    if len(records) != 72:
        raise ValueError(
            "Stage A report requires exactly 72 completed or classified conditions; "
            f"found {len(records)}"
        )
    _validate_record_ids(design, identities, "stage_a", records)
    _validate_verified_records(design, identities, args.runs_root / "stage_a", completed)
    decisions = select_boundaries(design.experiment, completed)
    summaries = summarize_conditions_v2(records, ())
    hypotheses = adjudicate_hypotheses_v2(summaries, decisions)
    destination = args.publication_root / "stage_a"
    copy_verified_run_bundles(completed, destination / "runs", args.runs_root / "stage_a")
    copy_attempt_evidence(destination / "attempts", args.runs_root / "stage_a")
    _write_exact(destination / "results.jsonl", render_results_jsonl_v2(records, ()))
    _write_exact(
        destination / "report.md",
        render_report_v2(
            summaries,
            hypotheses,
            selections=decisions,
            rules=design.rules_by_catalog["voices_v2"],
            model_metadata=_model_metadata(identities),
        ).encode("utf-8"),
    )
    return {
        "runs": len(completed),
        "blocked": len(blocked),
        "semantic_conditions": len(records),
        "condition_cells": len(summaries),
    }


def _seal_stage_a(args: argparse.Namespace) -> dict[str, Any]:
    if (args.publication_root / "selection.json").exists():
        raise ValueError("Stage A cannot be resealed after selection exists")
    design, identities = _load_operational(args)
    stage = args.publication_root / "stage_a"
    _completed, _blocked, records = _read_stage_records(
        design,
        identities,
        stage,
        "stage_a",
    )
    if len(records) != 72:
        raise ValueError("Stage A seal requires 72 completed or classified conditions")
    manifest = seal_directory(stage)
    return {"entries": len(manifest.entries), "status": "sealed"}


def _select(args: argparse.Namespace) -> dict[str, Any]:
    design, identities = _load_operational(args)
    require_stage_a_manifest(args.publication_root)
    completed, _blocked, records = _read_stage_records(
        design,
        identities,
        args.publication_root / "stage_a",
        "stage_a",
    )
    _validate_record_ids(design, identities, "stage_a", records)
    _validate_verified_records(design, identities, args.publication_root / "stage_a", completed)
    decisions = select_boundaries(design.experiment, completed)
    write_selection_receipt(args.publication_root, decisions)
    return {"selections": [dataclasses.asdict(item) for item in decisions]}


def _read_references(path: Path) -> tuple[ConditionReferenceV2, ...]:
    value = _json(path)
    items = value.get("references")
    if value.get("schema") != "voices-lab.references.v2" or not isinstance(items, list):
        raise ValueError("references file is invalid")
    result = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("condition"), dict):
            raise ValueError("reference record is invalid")
        result.append(
            ConditionReferenceV2(
                condition=RunConditionV2(**item["condition"]),
                source_stage=str(item["source_stage"]),
                source_run_id=str(item["source_run_id"]),
                receipt_sha256=str(item["receipt_sha256"]),
                response_sha256=str(item["response_sha256"]),
                score_sha256=str(item["score_sha256"]),
            )
        )
    return tuple(result)


def _report_stage_b(args: argparse.Namespace) -> dict[str, Any]:
    design, identities = _load_operational(args)
    decisions = selection_decisions(args.publication_root)
    stage_a_completed, _stage_a_blocked, stage_a = _read_stage_records(
        design,
        identities,
        args.publication_root / "stage_a",
        "stage_a",
    )
    _validate_record_ids(design, identities, "stage_a", stage_a)
    _validate_verified_records(
        design,
        identities,
        args.publication_root / "stage_a",
        stage_a_completed,
    )
    conditions = enumerate_stage_b(design.experiment, decisions)
    references = build_stage_b_references(conditions, stage_a_completed)
    completed, blocked, records = _read_stage_records(
        design,
        identities,
        args.runs_root / "stage_b",
        "stage_b",
        selections=decisions,
        source_records=stage_a_completed,
    )
    wanted_new = len(conditions) - len(references)
    if len(records) != wanted_new:
        raise ValueError(
            "Stage B report requires exactly "
            f"{wanted_new} new completed or classified conditions; found {len(records)}"
        )
    _validate_record_ids(
        design,
        identities,
        "stage_b",
        records,
        decisions,
        stage_a_completed,
    )
    _validate_verified_records(design, identities, args.runs_root / "stage_b", completed)
    summaries = summarize_conditions_v2((*stage_a, *records), references)
    hypotheses = adjudicate_hypotheses_v2(summaries, decisions)
    destination = args.publication_root / "stage_b"
    copy_verified_run_bundles(completed, destination / "runs", args.runs_root / "stage_b")
    copy_attempt_evidence(destination / "attempts", args.runs_root / "stage_b")
    _write_exact(
        destination / "references.json",
        canonical_json(
            {
                "schema": "voices-lab.references.v2",
                "references": [dataclasses.asdict(item) for item in references],
            }
        ),
    )
    _write_exact(
        destination / "metadata.json",
        canonical_json(
            {
                "schema": "voices-lab.stage-b-metadata.v2",
                "selection_sha256": file_sha256(args.publication_root / "selection.json"),
            }
        ),
    )
    _write_exact(destination / "results.jsonl", render_results_jsonl_v2(records, references))
    _write_exact(
        destination / "report.md",
        render_report_v2(
            summaries,
            hypotheses,
            selections=decisions,
            rules=design.rules_by_catalog["voices_v2"],
            model_metadata=_model_metadata(identities),
        ).encode("utf-8"),
    )
    return {
        "new_runs": len(completed),
        "blocked": len(blocked),
        "references": len(references),
        "semantic_conditions": len(conditions),
    }


def _seal_stage_b(args: argparse.Namespace) -> dict[str, Any]:
    require_selection(args.publication_root)
    stage = args.publication_root / "stage_b"
    if not (stage / "metadata.json").is_file() or not (stage / "references.json").is_file():
        raise ValueError("Stage B report and metadata must exist before sealing")
    manifest = seal_directory(stage)
    return {"entries": len(manifest.entries), "status": "sealed"}


def _published_experiment(design: DesignV2) -> bytes:
    value = _json(design.experiment_path)
    value["files"] = {
        "rules_v1": "rules/voices_v1.json",
        "rules_v2": "rules/voices_v2.json",
        "sentences": "sentences.json",
    }
    return (json.dumps(value, indent=2) + "\n").encode("utf-8")


def _publish(args: argparse.Namespace) -> dict[str, Any]:
    design, identities = _load_operational(args)
    require_stage_a_manifest(args.publication_root)
    require_selection(args.publication_root)
    stage_b_manifest = args.publication_root / "stage_b" / "SHA256SUMS"
    if not stage_b_manifest.is_file():
        raise ValueError("Stage B manifest is required before publication")
    decisions = selection_decisions(args.publication_root)
    stage_a_completed, _stage_a_blocked, stage_a = _read_stage_records(
        design,
        identities,
        args.publication_root / "stage_a",
        "stage_a",
    )
    stage_b_completed, _stage_b_blocked, stage_b = _read_stage_records(
        design,
        identities,
        args.publication_root / "stage_b",
        "stage_b",
        selections=decisions,
        source_records=stage_a_completed,
    )
    _validate_record_ids(design, identities, "stage_a", stage_a)
    _validate_verified_records(
        design, identities, args.publication_root / "stage_a", stage_a_completed
    )
    _validate_record_ids(
        design,
        identities,
        "stage_b",
        stage_b,
        decisions,
        stage_a_completed,
    )
    _validate_verified_records(
        design, identities, args.publication_root / "stage_b", stage_b_completed
    )
    references = _read_references(args.publication_root / "stage_b" / "references.json")
    summaries = summarize_conditions_v2((*stage_a, *stage_b), references)
    hypotheses = adjudicate_hypotheses_v2(summaries, decisions)

    _write_exact(args.publication_root / "experiment.json", _published_experiment(design))
    sentences_source = (args.experiment.parent / design.experiment.sentences_file).resolve()
    rules_v1_source = (args.experiment.parent / design.experiment.rules_v1_file).resolve()
    rules_v2_source = (args.experiment.parent / design.experiment.rules_v2_file).resolve()
    _write_exact(args.publication_root / "sentences.json", sentences_source.read_bytes())
    _write_exact(args.publication_root / "rules" / "voices_v1.json", rules_v1_source.read_bytes())
    _write_exact(args.publication_root / "rules" / "voices_v2.json", rules_v2_source.read_bytes())
    _write_exact(args.publication_root / "model_sources.json", args.model_sources.read_bytes())
    _write_exact(
        args.publication_root / "execution_identity.json",
        args.execution_identity.read_bytes(),
    )
    _write_exact(
        args.publication_root / "results.jsonl",
        render_results_jsonl_v2((*stage_a, *stage_b), references),
    )
    _write_exact(
        args.publication_root / "report.md",
        render_report_v2(
            summaries,
            hypotheses,
            selections=decisions,
            rules=design.rules_by_catalog["voices_v2"],
            model_metadata=_model_metadata(identities),
        ).encode("utf-8"),
    )
    manifest = seal_evolution2_publication(args.publication_root)
    return {"entries": len(manifest.entries), "status": "sealed"}


def _published_identities(
    design: DesignV2,
    publication_root: Path,
    stage_a: tuple[dict[str, Any], ...],
) -> dict[str, dict[str, Any]]:
    sources = _model_sources(publication_root / "model_sources.json")
    execution = _json(publication_root / "execution_identity.json")
    if execution.get("schema") != "voices-lab.execution-identity.v2":
        raise ValueError("published execution identity schema is invalid")
    if execution.get("model_sources_sha256") != file_sha256(
        publication_root / "model_sources.json"
    ):
        raise ValueError("published execution identity does not bind model_sources.json")
    engine_version = execution.get("engine_version")
    fingerprint = execution.get("execution_fingerprint", execution.get("host_fingerprint"))
    digest_items = execution.get("model_digests")
    if not isinstance(engine_version, str) or not isinstance(fingerprint, str) or not isinstance(
        digest_items, list
    ):
        raise ValueError("published execution identity is incomplete")
    execution_digests = {
        str(item.get("slot_id")): str(item.get("ollama_digest"))
        for item in digest_items
        if isinstance(item, dict)
    }
    records_by_slot: dict[str, list[dict[str, Any]]] = {}
    for record in stage_a:
        condition = record["condition"]
        slot = condition.model_slot_id
        records_by_slot.setdefault(slot, []).append(record)
    identities: dict[str, dict[str, Any]] = {}
    for model in design.experiment.models:
        records = records_by_slot.get(model.slot_id, [])
        if not records:
            raise ValueError(f"published Stage A has no identity for {model.slot_id}")
        encoded = {canonical_json(record["model"]) for record in records}
        if len(encoded) != 1:
            raise ValueError(f"published model identity varies for {model.slot_id}")
        identity = dict(records[0]["model"])
        stored_hash = identity.pop("model_identity_sha256", None)
        if stored_hash != model_identity_sha256(identity):
            raise ValueError(f"published model identity hash differs for {model.slot_id}")
        source = sources.get(model.slot_id)
        if source is None:
            raise ValueError(f"published model source is missing {model.slot_id}")
        for field in (
            "slot_id",
            "repo_id",
            "runtime_name",
            "source_revision",
            "source_files",
            "gguf_sha256",
            "ollama_digest",
            "quantization",
        ):
            if identity.get(field) != source.get(field):
                raise ValueError(f"published model source {field} differs for {model.slot_id}")
        if (
            identity.get("family") != model.family
            or identity.get("tier") != model.tier
            or identity.get("repository_id") != model.repository_id
            or identity.get("engine_version") != engine_version
            or identity.get("execution_fingerprint") != fingerprint
            or execution_digests.get(model.slot_id) != identity.get("ollama_digest")
        ):
            raise ValueError(f"published execution/model identity differs for {model.slot_id}")
        identity["model_identity_sha256"] = stored_hash
        identities[model.slot_id] = identity
    return identities


def _verify_publication_content(publication_root: Path) -> None:
    design = load_design(publication_root / "experiment.json")
    stage_a_completed = read_verified_run_records(publication_root / "stage_a")
    identities = _published_identities(design, publication_root, stage_a_completed)
    stage_a_completed, _stage_a_blocked, stage_a = _read_stage_records(
        design,
        identities,
        publication_root / "stage_a",
        "stage_a",
    )
    _validate_record_ids(design, identities, "stage_a", stage_a)
    _validate_verified_records(
        design, identities, publication_root / "stage_a", stage_a_completed
    )
    decisions = select_boundaries(design.experiment, stage_a_completed)
    if decisions != selection_decisions(publication_root):
        raise ValueError("selection receipt does not recompute from sealed Stage A bytes")
    wanted_selection = canonical_json(
        {
            "schema": "voices-lab.selection.v2",
            "stage_a_manifest_sha256": file_sha256(
                publication_root / "stage_a" / "SHA256SUMS"
            ),
            "selections": [dataclasses.asdict(item) for item in decisions],
        }
    )
    if (publication_root / "selection.json").read_bytes() != wanted_selection:
        raise ValueError("selection receipt bytes do not match the recomputed decisions")

    stage_b_completed, _stage_b_blocked, stage_b = _read_stage_records(
        design,
        identities,
        publication_root / "stage_b",
        "stage_b",
        selections=decisions,
        source_records=stage_a_completed,
    )
    expected_conditions = enumerate_stage_b(design.experiment, decisions)
    expected_references = build_stage_b_references(expected_conditions, stage_a_completed)
    references = _read_references(publication_root / "stage_b" / "references.json")
    if references != expected_references:
        raise ValueError("Stage B references do not recompute from Stage A bytes")
    _validate_record_ids(
        design,
        identities,
        "stage_b",
        stage_b,
        decisions,
        stage_a_completed,
    )
    _validate_verified_records(
        design, identities, publication_root / "stage_b", stage_b_completed
    )

    stage_a_summaries = summarize_conditions_v2(stage_a, ())
    stage_a_hypotheses = adjudicate_hypotheses_v2(stage_a_summaries, decisions)
    combined_summaries = summarize_conditions_v2((*stage_a, *stage_b), references)
    combined_hypotheses = adjudicate_hypotheses_v2(combined_summaries, decisions)
    metadata = _model_metadata(identities)
    rules = design.rules_by_catalog["voices_v2"]
    expected_files = {
        publication_root / "stage_a" / "results.jsonl": render_results_jsonl_v2(stage_a, ()),
        publication_root / "stage_a" / "report.md": render_report_v2(
            stage_a_summaries,
            stage_a_hypotheses,
            selections=decisions,
            rules=rules,
            model_metadata=metadata,
        ).encode("utf-8"),
        publication_root / "stage_b" / "results.jsonl": render_results_jsonl_v2(
            stage_b, references
        ),
        publication_root / "stage_b" / "report.md": render_report_v2(
            combined_summaries,
            combined_hypotheses,
            selections=decisions,
            rules=rules,
            model_metadata=metadata,
        ).encode("utf-8"),
        publication_root / "results.jsonl": render_results_jsonl_v2(
            (*stage_a, *stage_b), references
        ),
        publication_root / "report.md": render_report_v2(
            combined_summaries,
            combined_hypotheses,
            selections=decisions,
            rules=rules,
            model_metadata=metadata,
        ).encode("utf-8"),
    }
    for path, wanted in expected_files.items():
        if path.read_bytes() != wanted:
            raise ValueError(f"published derived file does not recompute: {path.relative_to(publication_root)}")


def _validate_gold(design: DesignV2) -> dict[str, Any]:
    fixture_root = LAB_ROOT / "fixtures" / "evolution_2"
    hashes: dict[str, str] = {}
    for sentence_id in ("W01", "T01", "T02", "T03", "T04", "T05"):
        expected = render_expected_v2(design.expected[sentence_id])
        path = fixture_root / f"{sentence_id}_expected.txt"
        if path.read_bytes() != expected:
            raise ValueError(f"gold fixture differs from oracle: {path.name}")
        hashes[path.name] = _sha256_bytes(expected)
    prompt_fixtures = (
        ("W01", "direct_compute"),
        ("T01", "label_scaffold"),
        ("T01", "one_shot_transfer"),
    )
    for sentence_id, mode in prompt_fixtures:
        rules = design.rules_by_catalog["voices_v2"]
        rendered = render_task_v2(
            design.experiment,
            rules,
            design.sentences,
            sentence_id,
            mode,
            design.expected,
        )
        path = fixture_root / "prompts" / f"{sentence_id}_{mode}.txt"
        if path.read_bytes() != rendered:
            raise ValueError(f"prompt fixture differs from renderer: {path.name}")
        hashes[f"prompts/{path.name}"] = _sha256_bytes(rendered)
    return {"status": "valid", "sha256": hashes}


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "validate-spec":
        design = load_design(args.experiment)
        _print({"experiment_id": design.experiment.experiment_id, "status": "valid"})
        return 0
    if args.command == "generate-gold":
        _print(_validate_gold(load_design(args.experiment)))
        return 0
    if args.command == "run":
        return execute_stage(args)
    if args.command == "inventory-models":
        design, identities = _load_operational(args)
        expected = {
            str(item["runtime_name"]): str(item["ollama_digest"])
            for item in identities.values()
        }
        with ManagedSshTunnel(args.ssh_host) as tunnel:
            client = OllamaClient(tunnel.base_url)
            inventory = client.inventory(expected=expected)
            version = client.version()
            for model in design.experiment.models:
                shown = client.show(model.runtime_name)
                if shown.get("template") != identities[model.slot_id]["native_template"]:
                    raise ValueError(f"native template drift for {model.slot_id}")
        _print({"engine_version": version, "models": len(inventory.models), "status": "verified"})
        return 0
    if args.command == "dry-run":
        design, identities = _load_operational(args)
        selections, sources = _stage_context(args.stage, args.publication_root)
        plan = build_dry_run_plan(
            design,
            identities,
            args.stage,
            selections=selections,
            source_records=sources,
        )
        if args.json:
            _print(plan)
        else:
            for record in plan["new_conditions"]:
                print(record["run_id"])
        return 0
    handlers = {
        "report-stage-a": _report_stage_a,
        "seal-stage-a": _seal_stage_a,
        "select": _select,
        "report-stage-b": _report_stage_b,
        "seal-stage-b": _seal_stage_b,
        "publish": _publish,
    }
    if args.command in handlers:
        _print(handlers[args.command](args))
        return 0
    if args.command == "verify":
        result = verify_evolution2_publication(args.path)
        if result.valid:
            try:
                _verify_publication_content(args.path)
            except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
                result = dataclasses.replace(
                    result,
                    valid=False,
                    errors=(*result.errors, f"publication: {exc}"),
                )
        _print(dataclasses.asdict(result))
        return 0 if result.valid else 1
    raise AssertionError(args.command)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(sys.argv[1:] if argv is None else argv)
        return _dispatch(args)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
