"""Version 3 anchors: Ed25519 signatures + the public witness log.

The HMAC limit this removes: an assessor could not verify an anchor
without the shared secret that also forges them. v3 entries carry
their public key; verification needs no secret anywhere. See
ci/ASYMMETRIC_ANCHOR_SPEC.md.
"""

import json
from pathlib import Path

import pytest

from agenttrace import anchor, merkle, store, witness
from agenttrace.cli import main as cli_main
from agenttrace.schema import new_event

KEY = "test-signing-key-0123456789abcdef"


def _events(n, trace_id="trace-ed"):
    return [new_event(trace_id=trace_id, ts=f"2026-12-15T00:00:0{i}Z",
                      source="ed", agent="ed", type="run_started",
                      payload={"i": i}) for i in range(n)]


def _store(tmp_path, n=3) -> Path:
    path = tmp_path / "store.jsonl"
    store.append_events(path, _events(n))
    return path


@pytest.fixture()
def ed_key():
    return anchor.generate_ed25519_key()


def test_v3_roundtrip_verifies_with_no_secret(tmp_path, ed_key):
    path = _store(tmp_path)
    anchors = tmp_path / "anchors.jsonl"
    entry = anchor.anchor_store(path, anchors, alg="ed25519",
                                ed25519_key=ed_key, environment="test")
    assert entry["version"] == 3 and entry["sig_alg"] == "ed25519"
    assert entry["key_id"] == anchor.ed25519_key_id(ed_key)
    result = anchor.verify_against_anchors(path, anchors)  # no key at all
    assert result.ok


def test_v3_anchor_root_consistency(tmp_path, ed_key):
    path = _store(tmp_path)
    anchors = tmp_path / "anchors.jsonl"
    entry = anchor.anchor_store(path, anchors, alg="ed25519", ed25519_key=ed_key)
    correct_root = entry["merkle_root"]
    hashes = [e["hash"] for e in store.load_events(path)]
    for root, expected_ok in ((merkle.root(hashes[:-1]), False),
                              (correct_root, True)):
        entry["merkle_root"] = root
        entry["signature"] = anchor._sign_ed25519(
            ed_key, anchor._signature_payload(entry))
        anchors.write_text(json.dumps(entry) + "\n", encoding="utf-8")
        assert anchor.verify_anchor_log(anchors).ok
        result = anchor.verify_against_anchors(path, anchors)
        assert result.ok is expected_ok
        if not expected_ok:
            assert "merkle root does not match" in result.detail


def test_v3_first_exact_wrong_root_is_final(tmp_path, ed_key):
    path = _store(tmp_path)
    anchors = tmp_path / "anchors.jsonl"
    entry = anchor.anchor_store(path, anchors, alg="ed25519", ed25519_key=ed_key)
    entry["merkle_root"] = merkle.root(
        [e["hash"] for e in store.load_events(path)][:-1])
    entry["signature"] = anchor._sign_ed25519(
        ed_key, anchor._signature_payload(entry))
    anchors.write_text(json.dumps(entry) + "\n", encoding="utf-8")
    anchor.anchor_store(path, anchors, alg="ed25519", ed25519_key=ed_key)
    assert anchor.verify_anchor_log(anchors).ok
    result = anchor.verify_against_anchors(path, anchors)
    assert not result.ok
    assert "merkle root does not match" in result.detail
    assert result.last_good_anchor == entry


def test_v3_tampered_entry_fails(tmp_path, ed_key):
    path = _store(tmp_path)
    anchors = tmp_path / "anchors.jsonl"
    anchor.anchor_store(path, anchors, alg="ed25519", ed25519_key=ed_key)
    lines = anchors.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[0])
    entry["event_count"] = 999
    lines[0] = json.dumps(entry)
    anchors.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = anchor.verify_anchor_log(anchors)
    assert not result.ok and "signature mismatch" in result.detail


def test_v3_swapped_public_key_fails(tmp_path, ed_key):
    path = _store(tmp_path)
    anchors = tmp_path / "anchors.jsonl"
    anchor.anchor_store(path, anchors, alg="ed25519", ed25519_key=ed_key)
    other = anchor.generate_ed25519_key()
    lines = anchors.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[0])
    entry["public_key"] = anchor.ed25519_public_b64(other)
    entry["key_id"] = anchor.ed25519_key_id(other)
    lines[0] = json.dumps(entry)
    anchors.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = anchor.verify_anchor_log(anchors)
    assert not result.ok  # signature no longer matches the swapped key


def test_mixed_log_hmac_then_ed25519(tmp_path, ed_key):
    path = _store(tmp_path)
    anchors = tmp_path / "anchors.jsonl"
    anchor.anchor_store(path, anchors, KEY)                       # v1 HMAC
    store.append_events(path, _events(2))
    anchor.anchor_store(path, anchors, KEY, alg="ed25519",
                        ed25519_key=ed_key)                       # v3 on top
    assert anchor.verify_anchor_log(anchors, KEY).ok
    no_key = anchor.verify_anchor_log(anchors)                    # no secret
    assert not no_key.ok and "needs the signing key" in no_key.detail
    assert anchor.verify_against_anchors(path, anchors, KEY).ok


def test_ed25519_key_file_roundtrip(tmp_path, ed_key):
    target = tmp_path / "k.pem"
    anchor.save_ed25519_key(ed_key, target)
    assert oct(target.stat().st_mode)[-3:] == "600"
    loaded = anchor.load_ed25519_key(target)
    assert anchor.ed25519_key_id(loaded) == anchor.ed25519_key_id(ed_key)
    with pytest.raises(ValueError, match="overwrite"):
        anchor.save_ed25519_key(ed_key, target)
    assert anchor.load_ed25519_key(tmp_path / "absent.pem") is None


def test_v3_multi_trace_anchor_verifies(tmp_path, ed_key):
    """Regression: a v3 entry over a multi-trace store carries
    trace_ids, not trace_id — the scope reader must see it, or
    anchored verification can never match the head it just signed
    (found live on the 31-trace swarm store)."""
    path = tmp_path / "multi.jsonl"
    store.append_events(path, _events(2, trace_id="trace-a"))
    store.append_events(path, _events(2, trace_id="trace-b"))
    anchors = tmp_path / "anchors.jsonl"
    entry = anchor.anchor_store(path, anchors, alg="ed25519",
                                ed25519_key=ed_key)
    assert entry["version"] == 3 and "trace_ids" in entry
    assert anchor.verify_against_anchors(path, anchors).ok


def test_witness_roundtrip_and_rewrite_detection(tmp_path, ed_key):
    path = _store(tmp_path)
    anchors = tmp_path / "anchors.jsonl"
    anchor.anchor_store(path, anchors, alg="ed25519", ed25519_key=ed_key)
    wpath = tmp_path / "witness.jsonl"
    record = witness.witness_latest(anchors, wpath)
    assert record["sig_alg"] == "ed25519"
    ok, _ = witness.verify_witness(anchors, wpath)
    assert ok
    with pytest.raises(ValueError, match="already witnessed"):
        witness.witness_latest(anchors, wpath)
    # Rewrite history: replace the anchor entry with a forged one.
    forged = json.loads(anchors.read_text(encoding="utf-8").splitlines()[0])
    forged["head"] = "0" * 64
    anchors.write_text(json.dumps(forged) + "\n", encoding="utf-8")
    ok, detail = witness.verify_witness(anchors, wpath)
    assert not ok


def test_cli_anchor_ed25519_and_witness(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("AGENTTRACE_HOME", str(home))
    monkeypatch.delenv("AGENTTRACE_SIGNING_KEY", raising=False)
    assert cli_main(["setup", "--yes", "--store",
                     str(tmp_path / "s.jsonl")]) == 0
    # Setup already anchored with Ed25519 (auto); verify needs no key.
    assert cli_main(["verify"]) == 0
    assert cli_main(["witness"]) == 0
    assert cli_main(["witness", "--verify"]) == 0
    config = json.loads((home / "config.json").read_text(encoding="utf-8"))
    entries = anchor.load_anchor_entries(config["anchors"])
    assert entries[-1]["sig_alg"] == "ed25519"


def test_cli_verify_witness_flag(tmp_path, ed_key, capsys):
    """Backlog 49: `agenttrace verify --witness PATH` cross-checks
    the named witness log — previously the witness path could only
    be derived from the anchors path by convention, so a log held
    under any other name was unreachable from verify. The
    convention-derived log is still checked by default."""
    path = _store(tmp_path)
    anchors = tmp_path / "anchors.jsonl"
    anchor.anchor_store(path, anchors, alg="ed25519", ed25519_key=ed_key)
    # A witness log under a name no convention would find.
    wpath = tmp_path / "published-elsewhere.jsonl"
    witness.witness_latest(anchors, wpath)

    rc = cli_main(["verify", "--store", str(path), "--anchors", str(anchors),
                   "--witness", str(wpath)])
    out = capsys.readouterr().out
    assert rc == 0 and "Witness OK" in out

    # A tampered witness record fails the run at the witness check,
    # after the anchor check itself has passed.
    record = json.loads(wpath.read_text(encoding="utf-8").splitlines()[0])
    record["head"] = "0" * 64
    bad_witness = tmp_path / "bad-witness.jsonl"
    bad_witness.write_text(json.dumps(record) + "\n", encoding="utf-8")
    rc = cli_main(["verify", "--store", str(path), "--anchors", str(anchors),
                   "--witness", str(bad_witness)])
    out = capsys.readouterr().out
    assert rc == 1 and "Witness FAILED" in out

    # An explicit witness path that does not exist is a usage error.
    rc = cli_main(["verify", "--store", str(path), "--anchors", str(anchors),
                   "--witness", str(tmp_path / "nope.jsonl")])
    assert rc == 2

    # Convention default: the log beside the anchors is still found
    # and checked without the flag.
    wpath2 = tmp_path / "anchors.witness.jsonl"
    witness.witness_latest(anchors, wpath2)
    rc = cli_main(["verify", "--store", str(path), "--anchors", str(anchors)])
    out = capsys.readouterr().out
    assert rc == 0 and "Witness OK" in out
