# Public summaries: schema 1.2.0

6 November 2026. The remedy for the public summaries the Agreement (§7, §10) and the Frozen Schema promise and the pilot
gateway did not build, on Billboardbug's conditions of 6 November. Implementations: `gateway/src/summary.ts` (issuer and
checker), `schema/reference/receipts.py` (independent checker), the verify page (`gateway/src/verify-page.html`). A test runs all
three on the 79 pilot receipts against the heads read from the contract and requires the same result, check by check.

## What the frozen design said, and what the pilot did

- **Frozen design:** `billboardbug-commitment-1.0.0.zip` (sha256 `58a5b6d291f4325b8c23be655ababf9ffd25a54e637b3d0ac44854da376a6fce`),
  `example/README.md`: a signed restricted record R, a separately signed public summary P, and **"Leaf = JCS(P)"**: P's own bytes
  in the anchored tree. `STATUS.md` of the same package lists the gateway build as "Proposed, not built (after signature)".
- **Pilot as run:** every receipt (1.0.0 to 1.4.0) is anchored as **leaf = JCS(R)**: RFC 9162 leaf hash SHA-256(0x00 || JCS(R)).
  No P existed.
- **This remedy:** nothing already signed or anchored changes. P is a projection of R **signed after the fact**, carrying its real
  signing time. It points to R's existing leaf; it is not itself in any anchored tree. It cannot prove that its contents existed
  at the original anchoring time: only R's leaf can, and only to a holder of R.

## The document

Canonicalization: RFC 8785 (JCS) over our value domain (strings, safe integers, booleans, null, arrays, objects; no floats), the
same as receipts.

| Field | Value |
|---|---|
| `summarySchemaVersion` | `"1.2.0"`. 1.0.0 (leaf = JCS(P)) and the unreleased 1.1.0 are refused. |
| `recordKind` | `"public-summary"` |
| `receiptId` | R `receiptId` |
| `sequence` | R `integrity.sequence` |
| `actionType` | R `action.type` |
| `decision` | R `decision.decision` |
| `reasonCodes` | R `decision.reasonCodes` (all, in order) |
| `outcome` | R `execution.execution` |
| `day` | the UTC day of R `time.receiptCreatedAt` (`YYYY-MM-DD`) |
| `restrictedRecordDigest` | `"sha256:" + hex(SHA-256(JCS(R)))` |
| `recordLeafHash` | `"sha256:" + hex(SHA-256(0x00 \|\| JCS(R)))`: the leaf in the anchored tree |
| `keyFingerprint` | R `integrity.keyFingerprint` |
| `inclusion` | `{ batchId, leafIndex, treeSize, root, treeHeadDigest, inclusionPath }`: R's leaf in its tree; `treeHeadDigest` = SHA-256 of JCS(`{batchId, treeHashProfile: "RFC9162", treeSize, root}`) |
| `anchor` | `{ network: "base-sepolia", type: "testnet", contract, headSeq }`: where that tree head is on chain |
| `signedAt` | when the gateway signed this P (UTC, milliseconds) |

The first twelve fields are the **projection**: a fixed function of R alone. Nothing else of R is in P. In particular P has **no
workflow field**: the frozen design assumed opaque workflow IDs, but in the pilot the agents named their workflows (for example
`cc-gateb-r1`), so carrying them would break "opaque IDs only".

**Signature:** Ed25519 with the pinned gateway key over
`UTF-8("vertice-receipt-pilot/public-summary/1.2.0") || 0x00 || JCS(P)`. The envelope is
`{ record: P, signature: { alg: "Ed25519", keyId, domain: "vertice-receipt-pilot/public-summary/1.2.0", value } }`; a checker uses
its own copy of the domain, never the envelope's. Receipts are signed over JCS(R) alone, so a summary signature never verifies as a
receipt signature, nor the reverse.

## Rules

1. **When:** a P is issued only for a receipt whose batch is anchored (the head is on chain).
2. **Once:** each receipt gets exactly one P. It is stored at issue and served as stored; it is never re-signed, so `signedAt` is
   the real signing time and is never backdated. Receipts 1 to 79 were issued in one pass on the day this schema was deployed;
   later receipts are issued once their batch is anchored.
3. **Missing fields:** if the projection can't read a field of R, no P is issued for that receipt: never a partial P, never a
   placeholder. The gap shows in the batch's completeness check and in the head inventory, and is logged by the gateway.
4. **Redaction:** none. Nothing signed is ever redacted or edited. P is its own signed document; R is untouched.

## Who checks what

| Check | Anyone (P + the chain) | Holder of R (Billboardbug, Vértice, the reviewer) |
|---|---|---|
| Key matches the fingerprint pinned out of band; P names it | ✓ | ✓ |
| P's signature, in the summary signature domain; version supported | ✓ | ✓ |
| P's tree head is self-consistent, and equals `head(anchor.headSeq)` **read from the contract** | ✓ | ✓ |
| P's `recordLeafHash` is included at `leafIndex` under that head | ✓ | ✓ |
| Per batch: one P per leaf, the leaf hashes rebuild the root | ✓ | ✓ |
| Across the log: every head covered, sizes sum to the receipts, sequences 1..N each once | ✓ | ✓ |
| R's signature | not checked without disclosure | ✓ |
| SHA-256(0x00 \|\| JCS(R)) = `recordLeafHash`, SHA-256(JCS(R)) = `restrictedRecordDigest` | not checked without disclosure | ✓ |
| P is exactly the projection of R (hides nothing, adds nothing) | not checked without disclosure | ✓ |

Checks that need R are reported as `NOT_CHECKED_WITHOUT_DISCLOSURE`, never as a pass.

## What P reveals

P is designed to reveal little, but it is **not anonymous**, and its fields together can link records:

- **`recordLeafHash` and `restrictedRecordDigest` are stable public identifiers of R.** They can't be reversed into R (R holds
  random IDs, millisecond times and a signature), but anyone who later sees R, or another document citing these values, can tie
  it to this P.
- **`receiptId`** is UUID-based (75 of 79 are `rcpt-act-<uuid>`). The four end-date takedowns are `rcpt-sweep-act-<uuid>-1`, where
  `<uuid>` is the **target placement's** action ID, so a takedown's P names the placement it disabled, and the suffix counts the
  attempt.
- **`sequence`, `day` and the batch** show how many actions happened and roughly when; the anchor time on chain places each batch
  within about ten minutes (the sandbox limitation already accepted in Agreement §10).
- **`actionType`, `decision`, `reasonCodes`, `outcome`** are the agreed summary. Together with `day`, a successful
  `placement.create` can be matched to a placement that is publicly visible in Billboardbug's app.
- **Not in P:** agent IDs or keys, workflow labels, grant terms, coordinates, storefront, billboard or account IDs, endpoints,
  request or response contents, and any exact action time.
- **`signedAt`** is the issue time of P, not of the action.

## Verifying

`docs/public-summaries/export_public.py <outdir>` exports every P and every batch from the gateway and runs the public check,
completeness, the head inventory (every head read from the contract), a leakage scan of the public files, and, separately, the
authorised check against R. `schema/reference/receipts.py` has `verify_public_summary`, `verify_batch_completeness` and
`verify_summary_against_record` for doing the same by hand.
