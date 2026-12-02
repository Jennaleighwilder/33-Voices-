from __future__ import annotations

import dataclasses
import unittest

from lab.tests.test_ollama import ApiState, fake_server
from voices_lab.ollama import IdentityMismatch, OllamaClient, OllamaProtocolError
from voices_lab.types import DecodingSpec


MODEL = "voices-lab/e2-llama-3.2-1b-instruct-q8_0"
SETTINGS = DecodingSpec(0, 33, 2048, 16384, False, ())


class EvolutionTwoOllamaTests(unittest.TestCase):
    def state(self) -> ApiState:
        state = ApiState()
        state.responses["/api/generate"] = (
            200,
            {
                "model": MODEL,
                "response": "VOICE_01:: exact\nVOICE_33:: done",
                "done": True,
                "done_reason": "stop",
                "prompt_eval_count": 40,
                "eval_count": 20,
            },
        )
        return state

    def test_generate_native_sends_raw_false_without_tools_and_fixed_controls(self) -> None:
        state = self.state()
        ticks = iter((10, 25))
        with fake_server(state) as base_url:
            result = OllamaClient(base_url, timeout=1, monotonic_ns=lambda: next(ticks)).generate_native(
                MODEL,
                b"task \xe2\x9c\x93",
                SETTINGS,
            )

        request = next(item[2] for item in state.requests if item[1] == "/api/generate")
        self.assertEqual(
            {
                "model": MODEL,
                "prompt": "task ✓",
                "raw": False,
                "stream": False,
                "options": {"temperature": 0, "seed": 33, "num_predict": 2048, "num_ctx": 16384},
            },
            request,
        )
        self.assertNotIn("tools", request)
        self.assertEqual(b"VOICE_01:: exact\nVOICE_33:: done", result.response_bytes)
        self.assertEqual(15, result.transport_duration_ns)

    def test_generate_native_requires_done_and_matching_model(self) -> None:
        state = self.state()
        state.responses["/api/generate"][1]["done"] = False
        with fake_server(state) as base_url:
            with self.assertRaisesRegex(OllamaProtocolError, "done"):
                OllamaClient(base_url, timeout=1).generate_native(MODEL, b"task", SETTINGS)

        state = self.state()
        state.responses["/api/generate"][1]["model"] = "different/model"
        with fake_server(state) as base_url:
            with self.assertRaises(IdentityMismatch):
                OllamaClient(base_url, timeout=1).generate_native(MODEL, b"task", SETTINGS)

    def test_generate_native_rejects_invalid_task_bytes_and_mutable_controls(self) -> None:
        client = OllamaClient("http://127.0.0.1:1")
        with self.assertRaises(UnicodeDecodeError):
            client.generate_native(MODEL, b"\xff", SETTINGS)
        with self.assertRaisesRegex(ValueError, "stream"):
            client.generate_native(MODEL, b"task", dataclasses.replace(SETTINGS, stream=True))
        with self.assertRaisesRegex(ValueError, "stop"):
            client.generate_native(MODEL, b"task", dataclasses.replace(SETTINGS, stop=("END",)))


if __name__ == "__main__":
    unittest.main()
