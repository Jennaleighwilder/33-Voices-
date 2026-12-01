from __future__ import annotations

import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from voices_lab.artifacts import ArtifactStore, RunStatus
from voices_lab.config import load_experiment, load_rules
from voices_lab.matrix import enumerate_conditions, make_run_id, model_identity_sha256, settings_sha256
from voices_lab.ollama import (
    GenerationResult,
    IdentityMismatch,
    OllamaProtocolError,
    OllamaTransportError,
)
from voices_lab.oracle import compute_all, render_expected
from voices_lab.prompts import apply_envelope, render_task
from voices_lab.runner import RunOutcomeStatus, Runner


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = load_experiment(ROOT / "lab" / "experiments" / "evolution_1.json")
RULES = load_rules(ROOT / "lab" / "rules" / "voices_v1.json")
EXPECTED = compute_all(RULES, EXPERIMENT.base_sentence)
MODEL_IDENTITIES = {
    model.slot_id: {
        "slot_id": model.slot_id,
        "runtime_name": model.runtime_name,
        "ollama_digest": hashlib.sha256(model.slot_id.encode()).hexdigest(),
        "source_revision": "1" * 40,
        "gguf_sha256": "2" * 64,
        "quantization": "Q8_0",
    }
    for model in EXPERIMENT.models
}
INVENTORY = {
    identity["runtime_name"]: identity["ollama_digest"]
    for identity in MODEL_IDENTITIES.values()
}


class FakeAdapter:
    def __init__(self, *, transport_failure=False, protocol_failure=False, stale=False):
        self.events = []
        self.transport_failure = transport_failure
        self.protocol_failure = protocol_failure
        self.stale = stale

    def inventory(self, *, expected):
        self.events.append(("inventory", dict(expected)))
        if self.stale:
            raise IdentityMismatch("stale digest")
        return object()

    def generate(self, model, prompt, settings):
        self.events.append(("generate", model, prompt, settings))
        if self.transport_failure:
            raise OllamaTransportError("connection lost")
        if self.protocol_failure:
            raise OllamaProtocolError("incomplete response")
        response = render_expected(EXPECTED)
        return GenerationResult(
            response_bytes=response,
            done_reason="stop",
            total_duration=100,
            load_duration=10,
            prompt_eval_count=20,
            prompt_eval_duration=30,
            eval_count=40,
            eval_duration=60,
            transport_duration_ns=70,
            runtime_json={"model": model, "response": response.decode(), "done_reason": "stop"},
        )


def make_runner(root, adapter):
    return Runner(
        experiment=EXPERIMENT,
        rules=RULES,
        expected=EXPECTED,
        model_identities=MODEL_IDENTITIES,
        adapter=adapter,
        store=ArtifactStore(root / "runs", attempts_root=root / "attempts"),
        engine_version="0.40.19",
        host_fingerprint="sha256:" + "f" * 64,
        now=lambda: "2026-12-01T12:00:00Z",
    )


class RunnerTests(unittest.TestCase):
    def test_success_rechecks_identity_immediately_before_generation_and_writes_bundle(self):
        condition = enumerate_conditions(EXPERIMENT, INVENTORY)[0]
        adapter = FakeAdapter()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            runner = make_runner(root, adapter)

            outcome = runner.run(condition)
            completed = root / "runs" / outcome.run_id
            request = json.loads((completed / "request.json").read_text())
            model = json.loads((completed / "model.json").read_text())
            runtime = json.loads((completed / "runtime.json").read_text())
            score = json.loads((completed / "score.json").read_text())

            prompt = apply_envelope(
                render_task(EXPERIMENT, RULES, EXPECTED, condition.task_mode),
                condition.envelope,
            )
            identity = MODEL_IDENTITIES[condition.model_slot_id]
            expected_run_id = make_run_id(
                condition,
                prompt_sha256=hashlib.sha256(prompt).hexdigest(),
                model_identity_sha256=model_identity_sha256(identity),
                settings_sha256=settings_sha256(EXPERIMENT.decoding),
            )

            self.assertEqual(RunOutcomeStatus.COMPLETED, outcome.status)
            self.assertEqual(expected_run_id, outcome.run_id)
            self.assertEqual(["inventory", "generate"], [item[0] for item in adapter.events])
            self.assertEqual(
                {identity["runtime_name"]: identity["ollama_digest"]},
                adapter.events[0][1],
            )
            self.assertEqual(hashlib.sha256(prompt).hexdigest(), request["prompt_sha256"])
            self.assertEqual(EXPERIMENT.decoding.seed, request["options"]["seed"])
            self.assertEqual(identity["ollama_digest"], model["ollama_digest"])
            self.assertEqual("0.40.19", runtime["engine_version"])
            self.assertEqual(70, runtime["transport_duration_ns"])
            self.assertTrue(score["exact_response"])
            self.assertEqual(RunStatus.COMPLETE, runner.store.inspect(outcome.run_id).status)

    def test_transport_failure_writes_attempt_only(self):
        condition = enumerate_conditions(EXPERIMENT, INVENTORY)[0]
        adapter = FakeAdapter(transport_failure=True)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            runner = make_runner(root, adapter)

            outcome = runner.run(condition, retry=2)

            self.assertEqual(RunOutcomeStatus.ATTEMPT_FAILED, outcome.status)
            self.assertFalse((root / "runs" / outcome.run_id).exists())
            attempts = list((root / "attempts" / outcome.run_id).glob("*.json"))
            self.assertEqual(1, len(attempts))
            self.assertNotIn("connection lost", attempts[0].read_text())

    def test_completed_run_is_never_generated_or_changed_by_retry(self):
        condition = enumerate_conditions(EXPERIMENT, INVENTORY)[0]
        adapter = FakeAdapter()
        with tempfile.TemporaryDirectory() as temporary:
            runner = make_runner(Path(temporary), adapter)
            first = runner.run(condition)
            receipt = (first.path / "receipt.json").read_bytes()

            second = runner.run(condition, retry=2, resume=True)

            self.assertEqual(RunOutcomeStatus.SKIPPED, second.status)
            self.assertEqual(1, sum(item[0] == "generate" for item in adapter.events))
            self.assertEqual(receipt, (first.path / "receipt.json").read_bytes())

    def test_identity_or_protocol_failure_writes_attempt_without_scoring(self):
        condition = enumerate_conditions(EXPERIMENT, INVENTORY)[0]
        for adapter in (FakeAdapter(stale=True), FakeAdapter(protocol_failure=True)):
            with self.subTest(adapter=type(adapter).__name__), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                runner = make_runner(root, adapter)

                outcome = runner.run(condition)

                self.assertEqual(RunOutcomeStatus.ATTEMPT_FAILED, outcome.status)
                self.assertFalse((root / "runs").exists() and any((root / "runs").iterdir()))
                self.assertEqual(1, len(list((root / "attempts" / outcome.run_id).glob("*.json"))))

    def test_max_one_then_resume_completes_next_cell_without_changing_first(self):
        conditions = enumerate_conditions(EXPERIMENT, INVENTORY)[:3]
        adapter = FakeAdapter()
        with tempfile.TemporaryDirectory() as temporary:
            runner = make_runner(Path(temporary), adapter)
            first_batch = runner.run_batch(conditions, max_runs=1)
            first_receipt = (first_batch[0].path / "receipt.json").read_bytes()

            second_batch = runner.run_batch(conditions, resume=True, max_runs=1)

            self.assertEqual(1, len(first_batch))
            self.assertEqual(2, len(second_batch))
            self.assertEqual(RunOutcomeStatus.SKIPPED, second_batch[0].status)
            self.assertEqual(RunOutcomeStatus.COMPLETED, second_batch[1].status)
            self.assertEqual(first_receipt, (first_batch[0].path / "receipt.json").read_bytes())
            self.assertEqual(2, sum(item[0] == "generate" for item in adapter.events))

    def test_resumed_transport_failure_gets_a_new_retry_record(self):
        condition = enumerate_conditions(EXPERIMENT, INVENTORY)[0]
        adapter = FakeAdapter(transport_failure=True)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            runner = make_runner(root, adapter)

            runner.run_batch((condition,), max_runs=1)
            runner.run_batch((condition,), resume=True, max_runs=1)

            run_id = runner._material(condition)[2]
            attempts = sorted((root / "attempts" / run_id).glob("*.json"))
            self.assertEqual(2, len(attempts))
            self.assertEqual([1, 2], [json.loads(path.read_text())["retry"] for path in attempts])


if __name__ == "__main__":
    unittest.main()
