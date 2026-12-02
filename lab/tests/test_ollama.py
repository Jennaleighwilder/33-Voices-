from __future__ import annotations

import contextlib
import http.server
import json
import socket
import threading
import unittest

from voices_lab.ollama import (
    IdentityMismatch,
    OllamaClient,
    OllamaProtocolError,
    OllamaTransportError,
)
from voices_lab.types import DecodingSpec


MODEL = "voices-lab/e1-smollm2-135m-base-q8_0"
DIGEST = "a" * 64
SETTINGS = DecodingSpec(temperature=0, seed=33, num_predict=2048, num_ctx=8192, stream=False, stop=())


class ApiState:
    def __init__(self):
        self.responses = {
            "/api/version": (200, {"version": "0.40.19"}),
            "/api/tags": (
                200,
                {"models": [{"name": MODEL + ":latest", "digest": "sha256:" + DIGEST}]},
            ),
            "/api/show": (200, {"details": {"quantization_level": "Q8_0"}}),
            "/api/generate": (
                200,
                {
                    "model": MODEL,
                    "response": "VOICE_01:: exact\nVOICE_33:: done",
                    "done": True,
                    "done_reason": "stop",
                    "total_duration": 1000,
                    "load_duration": 100,
                    "prompt_eval_count": 50,
                    "prompt_eval_duration": 200,
                    "eval_count": 12,
                    "eval_duration": 700,
                },
            ),
        }
        self.requests = []


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "voices-lab-test"

    def log_message(self, _format, *_args):
        pass

    def do_GET(self):
        self._respond(None)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        payload = json.loads(raw) if raw else None
        self._respond(payload)

    def _respond(self, payload):
        state = self.server.state
        state.requests.append((self.command, self.path, payload, dict(self.headers)))
        status, body = state.responses[self.path]
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if isinstance(body, bytes):
            self.wfile.write(body)
        else:
            self.wfile.write(json.dumps(body).encode("utf-8"))


@contextlib.contextmanager
def fake_server(state):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.state = state
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class OllamaClientTests(unittest.TestCase):
    def test_version_inventory_show_and_generate_use_exact_contract(self):
        state = ApiState()
        ticks = iter((1_000_000, 1_900_000))
        with fake_server(state) as base_url:
            client = OllamaClient(base_url, timeout=1, monotonic_ns=lambda: next(ticks))
            self.assertEqual("0.40.19", client.version())
            inventory = client.inventory(expected={MODEL: DIGEST})
            shown = client.show(MODEL)
            result = client.generate(MODEL, b"prompt \xe2\x9c\x93", SETTINGS)

        self.assertEqual(MODEL, inventory.models[0].name)
        self.assertEqual(DIGEST, inventory.models[0].digest)
        self.assertEqual("Q8_0", shown["details"]["quantization_level"])
        self.assertEqual(b"VOICE_01:: exact\nVOICE_33:: done", result.response_bytes)
        self.assertEqual(900_000, result.transport_duration_ns)
        self.assertEqual(1000, result.total_duration)
        self.assertEqual(100, result.load_duration)
        self.assertEqual(50, result.prompt_eval_count)
        self.assertEqual(200, result.prompt_eval_duration)
        self.assertEqual(12, result.eval_count)
        self.assertEqual(700, result.eval_duration)
        self.assertEqual("stop", result.done_reason)
        self.assertEqual(state.responses["/api/generate"][1], result.runtime_json)

        generate_request = next(item for item in state.requests if item[1] == "/api/generate")
        self.assertEqual(
            {
                "model": MODEL,
                "prompt": "prompt ✓",
                "raw": True,
                "stream": False,
                "options": {
                    "temperature": 0,
                    "seed": 33,
                    "num_predict": 2048,
                    "num_ctx": 8192,
                },
            },
            generate_request[2],
        )

    def test_inventory_rejects_runtime_identity_mismatch(self):
        state = ApiState()
        with fake_server(state) as base_url:
            client = OllamaClient(base_url, timeout=1)
            with self.assertRaisesRegex(IdentityMismatch, MODEL):
                client.inventory(expected={MODEL: "b" * 64})

    def test_http_error_is_a_transport_error_without_response_body_leak(self):
        state = ApiState()
        state.responses["/api/version"] = (500, b'{"secret":"do-not-leak"}')
        with fake_server(state) as base_url:
            client = OllamaClient(base_url, timeout=1)
            with self.assertRaises(OllamaTransportError) as captured:
                client.version()

        self.assertNotIn("do-not-leak", str(captured.exception))

    def test_repeat_guard_http_error_exposes_only_safe_classification_metadata(self):
        state = ApiState()
        state.responses["/api/version"] = (
            500,
            {"error": "prediction aborted, token repeat limit reached"},
        )
        with fake_server(state) as base_url:
            with self.assertRaises(OllamaTransportError) as captured:
                OllamaClient(base_url, timeout=1).version()

        error = captured.exception
        self.assertEqual("prediction_aborted_token_repeat_limit", error.safe_reason_code)
        self.assertRegex(error.detail_sha256, r"^[0-9a-f]{64}$")
        self.assertEqual(500, error.http_status)
        self.assertEqual("/api/version", error.endpoint)
        self.assertNotIn("token repeat", str(error))

    def test_malformed_json_and_missing_response_are_protocol_errors(self):
        state = ApiState()
        state.responses["/api/version"] = (200, b"not-json")
        with fake_server(state) as base_url:
            with self.assertRaisesRegex(OllamaProtocolError, "JSON"):
                OllamaClient(base_url, timeout=1).version()

        state = ApiState()
        state.responses["/api/generate"] = (200, {"model": MODEL, "done": True})
        with fake_server(state) as base_url:
            with self.assertRaisesRegex(OllamaProtocolError, "response"):
                OllamaClient(base_url, timeout=1).generate(MODEL, b"prompt", SETTINGS)

        state = ApiState()
        state.responses["/api/generate"] = (
            200,
            {"model": MODEL, "response": "partial", "done": False},
        )
        with fake_server(state) as base_url:
            with self.assertRaisesRegex(OllamaProtocolError, "done"):
                OllamaClient(base_url, timeout=1).generate(MODEL, b"prompt", SETTINGS)

    def test_timeout_and_disconnect_are_transport_errors(self):
        def timeout(*_args, **_kwargs):
            raise TimeoutError("timed out")

        with self.assertRaises(OllamaTransportError):
            OllamaClient("http://127.0.0.1:1", opener=timeout).version()

        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        host, port = listener.getsockname()

        def disconnect():
            connection, _address = listener.accept()
            connection.close()
            listener.close()

        thread = threading.Thread(target=disconnect, daemon=True)
        thread.start()
        try:
            with self.assertRaises(OllamaTransportError):
                OllamaClient(f"http://{host}:{port}", timeout=1).version()
        finally:
            thread.join(timeout=2)

    def test_generate_rejects_invalid_utf8_and_nonfrozen_stream_controls(self):
        client = OllamaClient("http://127.0.0.1:1")
        with self.assertRaises(UnicodeDecodeError):
            client.generate(MODEL, b"\xff", SETTINGS)
        with self.assertRaisesRegex(ValueError, "stream"):
            client.generate(
                MODEL,
                b"prompt",
                DecodingSpec(0, 33, 2048, 8192, True, ()),
            )
        with self.assertRaisesRegex(ValueError, "stop"):
            client.generate(
                MODEL,
                b"prompt",
                DecodingSpec(0, 33, 2048, 8192, False, ("END",)),
            )


if __name__ == "__main__":
    unittest.main()
