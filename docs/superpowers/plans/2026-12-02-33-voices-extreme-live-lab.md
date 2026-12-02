# 33 Voices Extreme + Live Lab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Execute a sealed 144-condition Extreme study and ship an evidence-backed interactive 33 Voices public lab.

**Architecture:** A new `voices_lab.extreme` package reuses the frozen Evolution 2 oracle, prompts, runner, scoring, and identity receipts without mutating either sealed study. Buildless browser ES modules compute the same oracle locally, score pasted model responses, and replay only hash-bound sealed evidence.

**Tech Stack:** Python 3.15 standard library, existing `voices_lab` modules, HTML/CSS, browser ES modules, Node 24 test runner, GitHub, Vercel.

**Spec:** `docs/superpowers/specs/2026-12-02-33-voices-extreme-live-lab-design.md`

## Global Constraints

- Evolution 1 and Evolution 2 run bundles and public manifests remain byte-identical.
- Extreme 1 is explicitly exploratory and makes no causal mechanism claim.
- Every model execution uses the frozen Qwen 2.5 3B identity and decoding controls.
- Visitor text remains in the browser and is neither transmitted nor stored.
- Replay content comes only from sealed evidence and names its source run/hash.
- No public live-model endpoint ships without verified authentication, budget, and durable rate limiting.
- Use TDD, immutable receipts, resume-safe execution, and frequent commits.

## Review Focus

- A sentence with zero or multiple repeated words must be rejected before computation.
- Quotes and backslashes must produce valid compact JSON in VOICE_16, VOICE_28, and VOICE_30.
- Pasted CRLF, duplicate labels, extra prose, and missing labels must score without normalization that awards false exactness.
- Replay data must fail generation if any sealed source hash or run ID changes.
- Reduced-motion and narrow mobile layouts must preserve every result and control.

---

### Task 1: Freeze the Extreme contract and corpus

**Files:**
- Create: `lab/extreme/experiment.json`
- Create: `lab/extreme/sentences.json`
- Create: `lab/tests/test_extreme_config.py`
- Modify: `lab/README.md`

**Interfaces:**
- Consumes: Evolution 2 rules, example sentence, model panel, and decoding controls.
- Produces: `load_extreme_design()`, 12 validated targets, and exact 144-condition contract values.

- [ ] Write failing tests for schema strictness, 12 stress categories, printable ASCII, 6–280 byte bounds, exactly one repeated word, and inherited Qwen/decoding identity.
- [ ] Run `PYTHONPATH=lab/src python3 -m unittest -v lab.tests.test_extreme_config` and confirm RED.
- [ ] Implement the strict manifest/corpus loader and frozen JSON inputs.
- [ ] Run the focused tests and confirm GREEN.
- [ ] Commit `Freeze 33 Voices Extreme contract`.

### Task 2: Enumerate, prompt, score, and receipt Extreme runs

**Files:**
- Create: `lab/src/voices_lab/extreme/__init__.py`
- Create: `lab/src/voices_lab/extreme/config.py`
- Create: `lab/src/voices_lab/extreme/matrix.py`
- Create: `lab/src/voices_lab/extreme/cli.py`
- Create: `lab/src/voices_lab/extreme/__main__.py`
- Create: `lab/tests/test_extreme_matrix.py`
- Create: `lab/tests/test_extreme_cli.py`
- Create: `lab/fixtures/extreme/`

**Interfaces:**
- Consumes: `load_extreme_design()`, `RunnerV2`, frozen model receipts, and SSH execution fingerprint.
- Produces: `validate`, `generate-gold`, `dry-run`, and resume-safe `run` commands plus 144 unique run IDs.

- [ ] Write failing tests for exact matrix size/order, prompt leakage, run-ID binding, CLI filters, and failure exit codes.
- [ ] Run focused tests and confirm RED.
- [ ] Implement the minimal package by adapting Evolution 2 interfaces rather than duplicating runner/scorer logic.
- [ ] Generate gold fixtures and pin their hashes.
- [ ] Run focused tests and confirm GREEN.
- [ ] Commit `Build 33 Voices Extreme runner`.

### Task 3: Execute and seal the Extreme study

**Files:**
- Create under ignored root: `lab/runs/extreme_1/`
- Create: `lab/src/voices_lab/extreme/reporting.py`
- Create: `lab/src/voices_lab/extreme/publication.py`
- Create: `lab/tests/test_extreme_reporting.py`
- Create: `lab/tests/test_extreme_publication.py`
- Create: `lab/published/extreme_1/`

**Interfaces:**
- Consumes: 144 planned conditions and verified completed/attempt receipts.
- Produces: canonical results, descriptive comparisons, report, source metadata, and SHA-256 manifest.

- [ ] Write failing tests for repeatable/unstable/blocked cells, descriptive contrasts, attempt preservation, manifest mutation detection, and forbidden mechanism language.
- [ ] Implement report and publication generation.
- [ ] Run one non-copy smoke cell and verify prompt, identity, receipt, and target-leak absence.
- [ ] Run all conditions sequentially with immutable resume.
- [ ] Generate, seal, and independently verify the publication.
- [ ] Run all lab tests and commit `Publish 33 Voices Extreme study`.

### Task 4: Build the exact browser oracle and scorer

**Files:**
- Create: `site/voices-engine.mjs`
- Create: `site/response-scorer.mjs`
- Create: `site/voices-engine.test.mjs`
- Create: `site/response-scorer.test.mjs`

**Interfaces:**
- Consumes: one valid printable-ASCII sentence and/or pasted response bytes.
- Produces: `computeVoices(sentence) -> Promise<string[]>`, `validateSentence(sentence)`, and `scoreResponse(text, expected)`.

- [ ] Write Node tests comparing all six frozen Evolution 2 sentences to exact fixtures and pin invalid repeated-word/length cases.
- [ ] Write scorer tests for perfect, CRLF, malformed, duplicate, missing, out-of-order, and extra-line responses.
- [ ] Run `node --test site/*.test.mjs` and confirm RED.
- [ ] Implement CRC32, SHA-256, Levenshtein, JSON escaping, all 33 rules, and exact parser/scorer semantics.
- [ ] Run Node tests and confirm GREEN.
- [ ] Commit `Build live 33 Voices browser engine`.

### Task 5: Bind curated replay data to sealed evidence

**Files:**
- Create: `scripts/build_demo_data.py`
- Create: `site/demo-data.json`
- Create: `tests/test_demo_data.py`

**Interfaces:**
- Consumes: sealed chat controls, Evolution 2, and Extreme publications.
- Produces: compact replay records with display identity, condition, response lines, score, run ID, source path, and source hashes.

- [ ] Write failing tests that recompute every replay record from its sealed source and reject invented/live labels.
- [ ] Implement deterministic generation and generate `site/demo-data.json`.
- [ ] Run generator twice and assert byte identity.
- [ ] Run tests and commit `Bind live demo to sealed evidence`.

### Task 6: Build the public Live Lab experience

**Files:**
- Modify: `index.html`
- Create: `site/live-lab.mjs`
- Modify: `tests/test_site.py`

**Interfaces:**
- Consumes: browser engine, scorer, Extreme presets, and sealed replay data.
- Produces: battle-first replay, live sentence oracle, copyable prompt, paste-to-score, tabs, evidence links, and privacy/accessibility states.

- [ ] Write failing site assertions for the tabs, battle/live-lab sections, modules, privacy copy, replay labeling, evidence links, metrics, and accessible controls.
- [ ] Implement the high-contrast responsive UI and progressive enhancement.
- [ ] Add keyboard operation, live regions, input validation, copy feedback, and reduced-motion behavior.
- [ ] Run Node, lab, and repository tests.
- [ ] Commit `Build 33 Voices Extreme live lab`.

### Task 7: Browser QA and public release

**Files:**
- Modify as failures require: `index.html`, `site/*.mjs`, `tests/test_site.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: complete local site and all manifests.
- Produces: verified release commit, GitHub push, Vercel production deployment, and public URL receipt.

- [ ] Read the Sites local-preview guidance, serve locally, and inspect desktop/mobile layouts with browser automation.
- [ ] Exercise replay, presets, custom validation, 33-line reveal, copy prompt, paste scoring, evidence navigation, keyboard flow, and reduced motion.
- [ ] Fix observed defects test-first and rerun all suites.
- [ ] Verify Evolution 1, Evolution 2, Extreme, archive, and root manifests independently.
- [ ] Run whole-branch review, commit release documentation, and confirm a clean worktree.
- [ ] Push the exact commit to GitHub, deploy that commit to Vercel production, inspect build/runtime logs, and verify the public URL serves the matching release.
