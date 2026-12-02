from __future__ import annotations

import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from voices_lab.artifacts import ArtifactStore, RunStatus
from voices_lab.evolution2.config import load_experiment_v2, load_rules_v2, load_sentences_v2
from voices_lab.evolution2.oracle import expected_by_sentence, render_expected_v2
from voices_lab.evolution2.runner import RunOutcomeStatus, RunnerV2, _default_stops
from voices_lab.evolution2.types import RunConditionV2
from voices_lab.ollama import GenerationResult, IdentityMismatch


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = load_experiment_v2(ROOT / "lab" / "experiments" / "evolution_2.json")
RULES = load_rules_v2(ROOT / "lab" / "rules" / "voices_v2.json")
SENTENCES = load_sentences_v2(ROOT / "lab" / "sentences" / "evolution_2.json")
EXPECTED = expected_by_sentence(RULES, SENTENCES)
RULE_HASH = hashlib.sha256((ROOT / "lab" / "rules" / "voices_v2.json").read_bytes()).hexdigest()
MODEL_SPEC = EXPERIMENT.models[0]
TEMPLATE = "{{ if .System }}<system>{{ .System }}</system>{{ end }}<user>{{ .Prompt }}</user>"
STOPS = ("<|eot_id|>", "<|end_of_text|>")
FINGERPRINT = "sha256:" + "f" * 64
IDENTITY = {
    "slot_id": MODEL_SPEC.slot_id,
    "family": MODEL_SPEC.family,
    "tier": MODEL_SPEC.tier,
    "runtime_name": MODEL_SPEC.runtime_name,
    "ollama_digest": "a" * 64,
    "source_revision": "1" * 40,
    "gguf_sha256": "2" * 64,
    "quantization": "Q8_0",
    "native_template": TEMPLATE,
    "native_template_sha256": hashlib.sha256(TEMPLATE.encode()).hexdigest(),
    "default_stops": STOPS,
    "default_stop_sha256": hashlib.sha256(json.dumps(list(STOPS), separators=(",", ":"), sort_keys=True).encode()).hexdigest(),
    "engine_version": "0.40.19",
    "execution_fingerprint": FINGERPRINT,
}
CONDITION = RunConditionV2("evolution_2", "stage_a", MODEL_SPEC.slot_id, "T01", "voices_v2", "direct_compute", 1)


class FakeNativeAdapter:
    def __init__(self):
        self.events = []
        self.digest = IDENTITY["ollama_digest"]
        self.template = TEMPLATE
        self.stops = STOPS
        self.engine_version = "0.40.19"

    def version(self):
        self.events.append(("version",))
        return self.engine_version

    def inventory(self, *, expected):
        self.events.append(("inventory", dict(expected)))
        if expected != {MODEL_SPEC.runtime_name: self.digest}:
            raise IdentityMismatch("stale digest")
        return object()

    def show(self, model):
        self.events.append(("show", model))
        return {"template": self.template, "parameters": {"stop": list(self.stops)}}

    def generate_native(self, model, task, settings):
        self.events.append(("generate_native", model, task, settings))
        response = render_expected_v2(EXPECTED["T01"])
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
            runtime_json={"model": model, "response": response.decode(), "done": True, "done_reason": "stop"},
        )


def make_runner(root: Path, adapter: FakeNativeAdapter, *, fingerprint: str = FINGERPRINT, observations=None) -> RunnerV2:
    return RunnerV2(
        experiment=EXPERIMENT,
        rules_by_catalog={"voices_v2": RULES},
        sentences=SENTENCES,
        expected=EXPECTED,
        rule_catalog_sha256={"voices_v2": RULE_HASH},
        model_identities={MODEL_SPEC.slot_id: IDENTITY},
        adapter=adapter,
        store=ArtifactStore(root / "runs", attempts_root=root / "attempts", after_file_write=observations),
        execution_fingerprint=lambda: fingerprint,
        now=lambda: "2026-12-01T12:00:00Z",
    )


class EvolutionTwoRunnerTests(unittest.TestCase):
    def test_missing_show_parameters_means_no_default_stops(self) -> None:
        self.assertEqual((), _default_stops({"template": TEMPLATE}))

    def test_success_rechecks_complete_identity_then_writes_native_bundle_receipt_last(self) -> None:
        adapter = FakeNativeAdapter()
        observations = []
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            runner = make_runner(root, adapter, observations=lambda _staging, name: observations.append(name))

            outcome = runner.run(CONDITION)
            completed = outcome.path
            assert completed is not None
            request = json.loads((completed / "request.json").read_text())
            model = json.loads((completed / "model.json").read_text())
            runtime = json.loads((completed / "runtime.json").read_text())
            score = json.loads((completed / "score.json").read_text())

            self.assertEqual(RunOutcomeStatus.COMPLETED, outcome.status)
            self.assertEqual(["version", "inventory", "show", "generate_native"], [event[0] for event in adapter.events])
            self.assertEqual("receipt.json", observations[-1])
            self.assertEqual((completed / "prompt.txt").read_text(), request["prompt"])
            self.assertFalse(request["raw"])
            self.assertFalse(request["stream"])
            self.assertNotIn("tools", request)
            self.assertEqual(16384, request["options"]["num_ctx"])
            self.assertEqual(TEMPLATE, model["native_template"])
            self.assertEqual(IDENTITY["native_template_sha256"], model["native_template_sha256"])
            self.assertEqual(list(STOPS), model["default_stops"])
            self.assertEqual(FINGERPRINT, runtime["execution_fingerprint"])
            self.assertEqual(IDENTITY["ollama_digest"], runtime["model_digest"])
            self.assertEqual("T01", score["sentence_id"])
            self.assertEqual("direct_compute", score["prompt_mode"])
            self.assertEqual(RULE_HASH, score["rule_catalog_sha256"])
            self.assertEqual(EXPECTED["T01"], tuple((completed / "response.txt").read_text().splitlines()))
            self.assertEqual(RunStatus.COMPLETE, runner.store.inspect(outcome.run_id).status)

    def test_every_live_identity_mismatch_blocks_before_generation_and_writes_attempt_only(self) -> None:
        cases = {
            "digest": lambda adapter: setattr(adapter, "digest", "b" * 64),
            "template bytes": lambda adapter: setattr(adapter, "template", TEMPLATE + " changed"),
            "default stops": lambda adapter: setattr(adapter, "stops", ("different",)),
            "engine version": lambda adapter: setattr(adapter, "engine_version", "0.99.0"),
        }
        for name, mutate in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                adapter = FakeNativeAdapter()
                mutate(adapter)
                root = Path(temporary)
                outcome = make_runner(root, adapter).run(CONDITION)

                self.assertEqual(RunOutcomeStatus.ATTEMPT_FAILED, outcome.status)
                self.assertNotIn("generate_native", [event[0] for event in adapter.events])
                self.assertFalse((root / "runs").exists() and any((root / "runs").iterdir()))
                self.assertEqual(1, len(list((root / "attempts" / outcome.run_id).glob("*.json"))))

        with tempfile.TemporaryDirectory() as temporary:
            adapter = FakeNativeAdapter()
            root = Path(temporary)
            outcome = make_runner(root, adapter, fingerprint="sha256:" + "e" * 64).run(CONDITION)
            self.assertEqual(RunOutcomeStatus.ATTEMPT_FAILED, outcome.status)
            self.assertNotIn("generate_native", [event[0] for event in adapter.events])

    def test_completed_v2_run_is_immutable_and_resume_advances(self) -> None:
        conditions = (CONDITION, dataclasses.replace(CONDITION, replicate=2))
        adapter = FakeNativeAdapter()
        with tempfile.TemporaryDirectory() as temporary:
            runner = make_runner(Path(temporary), adapter)
            first = runner.run_batch(conditions, max_runs=1)
            assert first[0].path is not None
            receipt = (first[0].path / "receipt.json").read_bytes()

            second = runner.run_batch(conditions, resume=True, max_runs=1)

            self.assertEqual(RunOutcomeStatus.SKIPPED, second[0].status)
            self.assertEqual(RunOutcomeStatus.COMPLETED, second[1].status)
            self.assertEqual(receipt, (first[0].path / "receipt.json").read_bytes())
            self.assertEqual(2, sum(event[0] == "generate_native" for event in adapter.events))


if __name__ == "__main__":
    unittest.main()
