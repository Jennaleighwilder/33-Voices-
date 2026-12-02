from __future__ import annotations

import dataclasses
import hashlib
import re

from voices_lab.scoring import score_response


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
PROMPT_MODES = frozenset(("copy_control", "direct_compute", "label_scaffold", "one_shot_transfer"))


def score_response_v2(
    raw: bytes,
    expected: tuple[str, ...],
    *,
    sentence_id: str,
    rule_catalog_sha256: str,
    prompt_mode: str,
) -> dict[str, object]:
    if not sentence_id:
        raise ValueError("sentence_id must be a nonempty string")
    if SHA256_RE.fullmatch(rule_catalog_sha256) is None:
        raise ValueError("rule_catalog_sha256 must be 64 lowercase hexadecimal characters")
    if prompt_mode not in PROMPT_MODES:
        raise ValueError(f"unsupported prompt_mode: {prompt_mode}")

    result: dict[str, object] = dataclasses.asdict(score_response(raw, expected))
    result.update(
        {
            "sentence_id": sentence_id,
            "rule_catalog_sha256": rule_catalog_sha256,
            "prompt_mode": prompt_mode,
            "expected_response_sha256": hashlib.sha256("\n".join(expected).encode("utf-8")).hexdigest(),
        }
    )
    return result
