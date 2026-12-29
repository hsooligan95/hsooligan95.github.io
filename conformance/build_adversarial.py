"""Build the conformance kit's adversarial canonicalisation vectors.

Usage:
    python conformance/build_adversarial.py [KIT_DIR]

The golden kit (generate_vectors.py) is derived from one real
record; its 24 vectors carry none of the value shapes where the
four implementations were found to disagree (bug scan 2026-12-29,
backlog items 38-43): integers past the IEEE-754 safe range,
exponent/shortest-repr float spellings, U+007F, key orders mixing
the BMP edge with the astral plane, and duplicate keys.

This script seals a fresh 3-event store per shape with the repo
writer (the shape rides in event 2's payload), computes every
expected value with the library code itself, and merges `adv-*`
vectors into the kit's vectors.json — run it AFTER
generate_vectors.py, which rewrites the manifest wholesale. The
one hand-made file is the duplicate-key store: no conforming
writer can seal it (the reference parser refuses the line), which
is exactly the behaviour its vector pins.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agenttrace import store as store_mod  # noqa: E402
from agenttrace.schema import new_event  # noqa: E402

# (id, payload for event 2) — each shape is one the scan executed
# against the real implementations.
SHAPES = [
    ("adv-bigint-2pow53-plus1", {"v": 2**53 + 1}),
    ("adv-bigint-2pow63-minus1", {"v": 2**63 - 1}),
    ("adv-bigint-2pow63", {"v": 2**63}),
    ("adv-bigint-neg-2pow63", {"v": -(2**63)}),
    ("adv-bigint-1e30", {"v": 10**30}),
    ("adv-float-exponent-pad", {"v": 1.5e-7}),
    ("adv-float-long-decimal", {"v": 123456789.123456789}),
    ("adv-del-in-value", {"v": "a\x7fb"}),
    ("adv-del-in-key", {"a\x7fb": 1}),
    ("adv-keysort-bmp-astral", {"\uffff": 1, "\U00010000": 2}),
    ("adv-keysort-private-astral", {"\ue000": 1, "\U0001F600": 2}),
]

# Shapes whose event-2 hash is also pinned as an event_hash vector.
HASH_PINNED = {"adv-bigint-2pow53-plus1", "adv-float-long-decimal",
               "adv-keysort-bmp-astral"}


def _seal(path: Path, payload: dict) -> list[dict]:
    events = []
    for i in range(3):
        events.append(new_event(
            trace_id="trace-adv", ts=f"2026-12-29T00:00:0{i}Z",
            source="conformance", agent="conformance", type="probe",
            payload=payload if i == 1 else {"i": i}))
    store_mod.append_events(path, events)
    return store_mod.load_events(path)


def main(argv: list[str]) -> int:
    kit = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent
    adv_dir = kit / "adversarial"
    adv_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = kit / "vectors.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    vectors = [v for v in manifest["vectors"]
               if not v["id"].startswith("adv-")]

    for vid, payload in SHAPES:
        rel = f"adversarial/{vid}.jsonl"
        target = kit / rel
        if target.exists():
            target.unlink()
        events = _seal(target, payload)
        result = store_mod.verify(target)
        assert result.ok and result.count == 3, (vid, result)
        vectors.append({
            "id": vid,
            "check": "chain_verify",
            "store": rel,
            "expect": {"ok": True, "count": 3},
            "produced_by": "agenttrace.store writer + verify; the "
                           "shape rides in event 2's payload",
        })
        if vid in HASH_PINNED:
            vectors.append({
                "id": f"{vid}-hash",
                "check": "event_hash",
                "store": rel,
                "seq": 2,
                "expect": {"hash": events[1]["hash"]},
                "produced_by": "agenttrace.store.event_hash over the "
                               "stored event minus its 'hash' field",
            })

    # Tampered twin of the big-int store: the payload value changes
    # after sealing, so every verifier must break at seq 2 with one
    # preceding valid event (FORMAT.md E08).
    src = kit / "adversarial/adv-bigint-2pow53-plus1.jsonl"
    lines = src.read_text(encoding="utf-8").splitlines()
    assert "9007199254740993" in lines[1]
    lines[1] = lines[1].replace("9007199254740993", "9007199254740994")
    tampered = kit / "adversarial/adv-bigint-tampered.jsonl"
    tampered.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = store_mod.verify(tampered)
    assert not result.ok and result.broken_seq == 2 and result.count == 1
    vectors.append({
        "id": "adv-bigint-tampered",
        "check": "chain_verify",
        "store": "adversarial/adv-bigint-tampered.jsonl",
        "expect": {"ok": False, "count": 1, "broken_seq": 2},
        "produced_by": "the adv-bigint-2pow53-plus1 store with event "
                       "2's payload altered after sealing",
    })

    # Duplicate-key store: event 2's payload text carries "x" twice.
    # Python-sealed for {"x": 2}, then the line text is edited — no
    # conforming parser may surface this record at all.
    dup_path = kit / "adversarial/adv-duplicate-key.jsonl"
    if dup_path.exists():
        dup_path.unlink()
    _seal(dup_path, {"x": 2})
    lines = dup_path.read_text(encoding="utf-8").splitlines()
    edited, n = re.subn(r'"x":\s*2', '"x": 1, "x": 2', lines[1], count=1)
    assert n == 1, lines[1]
    lines[1] = edited
    dup_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    vectors.append({
        "id": "adv-duplicate-key",
        "check": "duplicate_key_refusal",
        "store": "adversarial/adv-duplicate-key.jsonl",
        "expect": {"refused": True, "detail_contains": "duplicate JSON key"},
        "produced_by": "a sealed line whose payload text was edited "
                       "to carry the key 'x' twice; every conforming "
                       "parser must refuse the record, not pick a value",
    })

    manifest["vectors"] = vectors
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n",
                             encoding="utf-8")
    print(f"{len(vectors)} vectors ({sum(1 for v in vectors if v['id'].startswith('adv-'))} adversarial)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
