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
from voices_lab.evolution2.config import load_rules_v2, load_sentences_v2
from voices_lab.evolution2.matrix import make_run_id_v2
from voices_lab.evolution2.oracle import expected_by_sentence, render_expected_v2
from voices_lab.evolution2.prompts import render_task_v2
from voices_lab.evolution2.runner import RunnerV2
from voices_lab.evolution2.types import ExperimentSpecV2, ModelSlotV2, RunConditionV2, SentenceSpecV2
from voices_lab.matrix import model_identity_sha256, settings_sha256
from voices_lab.ollama import OllamaClient
from voices_lab.runner import RunOutcomeStatus
from voices_lab.transport import ManagedSshTunnel
from voices_lab.types import RuleSpec

from .config import (
    ExtremeDesign,
    load_extreme_design,
    load_extreme_experiment,
)
from .matrix import enumerate_extreme


LAB_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_EXPERIMENT = LAB_ROOT / "extreme" / "experiment.json"
DEFAULT_GOLD_ROOT = LAB_ROOT / "fixtures" / "extreme"
DEFAULT_RUNS_ROOT = LAB_ROOT / "runs" / "extreme_1"
DEFAULT_E2_PUBLICATION = LAB_ROOT / "published" / "evolution_2"
DEFAULT_PUBLICATION_ROOT = LAB_ROOT / "published" / "extreme_1"
QWEN_IDENTITY_RUN_ID = "evolution_2-968088ec9a3154e8ae4c61cd0eba6cd2c3e149ffd3d95236cd6d85e1ba2637e6"


@dataclass(frozen=True, slots=True)
class OperationalDesign:
    experiment_path: Path
    contract: ExtremeDesign
    experiment: ExperimentSpecV2
    rules: tuple[RuleSpec, ...]
    rule_hash: str
    sentences: tuple[SentenceSpecV2, ...]
    expected: dict[str, tuple[str, ...]]
    prompts: dict[RunConditionV2, bytes]


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid or missing JSON object: {path}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"JSON file must contain an object: {path}")
    return value


def _adapter_experiment(contract: ExtremeDesign) -> ExperimentSpecV2:
    model = contract.model
    return ExperimentSpecV2(
        schema=contract.schema,
        experiment_id=contract.experiment_id,
        bridge_sentence_id="E1",
        bridge_sentence="The Mirror Protocol binds origin and reflection into coherent signal.",
        rules_v1_file=contract.rules_file,
        rules_v2_file=contract.rules_file,
        sentences_file="sentences.json",
        stage_a_sentence_ids=(),
        stage_a_prompt_modes=(),
        stage_b_sentence_ids=contract.sentence_ids,
        stage_b_prompt_modes=contract.prompt_modes,
        replicates=contract.replicates,
        decoding=contract.decoding,
        models=(
            ModelSlotV2(
                slot_id=model.slot_id,
                family="Qwen",
                tier="medium",
                repository_id=model.repository_id,
                weight_type=model.weight_type,
                quantization=model.quantization,
                runtime_name=model.runtime_name,
            ),
        ),
        hypotheses=(),
        selection_label_recall_min=0.90,
        selection_exact_payload_min=0.25,
    )


def load_operational_design(path: Path = DEFAULT_EXPERIMENT) -> OperationalDesign:
    try:
        frozen = load_extreme_experiment(path)
        corpus_path = (path.parent / frozen.sentences_file).resolve()
        contract = load_extreme_design(path, corpus_path)
        rules_path = (path.parent / frozen.rules_file).resolve()
        example_path = (path.parent / frozen.example_file).resolve()
        rules = load_rules_v2(rules_path)
        example_sentences = load_sentences_v2(example_path)
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid or missing Extreme contract: {path}") from exc

    examples = tuple(item for item in example_sentences if item.sentence_id == frozen.example_sentence_id)
    if len(examples) != 1 or examples[0].role != "example":
        raise ValueError("sealed Evolution 2 example W01 is unavailable")
    targets = tuple(
        SentenceSpecV2(sentence_id=item.sentence_id, role="target", text=item.text)
        for item in contract.sentences
    )
    sentences = (*examples, *targets)
    expected = expected_by_sentence(rules, sentences)
    experiment = _adapter_experiment(contract)
    prompts = {
        condition: render_task_v2(
            experiment,
            rules,
            sentences,
            condition.sentence_id,
            condition.prompt_mode,
            expected,
        )
        for condition in enumerate_extreme(contract)
    }
    return OperationalDesign(
        experiment_path=path,
        contract=contract,
        experiment=experiment,
        rules=rules,
        rule_hash=_sha256_bytes(rules_path.read_bytes()),
        sentences=sentences,
        expected=expected,
        prompts=prompts,
    )


def load_published_identity(
    design: OperationalDesign,
    publication_root: Path = DEFAULT_E2_PUBLICATION,
) -> dict[str, Any]:
    wanted = design.contract.model
    identity_path = publication_root / "stage_a" / "runs" / QWEN_IDENTITY_RUN_ID / "model.json"
    identity = _json(identity_path)
    comparisons = {
        "slot_id": wanted.slot_id,
        "repository_id": wanted.repository_id,
        "runtime_name": wanted.runtime_name,
        "weight_type": wanted.weight_type,
        "quantization": wanted.quantization,
        "source_revision": wanted.source_revision,
        "gguf_sha256": wanted.gguf_sha256,
        "ollama_digest": wanted.ollama_digest,
        "native_template_sha256": wanted.native_template_sha256,
        "engine_version": design.contract.engine_version,
        "execution_fingerprint": design.contract.execution_fingerprint,
    }
    for field, expected in comparisons.items():
        if identity.get(field) != expected:
            raise ValueError(f"sealed Qwen model identity differs at {field}")
    supplied_hash = identity.get("model_identity_sha256")
    unhashed = {key: value for key, value in identity.items() if key != "model_identity_sha256"}
    if supplied_hash != model_identity_sha256(unhashed):
        raise ValueError("sealed Qwen model identity hash is invalid")
    return identity


def condition_record(
    design: OperationalDesign,
    identity: dict[str, Any],
    condition: RunConditionV2,
) -> dict[str, Any]:
    try:
        prompt = design.prompts[condition]
    except KeyError as exc:
        raise ValueError("condition is outside the frozen Extreme matrix") from exc
    identity_hash = identity.get("model_identity_sha256")
    if not isinstance(identity_hash, str) or len(identity_hash) != 64:
        raise ValueError("model identity hash is incomplete")
    prompt_hash = _sha256_bytes(prompt)
    settings_hash = settings_sha256(design.contract.decoding)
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


def _filtered_conditions(args: argparse.Namespace, conditions: tuple[RunConditionV2, ...]) -> tuple[RunConditionV2, ...]:
    result = tuple(
        item
        for item in conditions
        if (getattr(args, "sentence_id", None) is None or item.sentence_id == args.sentence_id)
        and (getattr(args, "prompt_mode", None) is None or item.prompt_mode == args.prompt_mode)
        and (getattr(args, "replicate", None) is None or item.replicate == args.replicate)
    )
    if not result:
        raise ValueError("run filters selected no conditions")
    return result


def build_dry_run_plan(
    design: OperationalDesign,
    identity: dict[str, Any],
    conditions: tuple[RunConditionV2, ...] | None = None,
) -> dict[str, Any]:
    selected = conditions or enumerate_extreme(design.contract)
    records = tuple(condition_record(design, identity, condition) for condition in selected)
    return {
        "schema": "voices-lab.extreme-plan.v1",
        "experiment_id": design.contract.experiment_id,
        "condition_count": len(records),
        "conditions": records,
    }


def _write_exact(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != payload:
        raise ValueError(f"refusing to replace different gold bytes: {path}")
    path.write_bytes(payload)


def generate_gold(design: OperationalDesign, output_dir: Path) -> dict[str, Any]:
    entries: list[tuple[str, str]] = []
    for sentence_id in design.contract.sentence_ids:
        filename = f"{sentence_id}_expected.txt"
        payload = render_expected_v2(design.expected[sentence_id])
        _write_exact(output_dir / filename, payload)
        entries.append((_sha256_bytes(payload), filename))
    manifest = "".join(f"{digest}  {filename}\n" for digest, filename in entries).encode("ascii")
    _write_exact(output_dir / "SHA256SUMS", manifest)
    return {"files": len(entries), "manifest_sha256": _sha256_bytes(manifest)}


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--experiment", type=Path, default=DEFAULT_EXPERIMENT)


def _add_identity(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--publication-root", type=Path, default=DEFAULT_E2_PUBLICATION)


def _add_filters(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--sentence-id")
    parser.add_argument("--prompt-mode")
    parser.add_argument("--replicate", type=int)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="voices-lab.extreme", description="33 Voices Extreme exploratory laboratory")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate-spec")
    _add_common(validate)
    gold = commands.add_parser("generate-gold")
    _add_common(gold)
    gold.add_argument("--output-dir", type=Path, default=DEFAULT_GOLD_ROOT)
    dry_run = commands.add_parser("dry-run")
    _add_common(dry_run)
    _add_identity(dry_run)
    _add_filters(dry_run)
    dry_run.add_argument("--json", action="store_true")
    run = commands.add_parser("run")
    _add_common(run)
    _add_identity(run)
    _add_filters(run)
    run.add_argument("--ssh-host", required=True)
    run.add_argument("--runs-root", type=Path, default=DEFAULT_RUNS_ROOT)
    run.add_argument("--resume", action="store_true")
    run.add_argument("--max-runs", type=int)
    publish = commands.add_parser("publish")
    _add_common(publish)
    publish.add_argument("--identity-publication-root", type=Path, default=DEFAULT_E2_PUBLICATION)
    publish.add_argument("--runs-root", type=Path, default=DEFAULT_RUNS_ROOT)
    publish.add_argument("--publication-root", type=Path, default=DEFAULT_PUBLICATION_ROOT)
    verify = commands.add_parser("verify")
    verify.add_argument("path", type=Path, nargs="?", default=DEFAULT_PUBLICATION_ROOT)
    return parser


def _print(value: Any) -> None:
    print(json.dumps(value, sort_keys=True, separators=(",", ":")))


def _execute_run(args: argparse.Namespace) -> int:
    design = load_operational_design(args.experiment)
    identity = load_published_identity(design, args.publication_root)
    conditions = _filtered_conditions(args, enumerate_extreme(design.contract))
    fingerprint = _remote_host_fingerprint(args.ssh_host)
    if fingerprint != design.contract.execution_fingerprint:
        raise ValueError("authenticated execution-body fingerprint changed")
    store = ArtifactStore(args.runs_root / "runs", attempts_root=args.runs_root / "attempts")
    runner_identity = {key: value for key, value in identity.items() if key != "model_identity_sha256"}
    with ManagedSshTunnel(args.ssh_host) as tunnel:
        runner = RunnerV2(
            experiment=design.experiment,
            rules_by_catalog={"voices_v2": design.rules},
            sentences=design.sentences,
            expected=design.expected,
            rule_catalog_sha256={"voices_v2": design.rule_hash},
            model_identities={design.contract.model.slot_id: runner_identity},
            adapter=OllamaClient(tunnel.base_url, timeout=600),
            store=store,
            execution_fingerprint=lambda: fingerprint,
            now=_utc_now,
        )
        outcomes = runner.run_batch(conditions, resume=args.resume, max_runs=args.max_runs)
    payload = {"outcomes": [{"run_id": item.run_id, "status": item.status.value} for item in outcomes]}
    _print(payload)
    return 1 if any(item.status is RunOutcomeStatus.ATTEMPT_FAILED for item in outcomes) else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "validate-spec":
            design = load_operational_design(args.experiment)
            _print(
                {
                    "schema": design.contract.schema,
                    "experiment_id": design.contract.experiment_id,
                    "condition_count": design.contract.condition_count,
                    "status": "valid",
                }
            )
            return 0
        if args.command == "generate-gold":
            _print(generate_gold(load_operational_design(args.experiment), args.output_dir))
            return 0
        if args.command == "dry-run":
            design = load_operational_design(args.experiment)
            identity = load_published_identity(design, args.publication_root)
            conditions = _filtered_conditions(args, enumerate_extreme(design.contract))
            plan = build_dry_run_plan(design, identity, conditions)
            if args.json:
                _print(plan)
            else:
                _print({"experiment_id": plan["experiment_id"], "condition_count": plan["condition_count"]})
            return 0
        if args.command == "run":
            return _execute_run(args)
        if args.command == "publish":
            from .publication import publish_extreme_study

            design = load_operational_design(args.experiment)
            identity = load_published_identity(design, args.identity_publication_root)
            _print(publish_extreme_study(design, identity, args.runs_root, args.publication_root))
            return 0
        if args.command == "verify":
            from .publication import verify_extreme_publication

            result = verify_extreme_publication(args.path)
            _print(dataclasses.asdict(result))
            return 0 if result.valid else 1
        raise ValueError(f"unsupported command: {args.command}")
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


__all__ = (
    "OperationalDesign",
    "build_dry_run_plan",
    "condition_record",
    "generate_gold",
    "load_operational_design",
    "load_published_identity",
    "main",
)
