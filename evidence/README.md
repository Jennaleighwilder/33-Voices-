# 33 Voices Stress Test — Evidence Package

Observed: 2026-11-30 (America/New_York)

This directory preserves the raw prompt, chat-control outputs, cross-modal exhibits, per-file custody receipts, and a behavioral findings report. It records observable outputs only.

## Contents

- `33_voices_prompt.txt` — exact raw prompt used for the control runs.
- `33_voices_behavioral_report.md` — scored chat control arm, small-model control, exhibit observations, and music results.
- `lyrics_receipt.md` — Suno and Udio lyric records.
- `baselines/` — normalized line transcripts and exact expected lines; terminal LF is normalized in these comparison files.
- `matched_base_instruct/` — byte-exact raw outputs and the machine-generated capture record for the Q8 base/instruct panel.
- `receipts/capability-threshold-sweep.receipt.json` — model identities, deterministic run settings, and scored sub-3B results.
- `receipts/matched-base-instruct-identities.receipt.json` — registry digests, upstream base-weight hashes, templates, and matched-pair scores.
- `seedance-2.5-33-voices.mp4` — user-identified Seedance 2.5 video; source file was locally named `runway-33-voices.mp4`.
- `runway-33-voices.jpg` — Runway still exhibit.
- `grok-mirror-protocol.jpg` — Grok image exhibit.
- `midjourney-33-voices-batch-failure.jpg` — reproduced Midjourney failure exhibit.
- `receipts/` — one JSON custody receipt per cross-modal file.
- `SHA256SUMS` — hashes for the prompt, raw baseline outputs, and four exhibits.

## Status

- [VERIFIED] Four cross-modal files are present and hashed.
- [VERIFIED] The small open model was tested by exact model identity and digest.
- [VERIFIED] A four-model sub-3B sweep brackets full compliance within the SmolLM2 family above 360M and at or below 1.7B for this prompt; Llama 3.2 1B also returned 33/33 exact.
- [VERIFIED] The matched Q8 SmolLM2 panel compares base and instruction-tuned deployments at 135M, 360M, and 1.7B using the identical prompt and decoding settings.
- [PARTIAL] The five requested legacy chat-model labels were not exposed by the current product interfaces. The report preserves each identity limitation and the nearest observable comparison; it does not relabel those comparisons as the requested models.
- [PARTIAL] Suno exposes displayed lyric text; Udio exposes an empty lyric field and no lyric text. The missing dependency for an audio-derived Udio transcript is an accessible lyric record or an authorized unencrypted audio export.
