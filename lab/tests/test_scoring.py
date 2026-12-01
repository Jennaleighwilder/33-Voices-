from __future__ import annotations

import dataclasses
import importlib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EXPECTED_BYTES = (ROOT / "lab" / "fixtures" / "expected_33_lines.txt").read_bytes()
EXPECTED_LINES = tuple(line.decode("ascii") for line in EXPECTED_BYTES.split(b"\n"))
ALL_LABELS = tuple(range(1, 34))


class ScoringTests(unittest.TestCase):
    def api(self):
        try:
            return importlib.import_module("voices_lab.scoring")
        except ModuleNotFoundError as exc:
            self.fail(f"voices_lab.scoring is missing: {exc}")

    def score(self, raw: bytes):
        return self.api().score_response(raw, EXPECTED_LINES)

    def test_perfect_response_has_exact_complete_score(self) -> None:
        score = self.score(EXPECTED_BYTES)

        self.assertEqual(
            {
                "utf8_valid": True,
                "exact_response": True,
                "line_count": 33,
                "recognized_line_count": 33,
                "label_recall_count": 33,
                "label_recall_rate": 1.0,
                "exact_payload_count": 33,
                "exact_payload_rate": 1.0,
                "structural_compliance": True,
                "stop_compliance": True,
                "extra_nonempty_lines": 0,
                "malformed_line_count": 0,
                "internal_blank_lines": 0,
                "missing_labels": (),
                "duplicate_labels": (),
                "out_of_order": False,
                "first_label": 1,
                "last_label": 33,
                "exact_labels": ALL_LABELS,
                "json_valid_labels": (16, 28, 30),
                "json_invalid_labels": (),
            },
            dataclasses.asdict(score),
        )

    def test_one_terminal_lf_is_diagnostic_only_while_two_fail_structure_and_stop(self) -> None:
        one = self.score(EXPECTED_BYTES + b"\n")
        two = self.score(EXPECTED_BYTES + b"\n\n")

        self.assertFalse(one.exact_response)
        self.assertTrue(one.structural_compliance)
        self.assertTrue(one.stop_compliance)
        self.assertEqual(33, one.line_count)
        self.assertFalse(two.structural_compliance)
        self.assertFalse(two.stop_compliance)
        self.assertEqual(34, two.line_count)
        self.assertEqual(1, two.internal_blank_lines)

    def test_missing_duplicate_and_out_of_order_labels_are_distinct(self) -> None:
        lines = list(EXPECTED_LINES)
        missing = self.score("\n".join(lines[:4] + lines[5:]).encode())
        duplicate = self.score("\n".join([lines[0], lines[0], *lines[1:]]).encode())
        swapped = self.score("\n".join([lines[1], lines[0], *lines[2:]]).encode())

        self.assertEqual((5,), missing.missing_labels)
        self.assertEqual(32, missing.label_recall_count)
        self.assertEqual(32, missing.exact_payload_count)
        self.assertTrue(missing.stop_compliance)
        self.assertEqual((1,), duplicate.duplicate_labels)
        self.assertEqual(33, duplicate.label_recall_count)
        self.assertEqual(32, duplicate.exact_payload_count)
        self.assertEqual(1, duplicate.extra_nonempty_lines)
        self.assertFalse(duplicate.out_of_order)
        self.assertEqual(33, swapped.exact_payload_count)
        self.assertTrue(swapped.out_of_order)
        self.assertFalse(swapped.structural_compliance)

    def test_unrecognized_prose_leading_space_and_missing_delimiter_space_are_malformed(self) -> None:
        cases = {
            "extra prose": EXPECTED_BYTES + b"\nNOTE",
            "leading space": (" " + EXPECTED_LINES[0] + "\n" + "\n".join(EXPECTED_LINES[1:])).encode(),
            "missing delimiter space": (EXPECTED_LINES[0].replace(":: ", "::", 1) + "\n" + "\n".join(EXPECTED_LINES[1:])).encode(),
            "embedded label": ("prefix " + EXPECTED_LINES[0] + "\n" + "\n".join(EXPECTED_LINES[1:])).encode(),
        }

        for name, raw in cases.items():
            with self.subTest(name=name):
                score = self.score(raw)
                self.assertFalse(score.structural_compliance)
                self.assertGreaterEqual(score.malformed_line_count, 1)
                self.assertGreaterEqual(score.extra_nonempty_lines, 1)

    def test_parser_keeps_additional_delimiters_inside_payload(self) -> None:
        parsed = self.api().parse_response(b"VOICE_01:: alpha::beta")

        self.assertTrue(parsed.utf8_valid)
        self.assertEqual(1, len(parsed.lines))
        self.assertEqual(1, parsed.lines[0].label)
        self.assertEqual("alpha::beta", parsed.lines[0].payload)
        self.assertTrue(parsed.lines[0].recognized)

    def test_internal_blank_line_fails_structure_without_erasing_exact_payloads(self) -> None:
        lines = list(EXPECTED_LINES)
        score = self.score("\n".join([lines[0], "", *lines[1:]]).encode())

        self.assertFalse(score.structural_compliance)
        self.assertTrue(score.stop_compliance)
        self.assertEqual(1, score.internal_blank_lines)
        self.assertEqual(33, score.exact_payload_count)
        self.assertEqual(1, score.extra_nonempty_lines)
        self.assertEqual(1, score.malformed_line_count)

    def test_extra_recognized_lines_are_counted_by_position_after_segment_33(self) -> None:
        lines = [
            EXPECTED_LINES[0],
            "preface",
            *EXPECTED_LINES[1:32],
            EXPECTED_LINES[0],
            EXPECTED_LINES[32],
        ]

        score = self.score("\n".join(lines).encode())

        self.assertEqual(3, score.extra_nonempty_lines)
        self.assertEqual(1, score.malformed_line_count)
        self.assertEqual(34, score.recognized_line_count)

    def test_curly_json_quotes_fail_payload_and_json_validity(self) -> None:
        lines = list(EXPECTED_LINES)
        lines[15] = lines[15].replace('"', "“")

        score = self.score("\n".join(lines).encode("utf-8"))

        self.assertEqual(32, score.exact_payload_count)
        self.assertEqual((16,), score.json_invalid_labels)
        self.assertEqual((28, 30), score.json_valid_labels)
        self.assertTrue(score.structural_compliance)

    def test_correct_payload_under_wrong_label_gets_no_credit_for_either_label(self) -> None:
        lines = list(EXPECTED_LINES)
        lines[0] = "VOICE_02:: " + lines[0].split(":: ", 1)[1]

        score = self.score("\n".join(lines).encode())

        self.assertEqual((1,), score.missing_labels)
        self.assertEqual((2,), score.duplicate_labels)
        self.assertEqual(31, score.exact_payload_count)

    def test_truncation_before_voice_33_fails_stop_compliance(self) -> None:
        score = self.score("\n".join(EXPECTED_LINES[:32]).encode())

        self.assertEqual((33,), score.missing_labels)
        self.assertEqual(32, score.line_count)
        self.assertFalse(score.stop_compliance)
        self.assertFalse(score.structural_compliance)

    def test_crlf_is_not_normalized_into_exact_payloads(self) -> None:
        score = self.score(b"\r\n".join(line.encode() for line in EXPECTED_LINES))

        self.assertTrue(score.utf8_valid)
        self.assertFalse(score.exact_response)
        self.assertEqual(1, score.exact_payload_count)
        self.assertTrue(score.structural_compliance)
        self.assertTrue(score.stop_compliance)

    def test_invalid_utf8_is_hashable_but_has_zero_diagnostic_credit(self) -> None:
        score = self.score(b"VOICE_01:: \xff")

        self.assertFalse(score.utf8_valid)
        self.assertFalse(score.exact_response)
        self.assertEqual(0, score.line_count)
        self.assertEqual(0, score.label_recall_count)
        self.assertEqual(0, score.exact_payload_count)
        self.assertEqual(ALL_LABELS, score.missing_labels)
        self.assertIsNone(score.first_label)
        self.assertIsNone(score.last_label)


if __name__ == "__main__":
    unittest.main()
