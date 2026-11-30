# 33 Voices Evidence Site Design

## Intent

Publish the sealed 33 Voices stress-test package through the existing `Jennaleighwilder/33-Voices-` repository and a new project in the `jenniferleighwilder-5338s-projects` Vercel scope. The public page must let a reader distinguish observed results, identity limits, and missing dependencies without relying on unsupported mechanism or scale claims.

## Goals

- Preserve the complete local evidence package under `evidence/`, including the existing SHA-256 manifest and custody receipts.
- Replace the current claim-led landing page with an evidence-led summary of the chat controls, open-model runs, matched base/instruct panel, cross-modal exhibits, and lyric records.
- Provide direct links to the report, prompt, manifest, receipts, raw outputs, images, and video.
- Keep the existing black, gold, serif-and-monospace visual identity while improving readability and mobile behavior.
- Verify integrity, local routing, linked assets, and the absence of the superseded public claims before publication.

## Non-goals

- No causal mechanism claims.
- No relabeling of currently visible chat products as legacy model versions that were not exposed in their interfaces.
- No database, API, account system, analytics, or contact capture.
- No mutation of the existing `west-os` Vercel project.

## Constraints

- Observable findings and status labels come from `evidence/33_voices_behavioral_report.md`.
- The public page may use `[VERIFIED]`, `[PARTIAL]`, and `[BLOCKED]` only with the same evidence burden as the report.
- Remove the existing unsupported statements “100% coherence,” “tested beyond computable limits,” and “patent pending” from the public page.
- Use buildless HTML/CSS/JavaScript so GitHub and Vercel serve the same committed files.

## Approaches

1. Keep the old landing page and add a download link. Rejected because the old page's primary claims conflict with the current evidence standard.
2. Publish only the archive directory. Rejected because it preserves custody but gives readers no legible entry point.
3. Replace the landing page with a compact evidence index and ship the full archive beside it. Selected because it makes the record understandable while keeping every source file directly inspectable.

## Structure

- `index.html`: responsive evidence index with verified summary tables and exhibit previews.
- `evidence/`: byte-for-byte copy of the sealed package.
- `tests/test_site.py`: serves the checkout locally and verifies the public routes, local asset links, integrity manifest, and superseded-claim exclusions.
- `README.md`: repository purpose and verification commands.
