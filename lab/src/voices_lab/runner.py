from __future__ import annotations

import dataclasses
import enum
import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from .artifacts import ArtifactStore, CompletedRunBundle, RunStatus
from .matrix import make_run_id, model_identity_sha256, settings_sha256
from .ollama import OllamaError
from .prompts import apply_envelope, render_task
from .scoring import SCORE_SCHEMA, score_response
from .types import ExperimentSpec, RuleSpec, RunCondition


class RunOutcomeStatus(str, enum.Enum):
    COMPLETED = "completed"
    SKIPPED = "skipped"
    ATTEMPT_FAILED = "attempt_failed"


@dataclasses.dataclass(frozen=True, slots=True)
class RunOutcome:
    run_id: str
    status: RunOutcomeStatus
    path: Path | None


class Runner:
    def __init__(
        self,
        *,
        experiment: ExperimentSpec,
        rules: tuple[RuleSpec, ...],
        expected: tuple[str, ...],
        model_identities: Mapping[str, Mapping[str, Any]],
        adapter: Any,
        store: ArtifactStore,
        engine_version: str,
        host_fingerprint: str,
        now: Callable[[], str],
    ) -> None:
        self.experiment = experiment
        self.rules = rules
        self.expected = expected
        self.model_identities = {slot: dict(identity) for slot, identity in model_identities.items()}
        self.adapter = adapter
        self.store = store
        self.engine_version = engine_version
        self.host_fingerprint = host_fingerprint
        self.now = now
        if set(self.model_identities) != {model.slot_id for model in experiment.models}:
            raise ValueError("model identities must cover every experiment slot exactly once")

    def _material(self, condition: RunCondition) -> tuple[dict[str, Any], bytes, str]:
        if condition.experiment_id != self.experiment.experiment_id:
            raise ValueError("condition experiment does not match the runner")
        try:
            model_spec = next(
                model for model in self.experiment.models if model.slot_id == condition.model_slot_id
            )
            identity = dict(self.model_identities[condition.model_slot_id])
        except (StopIteration, KeyError) as exc:
            raise ValueError(f"unknown model slot: {condition.model_slot_id}") from exc
        if identity.get("slot_id") != condition.model_slot_id:
            raise ValueError("model identity slot does not match the condition")
        if identity.get("runtime_name") != model_spec.runtime_name:
            raise ValueError("model runtime name does not match the experiment")
        digest = str(identity.get("ollama_digest", ""))
        if len(digest) != 64 or any(character not in "0123456789abcdef" for character in digest):
            raise ValueError(f"model identity is incomplete for {condition.model_slot_id}")
        prompt = apply_envelope(
            render_task(self.experiment, self.rules, self.expected, condition.task_mode),
            condition.envelope,
        )
        run_id = make_run_id(
            condition,
            prompt_sha256=hashlib.sha256(prompt).hexdigest(),
            model_identity_sha256=model_identity_sha256(identity),
            settings_sha256=settings_sha256(self.experiment.decoding),
        )
        return identity, prompt, run_id

    def run(
        self,
        condition: RunCondition,
        *,
        resume: bool = False,
        retry: int = 1,
    ) -> RunOutcome:
        del resume
        identity, prompt, run_id = self._material(condition)
        state = self.store.inspect(run_id)
        if state.status is RunStatus.COMPLETE:
            return RunOutcome(run_id, RunOutcomeStatus.SKIPPED, state.path)

        runtime_name = str(identity["runtime_name"])
        digest = str(identity["ollama_digest"])
        started_at = self.now()
        try:
            self.adapter.inventory(expected={runtime_name: digest})
            generation = self.adapter.generate(runtime_name, prompt, self.experiment.decoding)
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
        score = {
            "schema": SCORE_SCHEMA,
            **dataclasses.asdict(score_response(generation.response_bytes, self.expected)),
        }
        request = {
            "model": runtime_name,
            "prompt_sha256": prompt_hash,
            "raw": True,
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
        runtime = {
            "engine_version": self.engine_version,
            "host_fingerprint": self.host_fingerprint,
            "model_digest": digest,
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
            CompletedRunBundle(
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
        conditions: Sequence[RunCondition],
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
            retries = []
            if attempt_directory.is_dir():
                for path in attempt_directory.glob("*.json"):
                    value = json.loads(path.read_text(encoding="utf-8"))
                    retries.append(int(value["retry"]))
            outcome = self.run(
                condition,
                resume=resume,
                retry=max(retries, default=0) + 1,
            )
            outcomes.append(outcome)
            if outcome.status is not RunOutcomeStatus.SKIPPED:
                executed += 1
                if max_runs is not None and executed >= max_runs:
                    break
        return tuple(outcomes)
