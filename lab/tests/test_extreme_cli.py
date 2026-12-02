from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path


class ExtremeCliTests(unittest.TestCase):
    def invoke(self, arguments: list[str]) -> tuple[int, str, str]:
        from voices_lab.extreme.cli import main

        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(arguments)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_validate_and_filtered_dry_run(self) -> None:
        code, output, error = self.invoke(["validate-spec"])
        self.assertEqual(0, code, error)
        self.assertEqual(144, json.loads(output)["condition_count"])

        code, output, error = self.invoke(
            [
                "dry-run",
                "--sentence-id",
                "X01",
                "--prompt-mode",
                "direct_compute",
                "--replicate",
                "2",
                "--json",
            ]
        )
        self.assertEqual(0, code, error)
        payload = json.loads(output)
        self.assertEqual(1, payload["condition_count"])
        self.assertEqual("X01", payload["conditions"][0]["condition"]["sentence_id"])
        self.assertEqual("direct_compute", payload["conditions"][0]["condition"]["prompt_mode"])
        self.assertEqual(2, payload["conditions"][0]["condition"]["replicate"])

    def test_empty_filters_and_missing_contract_fail_nonzero(self) -> None:
        code, _output, error = self.invoke(["dry-run", "--sentence-id", "X99"])
        self.assertEqual(2, code)
        self.assertIn("selected no conditions", error)

        code, _output, error = self.invoke(["validate-spec", "--experiment", "/missing/extreme.json"])
        self.assertEqual(2, code)
        self.assertIn("invalid or missing", error)

    def test_generate_gold_is_complete_and_byte_stable(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            code, first_output, error = self.invoke(["generate-gold", "--output-dir", str(output)])
            self.assertEqual(0, code, error)
            first = {path.name: path.read_bytes() for path in output.iterdir()}
            code, second_output, error = self.invoke(["generate-gold", "--output-dir", str(output)])
            self.assertEqual(0, code, error)
            second = {path.name: path.read_bytes() for path in output.iterdir()}

            self.assertEqual(first, second)
            self.assertEqual(first_output, second_output)
            self.assertEqual(13, len(first))
            self.assertIn("SHA256SUMS", first)
            for number in range(1, 13):
                name = f"X{number:02d}_expected.txt"
                self.assertIn(name, first)
                self.assertEqual(33, len(first[name].decode("ascii").splitlines()))


if __name__ == "__main__":
    unittest.main()
