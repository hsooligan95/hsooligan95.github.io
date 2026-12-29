# FAQ — the detailed reference

> This is the deep-reference FAQ: the full diligence document behind the short buyer FAQ on the [product site](https://hsooligan95.github.io/demos/faq.html). Every answer is drawn from verified product sources, each section names its sources, and questions no source can answer are listed as UNANSWERED at the end rather than glossed over. Compiled 2026-12-29; dated figures in it (for example the test-suite count) are as of that date — the suite has grown since. For the short version, start at [[Home]].

---


Every question a buyer, technical evaluator, assessor, or skeptic
could plausibly ask, answered only from verified product facts.
Each section ends with its sources. Anything the sources do not
answer is listed, unanswered, at the end — that list is a product
backlog input, not a gap in this document.

Standing facts used throughout: test suite **1,113 tests** (repo
record, 2026-12-29); the software is MIT-licensed and runs on your
own machines; the PyPI distribution name is `agenttrace-evidence`
— built and install-tested, **not yet uploaded**, so install today
is from the GitHub repo.

---

## 1. Buyer / founder questions

**Q1. What is AgentTrace, in one sentence?**
A tamper-evident, hash-chained audit record for AI agent runs:
every run, decision, and tool call lands in one append-only record
whose head is signed and anchored outside the record, so an
assessor can re-verify it independently — with no account with you
and, with public-key anchors, no secret of yours.

**Q2. What problem does it solve?**
Your prospect's security team asks: "How are your agents' actions
logged, and can those logs be altered?" Logs in a database you
control answer neither half — anyone with write access can edit a
row, and the edited row looks like any other. AgentTrace makes an
edit detectable at the exact event, and a full rewrite detectable
against the signed, witnessed anchors.

**Q3. Why not just keep our logs in Postgres / our existing database?**
You can, and for live debugging you probably should. The difference
is what a row can prove. A database row is editable by anyone with
write access and nothing in the record itself shows it changed. An
AgentTrace event is bound to its neighbours by hashes, its head is
signed under a key, and the anchors are witnessed outside the
store — an assessor checks the record without trusting your
database, your admin, or you. The trade is real: the store is a
file, not a query engine (linear-filter `query`, no SQL, no
indexing). AgentTrace is the evidence locker, not the database.

**Q4. Why not just use Langfuse / LangSmith / Phoenix?**
Different question, different tool. Observability platforms are
for **debugging**: live traces, sampling, retention limits, evals,
prompt management — a view for the team building the agent, stored
in an editable database. AgentTrace is for **proof**: every event
kept, decision records fenced to computed decision points, a
signed and externally witnessed head, verification an outsider can
run. The intended shape is both: debug in your tracing platform,
prove from AgentTrace. If your assessor accepts a Langfuse export
as evidence, you don't need AgentTrace — some do; the product
exists for the reviews where they don't.

**Q5. How much does the software cost?**
The software is MIT-licensed and runs on your own machines: no
hosted service, no account, no per-event pricing. Your costs are
the disk the store uses and the CPU to hash events. The one
optional dependency is the `cryptography` package, needed only for
Ed25519 (public-key) anchors and crypto-shredded erasure:
`pip install "agenttrace-evidence[signing]"` (once the PyPI upload
lands; today, install from GitHub — see Q8). The paid offer is the
pilot (Q6); post-pilot pricing is deliberately not yet set — the
status, and why, is answered in full at Q61.

**Q6. What does the pilot cost, and what are the exact terms?**
**$2,500 fixed, four weeks, one production workflow.**
$1,250 on signature, $1,250 on delivery. **The acceptance clause:**
if your assessor won't accept the evidence pack format, you don't
pay the second half — the second $1,250 is waived. Nothing
automatic afterwards: no auto-renewal, no conversion clause. If it
didn't work, you keep the record, the pack, and the report, and
the instrumentation is removable in an afternoon.

**Q7. What do we get at the end of the pilot?**
Four deliverables: (1) your workflow instrumented and running
AgentTrace in your environment; (2) a NIST SP 800-53 / EU AI Act
Article 12 evidence pack generated from the verified record —
chain re-verified before generation, gaps declared in the pack,
not papered over; (3) the tamper-test result on your data, in
writing; (4) a short report: what the record shows about the
workflow, what it doesn't cover, and what full deployment would
take. Week by week: Week 1 instrument and first verified chain;
Week 2 fenced decision records; Week 3 tamper test and anchor
walkthrough (your assessor welcome on the call); Week 4 pack
delivery, assessor walkthrough, go/no-go.

**Q8. How do we install it today?**
From GitHub: `pip install git+https://github.com/hsooligan95/agent-trace`
(Python 3.10+). The PyPI package `agenttrace-evidence` is built
and install-tested but **not yet uploaded** — the upload needs the
maintainer's PyPI API token (see PUBLISH.md). Only the
distribution name is `agenttrace-evidence`; the import
(`import agenttrace`) and commands (`agenttrace`, `agenttrace-run`)
are unchanged. Note: the PyPI project named `agenttrace` belongs
to someone else — never install that expecting this product.

**Q9. How long does setup take?**
Self-serve setup is a plain-language wizard (`agenttrace setup`):
a few questions, every one with a default; it creates your signing
key, writes a 4-event starter trace, signs the first anchor, and
saves your paths so everyday commands need no file arguments.
`agenttrace demo` is a 60-second narrated tour (record → verify →
tamper caught → sign). In the pilot, instrumentation of one
workflow is Week 1's work — capture is a command wrapper, a
drop-file feed, or a one-file emitter; no rewrite of your system.

**Q10. Who is it for?**
The vendor who must prove, not the enterprise that demands proof:
founders / heads of engineering at 10–100-person AI agencies and
agent-platform teams whose deals stall in enterprise security
review over agent audit trails. The forcing function today is
security questionnaires in live deals, not regulation.

**Q11. Who is it not for?**
- Teams whose assessors already accept their existing log exports
  as evidence (Q4).
- Anyone who needs a **pre-execution policy gate** — a tool that
  decides tool calls *before* they run. AgentTrace records and
  proves; it does not gate execution. (Tracekit ships one;
  AgentTrace does not.)
- Buyers who need an enterprise vendor posture today — AgentTrace's
  own SOC 2, DPA, and SLA are unbuilt (named openly in the
  readiness checklist); that apparatus is required at the
  enterprise layer, not for agency pilots.
- Anyone shopping for a debugging/observability platform: no
  accounts, no alerting, no evals, no analytics — the only visual
  surface is a read-only dashboard over the store.

**Q12. Does our data leave our environment?**
No. The pilot runs in your environment, on your framework and your
cloud; the record of your agents' actions belongs to you. The
store format is documented (docs/FORMAT.md) and the core is
MIT-licensed — the pilot creates no lock-in.

**Q13. Is there a hosted / SaaS version?**
Not today. A hosted evidence vault (retention, key management,
multi-tenancy) is on the roadmap with a stated trigger, not a
date: it gets built **after** the first paid pilot produces signal
that buyers want it hosted — building it pre-signal is the trap
the readiness checklist names. Today the product is local files
you hold: a store, an anchor log, and a witness log meant to be
published where you choose. See Q65.

**Q14. What does it need from our stack?**
Nothing structural. AgentTrace never sits in your execution path,
and every integration is additive: wrap a command (any language),
append JSON lines to a drop file (any language that can append a
line), or copy a one-file Python emitter into a Python project.
Configuration is environment variables only. See §2, Q21.

*Sources §1: `agent-trace/README.md`; `agent-trace/docs/FAQ.md`
§§1, 9, 10; `agent-trace/docs/CONCEPTS.md`;
`agenttrace-pitch/PILOT.md`; `agenttrace-pitch/ONE_PAGER.md`;
`agenttrace-pitch/OBJECTIONS.md` §§5–6; `agenttrace-pitch/READINESS.md`;
`agent-trace/PUBLISH.md`; `dev-site/index.html` ("Asked in security
reviews").*

---

## 2. Technical evaluator questions

**Q15. How does the hash chain work?**
The record is three JSONL files: the store, the anchor log, and
the witness log. Each stored event carries `seq` (1-based
position), `prev_hash` (the previous event's hash; `"0"` × 64 at
seq 1), and `hash` = SHA-256 of the event's canonical form,
computed over the event **including** `seq` and `prev_hash` and
excluding only the `hash` field itself. Change any byte of an old
event and its hash no longer matches; delete or reorder events and
the `seq`/`prev_hash` links break. Verification walks the file in
order — schema gate, sequence, linkage, hash — stops at the first
failure, and names the exact `seq`.

**Q16. What is the canonical form? Is it RFC 8785 (JCS)?**
`canonical(obj) = json.dumps(obj, sort_keys=True, separators=(",", ":"))`
encoded as UTF-8 — keys sorted, no whitespace, Python's default
escaping (`ensure_ascii=True`). **It is NOT RFC 8785 (JCS):** it
agrees with JCS on plain ASCII string/integer data and diverges
elsewhere (key sorting by Unicode code point, non-ASCII escaped
rather than raw, Python `repr` number formatting — `1e-07`, not
JCS `1e-7`). A JCS implementation will produce different hashes
for events containing floats, non-ASCII keys, or control
characters and will fail verification. Verifiers must parse each
store line as JSON and re-canonicalize; hashing raw line bytes is
wrong. (AgentTrace's *receipt* verifier for other systems' formats
does use true JCS — a different format, never mixed.)

**Q17. Which signature algorithms sign the anchors?**
Two families, and one log can mix them. Anchor versions 1–2 are
**HMAC-SHA256** over the canonical signed payload (v1 single-trace,
v2 multi-trace); `key_id = sha256_hex(UTF-8(key))[:16]`. Version 3
is **Ed25519**: the base64 raw public key travels inside the entry,
`key_id = sha256_hex(raw public key bytes)[:16]`, and a verifier
must recompute that fingerprint from the entry's `public_key` and
reject the entry if it differs. The signed payload is the anchor
entry with `signature` and `tsa` removed. Each anchor also signs
the previous anchor's signature (`prev_anchor_signature`), so the
anchor log is itself a chain: editing or deleting a past anchor
breaks every later signature check. Anchor `anchored_at`
timestamps must be non-decreasing along the log.

**Q18. What is an anchor, exactly?**
A signed statement, kept in a separate file: "At this time, the
store held N events, its head hash was H, and it covered these
trace IDs" — plus a Merkle root over the store's event hashes
(§5 of FORMAT.md; present in every entry the current code writes
for a non-empty store). Anchored verification is strict: the chain
must be intact **and** its head must match an anchor exactly. A
store that has grown past its last anchor reports "extends the
anchored head by N event(s); the extension is not anchored yet" —
a freshness gap, never reported as verified. A store matching no
anchor fails with "no anchor matches this store's head …: the
history was rewritten or never anchored".

**Q19. What are the witness log and Rekor anchoring?**
The witness log is the anchor log's public counter: a hash-chained
JSONL, meant to be published where the operator cannot quietly
rewrite it, holding the SHA-256 digest of each complete anchor
entry plus the head and event count it saw. Witness verification
checks the witness chain itself, verifies the anchor log, confirms
every record's digest still matches a real anchor entry, and
cross-checks the fields each record echoes from its anchor
(`head`, `event_count`, `key_id`, `sig_alg`). Beyond that,
`agenttrace witness --rekor` publishes an Ed25519 anchor to
Sigstore's public Rekor transparency log — a witness the operator
does not control at all; the anchor's own signature is the
submission, the entry is public permanently, and
`witness --check-rekor` verifies it back (payload binding plus the
RFC 6962 inclusion proof) against the live log. One production
anchor sits in the public Rekor log at log index **4430772253**,
with inclusion proof and the log-signed checkpoint verified end
to end.

**Q20. What about RFC 3161 timestamping?**
Anchors can carry an optional `tsa` field: an RFC 3161 timestamp
token over the anchor's signature bytes (SHA-256 imprint),
requested from an independent Time Stamping Authority (default
`https://freetsa.org/tsr`, via `openssl ts`). The token proves the
*signature* existed at the stamped time — not that the events
happened then. It is self-authenticating and deliberately
**excluded from the signed payload** (it can only be obtained
after signing). Verification has two tiers, reported honestly:
with the TSA's CA file, full chain verification; without, the
imprint is checked against the signature and the token's own chain
of trust is reported as unchecked. Token verification is a
separate profile, outside the record format's verifier contract
(FORMAT.md erratum E12).

**Q21. How do Merkle inclusion proofs work?**
Each anchor commits a Merkle root over the store's event hashes,
so one event can be proven against a signed anchor without
disclosing the rest of the record. Leaves are the events' `hash`
values in seq order; a parent is `sha256(bytes_from_hex(left) ‖
bytes_from_hex(right))`; an odd last node at a level is
**duplicated** (paired with itself) — Bitcoin-style, AgentTrace's
own construction, **not** the RFC 6962/9162 tree. The root of a
single-leaf tree is the leaf itself. Proofs carry position binding
(`leaf_index`, `leaf_count`, exact tree height, position-consistent
sides); any violation fails verification, and malformed proofs are
refused without raising. `agenttrace prove --seq N` produces a
single-event proof an assessor checks with `prove --check` —
which is effectively flat in store size (0.183 s at 50,000 events;
see Q27). A proof is only as strong as its root's provenance: the
trusted root is the one inside a verified anchor, never a root the
prover supplies alongside the proof.

**Q22. How are keys managed? What is signer isolation?**
Setup creates keys only when none exist and never overwrites an
existing key file; the saved key sits in `~/.agenttrace/signing-key`,
mode 600, never printed. HMAC keys live outside the record
(environment variable or key file, minimum 16 characters) and
never appear in the store, the anchor log, or any output. Ed25519
verification needs no secret at all. Anchors can carry a
**signer-isolation grade** measured at anchor time — key class,
key-file permissions, key owner vs. the anchoring process, whether
the key sits where the producing environment can reach it — graded
by a published rubric and covered by the anchor's signature. The
maintainer's own same-user production setup honestly grades
**co-located**. Key pinning is an operator-trust layer outside the
format verdict (erratum E16): an unpinned pass establishes
cryptographic consistency, not operator identity.

**Q23. What happens if we lose the signing key?**
Ed25519 (v3): existing anchors keep verifying forever — the public
key travels inside each anchor entry and verification needs no
secret. What you lose is the ability to sign *new* anchors under
that fingerprint; recovery is removing the dead key file and
re-running setup, which mints a new keypair and a new fingerprint —
and the fingerprint change is itself visible to anyone who pinned
the old one. HMAC (v1/v2): the key is required to verify those
anchors and to create new ones; lose it and HMAC anchors become
uncheckable (their `key_id` still names *which* key signed them).
This asymmetry is the practical reason to prefer Ed25519.

**Q24. What if the operator's own signing key is compromised?**
What the cryptography still guarantees: history already witnessed
cannot be quietly rewritten — anchor digests sit in the published
witness log and, for Rekor-published anchors, in a public
transparency log the operator does not control, so a re-signed
replacement history will not match the digests already public. Key
substitution is detectable before the signature check: a verifier
recomputes `key_id` from the entry's public key, and an assessor
pins the expected `key_id` out-of-band — a self-consistent entry
under an attacker's key verifies cryptographically and is still
not the operator's key, which is why the pin matters. Key rotation
is an operational policy, not a format rule (erratum E16), and it
is expressed in the format: several acceptable required keys
(FORMAT.md §7.4). The compromise-response procedure built on those
mechanisms — stop signing, declare the compromise where the
fingerprint was published, mint and publish a replacement key,
re-anchor, and verify pre- and post-compromise history in two
scopes — is documented at Q71 and in full in
`docs/KEY_COMPROMISE.md`. What no mechanism can do is listed there
too: there is no revocation list, and anchors signed inside the
exposure window cannot be attributed by cryptography alone.

**Q25. How does erasure / crypto-shredding work without breaking the chain?**
The store is append-only, so an event cannot be deleted without
breaking the chain. Crypto-shredding resolves that at capture
time: a subject's payload is encrypted under a per-subject
**AES-256-GCM** key, and erasure destroys the key. The ciphertext
stays, the chain still verifies, and the content is
computationally unrecoverable. The keyring is a JSON file outside
the store, operator-held, mode 600; the store itself never holds a
subject identifier, only `subject_ref` — a domain-separated SHA-256
of the subject id (a pseudonym, not an anonymiser: a guessable
subject id can be tested against it). An **erasure receipt** is
recorded in the chain, and `agenttrace erase report` re-verifies a
completed erasure as a standalone attestation (chain intact, key
absent, envelopes undecryptable, counts matching). The receipt
proves erasure only for encrypted events: it does not cover
plaintext-captured events, event metadata, keyring backups, or
copies made before the erasure. Losing the keyring is losing the
data — by design. (Note: `docs/FAQ.md` §6 predates this feature
and still says no erasure tooling exists; `agenttrace/erasure.py`,
`docs/CONCEPTS.md`, and `docs/EVIDENCE.md` describe the shipped
behaviour.)

**Q26. What is the replay verdict, and what are its limits?**
`agenttrace replay-verdict` re-derives each decision in a trace
from its recorded inputs, under the producer conventions in the
record, and reports per decision: **VERIFIED** (the recorded inputs
produce the recorded decision), **DIVERGED** (divergences named
field by field), or **UNVERIFIABLE** (the decision has no recorded
basis to re-derive from — reported as UNVERIFIABLE, never smoothed
into a pass). The verdict itself can be recorded in the record
(`--record`), where the next anchor signs it. Its limits are the
point: it proves every *re-derivable* decision follows from its
recorded inputs. It does not prove the producer's code is correct,
or that its recorded inputs were true, and it cannot recompute a
decision whose inputs were never recorded.

**Q27. What are the performance numbers?**
Measured 2026-12-16 on the project's development VM (Linux x86_64,
4 vCPUs, 8 GB RAM, Python 3.12.3), CLI wall-clock including
interpreter start-up, median of 3 runs. The 50,000-event store was
built by cycling the 1,982-event production baseline's real events
(payload mix disclosed in PERFORMANCE.md):

| Operation | 1,982 events | 50,000 events |
|---|---:|---:|
| `verify` | 0.158 s | **1.796 s** |
| `anchor` (Ed25519) | 0.213 s | 3.965 s |
| `prove` (generate, mid-store) | 0.133 s | 1.390 s |
| `prove --check` | 0.124 s | 0.183 s |
| `evidence` (Markdown pack) | 0.368 s | 6.678 s (1.901 s after the 2026-12-17 duplicate-parse fix, paired measurement) |

Verification is a single linear pass (≈33 µs/event at the 50k
size); `prove --check` touches only the proof file and is
effectively flat — the property an assessor verifying one event
relies on. Stated limits: two sizes measured, one machine, one
payload mix; nothing is extrapolated to 500k or 1M events, and
`load_events`-based operations hold the whole store in memory
(≈24 MB on disk at 50k). A standalone **Rust verifier** (no Python
runtime) runs the same chain check as a fast binary and is tested
to agree with the Python verifier, including naming the same
broken `seq` on a tampered store. Per-event capture overhead is
one SHA-256 over the canonical JSON plus the append; note that
appending first verifies the existing chain, so emitting events
one at a time into a very large store pays a verification pass
repeatedly — batched appends amortize it.

**Q28. Which frameworks and languages does it ingest?**
Built-in producers exist for **LangChain**, **CrewAI**, and
**MCP** (Model Context Protocol tool-call sessions), plus ingestors
for six systems that already emit machine-readable output
(agent-canary, agent-gate, blast-radius, agent-ledger OTLP exports,
factory-floor-agent, agent-chaos). Everything else uses the generic
paths, which are framework- and language-agnostic because
AgentTrace never sits in the execution path: (1) **wrap the
command** — `agenttrace-run … -- <any command>`, zero code, any
language; (2) **drop file** — append one JSON object per line and
ingest chains it (a Node/TS project needs no AgentTrace code at
all; ingest is idempotent via `drop_id`, so re-ingesting is safe);
(3) **emitter** — copy one Python file (`agenttrace/emit.py`) into
a Python project and call `emit(...)`. One trace ID follows work
across agents and producers into the single record.

**Q29. Can several machines or writers share one record?**
Each machine can run setup with its own environment name (recorded
on its anchors) and keep its own store and anchor log; one store
can also hold many traces, and v2/v3 anchors sign the whole sorted
trace-ID list at once. What does **not** exist in this build:
replication, merging, or multi-writer coordination — there is no
file locking, and two processes appending to the same store file
at the same moment are not a supported shape. Supported patterns:
one writer per store; many stores (one per machine or project),
each anchored and witnessed the same way; or a shared drop file
ingested in batches.

**Q30. How does the store grow? Is there rotation?**
One JSON line per event, forever: append-only by design, with **no
built-in rotation, compaction, or archival** in this build.
Wrapped commands with `--capture-output` / `--capture-stderr`
record every line of output as its own event, in full, uncapped —
deliberate (output is evidence), but it is your disk. A busy fleet
store in the thousands to tens of thousands of events is still a
text file of a few megabytes. To retire old history, the workable
pattern today is: anchor the head, witness it, then start a new
store — the signed anchor remains as proof of the retired
history's final state. There is no tooling that does this for you
yet. Retention itself is recorded: a retention policy is declared
as a signed policy event in the record and compared against the
EU AI Act Article 19 floor (see §3, Q40) — the record proves the
declaration; enforcement of deletion on schedule is an operator
duty.

**Q31. What happens when the schema changes?**
Every event carries `schema_version` (currently `"1"`), and
ingestion and verification **fail loudly** on an unknown version
rather than dropping or misreading events. There is no migration
tool and no multi-version reader in this build. What protects you
meanwhile: the schema is small and stable (eight core fields),
optional fields have been added without a version bump
(`instance`, `drop_id` — old stores stay valid), and a contract
test suite checks each built-in producer's real sample output
against the schema. Unknown *additional* fields are not rejected
by the v1 validator; they are covered by the event hash like
everything else, so they cannot be altered silently.

**Q32. What are the verification exit codes?**
`verify`: **0** = chain intact (and, with anchors, head anchored);
**1** = verification performed and failed (broken chain, anchor or
witness check failed); **2** = verification could not be performed
(malformed input, schema-gate failure, unsupported version or
algorithm, missing HMAC key material); **3** = chain intact but
capture completeness is **INCOMPLETE** (see §3, Q41). Integrity
failure (1) takes precedence over 3; the completeness line prints
either way.

**Q33. What exports exist — OTel, SIEM, attestations?**
- **OpenTelemetry:** an OTel GenAI exporter converts the store to
  OTLP/JSON traces following the OpenTelemetry GenAI semantic
  conventions v0.1.0 (`gen_ai.*` attributes; `invoke_agent` /
  `execute_tool` spans). Exported spans faithfully carry the
  record's hashes and the verification verdict computed at export
  time; once exported, the spans are ordinary telemetry again —
  the record remains the evidence.
- **SIEM:** one event per anchor, in ArcSight **CEF** or Splunk
  **HEC** form, each carrying the *live* verification verdict for
  that anchor — an anchor that fails verification exports as
  FAILED with the reason attached, never dropped, never OK.
- **in-toto / DSSE:** the verification itself as a standard in-toto
  Statement (subject = the record head, predicate = the live
  verdict), optionally DSSE-signed with the operator's Ed25519
  key, so the verdict rides the same supply-chain verification
  tooling as a build attestation. A broken record's statement says
  so in the predicate.

**Q34. What is the interop stance — Tracekit, Logsiegel, other producers?**
AgentTrace is also a verifier of other systems' signed artifacts,
checked against keys the assessor pins out-of-band — never keys
the artifact carries: **Tracekit `.tkb` bundles** (records, key
timeline, cosigned checkpoint, inclusion proofs; features outside
the verified subset report **UNSUPPORTED**, never a guessed pass),
**Logsiegel inclusion receipts** (the entry is in the tree the
pinned log key signed, at the stated size and root — one inclusion
proof covers one entry; it proves nothing about the entry's truth,
its timestamp, or the log's completeness), and **agent-governance /
Nobulex / Acta receipt chains** (signatures verify under pinned
keys; hashes bind the stated inputs/results/covenant; chain
linkage re-derives). An assessor does not have to standardize on
one producer to verify evidence.

*Sources §2: `agent-trace/docs/FORMAT.md` (§§1–9 incl. errata
E12/E16); `agent-trace/docs/CONCEPTS.md` (incl. "What each layer
proves — and does not prove"); `agent-trace/docs/FAQ.md`
§§2–8; `agent-trace/docs/PERFORMANCE.md`; `agent-trace/docs/EVIDENCE.md`;
`agent-trace/docs/IMPLEMENTING.md`; `agent-trace/INTEGRATION.md`;
`agent-trace/agenttrace/tsa.py`; `agent-trace/agenttrace/erasure.py`;
`agent-trace/agenttrace/otel.py`; `agent-trace/agenttrace/siem.py`;
`agent-trace/agenttrace/cli.py` (MCP ingest);
`agent-trace/agenttrace/producers/` (langchain.py, crewai.py, mcp.py);
`agent-trace/README.md`.*

---

## 3. Assessor / compliance questions

**Q35. How does AgentTrace map to NIST SP 800-53 AU-9?**
AU-9 (Protection of Audit Information) requires audit records to
be protected from unauthorized modification and deletion. The
AU-9 evidence pack (docs/AU9_EVIDENCE_PACK.md) assembles the
material an assessor weighs: the record is hash-chained, its heads
are signed and anchored, and alteration of a stored event is
detectable by an assessor who re-verifies the record independently.
README states it as: a hash-chained record with signed, externally
anchored heads is "a direct, demonstrable response to the
modification-and-deletion protection AU-9 calls for" — the
assessor re-runs the verification instead of taking the operator's
word.

**Q36. What does the AU-9 evidence pack contain, and what were the AU-2 / AU-5 results?**
The pack covers AU-9 plus two supporting checks:
- **AU-2 (Event Logging)** — which of the AU-2 minimum event types
  the record actually captures, measured by `checks/au2_coverage.py`
  against a real production store (`swarm-store.jsonl`, **4,470
  events**, run **2026-12-23**). Verdict is PASS iff at least one
  event matches with the required detail:

  | AU-2 event type | Matches | Verdict |
  |---|---:|---|
  | (a) Prompts and tasks | 1801 | PASS |
  | (b) Model calls with version | 10 (of 79 dispatch_started events naming a model; the rest name a model family with no dotted version) | PASS |
  | (c) Tool calls with arguments and results | 1795 | PASS |
  | (d) Policy decisions | 0 | FAIL |
  | (e) Identity use | 0 | FAIL |
  | (f) Configuration changes | 0 | FAIL |

  The three FAILs are properties of what that store's producers
  capture, stated plainly in the pack: the swarm record captures
  dispatched tasks, model dispatches, and tool executions; it does
  not capture policy decisions, identity use, or configuration
  changes.
- **AU-5 (Response to Audit Logging Process Failures)** — a runnable
  check (`checks/au5_fail_closed.py`, run 2026-12-23) that a guarded
  executor performs each action only after an audit append succeeds
  through the production store path. **Overall: PASS** — with the
  audit store healthy, file write, payment (local ledger),
  access change, and external send (local outbox; no network, no
  real send) executed; with the store pre-filled with a corrupt
  record, every append was refused and all four actions were
  blocked with no side effects.

The pack itself is generated *from* a verification run — a
tampered record can only produce a pack stamped NOT VERIFIED. It
ships as Markdown, as a **self-verifying HTML pack** (re-verifies
the record — hashes recomputed, Ed25519 signatures checked — in
the assessor's browser, no install, nothing sent to a server), and
as a **PDF** ending in an auditor signature block (head hash,
event count, anchor reference, and verdict printed beside the
signature lines; a NOT VERIFIED record's PDF is stamped on page 1
and cannot look signable). The usual delivery form is one zip from
`agenttrace bundle`: the evidence set, the pack, a retention
declaration (RETENTION.md), and a verification guide.

**Q37. What does AgentTrace NOT certify? Say it plainly.**
AgentTrace certifies nothing. The AU-9 pack's own disclaimer:
"This pack is **evidence only**. It is not a certification, not a
compliance claim, and not a conformity representation of any kind.
Nothing in it states or implies that any system is 'certified' or
'compliant' with NIST SP 800-53, the EU AI Act, or any other
framework. It presents observed, reproducible check results that
an assessor may weigh as one input among others." The pilot terms
say the same: the pack is evidence for your assessor, not a verdict
from one. This software does not by itself make a record
GDPR-compliant either — redaction reduces exposure; it does not
eliminate it, and erasure duties are decided by what may enter
payloads before capture (see Q25, Q42).

**Q38. How does it map to the EU AI Act?**
Article 12 is the logging article the evidence pack maps to; the
pack's control mapping also covers Article 19 (log retention) and
SOC 2 CC7. The dates, verified: for high-risk AI systems in
**Annex III**, the Act's logging duties apply from **2 December
2027** (Regulation (EU) 2026/1744); for **Annex I** systems, from
**2 August 2028**. Article 19 addresses keeping logs under the
deployer's control for a period appropriate to the purpose — in
the Act's terms, at least six months; AgentTrace records retention
as a policy event in the record and compares the declared period
against that floor. And the limit, stated by the project itself:
**the Act does not require tamper-evidence**, and AgentTrace never
claims it does. Article 12 mandates that logging be possible and
automatic; it prescribes no format, no schema, and does not say
logs must be tamper-evident, third-party held, or signed.

**Q39. What is AgentTrace's involvement with the NIST SI frameworks (SP 2400-101, COSIS)?**
The verified dates: comments on the SI RMF 2.0 draft, published as
**NIST SP 2400-101**, are due **February 8, 2027**; comments on
**COSIS IR 8605 / IR 8605A** are due **February 12, 2027**. Two
things must not be read into that: **no NIST agent-specific audit
overlay exists** — IR 8605A covers predictive systems, and NIST
states it plans additional volumes in 2027 to address generative
and agentic SI systems, i.e. the agentic volume is planned only —
and participation in a comment process is not endorsement: NIST
has not endorsed, certified, or evaluated AgentTrace, and nothing
here claims otherwise. Filing status, stated factually: a comment
pack on SP 2400-101 has been **prepared** and is held for the
founder's approval; as of 2026-12-29 **nothing has been
submitted** to NIST on either deadline.

**Q40. How are CAIQ / SIG questionnaires handled?**
`agenttrace questionnaire` answers CAIQ/SIG-style control
questions **from the record's live verified state**, each answer
with its evidence pointer (seq numbers an assessor can check
against the store). The honesty rules are the feature: an
unsupported claim prints **NOT EVIDENCED**, not a smoothed-over
answer; a questionnaire generated from an unverified or broken
record degrades accordingly. The labels are CAIQ/SIG-style with the
closest control area at domain granularity (e.g. "CAIQ v4 LOG
(Logging & Monitoring); NIST SP 800-53 AU-9") — they are **not**
the official CAIQ or SIG instruments, and ANSWERED means "this
record evidences this", nothing more.

**Q41. What is a capture-completeness verdict? What does completeness require from producers?**
Integrity and completeness are separate verdicts. `verify` reports
completeness on its own line: runs whose producers **attested**
their expected event counts are re-counted from the events
actually present between their run markers, and producer-declared
gaps are carried in the record. The verdict is **COMPLETE**,
**INCOMPLETE** (named runs — exit code **3**, chain intact), or
**NOT ATTESTED** (no attestation — a statement about the record,
never a pass: no attestation is NOT ATTESTED, never COMPLETE).
What completeness requires from producers: attest the run's
declared event count, declare known capture gaps in the record,
and emit the events in the first place. Verification cannot cover
what was never recorded — a run that emitted nothing leaves
nothing to verify — so completeness is a capture question: ask
what is wrapped, what emits, and what is known not to be captured.
Honest deployments declare their gaps (see the AU-2 FAILs in Q36).

**Q42. How does redaction work, and what are its limits?**
Payloads are scrubbed **before** they are hashed or written, on
every path into the store. The pattern set covers SSNs, card
numbers, AWS access keys, private-key headers, emails, phone
numbers, and injection/exfiltration shapes like exfil URLs. A
scrubbed event carries a `redaction` record naming the pattern
classes and the match count — never the values, not even excerpts.
The scrub runs on in-memory events at ingest and again
(idempotently) inside the store's append path, so no caller
bypasses it; raw producer artifacts are never modified. The limit,
stated in the docs: pattern-based scrubbing catches classic shapes
and misses novel ones — spaced-out digits, encoded secrets, values
split across fields. It makes leaks visible and rare, not
impossible. Erasure of data that does land in a payload is the
crypto-shredding path (Q25) where payloads were encrypted at
capture; for plaintext captures there is no after-the-fact redact
operation — the fallback is retiring the store under a final
signed anchor (Q30).

**Q43. As an assessor, what exactly do I receive and how do I check it myself?**
Ask for the bundle (Q36) or the files individually: the store, the
anchor log, the witness log (use the **published** copy — a copy
handed to you alongside a rewritten anchor log proves nothing),
the evidence pack, and the operator's Ed25519 **public fingerprint**
(16 hex characters) obtained **out-of-band** — from their website,
a contract, a prior exchange, never from the same message that
carried the files. Then three checks, all recomputation:
(1) `agenttrace verify --store <store>` — "Chain OK — N events,
every hash verified", or the exact broken `seq`;
(2) `verify --anchors <anchors>` — every anchor signature verifies,
the anchors chain to each other, the store's head matches one
anchor exactly, and the anchors' `key_id` equals the fingerprint
you obtained out-of-band (if it does not, stop there — the record
was signed under a different key than the one you were told to
trust);
(3) `agenttrace witness --verify` — the witnessed digests still
match the anchor log; and `--check-rekor` for Rekor-published
anchors, checked against the public log itself.
For HMAC-only records, check 2 requires the operator to share the
secret — and anyone holding it could also have signed a rewritten
record; for independently checkable evidence, ask for Ed25519
anchors. You can also cross-check with the independent **Rust
verifier** or the clean-room **TypeScript verifier** (written from
FORMAT.md and the conformance kit alone; the kit pins golden
hashes and verdicts plus named negative fixtures — altered content,
reorder, rechaining, substituted anchor key, unanchored extension —
18/18 vectors). And `prove --seq N` lets the operator hand you one
event with its Merkle proof and signed anchor, without disclosing
the rest of the record.

**Q44. What should I ask the operator?**
The docs' own list: Which anchors are Ed25519 (v3)? What is the
fingerprint, and where is it published? Where is the witness log
published, and how often is it updated? How often is the head
anchored — after every run, nightly, on demand? (The gap between
the last anchor and now is your unsigned window.) What produces
events, and what is known not to be captured? Who holds the
signing keys, and what happens on rotation or loss? Do the anchors
carry signer-isolation grades, and what grade does this deployment
honestly get? Which producers attest capture completeness, and
does `verify` report COMPLETE — or NOT ATTESTED?

*Sources §3: `agent-trace/docs/AU9_EVIDENCE_PACK.md` (incl. the
disclaimer, AU-2 table, AU-5 table, EU context);
`agent-trace/docs/EVIDENCE.md`; `agent-trace/docs/CONCEPTS.md`
(layer table, questionnaire and completeness rows);
`agent-trace/agenttrace/questionnaire.py` (CAIQ/SIG-style header);
`agent-trace/docs/COMMANDS.md` (exit codes);
`agent-trace/docs/IMPLEMENTING.md` (conformance kit);
`agent-trace/README.md` (EU dates, AU-9 framing);
`agenttrace-pitch/PILOT.md`; `agenttrace-pitch/OBJECTIONS.md` §1;
NIST dates and the no-overlay fact as verified 2026-12-27 (per
brief).*

---

## 4. Skeptic / objection questions

**Q45. Couldn't the operator just forge the whole chain from scratch?**
Against the chain alone: yes — and the spec says so in plain
words. Chain verification proves the file is internally consistent
and no event was edited, deleted, or reordered without breaking a
named link; it does **not** prove provenance: "anyone who can
write the file can rewrite it wholesale and recompute every hash."
That is what the other layers are for. A wholesale rewrite produces
a head that matches **no anchor** — anchored verification fails
with exactly that verdict. Rewriting the anchor log too breaks
its own signature chain, and its entries no longer hash to the
digests in the **published witness log**. Rewriting history that
was also published to **Rekor** means rewriting a public
transparency log the operator does not control. And signing the
forgery under a fresh key fails the assessor's out-of-band
**fingerprint pin** (Q24). Each layer catches the forgery the
previous layer cannot.

**Q46. What if events were never recorded in the first place?**
Then verification has nothing to say about them — and AgentTrace
does not pretend otherwise. Verification covers what is in the
record; completeness is reported as its **own verdict**, separate
from integrity (Q41): attested runs are re-counted from the events
actually present, declared gaps are carried in the record, and a
record with no attestations reports NOT ATTESTED — never COMPLETE.
Completeness is forward-looking discipline, not retroactive magic:
it is established by what producers attest and declare from the
moment capture is switched on. The honest question to any
operator, including this one, is Q44's: what is wrapped, what
emits, and what is known not to be captured?

**Q47. Why not a blockchain?**
Because the one thing a consensus chain would add is the one
thing this design gets from witnesses it does not have to run.
What an audit record needs from the outside world is narrow: a
digest of history, published somewhere the operator cannot
quietly rewrite, so a later rewrite is detectable. AgentTrace
gets that from the **witness log** — published wherever the
operator chooses to make it public — and, for the witness the
operator does not control at all, from Sigstore's existing public
**Rekor** transparency log, which already provides append-only,
publicly checkable inclusion proofs. A dedicated blockchain would
add a consensus network, a token or a validator set, and a network
dependency in the record path, in exchange for ordering and
double-spend guarantees an append-only audit log does not need:
events are ordered by the chain itself, and there is no asset to
double-spend. So the record path stays three local JSONL files
and a CLI — no hosted service, no account, no network call — and
the public-witness layer rides on infrastructure that already
exists. (Design rationale, stated from the facts in FORMAT.md and
docs/CONCEPTS.md; no competitor is named or needed for it.)

**Q48. Why not just use Git? Signed commits exist.**
Git is a fine integrity tool for what it was built for — and
three properties of its model fight the audit use case. First,
**history rewriting is a feature**: rebase, amend, and force-push
are normal Git operations, and a signed commit proves a key
signed that tree, not that no other signed history existed
alongside it; there is no built-in witness that the history you
are shown is the only one there was. AgentTrace's anchors +
published witness log exist precisely to close that gap (Q45).
Second, **the unit of proof is wrong**: a commit attests a whole
tree snapshot, while an assessor asks about one event — AgentTrace
verifies a linear chain event by event, names the exact broken
`seq`, and proves a single event against a signed anchor with a
Merkle proof (Q21), without disclosing the rest of the record.
Third, **the record carries audit semantics Git has no place
for**: capture-completeness attestations with their own verdict
(Q41), redaction at capture with the scrub recorded in the event
(Q42), per-subject crypto-shredded erasure that keeps the chain
verifiable (Q25), and decision records fenced to computed decision
points (Q26). Encoding those as commit conventions would mean
inventing this format inside Git, with worse tooling at the end.
The database case (Q3) is the same shape of answer: the record
itself must show tampering to a verifier who holds none of your
secrets, at the exact event, with signed heads witnessed outside
the store. (Design rationale, stated from the facts in FORMAT.md
and docs/CONCEPTS.md.)

**Q49. How is this different from Langfuse and the observability platforms, really?**
See Q4 for the full answer. The one-line version from the
project: "Other tools help you watch an agent. AgentTrace helps
you prove what an agent did — to someone who doesn't have to
trust you." And the honest boundary in the other direction:
AgentTrace is not the only tamper-evident agent record — signed-
receipt and verifiable-audit products exist. The claim is the
**combination**, working in one runnable system: hash chain +
signed externally-anchored heads + fenced decision records +
redaction at capture + a cross-producer drill that re-proves it
nightly (117 events, six producers, one trace ID, from a fresh
checkout).

**Q50. Won't the platforms just absorb this feature?**
The risk is named in the pitch kit, with a pre-committed kill
criterion: if any incumbent ships signed or hash-chained audit
export as a GA feature before the first paid pilot closes, the
wedge is absorbed and this stops. The counter-position, also from
the kit: platform roadmaps serve their suites and clouds govern
only agents inside their own cloud; AgentTrace is cross-framework
and cross-cloud, its job is evidence for a third party, and the
wedge buyer (10–100-person agencies) is below the platforms' sales
motion. The cryptography was never the claimed moat — the
candidate moats are assessor acceptance of the evidence format,
integration breadth, and a customer's witnessed anchor history,
which cannot be re-created retroactively by a competitor. None of
these exist yet at scale; all are buildable; none is a patent.

**Q51. The EU AI Act doesn't require tamper-evidence. So why buy this?**
Correct on the law (Q38), and the pitch doesn't depend on it.
AgentTrace is not sold as an EU compliance product. It is sold to
vendors whose enterprise security reviews are **already asking,
today**, whether agent logs can be altered — questionnaires, not
regulations, are the forcing function. Regulation is the dated
tailwind: when the 2027 duties land, "we log it" stops being the
differentiator and "we can prove it" starts. The honest limit from
the kit: if questionnaire pain turns out to be weaker than it
looks — if vendors answer those questions with a PDF and a shrug
and still close — the demand thesis fails; that is why the first
test is a paid pilot with a pass bar, not a launch.

**Q52. What if AgentTrace the company disappears?**
Everything an assessor needs survives the company: the software is
MIT-licensed and public; the format is a published canonical
specification (docs/FORMAT.md) with a conformance kit of golden
vectors derived from a real record; **three independent
implementations** verify the same contract (the Python reference,
the standalone Rust verifier, and the clean-room TypeScript
verifier written from the spec and kit alone); evidence packs are
self-verifying in a browser with no install and nothing sent to a
server; and Ed25519 anchors verify with no secret and no account.
There is no hosted service to shut down — your record, your
anchors, and your published witness log are files you already
hold.

**Q53. Is this proven in production, or a demo?**
It runs in production on the maintainer's own agent fleet: a
record of 1,982 events (the PERFORMANCE.md baseline, 2026-12-16),
signed and anchored daily, with every anchor recording a measured
signer-isolation grade — honestly graded co-located for that
same-user setup, in the anchor, under the signature. The nightly
CI drill re-proves the stack from a fresh checkout (117 events,
six producers, one trace ID). The suite is 1,113 tests, including
the Rust-verifier agreement test and a fuzz battery of ~370
adversarial probes across every verifier surface — malformed,
truncated, type-confused, and signature-edge inputs — with **0
false VERIFIED** verdicts. One production anchor is published to
the public Rekor log (index 4430772253; Q19). What does **not**
exist yet, stated in the readiness checklist: external validation
— an assessor accepting a pack, a design partner running a real
workload. That is what the pilot is for.

**Q54. Who is behind it, and what happens if we need support?**
A solo founder (Andrew Hsu), pre-seed, with the state of play
printed in the one-pager: revenue $0, paying customers 0 — "this
page says what is true today and nothing more." The burn is near
zero because the founder's agent fleet does the fleet work, which
is also how the pilot can be priced at $2,500. The kit names the
weak side plainly: distribution, not building. On support, the
sources commit to little: the security policy (SECURITY.md) is a
personal open-source project's — vulnerability reports via GitHub
private vulnerability reporting, acknowledgement expected within
7 days, no bug bounty — and no support SLA for pilot customers is
documented anywhere in the sources; the factual status is stated
at Q63. Employer
IP / moonlighting was checked and resolved 2026-12-15: Athena
Sciences terms are fine, so nothing on the commercial side is
gated on that.

**Q55. A record proves the log wasn't altered. It doesn't prove the agent actually did those things, does it?**
No — and the format spec says so in its "Honest limits" section,
in terms: verification proves the events are byte-identical (after
canonical re-serialization) to the events that were chained; the
head at anchor time is the head the key holder signed; witnessed
anchor digests match a published log the operator does not
control. It does **not** prove the underlying actions happened,
that payload contents are true, that capture was complete, or that
an Ed25519 key holder is organizationally independent of the agent
whose work is recorded — with same-user key custody, the agent
could in principle reach the key (which is why signer-isolation
grades are measured and published in the anchor, Q22). A producer
that records false events produces a verifiably intact record of
false events. Decision records carry more weight than narration —
they are emitted by the code branch that made the decision, from
the values that decided it — but which decision points are
instrumented that way is a question to ask (Q44).

*Sources §4: `agent-trace/docs/FORMAT.md` §§3.1, 7.2, 8;
`agent-trace/docs/CONCEPTS.md` (worked example, layer table);
`agent-trace/docs/EVIDENCE.md` ("What a passing record proves —
and what it does not"); `agent-trace/docs/FAQ.md` §§9–10;
`agenttrace-pitch/OBJECTIONS.md` §§1–3, 9;
`agenttrace-pitch/ONE_PAGER.md`; `agenttrace-pitch/READINESS.md`;
`agent-trace/README.md` (production proof, fuzz battery);
`agent-trace/SECURITY.md`.*

---

## 5. Getting started

**Q56. How do I install it today, exactly?**
From GitHub: `pip install
git+https://github.com/hsooligan95/agent-trace` (Python 3.10+).
That installs two commands: `agenttrace` and `agenttrace-run`.
Only the distribution name is `agenttrace-evidence`; the import
(`import agenttrace`) and the commands are unchanged. Note: the
PyPI project named `agenttrace` belongs to someone else — never
install that expecting this product.

**Q57. When will it be on PyPI?**
The `agenttrace-evidence` package is built and install-tested;
the upload itself needs the maintainer's PyPI API token, which
only the maintainer can supply (steps in the repo's PUBLISH.md).
Until that upload happens, Q56's GitHub install is the route —
stated here as a status, not a date, because no date has been
committed anywhere.

**Q58. What does `agenttrace setup` actually do?**
It asks a few plain-language questions — where the record lives,
a name for this machine/setup, whether to turn on signed anchors
— every one with a default (`--yes` accepts them all). It then:
creates the signing key (mode 600, never printed) and an Ed25519
keypair if the `cryptography` package is available; writes a
4-event starter trace if the store is new; signs the current
head; and saves the paths to `~/.agenttrace/config.json` so the
everyday commands (`verify`, `anchor`, `witness`, `dashboard`)
need no file arguments afterwards. Setup never overwrites an
existing key file. Bare `agenttrace` with nothing after it prints
a home screen in plain language — where your record lives and the
everyday commands, or the two commands to start with.

**Q59. I want to see it work before I wire anything up.**
`agenttrace demo` — a self-contained, narrated 60-second tour in
a temporary directory: record 4 events, verify, flip one fact in
event 2 and watch verification fail at exactly seq 2, sign the
head, verify against the anchor. Nothing outside the temp
directory is touched. The live site
(hsooligan95.github.io/demos/) runs the same story in the
browser, on the real production record.

**Q60. What are the system requirements?**
Python 3.10+. The one optional dependency is the `cryptography`
package, needed only for Ed25519 (public-key) anchors and
crypto-shredded erasure: `pip install
"agenttrace-evidence[signing]"` once the PyPI upload lands; from
a GitHub install, add the package the same way. No database, no
server, no account: the record is three JSONL files. The
standalone **Rust verifier** checks the same records with no
Python runtime at all, and the clean-room **TypeScript verifier**
covers browser/Node environments.

*Sources §5: `agent-trace/docs/COMMANDS.md` (setup, demo, bare
invocation); `agent-trace/PUBLISH.md`; `agent-trace/README.md`;
`agent-trace/docs/FAQ.md` §1; `dev-site/demos/` (live suite).*

---

## 6. Pricing & the pilot

**Q61. What will it cost after the pilot?**
The truthful answer is that the figures do not exist yet, and
that is deliberate. The readiness checklist states it in terms:
"SaaS pricing is explicitly unset until a buyer pays; the $2,500
pilot price is the test instrument." What is known and committed:
the software itself is MIT-licensed and free to run yourself
(Q5); the pilot is $2,500 fixed (Q6); and PILOT.md names the
shape post-pilot pricing will take when it is set — per-store /
per-seat, "set from what the pilot proved." Anyone quoting you a
per-seat figure today would be inventing it; this project would
rather print the gap. The figures themselves are listed in
UNANSWERED until pilot 1 sets them.

**Q62. Walk me through the four pilot weeks.**
From PILOT.md, verbatim in substance. **Week 1 — Instrument:**
pick the workflow with you, wire capture (command wrapper,
drop-file feed, or one-file emitter — no rewrite), first verified
chain; you see your own runs in the record. **Week 2 —
Decisions:** fenced decision records for the workflow's computed
decision points (approvals, gates, checks), carrying the values
that decided. **Week 3 — Prove it:** the tamper test against your
data — edit an event, watch verification name it — and the anchor
verification walkthrough, with your assessor on the call if you
want. **Week 4 — Evidence pack:** the pack delivered, walked
through with your assessor, pilot review, go/no-go. Success
criteria are agreed before signature: runs verify end-to-end on
demand; a deliberately edited event is caught at that exact
event; the pack is delivered and walked through; you can answer
the questionnaire section on agent logging with the pack
attached. Out of scope, in writing: other workflows, your other
tooling, and any change to how your agents behave — AgentTrace
records; it does not control.

**Q63. What support do we get — during the pilot, and after?**
No support SLA or response-time commitment is documented
anywhere, and none is implied here. What is factual: the pilot is
delivered personally by the founder (PILOT.md is a one-person
offer — instrumenting, the tamper test, and both walkthroughs are
his work, in your environment); the software is MIT-licensed and
public, so nothing about running it depends on reaching him; and
the one response commitment that does exist in writing is for
**security** reports — SECURITY.md: vulnerability reports via
GitHub private vulnerability reporting, acknowledgement expected
within 7 days, no bug bounty. A pilot support SLA is a founder
decision that belongs in the pilot terms when they are signed;
until then, "no SLA" is the answer, not a euphemism.

**Q64. What happens after the pilot ends?**
Nothing automatic — PILOT.md: "No auto-renewal, no conversion
clause." If it worked: a conversation about full deployment
(per-store / per-seat pricing set from what the pilot proved,
retention and key management, remaining workflows). If it didn't:
you keep the record, the pack, and the report, and the
instrumentation is removable in an afternoon. If the assessor
rejected the pack format, the second $1,250 was never owed (Q6).

**Q65. Will there be a hosted version? When?**
The hosted evidence vault (retention, key management,
multi-tenancy) is the one major build the readiness checklist
marks OPEN, with its trigger stated: deliberately sequenced
**after pilot signal** — "building it pre-signal is the trap the
Critic memo names." So the honest form of the answer is a
roadmap-with-trigger, not a date: the vault gets built when a
paying pilot shows buyers want the record hosted rather than
held. Until then the product is local files you hold (Q13), and
nothing about today's records changes if a vault ships later —
the format is the same files.

**Q66. The questions only the founder can answer — what's their status?**
Two numbers do not exist yet, and this FAQ will not invent them.
**The pre-seed raise amount:** DECK.md and ONE_PAGER.md both
carry "[ANDREW TO SET]". **The contracting entity and banking**
for accepting pilot payment: the readiness checklist lists
"Entity + banking" as ANDREW-ONLY — needed before accepting pilot
payments or investment, and explicitly *not* needed to build,
evaluate, or demo the product. Both are set by the founder before
the first pilot contract; neither changes anything a buyer or
assessor can verify today.

*Sources §6: `agenttrace-pitch/PILOT.md` (scope, timeline,
deliverables, terms, success criteria, "What happens after");
`agenttrace-pitch/READINESS.md` (pricing validation, hosted
vault, entity + banking, the ask); `agenttrace-pitch/DECK.md` and
`ONE_PAGER.md` ([ANDREW TO SET]); `agent-trace/SECURITY.md`
(7-day acknowledgement).*

---

## 7. Deployment & operations

**Q67. What do we back up, and how?**
Three JSONL files per record — the store, the anchor log, and
the witness log — plus the key material (Q68). They are plain
text, append-only, and copyable with any file tooling you already
trust; there is no database to dump and no service to quiesce.
Two operational notes from the format's shape: the **witness log
only does its job if it is published** (or at least copied)
somewhere the store's operator cannot quietly rewrite it — a
backup on the same disk under the same admin is a backup, not a
witness; and the anchor log must be backed up *with* the store,
because anchored verification compares the two. Retiring old
history is the pattern in Q30: anchor the head, witness it, start
a new store.

**Q68. Where do the keys live, and how are they protected?**
Setup creates the signing key at `~/.agenttrace/signing-key`
(or under `$AGENTTRACE_HOME`), mode 600, never printed, and
refuses to overwrite an existing key file. The HMAC key is read
from `$AGENTTRACE_SIGNING_KEY` or that key file (minimum 16
characters) and never appears in the store, the anchor log, or
any output. Erasure subject keys live in a separate keyring file,
operator-held, mode 600, outside the store (Q25). Ed25519
verification needs no secret at all — the public key travels
inside each anchor entry — so the key file's exposure surface is
the machine that anchors, and only at anchor time.

**Q69. What is a signer-isolation grade?**
A measurement, taken at anchor time and covered by the anchor's
own signature, of how separated the signing key is from the thing
being recorded: key class, key-file permissions, key owner vs.
the anchoring process, and whether the key sits where the
producing environment can reach it — graded by a published
rubric. It exists because the honest limit in Q55 is real: with
same-user key custody, the recorded agent could in principle
reach the key. The grade makes the custody arrangement a signed,
checkable fact instead of a claim — the maintainer's own
same-user production setup grades **co-located**, printed in its
anchors, under the signature. Ask any operator for their grade
(Q44); a deployment that keeps the key on a separate machine or
in an HSM grades accordingly.

**Q70. How do we rotate a signing key?**
Rotation is an operational policy expressed in the format, not a
format change (FORMAT.md §7.4, erratum E16). The procedure: mint
the new keypair (move the old key file aside — setup will not
overwrite it — and re-run setup); publish the new fingerprint
out-of-band, where the old one was published; anchor the current
head under the new key. Nothing is re-signed and nothing is
removed: the anchor log holds both keys' entries in one chain.
Verifiers express the rotation by passing `--require-key` once
per acceptable key — every anchor in the checked log must be
signed by a listed key — so an assessor can accept {old, new}
across a planned rotation, or pin only the new key and get a
distinguishable `Signer MISMATCH` (exit 4, not damage) on the old
key's anchors. The fingerprint change is visible to anyone who
pinned the old one: rotation cannot happen silently.

**Q71. What is the key-compromise procedure?**
Documented in full in `docs/KEY_COMPROMISE.md`; the shape:
**(1)** stop signing with the compromised key — delete nothing;
**(2)** declare the compromise, dated, with the earliest
suspected compromise time, in the same places the fingerprint
was published — that publication is the revocation signal;
**(3)** mint the replacement keypair and publish the new
fingerprint out-of-band; **(4)** re-anchor the current head under
the new key and witness it; **(5)** verify in two scopes — the
anchor-log prefix corroborated by witness digests published
*before* the compromise (required key: the old key) and the
post-recovery log (required key: the new key) — with anchors
inside the exposure window reported to assessors as
unattributable, in writing; **(6)** notify holders of delivered
evidence packs directly. HMAC deployments migrate to Ed25519
instead of rotating in place (Q24, Q23). What has no mechanism,
stated in the doc itself: no revocation list, no push channel,
and no cryptographic attribution inside the exposure window —
the window is bounded by the witness log's publication record,
which is why witnessed history cannot be quietly rewritten even
with the key.

**Q72. How is retention operated day to day?**
Retention is a policy event **in** the record, not a mutable
setting: `agenttrace retention set --days N` records the value
through the policy mechanism (signed at the next anchor), and
`retention show` folds the record's policy events into the
effective value — days, the seq that set it, whether an anchor
covers it, legal-hold state — compared against the EU AI Act
Article 19 six-month floor for high-risk-system logs. `set` warns
without blocking when a value is below that floor, or lower than
a value an anchor already covers: an operator must not silently
shrink a signed declaration. The assessor bundle's RETENTION.md
derives from the same effective value. Enforcement of deletion
on schedule remains an operator duty (Q30).

**Q73. Can we see who has touched the evidence itself?**
Yes — evidence access is itself recorded. Whenever `evidence`,
`bundle`, or `questionnaire` writes an artifact to a file, a
receipt is appended to the record's **access log**
(`<store>.access.jsonl`): a hash-chained sidecar naming the
actor, the action, the artifact and its SHA-256, and the store
head the artifact was generated from. `agenttrace access` lists
the receipts and verifies the access log's own chain — an edited
or deleted receipt fails verification, naming the seq. A record
with no access log reports "no access log": absence is stated,
not treated as corruption.

*Sources §7: `agent-trace/docs/COMMANDS.md` (retention, access,
setup, dashboard); `agent-trace/docs/FORMAT.md` §7.4 + E16;
`agent-trace/docs/SIGNER.md`; `agent-trace/docs/KEY_COMPROMISE.md`
(compromise procedure, incl. its no-mechanism list);
`agent-trace/docs/FAQ.md` §3; `agent-trace/docs/CONCEPTS.md`
(signer-isolation rubric); `agent-trace/agenttrace/erasure.py`
(keyring).*

---

## 8. Comparisons

Feature presence only, as checked against primary sources in the
project's competitor watch, **2026-12-27** — versions and claims
move; each entry is dated by that check. No disparagement: two of
these ship things AgentTrace does not, and the table says so.

**Q74. Side by side — who has what?**

| Capability | AgentTrace | AgentProof | ZizkaDB | Signet | SealedRun | Tracekit | Logsiegel |
|---|---|---|---|---|---|---|---|
| Hash-chained record | Yes | Yes (Ed25519-signed chain) | Yes (SHA-256, on Postgres) | Yes (customer-owned ledger) | Yes | Yes (.tkb bundles) | Receipts, not a chain store |
| Signed chain / anchors | Ed25519 + HMAC anchors, in the open core | Ed25519 chain; manual self-published anchors | Core chain **unkeyed**; Ed25519 checkpoints Enterprise-only | Not published | Ed25519 + ML-DSA-65 (hybrid) | Cosigned checkpoint | Log-signed inclusion receipts |
| Published format spec | Yes (FORMAT.md + conformance kit) | No | No | No | Yes (spec dated 2026-09-29) | No | No |
| Public witness / transparency anchoring | Witness log + Rekor | Bitcoin hourly anchoring claimed for log heads (2026-12-27) | RFC 3161 head stamps (managed cloud) | Not published | Rekor / RFC 3161 anchors | Public witness not deployed | Transparency-log receipts |
| Pre-execution policy gate | **No — records, does not gate** | No | No | **Yes — its core product** | No | **Yes** | No |
| Erasure story | Crypto-shredding + standalone erasure report | None published | GDPR tombstone erasure | Not published | Tombstone deletion | Not published | Not published |
| Cost sealing | Yes (per-customer sealed totals) | No | No | Not published | No | No | No |
| Evidence pack / questionnaire export | AU-9 pack + CAIQ/SIG-style questionnaire from the record | curriculum_export tool (2026-12-27) | Offline evidence packs (hosted) | Not published | Example bundle | No | No |
| Pricing published | Software MIT-free; pilot $2,500 fixed | Starter $29/mo, Team $99/mo (checked 2026-12-18) | Pro €29/mo, Team €69/mo (checked 2026-12-22) | None | None published | None published | None published |

And the adjacent tool most teams already have: **Langfuse** (and
LangSmith / Phoenix) — observability for debugging, not an
evidence system; the full answer is Q4. The intended shape is
both: debug in your tracing platform, prove from AgentTrace.

**Q75. AgentProof?**
The closest open-source neighbour: an MIT Python lib/CLI with an
Ed25519-signed chain, an MCP server (15 tools as of the
2026-12-27 check; v0.3.0), published pricing, and — new at that
check — notary tooling claiming Bitcoin hourly anchoring of log
heads. As of the same check it publishes no format spec or
conformance kit, no erasure story, and no cost sealing; AgentTrace
verifies its own format only and makes no claim about AgentProof
records either way.

**Q76. ZizkaDB?**
A shipped product (1.0 stable, AGPL-3.0): per-agent SHA-256 chain
on Postgres, causal lineage, replay, GDPR tombstone erasure, RFC
3161 head stamps on its managed cloud, offline evidence packs,
published pricing. Two structural differences, both from its own
documentation: the core chain is **unkeyed** — no signing — per
its own threat-model caveat (Ed25519 signed checkpoints are
advertised on the Enterprise edition only, checked 2026-12-27),
and it publishes no format spec. AgentTrace ships signed anchors
in its open core and is a file, not a Postgres deployment —
different operational shapes for different teams.

**Q77. Signet?**
A commercial product on a different axis: a pre-execution
**mandate gate** (it decides tool calls before they run — the
thing AgentTrace deliberately is not, Q11) plus a customer-owned
hash-chained ledger, launched 2026-12-16, patent pending on the
gate half. As of 2026-12-27 it publishes no format spec, no
signature scheme, no witness/anchoring, no erasure, no cost
sealing, and no pricing; its site claims 26 agents and 43,179
sealed decisions in production. If you need the gate, that is
their product; the ledger half publishes too little to compare
mechanism-by-mechanism.

**Q78. SealedRun?**
On paper the closest spec-level match: a published spec (dated
2026-09-29), hybrid Ed25519 + **ML-DSA-65** signatures — a
post-quantum differentiator AgentTrace does not match — Rekor /
RFC 3161 anchors, tombstone deletion, Python + TypeScript.
Verified real: v0.10.1 on PyPI; its published example bundle
verifies with its own verifier. AgentTrace's verifier returns a
clean UNSUPPORTED (exit 3) on that bundle — the formats are not
interoperable, and no SealedRun reader is built (a demand-gated
decision, recorded in the project backlog).

**Q79. Tracekit?**
Signed agent records as `.tkb` bundles (records, key timeline,
cosigned checkpoint, inclusion proofs), plus a pre-execution
policy gate AgentTrace does not ship. AgentTrace verifies
Tracekit bundles against assessor-pinned keys (Q34) — features
outside the verified subset report UNSUPPORTED, never a guessed
pass. Release state at the 2026-12-27 check: v1.8.2, no release
newer evidenced, and its public witness still not deployed.

**Q80. Logsiegel?**
A transparency-log receipts system: AgentTrace verifies
Logsiegel inclusion receipts against a pinned log key — the entry
is in the tree the log signed, at the stated size and root (Q34).
It is a receipts layer, not a record store: one inclusion proof
covers one entry and proves nothing about the entry's truth or
the log's completeness. PyPI 0.2.0 (2026-10-27) at the
2026-12-27 check.

*Sources §8: project competitor watch, checked 2026-12-27
(`agenttrace-improvements/BACKLOG.md`, competitor entries 2–6:
Signet, ZizkaDB, SealedRun, AgentProof, Tracekit/Logsiegel —
primary-source checks dated 2026-12-23 / 12-25 / 12-27);
`agent-trace/docs/FAQ.md` §§9–10; `agent-trace/docs/CONCEPTS.md`;
FAQ Q4, Q11, Q34 of this document.*

---

## UNANSWERED — questions the sources do not answer

Each item names the missing fact and who could supply it. This
list feeds the product backlog. (The previous edition of this
FAQ listed ten items here; the 2026-12-29 expansion answered
seven of them from sources that already existed — the design
rationales at Q47/Q48, the compromise procedure at Q71, the
filing status at Q39, and status answers for pricing, the hosted
vault, and support at Q61/Q65/Q63. What remains is what no
source can supply today.)

1. **Performance beyond 50,000 events, or on customer hardware.**
   Missing: measurements. PERFORMANCE.md explicitly does not
   extrapolate past the two measured sizes or off the development
   VM, and memory behaviour at larger sizes was not measured.
   Supplier: a future measurement run (maintainer), documented in
   PERFORMANCE.md's own method.
2. **Post-pilot price figures.** The status is answered at Q61 —
   deliberately unset, the pilot is the test instrument — but the
   per-store / per-seat figures themselves do not exist until
   pilot 1 sets them. Supplier: Andrew Hsu, after pilot 1.
3. **The raise amount and the contracting entity.** Status at
   Q66: both are founder decisions, set before the first pilot
   contract, and neither is needed to evaluate or demo the
   product. The numbers themselves are Andrew Hsu's to set, only.
