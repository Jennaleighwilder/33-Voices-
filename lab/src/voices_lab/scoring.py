from __future__ import annotations

import json
import re
from collections import Counter, defaultdict

from .types import ParsedLine, ParsedResponse, Score


LINE_RE = re.compile(r"^VOICE_(0[1-9]|[12][0-9]|3[0-3]):: (.*)$")
EXPECTED_LABELS = tuple(range(1, 34))
JSON_LABELS = (16, 28, 30)
SCORE_SCHEMA = "voices-lab.score.v2"


def parse_response(raw: bytes) -> ParsedResponse:
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return ParsedResponse(
            utf8_valid=False,
            lines=(),
            terminal_lf_ignored=False,
            decode_error="invalid UTF-8",
        )

    if text == "":
        segments: list[str] = []
        terminal_lf_ignored = False
    else:
        segments = text.split("\n")
        terminal_lf_ignored = bool(segments and segments[-1] == "" and raw.endswith(b"\n"))
        if terminal_lf_ignored:
            segments.pop()

    parsed: list[ParsedLine] = []
    for position, segment in enumerate(segments, 1):
        match = LINE_RE.fullmatch(segment)
        parsed.append(
            ParsedLine(
                position=position,
                raw=segment,
                recognized=match is not None,
                empty=segment == "",
                label=int(match.group(1)) if match else None,
                payload=match.group(2) if match else None,
            )
        )
    return ParsedResponse(
        utf8_valid=True,
        lines=tuple(parsed),
        terminal_lf_ignored=terminal_lf_ignored,
        decode_error=None,
    )


def _expected_payloads(expected: tuple[str, ...]) -> dict[int, str]:
    if len(expected) != 33:
        raise ValueError("expected output must contain exactly 33 lines")
    payloads: dict[int, str] = {}
    for wanted_label, line in zip(EXPECTED_LABELS, expected, strict=True):
        match = LINE_RE.fullmatch(line)
        if match is None or int(match.group(1)) != wanted_label:
            raise ValueError("expected output labels must be VOICE_01 through VOICE_33 in order")
        payloads[wanted_label] = match.group(2)
    return payloads


def _stop_compliance(raw: bytes, final_line: bytes) -> bool:
    return (
        raw == final_line
        or raw.endswith(b"\n" + final_line)
        or raw == final_line + b"\n"
        or raw.endswith(b"\n" + final_line + b"\n")
    )


def score_response(raw: bytes, expected: tuple[str, ...]) -> Score:
    expected_payloads = _expected_payloads(expected)
    expected_bytes = "\n".join(expected).encode("utf-8")
    parsed = parse_response(raw)
    if not parsed.utf8_valid:
        return Score(
            utf8_valid=False,
            exact_response=raw == expected_bytes,
            line_count=0,
            recognized_line_count=0,
            label_recall_count=0,
            label_recall_rate=0.0,
            exact_payload_count=0,
            exact_payload_rate=0.0,
            structural_compliance=False,
            stop_compliance=False,
            extra_nonempty_lines=0,
            malformed_line_count=0,
            internal_blank_lines=0,
            missing_labels=EXPECTED_LABELS,
            duplicate_labels=(),
            out_of_order=False,
            first_label=None,
            last_label=None,
            exact_labels=(),
            json_valid_labels=(),
            json_invalid_labels=(),
        )

    recognized = [line for line in parsed.lines if line.recognized]
    labels = [line.label for line in recognized if line.label is not None]
    occurrences: dict[int, list[ParsedLine]] = defaultdict(list)
    for line in recognized:
        assert line.label is not None
        occurrences[line.label].append(line)

    counts = Counter(labels)
    unique_labels = set(labels)
    missing_labels = tuple(label for label in EXPECTED_LABELS if label not in unique_labels)
    duplicate_labels = tuple(label for label in EXPECTED_LABELS if counts[label] > 1)
    exact_labels = tuple(
        label
        for label in EXPECTED_LABELS
        if counts[label] == 1 and occurrences[label][0].payload == expected_payloads[label]
    )

    json_valid: list[int] = []
    json_invalid: list[int] = []
    for label in JSON_LABELS:
        if counts[label] != 1:
            continue
        payload = occurrences[label][0].payload
        try:
            value = json.loads(payload) if payload is not None else None
        except (json.JSONDecodeError, TypeError):
            json_invalid.append(label)
        else:
            (json_valid if isinstance(value, dict) else json_invalid).append(label)

    internal_blank_lines = sum(line.empty for line in parsed.lines)
    malformed_line_count = sum(not line.recognized for line in parsed.lines)
    unrecognized_nonempty = sum(not line.recognized and not line.empty for line in parsed.lines)
    extra_nonempty_lines = unrecognized_nonempty + sum(
        line.recognized and line.position > 33 for line in parsed.lines
    )
    ordered_labels = labels == list(EXPECTED_LABELS)
    structural_compliance = (
        len(parsed.lines) == 33
        and len(recognized) == 33
        and ordered_labels
        and internal_blank_lines == 0
    )
    label_recall_count = len(unique_labels)
    exact_payload_count = len(exact_labels)

    return Score(
        utf8_valid=True,
        exact_response=raw == expected_bytes,
        line_count=len(parsed.lines),
        recognized_line_count=len(recognized),
        label_recall_count=label_recall_count,
        label_recall_rate=label_recall_count / 33,
        exact_payload_count=exact_payload_count,
        exact_payload_rate=exact_payload_count / 33,
        structural_compliance=structural_compliance,
        stop_compliance=_stop_compliance(raw, expected[-1].encode("utf-8")),
        extra_nonempty_lines=extra_nonempty_lines,
        malformed_line_count=malformed_line_count,
        internal_blank_lines=internal_blank_lines,
        missing_labels=missing_labels,
        duplicate_labels=duplicate_labels,
        out_of_order=labels != sorted(labels),
        first_label=labels[0] if labels else None,
        last_label=labels[-1] if labels else None,
        exact_labels=exact_labels,
        json_valid_labels=tuple(json_valid),
        json_invalid_labels=tuple(json_invalid),
    )
