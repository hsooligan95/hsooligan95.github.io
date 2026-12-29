# Verification

AgentTrace's central claim — *proof an assessor can re-check alone* — only holds if checking a record does not require trusting AgentTrace's own code. So the format is a published contract ([[Format-Specification]]), and four independent implementations verify against it. They must agree. This page is how that agreement is built, tested, and enforced.

## The four implementations

| Implementation | Where | Scope |
|---|---|---|
| **Python reference** | `agenttrace/` in the [repo](https://github.com/hsooligan95/agent-trace) | The full contract: chain, anchors, witness, signer authentication, completeness. The reference the spec follows — where any other document and the spec disagree, the spec follows this code. |
| **TypeScript verifier** | `implementations/ts-verifier/` | Written clean-room from the spec and the conformance kit alone, without reading the reference implementation. Chain, anchors, witness, signer. Its 26 spec findings became the spec's errata (§9). |
| **Evidence-pack JS verifier** | embedded in every HTML pack ([[Evidence-Packs]]) | Recomputes the chain and checks Ed25519 anchor signatures in the assessor's browser (WebCrypto), from the record embedded in the file. |
| **Rust verifier** | `rust/agenttrace-verify/` | A standalone binary — no Python runtime, nothing shared with the main codebase's verifier except the contract. Chain only. Its value is independence: two implementations written against the same contract must agree on the same files, including failing at the same position on a tampered store. |

AgentTrace also verifies signed artifacts it did **not** produce — Tracekit `.tkb` bundles, Logsiegel inclusion receipts, and agent-governance / Nobulex / Acta receipt chains — each checked against keys the assessor pins out-of-band, never keys the artifact carries (`verify-bundle`, `verify-logsiegel-receipt`, `verify-receipt`; see [[Command-Reference]]).

## The conformance kit

The kit in [`conformance/`](https://github.com/hsooligan95/agent-trace/tree/main/conformance) pins what "agree" means, in data:

- **40 vectors** whose golden expectations derive from a **real record** — the Roth converter run recorded 2026-12-15 (314 events, 4 traces, 5 Ed25519 anchors) — not synthetic fixtures. `vectors.json` pins the copied record's SHA-256 digests; the original was copied, never modified.
- **Golden vectors**: event hashes, the head hash, a Merkle inclusion proof checked against the anchor's signed root, an Ed25519 anchor vector (public key only — no private keys are in the kit, ever), cost totals, a required-signer pass.
- **Negative vectors**, each pinned to the exact check, seq, and failure detail a conforming verifier must produce: a bit-flipped payload, reordered events, a fully rechained rewrite, an anchor with a substituted public key, a truncated store, a wrong Merkle root, a record rewritten and re-signed by a throwaway key (only the required-key check refuses it), a witness record that misquotes its anchor, a negative cost, a tampered big-integer store.
- **Adversarial vectors**: small stores sealed by the repo writer, one per canonicalisation shape the implementations were once found to disagree on — integers past 2^53 and past u64, exponent and long-decimal floats, U+007F in values and keys, key orders mixing the BMP edge with the astral plane, a duplicate-key store no conforming parser may surface.

Run it:

```bash
agenttrace conformance --kit conformance
```

One `PASS`/`FAIL` line per vector; exit 0 only when all 40 behave as pinned. A third party implementing the format runs the same kit against their own implementation's outputs — the vectors are data, not AgentTrace internals. A companion **interop kit** (26 vectors) pins AgentTrace's verdicts on other producers' published artifacts the same way.

The kit is also where the spec's ambiguities went to be settled: the errata in [[Format-Specification]] §9 (E01–E28) are normative, and several exist because a vector now pins the answer — on chain failure, `count` is the number of preceding valid events (E08); a witness record's readable copy of anchor fields must agree with the anchor its digest names (E19); `anchored_at` stepping backwards is not a verification failure, because the signature links fix the order and a signer's clock is not evidence (E27).

## Enforced in CI, on every push

The repo's `tests` workflow (`.github/workflows/tests.yml`) runs on **every push to main and every pull request**:

1. Checkout; Python 3.12 and Node 24 setup.
2. **Rust verifier unit tests + release build** — so the kit's Rust leg runs against a freshly built binary.
3. **The full test suite** (`pytest`) — 1,129 tests as of 2026-12-29, including the conformance-kit legs that run all four implementations against the full vector set, the cross-implementation agreement tests, and an adversarial fuzz battery (305 cases across every verifier surface: malformed, truncated, type-confused, and signature-edge inputs must produce a clean verdict or a plain-language error — no tracebacks, no hangs, no false VERIFIED).
4. **README test-count check** — the count the README claims must equal what the suite actually collects.
5. **TypeScript verifier self-test and vector run**, directly.

A red run is attached to the exact commit that caused it. The workflow file itself is the one file the maintainer's API token cannot change — it is edited by the repo owner in the GitHub web UI, by design.

## Re-proven nightly

A second workflow, `nightly-drill` (06:23 UTC, plus manual dispatch), re-proves the end-to-end claim from cold: fresh checkouts of AgentTrace and the six producer repos at main, the cross-producer drill run end to end, the produced store's hash chain re-verified cold, each night's chain head signed into `ci/chain-anchors.jsonl`, and the result committed back as `ci/last-drill.json` + `ci/last-drill-timeline.md` (also uploaded as a run artifact). The commit-back is engineered so it cannot retrigger the drill: pushes made with the workflow's own token do not trigger workflow runs, the workflow has no push trigger, and the commit message carries `[skip ci]`.

## What the production record shows

- The maintainer's production swarm record is signed and anchored daily; every anchor records a measured signer-isolation grade (honestly **co-located** for this same-user setup, under the signature — see [[Security-and-Keys]]).
- One production anchor is published to the public **Sigstore Rekor** transparency log (log index **4430772253**), with its RFC 6962 inclusion proof and the log-signed checkpoint both verified end to end — a witness nobody here controls.
- A 50,000-event record verifies in ~1.8 s on the development VM (method, machine, and limits in [`docs/PERFORMANCE.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/PERFORMANCE.md)).

## Check a record yourself

The three checks an assessor runs — chain, signed head with a required key, witness log — are walked through in [[Evidence-Packs]] and in the repo's assessor guide, [`docs/EVIDENCE.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/EVIDENCE.md). What a passing record proves, and what it does not, is stated in [[Format-Specification]] §8.
