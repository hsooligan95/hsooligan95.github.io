"""Conformance checker for the AgentTrace format (docs/FORMAT.md).

Runs the vectors in a conformance kit (default: the repo's
``conformance/`` directory) against this build's real verification
code and reports per-vector PASS/FAIL. The kit's golden vectors are
derived from a real record; its negative vectors are the same record
with one named tampering each, pinned to the exact check and seq
where verification must fail.

A third party implementing the format can run the same vectors
against their own implementation's outputs: every vector names the
check, its inputs (files in the kit), and the expected result.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import anchor as anchor_mod
from . import costing as costing_mod
from . import merkle as merkle_mod
from . import store as store_mod
from . import witness as witness_mod
from .schema import SchemaError, parse_record


@dataclass
class VectorResult:
    id: str
    ok: bool
    detail: str = ""


@dataclass
class KitResult:
    results: list[VectorResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.results)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.ok)


def _expect_detail(detail: str, expect: dict) -> str | None:
    needle = expect.get("detail_contains")
    if needle and needle not in detail:
        return f"detail {detail!r} does not contain {needle!r}"
    return None


def _run_vector(kit: Path, vector: dict) -> VectorResult:
    vid = vector.get("id", "?")
    check = vector.get("check")
    expect = vector.get("expect", {})
    try:
        if check == "duplicate_key_refusal":
            # The record text itself is unparseable by any conforming
            # reader: the pinned behaviour is a parse refusal naming
            # the duplicate, never a last-wins surface of the record.
            lines = [l for l in (kit / vector["store"]).read_text(
                encoding="utf-8").splitlines() if l.strip()]
            refusal = None
            for line in lines:
                try:
                    parse_record(line)
                except SchemaError as exc:
                    refusal = str(exc)
                    break
            if not expect.get("refused"):
                return VectorResult(vid, False,
                                    "vector does not pin a refusal")
            if refusal is None:
                return VectorResult(vid, False,
                                    "record parsed without refusal")
            bad = _expect_detail(refusal, expect)
            return VectorResult(vid, not bad,
                                bad or f"refused as pinned: {refusal}")
        if check == "event_hash":
            events = store_mod.load_events(kit / vector["store"])
            entry = events[vector["seq"] - 1]
            body = {k: v for k, v in entry.items() if k != "hash"}
            got = store_mod.event_hash(body)
            if got != expect["hash"] or entry["hash"] != expect["hash"]:
                return VectorResult(vid, False,
                                    f"seq {vector['seq']} hash {got} "
                                    f"!= expected {expect['hash']}")
            return VectorResult(vid, True, f"seq {vector['seq']} hash "
                                           "recomputes to the pinned value")
        if check == "head":
            trace_ids, count, head = anchor_mod.store_head(kit / vector["store"])
            if count != expect["event_count"] or head != expect["head"]:
                return VectorResult(vid, False,
                                    f"head ({count}, {head}) != expected "
                                    f"({expect['event_count']}, {expect['head']})")
            return VectorResult(vid, True,
                                f"head matches ({count} events, "
                                f"{len(trace_ids)} trace(s))")
        if check == "chain_verify":
            result = store_mod.verify(kit / vector["store"])
            if result.ok != expect["ok"]:
                return VectorResult(vid, False,
                                    f"verify ok={result.ok}, expected "
                                    f"{expect['ok']} ({result.detail})")
            if expect["ok"] and result.count != expect.get("count", result.count):
                return VectorResult(vid, False,
                                    f"count {result.count} != expected "
                                    f"{expect['count']}")
            if not expect["ok"]:
                if "count" in expect and result.count != expect["count"]:
                    return VectorResult(vid, False,
                                        f"count {result.count} != expected "
                                        f"{expect['count']} (FORMAT.md E08: "
                                        "on failure, the preceding valid "
                                        "events)")
                if result.broken_seq != expect.get("broken_seq"):
                    return VectorResult(vid, False,
                                        f"broken_seq {result.broken_seq} != "
                                        f"expected {expect.get('broken_seq')}")
                bad = _expect_detail(result.detail, expect)
                if bad:
                    return VectorResult(vid, False, bad)
                return VectorResult(vid, True,
                                    f"fails as pinned at seq "
                                    f"{result.broken_seq}: {result.detail}")
            return VectorResult(vid, True, result.detail)
        if check == "anchor_log_verify":
            result = anchor_mod.verify_anchor_log(
                kit / vector["anchors"], require_key=vector.get("require_key"))
            if result.ok != expect["ok"]:
                return VectorResult(vid, False,
                                    f"anchor log ok={result.ok}, expected "
                                    f"{expect['ok']} ({result.detail})")
            if expect["ok"] and result.anchors_checked != expect.get(
                    "anchors_checked", result.anchors_checked):
                return VectorResult(vid, False,
                                    f"anchors_checked {result.anchors_checked}"
                                    f" != expected {expect['anchors_checked']}")
            if not expect["ok"]:
                bad = _expect_detail(result.detail, expect)
                if bad:
                    return VectorResult(vid, False, bad)
                return VectorResult(vid, True,
                                    f"fails as pinned: {result.detail}")
            return VectorResult(vid, True, result.detail)
        if check == "anchored_verify":
            result = anchor_mod.verify_against_anchors(
                kit / vector["store"], kit / vector["anchors"],
                require_key=vector.get("require_key"))
            if result.ok != expect["ok"]:
                return VectorResult(vid, False,
                                    f"anchored ok={result.ok}, expected "
                                    f"{expect['ok']} ({result.detail})")
            if not expect["ok"]:
                bad = _expect_detail(result.detail, expect)
                if bad:
                    return VectorResult(vid, False, bad)
                return VectorResult(vid, True,
                                    f"refused as pinned: {result.detail}")
            return VectorResult(vid, True, result.detail)
        if check == "merkle_proof":
            events = store_mod.load_events(kit / vector["store"])
            leaf = events[vector["seq"] - 1]["hash"]
            proof = vector["proof"]
            got = merkle_mod.verify_proof(leaf, proof)
            if got != expect["ok"]:
                return VectorResult(vid, False,
                                    f"proof verifies={got}, expected "
                                    f"{expect['ok']}")
            anchors = [e for e in anchor_mod.load_anchor_entries(
                kit / vector["anchors"]) if e.get("kind") == "anchor"]
            anchor = anchors[vector["anchor_index"] - 1]
            if proof["root"] != expect["root"] or \
                    anchor.get("merkle_root") != expect["root"]:
                return VectorResult(vid, False,
                                    "proof root does not match the "
                                    "anchor's signed merkle_root")
            if not expect["ok"]:
                return VectorResult(vid, True,
                                    f"seq {vector['seq']} proof refused "
                                    "as pinned: it does not verify")
            return VectorResult(vid, True,
                                f"seq {vector['seq']} proven against the "
                                "signed anchor root")
        if check == "ed25519_anchor_signature":
            anchors = [e for e in anchor_mod.load_anchor_entries(
                kit / vector["anchors"]) if e.get("kind") == "anchor"]
            entry = anchors[vector["anchor_index"] - 1]
            if entry.get("public_key") != vector["public_key"]:
                return VectorResult(vid, False,
                                    "entry public_key differs from the "
                                    "pinned vector key")
            if entry.get("key_id") != expect["key_id"] or \
                    entry.get("sig_alg") != expect["sig_alg"]:
                return VectorResult(vid, False,
                                    "key_id / sig_alg differ from the "
                                    "pinned expectation")
            got = anchor_mod._verify_ed25519(
                entry["public_key"], entry["signature"],
                anchor_mod._signature_payload(entry))
            if got != expect["ok"]:
                return VectorResult(vid, False,
                                    f"signature verifies={got}, expected "
                                    f"{expect['ok']}")
            return VectorResult(vid, True,
                                "Ed25519 signature verifies under the "
                                "entry's public key; key_id matches the "
                                "key fingerprint")
        if check == "witness_verify":
            ok, detail = witness_mod.verify_witness(
                kit / vector["anchors"], kit / vector["witness"])
            if ok != expect["ok"]:
                return VectorResult(vid, False,
                                    f"witness ok={ok}, expected "
                                    f"{expect['ok']} ({detail})")
            bad = _expect_detail(detail, expect)
            return VectorResult(vid, not bad, bad or detail)
        if check == "cost_totals":
            try:
                totals = costing_mod.customer_totals(
                    store_mod.load_events(kit / vector["store"]))
            except costing_mod.CostRecordError as exc:
                bad = _expect_detail(str(exc), expect)
                if expect["ok"] or exc.seq != expect["broken_seq"]:
                    bad = f"refused at seq {exc.seq}: {exc}"
                return VectorResult(vid, not bad, bad or
                                    f"refused as pinned: {exc}")
            got = {c: t["total_usd"] for c, t in totals.items()}
            return VectorResult(vid, bool(expect["ok"])
                                and got == expect["totals"],
                                f"totals {got}")
        return VectorResult(vid, False, f"unknown check {check!r}")
    except Exception as exc:  # a vector that crashes the checker fails
        return VectorResult(vid, False, f"{type(exc).__name__}: {exc}")


def _load_manifest(kit: Path) -> list:
    """Load a kit's vectors.json, validating its shape. A malformed
    manifest is a plain ValueError (the CLI turns it into a usage
    error), never a traceback: the manifest is an input file like
    any other, and shape mutations of it are part of the fuzz
    surface (cycle 6, lane 1 finding)."""
    manifest = json.loads((kit / "vectors.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError(
            f"{kit / 'vectors.json'}: expected a JSON object with a "
            f"'vectors' list, got {type(manifest).__name__}")
    vectors = manifest.get("vectors")
    if not isinstance(vectors, list):
        raise ValueError(
            f"{kit / 'vectors.json'}: 'vectors' must be a list, got "
            f"{type(vectors).__name__}")
    for i, vector in enumerate(vectors):
        if not isinstance(vector, dict):
            raise ValueError(
                f"{kit / 'vectors.json'}: vector #{i} must be a JSON "
                f"object, got {type(vector).__name__}")
    return vectors


def run_kit(kit_dir: str | Path) -> KitResult:
    """Run every vector in the kit at `kit_dir` and return the results."""
    kit = Path(kit_dir)
    return KitResult([_run_vector(kit, v) for v in _load_manifest(kit)])


# ------------------------------------------------------- interop kit
# The interop kit (conformance/interop/) pins AgentTrace's verdicts
# on OTHER producers' artifacts: Tracekit .tkb bundles for
# verify-bundle and agent-governance / Nobulex / Acta receipts for
# verify-receipt. Same discipline as the format kit: golden vectors
# are the producers' own published artifacts and must produce the
# pinned verdict; negative vectors are pinned to the exact verdict
# and failure detail the verifier must produce.

def _run_interop_vector(kit: Path, vector: dict) -> VectorResult:
    from . import receipts as receipts_mod
    from . import tkb as tkb_mod

    vid = vector.get("id", "?")
    verifier = vector.get("verifier")
    expect = vector.get("expect", {})
    try:
        if verifier == "verify-bundle":
            verdict = tkb_mod.verify_bundle(kit / vector["bundle"],
                                            kit / vector["trust"])
            if verdict.verdict != expect["verdict"]:
                return VectorResult(
                    vid, False,
                    f"verdict {verdict.verdict}, expected "
                    f"{expect['verdict']} ({verdict.detail})")
            bad = _expect_detail(verdict.detail, expect)
            if bad:
                return VectorResult(vid, False, bad)
            for key, got in (("tampered_seq", verdict.tampered_seq),
                             ("records", verdict.records),
                             ("runs", verdict.runs),
                             ("tree_size", verdict.tree_size),
                             ("open_run", verdict.open_run)):
                if key in expect and got != expect[key]:
                    return VectorResult(
                        vid, False,
                        f"{key} {got!r} != expected {expect[key]!r}")
            return VectorResult(vid, True,
                                f"{verdict.headline()} — {verdict.detail}")
        if verifier == "verify-receipt":
            report = receipts_mod.verify_file(kit / vector["receipt"],
                                              kit / vector["trust"])
            if report.verdict != expect["verdict"]:
                return VectorResult(
                    vid, False,
                    f"verdict {report.verdict}, expected "
                    f"{expect['verdict']} ({report.detail})")
            bad = _expect_detail(report.detail, expect)
            if bad:
                return VectorResult(vid, False, bad)
            if "receipt_count" in expect and \
                    len(report.results) != expect["receipt_count"]:
                return VectorResult(
                    vid, False,
                    f"receipt_count {len(report.results)} != expected "
                    f"{expect['receipt_count']}")
            if "failed_check" in expect:
                idx = expect.get("failed_index", 0)
                if idx >= len(report.results) or \
                        report.results[idx].failed_check != \
                        expect["failed_check"]:
                    got = report.results[idx].failed_check \
                        if idx < len(report.results) else None
                    return VectorResult(
                        vid, False,
                        f"failed_check at receipt {idx} is {got!r}, "
                        f"expected {expect['failed_check']!r}")
            if "first_receipt_hash" in expect:
                first = receipts_mod.load_receipts(
                    kit / vector["receipt"])[0]
                got = receipts_mod.receipt_hash(first)
                if got != expect["first_receipt_hash"]:
                    return VectorResult(
                        vid, False,
                        f"first receipt hash {got} != expected "
                        f"{expect['first_receipt_hash']}")
            return VectorResult(vid, True,
                                f"{report.verdict} — {report.detail}")
        return VectorResult(vid, False, f"unknown verifier {verifier!r}")
    except Exception as exc:  # a vector that crashes the checker fails
        return VectorResult(vid, False, f"{type(exc).__name__}: {exc}")


def run_interop_kit(kit_dir: str | Path) -> KitResult:
    """Run every vector in the interop kit at `kit_dir` (the
    conformance/interop directory holding its vectors.json)."""
    kit = Path(kit_dir)
    return KitResult([_run_interop_vector(kit, v)
                      for v in _load_manifest(kit)])
