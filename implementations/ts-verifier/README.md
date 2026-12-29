# AgentTrace clean-room TypeScript verifier

Independent implementation from `docs/FORMAT.md` and the permitted conformance
kit data/README only. No AgentTrace source, existing tests, vector generator, or
interop implementation was consulted or imported. That describes the original
verifier. Three checks were added on 2026-12-25 by an author who had read the Python
code, so they are a second implementation but not a clean-room one: the required-signer
check, witness metadata agreement, and cost totals. No npm packages, build step,
package installation, Python runtime, commits, or network access are required.

Requires Node 24 (validated with v24.15.0). Commands below run from the repository
root:

```sh
node implementations/ts-verifier/run-vectors.ts
node implementations/ts-verifier/self-test.ts
node --check implementations/ts-verifier/verifier.ts
node --check implementations/ts-verifier/run-vectors.ts
node --check implementations/ts-verifier/self-test.ts
```

The vector runner resolves `conformance/` relative to itself. An optional first
argument selects another kit directory. It checks the manifest's source-file
digests, dispatches every named check, prints expected/actual verdicts and
PASS/FAIL per vector, and exits 0 only when every vector passes (40/40 today). Every expected field is
compared; negative `detail_contains` and `broken_seq` are mandatory comparisons,
not merely “any rejection”. Unexpected errors cannot satisfy a negative vector.
The expected `produced_by` descriptions are informational fixture metadata.

CLI examples:

```sh
node implementations/ts-verifier/verifier.ts conformance/store.jsonl
node implementations/ts-verifier/verifier.ts conformance/store.jsonl --anchors conformance/anchors.jsonl
node implementations/ts-verifier/verifier.ts conformance/store.jsonl --anchors conformance/anchors.jsonl --witness conformance/witness.jsonl
node implementations/ts-verifier/verifier.ts conformance/store.jsonl --anchors conformance/anchors.jsonl --key-id ca63fca17234f85f
```

For HMAC logs, pass `--key-file /path/to/existing-key`. The UTF-8 file is read
verbatim, including trailing newlines, and needs at least 16 Unicode code points.
Key material is never included in results. `--key-id` requires every anchor to
be signed by a key you trust from elsewhere (FORMAT.md §7.4): a 16-hex key id or a
full Ed25519 public key, comma-separated to accept a rotated key. Without it, a
pass shows the record is consistent, not who signed it.

The CLI emits one JSON result. Exit 0 means success; exit 1 means verification
failure; exit 2 means input/schema/usage errors or unavailable verification
capability, including missing HMAC keys. A witness option requires anchors and
runs after anchored-store verification succeeds. Library functions return the
same result fields; schema/input exceptions are converted with `errorResult`.

## Files and design

- `verifier.ts`: canonical JSON, event/schema/chain checks, HMAC v1/v2 and
  Ed25519 v3 anchor logs, exact/prefix matching, Merkle roots and trusted-root
  inclusion proofs, witness/Rekor local chains/digests, CLI.
- `run-vectors.ts`: manifest-driven conformance checks; no generated expectations.
- `self-test.ts`: eight synthetic test groups covering missing kit cases,
  including both HMAC versions, failure precedence, Unicode/numeric edge cases,
  malformed keys, optional TSA digest behavior, odd Merkle trees, empty stores,
  and subprocess CLI exit checks. Temporary fixtures are removed afterward.
- `SPEC-ERRATA.md`: 26 numbered findings, explicit choices and proposed wording,
  with coverage of every spec section and subsection.

TypeScript supplies readable interfaces while Node 24 executes its erasable
types directly. Built-in crypto provides SHA-256, HMAC, Ed25519, and constant-time
signature comparison. Using another language/runtime demonstrates that the
published format is independently consumable. `node --check` verifies syntax;
no static TypeScript compiler or external Node typings are bundled.

Canonicalization preserves JSON numeric source tokens via the Node reviver:
exact integers become BigInt when necessary, and float tokens retain binary64
type identity. A decimal formatter computes Python-compatible shortest float
representations from exact binary fractions. Strings escape non-ASCII and DEL;
keys sort by Unicode code point. Ordinary `JSON.stringify` or JCS alone cannot
implement §1. Programmatic callers should use `parseJson`/`readJsonl` for
untrusted JSON, or `JsonFloat` for explicitly float-valued synthetic inputs.

Chain checks consume records lazily in the specified order. Anchor signatures
cover all fields except `signature` and `tsa`; complete anchor digests retain
both. Merkle roots are optional for historical anchors; a selected exact anchor
with a root must match the recomputed tree. A proof API requires a separately
trusted root; the runner authenticates its anchor and binds the requested leaf.

The verifier buffers UTF-8 file text, and anchored matching retains parsed
events, so memory grows with record size. It performs no writes to input files.
The optional witness CLI reopens the anchor file; inputs should be stable during
verification. It does not authenticate RFC 3161 timestamp tokens, independently
verify Rekor transparency proofs, establish remote publication, or infer operator
identity from an unpinned embedded public key. See the errata for every choice
made where the specification is incomplete.
