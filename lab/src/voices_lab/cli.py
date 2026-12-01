from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .artifacts import ArtifactStore
from .config import load_experiment, load_rules, validate_contract
from .matrix import enumerate_conditions, make_run_id, model_identity_sha256, settings_sha256
from .ollama import OllamaClient
from .oracle import compute_all, render_expected
from .prompts import apply_envelope, render_task
from .reporting import (
    adjudicate_hypotheses,
    render_report,
    render_results_jsonl,
    summarize_conditions,
)
from .runner import RunOutcomeStatus, Runner
from .scoring import SCORE_SCHEMA, score_response
from .sealing import seal_directory, verify_manifest
from .transport import ManagedSshTunnel


LAB_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXPERIMENT = LAB_ROOT / "experiments" / "evolution_1.json"
DEFAULT_MODEL_SOURCES = LAB_ROOT / "model_sources" / "evolution_1.json"
DEFAULT_RUNTIME_METADATA = LAB_ROOT / "model_sources" / "evolution_1.runtime.json"
DEFAULT_EXECUTION_METADATA = LAB_ROOT / "model_sources" / "evolution_1.execution.json"
DEFAULT_RUNS_ROOT = LAB_ROOT / "runs" / "evolution_1"


def _add_experiment(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--experiment", type=Path, default=DEFAULT_EXPERIMENT)


def _add_sources(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--model-sources", type=Path, default=DEFAULT_MODEL_SOURCES)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="voices-lab", description="33 Voices Evolution 1 laboratory")
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate-spec", help="validate the frozen experiment and rule contracts")
    _add_experiment(validate)

    gold = commands.add_parser("generate-gold", help="recompute and verify frozen gold and prompt bytes")
    _add_experiment(gold)

    inventory = commands.add_parser("inventory-models", help="verify live model identities through SSH")
    _add_experiment(inventory)
    _add_sources(inventory)
    inventory.add_argument("--ssh-host", required=True)

    dry_run = commands.add_parser("dry-run", help="enumerate the immutable run matrix")
    _add_experiment(dry_run)
    _add_sources(dry_run)
    dry_run.add_argument("--json", action="store_true")

    run = commands.add_parser("run", help="execute missing experiment cells")
    _add_experiment(run)
    _add_sources(run)
    run.add_argument("--ssh-host", required=True)
    run.add_argument("--runs-root", type=Path, default=DEFAULT_RUNS_ROOT)
    run.add_argument("--resume", action="store_true")
    run.add_argument("--max-runs", type=int)
    run.add_argument("--model-slot")
    run.add_argument("--task-mode")
    run.add_argument("--envelope")
    run.add_argument("--replicate", type=int)

    score = commands.add_parser("score", help="read receipt-verified run scores")
    score.add_argument("--runs-root", type=Path, default=DEFAULT_RUNS_ROOT)

    report = commands.add_parser("report", help="generate canonical results and report files")
    _add_experiment(report)
    _add_sources(report)
    report.add_argument("--runtime-metadata", type=Path, default=DEFAULT_RUNTIME_METADATA)
    report.add_argument("--execution-metadata", type=Path, default=DEFAULT_EXECUTION_METADATA)
    report.add_argument("--runs-root", type=Path, default=DEFAULT_RUNS_ROOT)
    report.add_argument(
        "--output-dir", type=Path, default=LAB_ROOT / "published" / "evolution_1"
    )

    seal = commands.add_parser("seal", help="seal a publishable directory")
    seal.add_argument("path", type=Path)

    verify = commands.add_parser("verify", help="verify a sealed directory")
    verify.add_argument("path", type=Path)
    return parser


def _design(path: Path):
    experiment = load_experiment(path)
    rules_path = (path.parent / experiment.rules_file).resolve()
    rules = load_rules(rules_path)
    validate_contract(experiment, rules)
    expected = compute_all(rules, experiment.base_sentence)
    return experiment, rules, expected


def _model_identities(path: Path) -> dict[str, dict[str, Any]]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("models"), list):
        raise ValueError("model source manifest is missing its models list")
    identities: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(value["models"], 1):
        if not isinstance(item, dict):
            raise ValueError(f"model source {index} must be an object")
        slot_id = str(item.get("slot_id", ""))
        runtime_name = str(item.get("runtime_name", ""))
        if not slot_id or not runtime_name or slot_id in identities:
            raise ValueError(f"model source {index} has an invalid identity")
        identities[slot_id] = dict(item)
    return identities


def _inventory_map(identities: dict[str, dict[str, Any]]) -> dict[str, str]:
    return {
        str(identity["runtime_name"]): str(identity.get("ollama_digest", ""))
        for identity in identities.values()
    }


def _print_json(value: Any) -> None:
    print(json.dumps(value, sort_keys=True, separators=(",", ":")))


def _matrix_records(experiment, rules, expected, identities):
    inventory = _inventory_map(identities)
    conditions = enumerate_conditions(experiment, inventory)
    settings_hash = settings_sha256(experiment.decoding)
    records: list[dict[str, Any]] = []
    for condition in conditions:
        identity = identities[condition.model_slot_id]
        prompt = apply_envelope(
            render_task(experiment, rules, expected, condition.task_mode), condition.envelope
        )
        prompt_hash = hashlib.sha256(prompt).hexdigest()
        identity_hash = model_identity_sha256(identity)
        records.append(
            {
                **dataclasses.asdict(condition),
                "run_id": make_run_id(
                    condition,
                    prompt_sha256=prompt_hash,
                    model_identity_sha256=identity_hash,
                    settings_sha256=settings_hash,
                ),
                "prompt_sha256": prompt_hash,
                "model_identity_sha256": identity_hash,
                "settings_sha256": settings_hash,
            }
        )
    return records


def _filter_conditions(
    conditions,
    *,
    model_slot: str | None,
    task_mode: str | None,
    envelope: str | None,
    replicate: int | None,
):
    selected = tuple(
        condition
        for condition in conditions
        if (model_slot is None or condition.model_slot_id == model_slot)
        and (task_mode is None or condition.task_mode == task_mode)
        and (envelope is None or condition.envelope == envelope)
        and (replicate is None or condition.replicate == replicate)
    )
    if not selected:
        raise ValueError("run filters selected no conditions")
    return selected


def _collect_run_records(runs_root: Path) -> list[dict[str, Any]]:
    completed_root = runs_root / "runs"
    store = ArtifactStore(completed_root, attempts_root=runs_root / "attempts")
    records: list[dict[str, Any]] = []
    if not completed_root.is_dir():
        return records
    for path in sorted(completed_root.iterdir(), key=lambda item: item.name):
        if not path.is_dir() or path.name.startswith("."):
            continue
        store.inspect(path.name)
        records.append(
            {
                "run_id": path.name,
                "status": "completed",
                "condition": json.loads((path / "condition.json").read_text(encoding="utf-8")),
                "model": json.loads((path / "model.json").read_text(encoding="utf-8")),
                "request": json.loads((path / "request.json").read_text(encoding="utf-8")),
                "runtime": json.loads((path / "runtime.json").read_text(encoding="utf-8")),
                "score": json.loads((path / "score.json").read_text(encoding="utf-8")),
            }
        )
    return records


def _corrected_score(response: bytes, expected: tuple[str, ...]) -> dict[str, Any]:
    return {"schema": SCORE_SCHEMA, **dataclasses.asdict(score_response(response, expected))}


def _validated_study_records(
    runs_root: Path,
    experiment_path: Path,
    model_sources_path: Path,
) -> tuple[list[dict[str, Any]], tuple[Any, ...]]:
    experiment, rules, expected = _design(experiment_path)
    identities = _model_identities(model_sources_path)
    expected_matrix = _matrix_records(experiment, rules, expected, identities)
    expected_by_id = {item["run_id"]: item for item in expected_matrix}
    records = _collect_run_records(runs_root)
    actual_by_id = {str(item["run_id"]): item for item in records}
    if len(actual_by_id) != len(records):
        raise ValueError("publication contains duplicate run identifiers")
    if set(actual_by_id) != set(expected_by_id):
        missing = sorted(set(expected_by_id) - set(actual_by_id))
        unexpected = sorted(set(actual_by_id) - set(expected_by_id))
        raise ValueError(
            f"publication run matrix mismatch; missing={missing} unexpected={unexpected}"
        )

    corrected: list[dict[str, Any]] = []
    completed_root = runs_root / "runs"
    store = ArtifactStore(completed_root, attempts_root=runs_root / "attempts")
    for run_id in sorted(expected_by_id):
        matrix = expected_by_id[run_id]
        record = actual_by_id[run_id]
        condition = {
            key: matrix[key]
            for key in ("experiment_id", "model_slot_id", "task_mode", "envelope", "replicate")
        }
        if record.get("condition") != condition:
            raise ValueError(f"publication condition mismatch for {run_id}")
        identity = identities[condition["model_slot_id"]]
        wanted_model = {**identity, "model_identity_sha256": matrix["model_identity_sha256"]}
        if record.get("model") != wanted_model:
            raise ValueError(f"publication model identity mismatch for {run_id}")
        run_path = completed_root / run_id
        prompt = apply_envelope(
            render_task(experiment, rules, expected, condition["task_mode"]),
            condition["envelope"],
        )
        if (run_path / "prompt.txt").read_bytes() != prompt:
            raise ValueError(f"publication prompt bytes mismatch for {run_id}")
        wanted_request = {
            "model": identity["runtime_name"],
            "prompt_sha256": matrix["prompt_sha256"],
            "raw": True,
            "stream": False,
            "options": {
                "temperature": experiment.decoding.temperature,
                "seed": experiment.decoding.seed,
                "num_predict": experiment.decoding.num_predict,
                "num_ctx": experiment.decoding.num_ctx,
            },
        }
        if record.get("request") != wanted_request:
            raise ValueError(f"publication request mismatch for {run_id}")
        runtime = record.get("runtime", {})
        response = (run_path / "response.txt").read_bytes()
        if runtime.get("prompt_sha256") != matrix["prompt_sha256"]:
            raise ValueError(f"publication runtime prompt hash mismatch for {run_id}")
        if runtime.get("model_digest") != identity.get("ollama_digest"):
            raise ValueError(f"publication runtime model digest mismatch for {run_id}")
        if runtime.get("response_sha256") != hashlib.sha256(response).hexdigest():
            raise ValueError(f"publication response hash mismatch for {run_id}")
        if runtime.get("ollama", {}).get("done") is not True:
            raise ValueError(f"publication runtime is incomplete for {run_id}")
        state = store.inspect(run_id)
        source_score = (run_path / "score.json").read_bytes()
        value = dict(record)
        value["score"] = _corrected_score(response, expected)
        value["score_provenance"] = {
            "schema": SCORE_SCHEMA,
            "derived_from": "receipt-verified response.txt bytes",
            "source_score_sha256": hashlib.sha256(source_score).hexdigest(),
            "source_receipt_sha256": state.receipt_sha256,
        }
        corrected.append(value)
    return corrected, rules


def _load_runtime_metadata(path: Path, identities: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], ...]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("schema") != "voices-lab.runtime-metadata.v1":
        raise ValueError("runtime metadata has an invalid schema")
    observed_at = value.get("observed_at")
    items = value.get("models")
    if not isinstance(observed_at, str) or not isinstance(items, list):
        raise ValueError("runtime metadata is incomplete")
    by_slot: dict[str, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("runtime metadata model must be an object")
        slot = str(item.get("slot_id", ""))
        if slot in by_slot or slot not in identities:
            raise ValueError(f"runtime metadata has an invalid slot: {slot}")
        if item.get("ollama_digest") != identities[slot].get("ollama_digest"):
            raise ValueError(f"runtime metadata digest mismatch for {slot}")
        parameter_count = item.get("parameter_count")
        template = item.get("registered_template")
        default_stops = item.get("default_stops")
        if not isinstance(parameter_count, int) or parameter_count <= 0:
            raise ValueError(f"runtime metadata parameter count is invalid for {slot}")
        if not isinstance(template, str) or not isinstance(default_stops, list):
            raise ValueError(f"runtime metadata template or stops are invalid for {slot}")
        source = identities[slot]
        by_slot[slot] = {
            **item,
            "observed_at": observed_at,
            "repo_id": source.get("repo_id"),
            "source_revision": source.get("source_revision"),
            "template_sha256": hashlib.sha256(template.encode("utf-8")).hexdigest(),
        }
    if set(by_slot) != set(identities):
        raise ValueError("runtime metadata does not cover every model slot")
    return tuple(by_slot[slot] for slot in sorted(by_slot))


def _load_execution_metadata(
    path: Path,
    identities: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(value, dict)
        or value.get("schema") != "voices-lab.execution-identity-supplement.v1"
    ):
        raise ValueError("execution identity supplement has an invalid schema")
    fingerprint = value.get("host_fingerprint")
    engine_version = value.get("engine_version")
    observed_at = value.get("observed_at")
    if (
        not isinstance(fingerprint, str)
        or re.fullmatch(r"sha256:[0-9a-f]{64}", fingerprint) is None
        or not isinstance(engine_version, str)
        or not isinstance(observed_at, str)
    ):
        raise ValueError("execution identity supplement is incomplete")
    items = value.get("model_digests")
    if not isinstance(items, list):
        raise ValueError("execution identity supplement has no model digests")
    actual = {
        str(item.get("slot_id")): str(item.get("ollama_digest"))
        for item in items
        if isinstance(item, dict)
    }
    expected = {slot: str(identity.get("ollama_digest")) for slot, identity in identities.items()}
    if actual != expected:
        raise ValueError("execution identity supplement model digests do not match")
    return value


def _validate_publication(path: Path) -> dict[str, Any]:
    required = (
        "experiment.json",
        "execution_identity.json",
        "model_sources.json",
        "model_runtime_metadata.json",
        "report.md",
        "results.jsonl",
        "rules/voices_v1.json",
    )
    missing = [name for name in required if not (path / name).is_file()]
    if missing or not (path / "runs").is_dir():
        raise ValueError(f"publication is incomplete; missing={missing}")
    records, rules = _validated_study_records(
        path,
        path / "experiment.json",
        path / "model_sources.json",
    )
    identities = _model_identities(path / "model_sources.json")
    metadata = _load_runtime_metadata(path / "model_runtime_metadata.json", identities)
    execution_metadata = _load_execution_metadata(
        path / "execution_identity.json",
        identities,
    )
    summaries = summarize_conditions(records)
    hypotheses = adjudicate_hypotheses(summaries)
    wanted_results = render_results_jsonl(records)
    wanted_report = render_report(
        summaries,
        hypotheses,
        records=records,
        rules=rules,
        model_metadata=metadata,
        execution_metadata=execution_metadata,
    ).encode("utf-8")
    if (path / "results.jsonl").read_bytes() != wanted_results:
        raise ValueError("publication results.jsonl does not match receipt-verified runs")
    if (path / "report.md").read_bytes() != wanted_report:
        raise ValueError("publication report.md does not match receipt-verified results")
    return {"records": records, "rules": rules, "metadata": metadata}


def _write_report_outputs(
    records,
    output_dir: Path,
    *,
    rules: tuple[Any, ...] = (),
    model_metadata: tuple[dict[str, Any], ...] = (),
    execution_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if len(records) != 72:
        raise ValueError(f"report requires exactly 72 completed runs; found {len(records)}")
    summaries = summarize_conditions(records)
    if len(summaries) != 24:
        raise ValueError(f"report requires exactly 24 condition summaries; found {len(summaries)}")
    invalid_replicates = [
        summary.model_slot_id
        for summary in summaries
        if summary.replicates != (1, 2, 3)
    ]
    if invalid_replicates:
        raise ValueError(f"report requires replicates 1, 2, and 3 exactly: {invalid_replicates}")
    hypotheses = adjudicate_hypotheses(summaries)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "results.jsonl").write_bytes(render_results_jsonl(records))
    (output_dir / "report.md").write_text(
        render_report(
            summaries,
            hypotheses,
            records=records,
            rules=rules,
            model_metadata=model_metadata,
            execution_metadata=execution_metadata,
        ),
        encoding="utf-8",
        newline="\n",
    )
    return {
        "runs": len(records),
        "conditions": len(summaries),
        "repeatable": sum(summary.status == "repeatable" for summary in summaries),
        "unstable": sum(summary.status == "unstable" for summary in summaries),
        "blocked": sum(summary.status == "blocked" for summary in summaries),
        "exact_response_runs": sum(bool(record["score"].get("exact_response")) for record in records),
        "exact_payload_total": sum(int(record["score"].get("exact_payload_count", 0)) for record in records),
        "hypotheses": {
            result.hypothesis_id: result.status for result in hypotheses
        },
    }


def _validate_gold(experiment, rules, expected) -> dict[str, Any]:
    fixtures = LAB_ROOT / "fixtures"
    expected_bytes = render_expected(expected)
    if (fixtures / "expected_33_lines.txt").read_bytes() != expected_bytes:
        raise ValueError("expected output fixture does not match the oracle")
    prompt_hashes: dict[str, str] = {}
    for task_mode in experiment.task_modes:
        task = render_task(experiment, rules, expected, task_mode)
        for envelope in experiment.envelopes:
            name = f"{task_mode}_{envelope}.txt"
            rendered = apply_envelope(task, envelope)
            if (fixtures / name).read_bytes() != rendered:
                raise ValueError(f"prompt fixture does not match the renderer: {name}")
            prompt_hashes[name] = hashlib.sha256(rendered).hexdigest()
    return {
        "status": "valid",
        "expected_sha256": hashlib.sha256(expected_bytes).hexdigest(),
        "prompt_sha256": prompt_hashes,
    }


def _complete_expected(identities: dict[str, dict[str, Any]]) -> dict[str, str]:
    expected = _inventory_map(identities)
    incomplete = sorted(name for name, digest in expected.items() if len(digest) != 64)
    if incomplete:
        raise ValueError(f"model identities are incomplete: {incomplete}")
    return expected


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _remote_host_fingerprint(ssh_host: str) -> str:
    result = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            ssh_host,
            "ssh-keygen",
            "-lf",
            "/etc/ssh/ssh_host_ed25519_key.pub",
            "-E",
            "sha256",
        ],
        text=True,
        capture_output=True,
        check=True,
    )
    match = re.search(r"\bSHA256:[A-Za-z0-9+/=_-]+", result.stdout)
    if match is None:
        raise ValueError("authenticated remote did not expose an ED25519 key fingerprint")
    return "sha256:" + hashlib.sha256(match.group(0).encode("ascii")).hexdigest()


def _run_exit_code(outcomes) -> int:
    return 1 if any(item.status is RunOutcomeStatus.ATTEMPT_FAILED for item in outcomes) else 0


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "validate-spec":
        experiment, rules, _expected = _design(args.experiment)
        _print_json({"experiment_id": experiment.experiment_id, "rules": len(rules), "status": "valid"})
        return 0

    if args.command == "generate-gold":
        experiment, rules, expected = _design(args.experiment)
        _print_json(_validate_gold(experiment, rules, expected))
        return 0

    if args.command == "dry-run":
        experiment, rules, expected = _design(args.experiment)
        identities = _model_identities(args.model_sources)
        records = _matrix_records(experiment, rules, expected, identities)
        if args.json:
            _print_json(records)
        else:
            for record in records:
                print(record["run_id"])
        return 0

    if args.command == "inventory-models":
        experiment, _rules, _expected = _design(args.experiment)
        identities = _model_identities(args.model_sources)
        expected = _complete_expected(identities)
        if set(expected) != {model.runtime_name for model in experiment.models}:
            raise ValueError("model source manifest does not match the experiment")
        with ManagedSshTunnel(args.ssh_host) as tunnel:
            client = OllamaClient(tunnel.base_url)
            inventory = client.inventory(expected=expected)
            version = client.version()
        wanted = set(expected)
        models = [
            {"name": model.name, "digest": model.digest}
            for model in inventory.models
            if model.name in wanted
        ]
        _print_json({"engine_version": version, "models": models, "status": "verified"})
        return 0

    if args.command == "run":
        experiment, rules, expected_lines = _design(args.experiment)
        identities = _model_identities(args.model_sources)
        expected_inventory = _complete_expected(identities)
        conditions = enumerate_conditions(experiment, expected_inventory)
        conditions = _filter_conditions(
            conditions,
            model_slot=args.model_slot,
            task_mode=args.task_mode,
            envelope=args.envelope,
            replicate=args.replicate,
        )
        store = ArtifactStore(args.runs_root / "runs", attempts_root=args.runs_root / "attempts")
        batch_started = _utc_now()
        try:
            host_fingerprint = _remote_host_fingerprint(args.ssh_host)
            with ManagedSshTunnel(args.ssh_host) as tunnel:
                client = OllamaClient(tunnel.base_url, timeout=600)
                engine_version = client.version()
                runner = Runner(
                    experiment=experiment,
                    rules=rules,
                    expected=expected_lines,
                    model_identities=identities,
                    adapter=client,
                    store=store,
                    engine_version=engine_version,
                    host_fingerprint=host_fingerprint,
                    now=_utc_now,
                )
                outcomes = runner.run_batch(
                    conditions,
                    resume=args.resume,
                    max_runs=args.max_runs,
                )
        except Exception as exc:
            store.write_attempt(
                f"batch-{experiment.experiment_id}",
                exc,
                retry=1,
                started_at=batch_started,
                ended_at=_utc_now(),
            )
            raise
        _print_json(
            {
                "outcomes": [
                    {"run_id": item.run_id, "status": item.status.value} for item in outcomes
                ]
            }
        )
        return _run_exit_code(outcomes)

    if args.command == "score":
        records = _collect_run_records(args.runs_root)
        _print_json(
            {
                "count": len(records),
                "records": [
                    {"run_id": record["run_id"], "score": record["score"]}
                    for record in records
                ],
            }
        )
        return 0

    if args.command == "report":
        records, rules = _validated_study_records(
            args.runs_root,
            args.experiment,
            args.model_sources,
        )
        identities = _model_identities(args.model_sources)
        metadata = _load_runtime_metadata(args.runtime_metadata, identities)
        execution_metadata = _load_execution_metadata(args.execution_metadata, identities)
        _print_json(
            _write_report_outputs(
                records,
                args.output_dir,
                rules=rules,
                model_metadata=metadata,
                execution_metadata=execution_metadata,
            )
        )
        return 0

    if args.command == "seal":
        _validate_publication(args.path)
        manifest = seal_directory(args.path)
        _print_json({"entries": len(manifest.entries), "status": "sealed"})
        return 0

    if args.command == "verify":
        result = verify_manifest(args.path)
        if result.valid:
            try:
                _validate_publication(args.path)
            except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
                result = dataclasses.replace(
                    result,
                    valid=False,
                    errors=(*result.errors, f"publication: {exc}"),
                )
        _print_json(dataclasses.asdict(result))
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
