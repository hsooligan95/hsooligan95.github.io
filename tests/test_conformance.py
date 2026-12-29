"""Conformance kit tests (Cycle 5): the shipped vectors in
conformance/ — derived from the real Roth converter record — must
behave exactly as pinned: golden vectors verify under this build's
real code, and every negative (tampered) variant fails at the pinned
check and seq. Also proves the checker itself catches a fresh
tampering it has never seen, so a kit that silently passes
everything cannot ship.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from agenttrace import conformance as conformance_mod
from agenttrace.cli import main as cli_main

KIT = Path(__file__).resolve().parent.parent / "conformance"


@pytest.fixture(scope="module")
def kit_result():
    return conformance_mod.run_kit(KIT)


def test_kit_has_golden_and_negative_vectors():
    manifest = json.loads((KIT / "vectors.json").read_text(encoding="utf-8"))
    ids = [v["id"] for v in manifest["vectors"]]
    assert sum(1 for i in ids if i.startswith("golden-")) == 14
    assert sum(1 for i in ids if i.startswith("negative-")) == 10


def test_all_shipped_vectors_pass(kit_result):
    failures = [(r.id, r.detail) for r in kit_result.results if not r.ok]
    assert failures == []
    assert kit_result.ok


def test_negative_vectors_fail_as_pinned(kit_result):
    by_id = {r.id: r for r in kit_result.results}
    for vid in ("negative-tampered-payload", "negative-reordered-events",
                "negative-rechained-store", "negative-wrong-key-anchor",
                "negative-truncated-store", "negative-wrong-root-anchor",
                "negative-proof-wrong-index"):
        # The checker's PASS for a negative vector means the real
        # verifier refused the tampered record at the pinned place.
        assert by_id[vid].ok, (vid, by_id[vid].detail)


def test_cli_conformance_exit_zero(capsys):
    assert cli_main(["conformance", "--kit", str(KIT)]) == 0
    out = capsys.readouterr().out
    total = len(json.loads((KIT / "vectors.json").read_text(
        encoding="utf-8"))["vectors"])
    assert f"{total}/{total} vectors pass" in out


def test_checker_catches_unseen_tamper(tmp_path):
    """A fresh tamper not in the shipped kit must turn a golden
    vector FAIL — the checker is not pattern-matching the pins."""
    kit = tmp_path / "kit"
    shutil.copytree(KIT, kit)
    store = kit / "store.jsonl"
    lines = store.read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[41])
    row["payload"]["line"] = "forged line"
    lines[41] = json.dumps(row)
    store.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = conformance_mod.run_kit(kit)
    by_id = {r.id: r for r in result.results}
    assert not result.ok
    assert not by_id["golden-chain-verify"].ok
    assert not by_id["golden-anchored-verify"].ok
