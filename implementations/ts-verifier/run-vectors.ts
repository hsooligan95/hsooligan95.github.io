import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  parseJson, readJsonl, canonical, sha256, eventHash, storeHead, verifyChain,
  verifyAnchorLog, verifyAgainstAnchors, merkleRoot, verifyMerkleProof,
  verifyWitness, costTotals, errorResult,
} from './verifier.ts';

const kit = resolve(process.argv[2] ?? fileURLToPath(new URL('../../conformance/', import.meta.url)));
const manifest = parseJson(readFileSync(resolve(kit, 'vectors.json'), 'utf8'));
const rows = (file: string) => [...readJsonl(resolve(kit, file))];
let passed = 0;
const integrity = [
  ['store.jsonl', manifest.source.store_sha256],
  ['anchors.jsonl', manifest.source.anchors_sha256],
].every(([file, expected]) => sha256(readFileSync(resolve(kit, file))) === expected);

for (const vector of manifest.vectors) {
  let actual: Record<string, any>;
  try {
    if (!integrity) throw new Error('kit source file digest mismatch');
    switch (vector.check) {
      case 'event_hash': {
        const event = rows(vector.store).find(e => e.seq === vector.seq);
        if (!event) throw new Error('requested event is absent');
        actual = { hash: eventHash(event) }; break;
      }
      case 'head': actual = storeHead(rows(vector.store)); break;
      case 'chain_verify': actual = verifyChain(readJsonl(resolve(kit, vector.store))); break;
      case 'anchor_log_verify': actual = verifyAnchorLog(readJsonl(resolve(kit, vector.anchors)),
        undefined, vector.require_key); break;
      case 'anchored_verify': actual = verifyAgainstAnchors(readJsonl(resolve(kit, vector.store)),
        readJsonl(resolve(kit, vector.anchors)), undefined, vector.require_key); break;
      case 'cost_totals': actual = costTotals(readJsonl(resolve(kit, vector.store))); break;
      case 'duplicate_key_refusal': {
        try {
          rows(vector.store);
          actual = { refused: false, detail: 'record parsed without refusal' };
        } catch (e) { actual = { refused: true, detail: (e as Error).message }; }
        break;
      }
      case 'ed25519_anchor_signature': {
        const log = rows(vector.anchors);
        const anchor = log[vector.anchor_index - 1];
        if (!anchor || anchor.public_key !== vector.public_key) throw new Error('vector public key mismatch');
        actual = { ...verifyAnchorLog(log.slice(0, vector.anchor_index)),
          key_id: anchor.key_id, sig_alg: anchor.sig_alg };
        break;
      }
      case 'merkle_proof': {
        const store = rows(vector.store), log = rows(vector.anchors);
        const anchored = verifyAgainstAnchors(store, log);
        if (!anchored.ok) { actual = anchored; break; }
        const anchor = log[vector.anchor_index - 1];
        if (!anchor || anchor.kind !== 'anchor') throw new Error('requested anchor is absent');
        if (vector.expect.ok === true && (vector.proof.leaf_index !== vector.seq - 1
            || vector.proof.leaf_count !== anchor.event_count
            || vector.proof.leaf_hash !== store[vector.seq - 1]?.hash))
          throw new Error('proof does not identify the requested anchored event');
        const root = merkleRoot(store.slice(0, Number(anchor.event_count)).map(e => e.hash));
        if (root !== anchor.merkle_root) throw new Error('computed Merkle root differs from signed anchor');
        actual = { root: vector.proof.root, ...verifyMerkleProof(vector.proof, anchor.merkle_root) };
        break;
      }
      case 'witness_verify': actual = verifyWitness(readJsonl(resolve(kit, vector.witness)),
        readJsonl(resolve(kit, vector.anchors))); break;
      default: throw new Error(`unknown vector check: ${vector.check}`);
    }
  } catch (error) { actual = errorResult(error); }
  const pass = !(vector.expect.ok === false && actual.exit_code === 2)
    && Object.entries(vector.expect).every(([key, expected]) => key === 'detail_contains'
    ? typeof actual.detail === 'string' && actual.detail.includes(expected as string)
    : canonical(actual[key] ?? null) === canonical(expected));
  if (pass) passed++;
  // Exclude full anchor objects; keep the actual failing check and pinned fields visible.
  const display = Object.fromEntries(Object.entries(actual).filter(([key]) =>
    ['ok', 'detail', 'check', 'count', 'broken_seq', 'anchors_checked', 'hash', 'head',
      'event_count', 'root', 'key_id', 'sig_alg', 'exit_code'].includes(key)));
  const json = (v: any) => JSON.stringify(v, (_k, n) => typeof n === 'bigint' ? n.toString() : n);
  console.log(`${vector.id} [${vector.check}] expected=${json(vector.expect)} actual=${json(display)} ${pass ? 'PASS' : 'FAIL'}`);
}
console.log(`${passed}/${manifest.vectors.length} PASS`);
process.exitCode = passed === manifest.vectors.length ? 0 : 1;
