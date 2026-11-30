# 33 Voices Evidence Site Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish an evidence-first static site and the complete sealed 33 Voices package from the existing repository.

**Architecture:** A buildless `index.html` presents a concise summary and links into a byte-for-byte `evidence/` archive. A Python standard-library integration test serves the checkout over HTTP, walks local links, and verifies the archive against its SHA-256 manifest.

**Tech Stack:** HTML5, CSS, minimal browser JavaScript, Python 3 `unittest`, Vercel static hosting.

**Spec:** `docs/superpowers/specs/2026-11-30-evidence-site-design.md`

## Global Constraints

- Preserve the sealed evidence bytes and its existing `SHA256SUMS` checks.
- Present only findings supported by `evidence/33_voices_behavioral_report.md`.
- Exclude “100% coherence,” “tested beyond computable limits,” and “patent pending” from the public page.
- Do not modify or deploy the unrelated `west-os` project.

## Review Focus

- A missing archive file must fail the integrity test.
- A broken root-relative or document-relative evidence link must fail the route test.
- A reintroduced superseded claim must fail the public-copy test.
- The video, images, report, prompt, manifest, and receipts must be reachable over HTTP.
- The page must remain usable at desktop and mobile widths without external application code.

---

### Task 1: Seal the evidence archive in the repository

**Files:**
- Create: `tests/test_site.py`
- Create: `evidence/**`

**Interfaces:**
- Consumes: sealed source package at `/Users/jenniferleighwest/Documents/Codex/2026-11-30/you-x20/outputs/33_voices_stress_test/`
- Produces: repository-local `evidence/` paths and manifest verification for Task 2

- [ ] **Step 1: Write the failing archive integration tests**

Create tests that require the manifest, report, prompt, four exhibits, raw matched-panel capture, and custody receipts; validate every `SHA256SUMS` line against the repository-local bytes.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m unittest -v tests.test_site`

Expected: FAIL because `evidence/` is absent.

- [ ] **Step 3: Copy the sealed package into `evidence/` without transforming files**

Use a recursive byte-preserving copy from the source package.

- [ ] **Step 4: Run the archive tests to verify they pass**

Run: `python3 -m unittest -v tests.test_site.ArchiveIntegrityTests`

Expected: all archive tests PASS.

- [ ] **Step 5: Commit**

Commit message: `feat: add sealed 33 voices evidence archive`

### Task 2: Replace the claim-led landing page with the evidence index

**Files:**
- Modify: `tests/test_site.py`
- Modify: `index.html`
- Create: `README.md`

**Interfaces:**
- Consumes: `evidence/` routes from Task 1
- Produces: a static public entry point for GitHub and Vercel

- [ ] **Step 1: Add failing HTTP and public-copy tests**

Require the evidence navigation sections, report/prompt/manifest/exhibit routes, accessible media metadata, and absence of the three superseded claims.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m unittest -v tests.test_site.SiteRouteTests`

Expected: FAIL against the old landing page.

- [ ] **Step 3: Implement the buildless evidence index and repository README**

Keep the black/gold visual identity, use semantic landmarks and responsive tables/cards, and derive every factual summary from the preserved report.

- [ ] **Step 4: Run the complete suite**

Run: `python3 -m unittest -v`

Expected: all tests PASS with no warnings.

- [ ] **Step 5: Commit**

Commit message: `feat: publish evidence-first 33 voices site`

### Task 3: Verify and release

**Files:**
- No source changes expected.

**Interfaces:**
- Consumes: tested branch commit
- Produces: GitHub `main` update and a new Vercel project/deployment under the confirmed account scope

- [ ] **Step 1: Run manifest, test, and browser verification**

Run the full unit suite, `shasum -a 256 -c SHA256SUMS` inside `evidence/`, and a browser pass at desktop and mobile widths.

- [ ] **Step 2: Review the full branch diff**

Confirm the public copy is supported by the report and that no unrelated files or secrets are present.

- [ ] **Step 3: Push the reviewed commit to `Jennaleighwilder/33-Voices-` and deploy only to a new 33 Voices Vercel project**

Verify owner, project, commit, target, URL, and post-deploy error state before reporting completion.
