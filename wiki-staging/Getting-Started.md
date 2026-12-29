# Getting Started

Needs Python 3.10+. No other experience assumed — every setup question has a default, and just typing `agenttrace` shows you where to start.

## Install

**Today, install is from GitHub** (this is the route that works now):

```bash
pip install git+https://github.com/hsooligan95/agent-trace cryptography
```

The `cryptography` package is the one optional dependency, needed only for Ed25519 (public-key) anchors; the HMAC path is standard-library only.

**PyPI:** the distribution name is `agenttrace-evidence`. The package is built and install-tested under that name, but it has **not been uploaded to PyPI yet** — `pip install agenttrace-evidence` will work once it is. (The unrelated `agenttrace` project on PyPI is not this software.) Until the upload, use the GitHub install above.

**From a checkout, for development:**

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest        # the full suite (1,129 tests as of 2026-12-29;
                                  # with cargo on PATH, the Rust agreement test runs too)
```

## The 60-second tour

```bash
agenttrace demo        # record → verify → tamper caught → sign
```

A self-contained narrated tour in a temporary directory: it records 4 events, verifies the chain, flips one fact in event 2 and shows verification failing at exactly seq 2, then signs the head and verifies against the anchor. Nothing outside the temp directory is touched. `agenttrace demo --interactive` pauses for Enter between steps.

## Set up your own record

```bash
agenttrace setup       # plain questions; Enter accepts each default
```

The wizard asks where the record lives, a name for this machine/setup, and whether to turn on signed anchors — and does the rest: creates the signing key (mode 600, never printed) and an Ed25519 keypair if `cryptography` is available, writes a 4-event starter trace if the store is new, signs the current head, and saves your answers to `~/.agenttrace/config.json` so the everyday commands need no file paths. `agenttrace setup --yes` accepts every default without asking.

Signing is optional and the store can live anywhere; both are changeable later.

## The everyday loop

```bash
agenttrace verify      # chain + anchor + witness + completeness verdicts
agenttrace anchor      # sign the latest state of the record
agenttrace witness     # add the anchor to the witness log you publish
agenttrace dashboard   # the visual view (read-only) in your browser
```

- `verify` recomputes every hash, checks the signed head against the anchor log, cross-checks the witness log, and prints a separate **completeness** verdict (an intact record can still be INCOMPLETE — exit 3 — when attested runs have gaps; see [[Command-Reference]]).
- `anchor` signs the current head. Refuses when the chain is broken or the existing anchor log does not itself verify.
- `witness` appends a digest of the latest anchor to the witness log. Publish that file somewhere public — that is what makes the history un-rewritable.
- `dashboard` serves the read-only visual view (fleet graph, trace ribbon, decision records, chain and anchor status) at `http://127.0.0.1:8765/` by default. It rejects every non-GET request.

## Record real work

Three ways in, in increasing order of integration:

1. **Wrap a command** — `agenttrace-run --store S --source NAME -- <command>` runs any command as a traced run (started/finished, exit code, optional captured output lines) and verifies the chain afterwards.
2. **Wire a project** — `agenttrace integrate` sets up an integration folder for an existing project (configuration, store, anchors, wrapper scripts) without changing the project's code.
3. **Framework producers** — importable producers for LangChain, CrewAI, and MCP write framework runs into a store as they happen; saved artifacts (canary/gate/ledger/factory-floor/chaos/MCP transcripts, generic drop files) come in through `agenttrace ingest`. See [[Command-Reference]] for both.

## Verify like an assessor

The same commands an assessor runs are in [[Verification]] and [[Evidence-Packs]]. The short form: `agenttrace verify --store <store> --anchors <anchors> --require-key <key id you obtained separately>` — chain, anchored head, and signer, checked independently. Why the key id must come from a separate route is [[Security-and-Keys]].

## Where to go next

- Every command and flag: [[Command-Reference]]
- What the files actually are: [[Format-Specification]]
- Handing the record to someone else: [[Evidence-Packs]]
- The mental model, in plain language: [`docs/CONCEPTS.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/CONCEPTS.md)
