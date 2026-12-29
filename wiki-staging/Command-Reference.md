# Command reference

Every command and flag in `agenttrace/cli.py`, checked against the
argparse setup in the code. Plus the two companion entry points
(`agenttrace-run` and the dashboard module) at the end.

> Wiki page. The canonical source is [`docs/COMMANDS.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/COMMANDS.md) in the repo, checked against the argparse setup in `agenttrace/cli.py`. See also: [[Home]] · [[Getting-Started]] · [[Format-Specification]] · [[Verification]]


Conventions used below:

- `agenttrace …` is the installed console script. From a checkout,
  `python -m agenttrace.cli …` is the same thing.
- Most commands accept `--store` / `--anchors`. When you omit them,
  the paths saved by `agenttrace setup` (in `~/.agenttrace/config.json`,
  or `$AGENTTRACE_HOME/config.json`) are used. That is why the everyday
  commands work bare after setup.
- The HMAC signing key is read from `$AGENTTRACE_SIGNING_KEY`, else
  from the key file setup created (`~/.agenttrace/signing-key`).
  Ed25519 anchors need no **secret** to verify, because the public key
  is in the anchor entry. That shows the record is consistent, not who
  signed it. To check the signer, pass `--require-key` with a key id you
  got elsewhere, or set `$AGENTTRACE_REQUIRE_KEY`. `verify`, `witness`,
  `evidence`, `bundle`, `questionnaire`, `prove` and `export-siem` all
  take it. See [[Security-and-Keys]].

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success. For `verify`: the chain is intact (and, with anchors, the head is anchored). For `diff`: the traces are behaviorally identical. |
| 1 | Verification failed (broken at the reported `seq`), an anchor or witness check failed, or `diff` found divergences. |
| 2 | Usage or schema error — including an unknown `schema_version`, which fails loudly by design, and "no store given and none saved". |
| 3 | For `verify`: the chain is intact but capture is INCOMPLETE — attested runs with declared gaps or re-derived count mismatches. Integrity failure (1) takes precedence; the completeness line prints either way. |
| 4 | For `verify` and `prove --check`: the files are intact, but the signer is not a key you required (`Signer MISMATCH`). The pack commands report this in words and exit 1. |
| 130 | Cancelled (Ctrl-C or closed input). |

A typo'd command gets a suggestion instead of only usage text:
`Did you mean agenttrace verify?`

## Bare invocation — the home screen

```bash
agenttrace
```

Prints, in plain language, where your record lives (once set up) and
the four everyday commands — or, if nothing is set up yet, the two
commands to start with (`setup`, `demo`). Never an argparse error.

## setup — first-run wizard

```bash
agenttrace setup [--yes] [--store PATH] [--anchors PATH] [--environment NAME]
```

Asks a few plain questions — where the record lives, a name for this
machine/setup, whether to turn on signed anchors — and does the rest:
creates the signing key (mode 600, never printed) and an Ed25519
keypair if the `cryptography` package is available, writes a 4-event
starter trace if the store is new, signs the current head, and saves
the answers so later commands need no paths.

| Flag | Purpose |
|---|---|
| `--yes` | Accept every default without asking. |
| `--store` | Where the audit record lives (default `./agenttrace-store.jsonl`, saved as an absolute path). |
| `--anchors` | Where the anchor log lives (default: the store path with `.anchors.jsonl`). |
| `--environment` | Name for this machine/setup; recorded on signed anchors (default `local`). |

Success output ends with:

```
Saved your settings to ~/.agenttrace/config.json.
From now on these just work, no paths to remember:
  agenttrace verify     — check the record is intact
  agenttrace anchor     — sign the latest state of the record
  agenttrace witness    — add the anchor to the witness log you publish
  agenttrace demo       — a 60-second tour of what this does
  agenttrace dashboard  — the visual view (read-only)
```

## demo — the 60-second tour

```bash
agenttrace demo [--interactive]
```

A self-contained narrated tour in a temporary directory: record 4
events, verify, flip one fact in event 2 and watch verification fail
at exactly seq 2, sign the head, verify against the anchor. Nothing
outside the temp directory is touched.

| Flag | Purpose |
|---|---|
| `--interactive` | Pause for Enter between steps. |

Success output, in part:

```
== 2. Verify: recompute every hash, end to end
   Chain OK — 4 events, every hash verified.
== 3. Someone edits the record — flip one fact in event 2
   verification fails at exactly seq 2 — the edit cannot hide.
```

## integrate — wire AgentTrace into an existing project

```bash
agenttrace integrate [--yes] [--home DIR] [--project DIR] [--source NAME] [--command CMD]
```

A guided setup that explains every setting before asking about it.
It changes nothing in the project's code. It creates one integration
folder holding `integration.json` (the configuration, in the open),
`store.jsonl`, `anchors.jsonl` (when signing is on), a
`<name>-trace.sh` wrapper script, and a `<name>-verify.sh` script.
If you give it a command, it offers to run it immediately as the
record's first entry and explains the verification result.

| Flag | Purpose |
|---|---|
| `--yes` | Accept every default without asking. A bad project path or an unquotable command then fails cleanly and creates nothing. |
| `--home` | Integration folder to create (default `./agenttrace-integration`). |
| `--project` | Project folder commands run in (default: current folder). Must exist. |
| `--source` | Source name stamped on events (default: slug of the project folder name). |
| `--command` | The command to trace (default: none — decide per run). |

Success output ends with the created files, the first run's verdict
(`Chain: OK · Anchor: OK` when signing is on), and the day-to-day
commands.

## dashboard — the read-only visual view

```bash
agenttrace dashboard [--store PATH] [--anchors PATH] [--host HOST] [--port PORT]
```

Serves the single-page dashboard over the store: fleet graph, trace
ribbon, span tree, decision records, event stream, incidents, replay,
trace compare, chain status, and — when an anchor log is given — the
signed-anchor status. When the record carries a cost seal, the
overview shows a **Sealed costs** panel: the per-customer totals the
seal commits, re-verified in the dashboard (a seal whose totals no
longer match is shown as SEAL UNVERIFIED, never silently fine); a
record with no seal shows an explicit "No sealed costs" state.
Read-only absolutely: every non-GET request is
rejected with 405.

| Flag | Purpose |
|---|---|
| `--store` | Store JSONL (default: saved path). |
| `--anchors` | Anchor log (default: saved path). |
| `--host` | Interface to serve on (default `127.0.0.1`). |
| `--port` | Port to serve on (default `8765`). |

Success output:

```
AgentTrace dashboard (read-only) -> http://127.0.0.1:8765/ store=<path> fleet_root=(unset)
```

The same server is reachable as a module (used for the live drill
demo): `python -m dashboard.server --store <store.jsonl>` and
`python -m dashboard.run_demo`.

## ingest — producer artifacts into a store

```bash
agenttrace ingest --store PATH [--canary F] [--gate F] [--blastradius F]
                  [--ledger F] [--factoryfloor F] [--chaos F] [--mcp F]
                  [--drop F] [--trace-id ID] [--source NAME]
```

Runs the matching ingestor per artifact, appends the events, and
verifies the store afterwards. Passing no artifact is a usage error
(exit 2).

| Flag | Artifact |
|---|---|
| `--canary` | agent-canary verdict JSON |
| `--gate` | agent-gate audit JSONL |
| `--blastradius` | blast-radius audit JSONL |
| `--ledger` | agent-ledger OTLP JSON export |
| `--factoryfloor` | factory-floor-agent trace JSONL |
| `--chaos` | agent-chaos report JSON |
| `--mcp` | MCP (Model Context Protocol) session transcript: JSON-RPC messages, one per line or a JSON array; each `tools/call` request/response pair becomes one event (unanswered calls are recorded as `no_response` at the end) |
| `--drop` | Generic drop JSONL from any project (see [../INTEGRATION.md](https://github.com/hsooligan95/agent-trace/blob/main/INTEGRATION.md)) |
| `--trace-id` | Fallback trace ID for loose drop lines |
| `--source` | Fallback source for loose drop lines |
| `--attest-completeness` | Drop ingest only: wrap the session in capture-completeness attestation events (run started/finished with the re-derivable expected count), so `verify` can report the run COMPLETE. Idempotent on re-ingest — a session already attested is not attested twice. |

Drop ingest is idempotent: every drop event carries a `drop_id`, and
lines already in the store are skipped and reported.

Success output:

```
ingested 117 events from agent-canary verdict JSON (samples/canary-verdict.json)
ingested 5 events from drop file (drop.jsonl); 12 already in store, skipped
store now holds 122 events; chain ok=True
```

## verify — check the chain (and the signed head)

```bash
agenttrace verify [--store PATH] [--anchors PATH] [--witness PATH]
```

Recomputes every hash in the store. With `--anchors` (or a saved
anchor path), it also checks the signed head against the anchor log —
strict mode. Note: after `agenttrace setup`, a bare `agenttrace
verify` picks up the saved anchor path automatically.

With anchors checked, `verify` also cross-checks the witness log:
the one named by `--witness`, or — without the flag — the witness
log found beside the anchors by the usual convention, when one
exists. A failing witness check prints `Witness FAILED` and exits 1;
an explicit `--witness` path that does not exist exits 2.

Success output:

```
Chain OK — 117 events, every hash verified.
Anchor OK — chain intact and head anchored (117 events, head 0123abcd…, anchored 2026-12-15T…)
```

Failure output (exit 1):

```
Chain BROKEN at seq 8: hash mismatch: stored event content was altered (117 events in store)
Anchor FAILED — store extends the anchored head by 3 event(s); the extension is not anchored yet
```

An empty store whose anchors record signed events fails as deleted
history; an empty store with no anchors verifies as "record is empty
— no events yet, nothing anchored".

`verify` always prints a second, separate verdict — **completeness**,
which is not integrity. Producers can attest a run's expected event
count in the record itself (`capture_run_started` /
`capture_run_finished` / `capture_gap` events; see `ingest
--attest-completeness`); verification re-derives each attested run's
count from the events actually present between its markers, never
from the attestation's claim:

```
Completeness: COMPLETE — 2 attested run(s), counts re-derived, no gaps
Completeness: INCOMPLETE — run 'nightly-7': declared capture gap after seq 41 …
Completeness: NOT ATTESTED — no capture-completeness events in this record
```

COMPLETE and NOT ATTESTED exit 0 (a legacy record with no
attestations verifies exactly as before — NOT ATTESTED is a
statement about the record, not a pass and not a failure);
INCOMPLETE exits 3, so a chain can be intact but incomplete and
automation can tell that from tampering. When the store's latest
anchor carries a signer-isolation grade, `verify` also prints it —
as a recorded measurement of the signing environment, not a
verdict on the record (see `anchor --signer-isolation`).

## anchor — sign the current head

```bash
agenttrace anchor [--store PATH] [--anchors PATH] [--environment NAME]
                [--alg auto|hmac|ed25519]
```

Signs the store's current head and appends it to the anchor log.
Refuses when the chain is broken or the existing anchor log does not
itself verify.

| Flag | Purpose |
|---|---|
| `--environment` | Where this anchor was taken (`ci`, `local`, …). |
| `--alg` | `auto` (default): Ed25519 when its key exists, else HMAC. `ed25519` requires the keypair (run `setup` to create one). `hmac` uses the shared secret. |
| `--signer-isolation` | Measure the signing environment at anchor time — key class/source, key-file permissions, key owner vs the anchoring process's user, whether the key sits under roots the producing environment can reach — grade it by the published rubric in `ci/SIGNER_ISOLATION_SPEC.md`, and record the measurement + grade in the anchor entry, inside the signed payload. Grades: `co-located` (any producer-reach fact holds — the honest grade for a same-user dev setup), `separated-user`, `remote` (reserved; no current code path produces it), `unknown` (unmeasurable — never upgraded). Opt-in: without the flag, anchors are byte-identical to before. |
| `--tsa [URL]` | Also get an RFC 3161 trusted timestamp for the signature from a Time Stamping Authority (bare `--tsa`: FreeTSA). The token proves the signature existed at that time, independent of anyone's clock. It is stored on the entry outside the signed payload — it is self-authenticating, because the TSA signed the imprint of the signature itself. A failed request is recorded on the entry and never blocks the anchor. Every anchor also commits a **Merkle root** over the event hashes (used by `prove`). |

Success output:

```
anchored 117 events, head 0123abcd… signature 4567efab… (ed25519) -> <anchors path>
timestamped by https://freetsa.org/tsr at 2026-12-15T21:03:11+00:00 (RFC 3161)
```

## witness — publish-proof for anchors

```bash
agenttrace witness [--anchors PATH] [--out PATH] [--verify]
```

Without `--verify`: appends a witness record for the anchor log's
latest anchor (digest, head, event count) to the witness log.
Witnessing the same anchor twice is refused. With `--verify`:
cross-checks the witness chain, the anchor log, and that every
witnessed digest still matches a real anchor entry.

| Flag | Purpose |
|---|---|
| `--out` | Witness log (default: `<anchors>.witness.jsonl`). |
| `--verify` | Check instead of appending. |

Success output:

```
witnessed anchor for 117 events (digest 89ab…) -> <witness path>
publish that witness file somewhere public (a public repo, a web page) — that is what makes the history un-rewritable.
Witness OK — 3 witnessed anchor(s) match the log
```

## query — filter events

```bash
agenttrace query [--store PATH] [--trace-id ID] [--agent NAME]
                 [--source NAME] [--type TYPE] [--kind KIND]
```

Prints one line per matching event, then a count footer. Filters
combine (all must match). There is no `--instance` flag on the CLI;
the query layer supports instance filtering for the dashboard.

Success output:

```
#  8 2026-… agent-gate   policy_decision  agent=agent-gate tool -> deny (…)
-- 1 of 117 events matched
```

## render — one-page timeline

```bash
agenttrace render [--store PATH] [--trace-id ID] [--out FILE]
```

Renders a Markdown tree/timeline from the store alone — per-trace,
per-source branches, a decision-records section, and the chain
verdict. Prints to stdout, or writes `--out`.

Success output with `--out`:

```
rendered 117 events -> timeline.md
```

## replay — step through a trace

```bash
agenttrace replay [--store PATH] --trace-id ID [--step] [--upto-seq N]
```

Reconstructs the state a trace implied at a point: producers seen,
decisions so far, cost so far. The replay clock is the last event's
own timestamp, never wall time, so replays are deterministic. An
unknown trace ID is a usage error (exit 2).

| Flag | Purpose |
|---|---|
| `--trace-id` | Required. The trace to replay. |
| `--step` | Print each event as it is stepped through. |
| `--upto-seq` | Reconstruct state at this `seq` instead of the end. With `--step`, printing stops there. |

Success output ends with:

```
state @ seq 55 (55 events, last 2026-…)
  agent-canary         blocked  events=2 last=compare_verdict
  DECISION #3 agent-canary.compare: BLOCK
  cost so far: $0.57313 (42 spans, 31 billable steps)
```

## diff — compare two traces

```bash
agenttrace diff [--store PATH] --trace-a ID --trace-b ID [--store-b PATH]
```

Compares two traces event-class by event-class (`source / type /
kind`): classes present in only one trace, count differences, the
first sequence divergence, differing decision choices, and the cost
delta. Timestamps, `seq` numbers, and hashes are identity, not
behavior, and are excluded — two honest re-runs of the same work diff
clean.

| Flag | Purpose |
|---|---|
| `--trace-a`, `--trace-b` | Required. The two trace IDs. |
| `--store-b` | Second store file (default: the same store). |

Success output (exit 0):

```
trace-a: 117 events · trace-b: 117 events
traces are behaviorally identical (event classes, order, decisions, cost)
```

Divergences print as `DIVERGENCE [kind] detail` lines, followed by a
count, and the command exits 1.

---

## evidence — the assessor-ready pack

```bash
agenttrace evidence [--store PATH] [--anchors PATH] [--witness PATH]
                    [--format md|html|pdf] [--out FILE]
```

Verifies the record first (chain, anchors, witness), then generates
the pack from that verification run — so a tampered record can only
produce a pack stamped NOT VERIFIED. Contents: the verdict (including
the honest "anchored through event N of M" state for a live record),
integrity details (including the RFC 3161 timestamp state when the
anchor carries one), the record inventory, failed runs, recorded cost
and redaction evidence, a control mapping (EU AI Act Art. 12/19, NIST
SP 800-53 AU-2/3/6/9/11, SOC 2 CC7.2/7.3) with per-requirement gaps,
the pack's limits, and self-verification instructions.

`--format html` emits one self-contained file that re-verifies the
record **in the reader's browser**: the chain is recomputed and the
Ed25519 anchor signatures checked with WebCrypto, live, from the data
embedded in the file. Exit code: 0 when verified (or verified-with-
declared-extension), 1 when any check failed.

`--format pdf` emits the same pack as a printable PDF (generated
with a minimal standard-library writer — no extra dependency) ending
in an **auditor signature block**: blank lines for the auditor's
name, organization, date, verdict and signature, with the record's
head hash, event count, latest anchor reference and verification
verdict printed beside them for cross-checking, plus any independent
verification references the record carries (witness digest, Rekor
log index, RFC 3161 stamp). A NOT VERIFIED pack is stamped as such
on page 1 and in the signature block — it cannot look signable.
Write it with `--out`.

## bundle — one file an assessor can keep

```bash
agenttrace bundle [--store PATH] [--anchors PATH] [--witness PATH] --out FILE.zip
```

A zip containing the store, the anchor log, the witness log (when
present), `evidence-pack.md`, `RETENTION.md` (the retention
declaration: record period, basis — the six-month AI Act floor or the
operator's own recorded policy — and the retain-until date), and
`VERIFY.md` (plain-language verification instructions and the public
fingerprint). Built for handing a record to WORM / object-lock
storage the operator owns.

## prove — one event, proven, nothing else disclosed

```bash
agenttrace prove --store PATH [--anchors PATH] --seq N [--out FILE]
agenttrace prove --check FILE
```

Generates a proof that the event at `--seq` is in the signed record:
the event, its Merkle inclusion proof against the root committed in
a signed anchor, and the anchor entry itself. `--check` verifies a
proof file standalone — the event's hash, the proof path, the root,
and the anchor's own signature (for Ed25519 anchors this needs no
secret and no store). Exits 1 when no anchor with a matching Merkle
root covers the event, or when any check fails.

## coverage — which expected sources actually reported

```bash
agenttrace coverage --store PATH --expect FILE [--window-hours 24] [--record]
```

Compares the record against a declared expectation (`--expect`: JSON
`{"sources": [...]}` or one source per line) over the window. Prints
each source's event count and last-seen time, names the missing, and
exits 1 when any expected source is silent. With `--record`, the
coverage statement — including what was NOT captured — is appended to
the record as a chained event and signed at the next anchor.

## policy — the rules in force, on the record

```bash
agenttrace policy snapshot FILE [--store PATH] [--name NAME]
agenttrace policy set [--store PATH] [--retention-days N] [--legal-hold on|off]
```

`snapshot` records a policy / tool-registry file's SHA-256 digest as
a chained event, so "which rules governed this run?" has a provable
answer. `set` records a retention / legal-hold change the same way —
changing the rules is itself on the record. The evidence bundle's
RETENTION.md reads the latest recorded retention policy.

## approve — a human decision, bound to one action

```bash
agenttrace approve --store PATH --action-hash HEX --approver NAME
                   --decision approved|denied [--note TEXT]
```

Records a named human's approval (or denial) as a chained event,
bound to the hash of the exact action description (SHA-256 of its
canonical JSON, computed by the producer before dispatch). The
receipt cannot be re-pointed at a different action without breaking
its binding.

## witness --rekor — publish an anchor to the public transparency log

```bash
agenttrace witness --anchors PATH --rekor [--rekor-url URL]
agenttrace witness --anchors PATH --check-rekor [--rekor-url URL]
```

`--rekor` publishes the latest anchor to Sigstore's public Rekor
log (default; `--rekor-url` names another instance). Only Ed25519
anchors can be published — the anchor's own signature is the
submission, so no private key is involved. The CLI warns before
submitting: the entry (head hash, event count, public key) becomes
public permanently. That permanence is the point — it is a witness
the operator does not control. The response (entry UUID, log
index, inclusion proof) is appended to the witness log as a
`rekor` record in the same hash chain.

`--check-rekor` re-fetches every Rekor record's entry from the
live log and verifies it: the body binds to the same anchor
payload (Rekor stores entries in canonical hashed form — the
payload's SHA-256 in place of the content), the signature
matches, the RFC 6962 inclusion proof folds up to the root
hash the log returns, **and the checkpoint (signed tree head)
signature is verified against Rekor's published log key** —
the full chain from the operator's anchor to a tree head the
log itself signed (spec: ci/REKOR_CHECKPOINT_SPEC.md). Exit 1
if any record fails.

## provenance — the decision-provenance graph

```bash
agenttrace provenance --store PATH [--trace-id ID]
                      [--format json|dot] [--out FILE]
```

Exports the linked chain an assessor asks for: tool output →
decision → action, with the policy in force linked into each
decision. Every edge carries its basis: `explicit` (the payload
names the link — a shared call ID, span parenting, a producer's
`based_on_seqs`), `window` (ordering inside one trace — inference,
labelled as inference everywhere including the export header), or
`policy` (the latest policy snapshot/change before the decision,
with its file SHA-256 on the edge). JSON is the full
nodes/edges/decisions data; `dot` renders Graphviz with window
edges dashed. Exit 0.

## cost — cost records and sealed per-customer totals

```bash
agenttrace cost record --store PATH --customer NAME --amount 1.25
                       [--decision-seq N] [--model M]
                       [--input-tokens N] [--output-tokens N]
                       [--note TEXT]
agenttrace cost totals --store PATH [--customer NAME]
agenttrace cost seal    --store PATH
agenttrace cost verify  --store PATH
```

`record` appends a first-class `cost_record` event. Amounts are
decimal strings summed with `Decimal` — never floats — and the
CLI rejects anything that is not a valid non-negative decimal.
`seal` appends a `cost_seal` attestation committing the
per-customer totals, the cost-event count, the head it seals, and
a Merkle root over the cost events' hashes; the seal is signed at
the next anchor like every event. `verify` re-derives the totals
and the root from the sealed prefix and names any drift. Exit 1
when verification fails or no seal exists. A seal proves the
totals match the cost events in the record; it cannot prove a
producer reported its costs completely.

## erase — crypto-shredded erasure

```bash
agenttrace erase keygen --keyring PATH --subject ID
agenttrace erase shred  --store PATH --keyring PATH --subject ID
                        --confirm
agenttrace erase report --store PATH [--keyring PATH] [--out FILE]
```

Per-subject encryption for GDPR-style erasure (full spec +
adversarial review: ci/ERASURE_SPEC.md). Producers encrypt a
subject's payloads at capture under that subject's AES-256-GCM
key (held in the operator's keyring file, mode 600, outside the
record; the record itself only ever holds a one-way subject
reference and ciphertext). `shred` destroys the subject's key and
appends a signed-at-next-anchor `erasure_receipt`: the payloads
become unrecoverable while the chain still verifies end to end.
`--confirm` is required — destruction is irreversible. Scope,
stated plainly: plaintext-captured events, event metadata,
keyring backups, and pre-erasure store copies are not affected.

`erase report` re-verifies every erasure the record claims: for
each `erasure_receipt` it checks the chain still verifies, the
destroyed key is absent from the keyring (by the receipt's key
fingerprint — pass `--keyring`; without it this check is
UNCONFIRMABLE, never assumed), every sealed envelope for the
subject still fails decryption, and the sealed count matches the
receipt. The output is a standalone Markdown attestation (verdict
per receipt, method statement, the honest limits above) suitable
for a GDPR-style erasure file, with an operator/DPO signature
line. A record with no receipts reports NO ERASURES RECORDED —
a plain statement, never a pass. Exit 0 = VERIFIED or NO
ERASURES RECORDED, 1 = any receipt FAILED or UNCONFIRMABLE.

## replay-verdict — re-derive a trace's decisions

```bash
agenttrace replay-verdict --store PATH --trace-id ID
                          [--against ID] [--store-b PATH]
                          [--record]
```

Re-derives every decision record in the trace from its recorded
inputs, under the producer conventions the record carries:
factory-floor groundedness (each claim's flag recomputed against
the recorded threshold), canary (the record's evidence checked
verbatim against the trace's compare_verdict event), gate (the
decision's call ID matched to the recorded tool event). Each
decision is VERIFIED, DIVERGED (the field and both values are
named), or UNVERIFIABLE (no recorded basis — a first-class
outcome, never folded into VERIFIED). `--against` adds a
cross-run equivalence verdict (MATCH / DIVERGED) against a second
trace. `--record` appends the verdict to the record itself.
Exit 0 = VERIFIED/MATCH, 1 = DIVERGED, 2 = nothing to judge.
This re-derives decisions from recorded inputs; it does not
re-run producer code.

## questionnaire — a security questionnaire answered by the record

```bash
agenttrace questionnaire [--store PATH] [--anchors PATH]
                         [--witness PATH] [--format md|json]
                         [--out FILE]
```

Answers a CAIQ/SIG-style security questionnaire (15 questions:
logging integrity, retention, erasure/data-subject rights, change
control, incident evidence, independent witnessing/timestamping,
cost accountability) **from the record's live verified state** —
never from boilerplate. Each answer is derived at generation time
(the chain and anchors are re-verified, the latest policy events,
erasure receipts, coverage attestations, approvals, witness and
Rekor records, TSA stamps and cost seals are read from the record
itself) and carries its evidence pointer (seq numbers, anchor
references, verification results). Anything the record cannot
support is answered **NOT EVIDENCED**, naming what is missing; a
broken chain degrades every answer. The questions are CAIQ/SIG-
style mappings at control-domain granularity, labelled as such —
not the official instruments. Spec: ci/QUESTIONNAIRE_SPEC.md.
Exit 0 = chain OK, 1 = chain broken.

## retention — the record's retention policy, on the record

```bash
agenttrace retention show [--store PATH] [--anchors PATH]
agenttrace retention set  --days N [--store PATH] [--anchors PATH]
```

Retention is a policy event in the record (signed at the next
anchor), not a mutable setting: `show` folds the record's policy
events into the effective value — days, the seq that set it,
whether an anchor covers it, legal-hold state — and compares it
against the EU AI Act Art. 19 six-month floor for high-risk-system
logs. `set` records a new value through the same policy mechanism
the `policy` command uses, and **warns without blocking** when the
value is below that floor, or lower than a value an anchor already
covers (an operator must not silently shrink a signed
declaration). The assessor bundle's RETENTION.md derives from the
same effective value, floor comparison included. Spec:
ci/RETENTION_SPEC.md.

## redact-report — prove the record's redactions

```bash
agenttrace redact-report [--store PATH] [--out FILE]
```

Redaction happens at capture; this command verifies it after the
fact. Every stored payload is re-run through the capture
scrubber: a redaction-record event that scrubs further was
incompletely redacted; an event with no redaction record that
would fire entered the store un-redacted (named by seq, with the
pattern classes). Recorded pattern classes must be known classes,
and each recorded match count must be backed by replacement
tokens present in the payload. Output is a standalone Markdown
report with the honest limit in print: the pattern set is
regex-based, so "no match" means no known-pattern match — not a
proof that no PII of any shape exists. Verdicts: VERIFIED /
FAILED / NO REDACTIONS RECORDED (a plain statement, not a pass).
Exit 0 = VERIFIED or NO REDACTIONS RECORDED, 1 = FAILED.

## export-otel — the record as OpenTelemetry spans

```bash
agenttrace export-otel [--store S] [--anchors A] [--out FILE]
```

Exports the record as OTLP/JSON (`ExportTraceServiceRequest`) using
the OpenTelemetry GenAI semantic conventions (v0.1.0 — still
Development status upstream; the names are pinned to that release).
One root span per trace (`invoke_agent <agent>`), one child span per
event (`execute_tool <tool>` for tool calls). Every span carries its
event's `agenttrace.seq` / `agenttrace.hash` / `agenttrace.prev_hash`,
so the exported graph is itself checkable, and every root carries
`agenttrace.verified` from a live chain verification — a broken
record exports with `verified=false`, never true. Span IDs are
derived deterministically from the trace ID and seq, so re-exporting
the same record produces byte-identical output. Exit 0 when the
record verifies, 1 when it does not.

## export-siem — the anchors as SIEM security events

```bash
agenttrace export-siem [--store S] [--anchors A]
                       [--format cef|hec] [--out FILE] [--webhook URL]
```

One security event per anchor in the anchor log, in ArcSight CEF or
Splunk HEC form (spec: [../ci/SIEM_EXPORT_SPEC.md](https://github.com/hsooligan95/agent-trace/blob/main/ci/SIEM_EXPORT_SPEC.md)).
Each event carries the head hash, key ID, event count and the
**live verification verdict** for that anchor (chain + anchor-log
signatures + anchored-prefix head, re-checked at export). A failed
anchor exports as FAILED (CEF severity 9) — it is never dropped and
never marked OK. `--webhook` additionally POSTs the events as HEC
JSON to the given URL. Exit 0 when every anchor verifies, 1 when
any is FAILED, 2 on a webhook/transport failure.

## attestation — an in-toto attestation of the verification

```bash
agenttrace attestation [--store S] [--anchors A] [--dsse] [--out FILE]
```

Exports an [in-toto](https://in-toto.io) Statement v1 whose subject
is the record (digest = the head hash) and whose predicate is the
live verification verdict: chain OK or broken, event count, the
latest anchor and its Merkle root (spec:
[../ci/INTOTO_SPEC.md](https://github.com/hsooligan95/agent-trace/blob/main/ci/INTOTO_SPEC.md)). A broken record
produces a statement saying so — the predicate never claims what
verification did not return. `--dsse` wraps the statement in a DSSE
envelope signed with the record's Ed25519 key (PAE encoding, key ID
= the anchor key fingerprint). There is deliberately no
shared-secret fallback: without the Ed25519 key the statement is
exported unsigned and labelled so. Exit 0 when the chain verifies.

## access — who touched the evidence

```bash
agenttrace access [--store S]
```

Whenever `evidence`, `bundle` or `questionnaire` writes an artifact
to a file, a receipt is appended to the record's **access log**
(`<store>.access.jsonl`): a hash-chained sidecar naming the actor,
the action, the artifact and its SHA-256, and the store head the
artifact was generated from. `access` lists the receipts and
verifies the access log's own chain — an edited or deleted receipt
fails verification, naming the seq. (A record with no access log
verifies as "no access log": absence is not corruption.)

## verify-receipt — third-party agent-governance receipts

```bash
agenttrace verify-receipt FILE [--trust TRUSTFILE]
```

Verifies signed receipts AgentTrace did not produce: the bilateral
receipt chains proposed for Microsoft's agent-governance-toolkit
(#1249), the Nobulex `decision_receipt` conformance shape, and Acta
envelopes. Each receipt's Ed25519 signatures are checked over the
RFC 8785 (JCS) canonical form, the receipt chain linkage
(`previousReceiptHash`) is re-derived, and the covenant hash can be
pinned. Keys come **only** from the local trust file — a key
embedded in the receipt file is never trusted. Verdicts are
VERIFIED / FAILED (naming the check and receipt index) /
MALFORMED; exit 0 / 1 / 2. Verification proves signatures and
linkage under the pinned keys — not that the underlying action
happened (spec: [../ci/RECEIPT_VERIFY_SPEC.md](https://github.com/hsooligan95/agent-trace/blob/main/ci/RECEIPT_VERIFY_SPEC.md)).

## verify-bundle — a Tracekit .tkb bundle

```bash
agenttrace verify-bundle FILE --trust TRUSTFILE [--record --store S]
```

Verifies a Tracekit `.tkb` bundle under a pinned trust config:
manifest hashes, JCS record hashes and Ed25519 signatures, the
run chain and key-epoch timeline, the C2SP checkpoint note against
the **pinned** log key, witness cosignature quorum, and RFC 6962
inclusion for key records and run boundaries. Verdicts are
VERIFIED / TAMPERED (naming the record) / FAILED (naming the
check) / UNSUPPORTED (v1 bundles, run-set bundles, and features
past the verified subset — declared, never guessed). Signer
isolation is reported verbatim from the bundle. `--record`
appends the verdict to a record as an attested `tkb_verdict`
event. Bundle keys are never self-trusted (spec:
[../ci/TKB_VERIFY_SPEC.md](https://github.com/hsooligan95/agent-trace/blob/main/ci/TKB_VERIFY_SPEC.md)).

## verify-logsiegel-receipt — a Logsiegel inclusion receipt

```bash
agenttrace verify-logsiegel-receipt FILE [--trust TRUSTFILE] [--json]
```

Verifies a Logsiegel single-entry receipt: the entry, its
RFC 6962 inclusion proof, and the Ed25519-signed checkpoint,
checked against a log key pinned out-of-band (PEM, raw hex, or a
JSON trust file). Without a pinned key the verdict is UNVERIFIED,
never VERIFIED. It proves inclusion of one entry in a signed
tree — nothing about the entry's truth or the log's completeness
(spec: [../ci/LOGSIEGEL_RECEIPT_SPEC.md](https://github.com/hsooligan95/agent-trace/blob/main/ci/LOGSIEGEL_RECEIPT_SPEC.md)).

## conformance — run the published conformance kit

```bash
agenttrace conformance [--kit DIR]
agenttrace conformance --interop [--kit DIR]
```

Runs the conformance kit in `conformance/` (the format spec is
`docs/FORMAT.md`): 40 vectors whose golden expectations derive from
a real 314-event record — event hashes, the head hash, a Merkle
inclusion proof checked against the anchor's signed root, an
Ed25519 anchor vector (public key only) — plus five negative
variants (bit-flipped payload, reordered events, rechained store,
wrong-key anchor, truncated store), each pinned to the exact check,
seq, and failure detail a conforming verifier must produce. Prints
per-vector PASS/FAIL; exit 0 only when every vector reproduces.
A third party implementing the format runs the same kit against
their own implementation's outputs — the vectors are data, not
AgentTrace internals.

`--interop` runs the interop kit in `conformance/interop/`: 26
vectors pinning the verdicts of `verify-bundle` and
`verify-receipt` on OTHER producers' artifacts. The goldens are
byte-identical copies of the producers' own published artifacts
(Tracekit's golden bundles; the agent-governance test vectors),
each pinned by sha256 in the kit; the negatives (tampered
signature, pinned-key mismatch, broken linkage, truncation,
unsupported format features) are pinned to the exact verdict and
failure detail. The one honest gap: the agent-governance bilateral
receipt profile has no published example receipt, so it carries no
golden vector — the kit's README says why. A malformed kit
manifest (either kit) is a plain-language usage error, never a
traceback.

## Framework producers — LangChain, CrewAI and MCP (library)

Not CLI subcommands: importable producers that write framework
runs into a store as they happen.

```python
from agenttrace.producers.langchain import AgentTraceCallbackHandler
handler = AgentTraceCallbackHandler(store_path="record.jsonl")
# pass `handler` in your LangChain callbacks=[...] as usual

from agenttrace.producers.crewai import AgentTraceCrewListener
listener = AgentTraceCrewListener(store_path="record.jsonl")
# pass listener.step_callback / listener.task_callback to your crew

from agenttrace.producers.mcp import MCPRecorder
recorder = MCPRecorder(store_path="record.jsonl")
# feed every JSON-RPC message through recorder.handle(msg);
# recorder.close() records any unanswered tools/call as no_response.
# Or ingest a saved transcript: `agenttrace ingest --mcp FILE`.
```

The LangChain handler implements the callback interface
(LLM/tool/chain/agent callbacks, errors included) and preserves
the framework's own run/parent IDs as the trace correlation. The
CrewAI listener fits its step/task callback points and preserves
the fields CrewAI emits; CrewAI callbacks carry no run IDs, so one
listener instance is one trace — no linkage is invented. The MCP
recorder is pure dict processing (no MCP SDK): it pairs `tools/call`
requests with their responses by JSON-RPC id, captures the
`initialize` handshake identities, and preserves a `_meta`
traceparent (SEP-414) when the client sends one — its trace ID
becomes the event's trace ID. Tool arguments and results pass
through the same capture redaction as every other producer. All
three modules import cleanly with the frameworks absent
(lazy/defensive imports) — the events they emit are ordinary
AgentTrace events, verified by the same chain as every other
producer. Framework integrations are table stakes for adoption;
what they feed is the differentiated part.

## Companion entry point: agenttrace-run

Not a `cli.py` subcommand — a separate console script
(`python -m agenttrace.run`) that runs any command as a traced run.
Full detail in [../INTEGRATION.md](https://github.com/hsooligan95/agent-trace/blob/main/INTEGRATION.md).

```bash
agenttrace-run --store S --source NAME [--trace-id ID]
               [--capture-output] [--capture-stderr]
               [--ingest-jsonl FILE …] -- <command> [args…]
```

| Flag | Purpose |
|---|---|
| `--store` | Required. Store JSONL. |
| `--source` | Required. Source name stamped on the run. |
| `--trace-id` | Reuse one trace ID across invocations to make several runs one trace. |
| `--capture-output` | Record each stdout line as a `stdout_line` event, in full, and echo it back. |
| `--capture-stderr` | Record each stderr line as a `stderr_line` event, in full, and echo it back. |
| `--ingest-jsonl` | Existing JSONL/log file to ingest after the run (repeatable). Full AgentTrace events are kept as-is; other JSON objects become `external_event`; plain text lines become `log_line`. |

It records `run_started` / `run_finished` (exit code + duration),
ingests the child's drop file, verifies the chain, prints
`agenttrace-run: trace_id=… exit_code=… chain_ok=True`, and exits
with the command's own exit code (1 instead if the chain is broken).
