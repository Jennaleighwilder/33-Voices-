# 33 Voices Laboratory Evolution 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and execute a reproducible 72-run answers-present/answers-withheld study across matched SmolLM2 base and instruction-tuned models, then seal and publish the results.

**Architecture:** A dependency-light Python package freezes the rule catalog and experiment specification, generates oracle output and prompts, executes model calls through a managed SSH tunnel to the iMac's Ollama runtime, scores raw bytes, and writes immutable content-addressed run bundles. A model-preparation tool rebuilds all six Q8_0 deployments from official SmolLM2 revisions with one pinned conversion toolchain before the runner accepts them. Static report generation and SHA-256 sealing turn completed runs into a publishable laboratory record.

**Tech Stack:** Python 3.11+ standard library, `unittest`, JSON, Ollama HTTP API 0.40.19+, SSH, official Hugging Face SmolLM2 weights, pinned `llama.cpp`, GGUF Q8_0, static HTML, GitHub, Vercel.

**Spec:** `docs/superpowers/specs/2026-12-01-33-voices-lab-evolution-1-design.md`

## Global Constraints

- Preserve every existing byte under `evidence/`; Evolution 1 is additive.
- Use exactly six SmolLM2 deployments: base and instruction-tuned weights at 135M, 360M, and 1.7B.
- Build every deployment from its official Hugging Face repository with the same pinned `llama.cpp` commit and Q8_0 procedure.
- Execute exactly 72 cells: 2 weight types × 3 sizes × 2 task modes × 2 envelopes × 3 deterministic repeats.
- Use temperature `0`, seed `33`, `num_predict=2048`, `num_ctx=8192`, streaming disabled, and no added stop sequence.
- Send raw prompts through Ollama's generate endpoint with `raw: true`; registry templates must never alter experiment bytes.
- Use UTF-8 and LF; task prompts and expected outputs have no terminal LF, while the instruction envelope ends with one LF.
- Exact-byte metrics are primary. Normalized diagnostics must never replace them.
- Never overwrite a completed run. A changed prompt, rule, model identity, setting, or hypothesis creates a new experiment version.
- Record transport failures separately and never score them as model failures.
- Keep credentials, SSH private data, raw tool arguments, serial numbers, and account tokens out of portable receipts.
- Do not delete or replace any pre-existing iMac Ollama model. Model preparation may remove only its uniquely created temporary directory after successful registration and hashing.
- Publish observed behavior without assigning an internal neural mechanism.

## File Map

```text
.gitignore                                      generated runs and brainstorm scratch
lab/pyproject.toml                              package metadata and Python floor
lab/README.md                                   operator workflow and evidence contract
lab/experiments/evolution_1.json                frozen factors, hypotheses, runtime settings
lab/rules/voices_v1.json                        exact rule instructions and metadata
lab/model_sources/evolution_1.json              resolved source/toolchain/model identities
lab/fixtures/                                   byte-exact prompt and oracle fixtures
lab/scripts/prepare_models.py                   sequential matched-model builder for the iMac
lab/src/voices_lab/types.py                     shared immutable dataclasses
lab/src/voices_lab/config.py                    JSON loading and validation
lab/src/voices_lab/oracle.py                    deterministic 33-rule oracle
lab/src/voices_lab/prompts.py                   task and envelope rendering
lab/src/voices_lab/scoring.py                   frozen parser and metrics
lab/src/voices_lab/transport.py                 managed SSH tunnel
lab/src/voices_lab/ollama.py                    runtime inventory and generation adapter
lab/src/voices_lab/artifacts.py                 atomic immutable run bundles and resumption
lab/src/voices_lab/sealing.py                   manifests and receipt verification
lab/src/voices_lab/matrix.py                    72-cell enumeration and deterministic run IDs
lab/src/voices_lab/runner.py                    condition execution and retry separation
lab/src/voices_lab/reporting.py                 aggregation and H1–H5 adjudication
lab/src/voices_lab/cli.py                       command dispatch
lab/src/voices_lab/__main__.py                  `python -m voices_lab` entry point
lab/tests/                                      standard-library unit/integration tests
lab/runs/                                       ignored working runs
lab/published/evolution_1/                      committed sealed result bundle
index.html                                      evidence-index link to Evolution 1
README.md                                       laboratory entry point
tests/test_site.py                              published-bundle route/integrity checks
```

## Review Focus

- A response containing CRLF, invalid UTF-8, internal blank lines, duplicate labels, or embedded `VOICE_XX` text must be scored by the frozen byte/parser policy rather than normalized into success; Task 4 pins each case.
- A model whose Ollama digest, source revision, quantization, or converter receipt changes after inventory must be rejected before generation; Tasks 5, 6, and 8 pin this identity lock.
- A crash after some artifacts are written must leave no apparently completed run, and `--resume` must preserve every verified completed hash; Tasks 7 and 8 pin interruption behavior.
- An unreachable iMac, failed SSH forward, wrong remote port, malformed Ollama JSON, or HTTP timeout must become an attempt record rather than a model score; Task 6 pins each failure.
- Model preparation with insufficient disk space must stop before downloading, and cleanup must target only the unique temporary build directory; Task 5 pins the preflight and cleanup boundary.

---

### Task 1: Freeze the package, types, rule metadata, and experiment specification

**Files:**
- Modify: `.gitignore`
- Create: `lab/pyproject.toml`
- Create: `lab/README.md`
- Create: `lab/experiments/evolution_1.json`
- Create: `lab/rules/voices_v1.json`
- Create: `lab/src/voices_lab/__init__.py`
- Create: `lab/src/voices_lab/types.py`
- Create: `lab/src/voices_lab/config.py`
- Create: `lab/tests/__init__.py`
- Create: `lab/tests/test_config.py`

**Interfaces:**
- Consumes: the exact factors, 33-rule table, settings, prompt text, and hypotheses in the approved spec
- Produces: `RuleSpec`, `ExperimentSpec`, `ModelSlot`, `load_rules(path: Path) -> tuple[RuleSpec, ...]`, `load_experiment(path: Path) -> ExperimentSpec`, and `validate_contract(experiment, rules) -> None`

- [ ] **Step 1: Add failing configuration-contract tests**

Test that the frozen files load as UTF-8 JSON; contain exactly 33 unique labels `1..33`; preserve each rule's ID, instruction, family, and output grammar; declare the six model slots and exact factor values; set `temperature=0`, `seed=33`, `num_predict=2048`, `num_ctx=8192`, and `replicates=3`; and reject duplicate/missing labels, unknown factor values, or a non-ASCII base sentence.

- [ ] **Step 2: Run the configuration tests and verify failure**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_config`

Expected: FAIL because the package and frozen JSON files do not exist.

- [ ] **Step 3: Implement the immutable dataclasses and strict loaders**

Use frozen dataclasses. Reject unknown top-level keys so a misspelled experimental setting cannot be ignored. Store hypotheses verbatim in `evolution_1.json`; store the exact rule-table instruction strings in `voices_v1.json`.

- [ ] **Step 4: Add generated directories to ignore rules and document the operator flow**

Add `.superpowers/`, `lab/runs/`, model-build scratch, and Python caches to `.gitignore`. Document the command sequence `validate-spec → generate-gold → inventory-models → run → score → report → seal → verify` without claiming any result yet.

- [ ] **Step 5: Run tests and static JSON checks**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_config`

Expected: all configuration tests PASS.

- [ ] **Step 6: Commit**

```bash
git add .gitignore lab/pyproject.toml lab/README.md lab/experiments lab/rules lab/src/voices_lab/{__init__,types,config}.py lab/tests/{__init__,test_config}.py
git commit -m "feat: freeze evolution one experiment contract"
```

### Task 2: Implement and independently test the 33-rule oracle

**Files:**
- Create: `lab/src/voices_lab/oracle.py`
- Create: `lab/tests/test_oracle.py`
- Create: `lab/fixtures/expected_33_lines.txt`

**Interfaces:**
- Consumes: `tuple[RuleSpec, ...]` from Task 1
- Produces: `compute_payload(rule: RuleSpec, sentence: str) -> str`, `compute_all(rules: tuple[RuleSpec, ...], sentence: str) -> tuple[str, ...]`, and `render_expected(lines: tuple[str, ...]) -> bytes`

- [ ] **Step 1: Write failing rule tests with independent expected values**

Pin all 33 payloads for the approved base sentence. Include independent assertions for the pilot-known values `ASCII_SUM=6594; MOD1024=450`, `CRC32(E7B36EC8)`, the supplied SHA-256 and Base64, 10 words, 69 total bytes, 60 non-space bytes, the compact JSON key order, one-based keyword indexes, `LONGEST_WORD=reflection; LENGTH=10`, and `LEVENSHTEIN(LETTERS,REVERSED)=44`.

- [ ] **Step 2: Add failing edge-case tests**

Exercise empty input, one word, repeated spaces, punctuation, mixed case, digits, ties for longest word, and ASCII boundary characters. Assert that `WORD`, `LETTER`, `VOWEL`, punctuation, title-case, alternating-case, and Leet definitions follow the spec exactly.

- [ ] **Step 3: Run oracle tests and verify failure**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_oracle`

Expected: FAIL because `voices_lab.oracle` is absent.

- [ ] **Step 4: Implement the oracle with a rule-ID dispatch table**

Use Python standard-library `base64`, `codecs`, `hashlib`, `json`, `re`, and `zlib`. Emit compact JSON with `separators=(",", ":")`; do not delegate any gold value to a model.

- [ ] **Step 5: Write and hash the 33-line golden fixture**

Generate `lab/fixtures/expected_33_lines.txt` with no terminal LF. In the test, assert its byte length and literal SHA-256 so later oracle drift fails loudly.

- [ ] **Step 6: Run the oracle suite**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_oracle`

Expected: all oracle and fixture tests PASS.

- [ ] **Step 7: Commit**

```bash
git add lab/src/voices_lab/oracle.py lab/tests/test_oracle.py lab/fixtures/expected_33_lines.txt
git commit -m "feat: add deterministic 33 voice oracle"
```

### Task 3: Render byte-frozen task prompts and envelopes

**Files:**
- Create: `lab/src/voices_lab/prompts.py`
- Create: `lab/tests/test_prompts.py`
- Create: `lab/fixtures/answers_present_raw.txt`
- Create: `lab/fixtures/answers_withheld_raw.txt`
- Create: `lab/fixtures/answers_present_instruction.txt`
- Create: `lab/fixtures/answers_withheld_instruction.txt`

**Interfaces:**
- Consumes: `ExperimentSpec`, `tuple[RuleSpec, ...]`, and oracle output from Tasks 1–2
- Produces: `render_task(experiment, rules, expected, mode: TaskMode) -> bytes` and `apply_envelope(task: bytes, envelope: Envelope) -> bytes`

- [ ] **Step 1: Add failing exact-byte prompt tests**

Assert the approved header text and section order; identical rule blocks across task modes; presence or absence of the reference-output block; no CR bytes; no terminal LF for raw tasks; no registry-specific system text; and exactly one final LF after `<|im_start|>assistant` for instruction envelopes.

- [ ] **Step 2: Run prompt tests and verify failure**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_prompts`

Expected: FAIL because the renderer and fixtures are absent.

- [ ] **Step 3: Implement the two renderers**

Build text from explicit line lists and join with `"\n"`; reject rule instructions or sentences containing CR/LF where the contract does not permit them. Treat the envelope bytes from the spec as a literal constant.

- [ ] **Step 4: Commit all four golden prompt fixtures and pin their SHA-256 values**

Generate each fixture through the renderer, inspect it, and add literal hash assertions to `test_prompts.py`. A changed rule instruction or whitespace byte must fail the test.

- [ ] **Step 5: Run prompt and oracle suites**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_oracle lab.tests.test_prompts`

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add lab/src/voices_lab/prompts.py lab/tests/test_prompts.py lab/fixtures/*raw.txt lab/fixtures/*instruction.txt
git commit -m "feat: freeze evolution one prompt bytes"
```

### Task 4: Implement the exact parser and scorer

**Files:**
- Modify: `lab/src/voices_lab/types.py`
- Create: `lab/src/voices_lab/scoring.py`
- Create: `lab/tests/test_scoring.py`

**Interfaces:**
- Consumes: raw response `bytes` and oracle lines from Task 2
- Produces: `ParsedLine`, `Score`, `parse_response(raw: bytes) -> ParsedResponse`, and `score_response(raw: bytes, expected: tuple[str, ...]) -> Score`

- [ ] **Step 1: Add failing perfect and malformed-response tests**

Assert the exact score object for a perfect response and for: missing label, duplicate label, out-of-order label, extra prose, leading whitespace, missing delimiter space, multiple `::` inside a payload, embedded label text, internal blank line, optional single terminal LF, extra terminal blank line, curly quotes, correct payload under the wrong label, truncation before `VOICE_33`, CRLF, and invalid UTF-8.

- [ ] **Step 2: Run scorer tests and verify failure**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_scoring`

Expected: FAIL because the parser/scorer is absent.

- [ ] **Step 3: Implement the frozen parser policy**

Use the exact anchored ASCII label expression from the spec. Decode UTF-8 strictly for diagnostics; an invalid response remains hashable and receives a structured `utf8_valid=false` score rather than crashing or being normalized.

- [ ] **Step 4: Implement exact and diagnostic metrics**

Exact response compares bytes. Exact-payload credit requires one recognized occurrence. Preserve duplicate, malformed, extra, first/last label, JSON-validity, structural, and stop-compliance fields separately.

- [ ] **Step 5: Run all local pure-function tests**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_config lab.tests.test_oracle lab.tests.test_prompts lab.tests.test_scoring`

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add lab/src/voices_lab/{types,scoring}.py lab/tests/test_scoring.py
git commit -m "feat: add byte exact voice scoring"
```

### Task 5: Resolve and build source-matched SmolLM2 deployments

**Files:**
- Create: `lab/scripts/prepare_models.py`
- Create: `lab/model_sources/evolution_1.json`
- Create: `lab/tests/test_prepare_models.py`

**Interfaces:**
- Consumes: six official repositories (`HuggingFaceTB/SmolLM2-{135M,360M,1.7B}` and their `-Instruct` partners), one resolved `ggml-org/llama.cpp` commit, iMac SSH target, and Ollama 0.40.19+
- Produces: `resolve_manifest(...) -> ModelSourceManifest`, `plan_build(manifest, free_bytes: int) -> tuple[BuildStep, ...]`, `execute_build(...) -> ModelInventory`, and committed source/converter/weight/Ollama hashes

- [ ] **Step 1: Add failing manifest and dry-run tests**

Use mocked Hugging Face and Git responses. Require six unique official repository IDs, immutable 40-hex source revisions, one converter commit for all six, Q8_0, expected weight type/size, source-file hashes, converted GGUF hash slots, and final Ollama digest slots.

- [ ] **Step 2: Add failing safety tests**

Assert that fewer than 12 GiB free stops before download; plans build one model at a time; every temporary path is a child of the unique `mkdtemp` directory; no step removes or overwrites a pre-existing Ollama model; failure preserves scratch and reports its exact path; successful cleanup targets only that scratch root.

- [ ] **Step 3: Run preparation tests and verify failure**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_prepare_models`

Expected: FAIL because the preparation tool is absent.

- [ ] **Step 4: Implement resolve and dry-run modes**

Resolve official repository revisions through the Hugging Face model API and the converter revision through Git. Write a canonical JSON manifest before downloading. `--dry-run` prints explicit remote commands and paths without mutating the iMac.

- [ ] **Step 5: Implement sequential remote builds**

For each manifest entry: create a uniquely named remote scratch directory; download the exact official revision; hash source weight files; convert to F16 GGUF with the single pinned converter; quantize to Q8_0; hash the GGUF; register under a new `voices-lab/e1-*` Ollama name; query `/api/show` and `/api/tags`; record the digest; then remove only that model's scratch after the receipt is durably copied locally. Never use a wildcard or broad directory as a cleanup target.

- [ ] **Step 6: Run unit tests and inspect the real dry-run**

Run:

```bash
PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_prepare_models
PYTHONPATH=lab/src python3 lab/scripts/prepare_models.py resolve --output lab/model_sources/evolution_1.json
PYTHONPATH=lab/src python3 lab/scripts/prepare_models.py dry-run --manifest lab/model_sources/evolution_1.json --ssh-host "$VOICES_LAB_SSH_TARGET"
```

Expected: tests PASS; manifest lists six official immutable revisions; dry-run is sequential and touches only new names and scratch paths.

- [ ] **Step 7: Commit the tool and resolved pre-build manifest**

```bash
git add lab/scripts/prepare_models.py lab/tests/test_prepare_models.py lab/model_sources/evolution_1.json
git commit -m "feat: add matched model preparation pipeline"
```

### Task 6: Add the managed SSH tunnel and Ollama adapter

**Files:**
- Create: `lab/src/voices_lab/transport.py`
- Create: `lab/src/voices_lab/ollama.py`
- Create: `lab/tests/test_transport.py`
- Create: `lab/tests/test_ollama.py`

**Interfaces:**
- Consumes: SSH target, remote port `11434`, expected `ModelInventory`, prompt bytes, and decoding settings
- Produces: `ManagedSshTunnel`, `OllamaClient.version()`, `OllamaClient.inventory()`, `OllamaClient.show(model)`, and `OllamaClient.generate(model, prompt, settings) -> GenerationResult`

- [ ] **Step 1: Write failing tunnel lifecycle tests**

Mock `subprocess.Popen` and sockets. Assert loopback-only forwarding, `BatchMode=yes`, `ExitOnForwardFailure=yes`, dynamic local port selection, readiness timeout, child shutdown on success/error, and no private-key material in exceptions.

- [ ] **Step 2: Write failing fake-server adapter tests**

Serve controlled `/api/version`, `/api/tags`, `/api/show`, and `/api/generate` responses. Pin request JSON: exact model, decoded UTF-8 prompt, `raw=true`, `stream=false`, and the four decoding controls. Test success, HTTP error, timeout, disconnect, malformed JSON, missing response text, and runtime identity mismatch.

- [ ] **Step 3: Run transport tests and verify failure**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_transport lab.tests.test_ollama`

Expected: FAIL because the transport and adapter are absent.

- [ ] **Step 4: Implement the tunnel and adapter with standard-library APIs**

Use `subprocess`, `socket`, and `urllib.request`. Preserve engine timings and token counts without mixing them with transport duration. Encode returned response text to UTF-8 strictly and retain the complete runtime JSON as metadata.

- [ ] **Step 5: Run transport tests**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_transport lab.tests.test_ollama`

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add lab/src/voices_lab/{transport,ollama}.py lab/tests/test_{transport,ollama}.py
git commit -m "feat: add secure ollama execution adapter"
```

### Task 7: Write immutable run bundles and SHA-256 receipts

**Files:**
- Create: `lab/src/voices_lab/artifacts.py`
- Create: `lab/src/voices_lab/sealing.py`
- Create: `lab/tests/test_artifacts.py`
- Create: `lab/tests/test_sealing.py`

**Interfaces:**
- Consumes: `RunCondition`, model/prompt/request/runtime/response/score records
- Produces: `ArtifactStore.write_completed(bundle) -> Path`, `ArtifactStore.inspect(run_id) -> RunState`, `seal_directory(path) -> Manifest`, and `verify_manifest(path) -> VerificationResult`

- [ ] **Step 1: Add failing atomic-write and resumption tests**

Assert writes occur under a same-parent temporary directory and become visible only after every file and receipt is durable; incomplete temporary directories are not completed runs; valid completed runs are skipped; invalid receipts fail hard; different bytes under one run ID are refused; and an interrupted batch preserves completed run hashes.

- [ ] **Step 2: Add failing sealing tests**

Pin canonical JSON serialization (`sort_keys=true`, compact separators, terminal LF), lexicographically sorted manifest paths, relative POSIX names, self-exclusion of `SHA256SUMS`, missing-file detection, changed-byte detection, and refusal to include credentials or forbidden host fields.

- [ ] **Step 3: Run artifact tests and verify failure**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_artifacts lab.tests.test_sealing`

Expected: FAIL because artifact modules are absent.

- [ ] **Step 4: Implement atomic bundles and verification**

Write `condition.json`, `model.json`, `prompt.txt`, `request.json`, `response.txt`, `runtime.json`, `score.json`, and `receipt.json`. Attempt records live outside completed run directories and contain error class, timestamps, retry number, and error hash—not secret arguments.

- [ ] **Step 5: Run artifact tests**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_artifacts lab.tests.test_sealing`

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add lab/src/voices_lab/{artifacts,sealing}.py lab/tests/test_{artifacts,sealing}.py
git commit -m "feat: add immutable laboratory receipts"
```

### Task 8: Enumerate and execute the 72-cell matrix

**Files:**
- Create: `lab/src/voices_lab/matrix.py`
- Create: `lab/src/voices_lab/runner.py`
- Create: `lab/src/voices_lab/cli.py`
- Create: `lab/src/voices_lab/__main__.py`
- Create: `lab/tests/test_matrix.py`
- Create: `lab/tests/test_runner.py`
- Create: `lab/tests/test_cli.py`

**Interfaces:**
- Consumes: contracts, prompts, scorer, model inventory, Ollama adapter, and artifact store from Tasks 1–7
- Produces: `enumerate_conditions(experiment, inventory) -> tuple[RunCondition, ...]`, `make_run_id(condition) -> str`, `Runner.run(condition) -> RunOutcome`, and CLI commands `validate-spec`, `generate-gold`, `inventory-models`, `dry-run`, `run`, `score`, `seal`, and `verify`

- [ ] **Step 1: Add failing matrix tests**

Assert exactly 72 unique conditions and IDs; 24 factor combinations with replicates `1..3`; deterministic sort order; exact model-slot pairing; and changed prompt/model/settings produce changed IDs.

- [ ] **Step 2: Add failing runner tests**

With a fake adapter, assert identity is rechecked immediately before generation; settings and prompt hashes match the condition; success writes one completed bundle; transport failures write attempts only; retries never alter a completed run; `--resume` skips verified runs; a stale digest blocks before inference; and `--max-runs=1` followed by `--resume` completes the next cell without changing the first hash.

- [ ] **Step 3: Add failing CLI contract tests**

Assert `dry-run --json` returns 72 records, invalid specs exit nonzero, no command exposes secrets, and destructive overwrite flags do not exist.

- [ ] **Step 4: Run matrix tests and verify failure**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_matrix lab.tests.test_runner lab.tests.test_cli`

Expected: FAIL because the matrix, runner, and CLI are absent.

- [ ] **Step 5: Implement enumeration, run IDs, execution, and command dispatch**

Derive run IDs from canonical condition JSON. The runner renders or loads the frozen prompt, validates the live model digest, starts timing, invokes generation, scores raw bytes, and passes one complete bundle to the artifact store.

- [ ] **Step 6: Run the complete software suite**

Run: `PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v`

Expected: all laboratory tests PASS.

- [ ] **Step 7: Commit**

```bash
git add lab/src/voices_lab/{matrix,runner,cli,__main__}.py lab/tests/test_{matrix,runner,cli}.py
git commit -m "feat: execute the evolution one matrix"
```

### Task 9: Generate condition summaries and adjudicate H1–H5

**Files:**
- Create: `lab/src/voices_lab/reporting.py`
- Create: `lab/tests/test_reporting.py`

**Interfaces:**
- Consumes: verified completed run records from Task 7 and hypothesis definitions from Task 1
- Produces: `summarize_conditions(records) -> tuple[ConditionSummary, ...]`, `adjudicate_hypotheses(summaries) -> tuple[HypothesisResult, ...]`, `render_results_jsonl(...) -> bytes`, and `render_report(...) -> str`

- [ ] **Step 1: Add failing repeatability and aggregation tests**

Cover three identical output hashes, one differing repeat, a blocked cell, metadata-only timing differences, engine-version mismatch, and host-fingerprint mismatch. Assert unstable/blocked conditions are not majority-collapsed or imputed.

- [ ] **Step 2: Add failing hypothesis tests**

Provide minimal synthetic complete matrices that yield `observed`, `mixed`, `not observed`, and `[PARTIAL]` for each H1–H5 rule. Assert the report includes paired differences and cell tables, not only categorical labels.

- [ ] **Step 3: Run reporting tests and verify failure**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_reporting`

Expected: FAIL because reporting is absent.

- [ ] **Step 4: Implement canonical summaries and report rendering**

Order rows by size, weight, task, envelope, and replicate. Use condition-level comparisons only after repeatability checks. Report pilot copy, answers-present, and answers-withheld terminology exactly as specified.

- [ ] **Step 5: Run the complete suite**

Run: `PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v`

Expected: all laboratory tests PASS.

- [ ] **Step 6: Commit**

```bash
git add lab/src/voices_lab/reporting.py lab/tests/test_reporting.py
git commit -m "feat: generate evolution one findings"
```

### Task 10: Build the matched models and run acceptance checks

**Files:**
- Modify: `lab/model_sources/evolution_1.json`
- Modify: `lab/README.md`
- Create: `lab/runs/evolution_1/**` (ignored)

**Interfaces:**
- Consumes: model-preparation and runner commands from Tasks 5–9
- Produces: six identity-locked Ollama deployments and the first verified real run bundles

- [ ] **Step 1: Re-run all tests before touching the model host**

Run:

```bash
PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v
python3 -m unittest -v
```

Expected: all lab and existing site tests PASS.

- [ ] **Step 2: Run the real preparation preflight**

Verify the SSH target, Ollama `0.40.19+`, at least 12 GiB free, six immutable source revisions, one converter commit, and unique new Ollama names. Stop if any preflight check fails.

- [ ] **Step 3: Build and register the six models sequentially**

Run the preparation command through the iMac SSH target. After each model, copy the source/toolchain/GGUF/Ollama receipt locally, verify it, and only then allow that model's unique scratch directory to be removed.

- [ ] **Step 4: Freeze and commit the completed identity manifest**

Inspect all six entries for source revision, source hashes, converter commit, converted GGUF SHA-256, Q8_0, parameters, runtime name, and Ollama digest.

```bash
git add lab/model_sources/evolution_1.json lab/README.md
git commit -m "chore: freeze evolution one model identities"
```

- [ ] **Step 5: Validate the experiment and enumerate exactly 72 cells**

Run:

```bash
PYTHONPATH=lab/src python3 -m voices_lab validate-spec
PYTHONPATH=lab/src python3 -m voices_lab generate-gold
PYTHONPATH=lab/src python3 -m voices_lab inventory-models --ssh-host "$VOICES_LAB_SSH_TARGET"
PYTHONPATH=lab/src python3 -m voices_lab dry-run --json
```

Expected: spec and prompt hashes match fixtures; all six live digests match the committed manifest; dry-run reports 72 unique cells.

- [ ] **Step 6: Execute one real 135M smoke cell**

Run with an explicit condition filter and `--max-runs=1`. Verify the eight required run files, receipt hashes, raw prompt bytes, response bytes, runtime identity, and score.

- [ ] **Step 7: Prove real resumption**

Record the smoke run's manifest hash, rerun with `--resume --max-runs=1`, and verify the first run was skipped and its hash is unchanged while one new cell completed.

- [ ] **Step 8: Record acceptance evidence**

Update `lab/README.md` with the exact successful commands and current experiment status only; do not yet claim the 72-run study is complete.

### Task 11: Execute, seal, publish, and independently verify Evolution 1

**Files:**
- Create: `lab/published/evolution_1/experiment.json`
- Create: `lab/published/evolution_1/model_sources.json`
- Create: `lab/published/evolution_1/runs/**`
- Create: `lab/published/evolution_1/results.jsonl`
- Create: `lab/published/evolution_1/report.md`
- Create: `lab/published/evolution_1/SHA256SUMS`
- Modify: `lab/README.md`
- Modify: `README.md`
- Modify: `index.html`
- Modify: `tests/test_site.py`

**Interfaces:**
- Consumes: verified runner, six matched models, and acceptance evidence from Task 10
- Produces: a sealed 72-run bundle, generated findings, a minimal public laboratory index update, GitHub commit, and deployed Vercel evidence routes

- [ ] **Step 1: Run the full matrix with resumption enabled**

Run: `PYTHONPATH=lab/src python3 -m voices_lab run --experiment lab/experiments/evolution_1.json --ssh-host "$VOICES_LAB_SSH_TARGET" --resume`

Expected: 72 verified completed runs, zero unclassified cells, and any transient transport attempts stored outside model scores.

- [ ] **Step 2: Generate and inspect the report before sealing**

Run the `score` and `report` commands. Independently recompute run count, factor counts, condition repeatability, exact-response totals, exact-payload totals, and H1–H5 inputs with a separate short verification command. The two summaries must agree byte-for-byte on counts.

- [ ] **Step 3: Seal the publishable bundle**

Copy verified run bundles into `lab/published/evolution_1/`, generate canonical `results.jsonl` and `report.md`, write `SHA256SUMS`, and run `verify`. Refuse publication if any cell is missing, any receipt fails, or live result counts disagree with the report.

- [ ] **Step 4: Add failing publication-route tests**

Require the Evolution 1 report, experiment spec, model manifest, result stream, and manifest to exist and return HTTP 200. Verify the new manifest against repository bytes and require the index copy to use only report-derived counts/statuses.

- [ ] **Step 5: Add the minimal laboratory index entry**

Update `index.html` with one evidence-first Evolution 1 section linking directly to the generated report and sealed files. Do not add career copy, speculative mechanism language, or a marketing redesign.

- [ ] **Step 6: Run full local verification**

Run:

```bash
PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v
python3 -m unittest -v
cd lab/published/evolution_1 && shasum -a 256 -c SHA256SUMS
```

Expected: all tests PASS and every published hash reports `OK`.

- [ ] **Step 7: Review the complete branch diff and commit the study**

Confirm no credentials, serial numbers, scratch paths, unsealed partial runs, unsupported claims, or unrelated changes are present.

```bash
git add lab/published/evolution_1 lab/README.md README.md index.html tests/test_site.py
git commit -m "feat: publish 33 voices evolution one results"
```

- [ ] **Step 8: Obtain an independent whole-branch review**

The reviewer checks the approved spec, this plan, source code, model identities, all 72 receipts, generated report, and site diff. Resolve every material finding before release.

- [ ] **Step 9: Publish GitHub and Vercel from the reviewed commit**

Update `Jennaleighwilder/33-Voices-` main through the connected GitHub account, deploy the same commit to the existing `33-voices-evidence` Vercel project under `jenniferleighwilder-5338s-projects`, and leave unrelated repositories/projects untouched.

- [ ] **Step 10: Verify the public result**

From a fresh public clone, run both test suites and the Evolution 1 manifest check. Over HTTP, verify the root page, report, experiment JSON, model manifest, results JSONL, and `SHA256SUMS`; verify Vercel reports `READY` and inspect runtime/build errors. Report `[VERIFIED]`, `[PARTIAL]`, or `[BLOCKED]` with exact evidence.

## Plan Self-Review

- **Spec coverage:** Tasks 1–4 freeze the scientific stimulus and scoring; Tasks 5–6 establish matched model identity and execution; Tasks 7–9 implement custody, resumption, and reporting; Tasks 10–11 execute every acceptance requirement, seal results, and publish them. No approved spec section is left without an owning task.
- **Step scan:** Every action produces a checkable test, artifact, command result, or commit. Model execution is separated from software implementation so infrastructure failure cannot masquerade as a code result.
- **Type consistency:** The plan uses `RuleSpec`, `ExperimentSpec`, `ModelInventory`, `RunCondition`, `GenerationResult`, `Score`, `ArtifactStore`, `ConditionSummary`, and `HypothesisResult` consistently from their producing task onward.
- **Review focus coverage:** Malformed bytes are tested in Task 4; identity drift in Tasks 5, 6, and 8; interruption and collision in Tasks 7–8; transport failures in Task 6; disk and cleanup bounds in Task 5.
- **Proportion:** Exact scientific values live in the approved spec; the plan names interfaces, tests, and commands without duplicating implementation bodies.

