"""Evidence pack + bundle: the pack is generated from a verification
run, so a tampered record can only ever produce a NOT VERIFIED pack.
"""
import json
import shutil
import subprocess
import zipfile

import pytest

from agenttrace import anchor, evidence, store
from agenttrace.cli import main
from agenttrace.schema import new_event

KEY = "test-signing-key-not-a-real-secret"

node = shutil.which("node")
needs_node = pytest.mark.skipif(
    node is None,
    reason="node not installed on this machine: the HTML pack's "
           "embedded JS verifier cannot execute headlessly here")

# Minimal DOM stub: just enough for the pack's embedded verifier
# (_JS_VERIFIER in agenttrace/evidence.py) to run under Node and print
# its verdict. The blobs and the verifier script are extracted from the
# generated pack itself, so the code under test is the shipped code.
_NODE_HARNESS = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
function blob(id) {
  const m = html.match(new RegExp('id="' + id + '">([\\s\\S]*?)</script>'));
  if (!m) { console.error("missing blob " + id); process.exit(2); }
  return m[1];
}
const els = {};
function el(id) {
  if (!els[id]) els[id] = {
    textContent: "", innerHTML: "", className: "", children: [],
    appendChild(c) { this.children.push(c); },
    addEventListener() {}
  };
  return els[id];
}
el("at-events").textContent = blob("at-events");
el("at-anchors").textContent = blob("at-anchors");
el("at-witness").textContent = blob("at-witness");
global.document = {
  getElementById: el,
  createElement: () => ({ textContent: "", className: "" })
};
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
eval(scripts[scripts.length - 1]);
const t0 = Date.now();
(function poll() {
  const v = el("at-verdict").textContent;
  if (v && v.indexOf("BROWSER VERDICT") === 0) { console.log(v); process.exit(0); }
  if (Date.now() - t0 > 60000) { console.error("timeout, verdict=" + v); process.exit(3); }
  setTimeout(poll, 100);
})();
"""


def _events(n=3, trace_id="trace-ev"):
    evs = [new_event(trace_id=trace_id, ts=f"2026-11-21T00:00:0{i}Z",
                     source="agent-canary", agent="agent-canary",
                     type="run_started", payload={"i": i}) for i in range(n)]
    evs.append(new_event(trace_id=trace_id, ts="2026-11-21T00:01:00Z",
                         source="agent-canary", agent="agent-canary",
                         type="run_finished", payload={"exit_code": 0}))
    return evs


def _anchored_store(tmp_path):
    s = tmp_path / "store.jsonl"
    a = tmp_path / "anchors.jsonl"
    store.append_events(s, _events())
    anchor.anchor_store(s, a, KEY, environment="test")
    return s, a


def test_pack_verified(tmp_path):
    s, a = _anchored_store(tmp_path)
    report = evidence.gather(s, a, key=KEY)
    assert evidence.verified(report)
    pack = evidence.render_markdown(report)
    assert "Verdict: VERIFIED" in pack
    assert "EU AI Act Art. 12" in pack
    assert "AU-9" in pack
    assert "Failed runs" in pack
    assert "None — every recorded run" in pack


def test_pack_names_failed_runs(tmp_path):
    s = tmp_path / "store.jsonl"
    evs = _events()
    evs.append(new_event(trace_id="trace-ev", ts="2026-11-21T00:02:00Z",
                         source="agent-canary", agent="agent-canary",
                         type="run_finished", payload={"exit_code": 3}))
    store.append_events(s, evs)
    pack = evidence.render_markdown(evidence.gather(s))
    assert "| 3 |" in pack  # the exit code, in the failed-runs table


def test_tampered_store_only_produces_not_verified(tmp_path):
    s, a = _anchored_store(tmp_path)
    lines = s.read_text().splitlines()
    lines[1] = lines[1].replace('"i": 1', '"i": 99')
    s.write_text("\n".join(lines) + "\n")
    report = evidence.gather(s, a, key=KEY)
    assert not evidence.verified(report)
    pack = evidence.render_markdown(report)
    assert "NOT VERIFIED" in pack
    assert "no inventory follows" in pack


def test_cli_evidence_exit_codes(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("AGENTTRACE_SIGNING_KEY", KEY)
    s, a = _anchored_store(tmp_path)
    out = tmp_path / "pack.md"
    rc = main(["evidence", "--store", str(s), "--anchors", str(a),
               "--out", str(out)])
    assert rc == 0
    assert "Verdict: VERIFIED" in out.read_text()
    lines = s.read_text().splitlines()
    lines[0] = lines[0].replace('"i": 0', '"i": 42')
    s.write_text("\n".join(lines) + "\n")
    rc = main(["evidence", "--store", str(s), "--anchors", str(a),
               "--out", str(out)])
    assert rc == 1
    assert "NOT VERIFIED" in out.read_text()


def test_extension_state_is_verified_with_the_tail_declared(tmp_path):
    s, a = _anchored_store(tmp_path)
    store.append_events(s, _events(2, trace_id="trace-ev"))
    report = evidence.gather(s, a, key=KEY)
    assert report["anchor_state"] == "extension"
    assert evidence.verified(report)
    pack = evidence.render_markdown(report)
    assert "anchored through event 4 of 7" in pack
    assert "not yet signed" in pack


def test_pack_reports_cost_and_redaction_evidence(tmp_path):
    s = tmp_path / "store.jsonl"
    evs = _events()
    evs.append(new_event(trace_id="trace-ev", ts="2026-11-21T00:03:00Z",
                         source="agent-canary", agent="agent-canary",
                         type="llm_call",
                         payload={"cost_usd": 1.25, "total_tokens": 900,
                                  "note": "card [REDACTED:CARD] used"}))
    store.append_events(s, evs)
    pack = evidence.render_markdown(evidence.gather(s))
    assert "$1.25" in pack
    assert "fired 1 time(s)" in pack


def test_html_pack_embeds_record_and_verifier(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTTRACE_SIGNING_KEY", KEY)
    s, a = _anchored_store(tmp_path)
    out = tmp_path / "pack.html"
    rc = main(["evidence", "--store", str(s), "--anchors", str(a),
               "--format", "html", "--out", str(out)])
    assert rc == 0
    html = out.read_text()
    assert 'id="at-events"' in html and 'id="at-anchors"' in html
    assert "runVerification" in html
    assert "BROWSER VERDICT" in html
    assert "GENERATOR'S VERDICT" in html


@needs_node
def test_html_pack_browser_verifier_handles_whole_number_floats(
        tmp_path, monkeypatch):
    """Regression (2026-12-29): a payload whole-number float (2.0)
    hashed as "2.0" by Python's canonical JSON but as "2" by the pack's
    embedded JS canonicaliser, so the browser verdict disagreed with
    the CLI on a valid record (full swarm record, seq 3668). The
    embedded verifier must now reach VERIFIED on such a record, in
    agreement with the Python verifier."""
    monkeypatch.setenv("AGENTTRACE_SIGNING_KEY", KEY)
    s = tmp_path / "store.jsonl"
    a = tmp_path / "anchors.jsonl"
    evs = _events()
    evs.append(new_event(trace_id="trace-ev", ts="2026-11-21T00:04:00Z",
                         source="agent-canary", agent="agent-canary",
                         type="run_finished",
                         payload={"duration_s": 2.0, "tiny_s": 1e-07,
                                  "partial_s": 2.5, "retries": 2}))
    store.append_events(s, evs)
    anchor.anchor_store(s, a, KEY, environment="test")
    # Python side: the record is valid and 2.0 canonicalises as "2.0".
    report = evidence.gather(s, a, key=KEY)
    assert evidence.verified(report)
    stored = json.loads(s.read_text().splitlines()[-1])
    assert '"duration_s":2.0' in store.canonical(stored)
    out = tmp_path / "pack.html"
    rc = main(["evidence", "--store", str(s), "--anchors", str(a),
               "--format", "html", "--out", str(out)])
    assert rc == 0
    harness = tmp_path / "run_pack_verifier.js"
    harness.write_text(_NODE_HARNESS)
    run = subprocess.run([node, str(harness), str(out)],
                         capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "BROWSER VERDICT: VERIFIED" in run.stdout
    assert "NOT VERIFIED" not in run.stdout


def test_bundle_contents(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTTRACE_SIGNING_KEY", KEY)
    s, a = _anchored_store(tmp_path)
    z = tmp_path / "bundle.zip"
    rc = main(["bundle", "--store", str(s), "--anchors", str(a),
               "--out", str(z)])
    assert rc == 0
    with zipfile.ZipFile(z) as zf:
        names = set(zf.namelist())
        assert {"store.jsonl", "anchors.jsonl", "evidence-pack.md",
                "VERIFY.md", "RETENTION.md"} <= names
        retention = zf.read("RETENTION.md").decode()
        assert "Retain until at least" in retention
        assert "Verdict: VERIFIED" in zf.read("evidence-pack.md").decode()
        verify_md = zf.read("VERIFY.md").decode()
        assert "agenttrace verify" in verify_md


# Extended harness: like _NODE_HARNESS but also prints the rendered
# check rows, so a test can assert on the chain row's detail text.
_NODE_HARNESS_ROWS = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
function blob(id) {
  const m = html.match(new RegExp('id="' + id + '">([\\s\\S]*?)</script>'));
  if (!m) { console.error("missing blob " + id); process.exit(2); }
  return m[1];
}
const els = {};
function el(id) {
  if (!els[id]) els[id] = {
    textContent: "", innerHTML: "", className: "", children: [],
    appendChild(c) { this.children.push(c); },
    addEventListener() {}
  };
  return els[id];
}
el("at-events").textContent = blob("at-events");
el("at-anchors").textContent = blob("at-anchors");
el("at-witness").textContent = blob("at-witness");
global.document = {
  getElementById: el,
  createElement: () => ({ textContent: "", className: "" })
};
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
eval(scripts[scripts.length - 1]);
const t0 = Date.now();
(function poll() {
  const v = el("at-verdict").textContent;
  if (v && v.indexOf("BROWSER VERDICT") === 0) {
    console.log(v);
    for (const li of el("at-checks").children) console.log("ROW: " + li.textContent);
    process.exit(0);
  }
  if (Date.now() - t0 > 60000) { console.error("timeout, verdict=" + v); process.exit(3); }
  setTimeout(poll, 100);
})();
"""


def _events40():
    evs = []
    for i in range(40):
        ts = f"2026-11-21T00:{i // 60:02d}:{i % 60:02d}Z"
        evs.append(new_event(trace_id="trace-ev", ts=ts,
                             source="agent-canary", agent="agent-canary",
                             type=f"e{i}", payload={"i": i}))
    return evs


@needs_node
def test_html_pack_browser_verifier_count_matches_e08(tmp_path, monkeypatch):
    """FORMAT.md E08 in the pack's embedded JS verifier: on chain
    failure the chain row must report how far verification got (the
    preceding valid events), as the Python and TS verifiers do in
    their result count. Regression (2026-12-29): the JS verifier
    reported only "hash mismatch at seq 10" with no count, while the
    Python reference returned the full length (40) — the two
    disagreed with E08 in opposite directions."""
    monkeypatch.setenv("AGENTTRACE_SIGNING_KEY", KEY)
    s = tmp_path / "store.jsonl"
    a = tmp_path / "anchors.jsonl"
    store.append_events(s, _events40())
    anchor.anchor_store(s, a, KEY, environment="test")
    out = tmp_path / "pack.html"
    rc = main(["evidence", "--store", str(s), "--anchors", str(a),
               "--format", "html", "--out", str(out)])
    assert rc == 0
    harness = tmp_path / "run_pack_verifier_rows.js"
    harness.write_text(_NODE_HARNESS_ROWS)

    run = subprocess.run([node, str(harness), str(out)],
                         capture_output=True, text=True, timeout=90)
    assert run.returncode == 0, run.stderr
    assert "BROWSER VERDICT: VERIFIED" in run.stdout
    assert "40 events, every hash recomputed in this browser" in run.stdout

    # Mutate seq 10 inside the pack's embedded copy of the record.
    import re
    html = out.read_text()
    m = re.search(r'id="at-events">([\s\S]*?)</script>', html)
    evs = json.loads(m.group(1))
    evs[9]["payload"]["i"] = 999
    out.write_text(html[:m.start(1)] + json.dumps(evs) + html[m.end(1):])
    run = subprocess.run([node, str(harness), str(out)],
                         capture_output=True, text=True, timeout=90)
    assert run.returncode == 0, run.stderr
    assert "BROWSER VERDICT: NOT VERIFIED" in run.stdout
    assert "hash mismatch at seq 10" in run.stdout
    assert "9 events verified before it" in run.stdout


# Harness variant that reports whatever the verdict element ends up
# holding — including the could-not-run refusal text — rather than
# polling only for a BROWSER VERDICT line.
_NODE_HARNESS_ANY = _NODE_HARNESS.replace(
    'if (v && v.indexOf("BROWSER VERDICT") === 0) { console.log(v); process.exit(0); }',
    'if (v) { console.log(v); process.exit(0); }')


def _pack_for_payloads(tmp_path, monkeypatch, payloads):
    monkeypatch.setenv("AGENTTRACE_SIGNING_KEY", KEY)
    s = tmp_path / "store.jsonl"
    a = tmp_path / "anchors.jsonl"
    evs = [new_event(trace_id="trace-ev", ts=f"2026-11-21T00:00:0{i}Z",
                     source="agent-canary", agent="agent-canary",
                     type="probe", payload=p)
           for i, p in enumerate(payloads)]
    store.append_events(s, evs)
    anchor.anchor_store(s, a, KEY, environment="test")
    out = tmp_path / "pack.html"
    rc = main(["evidence", "--store", str(s), "--anchors", str(a),
               "--format", "html", "--out", str(out)])
    assert rc == 0
    return out


def _browser_verdict(tmp_path, out, harness_text=_NODE_HARNESS):
    harness = tmp_path / "run_pack_verifier_any.js"
    harness.write_text(harness_text)
    run = subprocess.run([node, str(harness), str(out)],
                         capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stdout + run.stderr
    return run.stdout


@needs_node
def test_html_pack_browser_verifier_handles_big_integers(
        tmp_path, monkeypatch):
    """Regression (backlog 38): integers beyond the IEEE-754 safe
    range (2^53) were rounded by the pack JS verifier's Number()
    parse before canonicalisation, so a valid record carrying a
    64-bit ID or a nanosecond epoch verified everywhere except in
    the assessor's browser. parsePy now carries such integers as
    exact decimal text."""
    out = _pack_for_payloads(tmp_path, monkeypatch, [
        {"v": 2**53 + 1}, {"v": 2**63 - 1}, {"v": 2**63},
        {"v": -(2**63)}, {"v": 10**30}])
    verdict = _browser_verdict(tmp_path, out)
    assert "BROWSER VERDICT: VERIFIED" in verdict
    assert "NOT VERIFIED" not in verdict


@needs_node
def test_html_pack_browser_verifier_key_order_and_del(
        tmp_path, monkeypatch):
    """Regression (backlog 40/41): the pack JS sorted object keys in
    UTF-16 code-unit order instead of FORMAT.md §1 code-point order
    (astral keys sorted before U+E000-U+FFFF keys), and its
    canonical bytes left U+007F unescaped where Python's
    ensure_ascii escapes it. Both falsely failed valid records."""
    out = _pack_for_payloads(tmp_path, monkeypatch, [
        {"\uffff": 1, "\U00010000": 2},
        {"\ue000": 1, "\U0001F600": 2},
        {"v": "a\x7fb"}, {"a\x7fb": 1}])
    verdict = _browser_verdict(tmp_path, out)
    assert "BROWSER VERDICT: VERIFIED" in verdict
    assert "NOT VERIFIED" not in verdict


@needs_node
def test_html_pack_browser_verifier_refuses_duplicate_keys(
        tmp_path, monkeypatch):
    """Regression (backlog 39): a pack whose embedded record text
    carries a duplicated key displayed VERIFIED (last value wins,
    silently) while both reference parsers refuse the record
    outright. The browser verifier must refuse it too."""
    out = _pack_for_payloads(tmp_path, monkeypatch, [{"x": 2}])
    import re
    html = out.read_text()
    m = re.search(r'id="at-events">([\s\S]*?)</script>', html)
    blob = m.group(1)
    assert '"x": 2' in blob
    blob = blob.replace('"x": 2', '"x": 1, "x": 2', 1)
    out.write_text(html[:m.start(1)] + blob + html[m.end(1):])
    verdict = _browser_verdict(tmp_path, out, _NODE_HARNESS_ANY)
    assert "duplicate JSON key" in verdict
    assert "VERIFIED" not in verdict


def test_pack_negative_cost_line_is_surfaced_not_totaled(tmp_path):
    """Regression (backlog 46): the pack's loose cost inventory
    totaled a negative cost line ($-5.00) that the sealed cost
    contract refuses outright (FORMAT.md §10). The inventory now
    surfaces negative lines instead of letting one shrink a total."""
    s = tmp_path / "store.jsonl"
    evs = _events()
    evs.append(new_event(trace_id="trace-ev", ts="2026-11-21T00:03:00Z",
                         source="agent-canary", agent="agent-canary",
                         type="llm_call", payload={"cost_usd": 3.0}))
    evs.append(new_event(trace_id="trace-ev", ts="2026-11-21T00:04:00Z",
                         source="agent-canary", agent="agent-canary",
                         type="llm_call", payload={"cost_usd": -5}))
    store.append_events(s, evs)
    pack = evidence.render_markdown(evidence.gather(s))
    assert "Recorded cost: $3.00 total" in pack
    assert "$-5.00" not in pack and "$-2.00" not in pack
    assert "Negative cost: 1 line(s)" in pack
    assert "NOT totaled" in pack
