import { createHash, createHmac, createPublicKey, timingSafeEqual, verify as cryptoVerify } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

// Numeric tokens retain the integer/float distinction required by §1.
export class JsonFloat {
  value: number;
  constructor(value: number) { this.value = value; }
}
export type ObjectValue = Record<string, any>;
export type Result = {
  ok: boolean; detail: string; check: string; exit_code: number;
  count?: number; broken_seq?: number | bigint; anchors_checked?: number;
  last_good_anchor?: ObjectValue | null; root?: string;
};
export class VerificationError extends Error {
  check: string;
  constructor(detail: string, check = 'schema') { super(detail); this.check = check; }
}
const GENESIS = '0'.repeat(64);
const HEX = /^[0-9a-f]{64}$/;
const object = (v: any): v is ObjectValue => v !== null && typeof v === 'object'
  && !Array.isArray(v) && !(v instanceof JsonFloat);
const integer = (v: any): boolean => typeof v === 'bigint'
  || (typeof v === 'number' && Number.isSafeInteger(v));
const equalInteger = (a: any, b: number): boolean => integer(a) && BigInt(a) === BigInt(b);
const omit = (v: ObjectValue, keys: string[]): ObjectValue =>
  Object.fromEntries(Object.entries(v).filter(([k]) => !keys.includes(k)));
const result = (ok: boolean, detail: string, check: string, more: Partial<Result> = {}): Result =>
  ({ ok, detail, check, exit_code: ok ? 0 : 1, ...more });

export function parseJson(text: string): any {
  // Scan structural tokens before JSON.parse discards repeated member names.
  // Decode key strings so escaped and literal spellings compare identically.
  const objects: (Set<string> | null)[] = [];
  for (const match of text.matchAll(/"(?:[^"\\]|\\.)*"|[{}\[\]:,]/g)) {
    const token = match[0];
    if (token === '{') objects.push(new Set());
    else if (token === '[') objects.push(null);
    else if (token === '}' || token === ']') objects.pop();
    else if (token.startsWith('"') && /^\s*:/.test(text.slice(match.index + token.length))) {
      const keys = objects.at(-1);
      const key = JSON.parse(token);
      if (keys?.has(key)) throw new VerificationError(`duplicate JSON key ${JSON.stringify(key)}`, 'input');
      keys?.add(key);
    }
  }
  return JSON.parse(text, (_key, value, context) => {
    if (typeof value !== 'number') return value;
    const token = context.source;
    if (/[.eE]/.test(token)) {
      if (!Number.isFinite(value)) throw new VerificationError('non-finite JSON number', 'input');
      return new JsonFloat(value);
    }
    return Number.isSafeInteger(value) ? (value === 0 ? 0 : value) : BigInt(token);
  });
}

export function* readJsonl(path: string): Generator<ObjectValue> {
  const text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(readFileSync(path));
  let position = 0;
  for (const line of text.split(/\r?\n/)) {
    // A BOM is not JSON whitespace, even on an otherwise blank line.
    if (!line.trim() && !line.includes('\uFEFF')) continue;
    position++;
    let value: any;
    try { value = parseJson(line); }
    catch (e) { throw new VerificationError(`JSONL record ${position}: ${(e as Error).message}`, 'input'); }
    if (!object(value)) throw new VerificationError(`JSONL record ${position} is not an object`, 'input');
    yield value;
  }
}

export function compareCodePoints(a: string, b: string): number {
  const aa = Array.from(a, c => c.codePointAt(0)!);
  const bb = Array.from(b, c => c.codePointAt(0)!);
  for (let i = 0; i < Math.min(aa.length, bb.length); i++) {
    if (aa[i] !== bb[i]) return aa[i] - bb[i];
  }
  return aa.length - bb.length;
}

function escaped(text: string): string {
  return JSON.stringify(text).replace(/[\u007f-\uffff]/g,
    c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
}

// Shortest round-tripping decimal, nearest to the exact binary64 value,
// with ties to even. Then apply Python repr's fixed/exponent thresholds.
function pythonFloat(value: number): string {
  if (!Number.isFinite(value)) throw new VerificationError('non-finite JSON number', 'input');
  if (value === 0) return Object.is(value, -0) ? '-0.0' : '0.0';
  const sign = value < 0 ? '-' : '';
  const magnitude = Math.abs(value);
  const bytes = new DataView(new ArrayBuffer(8));
  bytes.setFloat64(0, magnitude);
  const bits = bytes.getBigUint64(0);
  const exponentBits = Number((bits >> 52n) & 2047n);
  const fraction = bits & ((1n << 52n) - 1n);
  const significand = exponentBits === 0 ? fraction : fraction + (1n << 52n);
  const binaryExponent = exponentBits === 0 ? -1074 : exponentBits - 1023 - 52;
  const numerator = binaryExponent >= 0 ? significand << BigInt(binaryExponent) : significand;
  const denominator = binaryExponent < 0 ? 1n << BigInt(-binaryExponent) : 1n;
  const power = (n: number) => 10n ** BigInt(n);
  const atLeastPower = (e: number) => e >= 0
    ? numerator >= denominator * power(e) : numerator * power(-e) >= denominator;
  let exponent = Math.floor(Math.log10(magnitude));
  while (!atLeastPower(exponent)) exponent--;
  while (atLeastPower(exponent + 1)) exponent++;
  for (let precision = 1; precision <= 17; precision++) {
    const scale = precision - 1 - exponent;
    const n = scale >= 0 ? numerator * power(scale) : numerator;
    const d = scale >= 0 ? denominator : denominator * power(-scale);
    let coefficient = n / d;
    const twiceRemainder = 2n * (n % d);
    if (twiceRemainder > d || (twiceRemainder === d && coefficient % 2n !== 0n)) coefficient++;
    let decimalPower = -scale;
    if (Number(`${coefficient}e${decimalPower}`) !== magnitude) continue;
    while (coefficient % 10n === 0n) { coefficient /= 10n; decimalPower++; }
    const digits = coefficient.toString();
    const e = digits.length - 1 + decimalPower;
    if (e < -4 || e >= 16) {
      const mantissa = digits[0] + (digits.length > 1 ? '.' + digits.slice(1) : '');
      return sign + mantissa + 'e' + (e < 0 ? '-' : '+') + String(Math.abs(e)).padStart(2, '0');
    }
    const point = digits.length + decimalPower;
    const fixed = point <= 0 ? '0.' + '0'.repeat(-point) + digits
      : point >= digits.length ? digits + '0'.repeat(point - digits.length) + '.0'
      : digits.slice(0, point) + '.' + digits.slice(point);
    return sign + fixed;
  }
  throw new VerificationError('could not serialize binary64 number', 'input');
}

export function canonical(value: any): string {
  if (value === null) return 'null';
  if (typeof value === 'string') return escaped(value);
  if (typeof value === 'boolean') return String(value);
  if (typeof value === 'bigint') return value.toString();
  if (value instanceof JsonFloat) return pythonFloat(value.value);
  if (typeof value === 'number') {
    if (Number.isSafeInteger(value) && !Object.is(value, -0)) return String(value);
    return pythonFloat(value);
  }
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (object(value)) return '{' + Object.keys(value).sort(compareCodePoints)
    .map(k => escaped(k) + ':' + canonical(value[k])).join(',') + '}';
  throw new VerificationError('value is outside the JSON data model', 'input');
}

export const sha256 = (data: string | Uint8Array): string => createHash('sha256').update(data).digest('hex');
export const eventHash = (event: ObjectValue): string => sha256(canonical(omit(event, ['hash'])));

function validateEvent(event: ObjectValue): void {
  if (!object(event)) throw new VerificationError('stored event must be an object');
  if (typeof event.schema_version !== 'string') throw new VerificationError('schema_version must be a string');
  if (event.schema_version !== '1') throw new VerificationError(`unsupported schema_version: ${event.schema_version}`);
  for (const field of ['trace_id', 'ts', 'source', 'agent', 'type', 'kind', 'prev_hash', 'hash']) {
    if (typeof event[field] !== 'string') throw new VerificationError(`${field} must be a string`);
  }
  if (!['event', 'decision_record', 'rationale_annotation'].includes(event.kind))
    throw new VerificationError('kind must be event, decision_record, or rationale_annotation');
  if (!object(event.payload)) throw new VerificationError('payload must be an object');
  for (const field of ['instance', 'drop_id']) {
    if (Object.hasOwn(event, field) && typeof event[field] !== 'string')
      throw new VerificationError(`${field} must be a string when present`);
  }
  if (!integer(event.seq)) throw new VerificationError('seq must be an integer (not a boolean or float)');
}

export function verifyChain(events: Iterable<ObjectValue>): Result {
  let count = 0, head = GENESIS;
  for (const event of events) {
    validateEvent(event);
    const more = { count, broken_seq: event.seq };
    if (!equalInteger(event.seq, count + 1)) return result(false,
      `seq discontinuity: position ${count + 1} holds seq ${event.seq}`, 'sequence', more);
    if (event.prev_hash !== head) return result(false,
      "prev_hash does not match the previous event's hash", 'linkage', more);
    if (eventHash(event) !== event.hash) return result(false,
      'hash mismatch: stored event content was altered', 'hash', more);
    count++; head = event.hash;
  }
  return result(true, 'chain intact', 'chain', { count });
}

export function storeHead(events: ObjectValue[]): ObjectValue {
  return { trace_ids: [...new Set(events.map(e => e.trace_id))].sort(compareCodePoints),
    event_count: events.length, head: events.at(-1)?.hash ?? GENESIS };
}

function base64(value: any, length: number): Buffer {
  if (typeof value !== 'string' || !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(value))
    throw new Error('invalid base64');
  const bytes = Buffer.from(value, 'base64');
  if (bytes.length !== length || bytes.toString('base64') !== value) throw new Error('invalid base64 length or padding');
  return bytes;
}

// §7.4: a key_id (16 hex) or a full Ed25519 public key (base64 or 64 hex),
// comma-separated for rotation. An unreadable pin throws; it never means "no pin".
export function requiredSigners(value: string): Set<string> {
  return new Set(value.split(',').map(raw => {
    const text = raw.trim();
    if (/^([0-9a-f]{16}|[0-9a-f]{64})$/i.test(text)) return text.toLowerCase();
    try { return base64(text, 32).toString('hex'); }
    catch { throw new VerificationError(`unusable required key ${JSON.stringify(text)}`, 'input'); }
  }));
}

export function verifyAnchorLog(entries: Iterable<ObjectValue>, key?: string, expectedKeyId?: string): Result {
  let previous: string | null = null, count = 0, position = 0;
  let last: ObjectValue | null = null;
  const fail = (detail: string, check: string, exit_code = 1) => result(false, detail, check,
    { anchors_checked: count, last_good_anchor: last, exit_code });
  const required = expectedKeyId === undefined ? undefined : requiredSigners(expectedKeyId);
  for (const entry of entries) {
    position++;
    if (entry.kind !== 'anchor') continue;
    const label = `anchor #${position}`;
    if (entry.prev_anchor_signature !== previous) return fail(
      `${label} does not chain to the previous anchor (an earlier anchor was edited or deleted)`, 'anchor_chain');
    if (![1, 2, 3].some(v => equalInteger(entry.version, v)))
      return fail(`${label} unsupported anchor version`, 'anchor_version', 2);
    const payload = canonical(omit(entry, ['signature', 'tsa']));
    if (equalInteger(entry.version, 3)) {
      let publicKey: Buffer;
      try { publicKey = base64(entry.public_key, 32); }
      catch { return fail(`${label} invalid public key`, 'anchor_key_id'); }
      if (sha256(publicKey).slice(0, 16) !== entry.key_id)
        return fail(`${label} key_id does not match its public key`, 'anchor_key_id');
      if (entry.sig_alg !== 'ed25519') return fail(`${label} unsupported sig_alg`, 'anchor_algorithm', 2);
      try {
        const keyObject = createPublicKey({ key: Buffer.concat([
          Buffer.from('302a300506032b6570032100', 'hex'), publicKey]), format: 'der', type: 'spki' });
        if (!cryptoVerify(null, Buffer.from(payload, 'utf8'), keyObject, base64(entry.signature, 64)))
          return fail(`${label} signature mismatch`, 'anchor_signature');
      } catch { return fail(`${label} signature mismatch`, 'anchor_signature'); }
    } else {
      if (key === undefined) return fail(`${label} is HMAC-signed and needs the signing key to verify`, 'anchor_key', 2);
      if (Array.from(key).length < 16) return fail('HMAC signing key must contain at least 16 characters', 'anchor_key', 2);
      if (sha256(key).slice(0, 16) !== entry.key_id)
        return fail(`${label} was signed under a different key`, 'anchor_key_id');
      const expected = createHmac('sha256', key).update(payload).digest();
      if (typeof entry.signature !== 'string' || !HEX.test(entry.signature)
          || !timingSafeEqual(expected, Buffer.from(entry.signature, 'hex')))
        return fail(`${label} signature mismatch`, 'anchor_signature');
    }
    if (required && !required.has(entry.key_id) && !(equalInteger(entry.version, 3)
        && required.has(base64(entry.public_key, 32).toString('hex'))))
      return fail(`signer mismatch: ${label} was signed by key ${entry.key_id}, not by the required key`, 'anchor_key_pin', 4);
    if (!integer(entry.event_count) || BigInt(entry.event_count) < 0n || typeof entry.head !== 'string'
        || typeof entry.anchored_at !== 'string' || typeof entry.environment !== 'string')
      return fail(`${label} invalid anchor fields`, 'anchor_schema');
    const single = typeof entry.trace_id === 'string' && !Object.hasOwn(entry, 'trace_ids');
    const multi = Array.isArray(entry.trace_ids) && entry.trace_ids.every((v: any) => typeof v === 'string')
      && !Object.hasOwn(entry, 'trace_id') && canonical(entry.trace_ids) === canonical([...entry.trace_ids].sort(compareCodePoints));
    if (!(equalInteger(entry.version, 1) ? single : equalInteger(entry.version, 2) ? multi : single || multi))
      return fail(`${label} invalid anchor scope`, 'anchor_schema');
    if (!HEX.test(entry.head) || (Object.hasOwn(entry, 'merkle_root')
        && (typeof entry.merkle_root !== 'string' || !HEX.test(entry.merkle_root))))
      return fail(`${label} invalid anchor hash`, 'anchor_schema');
    count++; previous = entry.signature; last = entry;
  }
  if (required && !count) return fail('a signer is required but the log holds no anchor to authenticate', 'anchor_key_pin');
  return result(true, 'anchor log intact', 'anchor_log', { anchors_checked: count, last_good_anchor: last });
}

function scopeMatches(entry: ObjectValue, head: ObjectValue): boolean {
  const scope = Object.hasOwn(entry, 'trace_id') ? [entry.trace_id] : entry.trace_ids;
  return canonical(scope) === canonical(head.trace_ids);
}

export function merkleRoot(leaves: string[]): string {
  if (!leaves.length) throw new VerificationError('Merkle tree over zero events is undefined', 'merkle_root');
  if (!leaves.every(h => HEX.test(h))) throw new VerificationError('invalid Merkle leaf hash', 'merkle_root');
  let level = [...leaves];
  while (level.length > 1) {
    const next: string[] = [];
    for (let i = 0; i < level.length; i += 2) next.push(sha256(Buffer.concat([
      Buffer.from(level[i], 'hex'), Buffer.from(level[i + 1] ?? level[i], 'hex')])));
    level = next;
  }
  return level[0];
}

export function verifyMerkleProof(proof: ObjectValue, trustedRoot: string): Result {
  const fail = (detail: string) => result(false, detail, 'merkle_proof');
  if (!object(proof) || !HEX.test(trustedRoot) || typeof proof.leaf_hash !== 'string'
      || !HEX.test(proof.leaf_hash) || !Array.isArray(proof.siblings)) return fail('invalid Merkle proof');
  const positioned = Object.hasOwn(proof, 'leaf_index') || Object.hasOwn(proof, 'leaf_count');
  if (positioned && (!integer(proof.leaf_index) || !integer(proof.leaf_count)
      || BigInt(proof.leaf_count) <= 0n || BigInt(proof.leaf_index) < 0n
      || BigInt(proof.leaf_index) >= BigInt(proof.leaf_count))) return fail('invalid Merkle proof');
  if (proof.root !== trustedRoot) return fail('proof root does not match the trusted anchor root');
  let hash = proof.leaf_hash, index = positioned ? BigInt(proof.leaf_index) : 0n,
    width = positioned ? BigInt(proof.leaf_count) : 0n;
  for (const sibling of proof.siblings) {
    if ((positioned && width <= 1n) || !object(sibling) || typeof sibling.hash !== 'string' || !HEX.test(sibling.hash))
      return fail('invalid Merkle proof sibling');
    const side = sibling.side;
    if (side !== 'right' && side !== 'left') return fail('invalid Merkle proof sibling');
    if (positioned && (side !== (index % 2n === 0n ? 'right' : 'left')
        || (index % 2n === 0n && index + 1n === width && sibling.hash !== hash)))
      return fail('Merkle proof path does not match leaf position');
    hash = sha256(Buffer.concat((side === 'right' ? [hash, sibling.hash] : [sibling.hash, hash])
      .map(h => Buffer.from(h, 'hex'))));
    index /= 2n; width = (width + 1n) / 2n;
  }
  if ((positioned && width !== 1n) || hash !== trustedRoot) return fail('Merkle proof root mismatch');
  return result(true, 'Merkle inclusion verified', 'merkle_proof', { root: hash });
}

export function verifyAgainstAnchors(events: Iterable<ObjectValue>, entries: Iterable<ObjectValue>,
  key?: string, expectedKeyId?: string): Result {
  const store: ObjectValue[] = [];
  function* capture() { for (const event of events) { store.push(event); yield event; } }
  const chain = verifyChain(capture());
  if (!chain.ok) return { ...chain, detail: `chain broken at seq ${chain.broken_seq}: ${chain.detail}` };
  const log = [...entries];
  const verified = verifyAnchorLog(log, key, expectedKeyId);
  if (!verified.ok) return { ...verified, detail: 'anchor log: ' + verified.detail };
  const anchors = log.filter(e => e.kind === 'anchor');
  const meta = { anchors_checked: verified.anchors_checked, last_good_anchor: verified.last_good_anchor };
  if (!store.length) return anchors.length
    ? result(false, 'store is empty but anchors exist: the signed-for history is gone', 'anchor_match', meta)
    : result(true, 'record is empty — no events yet, nothing anchored', 'anchor_match', meta);
  const head = storeHead(store);
  for (const anchor of anchors) {
    if (equalInteger(anchor.event_count, store.length) && anchor.head === head.head && scopeMatches(anchor, head)) {
      if (Object.hasOwn(anchor, 'merkle_root') && merkleRoot(store.map(e => e.hash)) !== anchor.merkle_root)
        return result(false, 'anchor merkle root does not match the stored event hashes', 'merkle_root', meta);
      return result(true, 'store head is anchored', 'anchor_match', { ...meta, last_good_anchor: anchor });
    }
  }
  for (const anchor of [...anchors].reverse()) {
    if (BigInt(anchor.event_count) >= BigInt(store.length)) continue;
    const prefix = store.slice(0, Number(anchor.event_count));
    if (storeHead(prefix).head === anchor.head && scopeMatches(anchor, storeHead(prefix))) return result(false,
      `store extends the anchored head by ${store.length - Number(anchor.event_count)} event(s); the extension is not anchored yet`,
      'anchor_extension', { ...meta, last_good_anchor: anchor });
  }
  return result(false, `no anchor matches this store's head (${head.head}): the history was rewritten or never anchored`, 'anchor_match', meta);
}

export function verifyWitness(records: Iterable<ObjectValue>, entries: Iterable<ObjectValue>,
  key?: string, expectedKeyId?: string): Result {
  let previous: string | null = null, count = 0;
  const witnesses: ObjectValue[] = [];
  for (const record of records) {
    count++;
    if (record.prev_witness_hash !== previous)
      return result(false, `witness #${count} does not chain to the previous witness`, 'witness_chain');
    if (sha256(canonical(omit(record, ['witness_hash']))) !== record.witness_hash)
      return result(false, `witness #${count} hash mismatch`, 'witness_hash');
    previous = record.witness_hash; witnesses.push(record);
  }
  if (!count) return result(false, 'witness log is empty', 'witness_chain');
  const anchors = [...entries];
  const verified = verifyAnchorLog(anchors, key, expectedKeyId);
  if (!verified.ok) return { ...verified, detail: 'anchor log: ' + verified.detail };
  const digests = new Map(anchors.filter(e => e.kind === 'anchor').map(e => [sha256(canonical(e)), e]));
  for (const [i, record] of witnesses.entries()) {
    const named = digests.get(record.anchor_digest);
    if (!named)
      return result(false, `witness #${i + 1} anchor_digest does not match any anchor`, 'witness_digest');
    for (const name of ['head', 'event_count', 'key_id', 'sig_alg']) {
      const actual = named[name] ?? (name === 'sig_alg' ? 'hmac' : null);
      if (Object.hasOwn(record, name) && canonical(record[name]) !== canonical(actual))
        return result(false, `witness #${i + 1} ${name} does not match the anchor it names`, 'witness_metadata');
    }
  }
  return result(true, 'witness log intact; anchor digests match', 'witness', { count });
}

// §10: exact per-customer sums; a stored amount the producer rule forbids is refused.
export function costTotals(events: Iterable<ObjectValue>): Result & { totals?: Record<string, string> } {
  const sums = new Map<string, { units: bigint; scale: number }>();
  for (const event of events) {
    if (event.type !== 'cost_record') continue;
    const raw = event.payload?.amount_usd;
    const text = typeof raw === 'string' ? raw.trim() : integer(raw) ? String(raw) : '';
    const match = /^([+-]?)(\d+)(?:\.(\d*))?(?:e([+-]?\d+))?$/i.exec(text);
    const refuse = (why: string) => result(false,
      `cost record at seq ${event.seq} is unusable: ${why}`, 'cost_record', { broken_seq: event.seq });
    if (!match) return refuse('amount_usd is not a finite decimal');
    let units = BigInt(match[2] + (match[3] ?? ''));
    let scale = (match[3] ?? '').length - Number(match[4] ?? 0);
    if (match[1] === '-' && units !== 0n) return refuse('amount_usd must be >= 0');
    if (Math.abs(scale) > 1000) return refuse('amount_usd exponent is out of range');
    if (scale < 0) { units *= 10n ** BigInt(-scale); scale = 0; }
    const sum = sums.get(event.payload.customer) ?? { units: 0n, scale: 0 };
    const width = Math.max(scale, sum.scale);
    sums.set(event.payload.customer, { scale: width, units: units * 10n ** BigInt(width - scale)
      + sum.units * 10n ** BigInt(width - sum.scale) });
  }
  const totals = Object.fromEntries([...sums].map(([customer, { units, scale }]) => {
    const digits = units.toString().padStart(scale + 1, '0');
    return [customer, scale ? `${digits.slice(0, -scale)}.${digits.slice(-scale)}` : digits];
  }));
  return { ...result(true, 'costs totaled', 'cost_record'), totals };
}

export function errorResult(error: unknown): Result {
  return result(false, (error as Error).message, error instanceof VerificationError ? error.check : 'input', { exit_code: 2 });
}

function main(args: string[]): void {
  try {
    const store = args.shift();
    if (!store || store.startsWith('--')) throw new Error('usage: node verifier.ts STORE [--anchors FILE] [--witness FILE] [--key-file FILE] [--key-id ID]');
    const options: Record<string, string> = {};
    while (args.length) {
      const flag = args.shift()!;
      if (!['--anchors', '--witness', '--key-file', '--key-id'].includes(flag) || !args.length
          || args[0].startsWith('--') || Object.hasOwn(options, flag)) throw new Error(`invalid option: ${flag}`);
      options[flag] = args.shift()!;
    }
    if (options['--witness'] && !options['--anchors']) throw new Error('--witness requires --anchors');
    if (options['--key-id'] && !options['--anchors']) throw new Error('--key-id requires --anchors');
    // Trim, as Python's anchor.key_from_env does: `agenttrace setup`
    // writes the key file as 64 hex chars + "\n", and the untrimmed
    // newline otherwise derives a different key id and falsely
    // reports a signer mismatch on a genuine log.
    const key = options['--key-file'] ? readFileSync(options['--key-file'], 'utf8').trim() : undefined;
    let verdict = options['--anchors']
      ? verifyAgainstAnchors(readJsonl(store), readJsonl(options['--anchors']), key, options['--key-id'])
      : verifyChain(readJsonl(store));
    if (verdict.ok && options['--witness']) verdict = verifyWitness(readJsonl(options['--witness']),
      readJsonl(options['--anchors']), key, options['--key-id']);
    console.log(JSON.stringify(verdict, (_k, v) => typeof v === 'bigint' ? v.toString() : v));
    process.exitCode = verdict.exit_code;
  } catch (error) {
    console.log(JSON.stringify(errorResult(error)));
    process.exitCode = 2;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main(process.argv.slice(2));
