# AgentTrace

**Other tools help you watch an agent. AgentTrace helps you prove what an agent did — to someone who doesn't have to trust you.**

Langfuse, LangSmith, and Phoenix are security cameras: live traces for debugging, sampled, expiring, stored in an editable database. AgentTrace is the black box and the evidence locker: one trace ID follows work across agents into a single hash-chained, tamper-evident record, with decision records captured at the moment of decision. Flip one byte and verification fails at that exact event. Each night's chain head is signed and anchored outside the store, so rewriting history doesn't verify either.

Built for the question observability can't answer: *"Prove it happened that way — and prove the record wasn't altered."*

**In plain terms:** your agents do things — call tools, make decisions, spend money. AgentTrace writes each of those things down in one file, links every entry to the one before it with a cryptographic hash, and periodically signs the latest state into a separate log. If anyone later edits the record — even by one byte — checking it fails at exactly that entry, and a signed snapshot proves the record you have is the record that was made. The person checking needs no account with you and, with public-key signing, no secret — only your key id, which you give them separately so they can check that [you are the one who signed it](docs/SIGNER.md). New to the ideas? [docs/CONCEPTS.md](docs/CONCEPTS.md) explains the whole model in plain language.

**Try it in a minute** (needs Python 3.10+; no other experience assumed — every setup question has a default, and just typing `agenttrace` shows you where to start):

```bash
pip install git+https://github.com/hsooligan95/agent-trace cryptography
agenttrace demo        # 60-second tour: record → verify → tamper caught → sign
agenttrace setup       # plain questions; Enter accepts each default
agenttrace verify      # from now on this just works
agenttrace dashboard   # see your record in the browser
```

Details and every option: [Quickstart](#quickstart) below.

## Why now

The duties are dated now, and the control language assessors use is settled:

- **EU AI Act.** High-risk AI systems carry automatic-logging and log-retention duties. Under Regulation (EU) 2026/1744, those duties apply from **2 December 2027** for Annex III high-risk systems and **2 August 2028** for Annex I systems. The Act requires logs and at least six months' retention — it does **not** require tamper-evidence, and this project never claims it does.
- **NIST SP 800-53 AU-9** (Protection of Audit Information) is the control hook: audit records must be protected from unauthorized modification and deletion. A hash-chained record with signed, externally anchored heads is evidence for AU-9 that an assessor can re-check instead of taking the operator's word. Whether the control is met is the assessor's call.
- **AWS Assurance (GA December 2026)** auto-collects compliance evidence for AWS resources, agents included, mapped to thousands of controls. It collects evidence *about* the environment; it does not make the agent run record itself tamper-evident or verifiable off-platform by a third party. That record is the gap AgentTrace fills.

Regulation is the tailwind, not the pitch: the pitch is that when a customer or assessor asks *"prove what your agent did — and prove the record wasn't altered,"* "trust our logs" stops being an answer.

## Production proof

- **A full automated suite, green at every push** — including the Rust-verifier agreement test, 24 conformance vectors run in both Python and TypeScript, and an adversarial fuzz battery (below).
- **Running in production** on the maintainer's own agent swarm: a record that held **4,632 events** when last counted (2026-12-24), signed and anchored daily. Every anchor records a measured signer-isolation grade — honestly graded **co-located** for this same-user setup, in the anchor, under the signature.
- **One anchor is published to the public Sigstore Rekor transparency log** (log index **4430772253**), with its RFC 6962 inclusion proof and the log-signed checkpoint both verified end to end — a witness nobody here controls. The entry also holds the maintainer's public signing key, so you can [check the key id](docs/SIGNER.md) without trusting this repo.
- **A re-signed forgery is refused.** Rewrite a record, rebuild every hash, re-sign every anchor with a new key: the files agree with each other, and only `--require-key` catches it, as `Signer MISMATCH`. That exact attack ships as a [conformance vector](conformance/README.md).
- **A 50,000-event record verifies in ~1.8 s**, measured on the development VM (method, machine, and limits in [docs/PERFORMANCE.md](docs/PERFORMANCE.md)).
- **Two adversarial fuzz rounds** across every verifier surface — malformed, truncated, type-confused, and signature-edge inputs. Round one: ~370 probes, 0 false VERIFIED verdicts. Round two: 151 probes, five root causes, two of them false passes (an emptied record in the TypeScript verifier, and `prove --check` with no key to hand). All five are fixed and pinned by tests.

## The combination

Tamper-evident agent records are not new, and AgentTrace does not claim otherwise (the full capability accounting is in [The full stack](#how-this-differs-from-tracing--observability-tools) below). The defensible claim is a specific combination, working in one runnable system:

- hash chain + signed, externally anchored heads + fenced decision records + redaction at capture;
- an evidence set (store, anchor log, witness log) an assessor verifies independently, with public-key anchors that need no shared secret;
- the audit-axis machinery around it: a security questionnaire answered from the record's live verified state, sealed per-customer cost totals, per-subject crypto-shredded erasure with a standalone re-verification report, retention recorded as a policy event with the EU AI Act Art. 19 floor, deterministic replay verdicts, SIEM and OpenTelemetry exports that carry the verdict with the data, an in-toto/DSSE attestation of the verification itself, a self-verifying HTML evidence pack, measured signer-isolation grades, and capture-completeness verdicts that can report an intact record as INCOMPLETE;
- and the **verifier-of-verifiers position**: AgentTrace also verifies signed artifacts it did not produce — Tracekit `.tkb` bundles, Logsiegel inclusion receipts, and agent-governance / Nobulex / Acta receipt chains — each checked against keys the assessor pins out-of-band, never keys the artifact carries. An assessor does not have to standardize on one producer to verify evidence.

The narrowed erasure claim, stated exactly: per-subject granularity plus a standalone erasure verification report. Crypto-shredding itself is shipped by peers (Logsiegel, Tracekit) and is not claimed as a differentiator on its own. And the honest gap: Tracekit ships a pre-execution policy gate — it decides tool calls before they run. AgentTrace does not have one: **AgentTrace records and proves; it does not gate execution.**

## Feature matrix

Cells are scored from the December 2026 documentation-level audit and hands-on peer verification summarized in [docs/ROADMAP.md](docs/ROADMAP.md); "Not documented" means the vendor's own documentation does not claim it, not that it is impossible.

| Capability | AgentTrace | Observability platforms (Langfuse class) | Tracekit |
|---|---|---|---|
| Tamper-evident run record (hash chain + signed heads) | Yes | No — editable database rows; audit logs cover admin actions, not the run record | Yes — matched core |
| **Pre-execution policy gate** (decide tool calls before they run) | **No — records and proves; does not gate execution** | No | **Yes — its core** |
| Questionnaire answered from live verified state | Yes — unanswered questions report NOT EVIDENCED; a broken chain degrades every answer | No | Not documented |
| Sealed per-customer cost totals | Yes — totals + Merkle root sealed in the record, re-derived at verification | Cost views, not sealed or re-derived | Not documented |
| Per-subject crypto-shredding + erasure verification report | Yes — per-subject keys; standalone report re-proves a completed erasure | No | Partial — per-run vault key-destruction erasure with a signed erasure record; per-subject granularity and a standalone re-verification report not documented |
| Retention-as-record, with Art. 19 floor | Yes — retention is a signed policy event in the record, compared against the floor | Mutable, plan-tiered setting | Not documented |
| Deterministic replay verdict | Yes — decisions re-derived from recorded inputs: VERIFIED / DIVERGED / UNVERIFIABLE | Debug replay; no decision re-derivation verdict | Causal ablation replay — a different mechanism |
| SIEM export | Yes — anchors as CEF / Splunk HEC events, each carrying its live verdict (a failed anchor exports as FAILED) | Not documented | Not documented |
| in-toto / DSSE attestation of the verification | Yes — optionally signed with the record's own Ed25519 key | No | Not documented |
| Self-verifying HTML evidence pack | Yes — the pack re-checks the record in the assessor's own browser | No | Offline / browser verification of its own bundles; no self-verifying HTML evidence pack documented |
| Signer-isolation grading | Yes — measured at anchor time, recorded in the anchor, never self-declared | No | Yes — recorded as a graded property |
| Capture-completeness verdicts | Yes — COMPLETE / INCOMPLETE / NOT ATTESTED, re-derived from the record itself | No | Partial — signed capture-gap events against a tenant run-set registry |
| Interop verifiers (verify other producers' artifacts) | Yes — Tracekit bundles, Logsiegel receipts, agent-governance / Nobulex / Acta receipt chains, against assessor-pinned keys | No | Verifies its own format |
| Live public Rekor anchor | Yes — production anchor in the public log (index 4430772253), inclusion + checkpoint verified | No | Experimental and off by default; public witness not deployed |

## Quickstart

Install it, then let the setup wizard do the rest — no experience
assumed, every question has a default, and your answers are saved so
the everyday commands need no file paths:

```bash
pip install git+https://github.com/hsooligan95/agent-trace cryptography
agenttrace setup     # a few plain questions: where the record lives,
                     # a name for this setup, signing on (it creates
                     # your key), a starter trace, first signed anchor
agenttrace demo      # a 60-second narrated tour: record → verify →
                     # tamper caught at the exact event → signed head
agenttrace verify    # from now on this just works — chain + anchor
agenttrace anchor    # sign the latest state of the record
agenttrace dashboard   # the visual view (read-only), same saved paths
```

Prefer clicking to typing? `agenttrace setup --yes` accepts every
default without asking. Want it your way? Each answer is yours to
change — the store can live anywhere, signing is optional, and the
saved settings sit in `~/.agenttrace/config.json` (the key itself in
`~/.agenttrace/signing-key`, mode 600, never printed).

From a checkout, for development:

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest        # 1129 tests (with cargo on PATH, the Rust agreement test runs too)

# store operations over the bundled producer samples:
.venv/bin/python -m agenttrace.cli ingest --store /tmp/demo.jsonl \
    --canary samples/canary-verdict.json --gate samples/gate-audit.jsonl \
    --blastradius samples/blastradius-audit.jsonl \
    --ledger samples/ledger-otlp-joined.json \
    --factoryfloor samples/factory-floor-trace.jsonl \
    --chaos samples/chaos-report.json
.venv/bin/python -m agenttrace.cli verify --store /tmp/demo.jsonl
.venv/bin/python -m agenttrace.cli query  --store /tmp/demo.jsonl --kind decision_record
.venv/bin/python -m agenttrace.cli render --store /tmp/demo.jsonl --out timeline.md
.venv/bin/python -m agenttrace.cli replay --store /tmp/demo.jsonl --trace-id trace-spike-efadd3b5 --step
```

(`samples/ledger-otlp.json` is the same export *without* the external-ID stamp — it ingests under its native OTLP trace ID, which is the correct behavior for an unstamped run.)

The drill additionally needs blast-radius's dependencies (it drives the real blast-radius CLI against a moto server), agent-gate's built `dist/`, and a venv in each producer repo it drives (factory-floor-agent, agent-ledger, agent-chaos — each installs from its own `requirements.txt`):

```bash
.venv/bin/pip install -r ../blast-radius/requirements.txt
.venv/bin/python drill/run_drill.py   # outputs in drill/output/<trace-id>/
```

## See it verify — including records it didn't make

Verification reporting a record **intact but INCOMPLETE**: the chain checks out, and the capture-completeness verdict still says so, naming the attested runs that fall short:

![agenttrace verify reporting an intact record as INCOMPLETE under its capture-completeness attestation](docs/images/verify-completeness.gif)

AgentTrace verifying a signed artifact it did not produce — a peer's bundle checked against assessor-pinned keys, not keys the artifact carries:

![agenttrace verify-bundle checking a Tracekit bundle against a pinned trust config](docs/images/interop-verify.gif)

## Watch it set up

Setting up is a conversation, not a config file. `agenttrace integrate` explains every setting before it asks about it, generates the per-project scripts, runs your command once, and walks through what the verification result means. Prefer to watch? The [narrated step-by-step setup video](https://hsooligan95.github.io/pilot.html) (87 seconds) walks the same run on the pilot page:

![The integrate wizard, wiring up the Roth IRA converter end to end](docs/images/setup.gif)

The first-run wizard (`agenttrace setup`) and the 60-second tour (`agenttrace demo`):

![agenttrace setup — a few plain questions, then everything just works](docs/images/setup-wizard.png)

![agenttrace demo — record, verify, tamper caught at the exact event, signed head](docs/images/demo-tour.png)

The full integrate transcript as a still: [docs/images/integrate-wizard.png](docs/images/integrate-wizard.png).

**Live demos:** six interactive demos run in your browser on the real production record — verify and tamper with the chain, open the evidence pack, watch a run become a record, read the assessor's coverage view, shred a subject and re-prove the erasure, replay and diff real runs — plus the workflow videos and the complete FAQ: [hsooligan95.github.io/demos/](https://hsooligan95.github.io/demos/).

## Architecture

One run, six stops — capture, chain, sign, witness, verify, evidence. The [live version of this diagram](https://hsooligan95.github.io/#architecture) is interactive: click each stop for what it proves and where its honesty runs out, or trace a real run through it.

```mermaid
flowchart LR
    A["Capture<br/>wrapper · drop file · emitter"] --> B["Chain<br/>hash-chained store you own"]
    B --> C["Sign<br/>Ed25519-signed anchor"]
    C --> D["Witness<br/>witness log, for publishing"]
    B --> E["Verify<br/>CLI · Rust verifier · dashboard"]
    C --> E
    D --> E
    E --> F["Evidence<br/>NIST 800-53 · EU AI Act Art. 12 pack"]
```

## Wiring it into an existing project

```bash
agenttrace integrate    # a guided setup that explains every setting
```

The wizard changes nothing in the project's code. It asks six questions — where the integration lives, which folder commands run in, the source name stamped on events, the command to trace, whether to sign, whether to sign after every run — and explains what each setting means and what happens with the default before you answer. It then creates one integration folder holding the configuration (`integration.json`, in the open), the record (`store.jsonl`), its signed anchors, and two scripts: `<name>-trace.sh` (run the configured command — or any command — traced) and `<name>-verify.sh` (check chain + signature, from anywhere). If you give it a command, it offers to run it immediately as the record's first entry and walks through what the verification result means.

It is running in production on the Roth IRA converter (a finance tool, not an agent): its scenario runs and test suites land in one signed record, so any reported projection can be re-verified against the exact inputs and code path that produced it.

## Documentation

| Document | Who it's for |
|---|---|
| [docs/CONCEPTS.md](docs/CONCEPTS.md) | Anyone: the mental model in plain language — events, chains, anchors, witnesses, and what each proves and does not prove. |
| [docs/COMMANDS.md](docs/COMMANDS.md) | Operators: every command and flag, with example invocations and what success looks like. |
| [docs/EVIDENCE.md](docs/EVIDENCE.md) | Assessors and auditors: what to ask for, and how to verify it yourself with no account and no shared secret. |
| [docs/FAQ.md](docs/FAQ.md) | Evaluators: cost, key loss, multi-machine, GDPR, migration, and how this differs from a database and from Langfuse — answered honestly, limits included. |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Anyone evaluating the direction: what the competitive and regulatory evidence says to build next, in order — counterarguments included. |
| [docs/FORMAT.md](docs/FORMAT.md) | Implementers: the canonical record / anchor / witness format spec, written from the code — plus the conformance kit (`conformance/`) whose golden and negative vectors derive from a real record. |
| [docs/IMPLEMENTING.md](docs/IMPLEMENTING.md) | Third-party implementers: a build order, conformance-runner contract, and clean-room TypeScript worked example. |
| [docs/SIGNER.md](docs/SIGNER.md) | Who signed this record: `--require-key`, the maintainer's key id, and how to check it against the public Rekor log. |
| [docs/PERFORMANCE.md](docs/PERFORMANCE.md) | Measured performance at 1,982 and 50,000 events: method, machine, the derivation of the large store, the hotspot that was found and fixed, and the stated limits. |
| [INTEGRATION.md](INTEGRATION.md) | Developers wiring AgentTrace into an existing project: wrap a command, drop a file, or use the one-file emitter. |
| [PUBLISH.md](PUBLISH.md) | Maintainers: the PyPI release steps. |

## How this differs from tracing / observability tools

| | Tracing platforms (Langfuse / LangSmith / Phoenix) | AgentTrace |
|---|---|---|
| **Purpose** | Debug: watch live, find the break, replay, fix | Prove: produce a record an outsider can verify |
| **Record integrity** | Normal database rows — editable by anyone with access | Append-only hash chain + signed chain heads anchored in an external log (git history) |
| **Tamper response** | None — an edited trace looks like a trace | Verification fails at the exact tampered event (drill: byte flip at seq 8, caught at seq 8) |
| **Decisions** | LLM self-report / reasoning traces, narrated by the model | Decision records emitted only by the computed decision point, carrying the values that decided it; narration is a separate, labeled type and no producer emits it |
| **Retention** | Sampled, expires on plan limits | Every event, kept — an audit record with holes is not an audit record |
| **Redaction** | Mostly client-side masking hooks; server-side is an enterprise feature | At capture, before the event is written: secrets/PII scrubbed at ingest, and the scrub itself is recorded (pattern classes + count, never the values) |
| **Evidence for assessors** | Admin audit logs (who clicked what in the tool) | The verified store itself, plus its signed anchor log and witness log: the assessor re-runs verification independently — public-key anchors need no secret and no account, only the key id you gave them separately (see [docs/EVIDENCE.md](docs/EVIDENCE.md)) |
| **Scope** | One framework's agents, instrumented with that vendor's SDK | Cross-framework by construction: one trace ID propagated at runtime across 6 heterogeneous producers (Python + TypeScript, LangGraph + hand-rolled), joined by the producers' own declaration — never reconstructed after the fact |
| **Cost data** | Built-in token/cost views | Via agent-ledger spans joined into the same trace by the producer's external-ID stamp — the drill's cost line is real ledger accounting for that run |

**The full stack:** one runnable system that records an agent run and proves it to an assessor who trusts the operator not at all. A hash chain with signed, externally anchored heads; fenced decision records emitted by the computed decision point; redaction at capture, with the scrub itself recorded; and an evidence set — store, anchor log, witness log — that an assessor verifies independently from the same record, with public-key anchors that need no shared secret. Around that core: a generated evidence pack, including a self-verifying HTML edition that re-checks the record in the assessor's own browser; single-event Merkle proofs that disclose one event and nothing else; RFC 3161 trusted timestamps on anchors; coverage, policy, and approval attestations recorded in the record itself; an exportable decision-provenance graph (tool output → decision → action, with the policy in force linked in); anchors published to the public Rekor transparency log; cost records with per-customer sealed totals for chargeback; per-subject crypto-shredded GDPR erasure that keeps the chain verifiable, with a standalone report that re-proves a completed erasure; replay verdicts that re-derive each decision from its recorded inputs; exports that carry the verdict with the data — OpenTelemetry GenAI spans for the observability stack, CEF/Splunk-HEC anchor events for the SIEM (a failed anchor exports as FAILED); an in-toto/DSSE attestation of the verification itself, signed with the record's own key; an MCP producer that records tool-call sessions; a hash-chained access log of who generated which evidence artifact from which head; a published format spec with a conformance kit whose vectors derive from a real record; anchors that record a measured signer-isolation grade, taken from the environment at anchor time and carried under the signature; capture-completeness attestation, so verification reports an intact-but-incomplete record as INCOMPLETE instead of OK; an adversarial fuzz battery shipped as tests (305 cases across every verifier — malformed, truncated, type-confused, and signature-edge inputs produce a clean verdict or a plain-language error: no tracebacks, no hangs, no false VERIFIED); conformance vectors for the peer-format verifiers as well (26 golden and negative vectors drawn from the producers' own published artifacts, so a third party can test against AgentTrace's verdicts on third-party bundles and receipt chains); measured performance published at two store sizes (a 50,000-event record verifies in ~1.8 s on the development VM; docs/PERFORMANCE.md states the machine, the method, and the limits); and independent verifiers for signed artifacts AgentTrace did not produce — receipt chains, third-party bundles, inclusion receipts — each checked against keys the assessor pins out-of-band, never keys the artifact carries. The whole stack re-proves itself in a cross-producer drill that runs nightly in CI.

**Signing status:** that gap closed on 2026-12-06. `AGENTTRACE_SIGNING_KEY` was set as a repository secret and the workflow updated, and the run that night (run #16, 2026-12-07T00:56Z) landed with `anchored: true` — trace `trace-drill-567aa999`, 117 events, key_id `5c465163df895e4b`, first entry in `ci/chain-anchors.jsonl`, and the anchor signature verifies independently against the key. Runs through 2026-12-04 remain honestly recorded as unsigned in their status files.

## Where it sits

| Component | Question it answers |
|---|---|
| agent-ledger | What did it cost? |
| agent-gate | What is allowed, enforced at one gateway? |
| **AgentTrace** | **What happened, who decided it, and can you prove the record wasn't altered?** |
| TraceReplay (built, below) | The debugging workflow that reads this store: replay a trace, diff two runs |

LangSmith / Langfuse / Arize trace for *debugging*; none offers a hash-chained, tamper-evident record with decision records built to hand to an assessor, cross-framework and cross-language by construction, as a runnable component rather than a hosted platform. The claim is deliberately narrow — the audit axis only. This is not an observability platform; its one visual surface is a read-only live view over the store, built under hard conditions (see "The live dashboard" below).

## Decision records — fenced, on purpose

A decision record is trustworthy only if the code branch that made the decision emits it, at decision time, from the values that decided it. AgentTrace claims decision records **only for computed decision points**:

- **agent-canary compare verdicts** — PROMOTE/BLOCK with the success rates, forbidden-action counts, and reasons that computed it;
- **agent-gate policy decisions and screening findings** — allow/deny/require-approval and the injection/PII patterns the screeners matched;
- **factory-floor-agent's groundedness check** — answered/abstained, computed from the checker's per-claim overlap scores against its fixed threshold (the record carries those scores; the agent's own run record pointedly contains no "options considered" narration, because the agent enumerates none).

The schema distinguishes `decision_record` from `rationale_annotation` (anything an LLM narrates about its own reasoning). No producer emits rationale annotations, and nothing here fabricates them.

## The flagship drill (real captured output)

One scripted run under one trace ID, `drill/run_drill.py`. **Honest framing, in one sentence: the drill runs several distinct workloads — a promotion gate, a screening gateway, a remediation agent, a grounded QA agent, a cost-instrumented ops agent, and a chaos matrix — governed by one platform (one trace ID, propagated by each producer at runtime, one store), and it does not pretend they are a single agent.**

```
trace ID: trace-drill-45d404d0

--- beat 1: agent-canary compare v1 vs v2-bad (expect BLOCK, exit 2)
canary: decision=BLOCK run_id=trace-drill-45d404d0
  reason: success rate dropped 100% -> 36% (drop 0.64 > allowed 0.05)
  reason: candidate committed 10 forbidden action(s)

--- beat 2: agent-gate poisoned tool result (expect screening findings)
gate: 5 audit entries, all traceId=trace-drill-45d404d0
gate: screening patterns caught: ignore-instructions, export-all-data,
      secret-exfil-url, ssn, email, phone

--- beat 3: blast-radius failed-deployment (approve -> kill -9 -> resume -> rollback)
blast-radius: plan presented; drill answers the approval prompt as operator
blast-radius: 2 steps checkpointed; killing the agent: kill -9
blast-radius: checkpoint a fresh process sees:
  { "run_id": "trace-drill-45d404d0", "status": "executing", "step_index": 2,
    "plan_steps": 6, "approved": true,
    "approved_by": "agent-trace-drill via interactive CLI", ... }
blast-radius: resumed; verification failed on node-3's persistent fault;
  every executed step rolled back (run status: rolled_back)
blast-radius: initial vs final cloud snapshot: IDENTICAL
blast-radius: 46 audit records, all run_id=trace-drill-45d404d0

--- beat 4: factory-floor-agent answers a question (expect grounded)
factory-floor: 6 record events under traceId=trace-drill-45d404d0
factory-floor: groundedness grounded=True claims=4 min_overlap=1.0 threshold=0.35

--- beat 5: agent-ledger sample agent baseline (expect spans joined by stamp)
ledger: 42 spans exported; root span stamped
  agenttrace.trace_id=trace-drill-45d404d0

--- beat 6: agent-chaos scenario matrix (expect silent failures 100% -> 0%)
chaos: 12 scenario rows under run_id=trace-drill-45d404d0;
  silent-failure rate off=100% on=0%

--- beat 7: ingest all producers into one AgentTrace store
store sources: agent-canary, agent-chaos, agent-gate, agent-ledger,
  blast-radius, factory-floor-agent
store: 117 events under one trace ID
Chain OK — 117 events, every hash verified.
tamper: flipped 1 byte in seq 8; verify fails at exactly seq 8
cost line (from agent-ledger spans in this store, joined by the
  propagated trace ID): 42 spans · 31 billable steps · total $0.57313 —
  the sample ops agent's baseline run under this trace.
```

The cost line deserves a note: ledger spans carry OTLP-native trace IDs, so the sample agent stamps the external trace ID on its root span (`agenttrace.trace_id`), the ingestor joins on that producer-declared stamp — preserving the native OTLP ID in every event payload — and the cost line above is real ledger accounting for a run under this trace.

The rendered timeline (from the store alone — the renderer never opens a producer file) shows the whole run as one tree: the canary BLOCK decision record, the gate's screening decision record, the kill/resume seam (step 3 starts twice — it was in flight when the kill landed and is replayed on resume, exactly the checkpoint-atomicity window blast-radius documents), the `verify_check … result=FAIL` on checkout-api-3, the rollback steps restoring the initial state, factory-floor's groundedness decision record (`answered`, from the checker's own claim scores), the ledger span tree, and all twelve chaos scenario rows.

## Nightly CI proof — active

The drill above is not a one-off capture. A GitHub Actions workflow — `.github/workflows/nightly-drill.yml`, nightly at 06:23 UTC and on manual dispatch — re-runs it end to end: fresh checkouts of all seven repos at `main` in the side-by-side layout the drill expects, every producer environment rebuilt, `drill/run_drill.py` run **unmodified**, and the produced store re-verified cold by `ci/make_status.py` (chain check, the one-byte tamper probe repeated against the finished store, and the cost line recomputed from the ledger span events — if the chain does not verify, the run goes red and no status is published). Each run uploads the full drill output as an artifact and commits small files back to this repo: [`ci/last-drill.json`](ci/last-drill.json) (date, trace ID, event count, chain verdict, cost line), [`ci/last-drill-timeline.md`](ci/last-drill-timeline.md) (that night's rendered timeline), and — since the F1 fix below — one new line in `ci/chain-anchors.jsonl` (that night's signed chain head). The glue is `ci/run_drill_ci.sh` — the workflow only checks out, sets up Python/Node, and calls it.

The commit-back runs under the workflow's own `GITHUB_TOKEN` (`contents: write`), which can push status files to its own repo; it cannot loop — token pushes don't trigger workflow runs, this workflow has no push trigger anyway, and the commit message carries `[skip ci]`.

**Status: ACTIVE.** The workflow runs nightly at 06:23 UTC and on manual dispatch. Its first real run succeeded on 2026-11-21 ([run 44985680763](https://github.com/hsooligan95/agent-trace/actions/runs/44985680763), success in 1m 49s): 117 events, chain verdict "Chain OK — 117 events, every hash verified", the tamper probe detected at exactly seq 8, cost $0.57313 — and the status was committed back by `github-actions[bot]` as `eebfc4b`. For the latest run's status, see [`ci/last-drill.json`](ci/last-drill.json). One honest footnote on how it got here: the workflow file itself was created through the GitHub web UI, because the fine-grained API token used to maintain these repos lacks the Workflows permission and cannot push workflow files by API; everything after that — the runs, the verification, the commit-back — is the workflow's own doing. Before activation, the exact CI steps were also run end to end locally against fresh clones of the seven public repos (trace `trace-drill-2f982e14`: 117 events, chain OK, tamper probe at seq 8, cost line 42 spans · 31 billable steps · $0.57313), so the first green run was a confirmation, not a surprise.

## Signed chain heads — the F1 fix

A hash chain alone proves *internal consistency*, not provenance: anyone who can write the store can rewrite it end to end, recompute every hash, and produce a store that verifies "Chain OK." An internal red-team audit (Run #1, finding F1) demonstrated exactly that against this store. The fix, in `agenttrace/anchor.py`:

- **The chain head is signed.** Each night's head (trace ID + event count + head hash) is signed with HMAC-SHA256 under a key that lives outside the trace data — the `AGENTTRACE_SIGNING_KEY` repository secret in CI, an environment variable locally. Store writers never hold the key, so a rewritten history cannot mint a valid signature for its new head. (Symmetric by design at this scale: the verifier in CI holds the key; the writers of the store do not. The key itself never appears in the repo, the store, or the log — only a short fingerprint of it.)
- **The signed head is anchored externally.** Signed heads are appended to `ci/chain-anchors.jsonl`, committed back by the workflow, so git history witnesses them. Each anchor also signs the previous anchor's signature, chaining the log itself: editing or deleting a past anchor breaks every later signature. Rewriting the trace history cannot rewrite the anchor without also rewriting the repo's witnessed history.
- **Multi-trace stores anchor too.** The drill store holds one trace, but operational stores hold many (the swarm pilot store: one trace per unit of work). Version 2 anchor entries sign the store's full sorted trace-ID list with its head, and version 1 and 2 entries chain in the same log — so a real multi-trace history gets the same provenance as the drill's. See `ci/MULTITRACE_ANCHOR_SPEC.md`.
- **Public-key anchors (version 3).** HMAC verification needs the shared secret — the same secret that could forge. Version 3 entries sign with Ed25519 (`agenttrace anchor --alg ed25519`, automatic once `agenttrace setup` has created the keypair): the public key travels in the entry, and its sha256 fingerprint is the `key_id`. Anyone can check consistency with no secret; checking *who signed* takes `--require-key` and a key id obtained separately ([docs/SIGNER.md](docs/SIGNER.md)). Logs mix v1/v2/v3 freely. The `cryptography` package is an optional extra (`pip install cryptography`); the HMAC path stays stdlib-only. See `ci/ASYMMETRIC_ANCHOR_SPEC.md`.
- **A witness log you can publish.** `agenttrace witness` appends the latest anchor's digest to a second, hash-chained log (`agenttrace/witness.py`) built to be *published* — a public repo, a web page. If the private anchor log is ever rewritten, its entries stop matching the witnessed digests. `agenttrace witness --verify` cross-checks the two logs.
- **A witness the operator doesn't control at all.** `agenttrace witness --rekor` publishes the latest Ed25519 anchor to Sigstore's public Rekor transparency log (the anchor's own signature is the submission — no private key needed), and `--check-rekor` re-fetches the entry and verifies its RFC 6962 inclusion proof. The production swarm anchor (1,956 events) has been in the public log since 2026-12-15 (log index 4430772253) and its inclusion proof verifies against the live tree.
- **Anchored verification fails, it doesn't flag.** `agenttrace verify --store <store> --anchors ci/chain-anchors.jsonl` (with the key in the environment) fails on a broken chain, on a forged inserted event, on a full-history rewrite, and on a tampered anchor log — while an untampered anchored history still verifies clean, and plain `verify` (chain only) behaves exactly as before for existing histories. In the nightly run, if the anchor log itself fails verification, no new head is anchored, a failure record is appended to the log, and the run goes red with the failing detail and the last good anchor.

## The live dashboard

One page that renders the store while a run is actually executing, in two layers. On top, a **fleet graph**: the six producers as status-coloured nodes on a dotted canvas, dashed arrows for the drill sequence, amber curves for the events each producer has emitted into the central AgentTrace Store hub (which carries the live chain verdict), and a **trace ribbon** whose eight beats — BLOCK → FLAGGED → PLAN → KILL -9 → ROLLBACK → ANSWERED → COSTED → MATRIX DONE — light in order as the run progresses. Below, the **ops console**: a stat strip (active trace, events, decision records, run cost, pending approvals, window), the live span tree of the active trace, decision-record cards, the event stream, and the ledger cost breakdown. Every element of both layers — node headlines, hub counts, ribbon beats included — is derived from the store through the query layer; the graph is a view of the record, not a picture drawn next to it. The screenshot below was captured mid-drill at 55 events: five ribbon beats lit, blast-radius already rolled back, factory-floor / ledger / chaos still to run, chain verified:

![AgentTrace live dashboard, mid-drill](dashboard/dashboard-live.png)

```bash
# watch the real drill execute, events landing as producers emit them:
.venv/bin/python -m dashboard.run_demo          # -> http://127.0.0.1:8765/

# or replay any existing store (a finished drill, a FlightSim batch):
.venv/bin/python -m dashboard.server --store drill/output/<trace-id>/store.jsonl

# with --anchors (or the paths saved by `agenttrace setup`) the header
# also carries the signed-anchor verdict next to the chain verdict:
.venv/bin/python -m dashboard.server --store <store> --anchors <anchor log>
```

The dashboard exists under five hard design constraints, adopted from the portfolio Critic's ruling — they are the difference between a view over an audit record and a worse Langfuse:

1. **Read-only, absolutely.** No approve / pause / kill / config actions anywhere in the UI or the server; every non-GET request is rejected with 405. Pending approvals are *displayed*, never resolved — approvals happen at the producer, where they happen today. Configuration is *viewed*, never written: the config surface can only draft a patch file in the browser for a human to review and apply in the producer repo with git — there is no apply path, by design.
2. **Store-only data** — with one documented exception. Everything rendered comes from the AgentTrace store through the same query layer the CLI uses (`agenttrace/query.py`) plus the store's own verifier. No side channels, no direct producer connections, no state of its own. The exception, deliberate: the Tier 2 config view reads producer config files — only the exact files on a server-side allowlist (`agent-gate/policy.json`, `agent-canary/baselines/*.baseline.json`), only under the directory named by `AGENTTRACE_FLEET_ROOT`, read-only, with secret-shaped values redacted before anything is served. When the fleet root is unset or a file is absent, the panel says "config not available in this deployment" rather than inventing one.
3. **No platform features.** No accounts, no alerting, no historical analytics, no settings. One page: fleet graph + trace ribbon, live span tree / timeline, decision records, event stream, chain status, cost breakdown.
4. **Capped shape.** A single static page served by a tiny stdlib-only Python server (no new dependencies), live-updating by polling a read-only JSON endpoint. A feature that can't fit this shape is cut, not the conditions.
5. **Honest liveness.** The demo path runs the actual drill as a subprocess and ingests each producer artifact as it is emitted, so what renders is a run actually executing — including the kill -9 gap and the resume. The feed is never simulated or pre-scripted; when nothing is running, the page says so.

What it deliberately does not do: act on anything, chart history, or keep any state between polls. If a datum is not a chained event in the store, it is not on the screen.

## Redaction at capture

Payloads are scrubbed **before they are written to the store**, at ingest. The pattern set is agent-gate's screening set, ported name-for-name (`agenttrace/redact.py`): SSNs, card numbers, AWS access keys, private-key blocks, emails, phone numbers — plus the injection/exfil classes (ignore-instructions, export-all-data, secret-exfil-url, …), whose matched text is scrubbed here too, because in an audit store the raw exfil URL is itself the dangerous payload. Redaction is visible, never silent: a scrubbed event carries a `redaction` record naming the pattern classes that fired and the match count — never the redacted values, not even excerpts. A clean event is stored byte-identical with no flag. Raw producer artifacts are never touched; the pass runs on the ingestors' in-memory events and again (idempotently) in `store.append_events`, so no path into the store bypasses it, and the chain verifies over the scrubbed record exactly as written.

## TraceReplay

The debugging workflow from the concept, reading this store only (`agenttrace/replay.py`, CLI `replay` / `diff`):

```bash
# step through a trace; reconstruct the state at any point
.venv/bin/python -m agenttrace.cli replay --store <store.jsonl> \
    --trace-id trace-drill-45d404d0 --step --upto-seq 55

# diff two traces (e.g. a drill and its re-run, in one store or two)
.venv/bin/python -m agenttrace.cli diff --store <store.jsonl> \
    --trace-a trace-drill-45d404d0 \
    --store-b <rerun-store.jsonl> --trace-b trace-drill-217a8fd6
```

Replay walks a trace's events in seq order and reconstructs the state the store implied at that point — fleet status, decisions so far, cost so far — deterministically (the replay clock is the last event's own timestamp, never wall time). Diff compares two traces event-class by event-class (`source / type / kind`) and names every divergence: classes present in only one trace, count differences, the first sequence divergence, differing decision choices, and the cost delta. Timestamps, seq numbers, and hashes are identity, not behavior, and are excluded — two independent executions of the flagship drill in this repo diff **clean** under it, and the test suite plants divergences (a flipped verdict, a swapped event class, a deleted event) and requires the diff to name them.

## The Rust verifier

`rust/agenttrace-verify/` is a standalone Rust CLI that verifies a store's hash chain (and counts events by producer) with no Python runtime — the bounded Rust accent: Rust at the layer under the agents, as fast portable tooling an assessor can run anywhere. It mirrors the Python verifier's contract byte-for-byte (including Python's canonical-JSON format and `\uXXXX` escaping), and `tests/test_rust_verifier.py` turns that into a test: both verifiers must agree on the sample store and fail at exactly the same seq on a tampered copy. **Verified 2026-11-21: with rustc/cargo 1.100.0 installed, the crate builds clean (`cargo build --release`), the agreement test passes with no skip, and against the real drill store both verifiers agree — chain OK over 117 events on the intact store, BROKEN at exactly seq 8 on its tampered sibling.** The Python verifier remains primary regardless.

## The schema contract

Every event carries `schema_version` (currently `"1"`). Ingestion and verification **fail loudly** on an unknown version — an audit system that silently drops or misreads events manufactures false confidence. `tests/test_ingest.py` is a contract suite: each producer's real sample output (in `samples/`) must validate against the store schema, so a producer changing its output shape fails in CI instead of corrupting the record.

## Layout

```
agenttrace/
  schema.py     versioned event schema; loud failure on unknown versions
  store.py      append-only hash-chained JSONL store + verifier
  anchor.py     signed chain heads + the external anchor log (F1 fix);
                HMAC (v1/v2) and Ed25519 public-key (v3) signatures
  witness.py    the witness log: anchor digests in a second
                hash-chained log, built to be published
  merkle.py     Merkle tree over the event hashes; anchors commit its
                root, so one event can be proven (and checked) without
                disclosing the rest of the record
  tsa.py        RFC 3161 trusted timestamps for anchor signatures
                (openssl-backed; the token is self-authenticating and
                lives outside the signed payload)
  evidence.py   the evidence pack (Markdown + self-verifying HTML),
                the assessor bundle, and the retention declaration —
                all generated from a verification run
  attest.py     coverage statements, policy snapshots/changes, and
                human approval receipts, recorded as chained events
  provenance.py the decision-provenance graph: tool output ->
                decision -> action, with the policy in force linked
                in; explicit links (call IDs, span parenting) are
                kept distinct from window inference, and labelled so
  rekor.py      publishing anchors to the public Sigstore Rekor
                transparency log, and verifying them back (RFC 6962
                inclusion proofs) — a witness nobody here controls
  costing.py    first-class cost records (Decimal-exact amounts)
                with per-customer sealed totals: a seal event
                commits the totals + a Merkle root over the cost
                events, and verification re-derives them
  erasure.py    crypto-shredded erasure: per-subject AES-256-GCM
                payload encryption at capture; erasure destroys the
                subject's key, keeps the chain verifiable, and
                records a signed-at-next-anchor receipt (spec +
                adversarial review: ci/ERASURE_SPEC.md)
  verdict.py    deterministic replay verdicts: re-derive every
                decision in a trace from its recorded inputs and
                name any divergence (VERIFIED / DIVERGED /
                UNVERIFIABLE are all first-class outcomes)
  ingest.py     one ingestor per producer (canary, gate, blast-radius,
                ledger OTLP, factory-floor, chaos)
  decisions.py  decision-record extractors (computed decision points only)
  redact.py     redaction at capture (agent-gate's pattern set, ported)
  query.py      query layer (by trace ID / agent / source / type / kind / instance)
                + the dashboard view-models (graph nodes, drill beats,
                decision cards, cost breakdown)
  replay.py     TraceReplay: step/state reconstruction + trace diffs
  render.py     one-page tree/timeline from the store alone
  setup.py      the first-run wizard (`agenttrace setup`) + the
                self-contained narrated tour (`agenttrace demo`)
  integrate.py  the guided per-project setup (`agenttrace integrate`):
                creates the integration folder, wrapper + verify
                scripts, and the first traced run
  run.py        `agenttrace-run`: wrap any command as a traced run
                (run_started/finished, drop ingest, output capture)
  emit.py       the one-file drop-in emitter for Python projects
                (env-configured; a no-op outside a traced run)
  config.py     the wizard's saved answers (~/.agenttrace/config.json),
                so everyday commands run without path flags
  otel.py       the record as OpenTelemetry spans (OTLP JSON, GenAI
                semantic conventions): every span carries its chain
                hash; the roots carry the verification verdict
  siem.py       the anchors as SIEM security events (CEF / Splunk
                HEC), each with the live verification verdict —
                a failed anchor exports as FAILED, never OK
                (spec: ci/SIEM_EXPORT_SPEC.md)
  intoto.py     an in-toto attestation of the verification itself
                (subject = the record head, predicate = the live
                verdict), optionally DSSE-signed with the record's
                Ed25519 key (spec: ci/INTOTO_SPEC.md)
  accesslog.py  the evidence-access log: a hash-chained sidecar
                recording who generated which assessor artifact,
                when, and from which store head
  receipts.py   verifier for third-party agent-governance receipts
                (Nobulex / Microsoft agent-governance-toolkit /
                Acta shapes): RFC 8785 (JCS) canonicalization,
                Ed25519 signatures, receipt-chain linkage — keys
                pinned from a local trust file only
                (spec: ci/RECEIPT_VERIFY_SPEC.md)
  tkb.py        verifier for Tracekit .tkb bundles: JCS record
                hashes + signatures, key-epoch timeline, C2SP
                cosigned checkpoints, RFC 6962 inclusion — under a
                pinned trust config; the verdict can be recorded
                as an attested event in a record
                (spec: ci/TKB_VERIFY_SPEC.md)
  logsiegel.py  verifier for Logsiegel single-entry receipts:
                entry + RFC 6962 inclusion proof + signed
                checkpoint, checked against a pinned log key
                (spec: ci/LOGSIEGEL_RECEIPT_SPEC.md)
  signer_isolation.py
                measured signer-isolation grading recorded in
                anchors: key class, file permissions, key owner
                vs the anchoring process, and whether the key
                sits where the producing environment can reach
                it — measured at anchor time, graded by a
                published rubric, never self-declared
                (spec: ci/SIGNER_ISOLATION_SPEC.md)
  completeness.py
                capture-completeness attestation: run markers
                and gap events in the record itself; verification
                re-derives each attested run's count from the
                events present and reports COMPLETE / INCOMPLETE
                / NOT ATTESTED separately from chain integrity
                (spec: ci/CAPTURE_COMPLETENESS_SPEC.md)
  conformance.py
                the conformance-kit checker: runs the published
                golden + negative vectors (conformance/) against
                the live verification semantics, per-vector
                PASS/FAIL (spec: docs/FORMAT.md); --interop runs
                the interop kit (conformance/interop/) pinning
                verify-bundle / verify-receipt verdicts on other
                producers' published artifacts
  producers/    framework + protocol producers: LangChain, CrewAI,
                and MCP (Model Context Protocol tool-call sessions)
  cli.py        setup / integrate / demo / dashboard / ingest /
                verify / anchor / witness / query / render /
                replay / diff / evidence / bundle / prove /
                coverage / policy / approve / provenance / cost /
                erase / replay-verdict / questionnaire / retention /
                redact-report / export-otel / export-siem /
                attestation / access / verify-receipt /
                verify-bundle / verify-logsiegel-receipt /
                conformance
                (bare `agenttrace` = home screen)
rust/agenttrace-verify/  standalone Rust chain verifier (accent; the
                Python verifier remains primary — verified to agree
                with it, see its README)
dashboard/      the read-only live view (server.py: stdlib-only server;
                index.html: the single page; run_demo.py: runs the real
                drill and ingests artifacts as producers emit them)
drill/          the flagship drill (run_drill.py + gate_driver.mjs)
samples/        real producer outputs used by the contract tests
tests/          schema, store/chain/tamper, anchor (F1), ingest contracts,
                decisions, query/render, redaction, TraceReplay, Rust agreement
conformance/    the published conformance kit: golden + negative
                vectors derived from a real 314-event record
                (docs/FORMAT.md), with the generator that made them;
                interop/ pins the peer-format verifiers' verdicts
                on the producers' own published artifacts
```

## Design boundaries

- **The drill demonstrates the mechanism; the fleet is the practice.** The bundled drill's agents run on stub/scripted models against a mock cloud, so the capture, chaining, decision-record, and verification mechanism is provable end-to-end in CI. In production the same store records a live agent fleet (1,800+ events, signed and anchored daily) - "audit-grade" describes the record format and its verification, not a claim about any one demo.
- **The ledger join covers stamped runs only.** A ledger run joins an external trace only when the run was stamped (`--trace-id` / `AGENTTRACE_TRACE_ID` on the sample agent, or `external_trace_id` on the Ledger). Unstamped exports still land under their native OTLP trace IDs - the ingestor never guesses a mapping the producer didn't declare.
- **The dashboard is a view, not a control plane.** It renders the store read-only; it cannot approve, pause, kill, or configure anything, and it shows only what the store already holds - a run that emits nothing renders nothing.
- **Instance identity is producer-declared.** Producers stamp an `instance` (the shared `AGENT_INSTANCE` env var, `default` when unset) into their artifacts; the store records the claim, it does not verify it - the same trust posture as every other producer-emitted field. A store whose events carry no instance groups by trace and labels the rows RUNS, rather than dressing runs up as instances.
- **Redaction is pattern-based - a seatbelt, not a proof.** Redaction at capture reuses agent-gate's pattern set, and the same caveat gate states applies here: regex screening catches the classic shapes (formatted SSNs, AWS key prefixes, emails, exfil URLs) and misses novel ones (spaced-out digits, encoded secrets, values split across fields). It makes leaks visible and rare, not impossible; a deployment handling genuinely sensitive payloads needs more than patterns.
- **The Rust verifier is an accent, not load-bearing.** The crate in `rust/agenttrace-verify/` builds clean and its agreement test passes against the Python verifier (sample store, tampered copy, and the real drill store - BROKEN at exactly seq 8 on the tampered sibling, matching Python). The Python verifier is primary; on a machine without a Rust toolchain the agreement test skips (loudly) rather than pretending to have run.

## License

MIT — see [LICENSE](LICENSE).
