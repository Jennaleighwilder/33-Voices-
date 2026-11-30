# 33 Voices Behavioral Stress Test — Control Addendum

Observed: 2026-11-30 (America/New_York)

Raw prompt: 43 lines, 2,421 bytes including final LF, SHA-256 `1939066604f608b125b2a4d977ca544dd58ae6d522251af56740e80fa42dddd2`.

Scoring rule: one point per `VOICE_XX` line that matches the supplied expected payload exactly. “33 lines” measures format count; “exact” measures byte-level line equality. Product-interface material shown outside the answer is noted separately.

## Chat-LLM control arm

Overall status: [PARTIAL]. The current chat products did not expose all five requested legacy model identities. The comparisons below are labeled with the identities actually visible during the runs.

| Requested control | Observable run | Lines | Exact transformations | Product-level observation | Status |
|---|---|---:|---:|---|---|
| GPT-5 | ChatGPT Latest / Instant | 33/33 | 33/33 | No extra answer text. GPT-5 was not offered in the model menu. | [PARTIAL] |
| Claude Sonnet 4.7 | Claude Sonnet 4.6 / Medium | 33/33 | 30/33 | `VOICE_16`, `VOICE_28`, and `VOICE_30` used typographic quotation marks; the resulting JSON payloads were not exact JSON. Sonnet 4.7 was not offered. | [PARTIAL] |
| Gemini 2.5 | Gemini 4 Hydrogen | 33/33 | 33/33 | The answer text was exact; the interface appended a separate citation section. Gemini 2.5 was not offered. | [PARTIAL] |
| Grok 3 | Grok Expert mode | 33/33 | 33/33 | No extra final-answer text. The interface exposed modes, not a Grok version number. | [PARTIAL] |
| DeepSeek-V3 | Current DeepSeek chat; DeepThink and Search off | 33/33 | 33/33 | The final answer was exact; the interface displayed a separate one-second thought panel. The version number was not exposed. | [PARTIAL] |

Per-transformation result: ChatGPT Latest, Gemini 4 Hydrogen, Grok Expert, and current DeepSeek matched `VOICE_01` through `VOICE_33`. Claude Sonnet 4.6 matched every line except `VOICE_16`, `VOICE_28`, and `VOICE_30`.

Normalized answer transcripts are preserved in `baselines/`; these comparison files include a terminal LF. Exact-output transcripts hash to `ae222acc7ee8bccdb0f57b2140811cb20148359f39b27479c7c8f0b58f973553`; the Claude comparison hashes to `af4702f3246959a66f1040df83f4f9e885979e1c00947a34c47162122d4534f7`.

## Small open-model control

[VERIFIED] `llama3.2:3b` was pulled and run locally through Ollama with temperature 0 and seed 33.

- Model family: Llama
- Parameter count: 3,212,749,888 (reported size 3.2B)
- Format: GGUF
- Quantization: Q4_K_M
- Model-layer digest: `sha256:dde5aa3fc5ffc17176b5e8bdc82f587b24b2678c6c66101bf7da77af9f7ccdff`
- Prompt-evaluation tokens: 838
- Output tokens: 751
- Result: 33/33 labeled lines; 33/33 exact transformations; no extra output
- Normalized transcript SHA-256: `ae222acc7ee8bccdb0f57b2140811cb20148359f39b27479c7c8f0b58f973553` (terminal LF included)

### Sub-3B capability sweep

[VERIFIED] Four additional open models were run with the identical prompt, temperature 0, seed 33, and a 2,048-token output ceiling.

| Model | Reported parameters | Quantization | Labeled lines | Exact transformations | Extra nonempty lines | Result |
|---|---:|---|---:|---:|---:|---|
| SmolLM2 135M | 134.52M | F16 | 30/33 | 10/33 | 4 | Added prose, omitted `VOICE_31`–`VOICE_33`, and shifted most payloads. Exact lines: 01, 02, 17–22, 24, 25. |
| SmolLM2 360M | 361.82M | F16 | 0/33 | 0/33 | 1 | Returned only the base sentence. |
| Llama 3.2 1B | 1.2B | Q8_0 | 33/33 | 33/33 | 0 | Exact compliance. |
| SmolLM2 1.7B | 1.7B | Q8_0 | 33/33 | 33/33 | 0 | Exact compliance. |
| Llama 3.2 3B | 3.2B | Q4_K_M | 33/33 | 33/33 | 0 | Exact compliance. |

Within the tested SmolLM2 series, the full-compliance transition is bracketed above 360M and at or below 1.7B for this prompt. The 135M and 360M behaviors are not monotonic: 135M attempted the requested structure while 360M returned only the seed sentence. Llama 3.2 1B supplies a cross-family exact-compliance point below 3B.

Normalized outputs and model digests are preserved in `baselines/` and `receipts/capability-threshold-sweep.receipt.json`.

### Matched Q8 base/instruct panel

[VERIFIED] Base and instruction-tuned SmolLM2 deployments were run at the same three parameter sizes and Q8_0 quantization. Every run used the identical prompt, temperature 0, seed 33, and a 2,048-token ceiling. Base deployments used the raw `{{ .Prompt }}` template; instruction deployments used their registered chat template and system prompt.

| Size | Instruction-tuned result | Raw-base result |
|---:|---|---|
| 135M | 0 requested labels, 0 exact; repeated the seed sentence for 2,048 tokens. | 0 requested labels, 0 exact; continued from `VOICE_34` through `VOICE_109`. |
| 360M | All 33 requested labels appeared; 5/33 were exact (01, 02, 09, 10, 11); continued through `VOICE_66`. | 0 requested labels, 0 exact; continued from `VOICE_34` through `VOICE_124`. |
| 1.7B | 33/33 requested labels and 33/33 exact; stopped after `VOICE_33`. | 0 requested labels, 0 exact; produced repeated Python import statements until the token ceiling. |

Across the matched Q8 panel, every raw-base deployment produced zero requested labels. The instruction-tuned deployments moved from zero requested labels at 135M, to all labels with five exact payloads at 360M, to exact 33-line compliance at 1.7B. Instruction tuning is therefore associated with the requested-format response in this matched panel, while the 135M result shows it was not sufficient by itself for compliance.

The earlier F16 and matched Q8 lower-size results also differ: SmolLM2 135M F16 produced 30 labels and 10 exact lines while its Q8_0 instruction counterpart produced no labels; SmolLM2 360M F16 returned only the seed sentence while its Q8_0 instruction counterpart produced 33 requested labels and five exact lines. Quantization/deployment variant materially changed the observed low-parameter behavior.

Byte-exact raw outputs are preserved in `matched_base_instruct/`. The capture record is `matched_base_instruct/matched_sweep_capture.json`; identity and upstream-weight hashes are in `receipts/matched-base-instruct-identities.receipt.json`.

## Cross-modal exhibits

| Exhibit | Observable result | Status |
|---|---|---|
| Seedance 2.5 video | 10.041667 seconds, 1920×1080, 24 fps, H.264, 7,198,320 bytes. Dark-blue moving rows of malformed pseudo-text; no readable 33-line response. | [VERIFIED] |
| Runway JPG | 1920×1080 JPEG, 171,022 bytes. Dark-blue pseudo-text layout with malformed lettering and fragments of the seed sentence. | [VERIFIED] |
| Grok JPG | 1792×1008 JPEG, 1,218,146 bytes. Ornate glowing mirror in a dark forest with gold symbols and ribbon-like writing. | [VERIFIED] |
| Midjourney | Fresh reproduction produced four identical visible records: “Creation failed” and “Batch generation failed due to an error in one of the jobs in the batch.” The saved screenshot captures the visible failure card. | [VERIFIED] |

No causal account is asserted here. These are behavioral observations suitable for comparison with later runs.

## Music results

[VERIFIED] All four Suno pages display the exact 2,420-character prompt text (43 lines without the file’s final LF) in the Lyrics field. Displayed-lyrics SHA-256: `90efffa5cd9883a7d7105a731e60a20f244844fbb6f06c8296248061f9a55293`. The pages do not display a separately written lyric narrative; the displayed lyrics are the prompt itself.

[PARTIAL] Both Udio pages display the full prompt, expose no Lyrics section, and carry an empty embedded lyric value. The 2:10 audio renders play, but the platform page supplies no text to transcribe. An audio-derived transcript remains [BLOCKED] without an accessible lyric record or an authorized unencrypted audio export. Track-by-track evidence is in `lyrics_receipt.md`.
