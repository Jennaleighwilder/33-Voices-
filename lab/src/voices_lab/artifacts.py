from __future__ import annotations

import dataclasses
import enum
import hashlib
import json
import os
import re
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeAlias

from .sealing import assert_portable, canonical_json
from .types import RunCondition

if TYPE_CHECKING:
    from .evolution2.types import RunConditionV2
else:
    RunConditionV2 = RunCondition

RunConditionLike: TypeAlias = RunCondition | RunConditionV2


RECEIPT_SCHEMA = "voices-lab.run-receipt.v1"
RECORD_FILES = (
    "condition.json",
    "model.json",
    "prompt.txt",
    "request.json",
    "response.txt",
    "runtime.json",
    "score.json",
)


class ArtifactError(RuntimeError):
    pass


class ArtifactIntegrityError(ArtifactError):
    pass


class RunCollisionError(ArtifactError):
    pass


class RunStatus(str, enum.Enum):
    MISSING = "missing"
    COMPLETE = "complete"


@dataclasses.dataclass(frozen=True, slots=True)
class RunState:
    run_id: str
    status: RunStatus
    path: Path
    receipt_sha256: str | None


@dataclasses.dataclass(frozen=True, slots=True)
class CompletedRunBundle:
    run_id: str
    condition: RunConditionLike
    model: Mapping[str, Any]
    prompt: bytes
    request: Mapping[str, Any]
    response: bytes
    runtime: Mapping[str, Any]
    score: Mapping[str, Any] | Any


def _validate_run_id(run_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}", run_id):
        raise ValueError("run_id must be a safe portable name")
    if run_id in {"attempts", "SHA256SUMS"}:
        raise ValueError("run_id is reserved")
    return run_id


def _record(value: Any, context: str) -> dict[str, Any]:
    if dataclasses.is_dataclass(value):
        result = dataclasses.asdict(value)
    elif isinstance(value, Mapping):
        result = dict(value)
    else:
        raise TypeError(f"{context} must be a dataclass or mapping")
    assert_portable(result, context)
    return result


def _hash(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _receipt(files: Mapping[str, bytes]) -> bytes:
    return canonical_json(
        {
            "schema": RECEIPT_SCHEMA,
            "files": [
                {"path": name, "sha256": _hash(files[name]), "size": len(files[name])}
                for name in sorted(files)
            ],
        }
    )


def _bundle_files(bundle: CompletedRunBundle) -> dict[str, bytes]:
    if _validate_run_id(bundle.run_id) != bundle.run_id:
        raise AssertionError("unreachable")
    if not isinstance(bundle.prompt, bytes) or not isinstance(bundle.response, bytes):
        raise TypeError("prompt and response must be bytes")
    files = {
        "condition.json": canonical_json(_record(bundle.condition, "condition")),
        "model.json": canonical_json(_record(bundle.model, "model")),
        "prompt.txt": bundle.prompt,
        "request.json": canonical_json(_record(bundle.request, "request")),
        "response.txt": bundle.response,
        "runtime.json": canonical_json(_record(bundle.runtime, "runtime")),
        "score.json": canonical_json(_record(bundle.score, "score")),
    }
    files["receipt.json"] = _receipt(files)
    return files


def _write_durable(path: Path, payload: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def _fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class ArtifactStore:
    def __init__(
        self,
        completed_root: Path,
        *,
        attempts_root: Path | None = None,
        after_file_write: Callable[[Path, str], None] | None = None,
    ) -> None:
        self.completed_root = completed_root
        self.attempts_root = attempts_root or completed_root.parent / "attempts"
        self._after_file_write = after_file_write

    def inspect(self, run_id: str) -> RunState:
        _validate_run_id(run_id)
        target = self.completed_root / run_id
        if not target.exists():
            return RunState(run_id, RunStatus.MISSING, target, None)
        if not target.is_dir() or target.is_symlink():
            raise ArtifactIntegrityError(f"completed run {run_id} is not a plain directory")
        receipt_path = target / "receipt.json"
        try:
            receipt_bytes = receipt_path.read_bytes()
            receipt = json.loads(receipt_bytes.decode("utf-8"))
        except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ArtifactIntegrityError(f"completed run {run_id} has an invalid receipt") from exc
        if not isinstance(receipt, dict) or receipt.get("schema") != RECEIPT_SCHEMA:
            raise ArtifactIntegrityError(f"completed run {run_id} has an invalid receipt schema")
        entries = receipt.get("files")
        if not isinstance(entries, list):
            raise ArtifactIntegrityError(f"completed run {run_id} receipt has no files list")
        expected: dict[str, tuple[str, int]] = {}
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != {"path", "sha256", "size"}:
                raise ArtifactIntegrityError(f"completed run {run_id} has a malformed receipt entry")
            name = str(entry["path"])
            if name in expected or name not in RECORD_FILES:
                raise ArtifactIntegrityError(f"completed run {run_id} has an invalid receipt path {name}")
            expected[name] = (str(entry["sha256"]), int(entry["size"]))
        if set(expected) != set(RECORD_FILES):
            raise ArtifactIntegrityError(f"completed run {run_id} receipt does not cover every record")
        actual_names = {path.name for path in target.iterdir() if path.is_file()}
        wanted_names = set(RECORD_FILES) | {"receipt.json"}
        if actual_names != wanted_names:
            raise ArtifactIntegrityError(f"completed run {run_id} contains missing or unexpected files")
        for name, (wanted_hash, wanted_size) in expected.items():
            payload = (target / name).read_bytes()
            if len(payload) != wanted_size or _hash(payload) != wanted_hash:
                raise ArtifactIntegrityError(f"completed run {run_id} failed receipt for {name}")
        return RunState(run_id, RunStatus.COMPLETE, target, _hash(receipt_bytes))

    def write_completed(self, bundle: CompletedRunBundle) -> Path:
        files = _bundle_files(bundle)
        self.completed_root.mkdir(parents=True, exist_ok=True)
        target = self.completed_root / bundle.run_id
        if target.exists():
            self.inspect(bundle.run_id)
            if all((target / name).read_bytes() == payload for name, payload in files.items()):
                return target
            raise RunCollisionError(f"completed run ID collision with different bytes: {bundle.run_id}")

        staging = self.completed_root / f".{bundle.run_id}.{uuid.uuid4().hex}.tmp"
        staging.mkdir(mode=0o700)
        for name in (*RECORD_FILES, "receipt.json"):
            _write_durable(staging / name, files[name])
            if self._after_file_write is not None:
                self._after_file_write(staging, name)
        _fsync_directory(staging)
        try:
            os.rename(staging, target)
        except OSError:
            if target.exists():
                self.inspect(bundle.run_id)
                if all((target / name).read_bytes() == payload for name, payload in files.items()):
                    return target
                raise RunCollisionError(
                    f"completed run ID collision with different bytes: {bundle.run_id}"
                ) from None
            raise
        _fsync_directory(self.completed_root)
        return target

    def write_attempt(
        self,
        run_id: str,
        error: BaseException,
        *,
        retry: int,
        started_at: str,
        ended_at: str,
    ) -> Path:
        _validate_run_id(run_id)
        if retry < 1:
            raise ValueError("retry must be positive")
        error_hash = _hash(str(error).encode("utf-8", errors="replace"))
        record = {
            "schema": "voices-lab.attempt.v1",
            "run_id": run_id,
            "error_class": type(error).__name__,
            "error_sha256": error_hash,
            "retry": retry,
            "started_at": started_at,
            "ended_at": ended_at,
        }
        reason_code = getattr(error, "safe_reason_code", None)
        detail_sha256 = getattr(error, "detail_sha256", None)
        http_status = getattr(error, "http_status", None)
        endpoint = getattr(error, "endpoint", None)
        if any(value is not None for value in (reason_code, detail_sha256, http_status, endpoint)):
            if (
                not isinstance(reason_code, str)
                or re.fullmatch(r"[a-z][a-z0-9_]*", reason_code) is None
                or not isinstance(detail_sha256, str)
                or re.fullmatch(r"[0-9a-f]{64}", detail_sha256) is None
                or not isinstance(http_status, int)
                or not 400 <= http_status <= 599
                or not isinstance(endpoint, str)
                or re.fullmatch(r"/api/[a-z0-9_-]+", endpoint) is None
            ):
                raise ValueError("attempt classification metadata is incomplete or unsafe")
            record.update(
                schema="voices-lab.attempt.v2",
                reason_code=reason_code,
                detail_sha256=detail_sha256,
                http_status=http_status,
                endpoint=endpoint,
            )
        payload = canonical_json(record)
        directory = self.attempts_root / run_id
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / f"{retry:03d}-{error_hash[:12]}.json"
        if destination.exists():
            if destination.read_bytes() == payload:
                return destination
            raise RunCollisionError(f"attempt record collision for {run_id} retry {retry}")
        temporary = directory / f".{destination.name}.{uuid.uuid4().hex}.tmp"
        _write_durable(temporary, payload)
        os.rename(temporary, destination)
        _fsync_directory(directory)
        return destination
