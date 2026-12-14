# Billboardbug public receipt summaries (interim draft)

This folder is a **local draft** of the public half of the sandbox receipt export, covering receipts 1 to 79. It has **not** been published to GitHub or billboardbug.com.

The signed record copies, the site and the draft status notes are not part of this release.

The summaries use schema 1.2.0 (`public-summary`). Each one is a public projection: UTC day, action type, decision, outcome, opaque receipt id, inclusion proof, and the test-network anchor. Restricted records are not in this folder and must not be published.

## Contents

| Path | What |
|---|---|
| `public/batches/` | 35 public batch bundles. Sequences 1–79 appear exactly once. |
| `public/SPEC-1.2.0.md` | Public-summary specification (byte copy of the export file). |
| `public/*.pdf` | Signed public record copies included with the export. |
| `verifier/` | Recorded tree heads and the location-commitment checker. The official `verify_offline.py` script is **not** in this draft yet. |
| `site/` | A browser viewer of the 79 public summaries. It is a viewer, not a cryptographic verifier. |
| `SHA256SUMS` | SHA-256 of every file in this draft, computed locally. This is not the official export checksum file. |

## What the 79 receipts contain

| Action type | Count |
|---|---|
| placement.create | 32 |
| blob.upload | 27 |
| agent.selftest | 9 |
| chirp.create | 5 |
| placement.disable | 5 |
| observation.discovery | 1 |

## Anchoring

These summaries are anchored on **Base Sepolia, a test network**, contract `0xbeEF5017B84cD69c934dff6f4cb44C6f85365Ed8`. Always describe the network that way.

The gateway key fingerprint recorded on the summaries is `sha256:47f048ff756504544d644b0e3e6d1bf9ac1e4797ce531431201a516ceb38c73a`.

## How to look at them

Open `site/index.html` in a browser. The page reads `site/data/summaries.js`, which was flattened from the 35 public batches (public fields only).

When the official verifier is added, the intended check is:

```
pip install cryptography rfc8785
cd verifier
python3 verify_offline.py ..
```

That command will not work in this draft until `verify_offline.py` and the pinned key file are here.

## Publishing notes

Do not push this folder until:

1. The official verifier script and official `SHA256SUMS` are in place, or there is an explicit decision to publish without them.
2. Billboardbug approves the release.
3. If a public repository’s own text names the independent reviewer, that reviewer must sign off the exact wording first.

Independent review is in progress and due 30 November 2026. Do not present this package as a passed review.

This is an interim export (8 November 2026) for checks through 25 November. A final exit export follows after the sandbox grants expire on 20 November 2026 at 18:00 UTC, and will add any receipts made after this one.
