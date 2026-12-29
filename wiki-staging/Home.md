# AgentTrace Wiki

**Other tools help you watch an agent. AgentTrace helps you prove what an agent did — to someone who doesn't have to trust you.**

AgentTrace is a tamper-evident, hash-chained decision record for AI agent runs. Each event in a run — a tool call, a model dispatch, a computed decision, a cost — is written to a single append-only file, linked to the event before it with a SHA-256 hash. The record's head is periodically signed and anchored outside the store, and anchor digests are published to a witness log the operator does not control. Flip one byte anywhere in the record and verification fails at exactly that event; rewrite the whole record and re-sign it with a new key and the signer check refuses it. The person checking needs no account and no shared secret — verification is recomputation.

In one line: **AgentTrace sells proof an assessor can re-check alone.**

## Start here

- [[Getting-Started]] — install it, run the 60-second tour, record your first run, verify it.
- [[Command-Reference]] — every command and flag, checked against the code.
- [[Format-Specification]] — the record format itself: the chain, canonical JSON, anchors, witnesses, exit codes, and the errata that pin the ambiguous points.
- [[Verification]] — the four independent verifier implementations, the 40-vector conformance kit, and how agreement is enforced in CI on every push.
- [[Evidence-Packs]] — the assessor-ready pack: what it contains, the self-verifying HTML edition, the bundle, and the auditor signature block.
- [[Security-and-Keys]] — the signer model, key fingerprints, rotation and compromise procedure, signer-isolation grades, and crypto-shredded erasure.
- [[Compliance-Mapping]] — how the record maps to NIST SP 800-53 AU-2/AU-9, the EU AI Act's logging duties, and SOC 2 — as evidence, never as certification.
- [[FAQ]] — the detailed reference FAQ: every buyer, technical, assessor, and skeptic question the sources can answer, with the unanswered ones listed as such.

## See it live

- **Live demos** — six interactive demos on real records, including a verify-it-yourself page where you can tamper with an event and watch verification fail at that event: https://hsooligan95.github.io/demos/
- **The pilot** — a fixed-price, four-week pilot that delivers an AU-9 evidence pack for one production workflow: https://hsooligan95.github.io/pilot.html
- **Short FAQ** — the buyer-length version of the questions in [[FAQ]]: https://hsooligan95.github.io/demos/faq.html
- **Product home** — https://hsooligan95.github.io/

## The repository

- Source, spec, and conformance kit: https://github.com/hsooligan95/agent-trace
- The format spec in the repo: [`docs/FORMAT.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/FORMAT.md) (wiki rendering: [[Format-Specification]])
- The concepts primer, in plain language: [`docs/CONCEPTS.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/CONCEPTS.md)
- Security policy and vulnerability reporting: [`SECURITY.md`](https://github.com/hsooligan95/agent-trace/blob/main/SECURITY.md)

## What AgentTrace is not

AgentTrace records and proves; it does not gate execution. It has no pre-execution policy gate that decides tool calls before they run. Verification proves the events in the record are the events that were signed, unaltered and in order — it does not prove the underlying actions happened, that payload contents are true, or that capture was complete. Those limits are stated in the spec itself ([[Format-Specification]], §8) and throughout this wiki, because a proof tool that overstates what it proves is worth nothing.

## Contact

hsooligan@gmail.com — the same address the product site and the outreach use.
