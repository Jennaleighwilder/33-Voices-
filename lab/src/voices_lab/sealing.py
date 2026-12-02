from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any


MANIFEST_NAME = "SHA256SUMS"
FORBIDDEN_KEYS = frozenset(
    {
        "access_token",
        "api_key",
        "api_token",
        "auth_token",
        "credential",
        "credentials",
        "host",
        "hostname",
        "ip_address",
        "password",
        "passphrase",
        "private_key",
        "raw_tool_arguments",
        "secret",
        "serial_number",
        "ssh_arguments",
        "ssh_command",
        "ssh_host",
        "ssh_private_key",
        "token",
        "tool_arguments",
    }
)
PRIVATE_KEY_MARKERS = ("-----BEGIN PRIVATE KEY-----", "-----BEGIN OPENSSH PRIVATE KEY-----")


class ForbiddenPortableField(ValueError):
    pass


@dataclasses.dataclass(frozen=True, slots=True)
class ManifestEntry:
    path: str
    sha256: str


@dataclasses.dataclass(frozen=True, slots=True)
class Manifest:
    entries: tuple[ManifestEntry, ...]


@dataclasses.dataclass(frozen=True, slots=True)
class VerificationResult:
    valid: bool
    missing: tuple[str, ...]
    changed: tuple[str, ...]
    unexpected: tuple[str, ...]
    errors: tuple[str, ...]


def canonical_json(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _normalized_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_")


def assert_portable(value: Any, location: str = "$") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = _normalized_key(str(key))
            if normalized in FORBIDDEN_KEYS:
                raise ForbiddenPortableField(f"forbidden portable field at {location}.{key}")
            assert_portable(item, f"{location}.{key}")
        return
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            assert_portable(item, f"{location}[{index}]")
        return
    if isinstance(value, str) and any(marker in value for marker in PRIVATE_KEY_MARKERS):
        raise ForbiddenPortableField(f"private key material at {location}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _relative_files(root: Path) -> tuple[tuple[str, Path], ...]:
    files: list[tuple[str, Path]] = []
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"symbolic links are not portable evidence: {path}")
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if relative == MANIFEST_NAME:
            continue
        files.append((relative, path))
    return tuple(sorted(files, key=lambda item: item[0]))


def _validate_json_portability(path: Path) -> None:
    if path.suffix.lower() not in {".json", ".jsonl"}:
        return
    if path.suffix.lower() == ".jsonl":
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines, 1):
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSONL at {path}:{index}") from exc
            assert_portable(value, f"{path.name}:{index}")
        return
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSON evidence file: {path}") from exc
    assert_portable(value, path.name)


def _write_atomic(path: Path, payload: bytes) -> None:
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_descriptor = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_descriptor)
        finally:
            os.close(directory_descriptor)
    finally:
        if temporary.exists():
            temporary.unlink()


def seal_directory(path: Path) -> Manifest:
    root = path.resolve()
    if not root.is_dir():
        raise ValueError(f"seal root is not a directory: {path}")
    files = _relative_files(root)
    for _relative, file_path in files:
        _validate_json_portability(file_path)
    entries = tuple(ManifestEntry(relative, _sha256(file_path)) for relative, file_path in files)
    payload = "".join(f"{entry.sha256}  {entry.path}\n" for entry in entries).encode("ascii")
    _write_atomic(root / MANIFEST_NAME, payload)
    return Manifest(entries=entries)


def _parse_manifest(path: Path) -> tuple[ManifestEntry, ...]:
    try:
        lines = path.read_text(encoding="ascii").splitlines()
    except (FileNotFoundError, UnicodeDecodeError) as exc:
        raise ValueError("manifest is missing or is not ASCII") from exc
    entries: list[ManifestEntry] = []
    for index, line in enumerate(lines, 1):
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if match is None:
            raise ValueError(f"malformed manifest line {index}")
        relative = match.group(2)
        posix = PurePosixPath(relative)
        if posix.is_absolute() or ".." in posix.parts or relative == MANIFEST_NAME or "\\" in relative:
            raise ValueError(f"unsafe manifest path on line {index}")
        entries.append(ManifestEntry(relative, match.group(1)))
    paths = [entry.path for entry in entries]
    if paths != sorted(paths) or len(paths) != len(set(paths)):
        raise ValueError("manifest paths must be unique and lexicographically sorted")
    return tuple(entries)


def verify_manifest(path: Path) -> VerificationResult:
    root = path.resolve()
    errors: list[str] = []
    try:
        entries = _parse_manifest(root / MANIFEST_NAME)
    except ValueError as exc:
        return VerificationResult(False, (), (), (), (str(exc),))

    expected = {entry.path: entry.sha256 for entry in entries}
    try:
        actual_files = dict(_relative_files(root))
    except ValueError as exc:
        return VerificationResult(False, (), (), (), (str(exc),))
    actual_names = set(actual_files)
    expected_names = set(expected)
    missing = tuple(sorted(expected_names - actual_names))
    unexpected = tuple(sorted(actual_names - expected_names))
    changed = tuple(
        name
        for name in sorted(expected_names & actual_names)
        if _sha256(actual_files[name]) != expected[name]
    )
    for name in sorted(expected_names & actual_names):
        try:
            _validate_json_portability(actual_files[name])
        except (ForbiddenPortableField, ValueError) as exc:
            errors.append(f"{name}: {exc}")
    return VerificationResult(
        valid=not missing and not changed and not unexpected and not errors,
        missing=missing,
        changed=changed,
        unexpected=unexpected,
        errors=tuple(errors),
    )


def verify_nested_manifests(
    path: Path,
    nested_paths: tuple[str, ...],
) -> VerificationResult:
    root = path.resolve()
    missing: list[str] = []
    changed: list[str] = []
    unexpected: list[str] = []
    errors: list[str] = []
    for relative in nested_paths:
        nested = root / relative
        result = verify_manifest(nested)
        prefix = PurePosixPath(relative).as_posix().rstrip("/")
        missing.extend(f"{prefix}/{item}" for item in result.missing)
        changed.extend(f"{prefix}/{item}" for item in result.changed)
        unexpected.extend(f"{prefix}/{item}" for item in result.unexpected)
        errors.extend(f"{prefix}: {item}" for item in result.errors)
    return VerificationResult(
        valid=not missing and not changed and not unexpected and not errors,
        missing=tuple(missing),
        changed=tuple(changed),
        unexpected=tuple(unexpected),
        errors=tuple(errors),
    )
