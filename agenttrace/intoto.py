"""in-toto attestation export: the verification verdict, in the
dialect supply-chain tooling speaks.

`attest.py` records statements ABOUT the record IN the record. This
module is the opposite direction: it exports the record's current
verification state as an in-toto Statement v1, optionally wrapped in
a DSSE envelope signed with the record's Ed25519 key.

The honesty rules (ci/INTOTO_SPEC.md) are the point:

* `predicate.chain_ok` is whatever live verification returns. A
  broken record exports a statement saying so — never a repaired
  or rounded-up `true`.
* Signing is Ed25519 only. With no Ed25519 key available the DSSE
  wrap raises a clean error saying the statement must be exported
  unsigned; it never falls back to the HMAC signing key, which an
  assessor could not verify and which would silently change the
  trust model.
* Unsigned output is labelled unsigned (the export summary's
  `signed` field, and the bare Statement shape — no envelope).
"""

from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from pathlib import Path

from . import anchor as anchor_mod
from . import config as config_mod
from . import store as store_mod

STATEMENT_TYPE = "https://in-toto.io/Statement/v1"
PREDICATE_TYPE = "https://agenttrace.dev/attestation/verification/v1"
PAYLOAD_TYPE = "application/vnd.in-toto+json"
VERIFIER = "agenttrace"


def build_statement(store, anchors=None) -> dict:
    """An in-toto Statement v1 over the store's current head.

    Verification runs live, here: `chain_ok` and `event_count` are
    exactly what store.verify() returns for the file as it stands,
    and the subject digest is the last event's hash (the genesis
    value for an empty store) — the record named as-is, verified
    or not. The predicate's `head` is the head of the SAME prefix
    `event_count` counts: on a broken chain that is the last
    verified event's hash (the genesis value when none verified),
    never a later event the verifier did not reach — the two
    fields must describe one prefix, not two. `anchors` is the
    optional anchor log path; the newest anchor entry (and its
    Merkle root, when it carries one) is reported, never judged —
    anchor verification stays with
    anchor.verify_against_anchors / the evidence pack.
    """
    store = Path(store)
    result = store_mod.verify(store)
    events = store_mod.load_events(store)
    head = events[-1]["hash"] if events else store_mod.GENESIS
    verified_head = (events[result.count - 1]["hash"] if result.count
                     else store_mod.GENESIS)
    latest_anchor = None
    merkle_root = None
    if anchors is not None:
        entries = [e for e in anchor_mod.load_anchor_entries(anchors)
                   if e.get("kind") == "anchor"]
        if entries:
            latest = entries[-1]
            latest_anchor = {
                "event_count": latest.get("event_count"),
                "head": latest.get("head"),
                "key_id": latest.get("key_id"),
                "sig_alg": latest.get("sig_alg", "hmac"),
            }
            merkle_root = latest.get("merkle_root")
    return {
        "_type": STATEMENT_TYPE,
        "subject": [{"name": store.name,
                     "digest": {"sha256": head}}],
        "predicateType": PREDICATE_TYPE,
        "predicate": {
            "chain_ok": result.ok,
            "event_count": result.count,
            "head": verified_head,
            "latest_anchor": latest_anchor,
            "merkle_root": merkle_root,
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "verifier": VERIFIER,
        },
    }


def _pae(payload_type: str, payload: bytes) -> bytes:
    """DSSE pre-auth-encoding: "DSSEv1" SP len(type) SP type SP
    len(payload) SP payload, lengths as decimal ASCII byte counts."""
    return (b"DSSEv1 " + str(len(payload_type)).encode() + b" "
            + payload_type.encode() + b" "
            + str(len(payload)).encode() + b" " + payload)


def _resolve_key(key_path=None, key=None):
    """The Ed25519 private key to sign with, or the clean unsigned
    error. A string key is the HMAC secret — rejected by name, never
    used: DSSE here is Ed25519 only."""
    Ed25519PrivateKey, _ = anchor_mod._ed25519()
    if key is not None:
        if not isinstance(key, Ed25519PrivateKey):
            raise ValueError(
                "DSSE signing is Ed25519 only: the key given is not "
                "an Ed25519 private key (an HMAC signing key cannot "
                "sign a DSSE envelope an assessor can verify) — "
                "export the statement unsigned instead")
        return key
    path = (Path(key_path) if key_path is not None
            else config_mod.ed25519_key_path())
    private_key = anchor_mod.load_ed25519_key(path)
    if private_key is None:
        raise ValueError(
            f"no Ed25519 key available at {path}: the statement "
            "must be exported unsigned (DSSE signing never falls "
            "back to the HMAC signing key)")
    return private_key


def wrap_dsse(statement: dict, *, key_path=None, key=None) -> dict:
    """Wrap a statement in a DSSE envelope, Ed25519-signed over the
    DSSE PAE of the canonical-JSON payload. Raises ValueError when
    no Ed25519 key is available — see the module docstring."""
    private_key = _resolve_key(key_path, key)
    payload = store_mod.canonical(statement).encode()
    signature = private_key.sign(_pae(PAYLOAD_TYPE, payload))
    return {
        "payloadType": PAYLOAD_TYPE,
        "payload": base64.b64encode(payload).decode(),
        "signatures": [{
            "keyid": anchor_mod.ed25519_key_id(private_key),
            "sig": base64.b64encode(signature).decode(),
            # Carried like an anchor v3 entry's public_key, so the
            # envelope verifies with no secret and no key store;
            # verify_dsse pins it against the keyid fingerprint.
            "public_key": anchor_mod.ed25519_public_b64(private_key),
        }],
    }


def _public_key_bytes(public_key) -> bytes:
    """Raw public key bytes from a key object (private or public)
    or a base64 string of the raw bytes."""
    if isinstance(public_key, str):
        return base64.b64decode(public_key)
    from cryptography.hazmat.primitives import serialization
    if hasattr(public_key, "public_key"):
        public_key = public_key.public_key()
    return public_key.public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def verify_dsse(envelope: dict, public_key=None) -> bool:
    """Verify a DSSE envelope produced by wrap_dsse.

    Key resolution (documented choice, mirroring anchor.py's v3
    entries): an explicit `public_key` (Ed25519 key object or base64
    of the raw public bytes) wins; otherwise the public key embedded
    in the signature entry is used. Either way the resolved key's
    fingerprint must equal the entry's keyid — a substituted key
    fails. Returns False for any malformed envelope, payload, key,
    or signature; a missing `cryptography` package raises the clean
    ValueError from anchor._ed25519(), as elsewhere.
    """
    import hashlib

    _, Ed25519PublicKey = anchor_mod._ed25519()
    from cryptography.exceptions import InvalidSignature
    try:
        if envelope.get("payloadType") != PAYLOAD_TYPE:
            return False
        payload = base64.b64decode(envelope["payload"], validate=True)
        entry = envelope["signatures"][0]
        signature = base64.b64decode(entry["sig"], validate=True)
        key_source = (public_key if public_key is not None
                      else entry.get("public_key"))
        if key_source is None:
            return False
        raw = _public_key_bytes(key_source)
        if hashlib.sha256(raw).hexdigest()[:16] != entry.get("keyid"):
            return False
        Ed25519PublicKey.from_public_bytes(raw).verify(
            signature, _pae(envelope["payloadType"], payload))
    except (InvalidSignature, ValueError, KeyError, IndexError,
            TypeError, AttributeError):
        return False
    return True


def export_attestation(store, out=None, *, dsse=False, anchors=None,
                       key_path=None, key=None) -> dict:
    """Build the statement for `store` and return a summary dict.

    With dsse=True the document is the signed DSSE envelope (and the
    no-key ValueError propagates — a caller who asked for a signed
    export must learn it cannot have one, not receive an unsigned
    file labelled as the signed run). With dsse=False the document
    is the bare statement and the summary says `signed: False`.
    `out`, when given, receives the document as JSON.
    """
    statement = build_statement(store, anchors)
    document = statement
    signed = False
    key_id = None
    if dsse:
        document = wrap_dsse(statement, key_path=key_path, key=key)
        signed = True
        key_id = document["signatures"][0]["keyid"]
    if out is not None:
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(document, indent=2) + "\n",
                       encoding="utf-8")
    predicate = statement["predicate"]
    return {
        "out": str(out) if out is not None else None,
        "signed": signed,
        "key_id": key_id,
        "chain_ok": predicate["chain_ok"],
        "event_count": predicate["event_count"],
        "head": predicate["head"],
        "subject": statement["subject"][0]["name"],
        "document": document,
    }
