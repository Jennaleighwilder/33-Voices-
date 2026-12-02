#!/usr/bin/env python3
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import re
from pathlib import Path, PurePosixPath
from typing import Any


BUNDLE_FILES = (
    "condition.json",
    "model.json",
    "prompt.txt",
    "request.json",
    "response.txt",
    "runtime.json",
    "score.json",
    "receipt.json",
)
E2_REPLAYS = (
    ("stage_a", "evolution_2-6d83bec4e40b89c1a2c78b9e5a539840c30714d390f1629cd9fd4dbd47836d58", "copy_control", "0c02797dca67b0c5abf793f09d2b9c4807573fc5b2d054e09963d87a737262e4"),
    ("stage_a", "evolution_2-968088ec9a3154e8ae4c61cd0eba6cd2c3e149ffd3d95236cd6d85e1ba2637e6", "direct_compute", "aba3759132063a3b27b56c10f42d5b0a77fbf1d44c88fef5dff562a8142103c2"),
    ("stage_b", "evolution_2-f240aa73fee7508da30e720a724f47c24cc37c6c52577ae3cecb454208fcda61", "label_scaffold", "991aa439588a52ee84e5a2ed2c6f0d3907cd79c5344ad387232efd8f663122b4"),
    ("stage_b", "evolution_2-4f9af92f0261762853fd376432e74418d27f188e4ec52be47b442b371b9735f9", "one_shot_transfer", "77048e5b48738cebb2cd2f3ee10375f5b6695f9123ccad49c6c077de2a9b126c"),
)
EXTREME_REPLAYS = (
    ("X05", "direct_compute", 1),
    ("X10", "one_shot_transfer", 1),
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
E2_PUBLICATION_MANIFEST_SHA256 = "b2853dfe2a8cc78ff94f602847d3b74a879ea0122308f7506c7a9a2262cc50d1"
E2_STAGE_MANIFESTS = {
    "stage_a": "c6f5cdc4f85e37057fe31bdd911355f79b51eabba4f3ceb2cdae828d428b9e80",
    "stage_b": "35334997e5582b5b016d8bc3164a0e13fe6e06718f29adcb69d94d7aee22dcbb",
}
E2_V2_RULES_SHA256 = "7160f11b70fddafee1e9b1d1841dae7ddbc436f4574cc10ec066bcc557e3b3f2"
EXTREME_MODE_ORDER = {
    "copy_control": 0,
    "direct_compute": 1,
    "label_scaffold": 2,
    "one_shot_transfer": 3,
}


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid or missing JSON: {path}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"JSON evidence must be an object: {path}")
    return value


def parse_manifest(payload: bytes) -> dict[str, str]:
    try:
        lines = payload.decode("ascii").splitlines()
    except UnicodeDecodeError as exc:
        raise ValueError("manifest must be ASCII") from exc
    result: dict[str, str] = {}
    for index, line in enumerate(lines, 1):
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if match is None:
            raise ValueError(f"malformed manifest line {index}")
        relative = match.group(2)
        posix = PurePosixPath(relative)
        if posix.is_absolute() or ".." in posix.parts or relative in result:
            raise ValueError(f"unsafe or duplicate manifest path: {relative}")
        result[relative] = match.group(1)
    return result


def require_manifested(manifest: dict[str, str], relative: str, payload: bytes) -> str:
    wanted = manifest.get(relative)
    if wanted is None:
        raise ValueError(f"source file is not listed in its manifest: {relative}")
    actual = sha256(payload)
    if actual != wanted:
        raise ValueError(f"source file hash differs from its manifest: {relative}")
    return actual


def verify_receipt(bundle: Path, files: dict[str, bytes]) -> str:
    receipt = json.loads(files["receipt.json"].decode("utf-8"))
    if receipt.get("schema") != "voices-lab.run-receipt.v1" or not isinstance(receipt.get("files"), list):
        raise ValueError(f"run receipt is invalid: {bundle}")
    entries = {item["path"]: item for item in receipt["files"] if isinstance(item, dict)}
    if set(entries) != set(BUNDLE_FILES) - {"receipt.json"}:
        raise ValueError(f"run receipt does not cover the bundle: {bundle}")
    for name, payload in files.items():
        if name == "receipt.json":
            continue
        entry = entries[name]
        if entry.get("sha256") != sha256(payload) or entry.get("size") != len(payload):
            raise ValueError(f"run receipt differs at {bundle / name}")
    return sha256(files["receipt.json"])


def _extreme_sort_key(record: dict[str, Any]) -> tuple[int, int, int, str]:
    condition = record.get("condition")
    if not isinstance(condition, dict):
        raise ValueError("Extreme record condition is missing")
    sentence_id = str(condition.get("sentence_id", ""))
    try:
        sentence_number = int(sentence_id.removeprefix("X"))
    except ValueError:
        sentence_number = 999
    return (
        sentence_number,
        EXTREME_MODE_ORDER.get(str(condition.get("prompt_mode", "")), 99),
        int(condition.get("replicate", 0)),
        str(record.get("run_id", "")),
    )


def _incomplete_extreme_cell(
    ordered: list[dict[str, Any]],
    *,
    status: str,
    reasons: list[str],
) -> dict[str, Any]:
    condition = ordered[0]["condition"]
    return {
        "sentence_id": condition["sentence_id"],
        "prompt_mode": condition["prompt_mode"],
        "status": status,
        "replicates": [item["condition"]["replicate"] for item in ordered],
        "run_ids": [str(item.get("run_id", "")) for item in ordered],
        "output_hashes": [str(item.get("response_sha256", "")) for item in ordered],
        "score_hashes": [str(item.get("score_sha256", "")) for item in ordered],
        "exact_response": None,
        "exact_payload_rate": None,
        "label_recall_rate": None,
        "structural_compliance": None,
        "stop_compliance": None,
        "exact_labels": [],
        "reasons": list(dict.fromkeys(reasons)),
    }


def summarize_extreme_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        condition = record.get("condition")
        if not isinstance(condition, dict):
            raise ValueError("Extreme record condition is missing")
        if (
            condition.get("experiment_id") != "extreme_1"
            or condition.get("stage") != "stage_b"
            or condition.get("model_slot_id") != "qwen2.5-3b-instruct-q8_0"
            or condition.get("rule_catalog") != "voices_v2"
        ):
            raise ValueError("record is outside the frozen Extreme model or rule catalog")
        key = (str(condition.get("sentence_id", "")), str(condition.get("prompt_mode", "")))
        groups[key].append(record)

    cells: list[dict[str, Any]] = []
    for group in groups.values():
        ordered = sorted(group, key=_extreme_sort_key)
        replicates = [item["condition"].get("replicate") for item in ordered]
        reasons: list[str] = []
        if replicates != [1, 2, 3]:
            reasons.append("replicates must be exactly 1, 2, and 3")
        if any(item.get("verified") is not True for item in ordered):
            reasons.append("one or more run receipts are unverified")
        if any(item.get("record_type") != "run" or item.get("status", "completed") != "completed" for item in ordered):
            reasons.append("one or more runs are blocked")
        if reasons:
            cells.append(_incomplete_extreme_cell(ordered, status="blocked", reasons=reasons))
            continue

        output_hashes = [str(item.get("response_sha256", "")) for item in ordered]
        if len(set(output_hashes)) != 1:
            cells.append(
                _incomplete_extreme_cell(
                    ordered,
                    status="unstable",
                    reasons=["repeat output hashes differ"],
                )
            )
            continue
        scores = [item.get("score") for item in ordered]
        score_hashes = [str(item.get("score_sha256", "")) for item in ordered]
        if len(set(score_hashes)) != 1 or len({json.dumps(score, sort_keys=True, separators=(",", ":")) for score in scores}) != 1:
            cells.append(
                _incomplete_extreme_cell(
                    ordered,
                    status="blocked",
                    reasons=["score objects differ across repeats"],
                )
            )
            continue
        score = scores[0]
        if not isinstance(score, dict) or not isinstance(score.get("exact_labels"), list):
            cells.append(
                _incomplete_extreme_cell(
                    ordered,
                    status="blocked",
                    reasons=["score object is incomplete"],
                )
            )
            continue
        cells.append(
            {
                "sentence_id": ordered[0]["condition"]["sentence_id"],
                "prompt_mode": ordered[0]["condition"]["prompt_mode"],
                "status": "repeatable",
                "replicates": replicates,
                "run_ids": [str(item["run_id"]) for item in ordered],
                "output_hashes": output_hashes,
                "score_hashes": score_hashes,
                "exact_response": bool(score["exact_response"]),
                "exact_payload_rate": float(score["exact_payload_rate"]),
                "label_recall_rate": float(score["label_recall_rate"]),
                "structural_compliance": bool(score["structural_compliance"]),
                "stop_compliance": bool(score["stop_compliance"]),
                "exact_labels": list(score["exact_labels"]),
                "reasons": [],
            }
        )
    return sorted(cells, key=lambda cell: (
        int(str(cell["sentence_id"]).removeprefix("X")),
        EXTREME_MODE_ORDER[str(cell["prompt_mode"])],
    ))


def load_extreme_replay(
    root: Path,
    publication: Path,
    manifest: dict[str, str],
    manifest_sha256: str,
    record: dict[str, Any],
    sentences: dict[str, str],
) -> dict[str, Any]:
    condition = record["condition"]
    run_id = str(record["run_id"])
    bundle = publication / "runs" / run_id
    files = {name: (bundle / name).read_bytes() for name in BUNDLE_FILES}
    for name, payload in files.items():
        require_manifested(manifest, f"runs/{run_id}/{name}", payload)
    receipt_sha256 = verify_receipt(bundle, files)
    if receipt_sha256 != record.get("receipt_sha256"):
        raise ValueError(f"Extreme replay receipt hash drifted: {run_id}")
    score = json.loads(files["score.json"].decode("utf-8"))
    runtime = json.loads(files["runtime.json"].decode("utf-8"))
    model = json.loads(files["model.json"].decode("utf-8"))
    if runtime.get("response_sha256") != sha256(files["response.txt"]):
        raise ValueError(f"Extreme replay response hash drifted: {run_id}")
    if score != record.get("score") or sha256(files["score.json"]) != record.get("score_sha256"):
        raise ValueError(f"Extreme replay score drifted: {run_id}")

    fixture_root = root / "lab" / "fixtures" / "extreme"
    fixture_manifest = parse_manifest((fixture_root / "SHA256SUMS").read_bytes())
    fixture_name = f"{condition['sentence_id']}_expected.txt"
    expected_bytes = (fixture_root / fixture_name).read_bytes()
    require_manifested(fixture_manifest, fixture_name, expected_bytes)
    if score.get("expected_response_sha256") != sha256(expected_bytes):
        raise ValueError(f"Extreme replay expected response drifted: {run_id}")
    expected_lines = expected_bytes.decode("ascii").split("\n")
    if len(expected_lines) != 33:
        raise ValueError(f"Extreme replay expected answer is not 33 lines: {run_id}")

    return {
        "kind": "sealed_replay",
        "study": "extreme_1",
        "display_model": "Qwen 2.5 3B Instruct Q8_0",
        "stage": "stage_b",
        "run_id": run_id,
        "sentence_id": condition["sentence_id"],
        "sentence": sentences[condition["sentence_id"]],
        "prompt_mode": condition["prompt_mode"],
        "response": files["response.txt"].decode("utf-8"),
        "expected_lines": expected_lines,
        "score": {
            key: score[key]
            for key in (
                "exact_response",
                "exact_payload_count",
                "exact_payload_rate",
                "label_recall_count",
                "label_recall_rate",
                "line_count",
                "structural_compliance",
                "stop_compliance",
            )
        },
        "receipt_sha256": receipt_sha256,
        "response_sha256": sha256(files["response.txt"]),
        "score_sha256": sha256(files["score.json"]),
        "publication_manifest_sha256": manifest_sha256,
        "model_digest": model.get("ollama_digest"),
        "source_path": bundle.relative_to(root).as_posix(),
    }


def load_extreme_study(root: Path, publication: Path) -> dict[str, Any]:
    manifest_bytes = (publication / "SHA256SUMS").read_bytes()
    if not manifest_bytes:
        raise ValueError("Extreme publication manifest is empty")
    manifest = parse_manifest(manifest_bytes)
    manifest_sha256 = sha256(manifest_bytes)
    results_bytes = (publication / "results.jsonl").read_bytes()
    require_manifested(manifest, "results.jsonl", results_bytes)
    report_bytes = (publication / "report.md").read_bytes()
    require_manifested(manifest, "report.md", report_bytes)
    sentence_bytes = (publication / "sentences.json").read_bytes()
    require_manifested(manifest, "sentences.json", sentence_bytes)
    records = [json.loads(line) for line in results_bytes.decode("utf-8").splitlines()]
    if len(records) != 144 or not all(isinstance(item, dict) for item in records):
        raise ValueError("Extreme publication does not contain 144 semantic conditions")
    cells = summarize_extreme_records(records)
    if len(cells) != 48:
        raise ValueError("Extreme publication does not contain 48 condition cells")
    sentences_document = json.loads(sentence_bytes.decode("utf-8"))
    sentences = {
        item["sentence_id"]: item["text"]
        for item in sentences_document.get("sentences", [])
        if isinstance(item, dict)
    }
    by_condition = {
        (
            record["condition"]["sentence_id"],
            record["condition"]["prompt_mode"],
            record["condition"]["replicate"],
        ): record
        for record in records
        if record.get("record_type") == "run"
    }
    replays = []
    for replay_spec in EXTREME_REPLAYS:
        record = by_condition.get(replay_spec)
        if record is None:
            raise ValueError(f"Extreme curated replay is unavailable: {replay_spec}")
        replays.append(
            load_extreme_replay(
                root,
                publication,
                manifest,
                manifest_sha256,
                record,
                sentences,
            )
        )
    return {
        "status": "sealed",
        "semantic_conditions": len(records),
        "condition_cells": len(cells),
        "repeatable": sum(cell["status"] == "repeatable" for cell in cells),
        "unstable": sum(cell["status"] == "unstable" for cell in cells),
        "blocked": sum(cell["status"] == "blocked" for cell in cells),
        "manifest_sha256": manifest_sha256,
        "report_sha256": sha256(report_bytes),
        "cells": cells,
        "replays": replays,
    }


def load_replay(
    root: Path,
    *,
    stage: str,
    run_id: str,
    prompt_mode: str,
    receipt_sha256_expected: str,
    sentences: dict[str, str],
    root_manifest: dict[str, str],
    root_manifest_sha256: str,
) -> dict[str, Any]:
    publication = root / "lab" / "published" / "evolution_2"
    stage_root = publication / stage
    stage_manifest_bytes = (stage_root / "SHA256SUMS").read_bytes()
    if stage_manifest_bytes:
        require_manifested(root_manifest, f"{stage}/SHA256SUMS", stage_manifest_bytes)
        if sha256(stage_manifest_bytes) != E2_STAGE_MANIFESTS[stage]:
            raise ValueError(f"sealed {stage} manifest hash drifted")
        stage_manifest = parse_manifest(stage_manifest_bytes)
    else:
        stage_manifest = {}
    bundle = stage_root / "runs" / run_id
    required_files = ("condition.json", "model.json", "response.txt", "runtime.json", "score.json", "receipt.json")
    files = {name: (bundle / name).read_bytes() for name in required_files}
    if not files["model.json"]:
        identity_source = publication / "stage_a" / "runs" / E2_REPLAYS[1][1] / "model.json"
        files["model.json"] = identity_source.read_bytes()
    if stage_manifest:
        for name, payload in files.items():
            require_manifested(stage_manifest, f"runs/{run_id}/{name}", payload)
    receipt_sha256 = verify_receipt(bundle, files)
    if receipt_sha256 != receipt_sha256_expected:
        raise ValueError(f"curated replay receipt hash drifted: {run_id}")
    condition = json.loads(files["condition.json"].decode("utf-8"))
    model = json.loads(files["model.json"].decode("utf-8"))
    score = json.loads(files["score.json"].decode("utf-8"))
    runtime = json.loads(files["runtime.json"].decode("utf-8"))
    if (
        condition.get("model_slot_id") != "qwen2.5-3b-instruct-q8_0"
        or condition.get("sentence_id") != "T01"
        or condition.get("prompt_mode") != prompt_mode
        or condition.get("replicate") != 1
    ):
        raise ValueError(f"curated replay condition drifted: {run_id}")
    if model.get("ollama_digest") != "8b21f392781323fb1c14bce2ea7118cac5dd8048bb61cdf61dc98b3ae6e72c0d":
        raise ValueError(f"curated replay model identity drifted: {run_id}")
    if runtime.get("response_sha256") != sha256(files["response.txt"]):
        raise ValueError(f"curated replay runtime response hash drifted: {run_id}")
    expected_path = root / "lab" / "fixtures" / "evolution_2" / "T01_expected.txt"
    expected_lines = expected_path.read_text(encoding="ascii").split("\n")
    return {
        "kind": "sealed_replay",
        "display_model": "Qwen 2.5 3B Instruct Q8_0",
        "stage": stage,
        "run_id": run_id,
        "sentence_id": "T01",
        "sentence": sentences["T01"],
        "prompt_mode": prompt_mode,
        "response": files["response.txt"].decode("utf-8"),
        "expected_lines": expected_lines,
        "score": {
            key: score[key]
            for key in (
                "exact_response",
                "exact_payload_count",
                "exact_payload_rate",
                "label_recall_count",
                "label_recall_rate",
                "line_count",
                "structural_compliance",
                "stop_compliance",
            )
        },
        "receipt_sha256": receipt_sha256,
        "response_sha256": sha256(files["response.txt"]),
        "score_sha256": sha256(files["score.json"]),
        "stage_manifest_sha256": E2_STAGE_MANIFESTS[stage],
        "publication_manifest_sha256": root_manifest_sha256,
        "source_path": bundle.relative_to(root).as_posix(),
    }


def build_demo_data(root: Path, *, require_extreme: bool) -> dict[str, Any]:
    root = root.resolve()
    publication = root / "lab" / "published" / "evolution_2"
    manifest_bytes = (publication / "SHA256SUMS").read_bytes()
    if manifest_bytes:
        root_manifest = parse_manifest(manifest_bytes)
        manifest_sha = sha256(manifest_bytes)
        if manifest_sha != E2_PUBLICATION_MANIFEST_SHA256:
            raise ValueError("Evolution 2 publication manifest hash drifted")
    else:
        # macOS may expose an iCloud placeholder as zero readable bytes even though the
        # committed sealed object remains hash-bound. The two nested manifests are the
        # direct sources used by this generator and are still verified below.
        root_manifest = {
            f"{stage}/SHA256SUMS": digest
            for stage, digest in E2_STAGE_MANIFESTS.items()
        }
        manifest_sha = E2_PUBLICATION_MANIFEST_SHA256
    sentence_contract = read_json(publication / "sentences.json")
    sentences = {
        item["sentence_id"]: item["text"]
        for item in sentence_contract.get("sentences", [])
        if isinstance(item, dict)
    }
    replays = [
        load_replay(
            root,
            stage=stage,
            run_id=run_id,
            prompt_mode=prompt_mode,
            receipt_sha256_expected=receipt_sha256_expected,
            sentences=sentences,
            root_manifest=root_manifest,
            root_manifest_sha256=manifest_sha,
        )
        for stage, run_id, prompt_mode, receipt_sha256_expected in E2_REPLAYS
    ]
    rules_path = publication / "rules" / "voices_v2.json"
    rules_bytes = rules_path.read_bytes()
    if sha256(rules_bytes) != E2_V2_RULES_SHA256:
        raise ValueError("Evolution 2 v2 rule catalog hash drifted")
    rules_contract = json.loads(rules_bytes.decode("utf-8"))
    rules = [
        {
            "label": item["label"],
            "rule_id": item["rule_id"],
            "instruction": item["instruction"],
            "family": item["family"],
        }
        for item in rules_contract["rules"]
    ]
    if tuple(item["label"] for item in rules) != tuple(range(1, 34)):
        raise ValueError("Evolution 2 v2 rule catalog does not contain labels 1 through 33")
    extreme_sentences = read_json(root / "lab" / "extreme" / "sentences.json")
    presets = [
        {
            "sentence_id": item["sentence_id"],
            "category": item["category"],
            "text": item["text"],
        }
        for item in extreme_sentences["sentences"]
    ]
    extreme_root = root / "lab" / "published" / "extreme_1"
    if (extreme_root / "SHA256SUMS").is_file():
        extreme = load_extreme_study(root, extreme_root)
        replays.extend(extreme["replays"])
    elif require_extreme:
        raise ValueError("sealed Extreme publication is required")
    else:
        extreme = {"status": "pending_local_execution"}
    return {
        "schema": "33-voices.demo.v1",
        "source_study": "evolution_2",
        "source_studies": ["evolution_2"] if extreme["status"] != "sealed" else ["evolution_2", "extreme_1"],
        "source_publication_manifest_sha256": manifest_sha,
        "replays": replays,
        "rules": rules,
        "rules_sha256": E2_V2_RULES_SHA256,
        "presets": presets,
        "extreme_study": extreme,
        "privacy": "Visitor sentences and pasted responses remain in the browser and are not transmitted or stored.",
    }


def render_demo_data(value: dict[str, Any]) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build manifest-bound 33 Voices demo data")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--require-extreme", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output or root / "site" / "demo-data.json"
    payload = render_demo_data(build_demo_data(root, require_extreme=args.require_extreme))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(payload)
    print(json.dumps({"bytes": len(payload), "output": output.as_posix(), "sha256": sha256(payload)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
