# 33 Voices Laboratory Evolution 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build, execute, seal, publish, and independently verify the staged Evolution 2 transfer study defined in the approved design.

**Architecture:** Keep Evolution 1 byte-compatible and add a versioned `voices_lab.evolution2` package for v2 contracts, prompts, matrices, selection, execution, reporting, and publication. Stage A produces an immutable manifest and deterministic selection receipt; Stage B reuses Stage A conditions through verified references, creates only missing runs, and is sealed under nested and root manifests.

**Tech Stack:** Python 3.11+ standard library, `unittest`, JSON, Ollama HTTP API, SSH, official Hugging Face weights, pinned `llama.cpp`, GGUF Q8_0, static HTML, GitHub, Vercel.

**Spec:** `docs/superpowers/specs/2026-12-01-33-voices-lab-evolution-2-design.md`

## Global Constraints

- Do not change any byte under `lab/published/evolution_1/` or `evidence/`.
- Use only the six official repositories and exact small/medium family pairings named in the spec; no post-output substitution.
- Freeze source revisions, source hashes, converter commit, GGUF hashes, Ollama digests, parameter counts, templates, default stops, engine version, and authenticated execution-body fingerprint before the first scored run.
- Use Q8_0 for all six models, temperature `0`, seed `33`, `num_predict=2048`, `num_ctx=16384`, streaming off, external tools off, and three replicates.
- Store exact UTF-8/LF task bytes with no terminal LF; use Ollama native templates with `raw: false` and do not claim the unobserved post-template byte stream was archived.
- Preserve completed runs immutably; retries write attempt records outside completed run directories.
- Never impute missing cells, collapse unstable repeats by majority, or rewrite a sealed Stage A after selection.
- Keep credentials, raw hostnames, IP addresses, SSH arguments, scratch paths, and secret material out of portable records.
- All public claims must be regenerated from receipt-verified response bytes and sealed metadata.

## Review Focus

- Target-answer leakage: direct, scaffold, and one-shot target blocks must contain no target oracle payload; Task 3 pins this for every target.
- Native-template drift: a changed registered template, stops, model digest, engine version, or execution-body fingerprint must block generation; Tasks 5 and 9 pin it.
- Adaptive reuse: the 18 reused Stage A conditions must remain Stage A runs and appear only as verified Stage B references; Tasks 4 and 8 pin counts and hashes.
- Incomplete selection: unavailable or unstable small-tier cells must block that family even when medium is present; Tasks 4 and 7 pin selection and dependent statuses.
- Nested-manifest tampering: changing Stage A, selection, a Stage B reference, or either nested manifest must fail root verification; Task 8 pins each mutation.

---

### Task 1: Versioned Evolution 2 Contracts

**Files:**
- Create: `lab/src/voices_lab/evolution2/__init__.py`
- Create: `lab/src/voices_lab/evolution2/types.py`
- Create: `lab/src/voices_lab/evolution2/config.py`
- Create: `lab/experiments/evolution_2.json`
- Create: `lab/sentences/evolution_2.json`
- Create: `lab/rules/voices_v2.json`
- Create: `lab/tests/test_e2_config.py`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: v1 `RuleSpec`, `DecodingSpec`, canonical JSON conventions, and the approved spec.
- Produces: `SentenceSpecV2`, `ModelSlotV2`, `ExperimentSpecV2`, `RunConditionV2`, `ConditionReferenceV2`, `SelectionDecisionV2`; `load_experiment_v2(path)`, `load_sentences_v2(path)`, `load_rules_v2(path)`, and `validate_contract_v2(experiment, sentences, rules_v1, rules_v2)`.

- [ ] **Step 1: Write failing contract tests**

Add tests named `test_frozen_experiment_has_six_official_slots_and_exact_controls`, `test_sentence_set_has_one_example_and_five_valid_targets`, `test_v2_catalog_replaces_only_rules_28_and_30`, and `test_unknown_keys_duplicate_ids_and_invalid_ascii_are_rejected`. Assert exact repository IDs, tiers, runtime names, prompt modes, decoding values, sentences, rule IDs, and schemas from the spec.

- [ ] **Step 2: Run the contract tests and verify RED**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_config`

Expected: FAIL because the v2 package and frozen JSON files do not exist.

- [ ] **Step 3: Implement the immutable types, strict loaders, and frozen JSON contracts**

Keep v1 dataclasses and loaders unchanged. `RunConditionV2` fields are exactly `experiment_id`, `stage`, `model_slot_id`, `sentence_id`, `rule_catalog`, `prompt_mode`, and `replicate`. Reject unknown keys, duplicate IDs, non-ASCII sentences, wrong repeat counts, unapproved prompt modes, and any model matrix other than three named families with small/medium tiers.

- [ ] **Step 4: Run contract and v1 regression tests**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_config lab.tests.test_config`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add .gitignore lab/experiments/evolution_2.json lab/sentences/evolution_2.json lab/rules/voices_v2.json lab/src/voices_lab/evolution2 lab/tests/test_e2_config.py
git commit -m "Add Evolution 2 experiment contracts"
```

### Task 2: V2 Oracle and Hand-Checked Gold Fixtures

**Files:**
- Create: `lab/src/voices_lab/evolution2/oracle.py`
- Create: `lab/fixtures/evolution_2/W01_expected.txt`
- Create: `lab/fixtures/evolution_2/T01_expected.txt`
- Create: `lab/fixtures/evolution_2/T02_expected.txt`
- Create: `lab/fixtures/evolution_2/T03_expected.txt`
- Create: `lab/fixtures/evolution_2/T04_expected.txt`
- Create: `lab/fixtures/evolution_2/T05_expected.txt`
- Create: `lab/tests/test_e2_oracle.py`

**Interfaces:**
- Consumes: `load_rules_v2`, `load_sentences_v2`, and reusable v1 oracle functions for unchanged rule IDs.
- Produces: `compute_payload_v2(rule: RuleSpec, sentence: str) -> str`, `compute_all_v2(rules, sentence) -> tuple[str, ...]`, and `expected_by_sentence(rules, sentences) -> dict[str, tuple[str, ...]]`.

- [ ] **Step 1: Write failing oracle tests with literal expectations**

Test all 33 outputs for W01 and T01–T05 against literal committed tuples. Separately assert T01 rule 28 is `{"word":"four","indexes":[1,5]}`, T02 rule 28 finds `signal`, T04 rule 30 uses words 1–2/4/6/final, every output has labels 01–33 once, and sentences with no or multiple repeated candidates are rejected by the v2 structured rule.

- [ ] **Step 2: Run oracle tests and verify RED**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_oracle`

Expected: FAIL because the v2 oracle and fixtures do not exist.

- [ ] **Step 3: Implement only the two new transformations and delegate the other 31 rule IDs to the v1 oracle**

`repeated_word_indexes` selects the first repeated case-insensitive word in encounter order and emits compact JSON. `generic_positional_parse` lowercases the specified word positions and emits compact JSON with key order `head`, `pivot`, `tail`.

- [ ] **Step 4: Write and independently inspect all six gold fixtures**

Generate with `compute_all_v2`, compare every line with the literal test tuples, require exactly 32 LF bytes and no terminal LF, then save the verified bytes under `lab/fixtures/evolution_2/`.

- [ ] **Step 5: Run v2 and v1 oracle suites**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_oracle lab.tests.test_oracle`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add lab/src/voices_lab/evolution2/oracle.py lab/fixtures/evolution_2 lab/tests/test_e2_oracle.py
git commit -m "Add Evolution 2 transfer oracle"
```

### Task 3: Leak-Free Prompt Modes and Score Metadata

**Files:**
- Create: `lab/src/voices_lab/evolution2/prompts.py`
- Create: `lab/src/voices_lab/evolution2/scoring.py`
- Create: `lab/fixtures/evolution_2/prompts/`
- Create: `lab/tests/test_e2_prompts.py`
- Create: `lab/tests/test_e2_scoring.py`

**Interfaces:**
- Consumes: v2 contracts, `expected_by_sentence`, v1 `score_response`, and `voices-lab.score.v2` parser policy.
- Produces: `render_task_v2(experiment, rules, sentences, sentence_id, prompt_mode, expected) -> bytes` and `score_response_v2(raw, expected, *, sentence_id, rule_catalog_sha256, prompt_mode) -> dict[str, object]`.

- [ ] **Step 1: Write failing prompt and score tests**

Pin exact section order for all four modes. For every T01–T05 direct/scaffold/one-shot prompt, assert the target's complete expected lines and each target payload are absent. Assert scaffold contains exactly 33 empty `VOICE_XX::` prefixes, one-shot contains W01 output before the target separator, copy contains only the target reference, all task bytes are UTF-8/LF with no terminal LF, and score metadata records the exact four provenance fields.

- [ ] **Step 2: Run prompt/scoring tests and verify RED**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_prompts lab.tests.test_e2_scoring`

Expected: FAIL because v2 renderers are missing.

- [ ] **Step 3: Implement the four byte-stable renderers and v2 score wrapper**

Use no family-specific envelope here. The output is the exact task bytes sent to Ollama before its registered native template. Preserve the v1 parser and byte-exact metrics.

- [ ] **Step 4: Create golden prompt fixtures for W01/T01 representative modes**

Pin file lengths and SHA-256 hashes in tests after the leak assertions pass. Do not create fixtures for target-leaking variants.

- [ ] **Step 5: Run prompt, scoring, and v1 regression suites**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_prompts lab.tests.test_e2_scoring lab.tests.test_prompts lab.tests.test_scoring`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add lab/src/voices_lab/evolution2/prompts.py lab/src/voices_lab/evolution2/scoring.py lab/fixtures/evolution_2/prompts lab/tests/test_e2_prompts.py lab/tests/test_e2_scoring.py
git commit -m "Add Evolution 2 prompt modes"
```

### Task 4: Stage Matrices, Boundary Selection, and Reuse References

**Files:**
- Create: `lab/src/voices_lab/evolution2/matrix.py`
- Create: `lab/src/voices_lab/evolution2/selection.py`
- Create: `lab/tests/test_e2_matrix.py`
- Create: `lab/tests/test_e2_selection.py`

**Interfaces:**
- Consumes: `RunConditionV2`, verified model identities, task hashes, Stage A run records, and the frozen selection thresholds.
- Produces: `enumerate_stage_a(experiment, inventory) -> tuple[RunConditionV2, ...]`, `select_boundaries(experiment, records) -> tuple[SelectionDecisionV2, ...]`, `enumerate_stage_b(experiment, selections) -> tuple[RunConditionV2, ...]`, `make_run_id_v2(...) -> str`, and `build_stage_b_references(...) -> tuple[ConditionReferenceV2, ...]`.

- [ ] **Step 1: Write failing enumeration, selection, and reference tests**

Assert 72 unique Stage A conditions; 180 semantic Stage B conditions for three selected families; 18 reusable T01 copy/direct replicate conditions; 162 new Stage B executions; 234 maximum unique runs. Pin small-pass, small-fail/medium-pass, unavailable-small, unstable-small, unavailable-medium, and small-pass/medium-unavailable selection outcomes. Assert references retain Stage A run IDs and contain receipt, response, and score hashes.

- [ ] **Step 2: Run matrix tests and verify RED**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_matrix lab.tests.test_e2_selection`

Expected: FAIL because enumeration and selection do not exist.

- [ ] **Step 3: Implement deterministic ordering and content-addressed v2 run IDs**

Run identity includes the complete condition, task-prompt SHA-256, model-identity SHA-256, decoding-settings SHA-256, native-template SHA-256, and default-stop SHA-256.

- [ ] **Step 4: Implement selection and reference validation**

Reject duplicate conditions, unverified receipts, wrong prompt modes, threshold drift, changed source hashes, cross-family substitutions, and any reference whose semantic Stage B condition does not match its Stage A source except for `stage`.

- [ ] **Step 5: Run v2 and v1 matrix tests**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_matrix lab.tests.test_e2_selection lab.tests.test_matrix`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add lab/src/voices_lab/evolution2/matrix.py lab/src/voices_lab/evolution2/selection.py lab/tests/test_e2_matrix.py lab/tests/test_e2_selection.py
git commit -m "Add Evolution 2 staged matrices"
```

### Task 5: Native-Template Adapter and Immutable V2 Runner

**Files:**
- Modify: `lab/src/voices_lab/ollama.py`
- Modify: `lab/src/voices_lab/artifacts.py`
- Create: `lab/src/voices_lab/evolution2/runner.py`
- Create: `lab/tests/test_e2_ollama.py`
- Create: `lab/tests/test_e2_runner.py`
- Modify: `lab/tests/test_artifacts.py`

**Interfaces:**
- Consumes: task bytes, `RunConditionV2`, model identity including template/stops hashes, v2 run IDs, score wrapper, `ArtifactStore`, and `OllamaClient`.
- Produces: `OllamaClient.generate_native(model, task, settings) -> GenerationResult`, `CompletedRunBundleV2`, and `RunnerV2.run/run_batch` with v1-equivalent immutable resume semantics.

- [ ] **Step 1: Write failing adapter and runner tests**

Assert native generation sends `raw: false`, never sends tools, preserves `stream: false`, fixed decoding, and model identity. Assert generation blocks before request when the live digest, registered template bytes/hash, default stops, engine version, or execution fingerprint differs. Assert successful bundles store task bytes, complete request JSON, model/template provenance, response bytes, score metadata, and a receipt written last.

- [ ] **Step 2: Run adapter/runner tests and verify RED**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_ollama lab.tests.test_e2_runner`

Expected: FAIL because `generate_native` and `RunnerV2` are missing.

- [ ] **Step 3: Add the native generation path without changing v1 `generate`**

Require affirmative `done: true`, valid UTF-8 JSON, matching runtime model, and no response-body leakage in transport/protocol errors.

- [ ] **Step 4: Generalize artifact condition typing without changing receipt bytes or schemas**

Allow either v1 or v2 frozen condition dataclasses. Keep the eight-file bundle, atomic same-parent rename, receipt-last behavior, collision refusal, and attempt-record privacy unchanged.

- [ ] **Step 5: Implement RunnerV2 identity recheck and immutable resume**

Recheck the complete live model identity immediately before every generation. A failed identity or protocol check writes an attempt only and makes the batch exit nonzero.

- [ ] **Step 6: Run all adapter, runner, artifact, and v1 regression tests**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_ollama lab.tests.test_e2_runner lab.tests.test_ollama lab.tests.test_runner lab.tests.test_artifacts`

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add lab/src/voices_lab/ollama.py lab/src/voices_lab/artifacts.py lab/src/voices_lab/evolution2/runner.py lab/tests/test_e2_ollama.py lab/tests/test_e2_runner.py lab/tests/test_artifacts.py
git commit -m "Add native-template Evolution 2 runner"
```

### Task 6: Six-Model Source Resolution and Safe Build Panel

**Files:**
- Modify: `lab/scripts/prepare_models.py`
- Create: `lab/tests/test_e2_prepare_models.py`
- Create during execution: `lab/model_sources/evolution_2.json`
- Create during execution: `lab/model_sources/evolution_2.execution.json`

**Interfaces:**
- Consumes: official repository panel from `ExperimentSpecV2`, existing safe remote build pipeline, pinned converter, and operator-supplied SSH/scratch values.
- Produces: `resolve_manifest_for_panel(panel)`, panel-aware build planning/execution, six durable model receipts, a completed manifest, and dated execution metadata.

- [ ] **Step 1: Write failing panel and safety tests**

Assert exact six repository/slot/runtime triples, Q8_0 conversion, exclusion of unused weight formats, minimum disk preflight sized to the largest source plus conversion overhead, refusal of nonofficial slots, refusal of pre-existing runtime names, template/default-stop capture, converter checkout validation, receipt-before-cleanup, and guarded cleanup limited to an owned non-symlink official child.

- [ ] **Step 2: Run preparation tests and verify RED**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_prepare_models`

Expected: FAIL because the build script only supports Evolution 1.

- [ ] **Step 3: Parameterize the existing safe pipeline by an explicit frozen panel**

Preserve every Evolution 1 default and test. Add `--panel evolution_2` and require the experiment file for that panel. Do not duplicate or weaken cleanup guards.

- [ ] **Step 4: Run all model-preparation tests**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_prepare_models lab.tests.test_prepare_models`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add lab/scripts/prepare_models.py lab/tests/test_e2_prepare_models.py
git commit -m "Extend model preparation for Evolution 2"
```

### Task 7: V2 Condition Summaries and Frozen Hypothesis Adjudication

**Files:**
- Create: `lab/src/voices_lab/evolution2/reporting.py`
- Create: `lab/tests/test_e2_reporting.py`

**Interfaces:**
- Consumes: receipt-verified run records, references, selections, model metadata, sentences, and the frozen H1–H5 rules.
- Produces: `summarize_conditions_v2(records, references)`, `adjudicate_hypotheses_v2(summaries, selections)`, `render_results_jsonl_v2(...)`, and `render_report_v2(...)`.

- [ ] **Step 1: Write failing reporting tests for every status branch**

Pin repeatable, unstable, blocked, and referenced summaries. For H1–H4 test observed, not-observed, mixed, partial, and blocked sets. For H5 test the existential four-of-five rule, complete failure, partial unresolved cells, and no-evaluable-cell block. Assert all available paired differences remain in partial reports.

- [ ] **Step 2: Run reporting tests and verify RED**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_reporting`

Expected: FAIL because v2 reporting does not exist.

- [ ] **Step 3: Implement v2 summaries and exact adjudication tables**

Report exact run/reference counts, family/tier/sentence/mode cells, selection source hashes, per-rule-family accuracy, copy gap, scaffold changes, one-shot changes, and all unstable replicate outcomes. Use no causal mechanism language.

- [ ] **Step 4: Run v2 and v1 reporting suites**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_reporting lab.tests.test_reporting`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add lab/src/voices_lab/evolution2/reporting.py lab/tests/test_e2_reporting.py
git commit -m "Add Evolution 2 reporting"
```

### Task 8: Evolution 2 CLI, Nested Sealing, and Publication Verification

**Files:**
- Create: `lab/src/voices_lab/evolution2/cli.py`
- Create: `lab/src/voices_lab/evolution2/__main__.py`
- Create: `lab/src/voices_lab/evolution2/publication.py`
- Create: `lab/tests/test_e2_cli.py`
- Create: `lab/tests/test_e2_publication.py`
- Modify: `lab/src/voices_lab/sealing.py`
- Modify: `lab/README.md`

**Interfaces:**
- Consumes: all Tasks 1–7 interfaces, v1 sealing primitives, nested publication layout, and operator-supplied connection values.
- Produces commands `validate-spec`, `generate-gold`, `inventory-models`, `dry-run`, `run`, `report-stage-a`, `seal-stage-a`, `select`, `report-stage-b`, `seal-stage-b`, `publish`, and `verify` under `python3 -m voices_lab.evolution2`.

- [ ] **Step 1: Write failing CLI and nested-publication tests**

Assert exact command set, 72 Stage A records, 180 Stage B semantic references, nonzero exit on failed required runs, stage-order enforcement, selection refusal before Stage A seal, and publication refusal for wrong counts. Mutate a Stage A run, Stage A manifest, selection file, Stage B run, reference, and Stage B manifest independently and assert root verification fails each time.

- [ ] **Step 2: Run CLI/publication tests and verify RED**

Run: `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_e2_cli lab.tests.test_e2_publication`

Expected: FAIL because the v2 CLI and nested verifier are missing.

- [ ] **Step 3: Implement stage commands and nested manifests**

`selection.json` stores `stage_a_manifest_sha256`; Stage B metadata stores `selection_sha256`; root sealing includes both nested manifests and all publication files except root `SHA256SUMS`. Verification checks nested dependencies before root bytes.

- [ ] **Step 4: Implement publication generation from verified bytes only**

Copy verified run bundles, preserve Stage A run IDs, write Stage B references instead of duplicate runs, generate stage and combined results/reports, reject secrets/private fields, and refuse any unexpected file.

- [ ] **Step 5: Run all laboratory tests**

Run: `PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v`

Expected: PASS, including all 103 Evolution 1 tests.

- [ ] **Step 6: Commit**

```bash
git add lab/src/voices_lab/evolution2 lab/src/voices_lab/sealing.py lab/tests/test_e2_cli.py lab/tests/test_e2_publication.py lab/README.md
git commit -m "Add Evolution 2 publication workflow"
```

### Task 9: Freeze Sources and Build the Six-Model Panel

**Files:**
- Create: `lab/model_sources/evolution_2.json`
- Create: `lab/model_sources/evolution_2.execution.json`
- Create under ignored run root: `lab/runs/evolution_2/model_receipts/`

**Interfaces:**
- Consumes: Task 6 build pipeline, exact official panel, authenticated execution body, and operator-supplied environment values.
- Produces: completed source manifest and six durable build receipts accepted by v2 inventory validation.

- [ ] **Step 1: Run the full local regression gate before external mutation**

Run: `PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v && python3 -m unittest -v`

Expected: PASS.

- [ ] **Step 2: Resolve and inspect immutable source revisions before download**

Run: `python3 lab/scripts/prepare_models.py resolve --panel evolution_2 --experiment lab/experiments/evolution_2.json --manifest lab/model_sources/evolution_2.json`

Expected: six exact slots, official repository IDs, hashed safetensors only, one converter commit, blank runtime digests, and no credentials.

- [ ] **Step 3: Dry-run the remote build and verify capacity/safety commands**

Run with operator-supplied values: `python3 lab/scripts/prepare_models.py dry-run --panel evolution_2 --manifest lab/model_sources/evolution_2.json --scratch-root "$MODEL_BUILD_SCRATCH"`

Expected: sequential six-model plan, Q8_0, receipt-before-cleanup, guarded exact-child cleanup, and no existing-model deletion.

- [ ] **Step 4: Build or resume all six models**

Run: `python3 lab/scripts/prepare_models.py resume --panel evolution_2 --manifest lab/model_sources/evolution_2.json --ssh-host "$VOICES_LAB_SSH_TARGET" --receipts-dir lab/runs/evolution_2/model_receipts --completed-manifest lab/model_sources/evolution_2.json --scratch-root "$MODEL_BUILD_SCRATCH"`

Expected: six validated receipts, matching live Ollama digests, parameter/template/stops capture, and cleanup only after each local receipt is durable.

- [ ] **Step 5: Capture pre-run execution identity and revalidate live inventory**

Write `evolution_2.execution.json` with the authenticated server-key fingerprint, engine version, observation time, manifest hash, and six slot/digest pairs. Exclude aliases, hosts, IPs, SSH arguments, and scratch paths.

- [ ] **Step 6: Commit the completed pre-run freeze**

```bash
git add lab/model_sources/evolution_2.json lab/model_sources/evolution_2.execution.json
git commit -m "Freeze Evolution 2 model identities"
```

### Task 10: Execute and Seal Stage A, Then Select Boundaries

**Files:**
- Create under ignored root: `lab/runs/evolution_2/stage_a/`
- Create during publication: `lab/published/evolution_2/stage_a/`
- Create during publication: `lab/published/evolution_2/selection.json`

**Interfaces:**
- Consumes: completed panel, v2 CLI, 72-condition matrix, immutable store, and Stage A publication gate.
- Produces: 72 verified runs or explicit classified attempts, Stage A nested manifest, and three deterministic selection decisions or exact blocked families.

- [ ] **Step 1: Validate contracts, gold bytes, inventory, and dry-run counts**

Run the v2 commands `validate-spec`, `generate-gold`, `inventory-models`, and `dry-run --stage stage_a --json`. Assert exactly 72 unique run IDs and no private connection data.

- [ ] **Step 2: Execute one explicit smoke cell and verify its receipt**

Run one T01/direct/small-Llama replicate with `--max-runs 1`. Verify eight bundle files, receipt-last hashes, `raw:false`, correct template hash, no target leakage, affirmative runtime completion, and exact score provenance.

- [ ] **Step 3: Exercise resume without changing the smoke bundle**

Record all smoke hashes, run `--resume --max-runs 1`, confirm the first is skipped, the next condition completes, and every smoke hash is unchanged.

- [ ] **Step 4: Complete all Stage A runs**

Run: `PYTHONPATH=lab/src python3 -m voices_lab.evolution2 run --stage stage_a --ssh-host "$VOICES_LAB_SSH_TARGET" --resume`

Expected: nonzero on any unresolved required attempt; otherwise 72 receipt-verified runs.

- [ ] **Step 5: Generate, inspect, and seal Stage A**

Run `report-stage-a` then `seal-stage-a`. Verify run counts, repeatability classifications, copy/direct pairs, source identities, and the nested manifest.

- [ ] **Step 6: Generate and verify the frozen selection receipt**

Run `select`; recompute decisions from Stage A bytes; verify `stage_a_manifest_sha256`, thresholds, source run/receipt/response/score hashes, and family outcomes before Stage B.

- [ ] **Step 7: Commit the sealed Stage A and selection records**

```bash
git add lab/published/evolution_2/stage_a lab/published/evolution_2/selection.json
git commit -m "Publish Evolution 2 Stage A selection"
```

### Task 11: Execute Stage B and Produce the Combined Sealed Study

**Files:**
- Create under ignored root: `lab/runs/evolution_2/stage_b/`
- Create: `lab/published/evolution_2/stage_b/`
- Create: `lab/published/evolution_2/experiment.json`
- Create: `lab/published/evolution_2/sentences.json`
- Create: `lab/published/evolution_2/rules/voices_v1.json`
- Create: `lab/published/evolution_2/rules/voices_v2.json`
- Create: `lab/published/evolution_2/model_sources.json`
- Create: `lab/published/evolution_2/execution_identity.json`
- Create: `lab/published/evolution_2/results.jsonl`
- Create: `lab/published/evolution_2/report.md`
- Create: `lab/published/evolution_2/SHA256SUMS`
- Modify: `index.html`
- Modify: `tests/test_site.py`

**Interfaces:**
- Consumes: sealed Stage A, selection receipt, selected models, 180 semantic Stage B conditions, and 18 verified references.
- Produces: at most 162 new runs, `references.json`, nested Stage B seal, combined report/results, root seal, and the site chapter.

- [ ] **Step 1: Dry-run Stage B and verify reuse/new-execution counts**

Run `dry-run --stage stage_b --json`. Assert 180 semantic conditions, 18 Stage A references, 162 new run IDs, and no reference/source hash mismatch.

- [ ] **Step 2: Execute one non-reused one-shot smoke cell and verify no target leakage**

Check task ordering, W01 answer presence, target answer absence, native-template request, score metadata, and receipt.

- [ ] **Step 3: Complete all new Stage B runs with immutable resume**

Run: `PYTHONPATH=lab/src python3 -m voices_lab.evolution2 run --stage stage_b --ssh-host "$VOICES_LAB_SSH_TARGET" --resume`

Expected: every required unblocked condition completes or the command exits nonzero with classified attempt records.

- [ ] **Step 4: Generate and seal Stage B, then generate the combined publication**

Run `report-stage-b`, `seal-stage-b`, and `publish`. Verify nested dependencies, 18 reference records, combined condition counts, exact H1–H5 tables, model provenance, absence of forbidden fields, and root manifest coverage.

- [ ] **Step 5: Add the evidence-derived site chapter and run all tests**

Before implementation, add failing site assertions for an `evolution-two` navigation target; public links for report, experiment, sentences, selection, model sources, results, both rule catalogs, both nested manifests, and the root manifest; HTTP 200 for each route; and exact study counts and H1–H5 statuses parsed from the generated report. Then implement the additive chapter without altering Evolution 1.

Run: `PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v && python3 -m unittest -v`

Expected: all Evolution 1 and Evolution 2 laboratory/site/archive tests PASS.

- [ ] **Step 6: Verify every manifest independently**

Run the v2 `verify` command, then `shasum -a 256 -c` in Stage A, Stage B, and root publication directories. Also reverify `lab/published/evolution_1/SHA256SUMS`.

- [ ] **Step 7: Commit the complete study and site chapter**

```bash
git add lab/published/evolution_2 index.html tests/test_site.py lab/README.md
git commit -m "Publish 33 Voices laboratory Evolution 2"
```

### Task 12: Whole-Branch Review and Public Release Verification

**Files:**
- Modify only if the required single review fix pass identifies defects.

**Interfaces:**
- Consumes: complete branch, sealed study, site, GitHub, and Vercel project `33-voices-evidence` under team `jenniferleighwilder-5338s-projects`.
- Produces: reviewed public GitHub commit and READY Vercel deployment with end-to-end evidence.

- [ ] **Step 1: Run the full pre-review verification gate**

Run all laboratory and site tests, both publication verifiers, all three Evolution 2 manifests, the Evolution 1 manifest, `git diff --check`, and a forbidden-private-field scan.

- [ ] **Step 2: Request one fresh whole-branch review**

Review the entire diff from the approved design commit through the final study. Require findings ordered by severity and grounded in exact files/tests. Perform at most one fix pass, then rerun the complete gate.

- [ ] **Step 3: Push the exact tested commit to public GitHub `main`**

Fetch first, require a fast-forward, push without force, fetch again, and assert `origin/main` equals the tested HEAD.

- [ ] **Step 4: Verify from a fresh public clone**

Run every lab/site test and manifest check from a new `mktemp -d` clone. Confirm repository visibility is public and raw report routes return HTTP 200.

- [ ] **Step 5: Verify the exact Vercel production deployment**

Require project `33-voices-evidence`, production target, `READY`, exact GitHub commit SHA, completed build log, and no runtime errors. Over unauthenticated HTTP verify the root, report, experiment, sentences, selection, model sources, results, both rule catalogs, Stage A manifest, Stage B manifest, and root manifest.

- [ ] **Step 6: Compare public artifact bytes with the tested commit**

Download the top-level sealed artifacts and nested manifests, compare them byte-for-byte to the fresh clone, and report exact HTTP status, deployment ID, commit SHA, test totals, run/reference counts, manifest-entry counts, and hypothesis statuses.

- [ ] **Step 7: Preserve the worktree and report `[VERIFIED]`, `[PARTIAL]`, or `[BLOCKED]`**

Do not delete the branch, worktree, local receipts, or model records without an explicit separate instruction.
