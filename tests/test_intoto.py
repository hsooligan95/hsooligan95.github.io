"""in-toto / DSSE attestation export (agenttrace/intoto.py).

The export's honesty rules are what these tests pin: the subject
digest is the store head as it stands, a tampered store exports
chain_ok False (never a repaired true), DSSE is Ed25519-only with
no silent HMAC fallback, and a flipped payload byte fails
verification. See ci/INTOTO_SPEC.md.
"""

import base64
import json
from pathlib import Path

import pytest

from agenttrace import anchor, intoto, store
from agenttrace.schema import new_event


def _events(n, trace_id="trace-intoto"):
    return [new_event(trace_id=trace_id, ts=f"2026-12-15T00:00:0{i}Z",
                      source="intoto", agent="intoto", type="run_started",
                      payload={"i": i}) for i in range(n)]


def _store(tmp_path, n=3) -> Path:
    path = tmp_path / "store.jsonl"
    store.append_events(path, _events(n))
    return path


@pytest.fixture()
def ed_key():
    return anchor.generate_ed25519_key()


def test_statement_subject_digest_equals_store_head(tmp_path, ed_key):
    path = _store(tmp_path)
    anchors = tmp_path / "anchors.jsonl"
    entry = anchor.anchor_store(path, anchors, alg="ed25519",
                                ed25519_key=ed_key)
    statement = intoto.build_statement(path, anchors)
    head = store.load_events(path)[-1]["hash"]
    assert statement["_type"] == "https://in-toto.io/Statement/v1"
    assert statement["subject"] == [
        {"name": "store.jsonl", "digest": {"sha256": head}}]
    assert statement["predicateType"] == \
        "https://agenttrace.dev/attestation/verification/v1"
    predicate = statement["predicate"]
    assert predicate["chain_ok"] is True
    assert predicate["event_count"] == 3
    assert predicate["head"] == head
    assert predicate["latest_anchor"] == {
        "event_count": entry["event_count"], "head": entry["head"],
        "key_id": entry["key_id"], "sig_alg": "ed25519"}
    assert predicate["merkle_root"] == entry["merkle_root"]
    assert predicate["verifier"] == "agenttrace"
    assert predicate["verified_at"]


def test_statement_without_anchors_reports_null(tmp_path):
    statement = intoto.build_statement(_store(tmp_path))
    assert statement["predicate"]["latest_anchor"] is None
    assert statement["predicate"]["merkle_root"] is None


def test_tampered_store_exports_chain_ok_false(tmp_path):
    path = _store(tmp_path)
    lines = path.read_text(encoding="utf-8").splitlines()
    event = json.loads(lines[1])
    event["payload"]["i"] = 999  # content altered, hashes now stale
    lines[1] = json.dumps(event)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    statement = intoto.build_statement(path)
    assert statement["predicate"]["chain_ok"] is False
    # The subject still names the record exactly as it stands.
    assert statement["subject"][0]["digest"]["sha256"] == \
        json.loads(lines[-1])["hash"]


def test_dsse_roundtrip_with_fresh_key(tmp_path, ed_key):
    statement = intoto.build_statement(_store(tmp_path))
    envelope = intoto.wrap_dsse(statement, key=ed_key)
    assert envelope["payloadType"] == "application/vnd.in-toto+json"
    assert envelope["signatures"][0]["keyid"] == \
        anchor.ed25519_key_id(ed_key)
    payload = base64.b64decode(envelope["payload"])
    assert json.loads(payload) == statement
    assert payload.decode() == store.canonical(statement)
    assert intoto.verify_dsse(envelope)
    # An explicit public key verifies too (and the private key
    # object resolves to the same public key).
    assert intoto.verify_dsse(
        envelope, public_key=anchor.ed25519_public_b64(ed_key))
    assert intoto.verify_dsse(envelope, public_key=ed_key)


def test_dsse_flipped_payload_byte_fails(tmp_path, ed_key):
    statement = intoto.build_statement(_store(tmp_path))
    envelope = intoto.wrap_dsse(statement, key=ed_key)
    raw = bytearray(base64.b64decode(envelope["payload"]))
    raw[len(raw) // 2] ^= 0x01
    envelope["payload"] = base64.b64encode(bytes(raw)).decode()
    assert not intoto.verify_dsse(envelope)


def test_dsse_wrong_explicit_key_fails(tmp_path, ed_key):
    statement = intoto.build_statement(_store(tmp_path))
    envelope = intoto.wrap_dsse(statement, key=ed_key)
    other = anchor.generate_ed25519_key()
    assert not intoto.verify_dsse(
        envelope, public_key=anchor.ed25519_public_b64(other))


def test_dsse_key_file_roundtrip(tmp_path, ed_key):
    key_file = tmp_path / "k.pem"
    anchor.save_ed25519_key(ed_key, key_file)
    statement = intoto.build_statement(_store(tmp_path))
    envelope = intoto.wrap_dsse(statement, key_path=key_file)
    assert intoto.verify_dsse(envelope)


def test_no_key_raises_clean_unsigned_error(tmp_path):
    statement = intoto.build_statement(_store(tmp_path))
    with pytest.raises(ValueError, match="exported unsigned"):
        intoto.wrap_dsse(statement, key_path=tmp_path / "absent.pem")


def test_hmac_string_key_is_rejected_not_used(tmp_path):
    statement = intoto.build_statement(_store(tmp_path))
    with pytest.raises(ValueError, match="Ed25519 only"):
        intoto.wrap_dsse(statement, key="test-signing-key-0123456789")


def test_export_attestation_unsigned_and_signed(tmp_path, ed_key):
    path = _store(tmp_path)
    out = tmp_path / "statement.json"
    summary = intoto.export_attestation(path, out)
    assert summary["signed"] is False and summary["key_id"] is None
    assert summary["chain_ok"] is True and summary["event_count"] == 3
    assert json.loads(out.read_text(encoding="utf-8"))["_type"] == \
        "https://in-toto.io/Statement/v1"

    out2 = tmp_path / "envelope.json"
    summary2 = intoto.export_attestation(path, out2, dsse=True,
                                         key=ed_key)
    assert summary2["signed"] is True
    assert summary2["key_id"] == anchor.ed25519_key_id(ed_key)
    envelope = json.loads(out2.read_text(encoding="utf-8"))
    assert intoto.verify_dsse(envelope)
    # Asking for signed and having no key is an error, not a
    # silently unsigned file.
    with pytest.raises(ValueError, match="exported unsigned"):
        intoto.export_attestation(path, dsse=True,
                                  key_path=tmp_path / "absent.pem")


def test_statement_head_matches_verified_prefix_on_broken_chain(tmp_path):
    """Regression (backlog 44): on a broken chain the predicate
    paired event_count (the E08 verified prefix) with the head of
    the FULL file — two different prefixes in one statement. The
    predicate head is now the verified prefix's head; the subject
    digest still names the record as it stands."""
    path = _store(tmp_path, 3)
    events = store.load_events(path)
    lines = path.read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[1])
    row["payload"]["i"] = 999  # alter history, keep the stored hash
    lines[1] = json.dumps(row)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    statement = intoto.build_statement(path)
    predicate = statement["predicate"]
    assert predicate["chain_ok"] is False
    assert predicate["event_count"] == 1
    assert predicate["head"] == events[0]["hash"]
    assert statement["subject"][0]["digest"]["sha256"] == events[-1]["hash"]
