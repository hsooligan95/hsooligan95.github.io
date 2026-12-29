"""Evidence pack generation: turn a verified record into the artifact
an assessor actually reads.

The pack is generated FROM a verification run, never beside one: it
recomputes the chain, checks the signed head against the anchor log,
cross-checks the witness log, and only then writes its summary. A
record that fails any check produces a pack stamped NOT VERIFIED with
the failure named — a clean pack for a broken record is impossible to
produce with this command.

The control mapping is deliberately honest: each requirement is paired
with the mechanism that addresses it, the concrete evidence in THIS
record, and the gap that remains (retention is operator policy, key
custody is the operator's, completeness is bounded by what producers
emit). Assessors trust packs that declare their own limits.
"""

from __future__ import annotations

import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import anchor as anchor_mod
from . import store as store_mod
from . import witness as witness_mod


def _hmac_key_or_none():
    try:
        return anchor_mod.key_from_env()
    except ValueError:
        return None


def gather(store_path, anchors_path=None, witness_path=None,
           key=None, *, require_key=None) -> dict:
    """Run every verification and inventory the record. Pure facts —
    rendering is separate so the bundle and the CLI share one truth.
    `key` defaults to the ambient signing key (env, then the saved key
    file) — the same resolution `agenttrace verify` uses; Ed25519
    anchors ignore it entirely. `require_key` authenticates the
    signer (anchor.required_signers) and defaults to the ambient
    AGENTTRACE_REQUIRE_KEY; once set, a record with no anchor log to
    check it against does not verify."""
    required = (anchor_mod.required_signers(require_key)
                or anchor_mod.required_signers_from_env())
    try:
        chain, events = store_mod.verify_and_load_events(store_path)
    except (ValueError, TypeError, KeyError, AttributeError,
            RecursionError) as exc:
        # An unreadable record (malformed JSON, a schema this build
        # does not understand, fields of the wrong type) is a record
        # that does not verify: the pack must say NOT VERIFIED and
        # name the problem, never crash and never say VERIFIED.
        # OSError (a missing or unreadable file) still propagates:
        # that is a usage error, not a verdict.
        chain = store_mod.VerifyResult(
            False, 0, None,
            f"the record could not be read: {exc}")
    report = {
        "store": str(store_path),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "chain_ok": chain.ok,
        "chain_detail": chain.detail,
        "broken_seq": chain.broken_seq,
        "event_count": chain.count,
        "anchors_path": str(anchors_path) if anchors_path else None,
        "anchor_ok": None,
        "anchor_state": None,
        "anchor_detail": "",
        "anchor": None,
        "signer_status": None,
        # stays True until the required signer is authenticated
        "signer_unmet": bool(required),
        "witness_path": str(witness_path) if witness_path else None,
        "witness_ok": None,
        "witness_detail": "",
        "events": [],
    }
    if not chain.ok:
        return report
    report["events"] = events
    if key is None:
        key = _hmac_key_or_none()
    if required and not (anchors_path and Path(anchors_path).exists()):
        report["anchor_ok"] = False
        report["anchor_state"] = "failed"
        report["anchor_detail"] = ("a signer is required but there is no "
                                   "anchor log to authenticate")
    if anchors_path and Path(anchors_path).exists():
        try:
            result = anchor_mod.verify_against_anchors(
                store_path, anchors_path, key, require_key=required,
                events=events, verified=chain)
        except (ValueError, TypeError, KeyError, AttributeError,
                RecursionError, OSError) as exc:
            # A malformed anchor log is a failed anchor check, named
            # in the pack — not a crash, and never a pass.
            report["anchor_ok"] = False
            report["anchor_state"] = "failed"
            report["anchor_detail"] = (
                f"the anchor log could not be checked: {exc}")
            return report
        report["anchor_ok"] = result.ok
        report["anchor_detail"] = result.detail
        report["anchor"] = result.last_good_anchor
        if result.signers:
            report["signer_unmet"] = False
            report["signer_status"] = anchor_mod.signer_status(result, required)
        if result.ok:
            report["anchor_state"] = "verified"
        elif result.state == "extension":
            # The normal state of a live record between anchor runs:
            # an anchored prefix that verifies exactly, plus newer
            # chained-but-unsigned events. Not a failure — but the
            # pack must say precisely where the signature stops.
            report["anchor_state"] = "extension"
        else:
            report["anchor_state"] = "failed"
        if witness_path and Path(witness_path).exists():
            try:
                ok, detail = witness_mod.verify_witness(
                    anchors_path, witness_path, key, require_key=required)
            except (ValueError, TypeError, KeyError, AttributeError,
                    RecursionError, OSError) as exc:
                ok, detail = False, \
                    f"the witness log could not be checked: {exc}"
            report["witness_ok"] = ok
            report["witness_detail"] = detail
    return report


def verified(report: dict) -> bool:
    """Exit-code truth: a pack is relied on when the chain verifies and
    the anchor state is verified, extension (anchored prefix + unsigned
    tail, declared in the pack), or unchecked — never when a check
    actually failed."""
    if not report["chain_ok"]:
        return False
    if report.get("anchor_state") == "failed":
        return False
    if report["witness_ok"] is False:
        return False
    return True


_COST_KEYS = {"cost_usd", "cost", "usd", "total_cost_usd", "amount_usd"}
_TOKEN_KEYS = {"tokens", "total_tokens", "input_tokens", "output_tokens",
               "prompt_tokens", "completion_tokens"}


def _extras(events: list[dict]) -> dict:
    """Cost and redaction evidence, from whatever producers emitted.
    Absence is reported as absence — the pack never invents a total."""
    import json as _json
    import re as _re
    cost: Counter = Counter()
    tokens: Counter = Counter()
    redactions = 0
    negative_cost = 0
    marker = _re.compile(r"\[REDACTED:[A-Z-]+\]")

    def walk(obj, source):
        nonlocal negative_cost
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    if k in _COST_KEYS:
                        # The sealed cost contract refuses a negative
                        # amount outright (FORMAT.md §10: one negative
                        # line would quietly shrink a total). The loose
                        # inventory follows the same rule: a negative
                        # line is surfaced, never totaled.
                        if v < 0:
                            negative_cost += 1
                        else:
                            cost[source] += float(v)
                    elif k in _TOKEN_KEYS:
                        tokens[source] += int(v)
                else:
                    walk(v, source)
        elif isinstance(obj, list):
            for item in obj:
                walk(item, source)

    for e in events:
        payload = e.get("payload") or {}
        walk(payload, e.get("source", "?"))
        redactions += len(marker.findall(_json.dumps(payload)))
    return {"cost_by_source": dict(cost), "tokens_by_source": dict(tokens),
            "redactions": redactions, "negative_cost_lines": negative_cost}


def _inventory(events: list[dict]) -> dict:
    types = Counter(e.get("type", "?") for e in events)
    sources = Counter(e.get("source", "?") for e in events)
    traces = {e.get("trace_id") for e in events}
    stamps = [e.get("ts", "") for e in events if e.get("ts")]
    failed = []
    for e in events:
        if e.get("type") == "run_finished":
            code = (e.get("payload") or {}).get("exit_code")
            if code not in (0, None):
                failed.append((e.get("seq"), e.get("trace_id"), code))
    return {
        "types": types, "sources": sources, "trace_count": len(traces),
        "first_ts": min(stamps) if stamps else "—",
        "last_ts": max(stamps) if stamps else "—",
        "failed": failed, "extras": _extras(events),
    }


# (requirement, mechanism, gap) — the per-record evidence column is
# filled from the inventory at render time.
_MAPPING = [
    ("EU AI Act Art. 12(1) — records are kept automatically while the "
     "system operates",
     "Capture wraps the work itself (command wrapper, drop-file feed, "
     "emitters); logging is not a separate manual step",
     "Coverage extends only to systems connected to a producer"),
    ("EU AI Act Art. 12(2) — traceability of events through the "
     "system's lifecycle",
     "Every event carries seq, timestamp, source, agent and trace ID in "
     "one hash-chained sequence",
     "Ordering inside one event's payload is the producer's account"),
    ("EU AI Act Art. 19 — logs retained (at least six months for "
     "high-risk providers)",
     "The store is an append-only file the operator owns; nothing in "
     "the tool deletes or rotates it",
     "Retention period is operator policy — the tool does not enforce "
     "a minimum or provide WORM storage"),
    ("NIST SP 800-53 AU-2 — auditable events are defined and recorded",
     "Producers emit a fixed event vocabulary (run_started, tool_call, "
     "decision, run_finished, …) into one record",
     "The vocabulary is producer-declared; uninstrumented actions are "
     "not auditable events"),
    ("NIST SP 800-53 AU-3 — content of audit records",
     "Each event records when, where (source/agent), what type, which "
     "trace, and the outcome (exit codes on run_finished)",
     "Payload depth varies by producer"),
    ("NIST SP 800-53 AU-6 — audit review, analysis and reporting",
     "Query, read-only dashboard, replay, and this evidence pack are "
     "generated from the verified record",
     "Review cadence is the operator's process, not the tool's"),
    ("NIST SP 800-53 AU-9 — protection of audit information",
     "Hash chain (any edit names its exact event) + Ed25519-signed "
     "anchors + a witness log built to be published; checking needs no "
     "secret, only the signer's key id obtained separately",
     "Whoever holds the signing key can sign a rewritten head; the "
     "witness log narrows, not eliminates, that window"),
    ("NIST SP 800-53 AU-11 — audit record retention",
     "Append-only store with signed checkpoints an operator can archive "
     "offline (see `agenttrace bundle`)",
     "Archival and retention enforcement remain operator duties"),
    ("SOC 2 CC7.2 — detection of anomalies and security events",
     "Failed runs (non-zero exits) are first-class events and are "
     "listed in this pack",
     "No alerting is built in; detection here means reviewable, not "
     "real-time"),
    ("SOC 2 CC7.3 — evaluation and response to security events",
     "Tamper evidence localises any alteration to one event, scoping "
     "the response",
     "Response itself is an organisational process"),
]


def render_markdown(report: dict) -> str:
    ok = verified(report)
    lines = ["# AgentTrace evidence pack", ""]
    if ok and report.get("anchor_state") == "extension":
        anchor = report.get("anchor") or {}
        lines.append(
            f"**Verdict: VERIFIED — anchored through event "
            f"{anchor.get('event_count')} of {report['event_count']}.** "
            f"The signed anchor covers the record exactly up to that "
            f"event; the {report['event_count'] - int(anchor.get('event_count', 0))} "
            f"newer events are hash-chained but not yet signed. That is "
            f"the normal state of a live record between anchor runs — "
            f"rely on the anchored prefix as proven, the tail as "
            f"chain-consistent only.")
    elif ok:
        lines.append("**Verdict: VERIFIED** — every check below passed "
                     "when this pack was generated.")
    else:
        lines.append("**Verdict: NOT VERIFIED** — at least one check "
                     "failed. The failure is named below; do not rely "
                     "on this record until it is resolved.")
    lines += [f"Generated: {report['generated_at']}",
              f"Store: `{report['store']}`", ""]
    lines += ["## Integrity", "",
              f"- Hash chain: {'OK' if report['chain_ok'] else 'BROKEN'}"
              + (f" at seq {report['broken_seq']}: {report['chain_detail']}"
                 if not report['chain_ok'] else
                 f" — {report['event_count']} events, every hash verified.")]
    anchor = report.get("anchor")
    if report["anchor_ok"] is not None:
        state_word = {"verified": "OK", "extension": "OK (prefix)",
                      "failed": "FAILED"}[report.get("anchor_state")
                                            or "failed"]
        lines.append(f"- Signed anchors: {state_word} — "
                     f"{report['anchor_detail']}")
        if anchor:
            lines.append(f"  - Latest anchor: {anchor.get('event_count')} "
                         f"events, head `{str(anchor.get('head'))[:16]}…`, "
                         f"signed {anchor.get('anchored_at')} "
                         f"({anchor.get('sig_alg', 'hmac')}, "
                         f"key `{anchor.get('key_id')}`)")
        if report.get("signer_status"):
            lines.append(f"  - Signer: {report['signer_status']}")
        if anchor and anchor.get("tsa"):
            from . import tsa as tsa_mod
            state, detail = tsa_mod.verify_timestamp(anchor)
            lines.append(f"  - Trusted timestamp (RFC 3161): {state} — "
                         f"{detail}")
    else:
        lines.append("- Signed anchors: not checked (no anchor log given)")
    if report["witness_ok"] is not None:
        lines.append(f"- Witness log: "
                     f"{'OK' if report['witness_ok'] else 'FAILED'} — "
                     f"{report['witness_detail']}")
    if not report["chain_ok"]:
        lines += ["", "The chain is broken, so no inventory follows: "
                      "nothing else in this record can be trusted until "
                      "the break is explained."]
        return "\n".join(lines) + "\n"
    inv = _inventory(report["events"])
    lines += ["", "## The record", "",
              f"- Events: {report['event_count']} across "
              f"{inv['trace_count']} trace(s)",
              f"- Period: {inv['first_ts']} → {inv['last_ts']}",
              f"- Sources: {', '.join(f'{s} ({n})' for s, n in inv['sources'].most_common())}",
              "",
              "Event types:", "",
              "| Type | Count |", "| --- | --- |"]
    for t, n in inv["types"].most_common():
        lines.append(f"| {t} | {n} |")
    lines += ["", "## Failed runs", ""]
    if inv["failed"]:
        lines += ["| Seq | Trace | Exit code |", "| --- | --- | --- |"]
        for seq, trace, code in inv["failed"]:
            lines.append(f"| {seq} | {trace} | {code} |")
    else:
        lines.append("None — every recorded run finished with exit code 0.")
    lines += ["", "## Cost & redaction", ""]
    ex = inv["extras"]
    if ex["cost_by_source"]:
        total = sum(ex["cost_by_source"].values())
        lines.append(f"- Recorded cost: ${total:,.2f} total, by source: "
                     + ", ".join(f"{s} ${v:,.2f}" for s, v in
                                 sorted(ex["cost_by_source"].items()))
                     + ". These figures are inside the hash chain — "
                       "they carry the same tamper evidence as every "
                       "other event.")
    else:
        lines.append("- Recorded cost: none — no producer emitted cost "
                     "fields into this record, so the pack makes no "
                     "cost claim.")
    if ex["negative_cost_lines"]:
        lines.append(f"- Negative cost: {ex['negative_cost_lines']} "
                     "line(s) carry a negative amount and are NOT "
                     "totaled — the cost contract refuses negative "
                     "amounts (FORMAT.md §10), and this inventory "
                     "follows the same rule rather than letting one "
                     "shrink the total.")
    if ex["tokens_by_source"]:
        lines.append("- Recorded tokens: "
                     + ", ".join(f"{s} {v:,}" for s, v in
                                 sorted(ex["tokens_by_source"].items())))
    if ex["redactions"]:
        lines.append(f"- Redaction: fired {ex['redactions']} time(s) at "
                     "capture. Values were replaced before hashing, so "
                     "the redacted record is the verified record — "
                     "redaction here does not break verifiability.")
    else:
        lines.append("- Redaction: no redaction markers in this record "
                     "(either nothing matched the patterns, or the "
                     "producers did not capture raw values).")
    cost_records = [e for e in report["events"]
                    if e.get("type") == "cost_record"]
    if cost_records:
        from . import costing as costing_mod
        try:
            totals = costing_mod.customer_totals(report["events"])
        except costing_mod.CostRecordError as exc:
            totals = None
            lines.append(f"- Sealed cost: NOT TOTALED — {exc}.")
    if cost_records and totals is not None:
        seal_ok, seal_detail = costing_mod.verify_seal(report["events"])
        lines.append("- Sealed cost (first-class cost records): "
                     + ", ".join(f"{c} ${t['total_usd']}"
                                 for c, t in sorted(totals.items()))
                     + f". Latest seal: "
                       f"{'OK' if seal_ok else 'NOT VERIFIED'} — "
                       f"{seal_detail}. Totals are Decimal-exact and "
                       f"the seal commits to the cost events' Merkle "
                       f"root, so a quoted total can be re-derived, "
                       f"not just asserted.")
    lines += ["", "## Control mapping", "",
              "| Requirement | How AgentTrace addresses it | Evidence in "
              "this record | Gap |",
              "| --- | --- | --- | --- |"]
    evidence_bits = {
        0: f"{report['event_count']} events captured across "
           f"{len(inv['sources'])} source(s)",
        1: "Chain verification recomputed every link",
        3: "Failed runs are enumerated in this pack",
        5: f"Signed head at {anchor.get('event_count')} events"
           if anchor else "No anchor log supplied",
        8: f"{len(inv['failed'])} failed run(s) recorded",
    }
    for i, (req, mech, gap) in enumerate(_MAPPING):
        ev = evidence_bits.get(i, "See the record inventory above")
        lines.append(f"| {req} | {mech} | {ev} | {gap} |")
    lines += ["", "## Limits of this pack", "",
              "- Verification proves the record is intact and untampered "
              "since it was signed. It does not prove the record was "
              "complete: completeness is bounded by what producers emit.",
              "- Signing-key custody belongs to the operator; anchors "
              "prove continuity from the first witnessed anchor onward.",
              "- Retention, review cadence, and incident response are "
              "operator processes; this tool supplies the evidence for "
              "them.", ""]
    lines += ["## Verify this yourself", "",
              "You do not need the operator's secret, account, or "
              "permission. With the store and anchor log from the bundle:",
              "",
              "```",
              "agenttrace verify --store store.jsonl --anchors anchors.jsonl",
              "```",
              "",
              "Ed25519 anchors verify against the public fingerprint "
              "printed in the anchor log itself "
              f"(`{anchor.get('key_id') if anchor else 'see anchors.jsonl'}`). "
              "An independent Rust verifier (`agenttrace-verify`) must "
              "reach the same verdict.", ""]
    return "\n".join(lines) + "\n"


def _json_blob(obj) -> str:
    import json as _json
    return _json.dumps(obj).replace("</", "<\\/")


_JS_VERIFIER = r"""
var AT_FLOAT = typeof Symbol === "function" ? Symbol("at-float") : "__at_float__";
var AT_INT = typeof Symbol === "function" ? Symbol("at-int") : "__at_int__";
function cmpCodePoints(a, b) {
  // FORMAT.md §1 sorts object keys by code point (Python's sort_keys
  // on str). The default JS sort compares UTF-16 code units, which
  // orders astral-plane keys (surrogate pairs, first unit in
  // 0xD800-0xDBFF) BEFORE BMP keys U+E000-U+FFFF — the wrong order,
  // and a false NOT VERIFIED on records mixing the two.
  var ia = Array.from(a), ib = Array.from(b);
  var n = Math.min(ia.length, ib.length);
  for (var j = 0; j < n; j++) {
    var ca = ia[j].codePointAt(0), cb = ib[j].codePointAt(0);
    if (ca !== cb) return ca < cb ? -1 : 1;
  }
  return ia.length - ib.length;
}
function pyNum(v) {
  // Python repr of a number, as in store.canonical's json.dumps.
  // Ported from the demo-1 page formatter (proven 40/40 on real data).
  if (Number.isInteger(v)) return String(v);
  var m = v.toExponential().match(/^(-?)(\d)(?:\.(\d+))?e([+-]\d+)$/);
  var sign = m[1], digits = m[2] + (m[3] || ""), E = parseInt(m[4], 10);
  if (E >= -4 && E < 16) {
    var s;
    if (E >= digits.length - 1) s = digits + "0".repeat(E - digits.length + 1) + ".0";
    else if (E >= 0) s = digits.slice(0, E + 1) + "." + digits.slice(E + 1);
    else s = "0." + "0".repeat(-E - 1) + digits;
    return sign + s;
  }
  var mant = digits.length > 1 ? digits[0] + "." + digits.slice(1) : digits[0];
  return sign + mant + "e" + (E < 0 ? "-" : "+") + String(Math.abs(E)).padStart(2, "0");
}
function pyFloat(v) {
  // Python repr of a float whose token carried a "." or an exponent:
  // pyNum's fixed/scientific logic without the integer shortcut, so a
  // whole-number float keeps its ".0" (2.0 -> "2.0", never "2").
  if (v === 0) return Object.is(v, -0) ? "-0.0" : "0.0";
  var m = v.toExponential().match(/^(-?)(\d)(?:\.(\d+))?e([+-]\d+)$/);
  var sign = m[1], digits = m[2] + (m[3] || ""), E = parseInt(m[4], 10);
  if (E >= -4 && E < 16) {
    var s;
    if (E >= digits.length - 1) s = digits + "0".repeat(E - digits.length + 1) + ".0";
    else if (E >= 0) s = digits.slice(0, E + 1) + "." + digits.slice(E + 1);
    else s = "0." + "0".repeat(-E - 1) + digits;
    return sign + s;
  }
  var mant = digits.length > 1 ? digits[0] + "." + digits.slice(1) : digits[0];
  return sign + mant + "e" + (E < 0 ? "-" : "+") + String(Math.abs(E)).padStart(2, "0");
}
function parsePy(text) {
  // JSON.parse erases the int/float distinction (2.0 -> 2), and Python's
  // canonical form keeps it (2.0 hashes as "2.0"). This parser preserves
  // it: a number token containing "." or an exponent becomes a tagged
  // float wrapper that canon() formats with pyFloat().
  var i = 0, n = text.length;
  var numRe = /-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/y;
  function ws() { while (i < n && " \t\n\r".indexOf(text[i]) >= 0) i++; }
  function parseStr() {
    i++;
    var out = "", esc = { '"': '"', "\\": "\\", "/": "/", b: "\b", f: "\f", n: "\n", r: "\r", t: "\t" };
    while (i < n) {
      var c = text[i];
      if (c === '"') { i++; return out; }
      if (c === "\\") {
        var e = text[i + 1];
        if (e === "u") { out += String.fromCharCode(parseInt(text.substr(i + 2, 4), 16)); i += 6; }
        else { out += esc[e]; i += 2; }
      } else { out += c; i++; }
    }
    return out;
  }
  function parseVal() {
    ws();
    var c = text[i];
    if (c === "{") {
      i++; var o = Object.create(null); ws();
      if (text[i] === "}") { i++; return o; }
      while (true) {
        ws(); var k = parseStr(); ws(); i++;
        // Both reference parsers refuse a duplicated key outright
        // (schema.parse_record's SchemaError, the TS input error);
        // last-wins here would let a crafted pack display VERIFIED
        // for a record text no conforming verifier will surface.
        if (Object.prototype.hasOwnProperty.call(o, k))
          throw new Error("duplicate JSON key '" + k + "'");
        o[k] = parseVal(); ws();
        if (text[i] === ",") { i++; continue; }
        i++; return o;
      }
    }
    if (c === "[") {
      i++; var arr = []; ws();
      if (text[i] === "]") { i++; return arr; }
      while (true) {
        arr.push(parseVal()); ws();
        if (text[i] === ",") { i++; continue; }
        i++; return arr;
      }
    }
    if (c === '"') return parseStr();
    if (text.startsWith("true", i)) { i += 4; return true; }
    if (text.startsWith("false", i)) { i += 5; return false; }
    if (text.startsWith("null", i)) { i += 4; return null; }
    numRe.lastIndex = i;
    var tok = numRe.exec(text)[0];
    i += tok.length;
    if (/[.eE]/.test(tok)) { var w = {}; w[AT_FLOAT] = Number(tok); return w; }
    // Integers stay exact. Number() rounds past the IEEE-754 safe
    // range (2^53) before canonicalisation — a 64-bit ID or a
    // nanosecond epoch int made the browser verdict NOT VERIFIED on
    // a record every other verifier accepts (FORMAT.md §1). Carry
    // the exact decimal text in a tagged wrapper canon() prints
    // verbatim; safe-range integers stay plain numbers.
    var bi = null;
    try { bi = BigInt(tok); } catch (e) { bi = null; }
    if (bi === null) return Number(tok);
    if (bi >= -9007199254740991n && bi <= 9007199254740991n) return Number(bi);
    var iw = {}; iw[AT_INT] = bi.toString(); return iw;
  }
  return parseVal();
}
function canon(o) {
  if (o !== null && typeof o === "object") {
    if (o[AT_FLOAT] !== undefined) return pyFloat(o[AT_FLOAT]);
    if (o[AT_INT] !== undefined) return o[AT_INT];
  }
  if (o === null || typeof o !== "object")
    return typeof o === "number" ? pyNum(o) : JSON.stringify(o);
  if (Array.isArray(o)) return "[" + o.map(canon).join(",") + "]";
  var ks = Object.keys(o).sort(cmpCodePoints);
  return "{" + ks.map(function (k) { return JSON.stringify(k) + ":" + canon(o[k]); }).join(",") + "}";
}
function canonBytes(o) {
  // Python's ensure_ascii escapes U+007F as well; leaving DEL raw
  // broke the hash of any string or key carrying it.
  var s = canon(o).replace(/[\u007f-\uffff]/g, function (c) {
    return "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0");
  });
  return new TextEncoder().encode(s);
}
function b64bytes(b64) {
  var bin = atob(b64), out = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
function hex(buf) {
  return Array.from(new Uint8Array(buf)).map(function (b) {
    return b.toString(16).padStart(2, "0");
  }).join("");
}
async function sha256(bytes) { return hex(await crypto.subtle.digest("SHA-256", bytes)); }

async function runVerification() {
  var events = parsePy(document.getElementById("at-events").textContent);
  var anchors = parsePy(document.getElementById("at-anchors").textContent);
  var witness = parsePy(document.getElementById("at-witness").textContent);
  var rows = [], failed = false, anchoredThrough = 0;
  function row(label, ok, detail) {
    rows.push({ label: label, ok: ok, detail: detail });
    if (ok === false) failed = true;
  }
  // 1. Hash chain
  var prev = "0".repeat(64), chainOk = true, chainDetail = "";
  var hashAtSeq = {};
  for (var i = 0; i < events.length; i++) {
    var e = events[i], copy = Object.assign({}, e), claimed = copy.hash;
    delete copy.hash;
    var h = await sha256(canonBytes(copy));
    if (h !== claimed) { chainOk = false; chainDetail = "hash mismatch at seq " + e.seq + " — " + i + " events verified before it"; break; }
    if (e.prev_hash !== prev) { chainOk = false; chainDetail = "prev_hash link broken at seq " + e.seq + " — " + i + " events verified before it"; break; }
    hashAtSeq[e.seq] = claimed; prev = claimed;
  }
  if (chainOk) chainDetail = events.length + " events, every hash recomputed in this browser";
  row("Hash chain", chainOk, chainDetail);
  // 2. Anchors
  var anchorEntries = anchors.filter(function (a) { return a.kind === "anchor"; });
  if (!anchorEntries.length) {
    row("Signed anchors", null, "no anchor log embedded in this file");
  } else {
    var edOk = 0, edTotal = 0, hmacCount = 0, sigFail = "";
    for (var j = 0; j < anchorEntries.length; j++) {
      var a = anchorEntries[j];
      if (a.sig_alg === "ed25519" && a.public_key && a.signature) {
        edTotal++;
        try {
          var payload = Object.assign({}, a); delete payload.signature;
          var key = await crypto.subtle.importKey("raw", b64bytes(a.public_key),
            { name: "Ed25519" }, false, ["verify"]);
          var okSig = await crypto.subtle.verify({ name: "Ed25519" }, key,
            b64bytes(a.signature), canonBytes(payload));
          if (okSig) {
            edOk++;
            if (hashAtSeq[a.event_count] === a.head && a.event_count > anchoredThrough)
              anchoredThrough = a.event_count;
          } else if (!sigFail) sigFail = "signature invalid at anchor for " + a.event_count + " events";
        } catch (err) {
          if (!sigFail) sigFail = "Ed25519 not available in this browser (" + err.message + ")";
        }
      } else { hmacCount++; }
    }
    if (edTotal) row("Ed25519 anchors", edOk === edTotal,
      edOk + " of " + edTotal + " signatures verified in this browser" + (sigFail ? " — " + sigFail : ""));
    if (hmacCount) row("HMAC anchors", null,
      hmacCount + " anchor(s) are HMAC-signed: they need the operator's key and verify in the CLI, not in a browser");
    if (edTotal && anchoredThrough === events.length && events.length)
      row("Head anchored", true, "the current head is exactly the signed head");
    else if (edTotal && anchoredThrough > 0)
      row("Head anchored", null, "signed through event " + anchoredThrough + " of " + events.length + " — the newer tail is chained but not yet signed");
    else if (edTotal) row("Head anchored", false, "no verified anchor matches this record's head");
  }
  // 3. Witness log
  if (witness && witness.length) {
    var wOk = true, wDetail = "", wPrev = null;
    var digests = {};
    for (var m = 0; m < anchorEntries.length; m++)
      digests[await sha256(canonBytes(anchorEntries[m]))] = true;
    for (var n = 0; n < witness.length; n++) {
      var w = witness[n], wCopy = Object.assign({}, w), wClaim = wCopy.witness_hash;
      delete wCopy.witness_hash;
      if (w.prev_witness_hash !== wPrev) { wOk = false; wDetail = "witness chain broken at record " + (n + 1); break; }
      if (await sha256(canonBytes(wCopy)) !== wClaim) { wOk = false; wDetail = "witness record " + (n + 1) + " was altered"; break; }
      if (!digests[w.anchor_digest]) { wOk = false; wDetail = "witness record " + (n + 1) + " names an anchor that is not in the log"; break; }
      wPrev = wClaim;
    }
    if (wOk) wDetail = witness.length + " witness record(s), chain and anchor digests verified";
    row("Witness log", wOk, wDetail);
  }
  // Verdict
  var verdictEl = document.getElementById("at-verdict");
  var listEl = document.getElementById("at-checks");
  listEl.innerHTML = "";
  rows.forEach(function (r) {
    var li = document.createElement("li");
    li.textContent = (r.ok === true ? "✓ " : r.ok === false ? "✗ " : "– ") + r.label + ": " + r.detail;
    li.className = r.ok === true ? "ok" : r.ok === false ? "bad" : "note";
    listEl.appendChild(li);
  });
  if (failed) {
    verdictEl.textContent = "BROWSER VERDICT: NOT VERIFIED";
    verdictEl.className = "verdict bad";
  } else if (anchoredThrough && anchoredThrough < events.length) {
    verdictEl.textContent = "BROWSER VERDICT: VERIFIED — anchored through event " + anchoredThrough + " of " + events.length;
    verdictEl.className = "verdict ok";
  } else {
    verdictEl.textContent = "BROWSER VERDICT: VERIFIED";
    verdictEl.className = "verdict ok";
  }
}
document.getElementById("at-reverify").addEventListener("click", runVerification);
runVerification().catch(function (e) {
  document.getElementById("at-verdict").textContent =
    "Browser verification could not run here: " + e.message + " — use the CLI commands in this pack instead.";
});
"""


def render_html(report: dict, anchors_entries=None, witness_records=None) -> str:
    """One self-contained HTML file: the pack, plus the record itself,
    plus a verifier that recomputes everything in the reader's browser.
    The generator's verdict is labelled as the generator's; the verdict
    that matters is computed live from the embedded data."""
    import html as _html
    ok = verified(report)
    anchor = report.get("anchor") or {}
    inv = _inventory(report["events"]) if report["chain_ok"] else None
    gen_verdict = ("VERIFIED" if ok else "NOT VERIFIED")
    if ok and report.get("anchor_state") == "extension":
        gen_verdict = (f"VERIFIED — anchored through event "
                       f"{anchor.get('event_count')} of "
                       f"{report['event_count']}")
    parts = ["<!DOCTYPE html><html lang=\"en\"><head><meta charset=",
             "\"utf-8\"><title>AgentTrace evidence pack</title><style>",
             "body{background:#07090b;color:#d6dde3;font-family:Georgia,serif;"
             "margin:0;padding:40px 22px}main{max-width:880px;margin:0 auto}"
             "h1{font-size:30px;margin:0 0 6px}h2{font-family:ui-monospace,"
             "Menlo,monospace;font-size:14px;letter-spacing:.14em;color:"
             "#f0a13c;margin:30px 0 10px}.mono{font-family:ui-monospace,"
             "Menlo,monospace}.verdict{font-family:ui-monospace,Menlo,"
             "monospace;font-size:17px;border:1px solid #1d262d;padding:"
             "14px 18px;margin:16px 0}.verdict.ok{border-color:#43b581;"
             "color:#43b581}.verdict.bad{border-color:#e5534b;color:"
             "#e5534b}ul{line-height:1.8;padding-left:20px}li.ok{color:"
             "#43b581}li.bad{color:#e5534b}li.note{color:#87939c}p,li{"
             "line-height:1.65}table{border-collapse:collapse;width:100%;"
             "font-size:14px}td,th{border:1px solid #1d262d;padding:7px "
             "10px;text-align:left;vertical-align:top}button{background:"
             "#f0a13c;border:none;color:#14100a;font-family:ui-monospace,"
             "Menlo,monospace;padding:10px 18px;cursor:pointer;font-size:"
             "13.5px}.dim{color:#87939c}</style></head><body><main>",
             "<h1>AgentTrace evidence pack</h1>",
             f"<p class=\"dim\">Generated {report['generated_at']} · "
             f"Store <span class=\"mono\">{_html.escape(str(report['store']))}</span> · "
             f"{report['event_count']} events</p>",
             "<h2>VERIFY IT YOURSELF — IN THIS BROWSER</h2>",
             "<p>This file carries the full record and its signed anchors. "
             "The panel below recomputes every hash and checks every "
             "Ed25519 signature right here — no server, no account, no "
             "secret, nothing sent anywhere.</p>",
             "<div class=\"verdict\" id=\"at-verdict\">Verifying…</div>",
             "<ul id=\"at-checks\"></ul>",
             "<button id=\"at-reverify\" type=\"button\">RE-VERIFY</button>",
             "<h2>THE GENERATOR'S VERDICT (WHEN THIS FILE WAS MADE)</h2>",
             f"<p><span class=\"mono\">{gen_verdict}</span> — chain "
             f"{'OK' if report['chain_ok'] else 'BROKEN'}"
             + (f", anchors {report.get('anchor_state')}" if report.get('anchor_state') else "")
             + (f", witness {'OK' if report['witness_ok'] else 'FAILED'}" if report['witness_ok'] is not None else "")
             + ".</p>"]
    if report.get("signer_status"):
        parts.append(f"<p>Signer: {_html.escape(report['signer_status'])} "
                     "The check above runs inside this file, so it cannot "
                     "tell you who signed: compare the fingerprint below "
                     "with the one the operator published elsewhere.</p>")
    if inv:
        parts += ["<h2>THE RECORD</h2>",
                  f"<p>{report['event_count']} events · {inv['trace_count']} "
                  f"trace(s) · {inv['first_ts']} → {inv['last_ts']}<br>"
                  f"Sources: {_html.escape(', '.join(f'{s} ({n})' for s, n in inv['sources'].most_common()))}</p>",
                  "<table><tr><th>Event type</th><th>Count</th></tr>"]
        for t, n in inv["types"].most_common():
            parts.append(f"<tr><td class=\"mono\">{_html.escape(str(t))}</td><td>{n}</td></tr>")
        parts.append("</table>")
        parts += ["<h2>FAILED RUNS</h2>"]
        if inv["failed"]:
            parts.append("<table><tr><th>Seq</th><th>Trace</th><th>Exit</th></tr>")
            for seq, trace, code in inv["failed"]:
                parts.append(f"<tr><td>{seq}</td><td class=\"mono\">{_html.escape(str(trace))}</td><td>{code}</td></tr>")
            parts.append("</table>")
        else:
            parts.append("<p>None — every recorded run finished with exit code 0.</p>")
    parts += ["<h2>CONTROL MAPPING (SUMMARY)</h2>",
              "<p>EU AI Act Art. 12/19 · NIST SP 800-53 AU-2/3/6/9/11 · "
              "SOC 2 CC7.2/7.3 — the full mapping with per-requirement "
              "gaps ships in the Markdown pack (<span class=\"mono\">"
              "agenttrace evidence</span>). This record's limits: "
              "verification proves the record is intact, not that it "
              "was complete; retention and key custody are the "
              "operator's.</p>",
              "<h2>VERIFY WITH THE CLI INSTEAD</h2>",
              "<p class=\"mono\">agenttrace verify --store store.jsonl "
              "--anchors anchors.jsonl --require-key KEY_ID</p>",
              f"<p>Signing fingerprint this file claims: <span class=\"mono\">"
              f"{_html.escape(str(anchor.get('key_id', 'see the anchor log')))}</span>. "
              "The browser verifier canonicalises exactly as the CLI "
              "does, whole-number decimal values (such as 1.0) included "
              "— the two verdicts are expected to agree.</p>",
              "</main>",
              f"<script type=\"application/json\" id=\"at-events\">{_json_blob(report['events'])}</script>",
              f"<script type=\"application/json\" id=\"at-anchors\">{_json_blob(anchors_entries or [])}</script>",
              f"<script type=\"application/json\" id=\"at-witness\">{_json_blob(witness_records or [])}</script>",
              "<script>", _JS_VERIFIER, "</script>",
              "</body></html>"]
    return "".join(parts)


_VERIFY_MD = """# How to verify this bundle

You are holding a complete AgentTrace audit record: the event store,
its signed anchor log, its witness log (when present), and an evidence
pack generated from it. You need no secret, no account and no
permission. You do need ONE thing this bundle cannot give you: the
operator's signing key id, obtained by another route (their website, a
contract, a call). Everything in here, including the key named below,
came from whoever made the bundle. Someone who rewrote the record and
re-signed it with their own key would produce files that agree with
each other just as well.

1. Install the tool: `pip install git+https://github.com/hsooligan95/agent-trace` (or use the source).
2. Run: `agenttrace verify --store store.jsonl --anchors anchors.jsonl
   --require-key KEY_ID`, with the key id you obtained separately.
   Expected: `Chain OK`, `Anchor OK` and `Signer OK`. `Signer MISMATCH`
   means the files are intact but a different key signed them: stop.
3. If a witness log is included:
   `agenttrace witness --anchors anchors.jsonl --out witness.jsonl
   --verify --require-key KEY_ID`
   Expected: the witness chain verifies against the anchors.
4. Cross-check with the independent Rust verifier (`agenttrace-verify`)
   if you want a second implementation's verdict.
5. Compare the evidence pack's verdict line with your own run. If they
   disagree, the record changed after the pack was generated.

Key id this bundle CLAIMS (compare it, do not trust it): `{key_id}`
"""


_RETENTION_MD = """# Retention declaration for this bundle

This bundle is the export of an AgentTrace audit record, made so the
record can be kept under a retention rule the operator controls —
including WORM / object-lock storage, which several customers'
policies (and NIST SP 800-53 AU-11) call for.

- Record period: {first_ts} → {last_ts}
- Events: {count}
- Retention basis: {basis}
- Retain until at least: {retain_until}
- EU AI Act Art. 19 floor: {floor}

EU AI Act Articles 12 and 19 require automatically generated logs to
be kept for at least six months; this declaration uses {days} days
unless the record itself carries a stricter operator policy (a
policy_change event), in which case that policy governs and is named
above.

Honest limit: AgentTrace declares and dates this commitment and makes
any later alteration of the bundle detectable (see VERIFY.md). The
storage enforcement itself — object lock, WORM media, access control
on the archive — is the operator's, by design: the record was always
meant to live in storage the operator owns.
"""


def _retention_text(report: dict) -> str:
    from datetime import datetime, timedelta

    from . import retention as retention_mod
    events = report.get("events") or []
    # Single source of truth: the same fold the CLI reads
    # (agenttrace/retention.py, ci/RETENTION_SPEC.md).
    state = retention_mod.effective_retention(
        events, report.get("anchors_path"))
    if state["configured"]:
        days = state["retention_days"]
        basis = (f"the operator's policy_change event at seq "
                 f"{state['source_seq']} ({days} days"
                 + (", legal hold ON" if state["legal_hold"] else "")
                 + ")")
        floor = retention_mod.floor_comparison(days)
    else:
        days, basis = 183, "the six-month floor (EU AI Act Art. 12/19)"
        floor = ("no retention configured in the record; this "
                 "declaration defaults to the six-month floor")
    stamps = [e.get("ts", "") for e in events if e.get("ts")]
    first_ts = min(stamps) if stamps else "—"
    last_ts = max(stamps) if stamps else "—"
    retain_until = "—"
    try:
        retain_until = (datetime.fromisoformat(last_ts)
                        + timedelta(days=days)).date().isoformat()
    except ValueError:
        pass
    return _RETENTION_MD.format(first_ts=first_ts, last_ts=last_ts,
                                count=report["event_count"], basis=basis,
                                retain_until=retain_until, days=days,
                                floor=floor)


def build_bundle(store_path, anchors_path, witness_path, out_path, *,
                 require_key=None) -> dict:
    """One zip an assessor can keep: record + pack + instructions."""
    report = gather(store_path, anchors_path, witness_path,
                    require_key=require_key)
    anchor = report.get("anchor") or {}
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(store_path, "store.jsonl")
        if anchors_path and Path(anchors_path).exists():
            z.write(anchors_path, "anchors.jsonl")
        if witness_path and Path(witness_path).exists():
            z.write(witness_path, "witness.jsonl")
        z.writestr("evidence-pack.md", render_markdown(report))
        z.writestr("RETENTION.md", _retention_text(report))
        z.writestr("VERIFY.md", _VERIFY_MD.format(
            key_id=anchor.get("key_id", "see anchors.jsonl")))
    return report
