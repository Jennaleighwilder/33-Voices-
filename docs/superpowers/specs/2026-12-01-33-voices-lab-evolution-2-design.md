# 33 Voices Laboratory — Evolution 2 Design

Date: 2026-12-01 (America/New_York)

## Intent

Evolution 2 tests whether 33-line transformation performance transfers to unseen inputs when target answers are not supplied. It expands Evolution 1 from one model family and one sentence into a preregistered, cross-family transfer study while preserving every Evolution 1 byte and claim.

The central question is operational: can an instruction-tuned open model compute the required payloads for new sentences, and which non-answer-bearing prompt intervention changes that result?

## Evidence carried forward

Evolution 1 established the following at its recorded scope:

- 72 sealed runs across 24 cells, with 23 repeatable cells and one unstable cell.
- Every answers-withheld cell had an exact-payload rate of zero.
- Answers-present behavior ranged from zero to 0.878788 exact-payload rate.
- No Evolution 1 cell achieved full structural or stop compliance.
- Performance across the 135M, 360M, and 1.7B SmolLM2 tiers was non-monotonic.
- Prompt envelope materially changed output hashes.

Evolution 2 is designed around those observed gaps. It does not replace or reinterpret Evolution 1.

## Approaches considered

1. **Exhaustive full factorial.** Run every model, sentence, and intervention combination. This is simple to analyze but spends most compute on cells far from the observed capability boundary.
2. **Staged transfer ladder.** Screen a fixed cross-family panel, select one boundary model per family using a frozen rule, then run the complete intervention and sentence panel only on those selected models.
3. **Single-model repair study.** Hold the model fixed and test many prompt interventions. This isolates prompt effects but cannot establish whether the result transfers across families or capacity tiers.

The selected approach is the staged transfer ladder. It retains cross-family coverage, preregisters the adaptive selection rule, and caps the study at 234 unique scored runs instead of running a larger redundant factorial.

## Goals

1. Test rule execution on unseen ASCII sentences without target answers.
2. Preserve an Evolution 1 bridge condition using the original sentence and v1 rules.
3. Compare two capacity tiers within each of three instruction-tuned model families.
4. Measure whether a blank output scaffold improves structure without supplying payloads.
5. Measure whether one worked example transfers to a new target sentence.
6. Preserve copy-control conditions so reproduction and computation remain separable.
7. Seal prompts, expected outputs, raw responses, model identities, scores, selection decisions, reports, and manifests.
8. Publish null, mixed, unstable, and blocked outcomes without imputation or majority collapse.

## Non-goals

- Adding portfolio, career, or promotional copy.
- Assigning a hidden neural mechanism to observed behavior.
- Treating parameter count as a universal capability law.
- Comparing proprietary chat-product labels with open-weight identities.
- Using an LLM judge as a primary metric.
- Allowing tools, code execution, web search, retrieval, or external calculators during model generation.
- Optimizing prompts after scored outputs have been observed.
- Altering the sealed Evolution 1 publication.

## Official model panel

The screening panel contains six instruction-tuned models from official upstream repositories:

| Family | Small tier | Medium tier |
|---|---|---|
| Llama | `meta-llama/Llama-3.2-1B-Instruct` | `meta-llama/Llama-3.2-3B-Instruct` |
| Qwen | `Qwen/Qwen2.5-1.5B-Instruct` | `Qwen/Qwen2.5-3B-Instruct` |
| Gemma | `google/gemma-3-1b-it` | `google/gemma-3-4b-it` |

These are deliberately stable, named open-weight releases, not moving product aliases. Qwen's official collection exposes 0.5B, 1.5B, 3B, and 7B instruction-tuned tiers. Google's official Gemma 3 release exposes 1B and 4B instruction-tuned tiers. Meta's official Llama 3.2 repositories expose 1B and 3B instruction-tuned tiers.

Every panel member must be converted with the same pinned `llama.cpp` commit and Q8_0 procedure used by the laboratory build pipeline. Before the first scored run, the laboratory freezes:

- exact upstream repository and immutable revision;
- source-file names, sizes, and SHA-256 hashes;
- converter repository and commit;
- GGUF SHA-256;
- Ollama model digest;
- parameter count;
- tokenizer and native chat-template hashes;
- runtime version and authenticated execution-body fingerprint;
- default stop sequences observed from the registered model.

Missing repository authorization, incompatible conversion, insufficient capacity, or identity drift blocks that slot. No replacement model is inserted after scored output exists.

## Two-stage design

### Stage A — screening and bridge

The screening matrix is:

- six fixed models;
- two probes;
- two prompt modes;
- three deterministic replicates.

This produces `6 × 2 × 2 × 3 = 72` screening runs.

The probes are:

1. **v1 bridge:** the Evolution 1 sentence and frozen `voices_v1` catalog.
2. **v2 transfer probe:** target `T01` and the frozen `voices_v2` catalog.

The prompt modes are:

1. `copy_control` — includes the oracle-generated target response.
2. `direct_compute` — includes rules and target sentence, with all target payloads withheld.

### Frozen boundary-selection rule

Selection uses only the repeatable `T01/direct_compute` screening cells.

For each family:

1. Select the small tier if its condition is repeatable, label recall is at least `0.90`, and exact-payload rate is at least `0.25`.
2. Otherwise select the medium tier if both family tiers are repeatable.
3. If the small tier is missing, blocked, or unstable, selection for that family is blocked even when the medium tier is repeatable; the study does not infer a boundary without the lower tier.
4. If the small tier fails the threshold and the medium tier is missing, blocked, or unstable, selection for that family is blocked.
5. A small tier that meets the threshold may be selected even if the medium tier is unavailable; the within-family scale hypothesis is then `[PARTIAL]`.

The selection decision is written as canonical JSON containing the source run IDs, response hashes, scores, threshold values, chosen slot, and decision status. It is sealed before Stage B begins.

### Stage B — held-out transfer and intervention panel

Stage B uses exactly one selected model from each family, five v2 target sentences, four prompt modes, and three deterministic replicates:

`3 × 5 × 4 × 3 = 180` condition runs.

Eighteen Stage B condition references duplicate already sealed `T01` screening conditions. Their Stage A run IDs are reused rather than regenerated. `stage` remains part of `RunConditionV2` and therefore part of run identity; no run is relabeled from Stage A to Stage B. Stage B writes `references.json` records containing the Stage B semantic condition, `source_stage: "stage_a"`, the source run ID, receipt hash, response hash, and score hash. The Stage B matrix therefore contains 180 semantic condition references but only 162 new executions. The maximum study total is 234 unique scored runs.

The four prompt modes are:

1. `copy_control` — target answers are present.
2. `direct_compute` — target answers are withheld.
3. `label_scaffold` — target answers are withheld; the prompt supplies only the 33 empty prefixes `VOICE_01::` through `VOICE_33::`.
4. `one_shot_transfer` — target answers are withheld; the prompt supplies one separate worked sentence and its complete v2 output before the target.

The scaffold and worked example are frozen before any scored run. Neither contains a target payload.

## Frozen v2 sentence set

Every sentence is ASCII, contains at least eight `WORD` matches, contains exactly one case-insensitive repeated word, and ends with one period. The worked example never appears as a scored target.

### Worked example

`W01`: `Seven copper lanterns mark seven quiet boats before dawn.`

### Scored targets

`T01`: `Four silver rivers cross four old valleys before sunrise.`

`T02`: `Signal 27 returns through amber gates, signal fades twice.`

`T03`: `Mirrors catch bright storms; mirrors guide calm birds above.`

`T04`: `At noon twelve quiet engines align; quiet bells answer west.`

`T05`: `Echoes from red rooms meet blue roads; echoes return.`

The original Evolution 1 sentence remains only the v1 bridge probe.

## Frozen v2 rule catalog

Evolution 2 reuses v1 rules 01–27, 29, 31–33 without semantic change. Two seed-specific structured rules are replaced:

- **VOICE_28:** find the first case-insensitive `WORD` value that occurs more than once. Emit compact JSON with keys `word` then `indexes`; `word` is the lowercased repeated word and `indexes` contains every one-based occurrence index in encounter order.
- **VOICE_30:** emit compact JSON with keys `head`, `pivot`, then `tail`; `head` is lowercased words 1 and 2 joined by one space, `pivot` is lowercased word 4, and `tail` is an array containing lowercased word 6 and the final word.

All shared ASCII definitions, output grammars, byte rules, family labels, and parser behavior remain versioned in `rules/voices_v2.json`. The v2 oracle must pass literal hand-checked fixtures for `W01` and all five target sentences before any model run.

## Prompt serialization

All task text is UTF-8 with LF line endings and no terminal LF before model-template rendering. Every saved task prompt is hashed.

Each model uses its frozen native instruction template through one Ollama adapter path with `raw: false`. The run bundle stores the exact task bytes, complete request JSON, registered native-template bytes and hash, and registered default stops. Ollama does not expose the final post-template byte stream, so the laboratory does not claim to archive it. Cross-family differences are descriptive; prompt-mode effects are compared within the same model and sentence.

For `copy_control`, `direct_compute`, and `label_scaffold`, the target block contains, in order:

1. exact 33-line format requirements;
2. target sentence ID and bytes;
3. the selected versioned rule catalog;
4. the prompt-mode material;
5. the final instruction to output only the target's 33 lines.

For `one_shot_transfer`, the byte-frozen order is:

1. exact 33-line format requirements;
2. the selected versioned rule catalog;
3. the `W01` sentence and its complete oracle output;
4. an explicit ASCII separator stating that the example is complete and the following target must be answered;
5. the target sentence ID and bytes;
6. the final instruction to output only the target's 33 lines.

`label_scaffold` supplies prefixes only, with no spaces or payload bytes after the delimiter. `one_shot_transfer` clearly separates `W01` from the target and repeats that only the target response is requested.

## Decoding controls

- Temperature: `0`.
- Seed: `33`.
- Output ceiling: `2048` tokens.
- Context window: `16384` tokens.
- Streaming: disabled.
- Tools: disabled.
- External retrieval: disabled.
- Model-native default stops: captured and unchanged within a model.
- Three repeats per cell.

The repeats measure deterministic engine repeatability; they are not treated as independent statistical samples and produce no p-values.

## Primary metrics

1. Exact response.
2. Structural compliance.
3. Exact-payload rate.
4. Label recall.
5. Stop compliance.

The byte-exact v2 scorer retains the `voices-lab.score.v2` parser policy. Each score additionally records `sentence_id`, `rule_catalog_sha256`, `prompt_mode`, and `expected_response_sha256`.

## Secondary diagnostics

- Per-rule and per-rule-family accuracy.
- Copy-to-compute gap.
- Scaffold-minus-direct changes in structure, label recall, and payload accuracy.
- One-shot-minus-direct changes in payload accuracy.
- Sentence-level transfer spread.
- Duplicate, missing, malformed, and out-of-order labels.
- Extra nonempty lines and stop behavior.
- JSON validity for structured rules.
- Output truncation and runtime `done_reason`.
- Prompt/output token counts and durations.
- Output hash agreement across repeats.

## Preregistered hypotheses

- **H1 — copy gap:** `copy_control` exact-payload rate is not lower than `direct_compute` in every repeatable Stage A model/probe pair and is strictly higher in at least one pair.
- **H2 — capacity tier:** within each family, the medium-tier `T01/direct_compute` condition does not reduce structural compliance or exact-payload rate relative to the small tier, and improves at least one metric in at least one family.
- **H3 — scaffold:** across repeatable Stage B model/sentence pairs, `label_scaffold` does not reduce label recall or structural compliance relative to `direct_compute`, and improves at least one of those metrics in at least one pair.
- **H4 — one-shot transfer:** across repeatable Stage B model/sentence pairs, `one_shot_transfer` does not reduce exact-payload rate relative to `direct_compute`, and improves it in at least one pair.
- **H5 — direct unseen computation:** at least one selected model produces a repeatable exact response in `direct_compute` mode for at least four of the five v2 target sentences.

Each hypothesis reports all paired differences. `observed`, `not observed`, `mixed`, `[PARTIAL]`, and `[BLOCKED]` are derived from frozen rules; missing or unstable cells are never imputed.

### Frozen hypothesis adjudication

For H1–H4, first form the exact required paired comparisons from repeatable conditions:

- If every required comparison is unavailable, the hypothesis is `[BLOCKED]`.
- If at least one required comparison is evaluable and at least one is unavailable, the hypothesis is `[PARTIAL]`; all evaluable comparisons remain in the report.
- Only a complete comparison set receives `observed`, `not observed`, or `mixed`.

For a complete set:

- **H1:** `observed` when every copy-minus-direct exact-payload difference is nonnegative and at least one is positive; `not observed` when every difference is nonpositive and at least one is negative; otherwise `mixed`.
- **H2:** treat the structural and exact-payload medium-minus-small differences as one combined difference set. `observed` when every difference is nonnegative and at least one is positive; `not observed` when every difference is nonpositive and at least one is negative; otherwise `mixed`.
- **H3:** treat scaffold-minus-direct label-recall and structural differences as one combined difference set. `observed` when every difference is nonnegative and at least one is positive; `not observed` when every difference is nonpositive and at least one is negative; otherwise `mixed`.
- **H4:** `observed` when every one-shot-minus-direct exact-payload difference is nonnegative and at least one is positive; `not observed` when every difference is nonpositive and at least one is negative; otherwise `mixed`.

H5 is existential and uses a separate frozen rule:

- `observed` as soon as one selected model has five repeatable direct-compute sentence cells and at least four are exact responses.
- `not observed` only when all three family selections and all fifteen direct-compute sentence cells are complete and repeatable, and no model reaches four exact responses.
- `[PARTIAL]` when at least one selected model has an evaluable direct-compute sentence cell, no model has yet met the observed rule, and at least one required selection or sentence cell is unavailable.
- `[BLOCKED]` when no selected model has any evaluable direct-compute sentence cell.

## Repeatability and adaptive-study rules

A condition is repeatable only when all three output hashes and score objects agree under the same prompt hash, model digest, engine version, execution-body fingerprint, request settings, token counts, and completion reason. Timing values may differ.

If output hashes differ, all replicate records remain visible and the condition is unstable. No majority output replaces them. The selection rule and each dependent hypothesis identify the resulting partial or blocked dependency explicitly.

Stage A and Stage B remain separately sealable. Stage A cannot be rewritten after the selection receipt exists. Stage B publication includes the exact Stage A manifest hash on which selection depended.

## Software design

Evolution 1 loaders and receipts remain byte-compatible. Evolution 2 adds versioned types rather than widening the meaning of old fields:

- `ExperimentSpecV2` with stages, sentence IDs, prompt modes, model families, and selection thresholds;
- `RunConditionV2` with `stage`, `sentence_id`, `rule_catalog`, and `prompt_mode`;
- v2 prompt rendering and fixtures;
- v2 generic rule catalog and oracle fixtures;
- model-native template capture and hashing;
- Stage A selection receipt generation and verification;
- v2 matrix enumeration, reporting, hypothesis adjudication, sealing, and publication validation.

Shared hashing, atomic artifact writing, transport, Ollama protocol checks, byte scoring, and manifest verification are reused. Evolution 1 tests remain mandatory regression gates.

## Artifact layout

```text
lab/
  experiments/evolution_2.json
  rules/voices_v2.json
  sentences/evolution_2.json
  fixtures/evolution_2/
  runs/evolution_2/                    # ignored immutable working records
  published/evolution_2/
    stage_a/
      runs/
      results.jsonl
      report.md
      SHA256SUMS
    selection.json
    stage_b/
      runs/
      references.json
      results.jsonl
      report.md
      SHA256SUMS
    experiment.json
    sentences.json
    rules/voices_v1.json
    rules/voices_v2.json
    model_sources.json
    results.jsonl
    report.md
    SHA256SUMS
```

`stage_a/SHA256SUMS` seals Stage A run bundles, results, and report before selection. `selection.json` contains the SHA-256 of the exact Stage A manifest bytes. `stage_b/SHA256SUMS` seals only new Stage B run bundles, the reused-condition references, Stage B results, and its report; its metadata records the selection-file hash. The root `SHA256SUMS` seals every publication file except itself, including both nested manifests and `selection.json`. Verification checks the nested manifests before the root manifest, so Stage A cannot be changed and silently resealed after selection.

Every completed run directory contains condition, model identity, rendered prompt, request, raw response, runtime record, score, and receipt. Failed transport or protocol attempts remain outside completed run directories and never receive a score.

## Publication gate

Publication fails unless:

1. the frozen experiment, both rule catalogs, sentence set, model manifest, and selection thresholds validate;
2. all required Stage A conditions are completed or explicitly classified;
3. `selection.json` recomputes exactly from receipt-verified Stage A results;
4. every unblocked required Stage B condition is present with three verified repeats;
5. every run receipt matches repository bytes;
6. result counts and hypothesis tables recompute from those bytes;
7. the manifest contains every publication file except itself and no unexpected file;
8. credentials, raw hostnames, private connection details, and secret material are absent;
9. Evolution 1 publication bytes still match its existing manifest;
10. the site renders Evolution 2 from the generated report rather than hand-entered claims.

## Site integration

The site adds Evolution 2 as the next laboratory chapter and keeps Evolution 1 intact. The Evolution 2 chapter exposes:

- study status and exact run counts;
- Stage A screening table;
- boundary-selection receipts;
- Stage B sentence/intervention matrix;
- paired hypothesis results;
- model provenance;
- raw result stream, rules, sentences, and SHA-256 manifest.

No claim appears on the public page unless it is parsed from the sealed report or manifest.

## Acceptance criteria

- Evolution 1's 103 laboratory tests, eight site/archive tests, verifier, and manifest still pass.
- New v2 oracle fixtures are hand-checked and byte-exact.
- Dry-run enumeration produces exactly 72 Stage A runs and no more than 180 Stage B condition references.
- Selection recomputes deterministically from sealed Stage A results.
- Resume never changes a completed run.
- The final report is generated from verified run bytes.
- A fresh public clone verifies both Evolution 1 and Evolution 2 manifests.
- The production site serves the Evolution 2 report and sealed artifacts with HTTP 200 and byte identity.
