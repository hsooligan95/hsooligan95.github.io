# Compliance Mapping

**Read this first:** everything on this page is *evidence mapping*, not certification. AgentTrace's evidence pack is evidence only — it is not a compliance claim and not a conformity representation of any kind. It presents observed, reproducible check results that an assessor weighs as one input among others. Whether any control is met is the assessor's call. The canonical pack document is [`docs/AU9_EVIDENCE_PACK.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/AU9_EVIDENCE_PACK.md); the pack itself is described in [[Evidence-Packs]].

## NIST SP 800-53 — AU-9, with AU-2 and AU-5

**AU-9 (Protection of Audit Information)** is the control the pack is built around: audit records must be protected from unauthorized modification and deletion. AgentTrace's response is mechanical, not testimonial — the record is hash-chained, its heads are signed and anchored outside the store, anchor digests are witnessed in a log the operator does not control, and alteration of a stored event is detectable by an assessor who re-verifies independently ([[Verification]]). The pack also maps AU-2/3/6/9/11 in its control table, with per-requirement gaps declared.

**AU-2 (Event Logging)** — which of the AU-2 minimum event types the record actually captures, measured against a real production store with `checks/au2_coverage.py` (production swarm store, 4,470 events, run 2026-12-23; a category verdict is PASS iff at least one event matches the stated rule *with* the required detail):

| # | AU-2 event type | Matches | Verdict |
|---|---|---|---|
| a | Prompts and tasks | 1,801 | PASS |
| b | Model calls with version | 10 of 79 dispatches | PASS |
| c | Tool calls with arguments and results | 1,795 | PASS |
| d | Policy decisions | 0 | **FAIL** |
| e | Identity use | 0 | **FAIL** |
| f | Configuration changes | 0 | **FAIL** |

The three FAILs are properties of what this store's producers capture, published so an assessor sees the gap rather than a curated subset: the swarm record captures dispatched tasks, model dispatches, and tool executions; it does not capture policy decisions, identity use, or configuration changes. (Later runs show the same shape at larger scale — the gap is in the producers, not the checker, and closing it is the capture-completeness work at the top of the product backlog. Capture completeness is also a first-class verification verdict in its own right: an intact record whose attested runs have gaps reports INCOMPLETE, exit 3 — see [[Command-Reference]].)

**AU-5 (Response to Audit Logging Process Failures)** — `checks/au5_fail_closed.py`, overall **PASS**: a guarded executor performs each action (file write, payment ledger, access change, external send) only after an audit append succeeds through the production store path. With the audit store healthy, all four executed; with the store pre-filled with a corrupt record, every append was refused (the store verifies itself before extending) and all four actions were blocked with no side effects.

## EU AI Act — Articles 12 and 19

For high-risk AI systems, the Act carries automatic-logging duties (Article 12) and log-retention duties (Article 19: logs kept under the deployer's control for a period appropriate to the purpose — in the Act's terms, at least six months). Under Regulation (EU) 2026/1744, those duties apply from **2 December 2027** for Annex III high-risk systems and **2 August 2028** for Annex I systems.

Stated exactly: **the Act requires logs and retention — it does not require tamper-evidence, and AgentTrace never claims it does.** What AgentTrace adds is that the logs an operator keeps can be *proven* — to a deployer, a customer, or a market-surveillance authority — to be the logs that were made. Retention itself is operated on the record: `agenttrace retention set/show` records the retention value as a signed policy event, folds it into the effective value, and compares it against the Article 19 six-month floor, warning (without blocking) when a value falls below the floor or below a value an anchor already covers. The assessor bundle's `RETENTION.md` derives from the same effective value.

## SOC 2

The evidence pack's control mapping also covers SOC 2 **CC7.2 / CC7.3** (system operations: detection of and response to anomalies and change) at control-domain granularity, with gaps declared per requirement. The questionnaire command answers CAIQ/SIG-style questions from the record's live verified state — labelled as style mappings, not the official instruments ([[Evidence-Packs]]).

## NIST comment deadlines — participation, not endorsement

AgentTrace's maintainer follows the NIST work that will govern agentic-system evidence, and states its status factually:

- **NIST SP 2400-101** (the SI Risk Management Framework initial public draft, released December 9, 2026): public comments are due **February 8, 2027**, to siframework@nist.gov. A comment pack is being prepared; nothing has been filed yet.
- **NIST IR 8605 / IR 8605A** (the COSIS series, released December 11, 2026): public comments are due **February 12, 2027**, to cosis@list.nist.gov. IR 8605A covers predictive systems; NIST has said it plans additional volumes in 2027 addressing generative and agentic systems — a plan, not a published overlay. No NIST agent-specific audit overlay exists today.

These are comment deadlines on public drafts. Meeting them, or commenting at all, implies no NIST endorsement of AgentTrace, and nothing on this page should be read as claiming one.

## What is deliberately not claimed

- No certification, conformity, or "compliant with" language for any framework — the pack and this wiki say *evidence for*, and the assessor decides.
- No claim that the EU AI Act requires tamper-evidence (it does not).
- No claim that a verified record proves the underlying actions happened or that capture was complete — verification covers what is in the record ([[Format-Specification]] §8).
- The AU-9 pack's customer-supplied items are not yet in evidence; they close during a pilot engagement, when a customer's own record, environment, and assessor are in scope.
