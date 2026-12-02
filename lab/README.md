# 33 Voices Laboratory

This directory contains the frozen contracts, software, and sealed publications for Evolution 1, Evolution 2, and Extreme 1 of the 33 Voices behavioral study. The original `evidence/` archive remains unchanged.

The intended operator flow is:

```text
validate-spec → generate-gold → inventory-models → run → score → report → seal → verify
```

Source files alone do not make a result reportable. Each published study is reported only from verified run or classified-attempt records under its published SHA-256 manifest.

## Evolution 2 staged workflow

Evolution 2 has a separate command surface and preserves the Evolution 1 publication unchanged:

```text
validate-spec → generate-gold → inventory-models → dry-run/run stage_a
→ report-stage-a → seal-stage-a → select → dry-run/run stage_b
→ report-stage-b → seal-stage-b → publish → verify
```

Invoke it from the repository root with `PYTHONPATH=lab/src python3 -m voices_lab.evolution2`. Stage A must verify and seal before `select`; the selection receipt hashes the exact Stage A manifest. Stage B metadata hashes that exact selection receipt. The final root manifest includes both nested manifests and all public evidence bytes. Completed run bundles are immutable, failed attempts remain outside the completed run tree, and no `--force`, overwrite, or deletion mode exists.

The staged dry runs are:

```sh
PYTHONPATH=lab/src python3 -m voices_lab.evolution2 dry-run --stage stage_a --json
PYTHONPATH=lab/src python3 -m voices_lab.evolution2 dry-run --stage stage_b --json
```

The first enumerates 72 screening runs. With three successful family selections, the second enumerates 180 semantic conditions: 18 sealed Stage A references and 162 new executions.

## Extreme 1 exploratory workflow

Extreme 1 keeps Evolution 1 and Evolution 2 sealed and byte-identical. It freezes 12 stress sentences, the four existing Evolution 2 prompt modes, three replicates, and the selected Qwen 2.5 3B Q8_0 identity for 144 conditions. The corpus covers punctuation, digits, mixed case, instruction-like text, JSON-like text, a letters-only palindrome, delimiter pressure, quotes and backslashes, long input, longest-word ties, and high word count.

The sealed study contains 144 semantic conditions: 141 completed run bundles and 3 classified attempt records. Its 48 condition cells resolve to 40 repeatable, 7 unstable, and 1 blocked. The report preserves these outcomes separately and does not assign a causal model mechanism.

Run, publish, and verify from the repository root with:

```sh
PYTHONPATH=lab/src python3 -m voices_lab.extreme run --ssh-host "$VOICES_LAB_SSH_TARGET" --resume
PYTHONPATH=lab/src python3 -m voices_lab.extreme publish
PYTHONPATH=lab/src python3 -m voices_lab.extreme verify
```

Run tests from the repository root:

```sh
PYTHONPATH=lab/src python3 -m unittest discover -s lab/tests -v
```

## Evolution 1 model identity freeze

The six-model preparation stage completed on 2026-12-01 and preceded the 72-run execution reported below.

The successful recovery command was:

```sh
PYTHONPATH=lab/src python3 lab/scripts/prepare_models.py resume \
  --manifest lab/model_sources/evolution_1.json \
  --ssh-host "$VOICES_LAB_SSH_TARGET" \
  --receipts-dir lab/runs/evolution_1/model_receipts \
  --completed-manifest lab/model_sources/evolution_1.json \
  --scratch-root "$MODEL_BUILD_SCRATCH"
```

`VOICES_LAB_SSH_TARGET` and `MODEL_BUILD_SCRATCH` are operator-supplied values and are deliberately not committed. The run used Ollama 0.40.19, Python 3.14.3, `huggingface_hub` 0.36.0, CMake 3.31.10, and llama.cpp commit `94524527648367390024e2b48d29cd7b1dd417db`.

Completed manifest SHA-256:

```text
3599686476b6e48a44c7dc39f4780cee5355a242393c11e4227f07e66db65e75  lab/model_sources/evolution_1.json
```

| Model slot | GGUF SHA-256 | Ollama digest |
| --- | --- | --- |
| `smollm2-135m-base-q8_0` | `b4c554332a704371372722564c09725351ccf9a1283f817968cc15d6438322dc` | `85c8aa733aa8b4f62dd097413359bd63ae0ae6f110301718bdfcaad1c9f4630f` |
| `smollm2-135m-instruct-q8_0` | `9fd68e832005d7d6c7112d5b7cc66fb5615727910837fa2b445ab749480da2a6` | `d8ae3ac4aeb5d2ede310d121ffa57d8add04475aad9226369cf95fe7a543bd21` |
| `smollm2-360m-base-q8_0` | `9d7e199466e47f4c6b2bab1ed32bb71ec97142227329016fb717ed2092d1c6b1` | `7924f78a4a9b077560e5d9ee5cd2032f3ca22e2ebe43b899815c598a14fa5386` |
| `smollm2-360m-instruct-q8_0` | `be7b5acb96b533950d3be6c2df686d072db797f047df6fbd6668120d10162bdb` | `efee2b780003f5a08b7337988a9204b69436a353e9daedac8152001be4070575` |
| `smollm2-1.7b-base-q8_0` | `d3e32f7dcd54ba3987309643e7c740ec2bd48a749035461a45db23739c286e71` | `947fb1919b4d61e9224e2e73fa4372ca178a5d43b6ff2b7f8d4c15bbfaa3fbbe` |
| `smollm2-1.7b-instruct-q8_0` | `7a8df8ea4d0efb488544f1fbe982471d38dfa510c4bfc30c0df2f5c8970e9ac0` | `7ed2ec7fda22377dc827a705e38f48150d0b7b1cd5b07cbce1edc3b0d02a6fa6` |

Acceptance checks established that all six receipt digests matched the live Ollama tags, each completed child scratch directory was cleaned only after its local receipt was durable, and all 12 pre-existing Ollama models remained present. The completed build root was removed after the completed manifest was written.

## Smoke and resume acceptance

The first explicit cell was executed with:

```sh
PYTHONPATH=lab/src python3 -m voices_lab run \
  --ssh-host "$VOICES_LAB_SSH_TARGET" \
  --model-slot smollm2-135m-base-q8_0 \
  --task-mode answers_present \
  --envelope raw \
  --replicate 1 \
  --max-runs 1
```

It completed as run `evolution_1-48782fa77317126a6f833952b12365153b3330f0cd291f4e3a78f9861ac9acfc`. Its eight-file run bundle passed receipt verification; `receipt.json` has SHA-256 `be207aa26b4dc1ad3ddc738fb98fa719a86bf44b93612f0eae41b17128c53448`.

The observed score was structural compliance `false`, stop compliance `false`, exact payload count `0/33`, label recall `5/33`, 86 lines, and Ollama `done_reason=length` at 2,048 generated tokens. This is an observed result, not an interpretation of mechanism.

Resume was then exercised with:

```sh
PYTHONPATH=lab/src python3 -m voices_lab run \
  --ssh-host "$VOICES_LAB_SSH_TARGET" \
  --resume \
  --max-runs 1
```

The command reported the first run as `skipped`, left all eight of its file hashes unchanged, and completed the next missing replicate as `evolution_1-800aa1aa742a1ae22c1a3f5207ab556870f0ddbab53b787de48610eb35870dda`. The second receipt SHA-256 is `e3df1267d493a99ef4e35687b2a5f3db654b90a0f479f765d2a2e6dfd6a6a552`.

## Completed study

All 72 run cells completed with zero transport-attempt records. Receipt verification produced 24 condition cells: 23 repeatable, 1 unstable, and 0 blocked. No run was an exact full response; the run-level exact-payload total was 171. H1, H2, H3, and H5 are `[PARTIAL]` because the 1.7B base, answers-present, instruction-envelope condition was unstable. H4 is complete and `mixed`.

The original run directories and receipts remain byte-for-byte preserved. Publication reporting recomputes derived scores as `voices-lab.score.v2` from those sealed response bytes, correcting the position-based extra-line diagnostic without changing any observed output. The public bundle also includes the frozen rule catalog plus dated, digest-linked post-run supplements for exact parameter counts, registered templates, registered default stops, and the authenticated execution-body fingerprint. These supplements are labeled post-run evidence and are not represented as pre-run custody records.

The publishable record is under `lab/published/evolution_1/`. Verify it from the repository root with:

```sh
PYTHONPATH=lab/src python3 -m voices_lab verify lab/published/evolution_1
cd lab/published/evolution_1 && shasum -a 256 -c SHA256SUMS
```
