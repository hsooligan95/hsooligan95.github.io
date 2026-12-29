# AgentTrace format conformance kit

Test vectors for the AgentTrace record format, specified in
[`docs/FORMAT.md`](../docs/FORMAT.md). The vectors are derived from
a **real record** — the Roth converter run recorded 2026-12-15
(314 events, 4 traces, 5 Ed25519 anchors) — not from synthetic
fixtures. The original record was copied, never modified;
`vectors.json` pins the copy's SHA-256 digests, and the lane proof
records the original's digest before and after the kit was built.

## Layout

- `store.jsonl`, `anchors.jsonl` — the copied record, byte-identical
  to the original (digests in `vectors.json`).
- `witness.jsonl` — a witness log over the copied anchors, produced
  by `agenttrace.witness.witness_latest`.
- `vectors.json` — the vector manifest: each vector names a check,
  its input files, the expected result, and the code that produced
  the expectation.
- `negatives/` — the same record with one named tampering each:
  a bit-flipped payload (seq 10), two reordered events (seq 5/6),
  a fully rechained rewrite, an anchor whose public key was
  substituted, a store truncated to 200 events, and a validly signed
  exact-match anchor with the wrong Merkle root. The manifest also
  includes the golden seq-42 proof with only its leaf index changed.
  Also: the record rewritten and fully re-signed by a throwaway key
  (only `require_key` can refuse it), a witness record that misquotes
  its anchor, and an intact chain holding a negative cost.
- `adversarial/` — small stores sealed by the repo writer, one per
  canonicalisation shape the implementations were found to disagree
  on (backlog 38-43): integers past 2^53 and u64, exponent and
  long-decimal floats, U+007F in values and keys, key orders mixing
  the BMP edge with the astral plane, a tampered big-int store, and
  a duplicate-key store no conforming parser may surface.
- `generate_vectors.py` — regenerates the golden kit from any real
  record directory: `python conformance/generate_vectors.py SRC [KIT]`.
  Every expected hash is computed by the AgentTrace library from the
  copied record; nothing is hand-entered.
- `build_adversarial.py` — rebuilds the `adversarial/` stores and
  merges their vectors into the manifest; run it after
  `generate_vectors.py`, which rewrites the manifest wholesale.

## Running the checker

```sh
agenttrace conformance --kit conformance
# or, from a source checkout:
PYTHONPATH=. python -m agenttrace.cli conformance --kit conformance
```

It prints one `PASS`/`FAIL` line per vector and exits 0 only when
all 40 vectors behave as pinned — golden vectors verify, negative
vectors fail at the pinned check and seq.

A vector may carry `require_key`: pass it to your signer check
(FORMAT.md §7.4). The genuine record's signer is `ca63fca17234f85f`; see
[docs/SIGNER.md](../docs/SIGNER.md) for how to confirm that elsewhere.

No private keys are in this kit, ever. The Ed25519 vector carries
only the anchor's public key, which travels in the anchor entry
itself by design (format spec §4.3).
