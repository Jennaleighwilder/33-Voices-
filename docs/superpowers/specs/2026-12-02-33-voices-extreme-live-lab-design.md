# 33 Voices Extreme + Live Lab Design

## Intent

Turn the sealed 33 Voices research into a public experience that is both rigorous and immediately understandable. Visitors first watch real, sealed model behavior replayed as a comparison, then enter their own sentence, see the exact 33 transformations computed live, copy the stress prompt, and paste any model response back for line-level scoring.

The public release remains paused until the exploratory Extreme suite, live lab, accessibility checks, and evidence links are complete.

## Approaches considered

1. **Public live model API.** Strongest spectacle, but the current Vercel account cannot list project environment metadata, the local Vercel CLI is absent, and an unauthenticated endpoint would expose the owner to uncontrolled model spend. This is deferred until authentication, a project budget, and durable rate limiting are verified.
2. **Static replay only.** Safest and easiest to audit, but visitors cannot test the protocol themselves.
3. **Sealed replay + live oracle + paste-to-score.** Selected. Replay uses immutable model outputs already in the archive; the browser computes the exact 33-line answer for visitor text and scores pasted model output without sending visitor text to a server. It is live, safe, reproducible, and makes no simulated-model claim.

## Experience

The page reads like a research book with tabs: Live Lab, Findings, Evolution 1, Evolution 2, Exhibits, and Archive.

The first experience is a curated battle built from sealed evidence. Lines reveal in order and are colored exact, wrong, malformed, or missing. Every replay names its actual model/mode, sentence, score, run ID, and receipt source. Replay is visibly labeled as replay, not a new live inference.

The second experience is the live lab:

- Accept one printable-ASCII sentence, 6–280 bytes, on one line.
- Require exactly one repeated case-insensitive word so rule 28 is defined.
- Compute all 33 Evolution 2 rules locally and reveal them with motion that respects `prefers-reduced-motion`.
- Offer stress presets from the Extreme corpus.
- Produce the complete direct-compute prompt for copying.
- Accept a pasted model response and score label recall, exact payloads, structural compliance, malformed/missing/duplicate labels, and exact per-line status.
- Never send or store visitor text.

The visual direction is high-contrast “instrument panel meets enchanted mirror”: black-blue ground, electric cyan, magenta, and acid-lime signals, a luminous central axis, large readable type, and restrained motion tied to computation rather than decoration.

## Extreme exploratory study

Extreme 1 is a new exploratory study and does not modify Evolution 1 or Evolution 2 hypotheses, runs, or manifests.

- Model: the already-selected official `qwen2.5-3b-instruct-q8_0` identity.
- Runtime controls: Ollama 0.40.19, temperature 0, seed 33, 2,048-token ceiling, 16,384-token context, native registered template.
- Corpus: 12 ASCII targets covering minimum valid length, digits, punctuation, mixed case, label-like injection text, JSON-like text, a letters-only palindrome, long input, delimiter pressure, quoting/backslashes, longest-word ties, and high word count.
- Modes: `copy_control`, `direct_compute`, `label_scaffold`, and `one_shot_transfer`.
- Repeats: three per condition.
- Matrix: 12 × 4 × 3 = 144 conditions.
- Statuses: repeatable, unstable, or blocked; no majority collapse and no imputation.
- Outputs: immutable run bundles, classified attempts, results JSONL, Markdown report, corpus, experiment spec, model identity, and nested SHA-256 manifest.

The report is descriptive and exploratory. It may report copy gaps, one-shot lift, scaffold effects, injection-containment behavior, repeatability, and rule-family accuracy. It must not claim a causal model mechanism.

## Architecture

- Keep the existing buildless site and sealed archives intact.
- Add a focused Python `voices_lab.extreme` package that reuses the Evolution 2 oracle, prompt renderer, runner, scorer, identity checks, and artifact receipts.
- Add browser ES modules under `site/` for the exact oracle, response scorer, replay controller, and UI.
- Generate a small `site/demo-data.json` only from sealed publication files; bind every replay to source hashes/run IDs.
- Add Node tests that compare the browser oracle against the frozen Python gold fixtures and exercise malformed response scoring.
- Add Python site tests for routes, evidence-derived counts, accessibility metadata, privacy copy, and the absence of unsupported mechanism/live-inference claims.

## Goals

- Produce additional real R&D before release.
- Make the 33-rule protocol understandable in under a minute.
- Let visitors verify arbitrary valid sentences without accounts or data collection.
- Make evidence provenance inspectable from every curated replay.
- Preserve all prior sealed studies byte-for-byte.

## Non-goals

- No fabricated streaming or simulated model response.
- No public access to the private Ollama execution body.
- No public model-spend endpoint without verified authentication, budget, and rate limiting.
- No causal claims about encoders, training internals, or model architecture.
- No replacement or silent revision of Evolution 1 or Evolution 2.

## Release gates

- All Extreme conditions are completed or represented by safe classified attempts.
- Extreme and prior manifests verify independently.
- Browser oracle matches every frozen Evolution 2 target exactly.
- Paste-to-score handles missing, duplicate, out-of-order, malformed, CRLF, and extra lines.
- Keyboard, mobile, reduced-motion, and color-contrast checks pass.
- GitHub contains the exact release commit and Vercel serves that commit.
- Public copy distinguishes sealed replay, live local computation, and any unavailable capability.
