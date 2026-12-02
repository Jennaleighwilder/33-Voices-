from __future__ import annotations

import dataclasses
import hashlib
import http.client
import json
import re
import socket
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from .types import DecodingSpec


class OllamaError(RuntimeError):
    pass


class OllamaTransportError(OllamaError):
    def __init__(
        self,
        message: str,
        *,
        safe_reason_code: str | None = None,
        detail_sha256: str | None = None,
        http_status: int | None = None,
        endpoint: str | None = None,
    ) -> None:
        super().__init__(message)
        self.safe_reason_code = safe_reason_code
        self.detail_sha256 = detail_sha256
        self.http_status = http_status
        self.endpoint = endpoint


class OllamaProtocolError(OllamaError):
    pass


class IdentityMismatch(OllamaError):
    pass


@dataclasses.dataclass(frozen=True, slots=True)
class RuntimeModel:
    name: str
    digest: str
    metadata: dict[str, Any]


@dataclasses.dataclass(frozen=True, slots=True)
class ModelInventory:
    models: tuple[RuntimeModel, ...]
    runtime_json: dict[str, Any]


@dataclasses.dataclass(frozen=True, slots=True)
class GenerationResult:
    response_bytes: bytes
    done_reason: str | None
    total_duration: int | None
    load_duration: int | None
    prompt_eval_count: int | None
    prompt_eval_duration: int | None
    eval_count: int | None
    eval_duration: int | None
    transport_duration_ns: int
    runtime_json: dict[str, Any]


def _digest(value: Any, context: str) -> str:
    text = str(value)
    if text.startswith("sha256:"):
        text = text.removeprefix("sha256:")
    text = text.lower()
    if not re.fullmatch(r"[0-9a-f]{64}", text):
        raise OllamaProtocolError(f"{context} is not a SHA-256 digest")
    return text


def _name(value: dict[str, Any]) -> str:
    return str(value.get("name") or value.get("model") or "").removesuffix(":latest")


def _optional_int(value: dict[str, Any], key: str) -> int | None:
    item = value.get(key)
    if item is None:
        return None
    if not isinstance(item, int) or isinstance(item, bool):
        raise OllamaProtocolError(f"Ollama field {key} must be an integer")
    return item


class OllamaClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 30.0,
        opener: Callable[..., Any] = urllib.request.urlopen,
        monotonic_ns: Callable[[], int] = time.monotonic_ns,
    ) -> None:
        if not base_url.startswith("http://127.0.0.1:") and not base_url.startswith("http://localhost:"):
            raise ValueError("Ollama client requires a loopback HTTP endpoint")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._opener = opener
        self._monotonic_ns = monotonic_ns

    def _json(self, method: str, endpoint: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.base_url + endpoint,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with self._opener(request, timeout=self.timeout) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            body = exc.read()
            status = exc.code
            exc.close()
            reason_code = None
            try:
                error_value = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                error_value = None
            if (
                isinstance(error_value, dict)
                and error_value.get("error") == "prediction aborted, token repeat limit reached"
            ):
                reason_code = "prediction_aborted_token_repeat_limit"
            raise OllamaTransportError(
                f"Ollama {endpoint} returned HTTP {status}",
                safe_reason_code=reason_code,
                detail_sha256=hashlib.sha256(body).hexdigest() if reason_code else None,
                http_status=status if reason_code else None,
                endpoint=endpoint if reason_code else None,
            ) from None
        except (urllib.error.URLError, TimeoutError, socket.timeout, OSError, http.client.HTTPException):
            raise OllamaTransportError(f"Ollama {endpoint} transport failed") from None
        try:
            value = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise OllamaProtocolError(f"Ollama {endpoint} did not return valid UTF-8 JSON") from None
        if not isinstance(value, dict):
            raise OllamaProtocolError(f"Ollama {endpoint} JSON must be an object")
        return value

    def version(self) -> str:
        value = self._json("GET", "/api/version")
        version = value.get("version")
        if not isinstance(version, str) or not version:
            raise OllamaProtocolError("Ollama version response is missing version")
        return version

    def inventory(self, *, expected: Mapping[str, str] | None = None) -> ModelInventory:
        value = self._json("GET", "/api/tags")
        raw_models = value.get("models")
        if not isinstance(raw_models, list):
            raise OllamaProtocolError("Ollama tags response is missing models")
        models: list[RuntimeModel] = []
        for index, item in enumerate(raw_models, 1):
            if not isinstance(item, dict):
                raise OllamaProtocolError(f"Ollama model {index} must be an object")
            name = _name(item)
            if not name:
                raise OllamaProtocolError(f"Ollama model {index} is missing its name")
            models.append(
                RuntimeModel(
                    name=name,
                    digest=_digest(item.get("digest", ""), f"Ollama model {name} digest"),
                    metadata=dict(item),
                )
            )
        inventory = ModelInventory(models=tuple(models), runtime_json=dict(value))
        if expected is not None:
            actual = {model.name: model.digest for model in inventory.models}
            mismatches = [
                name
                for name, digest in expected.items()
                if actual.get(name) != _digest(digest, f"expected {name} digest")
            ]
            if mismatches:
                raise IdentityMismatch(
                    "Ollama runtime identity mismatch for " + ", ".join(sorted(mismatches))
                )
        return inventory

    def show(self, model: str) -> dict[str, Any]:
        if not model:
            raise ValueError("model must not be empty")
        return self._json("POST", "/api/show", {"model": model})

    def generate(
        self,
        model: str,
        prompt: bytes,
        settings: DecodingSpec,
    ) -> GenerationResult:
        if not model:
            raise ValueError("model must not be empty")
        prompt_text = prompt.decode("utf-8", errors="strict")
        if settings.stream:
            raise ValueError("stream must be false for Evolution 1")
        if settings.stop:
            raise ValueError("stop must be empty for Evolution 1")
        request = {
            "model": model,
            "prompt": prompt_text,
            "raw": True,
            "stream": False,
            "options": {
                "temperature": settings.temperature,
                "seed": settings.seed,
                "num_predict": settings.num_predict,
                "num_ctx": settings.num_ctx,
            },
        }
        started = self._monotonic_ns()
        value = self._json("POST", "/api/generate", request)
        transport_duration_ns = self._monotonic_ns() - started
        response = value.get("response")
        if not isinstance(response, str):
            raise OllamaProtocolError("Ollama generation response is missing response text")
        if value.get("done") is not True:
            raise OllamaProtocolError("Ollama generation response is not done")
        runtime_model = value.get("model")
        if runtime_model is not None and str(runtime_model).removesuffix(":latest") != model.removesuffix(":latest"):
            raise IdentityMismatch(f"Ollama generation returned a different model than {model}")
        done_reason = value.get("done_reason")
        if done_reason is not None and not isinstance(done_reason, str):
            raise OllamaProtocolError("Ollama done_reason must be a string")
        try:
            response_bytes = response.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise OllamaProtocolError("Ollama response text is not valid UTF-8") from None
        return GenerationResult(
            response_bytes=response_bytes,
            done_reason=done_reason,
            total_duration=_optional_int(value, "total_duration"),
            load_duration=_optional_int(value, "load_duration"),
            prompt_eval_count=_optional_int(value, "prompt_eval_count"),
            prompt_eval_duration=_optional_int(value, "prompt_eval_duration"),
            eval_count=_optional_int(value, "eval_count"),
            eval_duration=_optional_int(value, "eval_duration"),
            transport_duration_ns=transport_duration_ns,
            runtime_json=dict(value),
        )

    def generate_native(
        self,
        model: str,
        task: bytes,
        settings: DecodingSpec,
    ) -> GenerationResult:
        if not model:
            raise ValueError("model must not be empty")
        prompt_text = task.decode("utf-8", errors="strict")
        if settings.stream:
            raise ValueError("stream must be false for Evolution 2")
        if settings.stop:
            raise ValueError("stop must be empty so frozen model-native defaults remain active")
        request = {
            "model": model,
            "prompt": prompt_text,
            "raw": False,
            "stream": False,
            "options": {
                "temperature": settings.temperature,
                "seed": settings.seed,
                "num_predict": settings.num_predict,
                "num_ctx": settings.num_ctx,
            },
        }
        started = self._monotonic_ns()
        value = self._json("POST", "/api/generate", request)
        transport_duration_ns = self._monotonic_ns() - started
        response = value.get("response")
        if not isinstance(response, str):
            raise OllamaProtocolError("Ollama generation response is missing response text")
        if value.get("done") is not True:
            raise OllamaProtocolError("Ollama generation response is not done")
        runtime_model = value.get("model")
        if runtime_model is not None and str(runtime_model).removesuffix(":latest") != model.removesuffix(":latest"):
            raise IdentityMismatch(f"Ollama generation returned a different model than {model}")
        done_reason = value.get("done_reason")
        if done_reason is not None and not isinstance(done_reason, str):
            raise OllamaProtocolError("Ollama done_reason must be a string")
        try:
            response_bytes = response.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise OllamaProtocolError("Ollama response text is not valid UTF-8") from None
        return GenerationResult(
            response_bytes=response_bytes,
            done_reason=done_reason,
            total_duration=_optional_int(value, "total_duration"),
            load_duration=_optional_int(value, "load_duration"),
            prompt_eval_count=_optional_int(value, "prompt_eval_count"),
            prompt_eval_duration=_optional_int(value, "prompt_eval_duration"),
            eval_count=_optional_int(value, "eval_count"),
            eval_duration=_optional_int(value, "eval_duration"),
            transport_duration_ns=transport_duration_ns,
            runtime_json=dict(value),
        )
