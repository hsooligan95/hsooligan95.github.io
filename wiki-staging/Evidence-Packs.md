# Evidence Packs

The evidence pack is what an operator hands an assessor: a generated summary of a record's verification, produced by `agenttrace evidence`. It is **evidence only** — not a certification, not a compliance claim, and not a conformity representation of any kind. It presents observed, reproducible check results that an assessor weighs as one input among others.

The canonical repo document is [`docs/AU9_EVIDENCE_PACK.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/AU9_EVIDENCE_PACK.md); the assessor's own guide to checking a record is [`docs/EVIDENCE.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/EVIDENCE.md).

## Generated from a verification run — never beside one

`agenttrace evidence` verifies the record first (chain, anchors, witness), then generates the pack from that verification run. A tampered record can therefore only produce a pack stamped **NOT VERIFIED**. The pack is orientation; the recomputation is the evidence.

```bash
agenttrace evidence [--store PATH] [--anchors PATH] [--witness PATH]
                    [--format md|html|pdf] [--out FILE]
```

## What the pack contains

- **The verdict** — including the honest "anchored through event N of M" state for a live record whose tail is not yet anchored.
- **Integrity details** — chain and anchor results, and the RFC 3161 timestamp state when the anchor carries one.
- **The record inventory** — events, traces, sources.
- **Failed runs** recorded in the record.
- **Recorded cost and redaction evidence.**
- **A control mapping** — EU AI Act Art. 12/19, NIST SP 800-53 AU-2/3/6/9/11, SOC 2 CC7.2/7.3 — with per-requirement gaps declared, not curated away (see [[Compliance-Mapping]]).
- **The pack's limits**, and **self-verification instructions** so the reader can re-run every check.

Exit code: 0 when verified (or verified-with-declared-extension), 1 when any check failed.

## The self-verifying HTML edition

`agenttrace evidence --format html` emits one self-contained file that re-verifies the record **in the reader's browser**: the chain is recomputed and the Ed25519 anchor signatures are checked with WebCrypto, live, from the data embedded in the file. No install, nothing sent to a server. The verdict the assessor sees is computed in front of them, from the record in the file — it is the same verifier code whose agreement with the reference implementation the conformance kit pins (see [[Verification]]).

## The PDF edition and the auditor signature block

`--format pdf` emits the same pack as a printable PDF (generated with a minimal standard-library writer — no extra dependency). It ends in an **auditor signature block**: blank lines for the auditor's name, organization, date, verdict, and signature, with the record's head hash, event count, latest anchor reference, and verification verdict printed beside them for cross-checking — plus any independent verification references the record carries (witness digest, Rekor log index, RFC 3161 stamp). A NOT VERIFIED pack is stamped as such on page 1 and in the signature block: it cannot look signable.

## The bundle — one file an assessor can keep

```bash
agenttrace bundle [--store PATH] [--anchors PATH] [--witness PATH] --out FILE.zip
```

A zip containing the store, the anchor log, the witness log (when present), `evidence-pack.md`, `RETENTION.md` (the retention declaration: record period, basis — the six-month AI Act floor or the operator's own recorded policy — and the retain-until date), and `VERIFY.md` (plain-language verification instructions and the public key fingerprint). Built for handing a record to WORM / object-lock storage the operator owns.

## Who touched the evidence is itself recorded

Whenever `evidence`, `bundle`, or `questionnaire` writes an artifact to a file, a receipt is appended to the record's **access log** (`<store>.access.jsonl`): a hash-chained sidecar naming the actor, the action, the artifact and its SHA-256, and the store head the artifact was generated from. `agenttrace access` lists the receipts and verifies the access log's own chain — an edited or deleted receipt fails verification, naming the seq.

## The AU-9 pack

The pack's control focus is NIST SP 800-53 **AU-9 (Protection of Audit Information)**: the audit record is hash-chained, its heads are signed and anchored, and alteration of a stored event is detectable by an assessor who re-verifies independently. Two supporting checks ship with it:

- **AU-2 (Event Logging)** — which of the AU-2 minimum event types the record actually captures, measured by `checks/au2_coverage.py`. On the production swarm store (4,470 events, run 2026-12-23): prompts/tasks, model calls with version, and tool calls PASS; **policy decisions, identity use, and configuration changes FAIL — zero events** — because that store's producers capture execution, not policy. The FAILs are properties of what the store captures, stated plainly so an assessor sees the gap rather than a curated subset. Closing them is the capture-completeness work at the top of the product backlog.
- **AU-5 (Response to Audit Logging Process Failures)** — `checks/au5_fail_closed.py`: a guarded executor performs each action (file write, payment ledger, access change, external send) only after an audit append succeeds. Overall **PASS**: with the audit store healthy, all four actions executed; with the store pre-filled with a corrupt record, `append_events` refused every append (it verifies the existing store before extending it) and all four actions were blocked with no side effects.

The AU-9 pack's customer-supplied items close during a pilot engagement, when a customer's own record, environment, and assessor are in scope.

## Related instruments

- **Single-event proofs** — `agenttrace prove --seq N` produces one event, its Merkle inclusion proof against a signed anchor's root, and the anchor entry; `prove --check` verifies it standalone, disclosing nothing else from the record.
- **The questionnaire** — `agenttrace questionnaire` answers a CAIQ/SIG-style security questionnaire from the record's live verified state, each answer carrying its evidence pointer, and **NOT EVIDENCED** wherever the record cannot support a claim. A broken chain degrades every answer.
- **The in-toto attestation** — `agenttrace attestation [--dsse]` exports the verification itself as an in-toto Statement (subject = the record head, predicate = the live verdict), optionally DSSE-signed with the record's Ed25519 key. A broken record's statement says so.

See [[Verification]] for how to re-check all of this without trusting the pack, and [[Compliance-Mapping]] for what the mapping does and does not claim.
