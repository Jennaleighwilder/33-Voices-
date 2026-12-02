# 33 Voices Behavioral Stress Test

This repository publishes the evidence index, executable scoring laboratory, and sealed artifact packages for the 33 Voices pilot, Evolution 1, Evolution 2, and Extreme 1 studies observed from 2026-11-30 through 2026-12-02.

## Repository layout

- `index.html` — static, evidence-first public index.
- `evidence/` — prompt, scored report, normalized chat controls, byte-exact matched-panel outputs, media exhibits, custody receipts, and SHA-256 manifest.
- `lab/published/evolution_1/` — frozen experiment and rule catalog, 72 receipt-verified run bundles, corrected versioned derived scores, dated identity supplements, generated report, and SHA-256 manifest.
- `lab/published/evolution_2/` — sealed staged transfer study with screening, selection, intervention, run/attempt evidence, and nested manifests.
- `lab/published/extreme_1/` — sealed 144-condition stress study: 141 completed runs, 3 classified attempts, 40 repeatable cells, 7 unstable cells, and 1 blocked cell.
- `lab/src/voices_lab/` — standard-library experiment, scoring, reporting, and sealing software.
- `lab/tests/` — laboratory contract and artifact tests.
- `site/` — local compute/scoring engines, six manifest-bound stored replays, and the 48-cell Extreme matrix renderer.
- `evidence/receipts/wren-engine-forge-code-audit.receipt.json` — source/test audit of Transduce, the Raven flock, two Cauldrons, and CEREBRO/CHIMERA.
- `tests/test_site.py` — standard-library integrity and local HTTP route checks.

## Verify locally

```sh
PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v
python3 -m unittest -v
node --test site/*.test.mjs
PYTHONPATH=lab/src python3 -m voices_lab.evolution2 verify
PYTHONPATH=lab/src python3 -m voices_lab.extreme verify
python3 scripts/build_demo_data.py --require-extreme --output site/demo-data.json
cd evidence && shasum -a 256 -c SHA256SUMS
cd ../lab/published/evolution_1 && shasum -a 256 -c SHA256SUMS
```

The site is buildless. Serve the repository root with any static HTTP server; GitHub and Vercel receive the same committed files.
