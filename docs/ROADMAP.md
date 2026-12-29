# Roadmap — what the evidence says to build, in what order

This roadmap comes from two December 2026 research passes over the
competitive field — a documentation-level audit of Langfuse, LangSmith,
Arize Phoenix, Braintrust, Helicone, AgentOps, AWS Bedrock AgentCore
and halo-record, plus a primary-source read of the rules buyers are
actually assessed against (EU AI Act Art. 12/19, NIST SP 800-53 AU
family, NIST AI RMF, SOC 2 CC7). The honest headline: the observability
incumbents document **no** audit-axis cryptography at all — their
"audit logs" are admin-plane records. Open-source peers on this axis
exist and are named honestly in the README (halo-record, a library;
Tracekit, a 2026 tamper-evident auditor) — the defensible claim was
never "only", it is the combination as one runnable system. The gap
is real; so are the counterarguments, which are listed with the plan.

## Shipped (December 2026)

- **Signer authentication (2026-12-25)** — TABLE-STAKES, and
  overdue: a record rewritten and re-signed end to end under a new
  key used to verify clean, because an Ed25519 anchor carries its
  own public key. `--require-key` now refuses it as `Signer
  MISMATCH`, distinct from damage, in every command that reports a
  verified record and in the TypeScript verifier. Without it the
  output says the signer was not authenticated. The attack is a
  conformance vector. Two related holes found on the way are
  closed: `prove --check` did not tie an anchor's `key_id` to its
  public key, and the evidence pack chose a verdict by searching
  text that the file under review could influence.
  (docs/SIGNER.md, docs/FORMAT.md §7.4)
- **Open format decisions closed (2026-12-25)** — a stored negative
  cost is refused by readers, by `seq`; a witness record may not
  misquote the anchor it names; `anchored_at` order is not a
  verdict. (docs/FORMAT.md §6, §9 E19/E27/E28, §10; the kit now has
  40 vectors, run in Python and TypeScript)
- **Claude Code producer (2026-12-25)** — a session transcript
  becomes commands, test results, edited paths and refused tool
  calls under source `claude-lane`. It recorded the sessions that
  built it. (`agenttrace/producers/claude_code.py`,
  `integrations/claude-code/`)

- **Format errata E17/E18 closure (2026-12-21)** — DIFFERENTIATED:
  Python and TypeScript now enforce the specified proof position
  binding and first-exact-anchor root consistency. The 18-vector
  conformance kit adds a wrong-index proof and a validly signed
  wrong-root anchor; these pin verifier behavior, not the truth of
  the recorded events or the identity of a self-published signing key.
- **Adversarial fuzz round 2 (2026-12-21)** — 151 new probes in
  classes cycle 6 did not cover (deep nesting, oversized
  structural integers and lengths, unicode canonicalization
  edges, anchor-log ordering attacks) across every verifier
  surface in both implementations. Five root causes fixed:
  recursion exhaustion in the readers/schema/canonicalizer is
  now a clean input error, never a traceback; a 6,000-digit
  integer in a cost record crashed the cost CLI and now exits
  2; the Python readers split records on LF only — literal
  U+2028/U+2029 inside a JSON string previously split a valid
  record mid-line (the TS verifier accepted the same records;
  agreement is now 15/15 on the unicode battery); the TS
  reader's whitespace trim silently discarded BOM-only lines,
  a false empty-chain verification, now refused in both; and
  `prove --check` accepted a v3 anchor whose `sig_alg` was
  altered or missing whenever no HMAC key was available — the
  exact keyless state an assessor runs in — now exit 2 before
  dispatch. Bar after fixes: zero false VERIFIEDs, zero
  hangs, zero tracebacks. Four semantic questions were probed
  and deliberately left open at the time (negative stored costs in the
  reader, witness echoed metadata, `anchored_at`
  monotonicity). All are now decided; the last three on
  2026-12-25, above. The first, 2026-12-23: a negative
  `witnesses_required` is a trust-config input error, pinned
  in ci/TKB_VERIFY_SPEC.md (2026-12-23).
  (`tests/test_fuzz2_adversarial.py`) — DIFFERENTIATED: the
  battery is shipped, and it keeps finding real bugs in the
  seams between two implementations of one spec.

- **Evidence pack + assessor bundle** — generated from a verification
  run; a broken record can only produce a NOT VERIFIED pack. Control
  mapping with declared gaps, failed runs, recorded cost, redaction
  evidence, retention declaration. (`agenttrace evidence`, `bundle`)
- **Self-verifying HTML pack** — the record re-verifies itself in the
  assessor's browser; no install, no server, no secret.
- **Merkle inclusion proofs** — prove one event is in the signed
  record without disclosing the rest. (`agenttrace prove`)
- **RFC 3161 trusted timestamps** on anchor signatures.
  (`agenttrace anchor --tsa`)
- **Attestations in the record** — coverage statements (including what
  was *not* captured), policy snapshots and retention/legal-hold
  changes, human approval receipts bound to an action's hash.
  (`agenttrace coverage`, `policy`, `approve`)
- **Decision-provenance graph** — the exportable chain from tool
  output → decision → action, with the policy snapshot in force
  linked in (its file digest rides on the edge). Links the payload
  itself names (call IDs, span parenting) are kept distinct from
  ordering inference, and labelled so in the export.
  (`agenttrace provenance`; spec: ci/PROVENANCE_SPEC.md)
- **Witness via a public transparency log** — anchors published to
  Sigstore's public Rekor log, a witness with other people's
  monitors watching it. The production swarm anchor (1,956 events)
  has been in the public log since 2026-12-15 — log index
  4430772253 — and its RFC 6962 inclusion proof verifies against
  the live tree. (`agenttrace witness --rekor`, `--check-rekor`;
  spec: ci/REKOR_WITNESS_SPEC.md)
- **Per-decision cost sealing** — a first-class `cost_record` event
  type (Decimal-exact amounts, optionally bound to a decision's
  seq) with per-customer totals sealed into the record: the seal
  commits the totals and a Merkle root over the cost events, and
  verification re-derives both. (`agenttrace cost`; spec:
  ci/COST_SEALING_SPEC.md)
- **Crypto-shredded erasure** — per-subject AES-256-GCM keys so a
  GDPR erasure destroys the key, keeps the chain verifiable, and
  records a signed-at-next-anchor erasure receipt. Built to the
  full spec + adversarial review written before the code.
  (`agenttrace erase`; ci/ERASURE_SPEC.md)
- **Deterministic replay verdict** — TraceReplay reconstructs
  state; the verdict re-derives every decision in a trace from its
  recorded inputs (groundedness claims recomputed against their
  threshold, canary records checked verbatim against the verdict
  event, gate decisions matched to their recorded tool calls) and
  reports VERIFIED / DIVERGED / UNVERIFIABLE per decision, plus a
  cross-run equivalence verdict. (`agenttrace replay-verdict`;
  spec: ci/REPLAY_VERDICT_SPEC.md)
- **Checkpoint verification for Rekor records** — the declared
  gap above is closed: `--check-rekor` now also verifies the
  checkpoint (signed tree head) signature against Rekor's
  published log key, so the full chain — anchor signature, Rekor
  body binding, RFC 6962 inclusion, log-signed checkpoint —
  verifies end to end. Verified live against the production
  swarm anchor's entry (log index 4430772253).
  (spec: ci/REKOR_CHECKPOINT_SPEC.md) — DIFFERENTIATED: no
  docs-checked observability product documents anchored-record
  verification at all; checkpoint verification inside an
  agent-record audit chain is also Tracekit's core design
  (RFC 6962 + C2SP cosigned checkpoints). AgentTrace's
  differentiation here is a live, cited production anchor
  (log index 4430772253) with inclusion + checkpoint verified
  end to end — Tracekit's Rekor anchoring is experimental and
  off by default and its public witness is not deployed —
  plus the surrounding combination in one system.
- **Security-questionnaire mapper (CAIQ/SIG-style)** — 15 control
  questions answered from the record's live verified state, each
  with its evidence pointer; anything the record cannot support
  is answered NOT EVIDENCED, and a broken chain degrades every
  answer. (`agenttrace questionnaire`;
  spec: ci/QUESTIONNAIRE_SPEC.md) — DIFFERENTIATED: no
  docs-checked observability vendor documents a questionnaire
  mapper; Vanta/Drata-class tools answer from their own control
  state, not from a verified agent-action record.
- **Retention configurator** — retention as a policy event in the
  record: show/set with the EU AI Act Art. 19 floor comparison,
  a warning (never a block) below the floor or when shrinking an
  anchor-covered value, and the bundle's RETENTION.md derived
  from the same effective value. (`agenttrace retention`;
  spec: ci/RETENTION_SPEC.md) — DIFFERENTIATED: competitor
  retention is a mutable, plan-tiered setting; none documents it
  as a signed, versioned record.
- **Evidence-pack PDF with auditor signature block** — the pack
  as a printable PDF (standard-library generator, no new
  dependency) ending in a signature block with the head hash,
  anchor reference and verdict printed for cross-checking; a NOT
  VERIFIED pack is stamped so it cannot look signable.
  (`agenttrace evidence --format pdf`) — DIFFERENTIATED: no
  docs-checked vendor ships a signable PDF pack.
- **Erasure verification report** — every `erasure_receipt` in a
  record re-verified (chain intact, destroyed key absent by
  fingerprint, envelopes still undecryptable, counts matching)
  as a standalone attestation with the method's limits stated.
  (`agenttrace erase report`) — DIFFERENTIATED: crypto-shredded
  erasure itself is not unique — Logsiegel ships per-entry
  key-deletion shredding (the log stays byte-identical and
  verify still passes) and Tracekit ships per-run vault
  key-destruction erasure with a signed erasure record.
  Neither documents a standalone erasure verification report,
  and neither documents per-subject shredding: on the evidence
  opened, what is undocumented elsewhere is AgentTrace's
  per-subject granularity plus this standalone report
  re-proving a completed erasure (destroyed key absent by
  fingerprint, envelopes still undecryptable, counts matching).
- **Sealed costs in the dashboard** — the overview re-verifies
  the record's cost seal and shows its per-customer totals; a
  drifted seal shows SEAL UNVERIFIED, and a record with no seal
  says so explicitly. — DIFFERENTIATED: cost dashboards are
  commodity; sealed, re-verified totals bound to the anchored
  record are documented for none of the checked vendors.
- **LangChain + CrewAI producers** — callback/step producers
  writing framework runs into the record with the frameworks' own
  correlation IDs preserved (CrewAI emits none — one listener,
  one trace, no invented linkage). (`agenttrace.producers`) —
  TABLE-STAKES, labelled honestly: every observability vendor
  ships framework integrations; the differentiation is the
  record they feed, not the adapters.
- **Redaction verification report** — the record's redaction
  claims re-proven after the fact: every stored payload re-run
  through the capture scrubber (a further firing = incomplete
  redaction; an unrecorded event that would fire = an un-redacted
  match, named by seq), recorded pattern classes and match counts
  checked against the tokens present. Honest limits printed:
  "no match" means no *known-pattern* match, not a proof no PII
  exists. (`agenttrace redact-report`) — DIFFERENTIATED:
  gateways and observability tools document capture-time masking;
  none documents a verifier for a stored record's claims.
- **Base-install anchor fallback (bug fix)** — on an install
  without the `cryptography` package, `setup` and the default
  `anchor` no longer die with a traceback: with no Ed25519 key
  present they fall back to HMAC as designed, and an explicitly
  Ed25519 setup gets the plain-language signing-extra error.
- **MCP tool-call producer** — Model Context Protocol sessions
  recorded as they happen: `tools/call` request/response pairs
  become record events (unanswered calls recorded as
  `no_response`), the `initialize` handshake identities are
  captured, and a `_meta` traceparent (SEP-414) is preserved.
  Pure dict processing — no MCP SDK. (`agenttrace.producers.mcp`,
  `agenttrace ingest --mcp`) — DIFFERENTIATED: the MCP spec has
  no native audit record (modelcontextprotocol #178, which asked
  for signed, immutable audit trails, was closed not_planned —
  a demand signal, not a live ask — and MCP server SDKs field
  requests for audit logging hooks, csharp-sdk #359); peers do
  ship signed MCP records — Tracekit ships LangChain + MCP
  producers and AEVS ships signed MCP receipts. AgentTrace's
  differentiation is the MCP record feeding the full evidence
  system — anchoring, provenance, questionnaire, erasure — in
  one record.
- **OpenTelemetry GenAI exporter** — the record as OTLP/JSON
  spans for the observability stack a team already runs: one
  `invoke_agent` root per trace, `execute_tool` children, every
  span carrying its chain hash, the roots carrying the live
  verification verdict and the covering anchor. GenAI semantic
  conventions pinned at v0.1.0 (still Development upstream).
  (`agenttrace export-otel`) — DIFFERENTIATED: span export is
  commodity; spans that carry their own chain hashes and a
  verification verdict — a broken record exports
  `verified=false` — are documented for none of the checked
  vendors.
- **SIEM export of verified anchor events** — the anchors as
  ArcSight CEF or Splunk HEC security events (file or webhook),
  each carrying the live verification verdict for that anchor;
  a failed anchor exports as FAILED, never dropped, never OK.
  (`agenttrace export-siem`; spec: ci/SIEM_EXPORT_SPEC.md) —
  DIFFERENTIATED: SIEMs consume every vendor's logs; none of the
  checked vendors documents anchor events whose verdict was
  re-derived at export from the signed record.
- **in-toto attestation export** — the verification itself as an
  in-toto Statement v1 (subject = the record head, predicate =
  the live verdict with the latest anchor and its Merkle root),
  optionally DSSE-signed with the record's Ed25519 key — no
  shared-secret fallback; an unsigned statement is labelled
  unsigned. (`agenttrace attestation`; spec:
  ci/INTOTO_SPEC.md) — DIFFERENTIATED: the verdict becomes a
  standard supply-chain artifact, checkable with DSSE/in-toto
  tooling; no checked vendor documents attesting its audit
  verdict in this form.
- **Evidence-access receipts** — generating an evidence pack,
  bundle or questionnaire appends a receipt to a hash-chained
  access log beside the record: actor, action, the artifact and
  its SHA-256, and the store head it was generated from. The
  access log's own chain verifies (or names the edited seq).
  (`agenttrace access`) — DIFFERENTIATED: Langfuse shipped
  read-access audit logs for its platform (2026-11); a
  tamper-evident access log for the evidence artifacts
  themselves, verifiable offline from the files alone, is
  documented for none of the checked vendors.

- **External receipt verification** — receipts AgentTrace did
  not produce, verified offline: the bilateral receipt chains
  proposed for Microsoft's agent-governance-toolkit (#1249), the
  Nobulex `decision_receipt` conformance shape, and Acta
  envelopes — RFC 8785 (JCS) canonicalization, Ed25519
  signatures, chain linkage, keys pinned from a local trust file
  only. Proven against published cross-implementation test
  vectors. (`agenttrace verify-receipt`;
  spec: ci/RECEIPT_VERIFY_SPEC.md) — DIFFERENTIATED: the
  governance toolkits ask for receipts "verifiable without
  trusting the operator"; an independent verifier for them,
  inside an evidence system, is documented for none of the
  checked vendors. Honest limit: the bilateral profile itself
  is a proposal with no published example receipt — that shape
  is implemented from the proposal text and makes no
  cross-implementation claim; the conformance shapes carry the
  interop proof.
- **Tracekit bundle verification** — a peer's `.tkb` bundle
  verified under the assessor's pinned trust config: JCS record
  hashes and signatures, key-epoch timeline, C2SP cosigned
  checkpoint, witness quorum, RFC 6962 inclusion; tampering is
  named at the record, and format features outside the verified
  subset report UNSUPPORTED rather than a guessed pass. The
  verdict can be recorded as an attested event in a record.
  Proven against Tracekit's published golden bundles and
  conformance negatives, hash-checked against its own pinned
  expectations. (`agenttrace verify-bundle`;
  spec: ci/TKB_VERIFY_SPEC.md) — DIFFERENTIATED: interop at
  the assessor boundary — verifying a peer's evidence instead
  of demanding the peer's users switch tools. Verification
  only, deliberately: a .tkb carries commitments, not content,
  so there is nothing to import but the verdict.
- **Logsiegel receipt verification** — a Logsiegel single-entry
  receipt (entry + RFC 6962 inclusion proof + signed
  checkpoint) verified against a log key pinned out-of-band;
  no pinned key, no VERIFIED. Proven against Logsiegel's
  published reference fixtures. (`agenttrace
  verify-logsiegel-receipt`; spec:
  ci/LOGSIEGEL_RECEIPT_SPEC.md) — DIFFERENTIATED as part of
  the multi-producer verification set above; on its own it is
  a small, exact verifier.

- **Published format spec + conformance kit** — the canonical
  record / anchor / witness format written from the code as it
  is (`docs/FORMAT.md`: the canonical form and its exact
  divergence from RFC 8785, the chain, anchor v1–v3, the Merkle
  construction, the ordered verification checks, verdicts and
  exit codes), plus a conformance kit (`conformance/`) whose 16
  vectors derive from a real 314-event record: golden hashes, the
  head, a Merkle proof against an anchor's signed root, an
  Ed25519 anchor vector (public key only), and five negative
  variants each pinned to the check, seq and failure detail a
  conforming verifier must produce. `agenttrace conformance`
  runs the kit; a third party implements against the vectors,
  not against AgentTrace internals. — DIFFERENTIATED: Tracekit
  also publishes a spec + kit (the peer shape that set this
  bar); AgentTrace's vectors are derived from a real
  production-shaped record rather than constructed fixtures,
  and the checker runs the live CLI semantics.
- **Signer-isolation grading, measured and recorded** — anchors
  can record the signing environment as MEASURED at anchor time
  (key class/source, key-file permissions, key owner vs the
  anchoring process, whether the key sits under roots the
  producing environment can reach), graded by a published
  rubric and covered by the anchor signature; `verify` surfaces
  the grade as a recorded measurement. Any producer-reach fact
  grades `co-located` — the honest grade for a same-user dev
  setup, and the grade this project's own anchors get.
  (`agenttrace anchor --signer-isolation`;
  spec: ci/SIGNER_ISOLATION_SPEC.md) — DIFFERENTIATED:
  Tracekit records signer isolation as a graded property too;
  AgentTrace's grade is derived from measurements taken by the
  anchoring code, never self-declared, with `remote` reserved
  rather than claimed and the forgery limit stated in the spec.
- **Capture-completeness attestation** — producers attest runs
  in the record itself (started / finished with the expected
  count, gap events on interruption); verification re-derives
  each attested run's count from the events present and reports
  completeness separately from integrity: COMPLETE /
  INCOMPLETE (named runs; exit 3) / NOT ATTESTED (a legacy
  record verifies exactly as before). An intact-but-incomplete
  record now says so in those words. (`agenttrace verify`;
  `ingest --attest-completeness`;
  spec: ci/CAPTURE_COMPLETENESS_SPEC.md) — DIFFERENTIATED:
  Tracekit records signed capture-gap events against a tenant
  run-set registry; AgentTrace's completeness is a verification
  dimension re-derived from the record itself, with no registry
  to trust, and absence of attestation is a named state rather
  than silence.

- **Adversarial verifier hardening (cycle 6)** — a fuzz battery
  of 305 shipped test cases across every verification surface
  (core verify, prove, evidence, verify-receipt, verify-bundle,
  verify-logsiegel-receipt, conformance): malformed JSON,
  truncated files, type-confused fields, huge integers,
  duplicate keys, unicode/encoding attacks, signature edge
  cases. Probing found 83 traceback cases collapsing to 12 root
  causes — including attacker-crafted Ed25519 anchors whose
  signatures verify but whose malformed fields crashed the
  matcher, and a receipts logic bug that crashed on any broken
  decision/Acta envelope — all fixed with regression cases;
  zero hangs, zero false VERIFIEDs. The one cross-lane finding
  (shape-mutated conformance manifests crashed the checker) is
  fixed too: a malformed kit manifest is now a plain-language
  usage error. (`tests/test_fuzz_verifiers.py`) —
  DIFFERENTIATED: no docs-checked competitor publishes an
  adversarial test battery for its verifier; an auditor's first
  move is feeding the verifier garbage, and the battery is the
  standing proof of what happens then.
- **Interop conformance vectors (cycle 6)** — the conformance
  approach extended to the peer-format verifiers:
  `conformance/interop/` pins 26 vectors (verify-bundle 15,
  verify-receipt 11) whose goldens are byte-identical copies of
  the producers' own published artifacts (Tracekit golden
  bundles at its audited commit, the agent-governance test
  vectors), each sha256-pinned, with negatives pinned to the
  exact verdict and failure detail. `agenttrace conformance
  --interop` runs them. The bilateral profile still has no
  published example receipt, so it still has no golden — the
  kit says so. — DIFFERENTIATED: a third party can now test
  their implementation against AgentTrace's verdicts on peer
  formats, not just on AgentTrace's own.
- **Measured performance + evidence hotspot fix (cycle 6)** —
  `docs/PERFORMANCE.md` publishes timings at 1,982 events (the
  production store) and 50,000 events (the production events
  amplified into a fresh valid chain — derivation disclosed in
  the doc): verify 1.796 s, prove --check effectively flat, at
  50k. Profiling showed one `evidence` run parsed the store
  seven times; the contained fix (thread the verified result
  and loaded events through the anchor check and the access
  receipt) took 50k evidence from 10.659 s to a re-measured
  6.678 s median. — TABLE-STAKES as a feature (performance
  documentation is expected), published because the wedge is
  credibility: measured, method stated, limits stated.
- **Production dogfood wiring — LIVE (applied 2026-12-16)** —
  the daily swarm-pilot flow runs with cycle-5 properties
  switched on: completeness-attested ingest +
  signer-isolation-graded anchors (two flags on
  `agenttrace-swarm-anchor-daily` plus an exit-3 alert class),
  after a full mirror rehearsal in cycle 6. Attestation is
  forward-only (re-ingesting already-present events appends no
  attestation), and the production anchors honestly record
  grade `co-located`. Confirmed in production 2026-12-17: the
  2026-12-16 daily anchor (2,182 events) carries the measured
  signer-isolation grade, and the production store (2,344
  events) verifies Chain OK with **Completeness: COMPLETE** —
  the first attested Hermes batch has landed under the flag.
- **Clean-room second implementation + spec errata (2026-12-17)**
  — an independent TypeScript verifier
  (`implementations/ts-verifier/`, zero npm dependencies) was
  written from `docs/FORMAT.md` and the conformance kit alone,
  without reading the reference implementation. It passes all
  16 kit vectors — goldens byte-exact, the five negatives
  failing with their pinned check, seq, and detail — re-verified
  independently against the working copy's kit, plus a 9-group
  supplemental self-test covering behavior the kit does not pin
  (HMAC v1/v2, numeric edge cases, empty stores, exit codes).
  A pytest case now runs the kit against it wherever Node
  exists (skipping, never faking, where it does not), mirroring
  the Rust agreement test. The implementer's 26 spec findings
  are filed in the implementation's SPEC-ERRATA.md, and
  FORMAT.md gained a normative errata section (§9): a
  consolidated exit table (exit 2 = verification could not be
  performed; exit 1 = performed and failed — the exit-2 classes
  re-confirmed empirically against the reference CLI) and a
  disposition for every finding. The deepest finding is a
  parsing rule the spec now states: canonical serialization
  preserves the integer/float distinction, so parsers must keep
  integers exact and decimals as binary64 — a naive
  parse-everything-as-double implementation diverges.
  — DIFFERENTIATED: the spec is now proven implementable by a
  third party, which is the credibility claim the format spec
  always implied but had not demonstrated.
- **Third-party implementer guide (2026-12-17)** —
  `docs/IMPLEMENTING.md` walks an outside engineer from the
  spec to a passing conformance run: the build order that works
  (canonical form first, with the E02 numeric-parsing trap
  highlighted), the conformance kit as a test harness (what a
  runner must satisfy), the TypeScript verifier as the worked
  example, exit-code and failure-detail discipline, and a
  pre-flight checklist for claiming conformance. Every command
  printed in it was run in the lane before integration.
- **Non-finite / duplicate-key rejection (2026-12-17)** — the
  two errata the clean-room run left open (FORMAT.md §9 E03/E04)
  are closed in both implementations: NaN/Infinity/binary64-
  overflow values and duplicate JSON keys are exit-2 input
  errors at load, verify, and append time, with 33 new tests.
  Every bundled real record was scanned clean before the change
  (46 files, 1,902 records), and the production swarm store and
  the Roth record re-verified after it.
- **Evidence one-pass fix (2026-12-17)** — the last duplicate
  full parse in evidence generation is gone:
  `store.verify_and_load_events` verifies and retains events in
  one pass (broken chains return the identical verdict and no
  events), and `evidence.gather` uses it. Parse count at 50k:
  100,002 → 50,009 `json.loads`; the pack is byte-identical
  except its timestamp; paired measurement on the development
  VM (anchored configuration, median of 3): 2.217 s → 1.901 s.
  The remaining single pass + rendering is the documented
  floor. (`docs/PERFORMANCE.md` addendum.) — TABLE-STAKES
  hygiene, landed because a published performance claim should
  not carry a known duplicate pass.

  Cycle-5 research check (2026-12-15): Tracekit has shipped
  nothing new since the cycle-4 audit (same repository HEAD,
  latest release still v1.8.2), and the agent-governance
  bilateral receipt profile remains prose-only — no published
  example receipt exists — so verify-receipt's declared gap
  stands exactly as written. halo-record and Logsiegel are
  likewise unchanged since the audit.

  Also gated and **rejected** this cycle, with evidence: a
  pre-execution policy gate (Tracekit's core — a different
  product axis; AgentTrace records and proves, it does not
  gate execution, and the honest docs now say so); full .tkb
  import/merge (bundles carry commitments, not content — no
  concrete user reason); AEVS receipt verification (its
  verification is a hosted API call, which contradicts the
  offline, pinned-key model); an MCP-native receipt format
  (modelcontextprotocol #178 was closed not_planned with no
  implementable format).

## Next

- **PyPI publication.** The package is release-ready (artifacts
  build, metadata checks pass, a clean-environment install runs
  the full demo); publishing needs the maintainer's PyPI token —
  the one step that cannot be automated from here.
- **Buyer evidence before more mechanism.** The Critic's standing
  verdict — in the Critic's words, "the combination is unowned"
  (read scoped: no opened competitor ships the full combination
  as one system), and the buyer evidence is zero — still
  governs: the hosted evidence vault stays sequenced after
  pilot signal, deliberately not built.

## The counterarguments, kept on purpose

- The EU AI Act requires logs and six-month retention — **not**
  tamper-evidence. The strongest regulatory hook is NIST AU-9
  (protect audit information from modification and deletion), and the
  pitch leads with it.
- AWS gives platform answers (CloudTrail validation, S3 Object Lock)
  that may satisfy a given reviewer without any agent-specific tool.
  The wedge is that those say nothing about agent *decisions*.
- Practitioner demand evidence is thinner than vendor/regulatory
  evidence: practitioners ask for exportable evidence, retention,
  replay and cost — outcomes, not mechanisms. The product sells
  outcomes; the cryptography is how it keeps the promise.
- halo-record exists and is good, and Tracekit (2026) ships
  signed, hash-chained, witness-cosigned records with
  offline-verifiable bundles — verified hands-on this cycle
  against its published golden bundles — plus a pre-execution
  policy gate AgentTrace does not have. Its graded signer
  isolation and published format spec + conformance kit are
  now matched in AgentTrace's own form (grading measured at
  anchor time rather than declared; the spec and kit derived
  from a real record). Logsiegel ships crypto-shredding with
  inclusion receipts. The axis has real peers now.
  The defensible ground is the combination as one runnable,
  verifiable system — RFC 3161, public Rekor anchoring, sealed
  costs, provable erasure, the questionnaire mapper,
  retention-as-record, the interop exports, a published format
  spec + conformance kit, measured signer-isolation grades, and
  completeness as a verification verdict — and the pilot
  service around it.
- AWS Assurance (GA, December 2026) auto-collects compliance
  evidence for AWS resources, AgentCore agents included, mapped
  to 4,000+ controls. For an AWS-only shop that is a real
  alternative for evidence *collection*. It does not claim the
  run record itself is tamper-evident or verifiable off-AWS,
  offline, by a third party — that remains the wedge.
- TrajeXY's Signet (commercial, launched 2026-12-16) pairs
  pre-execution mandate checks with a customer-owned
  hash-chained ledger — a new named peer on this axis, found
  in the 2026-12-17 research refresh. It publishes no
  artifacts AgentTrace could verify against yet; it joins the
  watch list, and its gating half is the axis AgentTrace
  deliberately does not occupy. The same refresh found
  Tracekit and Logsiegel unchanged since the cycle-4 audit
  (Tracekit still v1.8.2, its public witness still not
  deployed), no integrity features shipped by the observability
  incumbents, and the agent-governance bilateral receipt
  profile still without a published example receipt — so
  verify-receipt's declared gap stands as written.

  Watch refresh (2026-12-21): Signet was read at the primary
  source — a pre-execution mandate gate whose ledger publishes
  no spec, no witness/anchoring, no signature scheme, no
  erasure (the record is "permanent" by design), no cost
  sealing and no evidence export; its ground is prevention,
  the axis AgentTrace deliberately does not occupy, and a
  patent filing covers that half. Two further names joined
  the watch list: ZizkaDB (Product Hunt #1, 2026-12-20;
  per-agent hash chain on Postgres with lineage, replay and
  tombstone erasure — but the chain is **unkeyed**, no signing
  at all by its own threat model, so anyone with database
  write access can rebuild it) and SealedRun (a spec dated
  2026-09-29 — Ed25519 + ML-DSA-65, Rekor/RFC 3161 anchors,
  tombstone deletion, Python + TypeScript — the closest
  spec-level shape match yet, with no verified release since;
  watch, do not chase). Tracekit and Logsiegel are unchanged
  again, and the bilateral profile still has no published
  example receipt.

  Watch refresh (2026-12-26), correcting two lines above.
  **SealedRun has shipped**: PyPI carries 15 releases from
  2026-09-20 to 0.10.1 (2026-12-07), and its published example
  bundle verifies with its own verifier. Its hybrid Ed25519 +
  ML-DSA-65 signatures are something AgentTrace does not have.
  The two bundle formats do not interoperate. **ZizkaDB** 1.1.0
  (2026-12-23) documents a standalone offline verifier and
  optional hourly RFC 3161 timestamps of each agent's chain
  head. The events themselves are still hashed without a key,
  but with timestamps on, or with a head saved elsewhere, a
  later rebuild of the chain can be detected. The bilateral
  receipt profile still has no published example receipt.
