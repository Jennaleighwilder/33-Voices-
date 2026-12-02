from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from voices_lab.artifacts import ArtifactStore, RunStatus
from voices_lab.matrix import model_identity_sha256, settings_sha256
from voices_lab.ollama import IdentityMismatch, OllamaError, OllamaProtocolError
from voices_lab.runner import RunOutcome, RunOutcomeStatus
from voices_lab.scoring import SCORE_SCHEMA
from voices_lab.types import RuleSpec

from .matrix import make_run_id_v2
from .prompts import render_task_v2
from .scoring import score_response_v2
from .types import ExperimentSpecV2, RunConditionV2, SentenceSpecV2


@dataclasses.dataclass(frozen=True, slots=True)
class CompletedRunBundleV2:
    run_id: str
    condition: RunConditionV2
    model: Mapping[str, Any]
    prompt: bytes
    request: Mapping[str, Any]
    response: bytes
    runtime: Mapping[str, Any]
    score: Mapping[str, Any]


def _default_stops(show: Mapping[str, Any]) -> tuple[str, ...]:
    parameters = show.get("parameters")
    if parameters is None:
        return ()
    if isinstance(parameters, Mapping):
        value = parameters.get("stop", ())
        if isinstance(value, str):
            return (value,)
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            return tuple(value)
        raise OllamaProtocolError("Ollama show default stops are malformed")
    if isinstance(parameters, str):
        result: list[str] = []
        for line in parameters.splitlines():
            key, separator, raw_value = line.partition(" ")
            if key != "stop" or not separator:
                continue
            try:
                value = json.loads(raw_value)
            except json.JSONDecodeError:
                value = raw_value
            if not isinstance(value, str):
                raise OllamaProtocolError("Ollama show default stop is not a string")
            result.append(value)
        return tuple(result)
    raise OllamaProtocolError("Ollama show response is missing parameters")


def _stops_sha256(stops: tuple[str, ...]) -> str:
    payload = json.dumps(list(stops), ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class RunnerV2:
    def __init__(
        self,
        *,
        experiment: ExperimentSpecV2,
        rules_by_catalog: Mapping[str, tuple[RuleSpec, ...]],
        sentences: tuple[SentenceSpecV2, ...],
        expected: Mapping[str, tuple[str, ...]],
        rule_catalog_sha256: Mapping[str, str],
        model_identities: Mapping[str, Mapping[str, Any]],
        adapter: Any,
        store: ArtifactStore,
        execution_fingerprint: Callable[[], str],
        now: Callable[[], str],
    ) -> None:
        self.experiment = experiment
        self.rules_by_catalog = dict(rules_by_catalog)
        self.sentences = sentences
        self.expected = dict(expected)
        self.rule_catalog_sha256 = dict(rule_catalog_sha256)
        self.model_identities = {slot: dict(identity) for slot, identity in model_identities.items()}
        self.adapter = adapter
        self.store = store
        self.execution_fingerprint = execution_fingerprint
        self.now = now
        known_slots = {model.slot_id for model in experiment.models}
        if not self.model_identities or not set(self.model_identities).issubset(known_slots):
            raise ValueError("model identities must name one or more frozen experiment slots")
        if set(self.rules_by_catalog) != set(self.rule_catalog_sha256):
            raise ValueError("rule catalogs and their hashes must cover the same keys")

    def _material(self, condition: RunConditionV2) -> tuple[dict[str, Any], bytes, str, tuple[str, ...]]:
        if condition.experiment_id != self.experiment.experiment_id:
            raise ValueError("condition experiment does not match the runner")
        if condition.stage not in {"stage_a", "stage_b"}:
            raise ValueError("condition stage is invalid")
        try:
            model_spec = next(model for model in self.experiment.models if model.slot_id == condition.model_slot_id)
            identity = dict(self.model_identities[condition.model_slot_id])
            rules = self.rules_by_catalog[condition.rule_catalog]
            catalog_hash = self.rule_catalog_sha256[condition.rule_catalog]
            expected = self.expected[condition.sentence_id]
        except (StopIteration, KeyError) as exc:
            raise ValueError("condition references an unavailable model, rule catalog, or expected output") from exc
        if identity.get("slot_id") != condition.model_slot_id:
            raise ValueError("model identity slot does not match the condition")
        if identity.get("runtime_name") != model_spec.runtime_name:
            raise ValueError("model runtime name does not match the experiment")
        required_hashes = (
            "ollama_digest",
            "gguf_sha256",
            "native_template_sha256",
            "default_stop_sha256",
        )
        for field in required_hashes:
            value = str(identity.get(field, ""))
            if len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
                raise ValueError(f"model identity field {field} is incomplete")
        prompt = render_task_v2(
            self.experiment,
            rules,
            self.sentences,
            condition.sentence_id,
            condition.prompt_mode,
            self.expected,
        )
        run_id = make_run_id_v2(
            condition,
            task_prompt_sha256=hashlib.sha256(prompt).hexdigest(),
            model_identity_sha256=model_identity_sha256(identity),
            decoding_settings_sha256=settings_sha256(self.experiment.decoding),
            native_template_sha256=str(identity["native_template_sha256"]),
            default_stop_sha256=str(identity["default_stop_sha256"]),
        )
        if len(catalog_hash) != 64:
            raise ValueError("rule catalog hash is incomplete")
        return identity, prompt, run_id, expected

    def _recheck_live_identity(self, identity: Mapping[str, Any]) -> None:
        runtime_name = str(identity["runtime_name"])
        digest = str(identity["ollama_digest"])
        version = self.adapter.version()
        if version != identity.get("engine_version"):
            raise IdentityMismatch("Ollama engine version changed")
        self.adapter.inventory(expected={runtime_name: digest})
        show = self.adapter.show(runtime_name)
        template = show.get("template") if isinstance(show, Mapping) else None
        if not isinstance(template, str):
            raise OllamaProtocolError("Ollama show response is missing native template")
        template_hash = hashlib.sha256(template.encode("utf-8")).hexdigest()
        if template != identity.get("native_template") or template_hash != identity.get("native_template_sha256"):
            raise IdentityMismatch("registered native template changed")
        stops = _default_stops(show)
        if stops != tuple(identity.get("default_stops", ())) or _stops_sha256(stops) != identity.get("default_stop_sha256"):
            raise IdentityMismatch("registered default stops changed")
        if self.execution_fingerprint() != identity.get("execution_fingerprint"):
            raise IdentityMismatch("execution-body fingerprint changed")

    def run(
        self,
        condition: RunConditionV2,
        *,
        resume: bool = False,
        retry: int = 1,
    ) -> RunOutcome:
        del resume
        identity, prompt, run_id, expected = self._material(condition)
        state = self.store.inspect(run_id)
        if state.status is RunStatus.COMPLETE:
            return RunOutcome(run_id, RunOutcomeStatus.SKIPPED, state.path)

        runtime_name = str(identity["runtime_name"])
        started_at = self.now()
        try:
            self._recheck_live_identity(identity)
            generation = self.adapter.generate_native(runtime_name, prompt, self.experiment.decoding)
        except OllamaError as exc:
            attempt = self.store.write_attempt(
                run_id,
                exc,
                retry=retry,
                started_at=started_at,
                ended_at=self.now(),
            )
            return RunOutcome(run_id, RunOutcomeStatus.ATTEMPT_FAILED, attempt)

        prompt_hash = hashlib.sha256(prompt).hexdigest()
        response_hash = hashlib.sha256(generation.response_bytes).hexdigest()
        request = {
            "model": runtime_name,
            "prompt": prompt.decode("utf-8"),
            "raw": False,
            "stream": False,
            "options": {
                "temperature": self.experiment.decoding.temperature,
                "seed": self.experiment.decoding.seed,
                "num_predict": self.experiment.decoding.num_predict,
                "num_ctx": self.experiment.decoding.num_ctx,
            },
        }
        model_record = dict(identity)
        model_record["model_identity_sha256"] = model_identity_sha256(identity)
        score = {
            "schema": SCORE_SCHEMA,
            **score_response_v2(
                generation.response_bytes,
                expected,
                sentence_id=condition.sentence_id,
                rule_catalog_sha256=self.rule_catalog_sha256[condition.rule_catalog],
                prompt_mode=condition.prompt_mode,
            ),
        }
        runtime = {
            "engine_version": identity["engine_version"],
            "execution_fingerprint": identity["execution_fingerprint"],
            "model_digest": identity["ollama_digest"],
            "native_template_sha256": identity["native_template_sha256"],
            "default_stop_sha256": identity["default_stop_sha256"],
            "prompt_sha256": prompt_hash,
            "response_sha256": response_hash,
            "done_reason": generation.done_reason,
            "total_duration": generation.total_duration,
            "load_duration": generation.load_duration,
            "prompt_eval_count": generation.prompt_eval_count,
            "prompt_eval_duration": generation.prompt_eval_duration,
            "eval_count": generation.eval_count,
            "eval_duration": generation.eval_duration,
            "transport_duration_ns": generation.transport_duration_ns,
            "ollama": generation.runtime_json,
        }
        completed = self.store.write_completed(
            CompletedRunBundleV2(
                run_id=run_id,
                condition=condition,
                model=model_record,
                prompt=prompt,
                request=request,
                response=generation.response_bytes,
                runtime=runtime,
                score=score,
            )
        )
        return RunOutcome(run_id, RunOutcomeStatus.COMPLETED, completed)

    def run_batch(
        self,
        conditions: Sequence[RunConditionV2],
        *,
        resume: bool = False,
        max_runs: int | None = None,
    ) -> tuple[RunOutcome, ...]:
        if max_runs is not None and max_runs < 1:
            raise ValueError("max_runs must be positive")
        outcomes: list[RunOutcome] = []
        executed = 0
        for condition in conditions:
            run_id = self._material(condition)[2]
            attempt_directory = self.store.attempts_root / run_id
            retries: list[int] = []
            if attempt_directory.is_dir():
                for attempt_file in attempt_directory.glob("*.json"):
                    value = json.loads(attempt_file.read_text(encoding="utf-8"))
                    retries.append(int(value["retry"]))
            outcome = self.run(condition, resume=resume, retry=max(retries, default=0) + 1)
            outcomes.append(outcome)
            if outcome.status is not RunOutcomeStatus.SKIPPED:
                executed += 1
                if max_runs is not None and executed >= max_runs:
                    break
        return tuple(outcomes)


__all__ = (
    "CompletedRunBundleV2",
    "RunOutcome",
    "RunOutcomeStatus",
    "RunnerV2",
)
