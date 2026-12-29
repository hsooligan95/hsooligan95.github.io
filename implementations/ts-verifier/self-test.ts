import assert from 'node:assert/strict';
import { createHmac, generateKeyPairSync, sign } from 'node:crypto';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import {
  canonical, parseJson, eventHash, sha256, storeHead, verifyChain, verifyAnchorLog,
  verifyAgainstAnchors, merkleRoot, verifyMerkleProof, verifyWitness, readJsonl,
  type ObjectValue,
} from './verifier.ts';

let groups = 0;
function test(name: string, fn: () => void) { fn(); groups++; console.log(`PASS ${name}`); }
const drop = (o: ObjectValue, ...keys: string[]) => Object.fromEntries(Object.entries(o).filter(([k]) => !keys.includes(k)));
const secret = 'synthetic-test-key-16-chars';
const pair = generateKeyPairSync('ed25519');
const publicKey = pair.publicKey.export({ format: 'der', type: 'spki' }).subarray(-32);

function event(seq: number, previous = '0'.repeat(64), trace = 'trace'): ObjectValue {
  const e = { schema_version: '1', trace_id: trace, ts: '', source: 'test', agent: 'test',
    type: 'example', kind: 'event', payload: { value: 'é😀\u007f' }, seq, prev_hash: previous };
  return { ...e, hash: eventHash(e) };
}
const first = event(1), second = event(2, first.hash, 'trace-2');
function anchor(store: ObjectValue[], version = 3, previous: string | null = null): ObjectValue {
  const head = storeHead(store);
  const e: ObjectValue = { kind: 'anchor', version, head: head.head, event_count: head.event_count,
    anchored_at: '2026-12-17T00:00:00Z', environment: '', prev_anchor_signature: previous,
    key_id: version === 3 ? sha256(publicKey).slice(0, 16) : sha256(secret).slice(0, 16),
    ...(version === 1 || (version === 3 && head.trace_ids.length === 1)
      ? { trace_id: head.trace_ids[0] } : { trace_ids: head.trace_ids }) };
  if (version === 3) Object.assign(e, { sig_alg: 'ed25519', public_key: publicKey.toString('base64') });
  if (store.length) e.merkle_root = merkleRoot(store.map(e => e.hash));
  return resign(e);
}
function resign(e: ObjectValue): ObjectValue {
  const payload = canonical(drop(e, 'signature', 'tsa'));
  return { ...e, signature: e.version === 3 ? sign(null, Buffer.from(payload), pair.privateKey).toString('base64')
    : createHmac('sha256', secret).update(payload).digest('hex') };
}
function witness(a: ObjectValue, previous: string | null = null): ObjectValue {
  const w = { kind: 'witness', witnessed_at: '', anchor_digest: sha256(canonical(a)), head: a.head,
    event_count: a.event_count, key_id: a.key_id, sig_alg: a.sig_alg ?? 'hmac', prev_witness_hash: previous };
  return { ...w, witness_hash: sha256(canonical(w)) };
}

test('canonical Unicode code-point sorting, escapes, JSON numbers, additional fields', () => {
  assert.equal(canonical(parseJson('{"😀":"é\\n/\\u007f", "\ue000":1, "a":1.0, "b":-0.0, "c":-0, "d":9007199254740993}')),
    '{"a":1.0,"b":-0.0,"c":0,"d":9007199254740993,"\\ue000":1,"\\ud83d\\ude00":"\\u00e9\\n/\\u007f"}');
  for (const [token, expected] of [['1e-7','1e-07'], ['1e-4','0.0001'], ['1e15','1000000000000000.0'],
    ['1e16','1e+16'], ['1.0000000000000001e18','1.0000000000000001e+18'],
    ['5e-324','5e-324'], ['1.7976931348623157e308','1.7976931348623157e+308']])
    assert.equal(canonical(parseJson(token)), expected);
  assert.throws(() => parseJson('1e400'), /non-finite/);
  const extra = { ...first, extra: [false, null, 'x'] }; extra.hash = eventHash(extra);
  assert.equal(verifyChain([extra]).ok, true);
});
test('record JSON rejects non-finite numbers and duplicate keys at any depth', () => {
  for (const token of ['NaN', 'Infinity', '-Infinity', '1e400', '-1e400'])
    assert.throws(() => parseJson(`{"payload":{"values":[${token}]}}`));
  for (const text of ['{"x":1,"x":2}', '{"payload":{"x":1,"x":2}}',
    '{"payload":[{"x":1,"x":2}]}', '{"x":1,"\\u0078":2}',
    '{"payload":{"x":1,"x":1}}', '{"__proto__":1,"__proto__":2}',
    '{"payload":{"a\\"b":1,"a\\"b":2}}'])
    assert.throws(() => parseJson(text), /duplicate JSON key/);
  assert.equal(canonical(parseJson('{"x":1,"nested":{"x":2},"array":[{"x":3},{"x":4}]}')),
    '{"array":[{"x":3},{"x":4}],"nested":{"x":2},"x":1}');
  assert.equal(parseJson('{"text":"escaped \\\" braces {} [] and colon :"}').text,
    'escaped " braces {} [] and colon :');
});

test('schema gate and chain failure order, exact details and counts', () => {
  assert.throws(() => verifyChain([{ ...first, schema_version: '2', seq: 4 }]), /unsupported/);
  for (const seq of [true, parseJson('1.0')]) assert.throws(() => verifyChain([{ ...first, seq }]), /seq must/);
  assert.throws(() => verifyChain([{ ...first, payload: [] }]), /payload/);
  assert.throws(() => verifyChain([{ ...first, instance: null }]), /instance/);
  assert.equal(verifyChain([{ ...first, seq: 4, prev_hash: 'x', hash: 'x' }]).detail,
    'seq discontinuity: position 1 holds seq 4');
  assert.equal(verifyChain([{ ...first, prev_hash: 'x', hash: 'x' }]).check, 'linkage');
  assert.equal(verifyChain([{ ...first, payload: {} }]).check, 'hash');
  assert.equal(verifyChain([first, { ...second, payload: {} }]).count, 1);
  function* lazy() { yield { ...first, seq: 2 }; throw new Error('must not reach later record'); }
  assert.equal(verifyChain(lazy()).broken_seq, 2);
  assert.equal(verifyChain([]).ok, true);
});

test('v1/v2 HMAC, constant-time signature check path and missing-key exit 2', () => {
  for (const [version, store] of [[1, [first]], [2, [first, second]]] as [number, ObjectValue[]][]) {
    const a = anchor(store, version);
    assert.equal(verifyAnchorLog([a], secret).ok, true);
    assert.equal(verifyAnchorLog([a]).exit_code, 2);
    assert.match(verifyAnchorLog([a], secret + 'wrong').detail, /different key/);
    assert.equal(verifyAnchorLog([{ ...a, signature: 'f'.repeat(64) }], secret).check, 'anchor_signature');
    assert.equal(verifyAnchorLog([{ ...a, signature: 'x' }], secret).check, 'anchor_signature');
    assert.equal(verifyAgainstAnchors(store, [a], secret).ok, true);
  }
});

test('Ed25519 fingerprints, pinning, chaining across failure records, tsa exclusion', () => {
  const a = anchor([first]), b = anchor([first, second], 3, a.signature);
  const log = [a, { kind: 'anchor_verification_failure' }, b];
  assert.equal(verifyAnchorLog(log).anchors_checked, 2);
  assert.equal(verifyAnchorLog([{ ...a, tsa: { token: 'untrusted' } }]).ok, true);
  assert.equal(verifyAnchorLog([{ ...a, key_id: '0'.repeat(16), signature: 'bad' }]).check, 'anchor_key_id');
  assert.equal(verifyAnchorLog([{ ...a, public_key: '!!!' }]).ok, false);
  assert.equal(verifyAnchorLog([{ ...a, signature: 'bad' }]).check, 'anchor_signature');
  assert.equal(verifyAnchorLog([a], undefined, a.key_id).ok, true);
  assert.equal(verifyAnchorLog([a], undefined, a.public_key).ok, true);
  assert.equal(verifyAnchorLog([a], undefined, `${'0'.repeat(16)},${a.key_id}`).ok, true);
  assert.equal(verifyAnchorLog([a], undefined, '0'.repeat(16)).exit_code, 4);
  assert.equal(verifyAnchorLog([a], undefined, '0'.repeat(16)).check, 'anchor_key_pin');
  assert.equal(verifyAgainstAnchors([], [], undefined, a.key_id).ok, false);
  assert.throws(() => verifyAnchorLog([a], undefined, 'wrong'), /unusable required key/);
  assert.throws(() => verifyAnchorLog([a], undefined, ''), /unusable required key/);
  assert.match(verifyAnchorLog([a, {}, { ...b, prev_anchor_signature: null }]).detail, /anchor #3 does not chain/);
  assert.equal(verifyAnchorLog([{ ...a, version: 4 }]).exit_code, 2);
  assert.equal(verifyAnchorLog([resign({ ...a, sig_alg: 'other' })]).exit_code, 2);
});

test('exact before extension, first exact anchor, prefix scope and optional/mismatched root', () => {
  const a = anchor([first]), b = anchor([first, second], 3, a.signature);
  assert.equal(verifyAgainstAnchors([first, second], [a, b]).ok, true);
  assert.equal(verifyAgainstAnchors([first], [a, b]).last_good_anchor, a);
  assert.equal(verifyAgainstAnchors([first, second], [a]).check, 'anchor_extension');
  assert.equal(verifyAgainstAnchors([first], [resign({ ...a, trace_id: 'other' })]).check, 'anchor_match');
  assert.equal(verifyAgainstAnchors([first], [resign(drop(a, 'merkle_root'))]).ok, true);
  assert.equal(verifyAgainstAnchors([first], [resign({ ...a, merkle_root: 'f'.repeat(64) })]).check, 'merkle_root');
  assert.equal(verifyAgainstAnchors([], []).ok, true);
  assert.equal(verifyAgainstAnchors([], [a]).ok, false);
  function* invalidLog() { throw new Error('chain must run before anchor parsing'); }
  assert.equal(verifyAgainstAnchors([{ ...first, seq: 2 }], invalidLog()).check, 'sequence');
});

test('Merkle zero/single/odd trees, index binding, trusted-root and path rejection', () => {
  const a = sha256('a'), b = sha256('b'), c = sha256('c');
  const parent = (l: string, r: string) => sha256(Buffer.from(l + r, 'hex'));
  const ab = parent(a, b), cc = parent(c, c), root = parent(ab, cc);
  assert.throws(() => merkleRoot([]), /zero/);
  assert.equal(merkleRoot([a]), a);
  assert.equal(merkleRoot([a, b, c]), root);
  const proof = { leaf_index: 2, leaf_count: 3, leaf_hash: c, root,
    siblings: [{ side: 'right', hash: c }, { side: 'left', hash: ab }] };
  assert.equal(verifyMerkleProof(proof, root).ok, true);
  assert.equal(verifyMerkleProof(proof, a).ok, false);
  assert.equal(verifyMerkleProof({ ...proof, leaf_index: 1 }, root).ok, false);
  assert.equal(verifyMerkleProof({ ...proof, siblings: proof.siblings.slice(1) }, root).ok, false);
  assert.equal(verifyMerkleProof({ leaf_index: 0, leaf_count: 1, leaf_hash: a, root: a, siblings: [] }, a).ok, true);
});

test('E17/E18 negative proof, legacy fold and first exact anchor root consistency', () => {
  const manifest = parseJson(readFileSync(new URL('../../conformance/vectors.json', import.meta.url), 'utf8'));
  const golden = manifest.vectors.find((v: ObjectValue) => v.id === 'golden-merkle-proof-seq-42');
  const negative = manifest.vectors.find((v: ObjectValue) => v.id === 'negative-proof-wrong-index');
  assert.equal(verifyMerkleProof(golden.proof, golden.expect.root).ok, true);
  assert.equal(verifyMerkleProof(negative.proof, negative.expect.root).ok, false);
  assert.equal(verifyMerkleProof(drop(negative.proof, 'leaf_index', 'leaf_count'), negative.expect.root).ok, true);
  for (const field of ['leaf_index', 'leaf_count']) {
    assert.equal(verifyMerkleProof(drop(golden.proof, field), golden.expect.root).ok, false);
    assert.equal(verifyMerkleProof({ ...golden.proof, [field]: true }, golden.expect.root).ok, false);
  }
  assert.equal(verifyMerkleProof({ ...golden.proof, leaf_count: 1 }, golden.expect.root).ok, false);
  const store = [first, second];
  const correct = anchor(store);
  assert.equal(verifyAgainstAnchors(store, [correct]).ok, true);
  const wrong = resign({ ...correct, merkle_root: merkleRoot([first.hash]) });
  const later = anchor(store, 3, wrong.signature);
  assert.equal(verifyAnchorLog([wrong, later]).ok, true);
  for (const log of [[wrong], [wrong, later]]) {
    const checked = verifyAgainstAnchors(store, log);
    assert.equal(checked.ok, false);
    assert.equal(checked.exit_code, 1);
    assert.match(checked.detail, /merkle root does not match/);
  }
});
test('witness chain, anchor verification, digest order; complete tsa included in digest', () => {
  const a = anchor([first]), w = witness(a), w2 = witness(a, w.witness_hash);
  assert.equal(verifyWitness([w, w2], [a]).ok, true);
  assert.equal(verifyWitness([], [a]).ok, false);
  assert.equal(verifyWitness([w, { ...w2, prev_witness_hash: null }], [a]).check, 'witness_chain');
  assert.equal(verifyWitness([{ ...w, key_id: 'changed' }], [a]).check, 'witness_hash');
  assert.equal(verifyWitness([w], [{ ...a, signature: 'bad' }]).check, 'anchor_signature');
  assert.equal(verifyWitness([w], [{ ...a, tsa: {} }]).check, 'witness_digest');
  assert.equal(verifyWitness([w], []).check, 'witness_digest');
  const rekor = { ...drop(w, 'witness_hash'), kind: 'rekor', rekor_uuid: 'synthetic' };
  assert.equal(verifyWitness([{ ...rekor, witness_hash: sha256(canonical(rekor)) }], [a]).ok, true);
});

test('JSONL blanks, lazy parsing and CLI exits 0/1/2', () => {
  const temp = mkdtempSync(join(tmpdir(), 'agenttrace-ts-'));
  try {
    const store = join(temp, 'store.jsonl'), anchors = join(temp, 'anchors.jsonl');
    const cli = new URL('./verifier.ts', import.meta.url);
    const run = (args: string[]) => spawnSync(process.execPath, [cli.pathname, ...args], { encoding: 'utf8' });
    writeFileSync(store, '\n' + JSON.stringify(first) + '\n \n');
    assert.equal([...readJsonl(store)].length, 1);
    assert.equal(run([store]).status, 0);
    writeFileSync(anchors, JSON.stringify(anchor([first], 1)) + '\n');
    assert.equal(run([store, '--anchors', anchors]).status, 2);
    const key = join(temp, 'synthetic-key'); writeFileSync(key, secret);
    assert.equal(run([store, '--anchors', anchors, '--key-file', key]).status, 0);
    // The key file exactly as `agenttrace setup` writes it — key +
    // trailing newline — must verify too (Python's key_from_env
    // strips; an untrimmed read derived a different key id and
    // falsely reported a signer mismatch).
    writeFileSync(key, secret + '\n');
    assert.equal(run([store, '--anchors', anchors, '--key-file', key]).status, 0);
    writeFileSync(store, JSON.stringify({ ...first, payload: {} }) + '\n{invalid');
    assert.equal(run([store]).status, 1);
    writeFileSync(store, JSON.stringify({ ...first, schema_version: '2' }));
    assert.equal(run([store]).status, 2);
    const badRecords = [
      '{"payload":{"values":[NaN]}}', '{"payload":{"values":[Infinity]}}',
      '{"payload":{"values":[-Infinity]}}', '{"payload":{"values":[1e400]}}',
      '{"payload":{"values":[-1e400]}}',
      '{"payload":{"x":1,"x":2}}', '{"payload":[{"x":1,"\\u0078":2}]}',
    ];
    const witnessPath = join(temp, 'witness.jsonl');
    for (const text of badRecords) {
      writeFileSync(store, text);
      assert.equal(run([store]).status, 2);
      writeFileSync(store, JSON.stringify(first));
      writeFileSync(anchors, text);
      assert.equal(run([store, '--anchors', anchors, '--key-file', key]).status, 2);
      writeFileSync(anchors, JSON.stringify(anchor([first], 1)));
      writeFileSync(witnessPath, text);
      assert.equal(run([store, '--anchors', anchors, '--witness', witnessPath, '--key-file', key]).status, 2);
    }
    writeFileSync(store, Buffer.from([0xff]));
    assert.equal(run([store]).status, 2);
    assert.equal(run([]).status, 2);
  } finally { rmSync(temp, { recursive: true, force: true }); }
});

console.log(`${groups}/${groups} self-test groups PASS`);
