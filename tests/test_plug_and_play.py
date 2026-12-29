"""Plug-and-play kit: drop-in emitter, generic drop ingest, wrapper.

These are the integration paths a project with NO AgentTrace wiring
uses -- the tests prove each one end-to-end against a real store and
require the chain to verify after every path.
"""

import json
import subprocess
import sys
from pathlib import Path

from agenttrace import emit as emit_mod
from agenttrace import ingest, store


def test_emit_drop_mode_and_ingest(tmp_path, monkeypatch):
    drop = tmp_path / "drop.jsonl"
    monkeypatch.setenv("AGENTTRACE_DROP", str(drop))
    monkeypatch.delenv("AGENTTRACE_STORE", raising=False)
    monkeypatch.setenv("AGENTTRACE_TRACE_ID", "trace-test-1")
    monkeypatch.setenv("AGENTTRACE_SOURCE", "music-maker")
    assert emit_mod.emit("score_computed", {"score": 0.9}) is True
    events = ingest.ingest_drop(drop)
    assert len(events) == 1
    assert events[0]["trace_id"] == "trace-test-1"
    assert events[0]["source"] == "music-maker"
    assert events[0]["payload"] == {"score": 0.9}
    target = tmp_path / "store.jsonl"
    store.append_events(target, events)
    assert store.verify(target).ok


def test_emit_noop_without_env(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTTRACE_STORE", raising=False)
    monkeypatch.delenv("AGENTTRACE_DROP", raising=False)
    assert emit_mod.emit("anything", {}) is False


def test_ingest_drop_loose_lines_get_defaults(tmp_path):
    drop = tmp_path / "loose.jsonl"
    drop.write_text(
        json.dumps({"type": "note", "text": "hello"}) + "\n"
        + json.dumps({"type": "decision_record", "kind": "decision_record",
                      "payload": {"choice": "ship"}, "extra": 1}) + "\n",
        encoding="utf-8")
    events = ingest.ingest_drop(drop, trace_id="trace-loose",
                                source="music-maker")
    assert [e["trace_id"] for e in events] == ["trace-loose"] * 2
    assert events[0]["payload"] == {"text": "hello"}
    assert events[1]["payload"] == {"choice": "ship", "extra": 1}
    assert events[1]["kind"] == "decision_record"


def test_wrapper_runs_any_command_as_traced_run(tmp_path):
    target = tmp_path / "store.jsonl"
    child = (
        "import json, os;"
        "line = json.dumps({'type': 'child_event', 'payload': {'ok': True}});"
        "open(os.environ['AGENTTRACE_DROP'], 'a').write(line + '\\n');"
        "print('child ran')"
    )
    proc = subprocess.run(
        [sys.executable, "-m", "agenttrace.run",
         "--store", str(target), "--source", "music-maker",
         "--capture-output", "--",
         sys.executable, "-c", child],
        capture_output=True, text=True,
        cwd=Path(__file__).resolve().parent.parent)
    assert proc.returncode == 0, proc.stderr
    assert "trace_id=trace-music-maker-" in proc.stdout
    assert "chain_ok=True" in proc.stdout
    result = store.verify(target)
    assert result.ok
    types = [e["type"] for e in store.load_events(target)]
    assert types[0] == "run_started"
    assert "child_event" in types
    assert "stdout_line" in types
    assert types[-1] == "run_finished"
    finished = store.load_events(target)[-1]
    assert finished["payload"]["exit_code"] == 0
    assert finished["payload"]["duration_s"] >= 0


def test_wrapper_captures_stdout_in_full_beyond_500_lines(tmp_path):
    # Regression: --capture-output once sliced stdout at 500 lines and
    # dropped the rest silently. A run's output is evidence: every
    # line must land in the store, including line 501 and beyond.
    target = tmp_path / "store.jsonl"
    child = "for i in range(1, 651): print(f'line-{i}')"
    proc = subprocess.run(
        [sys.executable, "-m", "agenttrace.run",
         "--store", str(target), "--source", "chatty",
         "--capture-output", "--",
         sys.executable, "-c", child],
        capture_output=True, text=True,
        cwd=Path(__file__).resolve().parent.parent)
    assert proc.returncode == 0, proc.stderr
    assert store.verify(target).ok
    lines = [e["payload"]["line"] for e in store.load_events(target)
             if e["type"] == "stdout_line"]
    assert len(lines) == 650
    assert lines[0] == "line-1"
    assert lines[500] == "line-501"
    assert lines[-1] == "line-650"


def test_ingest_drop_sorts_out_of_order_timestamps(tmp_path):
    # Concurrent writers append in completion order, not time order:
    # the batch must land in true time order.
    drop = tmp_path / "concurrent.jsonl"
    drop.write_text(
        '{"type": "third", "ts": "2026-11-25T10:00:03+00:00", "payload": {}}\n'
        '{"type": "first", "ts": "2026-11-25T10:00:01+00:00", "payload": {}}\n'
        '{"type": "second", "ts": "2026-11-25T10:00:02+00:00", "payload": {}}\n',
        encoding="utf-8")
    events = ingest.ingest_drop(drop, trace_id="trace-ordered",
                                source="concurrent")
    assert [e["type"] for e in events] == ["first", "second", "third"]


def test_ingest_drop_keeps_file_order_for_equal_timestamps(tmp_path):
    drop = tmp_path / "equal.jsonl"
    drop.write_text(
        '{"type": "a", "ts": "2026-11-25T10:00:01+00:00", "payload": {}}\n'
        '{"type": "b", "ts": "2026-11-25T10:00:01+00:00", "payload": {}}\n'
        '{"type": "c", "ts": "2026-11-25T10:00:01+00:00", "payload": {}}\n',
        encoding="utf-8")
    events = ingest.ingest_drop(drop, trace_id="trace-equal", source="s")
    assert [e["type"] for e in events] == ["a", "b", "c"]
    # Idempotency is index-based and unaffected by the sort.
    target = tmp_path / "store.jsonl"
    added, skipped = ingest.ingest_drop_into_store(target, drop,
                                                   trace_id="trace-equal",
                                                   source="s")
    assert (added, skipped) == (3, 0)
    added, skipped = ingest.ingest_drop_into_store(target, drop,
                                                   trace_id="trace-equal",
                                                   source="s")
    assert (added, skipped) == (0, 3)


def test_wrapper_captures_stderr_when_asked(tmp_path):
    target = tmp_path / "store.jsonl"
    child = ("import sys; print('to-out'); "
             "print('to-err-1', file=sys.stderr); "
             "print('to-err-2', file=sys.stderr); sys.exit(3)")
    proc = subprocess.run(
        [sys.executable, "-m", "agenttrace.run",
         "--store", str(target), "--source", "noisy",
         "--capture-output", "--capture-stderr", "--",
         sys.executable, "-c", child],
        capture_output=True, text=True,
        cwd=Path(__file__).resolve().parent.parent)
    assert proc.returncode == 3  # child's exit code passes through
    assert "to-err-1" in proc.stderr  # captured stream is echoed back
    assert store.verify(target).ok
    events = store.load_events(target)
    assert [e["payload"]["line"] for e in events
            if e["type"] == "stdout_line"] == ["to-out"]
    assert [e["payload"]["line"] for e in events
            if e["type"] == "stderr_line"] == ["to-err-1", "to-err-2"]


def test_wrapper_leaves_stderr_unrecorded_by_default(tmp_path):
    target = tmp_path / "store.jsonl"
    child = "import sys; print('oops', file=sys.stderr)"
    proc = subprocess.run(
        [sys.executable, "-m", "agenttrace.run",
         "--store", str(target), "--source", "quiet",
         "--", sys.executable, "-c", child],
        capture_output=True, text=True,
        cwd=Path(__file__).resolve().parent.parent)
    assert proc.returncode == 0, proc.stderr
    assert not [e for e in store.load_events(target)
                if e["type"] == "stderr_line"]


def test_wrapper_propagates_child_exit_code(tmp_path):
    target = tmp_path / "store.jsonl"
    proc = subprocess.run(
        [sys.executable, "-m", "agenttrace.run",
         "--store", str(target), "--source", "demo", "--",
         sys.executable, "-c", "raise SystemExit(3)"],
        capture_output=True, text=True,
        cwd=Path(__file__).resolve().parent.parent)
    assert proc.returncode == 3
    assert store.verify(target).ok


def test_drop_ingest_of_stored_event_line_strips_store_fields(tmp_path):
    """Regression (backlog 45): feeding a stored event line back
    through the drop ingestor folded the old store's seq /
    prev_hash / hash into the new event's payload (generic branch)
    or carried them as the new event's own fields (full-event
    branch) — a stale hash a reader could mistake for the new
    event's identity. Both branches now strip store fields, the
    same strip erasure.append_subject_event performs."""
    from agenttrace import store as store_mod
    from agenttrace.schema import new_event

    src = tmp_path / "src.jsonl"
    store_mod.append_events(src, [new_event(
        trace_id="trace-drop", ts="2026-12-29T00:00:00Z", source="s",
        agent="a", type="probe", payload={"secret": "payload"})])
    stored_line = src.read_text(encoding="utf-8").splitlines()[0]
    stored = json.loads(stored_line)
    assert {"seq", "prev_hash", "hash"} <= set(stored)

    # Generic branch: the stored line minus a core key (instance).
    generic = dict(stored)
    generic.pop("instance", None)
    drop = tmp_path / "drop.jsonl"
    drop.write_text(json.dumps(generic) + "\n", encoding="utf-8")
    events = ingest.ingest_drop(drop)
    assert len(events) == 1
    for field in ("seq", "prev_hash", "hash"):
        assert field not in events[0]["payload"]
    assert events[0]["payload"]["secret"] == "payload"

    # Full-event branch: every core key present, store fields ride
    # along — they are stripped from the event itself.
    drop.write_text(stored_line + "\n", encoding="utf-8")
    events = ingest.ingest_drop(drop)
    assert len(events) == 1
    for field in ("seq", "prev_hash", "hash"):
        assert field not in events[0]
    assert events[0]["payload"] == {"secret": "payload"}

    # And the stripped event seals into a fresh store cleanly.
    out = tmp_path / "out.jsonl"
    added, _ = ingest.ingest_drop_into_store(out, drop)
    assert added == 1
    assert store_mod.verify(out).ok
