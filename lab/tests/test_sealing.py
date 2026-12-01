from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from voices_lab.sealing import (
    ForbiddenPortableField,
    canonical_json,
    seal_directory,
    verify_manifest,
)


class SealingTests(unittest.TestCase):
    def test_canonical_json_is_compact_sorted_utf8_and_terminal_lf(self):
        self.assertEqual(
            b'{"a":"\\u2713","b":2,"nested":{"x":1}}\n',
            canonical_json({"b": 2, "nested": {"x": 1}, "a": "✓"}),
        )

    def test_seal_uses_sorted_relative_posix_paths_and_excludes_itself(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "z.txt").write_bytes(b"z")
            (root / "nested").mkdir()
            (root / "nested" / "a.txt").write_bytes(b"a")
            (root / "SHA256SUMS").write_text("stale self entry", encoding="utf-8")

            manifest = seal_directory(root)
            text = (root / "SHA256SUMS").read_text(encoding="ascii")

            self.assertEqual(("nested/a.txt", "z.txt"), tuple(item.path for item in manifest.entries))
            self.assertEqual(["nested/a.txt", "z.txt"], [line.split("  ", 1)[1] for line in text.splitlines()])
            self.assertNotIn("SHA256SUMS", text)
            self.assertTrue(verify_manifest(root).valid)

    def test_verification_reports_missing_changed_and_unexpected_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "missing.txt").write_bytes(b"missing")
            (root / "changed.txt").write_bytes(b"original")
            seal_directory(root)
            (root / "missing.txt").unlink()
            (root / "changed.txt").write_bytes(b"changed")
            (root / "unexpected.txt").write_bytes(b"unexpected")

            result = verify_manifest(root)

            self.assertFalse(result.valid)
            self.assertEqual(("missing.txt",), result.missing)
            self.assertEqual(("changed.txt",), result.changed)
            self.assertEqual(("unexpected.txt",), result.unexpected)

    def test_sealing_refuses_credentials_private_material_and_raw_host_fields(self):
        forbidden_records = (
            {"api_token": "secret"},
            {"nested": {"ssh_host": "person@10.0.0.1"}},
            {"private_key": "-----BEGIN PRIVATE KEY-----"},
            {"raw_tool_arguments": ["ssh", "person@host"]},
            {"serial_number": "device-id"},
        )
        for index, record in enumerate(forbidden_records):
            with self.subTest(record=record), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / f"record-{index}.json").write_text(json.dumps(record), encoding="utf-8")
                with self.assertRaises(ForbiddenPortableField):
                    seal_directory(root)
                self.assertFalse((root / "SHA256SUMS").exists())

    def test_host_fingerprint_is_allowed_but_private_key_marker_in_value_is_not(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "runtime.json").write_bytes(
                canonical_json({"host_fingerprint": "sha256:" + "a" * 64})
            )
            self.assertEqual(1, len(seal_directory(root).entries))

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "notes.json").write_bytes(
                canonical_json({"notes": "-----BEGIN OPENSSH PRIVATE KEY-----"})
            )
            with self.assertRaises(ForbiddenPortableField):
                seal_directory(root)


if __name__ == "__main__":
    unittest.main()
