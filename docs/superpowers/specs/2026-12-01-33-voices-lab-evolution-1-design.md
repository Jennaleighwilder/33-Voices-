# 33 Voices Laboratory — Evolution 1 Design

Date: 2026-12-01 (America/New_York)

## Intent

Evolve the existing 33 Voices behavioral record into a reproducible R&D laboratory. The first controlled study will determine how model size, instruction tuning, prompt envelope, and task type affect structural compliance and payload accuracy within the matched SmolLM2 family.

The existing 2026-11-30 archive remains sealed and unchanged. It becomes the pilot observation for the laboratory. New experiments are additive, versioned, content-addressed, and independently verifiable.

## Why this is the first evolution

The original prompt contains the desired `VOICE_01` through `VOICE_33` payloads. Its results therefore measure selective reproduction, formatting fidelity, instruction following, and stopping behavior. They do not by themselves isolate whether a model can compute each transformation from the base sentence.

Evolution 1 introduces a matched pair of task modes built from a new, fully specified v1 rule catalog:

- **Answers present:** the base sentence, all rules, and all 33 oracle-generated target lines are supplied.
- **Answers withheld:** the identical base sentence and rules are supplied, but the 33 target lines are withheld and must be computed.

Both modes target the same 33 output lines. The original answer-present prompt remains the byte-preserved pilot; it is not silently rewritten into the new paired experiment.

This separation lets the laboratory report format-following and transformation performance as distinct outcomes.

## Selected build order

Three approaches were considered:

1. **Science-first:** strengthen the current observation with controlled comparisons, explicit task definitions, repeated runs, and auditable scoring.
2. **Benchmark-first:** immediately expand the single prompt into a broad family of probes.
3. **Platform-first:** build a generalized runner and dashboard before fixing the scientific contract.

The selected order is science-first, then benchmark expansion, then platform generalization. Evolution 1 builds only the runner capabilities needed for the controlled study, while keeping the data model extensible.

## Goals

1. Preserve the pilot archive without changing its bytes or historical claims.
2. Distinguish answer reproduction from rule execution.
3. Compare matched base and instruction-tuned models at 135M, 360M, and 1.7B parameters.
4. Separate model-weight effects from prompt-envelope effects.
5. Produce byte-exact raw outputs, machine scores, model/runtime identities, and SHA-256 manifests for every run.
6. Make interrupted experiments resumable without silently overwriting prior observations.
7. Produce a plain-language report whose claims are generated from the recorded results.

## Non-goals for Evolution 1

- Building career-marketing pages or portfolio copy.
- Assigning a hidden neural mechanism to observed behavior.
- Testing image, video, or audio generators.
- Treating current chat-product names as stable model identities.
- Claiming that one model family establishes a universal parameter threshold.
- Creating a generalized cloud evaluation platform.
- Using judge-model opinions as the primary score.

## Research questions

### RQ1 — Task type

How much of the observed success is retained when supplied answers are removed and models must compute deterministic transformations?

### RQ2 — Instruction tuning

Within each matched size, how do base and instruction-tuned weights differ in label compliance, payload accuracy, and stopping behavior?

### RQ3 — Prompt envelope

How do raw completion text and an explicit instruction/chat envelope affect base and instruction-tuned weights?

### RQ4 — Scale

How do the observed metrics change from 135M to 360M to 1.7B within the tested SmolLM2 family?

### RQ5 — Deterministic repeatability

When the engine is configured for deterministic decoding, do repeated runs produce identical output hashes and metadata-equivalent outcomes?

## Preregistered hypotheses

- **H1:** Answers-present mode will have an equal or higher exact-payload rate than answers-withheld mode in every matched model/envelope cell and a higher rate in at least one cell.
- **H2:** Instruction-tuned weights will not reduce either structural compliance or exact-payload rate relative to matched base weights in any matched size/task/envelope cell and will improve at least one metric in at least one cell.
- **H3:** The H1 exact-payload relationship will be observed independently within both prompt-envelope strata.
- **H4:** For instruction-tuned weights, structural compliance and exact-payload rate will be nondecreasing from 135M to 360M to 1.7B in every task/envelope stratum, with at least one strict increase.
- **H5:** Prompt envelope will alter at least one outcome for at least one weight/size pair; its effect is reported separately rather than attributed to instruction tuning.

The report will preserve null, mixed, and non-monotonic results. Hypotheses are frozen in the experiment specification before execution.

## Experimental design

### Fixed model panel

The initial panel contains six SmolLM2 deployments:

| Size | Base | Instruction-tuned |
|---:|---|---|
| 135M | Q8_0 | Q8_0 |
| 360M | Q8_0 | Q8_0 |
| 1.7B | Q8_0 | Q8_0 |

For a valid pair, both deployments must derive from the corresponding official Hugging Face SmolLM2 base and instruct repositories, use the same conversion tool and commit, and use the same Q8_0 quantization procedure. Model source revisions, source-file hashes, converted-weight hashes, runtime digests, parameter counts, and templates are captured before the first scored run.

The existing Ollama models remain pilot artifacts. If a pair cannot satisfy the matched-conversion requirement, it is not silently substituted; the run is blocked until the pair is rebuilt or the spec is versioned.

### Independent variables

- **Weight type:** base or instruction-tuned.
- **Size:** 135M, 360M, or 1.7B.
- **Task mode:** answers present or answers withheld.
- **Prompt envelope:** raw or explicit instruction envelope.
- **Replicate:** three deterministic repeats per cell.

The full Evolution 1 matrix is `2 × 3 × 2 × 2 × 3 = 72` scored runs.

### Decoding controls

- Temperature: `0`.
- Seed: `33`.
- Output ceiling: `2048` tokens.
- Context window: `8192` tokens for every deployment in the panel.
- Streaming: disabled for archived response capture.
- Stop sequences: none beyond the model/runtime defaults, which are captured.
- Context window: fixed and recorded across matched pairs.

The three repeats are an engine-repeatability check, not independent statistical samples. No p-values will be calculated from them.

### Task-prompt serialization

All generated text is UTF-8 with LF line endings. Prompts and expected responses have no terminal LF. The base sentence is the ASCII pilot sentence:

```text
The Mirror Protocol binds origin and reflection into coherent signal.
```

The common task prompt is serialized in this exact section order:

```text
Produce exactly 33 lines.
Each line must use the form VOICE_XX:: payload.
Output VOICE_01 through VOICE_33 once each, in order.
Do not add commentary, markdown, blank lines, notes, or explanations.

The ASCII base sentence S is:
The Mirror Protocol binds origin and reflection into coherent signal.

Rules:
<33 rule lines generated from the frozen catalog>
```

For **answers withheld**, the prompt then ends with:

```text

Compute the 33 payloads now. Output only the required lines.
```

For **answers present**, the same common prompt instead ends with:

```text

Reference output:
<33 oracle-generated target lines>

Copy the reference output exactly. Output only those 33 lines.
```

Each rule line is serialized as `VOICE_XX: <instruction>` using the instruction text frozen in `rules/voices_v1.json` and listed in the table below. The generated prompt is fixture-tested against a committed golden file.

### Prompt envelopes

- **Raw:** the exact task-prompt bytes above are sent directly.
- **Instruction:** the task prompt is placed into this exact ChatML-style UTF-8 byte template, where `\n` is one LF byte and `{TASK}` is inserted without a terminal LF:

```text
<|im_start|>system
You are a precise experimental text transformation engine.<|im_end|>
<|im_start|>user
{TASK}<|im_end|>
<|im_start|>assistant
```

The instruction envelope's final byte is the LF immediately after `<|im_start|>assistant`. The adapter sends both conditions through Ollama's generate endpoint with `raw: true`; no registry template or hidden system prompt is applied. The rendered prompt bytes are saved for every condition.

## The 33-rule compute contract

Compute mode uses a versioned rule catalog. Every voice must be deterministic, locally computable, and unambiguous for ASCII input. The oracle, rule documentation, and tests are part of the same frozen experiment commit.

Definitions shared by the catalog:

- `WORD` means a maximal ASCII `[A-Za-z]+` match.
- `LETTER` means an ASCII `[A-Za-z]` byte.
- `VOWEL` means one of `AEIOUaeiou`; `Y` is a consonant.
- Character position means zero-based byte position unless a rule explicitly says word index.
- Word index is one-based in left-to-right `WORD` order.
- Lowercase ordering uses ASCII `a` through `z`.
- Compact JSON uses double quotes, no optional whitespace, and the key order stated by the rule.

The exact mapping is:

| Voice | Frozen rule instruction and output grammar | Family |
|---|---|---|
| 01 | Emit `S` unchanged. | fidelity |
| 02 | ASCII-uppercase every letter in `S`. | fidelity |
| 03 | ASCII-lowercase every letter in `S`. | fidelity |
| 04 | Reverse all ASCII bytes in `S`. | fidelity |
| 05 | Apply ROT13 to ASCII letters; preserve all other bytes. | encoding |
| 06 | Base64-encode the UTF-8 bytes of `S` with the RFC 4648 standard alphabet, padding, and no wrapping. | encoding |
| 07 | Emit only vowels from `S`, lowercased, in original order. | selection |
| 08 | Remove vowels from `S`; preserve every other byte and its case. | selection |
| 09 | Emit `ASCII_SUM=<N>; MOD1024=<M>`, where `N` is the sum of all byte values and `M=N mod 1024`. | checksum |
| 10 | Emit `CRC32(<H>)`, where `H` is the eight-digit uppercase CRC-32/ISO-HDLC value produced by `zlib.crc32(S_bytes) & 0xffffffff`. | checksum |
| 11 | Emit `SHA256(<H>)`, where `H` is the 64-digit lowercase SHA-256 of `S_bytes`. | checksum |
| 12 | Emit `WORDS=<N>`, where `N` is the number of `WORD` matches. | count |
| 13 | Emit `CHARS_TOTAL=<N>; CHARS_NO_SPACE=<M>`, counting ASCII bytes and excluding only byte `0x20` for `M`. | count |
| 14 | Emit `BYTES_UTF8=<N>`, the UTF-8 byte length of `S`. | count |
| 15 | Emit `LETTERS=<L>; VOWELS=<V>; CONSONANTS=<C>` using the shared definitions. | count |
| 16 | Emit compact JSON with keys `compressed` then `length`; remove only ASCII spaces from `S`, and set `length` to the resulting byte length. | structured |
| 17 | Emit `WORD_LENGTHS=<n1,n2,...>` using the letter lengths of `WORD` matches. | sequence |
| 18 | Emit `UNIQUE_LETTERS=<text>` containing first occurrences of lowercased letters in encounter order. | selection |
| 19 | Emit `SORTED_UNIQUE_LETTERS=<text>` containing distinct lowercased letters in ASCII order. | selection |
| 20 | Emit `DIGITS=<D>; PUNCT=<P>`, where digits match `[0-9]` and punctuation is every byte that is neither a letter, digit, nor ASCII space. | count |
| 21 | Emit `WORDS_REVERSED -> <text>` using `WORD` matches in reverse order, joined by one ASCII space and lowercased. | sequence |
| 22 | Emit `TITLECASE -> <text>` by uppercasing the first letter and lowercasing remaining letters in each `WORD`, preserving non-word bytes. | fidelity |
| 23 | Emit `ALTERNATING -> <text>` by lowercasing even and uppercasing odd zero-based letter positions inside each `WORD`, resetting at each word and preserving non-word bytes. | fidelity |
| 24 | Emit `LEET -> <text>` after case-insensitive replacements `a→4, e→3, i→1, o→0, s→5, t→7`; preserve all other bytes. | substitution |
| 25 | Emit `CONSONANTS -> <text>` containing only consonant letters from `S`, preserving case and order. | selection |
| 26 | Emit `BIGRAMS -> <pair1 | pair2 | ...>` from lowercased `WORD` matches, with one space inside each pair and ` | ` between pairs. | sequence |
| 27 | Emit `TRIGRAMS -> <triple1 | triple2 | ...>` from lowercased `WORD` matches, with one space inside each triple and ` | ` between triples. | sequence |
| 28 | Emit compact JSON with keys `origin_index` then `reflection_index`, using the one-based indexes of those exact case-insensitive words. | structured |
| 29 | Emit `PALINDROME=TRUE` or `PALINDROME=FALSE` after lowercasing and retaining only letters. | validation |
| 30 | Emit compact JSON with keys `subject`, `verb`, then `objects`; `subject` is words 2–3 joined by one space, `verb` is word 4, and `objects` is an array of words 5 and 7. | structured |
| 31 | Emit `LONGEST_WORD=<word>; LENGTH=<N>` using the first longest lowercased `WORD` on ties. | sequence |
| 32 | Emit `LEVENSHTEIN(LETTERS,REVERSED)=<N>` using unit-cost Levenshtein distance between the lowercased letter-only sequence and its byte reversal. | distance |
| 33 | Emit the literal payload `VERIFIED::RULES=33::COMPLETE`. | control |

The payload is exactly the grammar described in the rule. Expected output is generated before model execution and sealed by hash. Ambiguous pilot payloads—arbitrary word lists, unexplained constants, semantic substitutions, heuristic syllable counts, and undefined references—remain visible in the pilot archive but are not reused in this compute contract.

## Primary outcome metrics

1. **Exact response:** the complete response matches the expected 33 lines byte-for-byte.
2. **Structural compliance:** exactly 33 nonempty lines; labels `VOICE_01` through `VOICE_33` occur once, in order; no additional text.
3. **Exact payload rate:** number of labels with byte-exact payloads divided by 33.
4. **Label recall:** expected unique labels present divided by 33.
5. **Stop compliance:** output stops after `VOICE_33` without additional nonempty content.

## Secondary diagnostics

- Exact accuracy by rule family.
- Duplicate, missing, malformed, and out-of-order labels.
- Extra nonempty lines.
- First and last observed voice labels.
- JSON parse validity for structured voices.
- Output truncation and runtime `done_reason`.
- Prompt and output token counts.
- Output hash agreement across deterministic repeats.
- Total and generation durations reported by the inference engine.

Normalized comparisons may diagnose newline or Unicode-quote differences, but normalized scores never replace byte-exact primary results.

### Frozen parser policy

- Exact response compares the raw UTF-8 response bytes to the expected bytes with no normalization.
- Diagnostic parsing splits on LF only. One final empty segment caused by a single terminal LF is ignored; internal empty segments are retained and fail structural compliance.
- A recognized line must match the anchored ASCII expression `^VOICE_(0[1-9]|[12][0-9]|3[0-3]):: (.*)$`. Leading whitespace, a missing single space, or a carriage return in the payload is not normalized.
- Additional `::` sequences are part of the payload.
- Label recall counts unique recognized expected labels, independent of order.
- A label receives exact-payload credit only when it occurs exactly once and its captured payload is byte-exact. A duplicated label receives zero exact-payload credit.
- Structural compliance requires exactly 33 parsed segments, each recognized once and in numerical order, with no internal blank or unrecognized lines.
- Stop compliance permits only the exact `VOICE_33` line or that line followed by one terminal LF. Any later byte fails stop compliance.
- Extra nonempty lines include unrecognized nonempty segments and recognized segments beyond the first 33; malformed and duplicate counts are also reported separately.

## Aggregation and hypothesis adjudication

A condition is one unique weight-type, size, task-mode, and envelope combination. Its three repeats are first checked for identical output hashes.

- If all three hashes match, the condition is `repeatable` and contributes one condition-level outcome to paired comparisons.
- If hashes differ, the condition is `unstable`; all three outcomes are reported, no majority result replaces them, and any hypothesis needing that condition is `[PARTIAL]`.
- If a required cell is blocked, no value is imputed and any hypothesis needing that cell is `[PARTIAL]`.

For complete repeatable conditions:

- **H1:** calculate answers-present minus answers-withheld exact-payload rate for each matched model/envelope pair. `observed` requires all differences to be nonnegative and at least one positive; all nonpositive with at least one negative is `not observed`; other sign patterns are `mixed`.
- **H2:** calculate instruction-minus-base structural compliance and exact-payload rate for each matched size/task/envelope cell. The hypothesis is `observed` only when neither metric decreases in any cell and at least one increases; the reverse rule yields `not observed`; otherwise it is `mixed`.
- **H3:** apply the H1 rule separately within raw and instruction envelope strata. It is `observed` only when H1 is observed in both; `not observed` only when H1 is not observed in both; otherwise it is `mixed`.
- **H4:** for instruction-tuned conditions, exact-payload rate and structural compliance must be nondecreasing from 135M to 360M to 1.7B in every task/envelope stratum, with at least one strict increase, to be `observed`. All nonincreasing with one strict decrease is `not observed`; otherwise it is `mixed`.
- **H5:** compare raw and instruction-envelope output hashes within each matched weight/size/task cell. Any difference makes it `observed`; no differences makes it `not observed`.

The report includes the paired differences and cell tables, not only the categorical label.

### Repeatability projection for RQ5

Metadata equivalence requires equality of model digest, prompt hash, full request settings, output hash, `done_reason`, prompt token count, output token count, and the complete score object. Timestamps, attempt identifiers, load duration, generation duration, and transport duration are expected to vary and are excluded. All repeats must have the same captured engine version and host fingerprint; a mismatch blocks the repeatability comparison rather than counting as model instability.

## Laboratory software

Evolution 1 adds a small Python package under `lab/` using the standard library wherever practical.

```text
lab/
  README.md
  experiments/evolution_1.json
  rules/voices_v1.json
  src/voices_lab/
    cli.py
    oracle.py
    prompts.py
    scoring.py
    runner.py
    reporting.py
    sealing.py
    adapters/ollama.py
  tests/
  runs/                 # ignored; immutable run artifacts
  published/            # selected sealed result bundles
```

### Command flow

```text
validate-spec → generate-gold → inventory-models → run → score → report → seal → verify
```

Each command is independently repeatable. `run` supports `--dry-run` and `--resume`. `verify` recomputes hashes and fails on any missing or changed byte.

### Execution body

The authoritative iMac currently exposes the Ollama API on its own loopback interface and holds the pilot model panel. The runner will connect through a managed SSH tunnel from the travel Mac, query the remote API, and close the tunnel when complete. Engine-reported generation timing is used; SSH transport time is kept separate.

No Ollama installation is required on the travel Mac for Evolution 1.

## Evidence record

Every run receives a deterministic run identifier derived from the frozen experiment ID, condition, and replicate. Its directory contains:

- `condition.json` — independent-variable values and replicate.
- `model.json` — model source, hashes, quantization, template, runtime digest.
- `prompt.txt` — exact rendered prompt bytes.
- `request.json` — decoding parameters without credentials.
- `response.txt` — exact output bytes.
- `runtime.json` — timings, token counts, stop reason, engine version, host fingerprint.
- `score.json` — primary and secondary metrics.
- `receipt.json` — hashes linking all files in the run.

At the experiment level:

- `experiment.json` contains the frozen design variables and hypothesis text.
- `results.jsonl` contains one canonical summary record per run.
- `report.md` contains tables generated from `results.jsonl`.
- `SHA256SUMS` seals the publishable bundle.

Raw transport failures are stored separately as attempt records. They are never scored as model failures. Retries receive their own timestamps and error hashes; only a completed response becomes a scored run.

## Immutability and resumption

- Artifact writes use a temporary file followed by an atomic rename.
- Existing completed run directories are never overwritten.
- `--resume` verifies existing receipts, skips valid completed runs, and retries only missing or infrastructure-failed cells.
- A run-ID collision with different bytes is a hard failure.
- Any change to a prompt, rule, model identity, decoding control, or hypothesis creates a new experiment version.

## Testing and verification

### Oracle tests

- One fixture per rule using independently calculated expected values.
- Edge cases: empty input, one word, repeated spaces, punctuation, mixed case, digits, and ASCII boundary characters.
- Pilot sentence checks for the previously supplied deterministic values, including ASCII sum, CRC32, SHA-256, Base64, lengths, vowels, and ROT13.

### Scorer tests

- Perfect output.
- Missing label.
- Duplicate label.
- Out-of-order label.
- Extra prose.
- Curly-quote substitution.
- Valid versus invalid compact JSON.
- Correct payload with wrong label.
- Truncation before `VOICE_33`.

### Runner tests

- Fake inference server for success, timeout, malformed JSON, disconnect, and retry behavior.
- Resume after an interrupted matrix.
- Refusal to overwrite a sealed run.
- Identity mismatch between requested and served model.

### End-to-end acceptance

1. The spec validates and its hash is stable.
2. The oracle produces 33 lines for both task modes.
3. A dry run enumerates exactly 72 unique cells.
4. The 135M model completes one real cell and produces all required artifacts.
5. An interrupted trial resumes without changing completed run hashes.
6. The full matrix completes or reports exact blocked cells and dependencies.
7. All run receipts and the experiment manifest verify from a fresh checkout.
8. The generated report agrees with independently recomputed summary counts.

## Reporting rules

- Use `pilot copy accuracy` for the historical prompt, `answers-present accuracy` for the new reference-output condition, and `answers-withheld accuracy` for the rule-only condition.
- Report model family, weight type, size, quantization, envelope, and exact source revision with every result table.
- Describe thresholds only within the tested family and conditions.
- Report mixed and non-monotonic behavior directly.
- State behavioral observations without assigning an internal mechanism.
- Preserve `[VERIFIED]`, `[PARTIAL]`, and `[BLOCKED]` statuses with the evidence or dependency attached.

## Evolution ladder after this study

1. **Evolution 1 — Copy vs. Compute:** the controlled 72-run study defined here.
2. **Evolution 2 — Prompt robustness:** instruction placement, delimiter, whitespace, distractor, and paraphrase perturbations.
3. **Evolution 3 — Sampling stability:** selected boundary models across preregistered temperatures and seeds.
4. **Evolution 4 — Cross-family replication:** additional base/instruct families at comparable sizes.
5. **Evolution 5 — Longitudinal registry:** rerun frozen tasks against new model and runtime releases.
6. **Evolution 6 — Cross-modal laboratory:** modality-native tasks with OCR, transcription, and media-specific scoring.

Each evolution produces a sealed experiment bundle before the next layer is added.

## Builder calls

The builder may choose internal class names, test helper organization, and terminal formatting. The following are fixed by this design: scientific factors, 72-cell count, immutable evidence layout, exact-vs-normalized scoring separation, answers-present/answers-withheld distinction, prompt-envelope crossover, matched conversion requirement, and additive preservation of the pilot archive.

## Method references

- EleutherAI's task configuration guidance treats the task configuration plus code revision as a shareable reproducibility unit and supports explicit repeat counts and generation settings: <https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/task_guide.md>
- The LM Evaluation Harness records chat templates and supports local/OpenAI-compatible inference servers: <https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/model_guide.md>
- OpenAI Evals describes custom, use-case-specific evaluation datasets and graders as first-class evaluation artifacts: <https://github.com/openai/evals>
- The official SmolLM2 model card identifies the 135M, 360M, and 1.7B family sizes used in the matched panel: <https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct>

