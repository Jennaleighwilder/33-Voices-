from __future__ import annotations

import dataclasses
import json
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from .sealing import assert_portable, canonical_json


SIZE_ORDER = {"135m": 0, "360m": 1, "1.7b": 2}
WEIGHT_ORDER = {"base": 0, "instruct": 1}
TASK_ORDER = {"answers_present": 0, "answers_withheld": 1}
ENVELOPE_ORDER = {"raw": 0, "instruction": 1}


@dataclasses.dataclass(frozen=True, slots=True)
class ConditionSummary:
    model_slot_id: str
    size: str
    weight_type: str
    task_mode: str
    envelope: str
    status: str
    replicates: tuple[int, ...]
    output_hashes: tuple[str, ...]
    output_sha256: str | None
    exact_response: bool | None
    exact_payload_rate: float | None
    structural_compliance: bool | None
    reasons: tuple[str, ...]
    label_recall_rate: float | None = None
    stop_compliance: bool | None = None


@dataclasses.dataclass(frozen=True, slots=True)
class HypothesisResult:
    hypothesis_id: str
    status: str
    details: tuple[dict[str, Any], ...]


def _condition_key(record: Mapping[str, Any]) -> tuple[str, str, str, str, str]:
    condition = record.get("condition")
    model = record.get("model")
    if not isinstance(condition, Mapping) or not isinstance(model, Mapping):
        raise ValueError("run record must contain condition and model objects")
    return (
        str(model.get("size", "")),
        str(model.get("weight_type", "")),
        str(condition.get("model_slot_id", "")),
        str(condition.get("task_mode", "")),
        str(condition.get("envelope", "")),
    )


def _condition_sort_key(key: tuple[str, str, str, str, str]) -> tuple[int, int, int, int, str]:
    size, weight, slot, task, envelope = key
    return (
        SIZE_ORDER.get(size, 99),
        WEIGHT_ORDER.get(weight, 99),
        TASK_ORDER.get(task, 99),
        ENVELOPE_ORDER.get(envelope, 99),
        slot,
    )


def _same(records: Sequence[Mapping[str, Any]], getter) -> bool:
    encoded = [canonical_json(getter(record)) for record in records]
    return len(set(encoded)) == 1


def _blocked_summary(
    key: tuple[str, str, str, str, str],
    records: Sequence[Mapping[str, Any]],
    reasons: Iterable[str],
) -> ConditionSummary:
    size, weight, slot, task, envelope = key
    replicates = tuple(
        sorted(
            int(record.get("condition", {}).get("replicate", 0))
            for record in records
            if isinstance(record.get("condition"), Mapping)
        )
    )
    hashes = tuple(
        str(record.get("runtime", {}).get("response_sha256", ""))
        for record in sorted(
            records,
            key=lambda item: int(item.get("condition", {}).get("replicate", 0)),
        )
        if isinstance(record.get("runtime"), Mapping)
    )
    return ConditionSummary(
        model_slot_id=slot,
        size=size,
        weight_type=weight,
        task_mode=task,
        envelope=envelope,
        status="blocked",
        replicates=replicates,
        output_hashes=hashes,
        output_sha256=None,
        exact_response=None,
        exact_payload_rate=None,
        structural_compliance=None,
        reasons=tuple(dict.fromkeys(reasons)),
    )


def summarize_conditions(records: Sequence[Mapping[str, Any]]) -> tuple[ConditionSummary, ...]:
    groups: dict[tuple[str, str, str, str, str], list[Mapping[str, Any]]] = defaultdict(list)
    for record in records:
        groups[_condition_key(record)].append(record)

    summaries: list[ConditionSummary] = []
    for key in sorted(groups, key=_condition_sort_key):
        group = sorted(
            groups[key], key=lambda item: int(item.get("condition", {}).get("replicate", 0))
        )
        replicates = tuple(int(item["condition"]["replicate"]) for item in group)
        reasons: list[str] = []
        if replicates != (1, 2, 3):
            reasons.append("replicates must be exactly 1, 2, and 3")
        if any(item.get("status", "completed") != "completed" for item in group):
            reasons.append("one or more runs are blocked")
        if reasons:
            summaries.append(_blocked_summary(key, group, reasons))
            continue

        identity_comparisons = (
            ("engine version mismatch", lambda item: item["runtime"].get("engine_version")),
            ("host fingerprint mismatch", lambda item: item["runtime"].get("host_fingerprint")),
            ("model digest mismatch", lambda item: item["runtime"].get("model_digest")),
            ("prompt hash mismatch", lambda item: item["runtime"].get("prompt_sha256")),
            ("request settings mismatch", lambda item: item.get("request")),
        )
        for reason, getter in identity_comparisons:
            try:
                equal = _same(group, getter)
            except (KeyError, TypeError):
                equal = False
            if not equal:
                reasons.append(reason)
        if reasons:
            summaries.append(_blocked_summary(key, group, reasons))
            continue

        output_hashes = tuple(str(item["runtime"].get("response_sha256", "")) for item in group)
        size, weight, slot, task, envelope = key
        if len(set(output_hashes)) != 1:
            summaries.append(
                ConditionSummary(
                    model_slot_id=slot,
                    size=size,
                    weight_type=weight,
                    task_mode=task,
                    envelope=envelope,
                    status="unstable",
                    replicates=replicates,
                    output_hashes=output_hashes,
                    output_sha256=None,
                    exact_response=None,
                    exact_payload_rate=None,
                    structural_compliance=None,
                    reasons=("repeat output hashes differ",),
                )
            )
            continue
        output_comparisons = (
            ("done reason mismatch", lambda item: item["runtime"].get("done_reason")),
            ("prompt token count mismatch", lambda item: item["runtime"].get("prompt_eval_count")),
            ("output token count mismatch", lambda item: item["runtime"].get("eval_count")),
            ("score metadata mismatch", lambda item: item.get("score")),
        )
        output_reasons = []
        for reason, getter in output_comparisons:
            try:
                equal = _same(group, getter)
            except (KeyError, TypeError):
                equal = False
            if not equal:
                output_reasons.append(reason)
        if output_reasons:
            summaries.append(_blocked_summary(key, group, output_reasons))
            continue
        score = group[0].get("score")
        if not isinstance(score, Mapping):
            summaries.append(_blocked_summary(key, group, ("score record is missing",)))
            continue
        try:
            exact_response = bool(score["exact_response"])
            exact_payload_rate = float(score["exact_payload_rate"])
            structural = bool(score["structural_compliance"])
            label_recall_rate = float(score["label_recall_rate"])
            stop_compliance = bool(score["stop_compliance"])
        except (KeyError, TypeError, ValueError):
            summaries.append(_blocked_summary(key, group, ("score record is incomplete",)))
            continue
        summaries.append(
            ConditionSummary(
                model_slot_id=slot,
                size=size,
                weight_type=weight,
                task_mode=task,
                envelope=envelope,
                status="repeatable",
                replicates=replicates,
                output_hashes=output_hashes,
                output_sha256=output_hashes[0],
                exact_response=exact_response,
                exact_payload_rate=exact_payload_rate,
                structural_compliance=structural,
                reasons=(),
                label_recall_rate=label_recall_rate,
                stop_compliance=stop_compliance,
            )
        )
    return tuple(summaries)


def _index(summaries: Sequence[ConditionSummary]) -> dict[tuple[str, str, str, str], ConditionSummary]:
    result: dict[tuple[str, str, str, str], ConditionSummary] = {}
    for summary in summaries:
        key = (summary.size, summary.weight_type, summary.task_mode, summary.envelope)
        if key in result:
            raise ValueError(f"duplicate condition summary: {key}")
        result[key] = summary
    return result


def _repeatable(index, keys):
    values = []
    for key in keys:
        summary = index.get(key)
        if summary is None or summary.status != "repeatable":
            return None
        values.append(summary)
    return values


def _direction(values: Sequence[float]) -> str:
    if values and all(value >= 0 for value in values) and any(value > 0 for value in values):
        return "observed"
    if values and all(value <= 0 for value in values) and any(value < 0 for value in values):
        return "not observed"
    return "mixed"


def _h1(index, envelope_filter: str | None = None):
    details = []
    differences = []
    incomplete = False
    envelopes = (envelope_filter,) if envelope_filter else tuple(ENVELOPE_ORDER)
    for size in SIZE_ORDER:
        for weight in WEIGHT_ORDER:
            for envelope in envelopes:
                present = index.get((size, weight, "answers_present", envelope))
                withheld = index.get((size, weight, "answers_withheld", envelope))
                if (
                    present is None
                    or withheld is None
                    or present.status != "repeatable"
                    or withheld.status != "repeatable"
                ):
                    incomplete = True
                    continue
                difference = float(present.exact_payload_rate) - float(withheld.exact_payload_rate)
                differences.append(difference)
                details.append(
                    {
                        "size": size,
                        "weight_type": weight,
                        "envelope": envelope,
                        "answers_present": present.exact_payload_rate,
                        "answers_withheld": withheld.exact_payload_rate,
                        "exact_payload_difference": difference,
                    }
                )
    return ("[PARTIAL]" if incomplete else _direction(differences)), tuple(details)


def _h2(index):
    details = []
    payload_differences = []
    structural_differences = []
    incomplete = False
    for size in SIZE_ORDER:
        for task in TASK_ORDER:
            for envelope in ENVELOPE_ORDER:
                base = index.get((size, "base", task, envelope))
                instruct = index.get((size, "instruct", task, envelope))
                if (
                    base is None
                    or instruct is None
                    or base.status != "repeatable"
                    or instruct.status != "repeatable"
                ):
                    incomplete = True
                    continue
                payload = float(instruct.exact_payload_rate) - float(base.exact_payload_rate)
                structural = int(bool(instruct.structural_compliance)) - int(bool(base.structural_compliance))
                payload_differences.append(payload)
                structural_differences.append(structural)
                details.append(
                    {
                        "size": size,
                        "task_mode": task,
                        "envelope": envelope,
                        "exact_payload_difference": payload,
                        "structural_difference": structural,
                    }
                )
    all_values = payload_differences + structural_differences
    return ("[PARTIAL]" if incomplete else _direction(all_values)), tuple(details)


def _h3(index):
    details = []
    statuses = []
    for envelope in ENVELOPE_ORDER:
        status, comparisons = _h1(index, envelope)
        statuses.append(status)
        details.append({"envelope": envelope, "stratum_status": status, "comparisons": comparisons})
    if "[PARTIAL]" in statuses:
        status = "[PARTIAL]"
    elif statuses == ["observed", "observed"]:
        status = "observed"
    elif statuses == ["not observed", "not observed"]:
        status = "not observed"
    else:
        status = "mixed"
    return status, tuple(details)


def _h4(index):
    details = []
    payload_deltas = []
    structural_deltas = []
    incomplete = False
    sizes = tuple(SIZE_ORDER)
    for task in TASK_ORDER:
        for envelope in ENVELOPE_ORDER:
            cells = [index.get((size, "instruct", task, envelope)) for size in sizes]
            if any(cell is None or cell.status != "repeatable" for cell in cells):
                incomplete = True
                continue
            payload = [float(cell.exact_payload_rate) for cell in cells]
            structural = [int(bool(cell.structural_compliance)) for cell in cells]
            cell_payload_deltas = [right - left for left, right in zip(payload, payload[1:])]
            cell_structural_deltas = [right - left for left, right in zip(structural, structural[1:])]
            payload_deltas.extend(cell_payload_deltas)
            structural_deltas.extend(cell_structural_deltas)
            details.append(
                {
                    "task_mode": task,
                    "envelope": envelope,
                    "sizes": sizes,
                    "exact_payload_rates": payload,
                    "structural_values": structural,
                    "exact_payload_differences": cell_payload_deltas,
                    "structural_differences": cell_structural_deltas,
                }
            )
    return (
        "[PARTIAL]" if incomplete else _direction(payload_deltas + structural_deltas),
        tuple(details),
    )


def _h5(index):
    details = []
    differences = []
    incomplete = False
    for size in SIZE_ORDER:
        for weight in WEIGHT_ORDER:
            for task in TASK_ORDER:
                raw = index.get((size, weight, task, "raw"))
                instruction = index.get((size, weight, task, "instruction"))
                if (
                    raw is None
                    or instruction is None
                    or raw.status != "repeatable"
                    or instruction.status != "repeatable"
                ):
                    incomplete = True
                    continue
                differs = raw.output_sha256 != instruction.output_sha256
                differences.append(differs)
                details.append(
                    {
                        "size": size,
                        "weight_type": weight,
                        "task_mode": task,
                        "raw_output_sha256": raw.output_sha256,
                        "instruction_output_sha256": instruction.output_sha256,
                        "output_hash_difference": differs,
                    }
                )
    status = "observed" if any(differences) else "not observed"
    return ("[PARTIAL]" if incomplete else status), tuple(details)


def adjudicate_hypotheses(
    summaries: Sequence[ConditionSummary],
) -> tuple[HypothesisResult, ...]:
    index = _index(summaries)
    functions = (_h1, _h2, _h3, _h4, _h5)
    results = []
    for number, function in enumerate(functions, 1):
        status, details = function(index)
        results.append(HypothesisResult(f"H{number}", status, tuple(details)))
    return tuple(results)


def _record_sort_key(record: Mapping[str, Any]):
    condition = record.get("condition", {})
    model = record.get("model", {})
    return (
        SIZE_ORDER.get(str(model.get("size", "")), 99),
        WEIGHT_ORDER.get(str(model.get("weight_type", "")), 99),
        TASK_ORDER.get(str(condition.get("task_mode", "")), 99),
        ENVELOPE_ORDER.get(str(condition.get("envelope", "")), 99),
        int(condition.get("replicate", 0)),
        str(record.get("run_id", "")),
    )


def render_results_jsonl(records: Sequence[Mapping[str, Any]]) -> bytes:
    rendered = bytearray()
    for record in sorted(records, key=_record_sort_key):
        value = dict(record)
        assert_portable(value, "results")
        rendered.extend(canonical_json(value))
    return bytes(rendered)


def _display(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.6f}"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def render_report(
    summaries: Sequence[ConditionSummary],
    hypotheses: Sequence[HypothesisResult],
    *,
    records: Sequence[Mapping[str, Any]] = (),
    rules: Sequence[Any] = (),
    model_metadata: Sequence[Mapping[str, Any]] = (),
    execution_metadata: Mapping[str, Any] | None = None,
) -> str:
    run_count = sum(len(summary.replicates) for summary in summaries)
    repeatable = sum(summary.status == "repeatable" for summary in summaries)
    unstable = sum(summary.status == "unstable" for summary in summaries)
    blocked = sum(summary.status == "blocked" for summary in summaries)
    lines = [
        "# 33 Voices Laboratory — Evolution 1",
        "",
        "The pilot copy is historical context only. Evolution 1 reports answers-present and answers-withheld conditions separately.",
        "",
        "## Study status",
        "",
        f"- {run_count} run bundles",
        f"- {len(summaries)} condition cells",
        f"- {repeatable} repeatable",
        f"- {unstable} unstable",
        f"- {blocked} blocked",
        "",
        "## Model and table provenance",
        "",
        "Tables are generated from receipt-verified response bytes. Derived scores use `voices-lab.score.v2`; the original run receipts and score records remain preserved in each run bundle.",
        "",
        "## Hypothesis results",
        "",
        "| Hypothesis | Status |",
        "|---|---|",
    ]
    if execution_metadata:
        lines[14:14] = [
            "The execution-body fingerprint was supplemented after execution from the authenticated ED25519 server key. The legacy destination hashes in the original receipts remain unchanged.",
            "",
        ]
    for result in hypotheses:
        lines.append(f"| {result.hypothesis_id} | {result.status} |")
    lines.extend(
        (
            "",
            "## Condition cells",
            "",
            "| Size | Weight | Task | Envelope | Status | Exact payload rate | Label recall | Structural | Stop | Output SHA-256 |",
            "|---|---|---|---|---|---:|---:|---|---|---|",
        )
    )
    for summary in sorted(
        summaries,
        key=lambda item: _condition_sort_key(
            (item.size, item.weight_type, item.model_slot_id, item.task_mode, item.envelope)
        ),
    ):
        task = summary.task_mode.replace("_", "-")
        lines.append(
            f"| {summary.size} | {summary.weight_type} | {task} | {summary.envelope} | "
            f"{summary.status} | {_display(summary.exact_payload_rate)} | "
            f"{_display(summary.label_recall_rate)} | {_display(summary.structural_compliance)} | "
            f"{_display(summary.stop_compliance)} | {_display(summary.output_sha256)} |"
        )
    unstable_keys = {
        (item.model_slot_id, item.task_mode, item.envelope)
        for item in summaries
        if item.status == "unstable"
    }
    if unstable_keys:
        lines.extend(
            (
                "",
                "## Unstable replicate outcomes",
                "",
                "No majority outcome replaces these observed runs.",
                "",
                "| Model slot | Task | Envelope | Replicate | Response SHA-256 | Exact payload rate | Label recall | Structural | Stop | Extra nonempty |",
                "|---|---|---|---:|---|---:|---:|---|---|---:|",
            )
        )
        for record in sorted(records, key=_record_sort_key):
            condition = record.get("condition", {})
            key = (
                str(condition.get("model_slot_id", "")),
                str(condition.get("task_mode", "")),
                str(condition.get("envelope", "")),
            )
            if key not in unstable_keys:
                continue
            runtime = record.get("runtime", {})
            score = record.get("score", {})
            lines.append(
                f"| {key[0]} | {key[1].replace('_', '-')} | {key[2]} | "
                f"{condition.get('replicate')} | {runtime.get('response_sha256')} | "
                f"{_display(score.get('exact_payload_rate'))} | "
                f"{_display(score.get('label_recall_rate'))} | "
                f"{_display(score.get('structural_compliance'))} | "
                f"{_display(score.get('stop_compliance'))} | "
                f"{_display(score.get('extra_nonempty_lines'))} |"
            )
    if rules and records:
        labels_by_family: dict[str, set[int]] = defaultdict(set)
        for rule in rules:
            family = str(getattr(rule, "family", ""))
            label = int(getattr(rule, "label", 0))
            if family and label:
                labels_by_family[family].add(label)
        lines.extend(
            (
                "",
                "## Exact accuracy by rule family",
                "",
                "| Task | Rule family | Exact payloads | Opportunities | Rate |",
                "|---|---|---:|---:|---:|",
            )
        )
        for task in TASK_ORDER:
            task_records = [
                record
                for record in records
                if record.get("condition", {}).get("task_mode") == task
            ]
            for family in sorted(labels_by_family):
                labels = labels_by_family[family]
                exact = sum(
                    len(labels.intersection(record.get("score", {}).get("exact_labels", ())))
                    for record in task_records
                )
                opportunities = len(task_records) * len(labels)
                rate = exact / opportunities if opportunities else 0.0
                lines.append(
                    f"| {task.replace('_', '-')} | {family} | {exact} | "
                    f"{opportunities} | {_display(rate)} |"
                )
    if model_metadata:
        lines.extend(
            (
                "",
                "## Model sources and supplemental runtime metadata",
                "",
                "Runtime metadata was observed after execution and is digest-linked; it is not represented as pre-run custody evidence.",
                "",
                "| Model slot | Source | Source revision | Parameters | Ollama digest | Template SHA-256 | Default stops | Observed at |",
                "|---|---|---|---:|---|---|---|---|",
            )
        )
        for item in model_metadata:
            lines.append(
                f"| {item.get('slot_id')} | {item.get('repo_id')} | {item.get('source_revision')} | "
                f"{item.get('parameter_count')} | {item.get('ollama_digest')} | "
                f"{item.get('template_sha256')} | "
                f"`{json.dumps(item.get('default_stops', []), separators=(',', ':'))}` | "
                f"{item.get('observed_at')} |"
            )
    lines.extend(("", "## Paired differences", ""))
    for result in hypotheses:
        lines.append(f"### {result.hypothesis_id} — {result.status}")
        lines.append("")
        if not result.details:
            lines.append("No complete repeatable comparison set was available.")
        else:
            for detail in result.details:
                lines.append(f"- `{json.dumps(detail, sort_keys=True, separators=(',', ':'))}`")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
