# 33 Voices Behavioral Stress Test

This repository publishes the evidence index and sealed artifact packages for the 33 Voices pilot observed on 2026-11-30 and Evolution 1 executed on 2026-12-01.

## Repository layout

- `index.html` — static, evidence-first public index.
- `evidence/` — prompt, scored report, normalized chat controls, byte-exact matched-panel outputs, media exhibits, custody receipts, and SHA-256 manifest.
- `lab/published/evolution_1/` — frozen experiment and rule catalog, 72 receipt-verified run bundles, corrected versioned derived scores, dated identity supplements, generated report, and SHA-256 manifest.
- `lab/src/voices_lab/` — standard-library experiment, scoring, reporting, and sealing software.
- `lab/tests/` — laboratory contract and artifact tests.
- `tests/test_site.py` — standard-library integrity and local HTTP route checks.

## Verify locally

```sh
PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v
python3 -m unittest -v
cd evidence && shasum -a 256 -c SHA256SUMS
cd ../lab/published/evolution_1 && shasum -a 256 -c SHA256SUMS
```

The site is buildless. Serve the repository root with any static HTTP server; GitHub and Vercel receive the same committed files.
