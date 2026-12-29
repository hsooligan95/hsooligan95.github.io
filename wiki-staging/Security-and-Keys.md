# Security and Keys

The canonical repo documents are [`docs/SIGNER.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/SIGNER.md) (the signer model) and [`SECURITY.md`](https://github.com/hsooligan95/agent-trace/blob/main/SECURITY.md) (the security policy). This page gathers the key story in one place.

## The problem signatures alone don't solve

`Anchor OK` means the record agrees with its signatures. It does not mean the right person signed. An Ed25519 anchor carries its own public key, so someone who rewrites a record, rebuilds every hash, and re-signs every anchor with a **new** key produces files that agree with each other perfectly. Checking them needs no secret — and that is exactly why a passing check says nothing about the signer.

## Signer authentication: the required key

Tell the verifier which key you require:

```bash
agenttrace verify --store store.jsonl --anchors anchors.jsonl \
    --require-key KEY_ID
```

| Output | Meaning | Exit |
|---|---|---|
| `Signer OK` | Every anchor is signed by a key you required. | 0 |
| `Signer NOT AUTHENTICATED` | You did not say which key to require. The record is consistent; its author is unchecked. | 0 |
| `Signer MISMATCH` | The signatures are valid but another key made them. Not damage: a different signer. | 4 |
| `Anchor FAILED` | Ordinary damage: something was altered after signing. | 1 |

`--require-key` takes a 16-character key id or the full public key (base64 or 64 hex); the full key is the stronger choice, because a key id is only the first 64 bits of the key's hash. Repeat the flag to accept an old and a new key across a rotation: every anchor in the log must be signed by a key you listed. Set `AGENTTRACE_REQUIRE_KEY` (comma-separated) to require a key everywhere — `verify`, `witness`, `evidence`, `bundle`, `questionnaire`, `prove`, `export-siem`, and the dashboard all honour it. The TypeScript verifier takes the same values as `--key-id`. The full semantics are [[Format-Specification]] §7.4.

**The key must reach you by another route** than the files: the operator's website, a contract, a phone call. A key read out of the record you are checking proves nothing.

One thing this cannot catch: an **older genuine copy**. If the newest events and anchors were cut off, what remains was still signed by the right key. Look at the `anchored` date, and compare the event count with the operator's published witness log or Rekor entries.

## The two signature kinds

- **Ed25519 (anchor version 3)** — public-key anchors. The public key travels in the anchor entry; anyone can verify with no shared secret. `key_id` is the first 16 hex of the SHA-256 of the raw public key, and a verifier must recompute it from the entry's `public_key` and reject the entry if it differs — that check is what makes a substituted key detectable before the signature check. This is the kind to ask for as evidence.
- **HMAC-SHA256 (versions 1–2)** — a shared secret held outside the record (environment variable or key file, minimum 16 characters; it never appears in the store, the anchor log, or any output). Verifying requires the secret itself — and anyone holding it could also have signed a rewritten record. Suitable inside one operator's own infrastructure; for evidence a third party must check independently, use Ed25519.

## The maintainer's key

Records signed by this project's maintainer use:

| | |
|---|---|
| Key id | `ca63fca17234f85f` |
| Public key (base64) | `+GPSXsVShfWqXLHkGP2A8obOP+VTQSpKUZya3HdeKuc=` |

It signed the production anchor in the public Rekor log and the record in the conformance kit. The nightly drill's anchor log (`ci/chain-anchors.jsonl`) is **not** signed by it: that log uses HMAC under a separate CI secret (key id `5c465163df895e4b`), so only the holder of that secret can check it.

**Check it against a witness the maintainer does not control:** one production anchor is in Sigstore's public Rekor log at index **4430772253**, accepted 2026-12-16 UTC, and the entry holds the public key that signed it. [`docs/SIGNER.md`](https://github.com/hsooligan95/agent-trace/blob/main/docs/SIGNER.md) has the exact commands. What that shows: the key existed and signed an AgentTrace anchor by that date, and nobody here can edit or remove the entry — a key invented later to re-sign an altered record cannot match it. What it does not show: whose key it is. Rekor accepts anyone's signature, so that link rests on this page and on whatever the maintainer tells you directly.

## Losing a key

Different answers for the two kinds (repo FAQ §3):

- **Ed25519:** existing anchors keep verifying forever — the public key travels inside each anchor entry, and verification needs no secret. What you lose is the ability to sign *new* anchors as that key; rotate (below) and the old anchors remain checkable.
- **HMAC:** the secret is the only way to verify or extend the anchor log's signatures; losing it strands the log at its last verifiable state. Witness digests published earlier still bind the anchors' contents.

## Rotation

Rotation is expressed by the required-key list: publish the new fingerprint out-of-band, re-anchor the current head under the new key, and an assessor accepts {old, new} across the transition — or pins only the new key and gets a distinguishable `Signer MISMATCH` (exit 4, not damage) on the old key's anchors. The fingerprint change is visible to anyone who pinned the old one: rotation cannot happen silently.

## Key compromise procedure

1. **Stop signing** with the compromised key — delete nothing.
2. **Declare the compromise**, dated, with the earliest suspected compromise time, in the same places the fingerprint was published — that publication is the revocation signal.
3. **Mint the replacement keypair** and publish the new fingerprint out-of-band.
4. **Re-anchor the current head** under the new key and witness it.
5. **Verify in two scopes** — the anchor-log prefix corroborated by witness digests published *before* the compromise (required key: the old key), and the post-recovery log (required key: the new key). Anchors inside the exposure window are reported to assessors as unattributable, in writing.
6. **Notify holders of delivered evidence packs directly.**

HMAC deployments migrate to Ed25519 instead of rotating in place. What has no mechanism, stated plainly: there is no revocation list and no push channel, and no cryptographic attribution inside the exposure window — the window is bounded by the witness log's publication record, which is why witnessed history cannot be quietly rewritten even with the key.

## Signer-isolation grades

A signature proves the holder of the private key signed; it does not prove the key was out of the recorded agent's reach. Anchors can therefore carry a **measured** signer-isolation grade, taken from the environment at anchor time (`anchor --signer-isolation`): key class/source, key-file permissions, key owner vs the anchoring process's user, and whether the key sits under roots the producing environment can reach — graded by a published rubric and recorded inside the signed payload. Grades: `co-located` (any producer-reach fact holds — the honest grade for a same-user dev setup, and the grade the maintainer's own production anchors carry), `separated-user`, `remote` (reserved; no current code path produces it), `unknown` (unmeasurable — never upgraded). The grade attests the environment as measured, not that the measurement was unforgeable by the process that took it.

## Redaction at capture

Payloads are scrubbed **before** they are hashed or written, on every path into the store. The pattern set covers SSNs, card numbers, AWS access keys, private-key headers, emails, phone numbers, and injection/exfiltration shapes. A scrubbed event carries a `redaction` record naming the pattern classes and the match count — never the values, not even excerpts. `agenttrace redact-report` re-runs the scrubber over every stored payload after the fact and reports any event that scrubs further or entered un-redacted. The honest limit, printed in the report: the pattern set is regex-based, so "no match" means no known-pattern match — not a proof that no PII of any shape exists.

## Erasure: crypto-shredding

For GDPR-style erasure, producers can encrypt a subject's payloads at capture under that subject's AES-256-GCM key, held in the operator's keyring file (mode 600, outside the record; the record itself only ever holds a one-way subject reference and ciphertext):

```bash
agenttrace erase keygen --keyring PATH --subject ID
agenttrace erase shred  --store PATH --keyring PATH --subject ID --confirm
agenttrace erase report --store PATH [--keyring PATH] [--out FILE]
```

`shred` destroys the subject's key and appends an `erasure_receipt` (signed at the next anchor): the payloads become unrecoverable while the chain still verifies end to end. `--confirm` is required — destruction is irreversible. `erase report` re-verifies every erasure the record claims — chain intact, destroyed key absent from the keyring (by the receipt's fingerprint; without `--keyring` this check is UNCONFIRMABLE, never assumed), every sealed envelope still failing decryption, sealed counts matching — and emits a standalone Markdown attestation with an operator/DPO signature line. A record with no receipts reports NO ERASURES RECORDED: a plain statement, never a pass.

Scope, stated plainly: plaintext-captured events, event metadata, keyring backups, and pre-erasure store copies are not affected. And this software does not by itself make a record GDPR-compliant — erasure is one mechanism, operated inside a deployment's own duties.

## Reporting a vulnerability

Do not open a public issue for a vulnerability. Use GitHub private vulnerability reporting (the repo's **Security** tab → **Advisories** → **Report a vulnerability**); if that form is unavailable, open a public issue titled "Security contact request" with no technical details. Only the `main` branch is supported. Full policy: [`SECURITY.md`](https://github.com/hsooligan95/agent-trace/blob/main/SECURITY.md).
