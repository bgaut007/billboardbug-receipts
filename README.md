# Billboardbug public receipt summaries

## What this is

Billboardbug's public receipt schema, the location-commitment check script and the public receipt summaries.

## What is in the repo

| Path | What |
|---|---|
| `.gitattributes` | Keeps JSON and JS bytes stable across Windows, macOS and Linux checkouts. |
| `LICENSES/Apache-2.0.txt` | Apache License 2.0 text. |
| `LICENSES/CC-BY-4.0.txt` | Creative Commons Attribution 4.0 International text. |
| `NOTICE` | Attribution and which license covers which paths. |
| `README.md` | This file. |
| `SHA256SUMS` | SHA-256 checksums of the files it lists. |
| `public/SPEC-1.2.0.md` | The public-summary schema, version 1.2.0. |
| `public/batches/` | The public batch bundles of public summaries (`batch-000001.json` to `batch-000035.json`). |
| `verifier/README.md` | Describes the files in `verifier/`. |
| `verifier/check_commitment.py` | The location-commitment checker. |
| `verifier/tree-heads-1-35.json` | The tree heads recorded from Base Sepolia, a test network. |

## Anchoring

These summaries are anchored on Base Sepolia, a test network, contract 0xbeEF5017B84cD69c934dff6f4cb44C6f85365Ed8. Always describe the network that way.

The gateway key fingerprint recorded on the summaries is sha256:47f048ff756504544d644b0e3e6d1bf9ac1e4797ce531431201a516ceb38c73a.

## What is not here

The verifier kits are not in this repo and are available on request; there are no test vectors here either.
