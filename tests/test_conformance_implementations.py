"""The conformance kit, run against all four implementations.

The kit is the product's "independent verifiers must agree" proof.
Until the 2026-12-29 scan (backlog 38-43), its 24 vectors carried
none of the canonicalisation shapes where the implementations
actually diverged, the Rust agreement test covered one sample
store, and the pack's embedded JS verifier was exercised only on
float records. This module runs the extended kit (40 vectors: the
golden record plus the adversarial stores in conformance/
adversarial/) through every implementation the repo ships:

* Python — agenttrace.conformance.run_kit (test_conformance.py);
* TypeScript — implementations/ts-verifier/run-vectors.ts;
* the evidence pack's embedded JS verifier — extracted from
  agenttrace.evidence._JS_VERIFIER and run under Node against the
  adversarial stores (it verifies chains, so it is exercised on the
  chain vectors);
* Rust — the agenttrace-verify binary over every chain_verify
  vector, golden and negative alike, plus the duplicate-key
  refusal.

Each leg skips when its runtime is absent, like the rest of the
suite; CI carries all of them.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "conformance"
MANIFEST = json.loads((KIT / "vectors.json").read_text(encoding="utf-8"))
VECTORS = MANIFEST["vectors"]

node = shutil.which("node")
needs_node = pytest.mark.skipif(
    node is None, reason="node not installed: the TS and pack-JS "
                         "kit legs cannot run here")
cargo = shutil.which("cargo")
needs_cargo = pytest.mark.skipif(
    cargo is None, reason="cargo not installed: the Rust kit leg "
                          "cannot run here")


@needs_node
def test_ts_verifier_passes_the_full_kit():
    run = subprocess.run(
        [node, str(ROOT / "implementations" / "ts-verifier"
                   / "run-vectors.ts"), str(KIT)],
        capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, run.stdout + run.stderr
    assert f"{len(VECTORS)}/{len(VECTORS)} PASS" in run.stdout


# The pack's embedded verifier, driven the way the evidence tests
# drive a generated pack: stub DOM, the store text as the at-events
# blob (a JSON array of the store's lines), empty anchor/witness
# blobs, and a poll on the verdict element.
_PACK_HARNESS = r"""
const fs = require("fs");
const storeText = fs.readFileSync(process.argv[2], "utf8");
const verifierSrc = fs.readFileSync(process.argv[3], "utf8");
const lines = storeText.split("\n").filter(l => l.trim());
const els = {};
function el(id) {
  if (!els[id]) els[id] = {
    textContent: "", innerHTML: "", className: "", children: [],
    appendChild(c) { this.children.push(c); }, addEventListener() {}
  };
  return els[id];
}
el("at-events").textContent = "[" + lines.join(",") + "]";
el("at-anchors").textContent = "[]";
el("at-witness").textContent = "[]";
global.document = {
  getElementById: el,
  createElement: () => ({ textContent: "", className: "" })
};
eval(verifierSrc);
const t0 = Date.now();
(function poll() {
  const v = el("at-verdict").textContent;
  if (v) { console.log(v); process.exit(0); }
  if (Date.now() - t0 > 30000) { console.error("timeout"); process.exit(3); }
  setTimeout(poll, 50);
})();
"""


@needs_node
def test_pack_js_verifier_passes_the_adversarial_chain_vectors(tmp_path):
    from agenttrace import evidence
    src = tmp_path / "verifier.js"
    src.write_text(evidence._JS_VERIFIER, encoding="utf-8")
    harness = tmp_path / "run_pack_chain.js"
    harness.write_text(_PACK_HARNESS, encoding="utf-8")
    checked = 0
    for vector in VECTORS:
        if vector["check"] == "chain_verify" and \
                vector["store"].startswith("adversarial/"):
            run = subprocess.run(
                [node, str(harness), str(KIT / vector["store"]), str(src)],
                capture_output=True, text=True, timeout=60)
            assert run.returncode == 0, (vector["id"], run.stderr)
            verdict = run.stdout.strip()
            if vector["expect"]["ok"]:
                assert verdict == "BROWSER VERDICT: VERIFIED", \
                    (vector["id"], verdict)
            else:
                assert verdict == "BROWSER VERDICT: NOT VERIFIED", \
                    (vector["id"], verdict)
            checked += 1
        if vector["check"] == "duplicate_key_refusal":
            run = subprocess.run(
                [node, str(harness), str(KIT / vector["store"]), str(src)],
                capture_output=True, text=True, timeout=60)
            assert run.returncode == 0, (vector["id"], run.stderr)
            assert "duplicate JSON key" in run.stdout
            assert "VERIFIED" not in run.stdout
            checked += 1
    assert checked >= 13  # every adversarial chain vector + the refusal


@pytest.fixture(scope="module")
def rust_binary():
    crate = ROOT / "rust" / "agenttrace-verify"
    build = subprocess.run(
        [cargo, "build", "--release", "--manifest-path",
         str(crate / "Cargo.toml")],
        capture_output=True, text=True, timeout=600)
    assert build.returncode == 0, build.stderr
    return crate / "target" / "release" / "agenttrace-verify"


@needs_cargo
def test_rust_verifier_passes_the_kit_chain_vectors(rust_binary):
    checked = 0
    for vector in VECTORS:
        if vector["check"] == "chain_verify":
            store = KIT / vector["store"]
            run = subprocess.run([str(rust_binary), "verify", str(store)],
                                 capture_output=True, text=True, timeout=60)
            if vector["expect"]["ok"]:
                assert run.returncode == 0, (vector["id"], run.stdout)
                assert "Chain OK" in run.stdout
            else:
                assert run.returncode == 1, (vector["id"], run.stdout)
                assert f"seq {vector['expect']['broken_seq']}" in run.stdout
            checked += 1
        if vector["check"] == "duplicate_key_refusal":
            run = subprocess.run([str(rust_binary), "verify",
                                  str(KIT / vector["store"])],
                                 capture_output=True, text=True, timeout=60)
            assert run.returncode == 2, (vector["id"], run.stdout)
            assert "duplicate JSON key" in run.stderr
            checked += 1
    assert checked >= 15  # golden + negatives + adversarial chain vectors
