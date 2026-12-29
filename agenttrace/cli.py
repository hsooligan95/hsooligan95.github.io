"""AgentTrace CLI: setup / integrate / demo / dashboard / ingest / verify / anchor /
witness / query / render / replay / diff / evidence / bundle / prove /
coverage / policy / approve / provenance / cost / erase /
replay-verdict / questionnaire / retention / redact-report /
export-otel / export-siem / attestation / access / verify-bundle. Run with
no command for a plain-language home screen.

Exit codes: 0 = success (for verify: chain intact); 1 = verification
failed (broken at the reported seq); 2 = usage or schema error --
including an unknown schema version, which fails loudly by design;
3 = verify only: chain intact but capture completeness INCOMPLETE
(ci/CAPTURE_COMPLETENESS_SPEC.md); 4 = verify and prove --check only:
intact, but signed by a key other than the required one.
"""

from __future__ import annotations

import argparse
import base64
import difflib
import hashlib
import sys
from pathlib import Path

from . import config as config_mod
from . import ingest as ingest_mod
from . import integrate as integrate_mod
from . import setup as setup_mod
from . import store as store_mod
from .query import query_events, summarize_event
from .render import render_timeline
from .replay import diff_traces, replay_steps, state_at
from .schema import SchemaError

INGESTORS = {
    "canary": ("agent-canary verdict JSON", ingest_mod.ingest_canary_verdict),
    "gate": ("agent-gate audit JSONL", ingest_mod.ingest_gate_audit),
    "blastradius": ("blast-radius audit JSONL", ingest_mod.ingest_blastradius_audit),
    "ledger": ("agent-ledger OTLP JSON", ingest_mod.ingest_ledger_otlp),
    "factoryfloor": ("factory-floor-agent trace JSONL", ingest_mod.ingest_factory_floor_trace),
    "chaos": ("agent-chaos report JSON", ingest_mod.ingest_chaos_report),
}


COMMANDS = ("setup", "integrate", "demo", "dashboard", "verify", "anchor",
            "witness", "ingest", "query", "render", "replay", "diff",
            "evidence", "bundle", "prove", "coverage", "policy",
            "approve", "provenance", "cost", "erase", "replay-verdict",
            "questionnaire", "retention", "redact-report", "export-otel",
            "export-siem", "attestation", "access",
            "verify-logsiegel-receipt", "verify-receipt", "verify-bundle")


class FriendlyParser(argparse.ArgumentParser):
    """argparse, but a typo'd command gets a did-you-mean instead of
    only a wall of usage text."""

    def error(self, message: str) -> None:
        if "invalid choice:" in message:
            bad = message.split("invalid choice:", 1)[1].strip()
            bad = bad.split(" ", 1)[0].strip("'\"")
            close = difflib.get_close_matches(bad, COMMANDS, n=1)
            if close:
                message += f"\nDid you mean `agenttrace {close[0]}`?"
        super().error(message)


def _add_require_key(p) -> None:
    p.add_argument("--require-key", "--require-key-id", action="append",
                   dest="require_key", metavar="KEY",
                   help="fail unless every anchor was signed by this key: "
                        "the operator's 16-character key id or full public "
                        "key, which you got from somewhere other than these "
                        "files. Repeat it to accept a rotated key (default: "
                        "$AGENTTRACE_REQUIRE_KEY)")


def print_home() -> int:
    """Bare `agenttrace`: the first thing a new user types. Plain
    language, next step first -- never an argparse error."""
    store = config_mod.default_store()
    print("AgentTrace — a tamper-evident record of what your agents did.")
    print()
    if store:
        print(f"Your record: {store}")
        print()
        print("  agenttrace verify     check the record is intact")
        print("  agenttrace dashboard  see it in your browser")
        print("  agenttrace anchor     sign the latest state")
        print("  agenttrace evidence   the assessor-ready evidence pack")
        print("  agenttrace demo       the 60-second tour")
    else:
        print("New here? Two commands, no experience needed:")
        print()
        print("  agenttrace setup   set everything up (a few plain")
        print("                     questions; Enter accepts each default)")
        print("  agenttrace demo    watch a 60-second tour first —")
        print("                     record, verify, tamper caught, sign")
    print()
    print("Everything else: agenttrace --help")
    return 0


def cmd_dashboard(args) -> int:
    from dashboard.server import main as dashboard_main
    argv = ["--host", args.host, "--port", str(args.port)]
    if args.store:
        argv += ["--store", args.store]
    if args.anchors:
        argv += ["--anchors", args.anchors]
    return dashboard_main(argv)


def cmd_setup(args) -> int:
    return setup_mod.run_setup(yes=args.yes, store=args.store,
                               anchors=args.anchors,
                               environment=args.environment)


def cmd_demo(args) -> int:
    return setup_mod.run_demo(interactive=args.interactive)


def cmd_integrate(args) -> int:
    return integrate_mod.run_integrate(
        yes=args.yes, home=args.home, project_dir=args.project,
        source=args.source, run_command=args.command)


def _record_access(store, action, artifact, report=None) -> None:
    """Best-effort evidence-access receipt: generating an assessor
    artifact appends a hash-chained receipt naming the artifact and
    the store head it was taken from. A receipt failure must never
    break the artifact itself, so every error is swallowed here.
    When the caller passes the evidence `report` it just computed,
    the receipt reuses its head/count instead of re-reading the
    store (cycle 6 scale finding)."""
    try:
        from . import accesslog as accesslog_mod
        head_count = None
        if report is not None and report.get("chain_ok") \
                and report.get("events"):
            head_count = (report["events"][-1]["hash"],
                          report["event_count"])
        accesslog_mod.record_access(store, action=action,
                                    artifact_path=artifact,
                                    store_head_count=head_count)
    except Exception:
        pass


def cmd_ingest(args) -> int:
    total = 0
    attempted = False
    if getattr(args, "mcp", None):
        attempted = True
        from .producers import mcp as mcp_mod
        events = mcp_mod.ingest_mcp_transcript(args.store, args.mcp)
        print(f"ingested {len(events)} events from MCP transcript "
              f"({args.mcp})")
        total += len(events)
    if getattr(args, "drop", None):
        attempted = True
        added, skipped = ingest_mod.ingest_drop_into_store(
            args.store, args.drop, trace_id=args.trace_id,
            source=args.source,
            attest_completeness=bool(
                getattr(args, "attest_completeness", False)))
        print(f"ingested {added} events from drop file ({args.drop})"
              + (f"; {skipped} already in store, skipped" if skipped
                 else ""))
        total += added
    for kind, path in vars(args).items():
        if kind in INGESTORS and path:
            attempted = True
            events = INGESTORS[kind][1](path)
            store_mod.append_events(args.store, events)
            print(f"ingested {len(events)} events from {INGESTORS[kind][0]} ({path})")
            total += len(events)
    if not attempted:
        print("nothing to ingest: pass at least one producer artifact", file=sys.stderr)
        return 2
    result = store_mod.verify(args.store)
    print(f"store now holds {result.count} verified events; chain ok={result.ok}")
    return 0 if result.ok else 1


def _completeness_lines(store) -> tuple[list[str], bool]:
    """Completeness report lines + whether the state is INCOMPLETE.

    Completeness is a separate dimension from integrity
    (ci/CAPTURE_COMPLETENESS_SPEC.md): a record can be intact but
    incomplete, and verify says so in those words. Any failure to
    assess (e.g. an unloadable record) yields no lines -- the chain
    verdict above already carries that failure.
    """
    try:
        from . import completeness as completeness_mod
        report = completeness_mod.completeness_for_store(store)
    except Exception:
        return [], False
    return (completeness_mod.render_lines(report),
            report["state"] == completeness_mod.INCOMPLETE)


# Errors an auditor's malformed input can legitimately produce.
# Every verification command turns these into a plain-language
# message and exit 2 — never a traceback. FileNotFoundError is
# deliberately absent: main() already reports it in plain language.
_INPUT_ERRORS = (ValueError, TypeError, KeyError, AttributeError,
                 RecursionError, IsADirectoryError, PermissionError)


def cmd_verify(args) -> int:
    try:
        return _cmd_verify_impl(args)
    except _INPUT_ERRORS as exc:
        print(f"cannot verify the record at {args.store}: {exc}",
              file=sys.stderr)
        return 2


def _cmd_verify_impl(args) -> int:
    result = store_mod.verify(args.store)
    comp_lines, comp_incomplete = _completeness_lines(args.store)
    if not result.ok:
        print(f"Chain BROKEN at seq {result.broken_seq}: {result.detail} "
              f"({result.count} events verified before the break)")
        for line in comp_lines:
            print(line)
        return 1
    print(f"Chain OK — {result.count} events, every hash verified.")
    for line in comp_lines:
        print(line)
    # Exit 3 (documented in the spec): chain intact but capture
    # INCOMPLETE -- distinct from integrity failure (1), and non-zero
    # so a declared gap never silently passes. NOT ATTESTED and
    # COMPLETE keep the historical exit 0.
    comp_code = 3 if comp_incomplete else 0
    if not args.anchors:
        if args.require_key:
            print("a signer is required but no anchor log was given: pass "
                  "--anchors", file=sys.stderr)
            return 2
        return comp_code
    # Strict mode (Red Team F1): the chain alone proves consistency,
    # not provenance -- check the signed head against the anchor log.
    # The HMAC key is optional now: Ed25519 anchors verify with the
    # public key in the record, no secret anywhere.
    from . import anchor as anchor_mod
    try:
        key = anchor_mod.key_from_env()
    except ValueError:
        key = None
    anchored = anchor_mod.verify_against_anchors(
        args.store, args.anchors, key, require_key=args.require_key)
    if anchored.ok:
        print(f"Anchor OK — {anchored.detail}")
        if anchored.signers:
            print("Signer "
                  + anchor_mod.signer_status(anchored, args.require_key))
        block = (anchored.last_good_anchor or {}).get("signer_isolation")
        if not block:
            # The matched anchor may predate grading while a LATER
            # anchor re-anchored the same head with it: surface the
            # grade from the latest anchor for this store's head.
            try:
                _, _, head = anchor_mod.store_head(args.store)
            except ValueError:
                head = None
            if head:
                for e in reversed(anchor_mod.load_anchor_entries(
                        args.anchors)):
                    if e.get("kind") == "anchor" and e.get("head") == head \
                            and e.get("signer_isolation"):
                        block = e["signer_isolation"]
                        break
        if block:
            from . import signer_isolation as si_mod
            print(si_mod.summary_line(block))
        # Witness cross-check: an explicit --witness wins; otherwise
        # the log found beside the anchors by convention is checked
        # when one exists. A witness log that fails is an integrity
        # failure (exit 1), like a failed anchor check.
        explicit_witness = getattr(args, "witness", None)
        if explicit_witness and not Path(explicit_witness).exists():
            print(f"witness log not found: {explicit_witness}",
                  file=sys.stderr)
            return 2
        witness_path = explicit_witness or _witness_default(args.anchors)
        if witness_path:
            from . import witness as witness_mod
            w_ok, w_detail = witness_mod.verify_witness(
                args.anchors, witness_path, key,
                require_key=args.require_key)
            if not w_ok:
                print(f"Witness FAILED — {w_detail}")
                return 1
            print(f"Witness OK — {w_detail}")
        return comp_code
    if anchored.state == "signer_mismatch":
        # Its own first word: the files are intact, the signer is wrong.
        print(f"Signer MISMATCH — {anchored.detail}")
        return 4
    if anchored.state == "needs_key":
        print(f"anchored verification unavailable: {anchored.detail}",
              file=sys.stderr)
        return 2
    print(f"Anchor FAILED — {anchored.detail}")
    return 1


def _witness_default(anchors):
    """Find the witness log that belongs to an anchor log, if one
    exists: where `agenttrace witness` writes by default, then
    `<anchors>.witness.jsonl`, then the sibling with 'anchors' swapped
    for 'witness' (swarm-anchors.jsonl → swarm-witness.jsonl)."""
    if not anchors:
        return None
    log = Path(anchors)
    candidates = [log.with_suffix(".witness.jsonl"),
                  Path(str(anchors) + ".witness.jsonl"),
                  log.with_name(log.name.replace("anchors", "witness"))]
    for cand in candidates:
        if cand != log and cand.exists():
            return str(cand)
    return None


def cmd_evidence(args) -> int:
    try:
        return _cmd_evidence_impl(args)
    except _INPUT_ERRORS as exc:
        print(f"cannot generate an evidence pack for "
              f"{args.store}: {exc}", file=sys.stderr)
        return 2


def _cmd_evidence_impl(args) -> int:
    from . import evidence as evidence_mod
    if not args.witness:
        args.witness = _witness_default(args.anchors)
    report = evidence_mod.gather(args.store, args.anchors, args.witness,
                                 require_key=args.require_key)
    if getattr(args, "format", "md") == "pdf":
        from . import pdf as pdf_mod
        data = pdf_mod.render_pdf(report)
        if args.out:
            Path(args.out).write_bytes(data)
            _record_access(args.store, "evidence", args.out, report=report)
            print(f"evidence pack (PDF) written to {args.out}")
        else:
            sys.stdout.buffer.write(data)
        ok = evidence_mod.verified(report)
        print(f"verdict: {'VERIFIED' if ok else 'NOT VERIFIED'} "
              f"({report['event_count']} events)", file=sys.stderr)
        return 0 if ok else 1
    if getattr(args, "format", "md") == "html":
        from . import anchor as anchor_mod
        from . import witness as witness_mod
        anchors_entries = (anchor_mod.load_anchor_entries(args.anchors)
                           if args.anchors else [])
        witness_records = (witness_mod.load_witness_entries(args.witness)
                           if args.witness else [])
        pack = evidence_mod.render_html(report, anchors_entries,
                                        witness_records)
    else:
        pack = evidence_mod.render_markdown(report)
    if args.out:
        Path(args.out).write_text(pack)
        _record_access(args.store, "evidence", args.out, report=report)
        print(f"evidence pack written to {args.out}")
    else:
        print(pack, end="")
    ok = evidence_mod.verified(report)
    print(f"verdict: {'VERIFIED' if ok else 'NOT VERIFIED'} "
          f"({report['event_count']} events)", file=sys.stderr)
    return 0 if ok else 1


def cmd_prove(args) -> int:
    try:
        return _cmd_prove_impl(args)
    except _INPUT_ERRORS as exc:
        print(f"cannot check this proof: {exc}", file=sys.stderr)
        return 2


def _cmd_prove_impl(args) -> int:
    import json as _json
    from . import anchor as anchor_mod
    from . import merkle as merkle_mod
    if args.check:
        doc = _json.loads(Path(args.check).read_text())
        event, proof, anchor_entry = doc["event"], doc["proof"], doc["anchor"]
        leaf = store_mod.event_hash(
            {k: v for k, v in event.items() if k != "hash"})
        if leaf != event.get("hash"):
            print("Proof INVALID — the event's own hash does not "
                  "recompute (the event was altered)")
            return 1
        if not merkle_mod.verify_proof(leaf, proof):
            print("Proof INVALID — the inclusion proof does not reach "
                  "the Merkle root")
            return 1
        if proof["root"] != anchor_entry.get("merkle_root"):
            print("Proof INVALID — the proof root is not the root in "
                  "the signed anchor")
            return 1
        payload = anchor_mod._signature_payload(anchor_entry)
        if anchor_entry.get("version") == 3 and anchor_entry.get("sig_alg") != "ed25519":
            raise ValueError("version 3 anchors require sig_alg ed25519")
        if anchor_entry.get("sig_alg") == "ed25519":
            if anchor_entry.get("key_id") != hashlib.sha256(base64.b64decode(
                    anchor_entry["public_key"])).hexdigest()[:16]:
                print("Proof INVALID — the anchor's key_id does not match "
                      "its public key (the key was substituted)")
                return 1
            ok = anchor_mod._verify_ed25519(anchor_entry["public_key"],
                                            anchor_entry["signature"],
                                            payload)
            who = f"Ed25519 signature (key {anchor_entry.get('key_id')})"
        else:
            key = _hmac_key_or_none(anchor_mod)
            if key is None and args.require_key:
                print("cannot authenticate the signer: the anchor is "
                      "HMAC-signed and no signing key is available here",
                      file=sys.stderr)
                return 2
            if key is None:
                print(f"Proof HOLDS cryptographically (event → Merkle "
                      f"root {proof['root'][:16]}…); the anchor is "
                      f"HMAC-signed and no signing key is available "
                      f"here, so its signature was not checked.")
                return 0
            ok = anchor_mod._sign(key, payload) == anchor_entry["signature"]
            who = "HMAC signature"
        if not ok:
            print("Proof INVALID — the anchor's own signature does not "
                  "verify")
            return 1
        if not anchor_mod.signer_allowed(anchor_entry, args.require_key):
            print(f"Signer MISMATCH — the proof is self-consistent but its "
                  f"anchor was signed by key {anchor_entry.get('key_id')}, "
                  f"not by the required key "
                  f"{', '.join(sorted(args.require_key))}")
            return 4
        print(f"Proof OK — event seq {event['seq']} is in the record "
              f"anchored at {anchor_entry['event_count']} events "
              f"({anchor_entry.get('anchored_at')}); {who} verified; "
              f"no other event was disclosed.")
        print("Signer " + anchor_mod.signer_status(
            anchor_mod.AnchorResult(True, signers=(anchor_entry["key_id"],)),
            args.require_key))
        return 0
    if not args.store or not args.seq:
        print("prove needs --store and --seq (or --check FILE)",
              file=sys.stderr)
        return 2
    if not args.anchors:
        print("prove needs an anchor log (--anchors or a saved one)",
              file=sys.stderr)
        return 2
    if args.require_key:
        pinned = anchor_mod.verify_anchor_log(
            args.anchors, _hmac_key_or_none(anchor_mod),
            require_key=args.require_key)
        if not pinned.ok:
            print(f"cannot prove from this anchor log: {pinned.detail}",
                  file=sys.stderr)
            return 1
    events = store_mod.load_events(args.store)
    by_seq = {e["seq"]: e for e in events}
    if args.seq not in by_seq:
        print(f"no event with seq {args.seq} in the store", file=sys.stderr)
        return 2
    hashes = [e["hash"] for e in sorted(events, key=lambda e: e["seq"])]
    chosen = None
    for entry in anchor_mod.load_anchor_entries(args.anchors):
        if entry.get("kind") != "anchor" or "merkle_root" not in entry:
            continue
        count = entry["event_count"]
        if count < args.seq or count > len(hashes):
            continue
        if merkle_mod.root(hashes[:count]) == entry["merkle_root"]:
            chosen = entry
            break
    if chosen is None:
        print("no anchor with a Merkle root covers that event and "
              "matches the current store — anchor first "
              "(`agenttrace anchor`), or the record changed since "
              "anchoring", file=sys.stderr)
        return 1
    proof = merkle_mod.prove(hashes[:chosen["event_count"]], args.seq - 1)
    doc = {"version": 1, "event": by_seq[args.seq], "proof": proof,
           "anchor": chosen}
    text = _json.dumps(doc, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n")
        print(f"proof for seq {args.seq} written to {args.out} "
              f"(anchor: {chosen['event_count']} events, "
              f"{chosen.get('anchored_at')})")
    else:
        print(text)
    return 0


def cmd_verify_logsiegel_receipt(args) -> int:
    import json as _json
    from . import logsiegel as logsiegel_mod
    try:
        verdict = logsiegel_mod.verify_logsiegel_receipt_file(
            args.file, args.trust)
    except (ValueError, OSError, TypeError, RecursionError) as exc:
        print(f"trust file error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(_json.dumps(verdict.to_dict(), indent=2))
    else:
        print(f"Logsiegel receipt: {verdict.verdict}"
              + (f" — failed check: {verdict.check}"
                 if verdict.check and verdict.verdict == logsiegel_mod.FAILED
                 else ""))
        for c in verdict.checks:
            print(f"  {'ok' if c['ok'] else 'FAIL'}  {c['check']}: "
                  f"{c['detail']}")
        if verdict.detail:
            print(f"  {verdict.detail}")
        if verdict.key_fingerprint:
            print(f"  pinned key: {verdict.key_fingerprint}")
    if verdict.verdict == logsiegel_mod.VERIFIED:
        return 0
    if verdict.verdict == logsiegel_mod.MALFORMED:
        return 2
    return 1


def cmd_coverage(args) -> int:
    from . import attest as attest_mod
    expected = attest_mod.load_expectations(args.expect)
    report = attest_mod.coverage_report(args.store, expected,
                                        args.window_hours)
    for src in report["expected"]:
        slot = report["present"].get(src)
        if slot and slot["events"]:
            print(f"  {src}: {slot['events']} events, last seen "
                  f"{slot['last_seen']}")
        else:
            print(f"  {src}: NO events in the window"
                  + (f" (last seen {slot['last_seen']})" if slot else
                     " (never seen)"))
    for src in report["unexpected_sources"]:
        print(f"  {src}: reporting but not on the expected list")
    if report["missing"]:
        print(f"missing: {', '.join(report['missing'])}")
    else:
        print("all expected sources reported in the window")
    if args.record:
        attest_mod.record_coverage(args.store, report)
        print("the coverage statement is now an event in the record "
              "(it will be signed at the next anchor)")
    return 1 if report["missing"] else 0


def cmd_policy(args) -> int:
    from . import attest as attest_mod
    if args.action == "snapshot":
        if not args.file:
            print("policy snapshot needs a FILE", file=sys.stderr)
            return 2
        ev = attest_mod.snapshot_policy(args.store, args.file,
                                        args.name or "")
        print(f"policy snapshot recorded: {ev['payload']['name']} "
              f"sha256 {ev['payload']['sha256'][:16]}... "
              f"({ev['payload']['bytes']} bytes) at seq {ev['seq']}")
        return 0
    if args.retention_days is None and args.legal_hold is None:
        print("policy set needs --retention-days and/or --legal-hold",
              file=sys.stderr)
        return 2
    legal = None if args.legal_hold is None else args.legal_hold == "on"
    ev = attest_mod.set_policy(args.store, args.retention_days, legal)
    print(f"policy change recorded at seq {ev['seq']}: "
          f"{ev['payload']}")
    return 0


def cmd_approve(args) -> int:
    from . import attest as attest_mod
    try:
        ev = attest_mod.record_approval(args.store, args.action_hash,
                                        args.approver, args.decision,
                                        args.note or "")
    except ValueError as e:
        print(f"cannot record approval: {e}", file=sys.stderr)
        return 2
    print(f"approval receipt recorded at seq {ev['seq']}: "
          f"{args.approver} {args.decision} action {args.action_hash[:16]}...")
    return 0


def cmd_bundle(args) -> int:
    from . import evidence as evidence_mod
    if not args.witness:
        args.witness = _witness_default(args.anchors)
    report = evidence_mod.build_bundle(args.store, args.anchors,
                                       args.witness, args.out,
                                       require_key=args.require_key)
    _record_access(args.store, "bundle", args.out)
    ok = evidence_mod.verified(report)
    print(f"bundle written to {args.out} "
          f"(verdict: {'VERIFIED' if ok else 'NOT VERIFIED'})")
    return 0 if ok else 1


def cmd_questionnaire(args) -> int:
    import json as _json
    from . import questionnaire as questionnaire_mod
    if not args.witness:
        args.witness = _witness_default(args.anchors)
    q = questionnaire_mod.build_questionnaire(args.store, args.anchors,
                                              args.witness,
                                              require_key=args.require_key)
    if getattr(args, "format", "md") == "json":
        text = _json.dumps(q, indent=2) + "\n"
    else:
        text = questionnaire_mod.render_markdown(q)
    if args.out:
        Path(args.out).write_text(text)
        _record_access(args.store, "questionnaire", args.out)
        print(f"questionnaire written to {args.out}")
    else:
        print(text, end="")
    s = q["summary"]
    print(f"questionnaire: {s['answered']} of {s['total']} questions "
          f"answered from the record, {s['not_evidenced']} NOT "
          f"EVIDENCED (chain {'OK' if q['chain_ok'] else 'BROKEN'})",
          file=sys.stderr)
    if q["signer_unmet"]:
        print("questionnaire: the required signer was not authenticated",
              file=sys.stderr)
        return 1
    return 0 if q["chain_ok"] else 1


def cmd_redact_report(args) -> int:
    from . import redact as redact_mod
    report = redact_mod.redaction_report(args.store)
    text = redact_mod.render_redaction_report(report)
    if args.out:
        Path(args.out).write_text(text)
        print(f"redaction verification report written to {args.out}")
    else:
        print(text, end="")
    print(f"redaction report: {report['verdict']} "
          f"({report['events_with_redaction']} redacted event(s), "
          f"{len(report['findings'])} finding(s), chain "
          f"{'OK' if report['chain_ok'] else 'BROKEN'})",
          file=sys.stderr)
    return 0 if report["verdict"] in ("VERIFIED",
                                      "NO REDACTIONS RECORDED") else 1


def cmd_export_otel(args) -> int:
    import json as _json
    from . import otel as otel_mod
    if args.out:
        summary = otel_mod.write_otel(args.store, args.out,
                                      anchors=args.anchors)
        print(f"OTLP export written to {args.out}")
    else:
        doc = otel_mod.export_otel(args.store, anchors=args.anchors)
        print(_json.dumps(doc, indent=2, sort_keys=True))
        spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
        summary = {"traces": len({s["traceId"] for s in spans}),
                   "spans": len(spans),
                   "verified": store_mod.verify(args.store).ok}
    print(f"otel export: {summary['spans']} spans across "
          f"{summary['traces']} trace(s), record "
          f"{'VERIFIED' if summary['verified'] else 'NOT VERIFIED'}",
          file=sys.stderr)
    return 0 if summary["verified"] else 1


def cmd_export_siem(args) -> int:
    from . import siem as siem_mod
    try:
        summary = siem_mod.export_siem(args.store, args.anchors,
                                       args.format, out=args.out,
                                       webhook=args.webhook,
                                       require_key=args.require_key)
    except RuntimeError as exc:
        print(f"siem export failed: {exc}", file=sys.stderr)
        return 2
    if args.out:
        print(f"SIEM export ({args.format}) written to {args.out}")
    else:
        for line in summary.get("lines", []):
            print(line)
    v = summary["verdicts"]
    print(f"siem export: {summary['exported']} anchor event(s), "
          f"{v.get('OK', 0)} OK, {v.get('FAILED', 0)} FAILED",
          file=sys.stderr)
    return 0 if not v.get("FAILED") else 1


def cmd_attestation(args) -> int:
    import json as _json
    from . import intoto as intoto_mod
    try:
        summary = intoto_mod.export_attestation(
            args.store, args.out, dsse=args.dsse, anchors=args.anchors)
    except ValueError as exc:
        print(f"attestation export failed: {exc}", file=sys.stderr)
        return 2
    if args.out:
        print(f"attestation written to {args.out}")
    else:
        print(_json.dumps(summary["document"], indent=2,
                          sort_keys=True))
    print(f"attestation: chain "
          f"{'OK' if summary['chain_ok'] else 'BROKEN'} "
          f"({summary['event_count']} events, head "
          f"{summary['head'][:16]}…, "
          f"{'DSSE-signed, key ' + str(summary['key_id']) if summary['signed'] else 'unsigned statement'})",
          file=sys.stderr)
    return 0 if summary["chain_ok"] else 1


def cmd_verify_receipt(args) -> int:
    from . import receipts as receipts_mod
    try:
        report = receipts_mod.verify_file(args.file, args.trust)
    except _INPUT_ERRORS as exc:
        print(f"cannot verify receipt file {args.file}: {exc}",
              file=sys.stderr)
        return 2
    for r in report.results:
        status = "OK" if r.ok else "FAILED"
        check = f" [{r.failed_check}]" if r.failed_check else ""
        print(f"receipt {r.index}: {status}{check} ({r.shape}) "
              f"{r.detail}")
    if report.verdict == "MALFORMED":
        print(f"verdict: MALFORMED — {report.detail}")
        return 2
    print(f"verdict: {report.verdict} — {report.detail}")
    return 0 if report.verdict == "VERIFIED" else 1


def cmd_verify_bundle(args) -> int:
    from . import tkb as tkb_mod
    if not args.trust:
        print("verify-bundle needs a pinned trust config (--trust "
              "FILE): keys inside the bundle are never self-trusted",
              file=sys.stderr)
        return 2
    try:
        verdict = tkb_mod.verify_bundle(args.file, args.trust)
    except (ValueError, OSError, TypeError, KeyError, AttributeError,
            RecursionError) as exc:
        print(f"cannot verify bundle: {exc}", file=sys.stderr)
        return 2
    for name, ok, detail in verdict.checks:
        print(f"  {name}: {'pass' if ok else 'FAIL'} — {detail}")
    for note in verdict.unchecked:
        print(f"  not verified: {note}")
    print(f"Bundle {verdict.headline()}"
          + (f" — {verdict.detail}" if verdict.detail
             and verdict.verdict != "TAMPERED" else "")
          + (f" ({verdict.records} record(s), tree size "
             f"{verdict.tree_size})" if verdict.ok else ""))
    if verdict.ok and verdict.isolation == "same-user":
        print("NOT PROOF AGAINST THE AGENT: signer isolation is "
              "same-user — in this setup the agent could reach the "
              "signing key (the bundle's own recorded grade).")
    if args.record:
        if not args.store:
            print("recording the verdict needs a store (--store or "
                  "a saved one)", file=sys.stderr)
            return 2
        ev = tkb_mod.record_bundle_verdict(
            args.store, verdict, Path(args.file).name)
        print(f"verdict recorded in the record at seq {ev['seq']} "
              f"(signed at the next anchor)")
    return {"VERIFIED": 0, "TAMPERED": 1, "FAILED": 1,
            "UNSUPPORTED": 3}[verdict.verdict]


def cmd_conformance(args) -> int:
    from . import conformance as conformance_mod
    if getattr(args, "interop", False):
        kit = Path(args.kit)
        interop_dir = kit / "interop" if (kit / "interop").is_dir() \
            else kit
        try:
            result = conformance_mod.run_interop_kit(interop_dir)
        except (OSError, ValueError, KeyError) as exc:
            print(f"cannot run interop conformance kit at "
                  f"{interop_dir}: {exc}", file=sys.stderr)
            return 2
        for r in result.results:
            print(f"{'PASS' if r.ok else 'FAIL'} {r.id} — {r.detail}")
        print(f"conformance --interop: {result.passed}/"
              f"{len(result.results)} vectors pass")
        return 0 if result.ok else 1
    try:
        result = conformance_mod.run_kit(args.kit)
    except (OSError, ValueError, KeyError) as exc:
        print(f"cannot run conformance kit at {args.kit}: {exc}",
              file=sys.stderr)
        return 2
    for r in result.results:
        print(f"{'PASS' if r.ok else 'FAIL'} {r.id} — {r.detail}")
    print(f"conformance: {result.passed}/{len(result.results)} "
          "vectors pass")
    if (Path(args.kit) / "interop" / "vectors.json").is_file():
        print("note: an interop conformance kit (verify-bundle / "
              "verify-receipt vectors over other producers' "
              "artifacts) lives in the kit's interop/ directory — "
              "run it with: conformance --interop")
    return 0 if result.ok else 1


def cmd_access(args) -> int:
    from . import accesslog as accesslog_mod
    entries = accesslog_mod.read_access_log(args.store)
    for e in entries:
        print(f"seq {e['seq']}  {e['ts']}  {e['actor']}  "
              f"{e['action']}  {e['artifact'] or '-'}  "
              f"store head {str(e['store_head'])[:16]}…")
    ok, detail = accesslog_mod.verify_access_log(args.store)
    print(f"access log: {detail}", file=sys.stderr)
    return 0 if ok else 1


def cmd_retention(args) -> int:
    from . import retention as retention_mod
    if args.action == "show":
        r = retention_mod.get_retention(args.store, args.anchors)
        if not r["configured"]:
            print("retention: not configured in this record — no "
                  "policy event sets retention_days (the evidence "
                  "pack states the declared default; set one with "
                  "`agenttrace retention set --days N`)")
            if r.get("legal_hold"):
                print(f"legal hold: ON (policy event at seq "
                      f"{r['legal_hold_seq']})")
            return 0
        print(f"retention: {r['retention_days']} days "
              f"(policy event at seq {r['source_seq']}"
              f"{', covered by an anchor' if r['anchored'] else ''})")
        print(f"legal hold: {'ON' if r['legal_hold'] else 'off'}")
        if r["retention_days"] < retention_mod.EU_FLOOR_DAYS:
            print(f"note: below the EU AI Act Art. 19 floor of "
                  f"~6 months ({retention_mod.EU_FLOOR_DAYS} days) "
                  f"for high-risk-system logs")
        else:
            print(f"note: at or above the EU AI Act Art. 19 floor "
                  f"of ~6 months ({retention_mod.EU_FLOOR_DAYS} days)")
        return 0
    # set
    if args.days is None:
        print("retention set needs --days N", file=sys.stderr)
        return 2
    try:
        result = retention_mod.set_retention(args.store, args.days,
                                             args.anchors)
    except ValueError as exc:
        print(f"cannot set retention: {exc}", file=sys.stderr)
        return 2
    for warning in result["warnings"]:
        print(f"WARNING: {warning}", file=sys.stderr)
    ev = result["event"]
    print(f"retention recorded at seq {ev['seq']}: "
          f"{args.days} days (signed at the next anchor)")
    return 0


def _hmac_key_or_none(anchor_mod):
    try:
        return anchor_mod.key_from_env()
    except ValueError:
        return None


def cmd_anchor(args) -> int:
    from . import anchor as anchor_mod
    try:
        alg = args.alg
        ed_key = None
        if alg in ("auto", "ed25519"):
            ed_key = anchor_mod.load_ed25519_key(config_mod.ed25519_key_path())
            if ed_key is None and alg == "ed25519":
                print("cannot anchor: no Ed25519 key found — run "
                      "`agenttrace setup` to create one", file=sys.stderr)
                return 2
            alg = "ed25519" if ed_key is not None else "hmac"
        key = _hmac_key_or_none(anchor_mod)
        if alg == "hmac" and key is None:
            print("cannot anchor: no signing key — run `agenttrace setup` "
                  "or set AGENTTRACE_SIGNING_KEY", file=sys.stderr)
            return 2
        key_path = None
        if alg == "ed25519" and config_mod.ed25519_key_path().exists():
            key_path = config_mod.ed25519_key_path()
        entry = anchor_mod.anchor_store(
            args.store, args.anchors, key, environment=args.environment or "",
            alg=alg, ed25519_key=ed_key, tsa_url=args.tsa,
            grade_signer_isolation=bool(getattr(args, "signer_isolation",
                                                False)),
            key_path=key_path)
    except ValueError as exc:
        print(f"cannot anchor: {exc}", file=sys.stderr)
        return 2
    print(f"anchored {entry['event_count']} events, head {entry['head'][:16]}... "
          f"signature {entry['signature'][:16]}... ({alg}) -> {args.anchors}")
    if entry.get("signer_isolation"):
        from . import signer_isolation as si_mod
        print(si_mod.summary_line(entry["signer_isolation"]))
    if args.tsa:
        tsa = entry.get("tsa", {})
        if "token" in tsa:
            print(f"timestamped by {tsa['url']} at {tsa['time']} (RFC 3161)")
        else:
            print(f"timestamp unavailable: {tsa.get('error', 'unknown')} "
                  f"(the anchor itself is unaffected)")
    return 0


def cmd_witness(args) -> int:
    from . import anchor as anchor_mod
    from . import witness as witness_mod
    out = args.out or str(Path(args.anchors).with_suffix(".witness.jsonl"))
    key = _hmac_key_or_none(anchor_mod)
    try:
        if args.verify:
            ok, detail = witness_mod.verify_witness(
                args.anchors, out, key, require_key=args.require_key)
            print(f"Witness {'OK' if ok else 'FAILED'} — {detail}")
            return 0 if ok else 1
        if args.require_key:
            pinned = anchor_mod.verify_anchor_log(
                args.anchors, key, require_key=args.require_key)
            if not pinned.ok:
                print(f"Witness FAILED — anchor log: {pinned.detail}")
                return 1
        if getattr(args, "check_rekor", False):
            from . import rekor as rekor_mod
            records = [r for r in witness_mod.load_witness_entries(out)
                       if r.get("kind") == "rekor"]
            if not records:
                print("no Rekor records in the witness log — publish "
                      "one with `agenttrace witness --rekor`",
                      file=sys.stderr)
                return 2
            all_ok = True
            for record in records:
                detailed = rekor_mod.verify_rekor_record_detailed(
                    record, args.anchors,
                    base_url=args.rekor_url or rekor_mod.DEFAULT_URL)
                ok, detail = detailed["ok"], detailed["detail"]
                print(f"Rekor {'OK' if ok else 'FAILED'} — "
                      f"{record['event_count']} events, "
                      f"uuid {record['rekor_uuid'][:16]}...: {detail}")
                if detailed.get("checkpoint_ok"):
                    print(f"  checkpoint: {detailed['checkpoint_detail']}")
                elif detailed.get("checkpoint_detail"):
                    print(f"  checkpoint: NOT VERIFIED — "
                          f"{detailed['checkpoint_detail']}")
                all_ok = all_ok and ok
            return 0 if all_ok else 1
        if getattr(args, "rekor", False):
            from . import rekor as rekor_mod
            url = args.rekor_url or rekor_mod.DEFAULT_URL
            print(f"publishing the latest anchor's payload (head hash, "
                  f"event count, public key) to the PUBLIC transparency "
                  f"log at {url} — once accepted it is public "
                  f"permanently; that permanence is the point.")
            record = rekor_mod.publish_anchor(args.anchors, out, key,
                                              base_url=url)
            print(f"anchor for {record['event_count']} events is in "
                  f"the public log: index {record['log_index']}, "
                  f"uuid {record['rekor_uuid']}")
            print(f"recorded in the witness log -> {out}")
            return 0
        record = witness_mod.witness_latest(args.anchors, out, key)
    except ValueError as exc:
        print(f"cannot witness: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # RekorError and transport failures
        print(f"cannot witness: {exc}", file=sys.stderr)
        return 2
    print(f"witnessed anchor for {record['event_count']} events "
          f"(digest {record['anchor_digest'][:16]}...) -> {out}")
    print("publish that witness file somewhere public (a public repo, a "
          "web page) — that is what makes the history un-rewritable.")
    return 0


def cmd_provenance(args) -> int:
    import json as _json
    from . import provenance as provenance_mod
    events = store_mod.load_events(args.store)
    graph = provenance_mod.build_graph(events, trace_id=args.trace_id)
    if args.format == "dot":
        text = provenance_mod.render_dot(graph)
    else:
        text = _json.dumps(graph, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text)
        print(f"provenance graph written to {args.out}: "
              f"{len(graph['nodes'])} events, {len(graph['edges'])} "
              f"links, {len(graph['decisions'])} decision(s)")
    else:
        print(text, end="")
    return 0


def cmd_cost(args) -> int:
    from . import costing as costing_mod
    try:
        return _cmd_cost_impl(args, costing_mod)
    except costing_mod.CostRecordError as exc:
        print(f"cannot total costs: {exc}", file=sys.stderr)
        return 1


def _cmd_cost_impl(args, costing_mod) -> int:
    if args.action == "record":
        if not args.customer or args.amount is None:
            print("cost record needs --customer and --amount",
                  file=sys.stderr)
            return 2
        try:
            ev = costing_mod.record_cost(
                args.store, customer=args.customer,
                amount_usd=args.amount, decision_seq=args.decision_seq,
                model=args.model, input_tokens=args.input_tokens,
                output_tokens=args.output_tokens, note=args.note or "")
        except ValueError as exc:
            print(f"cannot record cost: {exc}", file=sys.stderr)
            return 2
        print(f"cost recorded at seq {ev['seq']}: {args.customer} "
              f"${ev['payload']['amount_usd']}"
              + (f" for decision #{args.decision_seq}"
                 if args.decision_seq is not None else ""))
        return 0
    events = store_mod.load_events(args.store) \
        if Path(args.store).exists() else []
    if args.action == "totals":
        totals = costing_mod.customer_totals(events)
        if args.customer:
            totals = {k: v for k, v in totals.items()
                      if k == args.customer}
        if not totals:
            print("no cost records in this store")
            return 0
        for customer, row in sorted(totals.items()):
            print(f"  {customer}: ${row['total_usd']} across "
                  f"{row['events']} cost event(s)")
        return 0
    if args.action == "seal":
        ev = costing_mod.seal_totals(args.store)
        p = ev["payload"]
        print(f"sealed at seq {ev['seq']}: {p['cost_events']} cost "
              f"event(s) through seq {p['sealed_through_seq']}, "
              f"totals {p['totals']}")
        return 0
    ok, detail = costing_mod.verify_seal(events)
    print(f"Cost seal {'OK' if ok else 'FAILED'} — {detail}")
    return 0 if ok else 1


def cmd_erase(args) -> int:
    from . import erasure as erasure_mod
    if args.action == "report":
        if not args.store:
            print("erase report needs a store (--store or a saved "
                  "one)", file=sys.stderr)
            return 2
        report = erasure_mod.erasure_report(args.store, args.keyring)
        text = erasure_mod.render_erasure_report(report)
        if args.out:
            Path(args.out).write_text(text)
            print(f"erasure verification report written to {args.out}")
        else:
            print(text, end="")
        print(f"erasure report: {report['verdict']} "
              f"({report['receipt_count']} receipt(s), chain "
              f"{'OK' if report['chain_ok'] else 'BROKEN'})",
              file=sys.stderr)
        return 0 if report["verdict"] in ("VERIFIED",
                                          "NO ERASURES RECORDED") else 1
    if not args.keyring or not args.subject:
        print(f"erase {args.action} needs --keyring and --subject",
              file=sys.stderr)
        return 2
    if args.action == "keygen":
        try:
            fp = erasure_mod.add_subject_key(args.keyring, args.subject)
        except ValueError as exc:
            print(f"cannot create key: {exc}", file=sys.stderr)
            return 2
        print(f"subject key created in {args.keyring} "
              f"(fingerprint {fp})")
        print("keep the keyring OUTSIDE the record and back it up "
              "separately — but know that a keyring backup defeats a "
              "later erasure: when a subject is shredded, its key "
              "must be destroyed in the backups too.")
        return 0
    if not args.confirm:
        print("shredding is irreversible: the subject's key is "
              "destroyed and the encrypted payloads become "
              "unrecoverable. Re-run with --confirm to proceed.",
              file=sys.stderr)
        return 2
    if not args.store:
        print("erase shred needs a store (--store or a saved one)",
              file=sys.stderr)
        return 2
    try:
        receipt = erasure_mod.erase_subject(args.store, args.keyring,
                                            args.subject)
    except (ValueError, erasure_mod.KeyUnavailable) as exc:
        print(f"cannot shred: {exc}", file=sys.stderr)
        return 2
    p = receipt["payload"]
    print(f"erasure receipt recorded at seq {receipt['seq']}: "
          f"{p['events_shredded']} encrypted event(s) shredded "
          f"(key fingerprint {p['key_fingerprint']}); the chain "
          f"still verifies and the receipt is signed at the next "
          f"anchor. Plaintext events and event metadata are not "
          f"affected — see docs/CONCEPTS.md.")
    return 0


def cmd_replay_verdict(args) -> int:
    from . import verdict as verdict_mod
    events = store_mod.load_events(args.store)
    verdict = verdict_mod.verdict_for_trace(events, args.trace_id)
    for d in verdict["decisions"]:
        print(f"  #{d['seq']} {d['decision_point']}: {d['status']} — "
              f"{d['detail']}")
    print(f"replay verdict for {args.trace_id}: {verdict['verdict']} "
          f"({verdict['counts']['verified']} verified, "
          f"{verdict['counts']['diverged']} diverged, "
          f"{verdict['counts']['unverifiable']} unverifiable)")
    code = {"VERIFIED": 0, "DIVERGED": 1}.get(verdict["verdict"], 2)
    payload = dict(verdict)
    if args.against:
        events_b = store_mod.load_events(args.store_b) \
            if args.store_b else events
        comparison = verdict_mod.compare_runs(events, args.trace_id,
                                              events_b, args.against)
        print(f"against {args.against}: {comparison['verdict']}")
        for div in comparison["divergences"]:
            print(f"  DIVERGENCE [{div['kind']}] {div['detail']}")
        payload["comparison"] = comparison
        if comparison["verdict"] == "DIVERGED":
            code = 1
        elif code == 2 and comparison["verdict"] == "MATCH":
            code = 0
    if args.record:
        ev = verdict_mod.record_verdict(args.store, payload)
        print(f"verdict recorded in the record at seq {ev['seq']} "
              f"(signed at the next anchor)")
    return code


def cmd_query(args) -> int:
    events = store_mod.load_events(args.store)
    matched = query_events(events, trace_id=args.trace_id, agent=args.agent,
                           source=args.source, type=args.type, kind=args.kind)
    for e in matched:
        print(f"#{e['seq']:>3} {e['ts']} {e['source']:<12} {e['type']:<18} "
              f"agent={e['agent']} {summarize_event(e)}")
    print(f"-- {len(matched)} of {len(events)} events matched")
    return 0


def cmd_render(args) -> int:
    events = store_mod.load_events(args.store)
    if args.trace_id:
        events = query_events(events, trace_id=args.trace_id)
    result = store_mod.verify(args.store)
    page = render_timeline(events, verify_result=result)
    if args.out:
        Path(args.out).write_text(page, encoding="utf-8")
        print(f"rendered {len(events)} events -> {args.out}")
    else:
        print(page)
    return 0


def _print_state(state: dict) -> None:
    print(f"state @ seq {state['last_seq']} ({state['events']} events, "
          f"last {state['last_ts']})")
    for f in state["fleet"]:
        if f["events"]:
            print(f"  {f['source']:<20} {f['status']:<8} "
                  f"events={f['events']} last={f['last_type']}")
    for d in state["decisions"]:
        print(f"  DECISION #{d['seq']} {d['decision_point']}: {d['choice']}")
    cost = state["cost"]
    print(f"  cost so far: ${cost['total_usd']:.5f} "
          f"({cost['spans']} spans, {cost['billable_steps']} billable steps)")


def cmd_replay(args) -> int:
    events = store_mod.load_events(args.store)
    if args.step:
        for event, state in replay_steps(events, args.trace_id):
            print(f"#{event['seq']:>3} {event['source']:<12} "
                  f"{event['type']:<18} {summarize_event(event)}")
            if args.upto_seq is not None and event["seq"] >= args.upto_seq:
                break
        print("--")
    state = state_at(events, args.trace_id, upto_seq=args.upto_seq)
    if not state["events"]:
        print(f"no events for trace {args.trace_id}", file=sys.stderr)
        return 2
    _print_state(state)
    return 0


def cmd_diff(args) -> int:
    events_a = store_mod.load_events(args.store)
    events_b = store_mod.load_events(args.store_b) if args.store_b else events_a
    if not query_events(events_a, trace_id=args.trace_a):
        print(f"no events for trace {args.trace_a} in {args.store}",
              file=sys.stderr)
        return 2
    if not query_events(events_b, trace_id=args.trace_b):
        print(f"no events for trace {args.trace_b} in "
              f"{args.store_b or args.store}", file=sys.stderr)
        return 2
    result = diff_traces(events_a, args.trace_a, events_b, args.trace_b)
    print(f"{result['trace_a']}: {result['events_a']} events · "
          f"{result['trace_b']}: {result['events_b']} events")
    if result["equal"]:
        print("traces are behaviorally identical "
              "(event classes, order, decisions, cost)")
        return 0
    for d in result["divergences"]:
        print(f"DIVERGENCE [{d['kind']}] {d['detail']}")
    print(f"-- {len(result['divergences'])} divergence(s)")
    return 1


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        return print_home()
    parser = FriendlyParser(prog="agenttrace", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("ingest", help="ingest producer artifacts into a store")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--canary", help="agent-canary verdict JSON")
    p.add_argument("--gate", help="agent-gate audit JSONL")
    p.add_argument("--blastradius", help="blast-radius audit JSONL")
    p.add_argument("--ledger", help="agent-ledger OTLP JSON export")
    p.add_argument("--factoryfloor", help="factory-floor-agent trace JSONL")
    p.add_argument("--chaos", help="agent-chaos report JSON")
    p.add_argument("--mcp", help="MCP (Model Context Protocol) session "
                                 "transcript: JSON-RPC messages, one per "
                                 "line or a JSON array; tools/call pairs "
                                 "become signed-record events")
    p.add_argument("--drop", help="generic drop JSONL from any project "
                                  "(see INTEGRATION.md)")
    p.add_argument("--trace-id", help="fallback trace ID for loose drop lines")
    p.add_argument("--source", help="fallback source for loose drop lines")
    p.add_argument("--attest-completeness", action="store_true",
                   help="drop ingest only: wrap the newly ingested "
                        "batch in a capture-completeness session "
                        "attestation (started/finished events whose "
                        "declared count verification re-derives; "
                        "see ci/CAPTURE_COMPLETENESS_SPEC.md)")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("verify", help="verify a store's hash chain")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors",
                   help="anchor log to also check the signed chain head "
                        "against (strict mode; Ed25519 anchors need no "
                        "secret, HMAC anchors use the saved/env signing "
                        "key). Add --require-key to also check who signed")
    p.add_argument("--witness",
                   help="witness log to cross-check against the anchor "
                        "log (default: the witness log found beside the "
                        "anchors, when one exists)")
    _add_require_key(p)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("anchor", help="sign the store's chain head and "
                                      "append it to the anchor log")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors",
                   help="anchor log file (created if absent; default: "
                        "the path saved by `agenttrace setup`)")
    p.add_argument("--environment",
                   help="where this anchor was taken (ci / local / ...)")
    p.add_argument("--alg", choices=("auto", "hmac", "ed25519"),
                   default="auto",
                   help="signature algorithm (auto: Ed25519 when its key "
                        "exists — anyone can verify those; else HMAC)")
    p.add_argument("--tsa", nargs="?", const="https://freetsa.org/tsr",
                   default=None, metavar="URL",
                   help="also get an RFC 3161 trusted timestamp for the "
                        "signature from this TSA (default when flagged: "
                        "FreeTSA) — proves the signature existed at that "
                        "time, independent of anyone's clock")
    p.add_argument("--signer-isolation", action="store_true",
                   help="measure the signing environment (key class, "
                        "key file permissions/owner, key reachability "
                        "from the producing environment) and record the "
                        "measurements plus a derived grade in the anchor, "
                        "inside the signature (see "
                        "ci/SIGNER_ISOLATION_SPEC.md)")
    p.set_defaults(func=cmd_anchor)

    p = sub.add_parser("witness", help="record the latest anchor's digest "
                                       "in the witness log you publish (or check it)")
    p.add_argument("--anchors",
                   help="anchor log (default: the path saved by setup)")
    p.add_argument("--out", help="witness log (default: <anchors>.witness.jsonl)")
    p.add_argument("--verify", action="store_true",
                   help="check the witness log against the anchor log "
                        "instead of appending")
    p.add_argument("--rekor", action="store_true",
                   help="publish the latest anchor to a public Rekor "
                        "transparency log instead (Ed25519 anchors "
                        "only) — a witness the operator does not "
                        "control; the entry becomes public permanently")
    p.add_argument("--rekor-url",
                   help="Rekor instance base URL (default: the public "
                        "Sigstore log, https://rekor.sigstore.dev)")
    p.add_argument("--check-rekor", action="store_true",
                   help="verify every Rekor record in the witness log "
                        "against the live public log (inclusion proof "
                        "included)")
    _add_require_key(p)
    p.set_defaults(func=cmd_witness)

    p = sub.add_parser("provenance", help="export the decision-"
                                          "provenance graph: tool "
                                          "output -> decision -> "
                                          "action, with the policy in "
                                          "force linked in")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--trace-id", help="limit the graph to one trace "
                                      "(default: the whole store)")
    p.add_argument("--format", choices=("json", "dot"), default="json",
                   help="json: nodes/edges/decisions data. dot: "
                        "Graphviz rendering (window-inference edges "
                        "dashed)")
    p.add_argument("--out", help="write the export here (default: stdout)")
    p.set_defaults(func=cmd_provenance)

    p = sub.add_parser("cost", help="first-class cost records with "
                                    "per-customer sealed totals for "
                                    "chargeback")
    p.add_argument("action", choices=("record", "totals", "seal",
                                      "verify"))
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--customer", help="customer the cost belongs to "
                                      "(record / totals filter)")
    p.add_argument("--amount", help="amount in USD as a decimal "
                                    "string, e.g. 1.25 (record)")
    p.add_argument("--decision-seq", type=int,
                   help="seq of the decision record this spend "
                        "belongs to (record)")
    p.add_argument("--model", help="model that incurred the cost "
                                  "(record)")
    p.add_argument("--input-tokens", type=int)
    p.add_argument("--output-tokens", type=int)
    p.add_argument("--note")
    p.set_defaults(func=cmd_cost)

    p = sub.add_parser("erase", help="crypto-shredded erasure: "
                                     "per-subject encryption keys, "
                                     "destroyed on erasure (GDPR) "
                                     "while the chain stays verifiable; "
                                     "`report` re-verifies past erasures")
    p.add_argument("action", choices=("keygen", "shred", "report"))
    p.add_argument("--store", help="store JSONL (shred/report; default: the path saved by `agenttrace setup`)")
    p.add_argument("--keyring",
                   help="the operator-held keyring file (outside the "
                        "record, mode 600; required for keygen/shred, "
                        "optional for report — without it the report "
                        "cannot confirm the destroyed key is absent)")
    p.add_argument("--subject",
                   help="the subject identifier (only its one-way "
                        "reference ever enters the record; keygen/shred)")
    p.add_argument("--confirm", action="store_true",
                   help="required for shred: destruction is "
                        "irreversible")
    p.add_argument("--out", help="report: write the verification "
                                 "report here (default: stdout)")
    p.set_defaults(func=cmd_erase)

    p = sub.add_parser("replay-verdict", help="re-derive every "
                                              "decision in a trace "
                                              "from its recorded "
                                              "inputs and report "
                                              "divergence")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--trace-id", required=True)
    p.add_argument("--against",
                   help="a second trace to compare this run against "
                        "(same decisions, same cost, same event "
                        "classes -> MATCH)")
    p.add_argument("--store-b", help="second store file for --against "
                                     "(default: same store)")
    p.add_argument("--record", action="store_true",
                   help="append the verdict to the record as an "
                        "attestation event")
    p.set_defaults(func=cmd_replay_verdict)

    p = sub.add_parser("evidence", help="generate the assessor-ready "
                                        "evidence pack from a verified "
                                        "record (Markdown)")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors", help="anchor log to verify against "
                                     "(default: the path saved by setup)")
    p.add_argument("--witness", help="witness log to cross-check "
                                     "(default: found beside the anchors)")
    p.add_argument("--format", choices=("md", "html", "pdf"),
                   default="md",
                   help="md: the assessor document. html: one "
                        "self-contained file that re-verifies the "
                        "record in the reader's own browser. pdf: a "
                        "printable pack ending in an auditor signature "
                        "block (write it with --out)")
    p.add_argument("--out", help="write the pack here (default: stdout)")
    _add_require_key(p)
    p.set_defaults(func=cmd_evidence)

    p = sub.add_parser("bundle", help="zip the record + evidence pack + "
                                      "verification instructions into one "
                                      "file an assessor can keep")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors", help="anchor log (default: the path saved by setup)")
    p.add_argument("--witness", help="witness log (default: found beside the anchors)")
    p.add_argument("--out", required=True, help="bundle .zip to write")
    _add_require_key(p)
    p.set_defaults(func=cmd_bundle)

    p = sub.add_parser("questionnaire", help="answer a CAIQ/SIG-style "
                                            "security questionnaire FROM "
                                            "the record: every answer is "
                                            "derived from the record's "
                                            "live verified state, or "
                                            "marked NOT EVIDENCED")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors", help="anchor log to verify against "
                                     "(default: the path saved by setup)")
    p.add_argument("--witness", help="witness log to cross-check "
                                     "(default: found beside the anchors)")
    p.add_argument("--format", choices=("md", "json"), default="md",
                   help="md: the assessor document. json: the "
                        "machine-readable mapping")
    p.add_argument("--out", help="write the questionnaire here (default: stdout)")
    _add_require_key(p)
    p.set_defaults(func=cmd_questionnaire)

    p = sub.add_parser("retention", help="show or set the record's "
                                         "retention policy (recorded as "
                                         "a signed-at-next-anchor policy "
                                         "event; warns below the EU AI "
                                         "Act Art. 19 floor and when "
                                         "shrinking an anchored value)")
    p.add_argument("action", choices=("show", "set"))
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors", help="anchor log (default: the path saved by setup)")
    p.add_argument("--days", type=int, help="retention period in days (set)")
    p.set_defaults(func=cmd_retention)

    p = sub.add_parser("redact-report", help="re-verify the record's "
                                            "redaction claims: no known "
                                            "secret/PII pattern survives "
                                            "in any stored payload, and "
                                            "every redaction record "
                                            "checks out")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--out", help="write the report here (default: stdout)")
    p.set_defaults(func=cmd_redact_report)

    p = sub.add_parser("export-otel", help="export the record as "
                                           "OpenTelemetry spans (OTLP "
                                           "JSON, GenAI semantic "
                                           "conventions) for the "
                                           "observability stack you "
                                           "already run; every span "
                                           "carries its chain hash and "
                                           "the record's verdict")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors", help="anchor log whose covering anchors "
                                     "are cited on the root spans "
                                     "(default: the path saved by setup)")
    p.add_argument("--out", help="write the OTLP JSON here (default: stdout)")
    p.set_defaults(func=cmd_export_otel)

    p = sub.add_parser("export-siem", help="export the record's anchors "
                                           "as SIEM security events "
                                           "(CEF or Splunk HEC), each "
                                           "carrying the live "
                                           "verification verdict — a "
                                           "failed anchor exports as "
                                           "FAILED, never OK")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors", help="anchor log to export "
                                     "(default: the path saved by setup)")
    p.add_argument("--format", choices=("cef", "hec"), default="cef",
                   help="cef: ArcSight CEF lines. hec: Splunk HEC "
                        "event JSON, one per line")
    p.add_argument("--out", help="write the export here (default: stdout)")
    p.add_argument("--webhook", help="also POST the events (HEC JSON) "
                                     "to this URL")
    _add_require_key(p)
    p.set_defaults(func=cmd_export_siem)

    p = sub.add_parser("attestation", help="export an in-toto "
                                           "attestation of the record's "
                                           "verification: the subject is "
                                           "the record head, the "
                                           "predicate is the live "
                                           "verdict; --dsse signs it "
                                           "in a DSSE envelope with "
                                           "the record's Ed25519 key")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors", help="anchor log whose latest anchor is "
                                     "cited in the predicate "
                                     "(default: the path saved by setup)")
    p.add_argument("--dsse", action="store_true",
                   help="wrap the statement in a signed DSSE envelope "
                        "(needs the record's Ed25519 key; never falls "
                        "back to the shared-secret key)")
    p.add_argument("--out", help="write the attestation here (default: stdout)")
    p.set_defaults(func=cmd_attestation)

    p = sub.add_parser("verify-receipt", help="verify receipts produced "
                                              "by SOMEONE ELSE (Nobulex / "
                                              "agent-governance bilateral "
                                              "receipts and the conformance "
                                              "suite shapes), offline, "
                                              "against keys pinned in a "
                                              "local trust file — a key "
                                              "inside the receipt is never "
                                              "trusted")
    p.add_argument("file", help="receipt file: one JSON receipt, a "
                                "JSON array, or a JSONL receipt chain")
    p.add_argument("--trust", help="trust file pinning signer keys "
                                   "out-of-band: {\"keys\": {\"<kid>\": "
                                   "{\"public_key_hex\": \"...\"}}}; "
                                   "without it nothing verifies")
    p.set_defaults(func=cmd_verify_receipt)

    p = sub.add_parser("access", help="show the record's evidence-access "
                                      "log: who generated which "
                                      "assessor artifact, when, from "
                                      "which store head — itself a "
                                      "hash-chained, verifiable log")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.set_defaults(func=cmd_access)

    p = sub.add_parser("prove", help="prove ONE event is in the signed "
                                     "record — without disclosing the "
                                     "rest (Merkle inclusion proof)")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors", help="anchor log (default: the path saved by setup)")
    p.add_argument("--seq", type=int, help="the event's seq to prove")
    p.add_argument("--out", help="write the proof JSON here (default: stdout)")
    p.add_argument("--check", metavar="FILE",
                   help="verify a proof file instead of generating one "
                        "(needs no secret for Ed25519 anchors; add "
                        "--require-key to also check who signed)")
    _add_require_key(p)
    p.set_defaults(func=cmd_prove)

    p = sub.add_parser("verify-logsiegel-receipt",
                       help="verify a Logsiegel single-entry receipt "
                            "(a third-party producer's entry + RFC 6962 "
                            "inclusion proof + signed checkpoint) "
                            "offline, against a checkpoint key YOU pin "
                            "in a local trust file — never a key that "
                            "arrives with the receipt")
    p.add_argument("file", help="the receipt JSON file")
    p.add_argument("--trust", metavar="TRUSTFILE",
                   help="local trust file pinning the log's Ed25519 "
                        "checkpoint key: a PEM public key, a raw-key "
                        "hex file, or JSON {\"origin\": ..., "
                        "\"public_key\": ...}; without it the verdict "
                        "is UNVERIFIED")
    p.add_argument("--json", action="store_true",
                   help="print the verdict as JSON")
    p.set_defaults(func=cmd_verify_logsiegel_receipt)

    p = sub.add_parser("coverage", help="check which expected sources "
                                        "actually reported — and record "
                                        "the gaps in the record itself")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--expect", required=True,
                   help="file listing expected sources (JSON "
                        "{\"sources\": [...]} or one per line)")
    p.add_argument("--window-hours", type=float, default=24.0)
    p.add_argument("--record", action="store_true",
                   help="append the coverage statement to the record "
                        "as a signed-at-next-anchor event")
    p.set_defaults(func=cmd_coverage)

    p = sub.add_parser("policy", help="record the rules in force: a "
                                      "policy file's digest, or a "
                                      "retention / legal-hold change")
    p.add_argument("action", choices=("snapshot", "set"))
    p.add_argument("file", nargs="?", help="the policy file (snapshot)")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--name", help="label for the snapshot")
    p.add_argument("--retention-days", type=int)
    p.add_argument("--legal-hold", choices=("on", "off"))
    p.set_defaults(func=cmd_policy)

    p = sub.add_parser("approve", help="record a named human's approval "
                                       "(or denial) of one specific "
                                       "action, bound to its hash")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--action-hash", required=True,
                   help="sha256 of the canonical action description, "
                        "computed by the producer before dispatch")
    p.add_argument("--approver", required=True)
    p.add_argument("--decision", choices=("approved", "denied"),
                   required=True)
    p.add_argument("--note")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("verify-bundle", help="verify a Tracekit "
                                             ".tkb bundle — a record "
                                             "AgentTrace did not "
                                             "produce — under a pinned "
                                             "trust config (verification "
                                             "only; nothing is imported)")
    p.add_argument("file", help="the .tkb bundle to verify")
    p.add_argument("--trust", required=True,
                   help="pinned trust config JSON (log + witness keys "
                        "obtained out-of-band; keys inside the bundle "
                        "are never self-trusted)")
    p.add_argument("--record", action="store_true",
                   help="append the verdict to an AgentTrace store "
                        "as an attested event (the verdict enters the "
                        "record; the bundle's records never do)")
    p.add_argument("--store", help="store JSONL for --record "
                                   "(default: the path saved by "
                                   "`agenttrace setup`)")
    p.set_defaults(func=cmd_verify_bundle)

    p = sub.add_parser("conformance", help="run the format "
                                           "conformance kit "
                                           "(docs/FORMAT.md): golden "
                                           "vectors from a real record "
                                           "plus pinned tamper "
                                           "negatives, per-vector "
                                           "PASS/FAIL")
    p.add_argument("--kit", default="conformance",
                   help="kit directory holding vectors.json "
                        "(default: ./conformance)")
    p.add_argument("--interop", action="store_true",
                   help="run the interop kit instead: verify-bundle "
                        "/ verify-receipt vectors over other "
                        "producers' published artifacts, in the "
                        "kit's interop/ directory")
    p.set_defaults(func=cmd_conformance)

    p = sub.add_parser("query", help="query events in a store")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--trace-id")
    p.add_argument("--agent")
    p.add_argument("--source")
    p.add_argument("--type")
    p.add_argument("--kind")
    p.set_defaults(func=cmd_query)

    p = sub.add_parser("render", help="render the one-page tree/timeline")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--trace-id")
    p.add_argument("--out")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("replay", help="TraceReplay: step through a trace "
                                      "and reconstruct its state")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--trace-id", required=True)
    p.add_argument("--upto-seq", type=int,
                   help="reconstruct state at this seq instead of the end")
    p.add_argument("--step", action="store_true",
                   help="print each event as it is stepped through")
    p.set_defaults(func=cmd_replay)

    p = sub.add_parser("setup", help="first-run wizard: answer a few "
                                     "plain questions, everything else "
                                     "is set up for you")
    p.add_argument("--yes", action="store_true",
                   help="accept every default without asking")
    p.add_argument("--store", help="where the audit record lives")
    p.add_argument("--anchors", help="where the anchor log lives")
    p.add_argument("--environment", help="name for this machine/setup")
    p.set_defaults(func=cmd_setup)

    p = sub.add_parser("integrate", help="wire AgentTrace into an "
                                         "existing project: a guided "
                                         "setup that explains every "
                                         "setting as it goes")
    p.add_argument("--yes", action="store_true",
                   help="accept every default without asking")
    p.add_argument("--home", help="integration folder to create")
    p.add_argument("--project", help="project folder commands run in")
    p.add_argument("--source", help="source name stamped on events")
    p.add_argument("--command", help="the command to trace")
    p.set_defaults(func=cmd_integrate)

    p = sub.add_parser("demo", help="a self-contained narrated tour: "
                                    "record, verify, tamper, sign")
    p.add_argument("--interactive", action="store_true",
                   help="pause for Enter between steps")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("dashboard", help="open the read-only visual "
                                         "view in your browser")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--anchors", help="anchor log (default: the path saved by `agenttrace setup`)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765,
                   help="port to serve on (default 8765)")
    p.set_defaults(func=cmd_dashboard)

    p = sub.add_parser("diff", help="TraceReplay: diff two traces "
                                    "event-class by event-class")
    p.add_argument("--store", help="store JSONL (default: the path saved by `agenttrace setup`)")
    p.add_argument("--trace-a", required=True)
    p.add_argument("--trace-b", required=True)
    p.add_argument("--store-b",
                   help="second store file (default: same store)")
    p.set_defaults(func=cmd_diff)

    args = parser.parse_args(argv)
    if hasattr(args, "require_key"):
        from . import anchor as anchor_mod
        try:
            args.require_key = (anchor_mod.required_signers(args.require_key)
                                or anchor_mod.required_signers_from_env())
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 2
    # Saved settings fill in the paths the user did not pass, so the
    # everyday commands work bare after `agenttrace setup`.
    if getattr(args, "store", None) is None and hasattr(args, "store"):
        args.store = config_mod.default_store()
    if getattr(args, "command", None) in ("ingest", "verify", "anchor",
                                          "query", "render", "replay",
                                          "diff", "evidence", "bundle",
                                          "coverage", "policy",
                                          "approve", "provenance",
                                          "cost", "replay-verdict",
                                          "questionnaire", "retention",
                                          "redact-report", "export-otel",
                                          "export-siem", "attestation",
                                          "access") \
            and not args.store:
        parser.error("no store given and none saved — run "
                     "`agenttrace setup` first, or pass --store")
    if getattr(args, "command", None) == "anchor" and not args.anchors:
        args.anchors = config_mod.default_anchors()
        if not args.anchors:
            parser.error("no anchor log given and none saved — run "
                         "`agenttrace setup` first, or pass --anchors")
    if getattr(args, "command", None) == "verify" and not args.anchors:
        args.anchors = config_mod.default_anchors()
    if getattr(args, "command", None) in ("evidence", "bundle",
                                          "questionnaire", "retention") \
            and not args.anchors:
        args.anchors = config_mod.default_anchors()
    if getattr(args, "command", None) == "prove" and not args.anchors:
        args.anchors = config_mod.default_anchors()
    if getattr(args, "command", None) in ("export-otel", "export-siem",
                                          "attestation") \
            and not args.anchors:
        args.anchors = config_mod.default_anchors()
    if getattr(args, "command", None) == "witness" and not args.anchors:
        args.anchors = config_mod.default_anchors()
        if not args.anchors:
            parser.error("no anchor log given and none saved — run "
                         "`agenttrace setup` first, or pass --anchors")
    try:
        return args.func(args)
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.", file=sys.stderr)
        return 130
    except SchemaError as exc:
        print(f"schema error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"can't find {exc.filename} — check the path, or run "
              f"`agenttrace setup` to set one up.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
