# Implementing the AgentTrace record format

This guide is for an independent verifier or producer implementation. The
normative format is [FORMAT.md](FORMAT.md); this guide describes an order of
work that has produced a passing independent implementation.

## What you are implementing

An AgentTrace record has three UTF-8 JSONL files:

- `store.jsonl`: event records, each linked to its predecessor by a hash.
- `anchors.jsonl`: signed commitments to store heads.
- `witness.jsonl`: a hash-chained log of complete anchor digests.

A verifier parses and canonically reserializes records, recomputes event and
chain hashes, verifies anchors and their match to the store, validates Merkle
proofs against a trusted anchored root, and validates witness records against
the anchor log. It reports the first failed check, not a collection of partial
successes.

What that verification establishes, and what it deliberately does not, is in
[FORMAT.md §8](FORMAT.md#8-honest-limits). Do not turn a successful
cryptographic verification into a claim about action truth, capture
completeness, operator identity, or key-custody independence.

## Implementation order

Build in this order. Each later stage depends on the bytes defined by the
earlier one.

### 1. Canonical form

Implement §1 before hashing anything. Parse JSON, sort object keys by Unicode
code point, use the specified compact JSON form and escapes, and hash the
UTF-8 bytes of the canonical reserialization. Do not use raw JSONL lines,
ordinary `JSON.stringify`, or JCS as substitutes.

The important trap is numeric parsing. Per clean-room finding E02,
`1`, `1.0`, and `1e0` must not silently become one JavaScript number, and an
integer above 2^53 must not lose digits before it is hashed. The TypeScript
implementation preserves each JSON numeric source token while parsing:

- integral tokens are retained exactly, using `BigInt` when necessary;
- a token with a decimal point or exponent is retained as a distinct binary64
  float value;
- canonical float output is computed from that binary64 value using the
  Python-compatible formatting required by §1.

This also preserves the difference between integer `-0` (canonical `0`) and
float `-0.0`. Make token-aware parsing part of the untrusted-input path; a
later conversion cannot recover the lost distinction or precision.

### 2. Chain

Validate the event schema and walk events in the required order: schema,
sequence, `prev_hash`, then recomputed event hash. Preserve first-failure
behavior and report the failing sequence number. Chain verification alone
detects edits, deletion, and reordering, but cannot distinguish a newly
recomputed replacement history from an original one.

### 3. Anchors

Implement anchor-log chaining and signed payload construction next. The signed
payload excludes `signature` and `tsa`; the complete anchor, including those
fields, matters later for witness digests.

Implement both signing families:

- v1 and v2 use HMAC-SHA256 and need the external signing key to verify;
- v3 uses Ed25519 with the raw public key and its fingerprint as specified in
  §4.3.

Then implement anchored-store verification: chain first, then the whole anchor
log, then exact match, extension, and no-match handling in §7.2. An embedded
v3 public key permits cryptographic verification; it does not establish who
owns that key. Fingerprint pinning is a separate out-of-band trust decision.

### 4. Merkle proofs

Build the §5 tree over event-hash bytes in sequence order, duplicating an odd
node and treating a one-leaf root as that leaf. Verify an inclusion proof only
against a root from a verified anchor or another separately trusted source.
Do not trust the root carried only by the proof.

### 5. Witness

Finally, verify the witness hash chain and the complete-anchor digest links in
the required order. Keep this separate from any claim to authenticate RFC 3161
timestamp tokens, independently validate Rekor inclusion proofs, or establish
remote publication; those are not supplied by the local record-format checks.

## Use the conformance kit as the test harness

[`conformance/vectors.json`](../conformance/vectors.json) is the manifest. It
names each check, input files, and expected result; it also pins the source
store and anchor-file digests. The kit includes golden event-hash, head, chain,
anchor, anchored-store, Ed25519, Merkle-proof, witness, required-signer, and
cost-total checks, plus named
negative fixtures for altered content, reorder, rechaining, substituted anchor
key, and an unanchored extension.

The runner contract is result-based. For every manifest vector, your runner
must perform its named check against the declared files and compare all pinned
expected fields. Golden vectors must succeed. A negative vector must fail as a
verification failure, not an input error, and must match its pinned
`broken_seq` where present and its `detail_contains` text. The TypeScript
runner additionally rejects a kit whose source-file digests do not match. Your
implementation may expose different internal APIs, but its harness must meet
that manifest contract.

Run the independent reference harness from the repository root:

```sh
node implementations/ts-verifier/run-vectors.ts
```

It accepts an optional kit directory as its first argument, resolves the
default kit itself, prints one line per vector, and exits successfully only for
40/40 passing vectors.

## Worked example: `implementations/ts-verifier/`

The clean-room TypeScript verifier is a worked implementation, not another
normative source.

- `verifier.ts` implements parsing, canonicalization, chain and anchor checks,
  Merkle and witness verification, result construction, and a JSON CLI.
- `run-vectors.ts` dispatches the manifest checks and compares all pinned
  expectations without generated expectations.
- `self-test.ts` supplies synthetic coverage for cases the published kit does
  not pin, including HMAC versions, numeric edges, malformed inputs, empty
  logs, and CLI exits.
- `SPEC-ERRATA.md` records 26 findings, the choices made by this implementation,
  and proposed normative wording.

Where the format leaves a question open, the example makes its choice explicit:
source-token numeric parsing; rejection of non-finite numeric input; a
last-duplicate-member JSON policy; stricter Merkle position/path validation;
and a JSON CLI result convention. It also treats HMAC key interpretation,
Ed25519 base64 validation, empty logs, witness metadata, and combined CLI
ordering as implementation decisions where the specification is incomplete.
Read `SPEC-ERRATA.md` before copying any of those choices. When FORMAT.md's
errata section provides a resolution, that resolution is normative; an
implementation erratum is not.

## Exit codes and failure details

Use the format's exit-code split:

- `0`: verification succeeded.
- `1`: a chain, anchor, signature, match, proof, or witness verification check
  failed.
- `2`: verification could not be performed: input, schema, usage, unsupported
  capability, or unavailable verification material such as a required HMAC
  key.
- `4`: every signature is valid, but a required key did not make one of them
  (FORMAT.md §7.4). A signer mismatch, not damage.

Return one verdict for the requested verification. On failure, name the first
failing check and give the required detail; do not report a later success as
partial success. The published negatives make this observable: they pin both
the failure class/detail and, for chain cases, the sequence at which the walk
stops.

## Pre-flight before claiming conformance

- [ ] All 40 kit vectors pass.
- [ ] Every negative fixture fails, not with exit 2, and matches its pinned
  detail and sequence where the manifest supplies them.
- [ ] Canonicalization has token-aware numeric parsing, including integers
  larger than 2^53 and float/integer identity.
- [ ] HMAC v1/v2 and Ed25519 v3 are dispatched and verified as specified.
- [ ] Merkle proofs use a root authenticated independently of the proof.
- [ ] A caller can require a signer (FORMAT.md §7.4). Your runner passes a
  vector's `require_key` to that check, and a re-signed record fails as a
  signer mismatch, not as a damaged signature.

## Known specification gaps

`SPEC-ERRATA.md` identifies 26 clean-room findings. The table groups them for
implementation planning; its status is the TypeScript implementation's status,
not a replacement specification. FORMAT.md's errata section is normative for
any resolution it publishes.

| IDs | Theme | Status |
|---|---|---|
| E01 | Normative authority and framing | Recorded; implementation choice documented. |
| E02-E04 | Numeric parsing, non-finite values, duplicate members | Recorded; token-preserving parser and input policies chosen. |
| E05-E09 | Event schema, failure precedence, empty and malformed stores | Recorded; result and parse-order policies chosen. |
| E10-E16 | Anchor schema, scope, TSA, HMAC, Ed25519, and key pinning | Recorded; implementation choices documented. |
| E17-E18 | Proof metadata and anchored Merkle-root comparison | Recorded; stricter proof/root checks chosen. |
| E19-E20 | Witness metadata and Rekor inclusion verification | Recorded; local digest-chain scope retained. |
| E21-E26 | Empty logs, anchored verdicts, exits, result serialization, combined CLI | Recorded; CLI and diagnostic conventions documented. |

The published vectors are necessary evidence of interoperability, not a full
resolution of those gaps. Keep local choices explicit until FORMAT.md resolves
them.
