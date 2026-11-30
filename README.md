# 33 Voices Behavioral Stress Test

This repository publishes the evidence index and sealed artifact package for the 33 Voices prompt runs observed on 2026-11-30.

## Repository layout

- `index.html` — static, evidence-first public index.
- `evidence/` — prompt, scored report, normalized chat controls, byte-exact matched-panel outputs, media exhibits, custody receipts, and SHA-256 manifest.
- `tests/test_site.py` — standard-library integrity and local HTTP route checks.

## Verify locally

```sh
python3 -m unittest -v
cd evidence && shasum -a 256 -c SHA256SUMS
```

The site is buildless. Serve the repository root with any static HTTP server; GitHub and Vercel receive the same committed files.
