//! agenttrace-verify: standalone Rust verifier for AgentTrace stores.
//!
//! A bounded accent, not a replacement: the Python verifier
//! (`agenttrace.store.verify`) is primary. This binary exists so a
//! store can be checked with no Python runtime -- one static binary on
//! an assessor's machine -- and so large chains can be verified fast.
//!
//! It mirrors the Python verifier's contract exactly:
//!   * schema_version must be "1"; anything else fails LOUDLY (exit 2);
//!   * seq must be the 1-based line position, prev_hash must link to
//!     the previous event's hash (genesis = 64 zero hex chars);
//!   * each event's hash is SHA-256 over the canonical JSON of the
//!     event without its `hash` field, where canonical means Python's
//!     `json.dumps(obj, sort_keys=True, separators=(",", ":"))` with
//!     `ensure_ascii=True` -- the writer below reproduces that byte
//!     format, including \uXXXX escaping of non-ASCII;
//!   * on a break, it names the exact stored seq, like Python.
//!
//! Exit codes mirror the Python CLI: 0 = chain intact (or count done),
//! 1 = chain broken at the reported seq, 2 = usage / schema error.
//!
//! Usage:
//!   agenttrace-verify verify <store.jsonl>
//!   agenttrace-verify count  <store.jsonl>   # events by producer

use serde_json::Value;
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::process::ExitCode;

const GENESIS: &str =
    "0000000000000000000000000000000000000000000000000000000000000000";
const SUPPORTED_VERSION: &str = "1";

// ---------------------------------------------------------------------
// Canonical JSON, byte-compatible with Python's
// json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
// ---------------------------------------------------------------------

fn write_canonical_string(s: &str, out: &mut String) {
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\u{08}' => out.push_str("\\b"),
            '\u{0c}' => out.push_str("\\f"),
            c if (c as u32) < 0x20 => {
                out.push_str(&format!("\\u{:04x}", c as u32));
            }
            // Python's ensure_ascii escapes U+007F itself, not only
            // what sits above it: DEL goes out as the escape too.
            c if (c as u32) >= 0x7f => {
                // ensure_ascii: \uXXXX, with a surrogate pair above BMP.
                let mut buf = [0u16; 2];
                for unit in c.encode_utf16(&mut buf) {
                    out.push_str(&format!("\\u{:04x}", unit));
                }
            }
            c => out.push(c),
        }
    }
    out.push('"');
}

fn write_canonical(v: &Value, out: &mut String) {
    match v {
        Value::Null => out.push_str("null"),
        Value::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
        Value::Number(n) => out.push_str(&canonical_number(n)),
        Value::String(s) => write_canonical_string(s, out),
        Value::Array(items) => {
            out.push('[');
            for (i, item) in items.iter().enumerate() {
                if i > 0 {
                    out.push(',');
                }
                write_canonical(item, out);
            }
            out.push(']');
        }
        // serde_json's default Map is a BTreeMap: keys iterate in
        // sorted order, matching Python's sort_keys.
        Value::Object(map) => {
            out.push('{');
            for (i, (k, val)) in map.iter().enumerate() {
                if i > 0 {
                    out.push(',');
                }
                write_canonical_string(k, out);
                out.push(':');
                write_canonical(val, out);
            }
            out.push('}');
        }
    }
}

/// A number's canonical form, byte-equal to Python's
/// `json.dumps` of the parsed value (FORMAT.md §1):
///   * integers print exactly, at any width (arbitrary_precision
///     keeps the token; "-0" is Python's int 0);
///   * floats print as Python's repr — the same shortest round-trip
///     digits Rust computes, re-rendered under Python's notation
///     rules (fixed for decimal exponents in [-4, 16), scientific
///     outside it, exponent always signed and at least two digits:
///     1.5e-07, never serde/ryu's 1.5e-7).
fn canonical_number(n: &serde_json::Number) -> String {
    let raw = n.to_string();
    if !raw.contains(['.', 'e', 'E']) {
        return if raw == "-0" { "0".to_string() } else { raw };
    }
    match raw.parse::<f64>() {
        Ok(v) if v.is_finite() => format_py_float(v),
        _ => raw,
    }
}

fn format_py_float(v: f64) -> String {
    if v == 0.0 {
        return if v.is_sign_negative() {
            "-0.0".to_string()
        } else {
            "0.0".to_string()
        };
    }
    // LowerExp prints the shortest round-trip mantissa ("d.ddd" or
    // "d") and a bare exponent — the same digits Python's repr
    // computes. Only the notation differs, so re-render the digits.
    let sci = format!("{:e}", v.abs());
    let (mant, exp) = sci.split_once('e').expect("LowerExp always has e");
    let e: i32 = exp.parse().expect("LowerExp exponent is an integer");
    let digits: String = mant.chars().filter(|c| *c != '.').collect();
    let nd = digits.len() as i32;
    let mut out = String::new();
    if v < 0.0 {
        out.push('-');
    }
    if (-4..16).contains(&e) {
        if e >= nd - 1 {
            out.push_str(&digits);
            out.push_str(&"0".repeat((e - nd + 1) as usize));
            out.push_str(".0");
        } else if e >= 0 {
            let e = e as usize;
            out.push_str(&digits[..e + 1]);
            out.push('.');
            out.push_str(&digits[e + 1..]);
        } else {
            out.push_str("0.");
            out.push_str(&"0".repeat((-e - 1) as usize));
            out.push_str(&digits);
        }
    } else {
        out.push_str(&digits[..1]);
        if digits.len() > 1 {
            out.push('.');
            out.push_str(&digits[1..]);
        }
        out.push('e');
        out.push_str(if e < 0 { "-" } else { "+" });
        out.push_str(&format!("{:02}", e.abs()));
    }
    out
}

/// Reject duplicate object keys at any depth, as
/// `schema.parse_record` (and the TS parser) do. serde_json's
/// `Value` parse keeps the last value silently, so the raw text is
/// scanned first with a small tokenizer that tracks each open
/// object's keys, compared after escape decoding.
fn reject_duplicate_keys(text: &str) -> Result<(), String> {
    struct Scan<'a> {
        b: &'a [u8],
        i: usize,
    }
    impl Scan<'_> {
        fn ws(&mut self) {
            while self.i < self.b.len()
                && matches!(self.b[self.i], b' ' | b'\t' | b'\n' | b'\r')
            {
                self.i += 1;
            }
        }
        fn string(&mut self) -> Result<String, String> {
            let start = self.i;
            self.i += 1; // opening quote
            while self.i < self.b.len() {
                match self.b[self.i] {
                    b'\\' => self.i += 2,
                    b'"' => {
                        self.i += 1;
                        let tok = std::str::from_utf8(&self.b[start..self.i])
                            .map_err(|_| "invalid UTF-8 in string".to_string())?;
                        return serde_json::from_str::<String>(tok)
                            .map_err(|e| format!("invalid string: {e}"));
                    }
                    _ => self.i += 1,
                }
            }
            Err("unterminated string".to_string())
        }
        fn value(&mut self, depth: usize) -> Result<(), String> {
            if depth > 256 {
                return Err("JSON nesting exceeds the supported depth".to_string());
            }
            self.ws();
            match self.b.get(self.i) {
                Some(b'{') => {
                    self.i += 1;
                    let mut keys = std::collections::HashSet::new();
                    self.ws();
                    if self.b.get(self.i) == Some(&b'}') {
                        self.i += 1;
                        return Ok(());
                    }
                    loop {
                        self.ws();
                        let key = self.string()?;
                        if !keys.insert(key.clone()) {
                            return Err(format!("duplicate JSON key '{key}'"));
                        }
                        self.ws();
                        if self.b.get(self.i) != Some(&b':') {
                            return Err("expected ':' in object".to_string());
                        }
                        self.i += 1;
                        self.value(depth + 1)?;
                        self.ws();
                        match self.b.get(self.i) {
                            Some(b',') => self.i += 1,
                            Some(b'}') => {
                                self.i += 1;
                                return Ok(());
                            }
                            _ => return Err("expected ',' or '}' in object".to_string()),
                        }
                    }
                }
                Some(b'[') => {
                    self.i += 1;
                    self.ws();
                    if self.b.get(self.i) == Some(&b']') {
                        self.i += 1;
                        return Ok(());
                    }
                    loop {
                        self.value(depth + 1)?;
                        self.ws();
                        match self.b.get(self.i) {
                            Some(b',') => self.i += 1,
                            Some(b']') => {
                                self.i += 1;
                                return Ok(());
                            }
                            _ => return Err("expected ',' or ']' in array".to_string()),
                        }
                    }
                }
                Some(b'"') => {
                    self.string()?;
                    Ok(())
                }
                Some(_) => {
                    while self.i < self.b.len()
                        && !matches!(self.b[self.i],
                                     b',' | b'}' | b']' | b' ' | b'\t' | b'\n' | b'\r')
                    {
                        self.i += 1;
                    }
                    Ok(())
                }
                None => Err("unexpected end of input".to_string()),
            }
        }
    }
    let mut scan = Scan { b: text.as_bytes(), i: 0 };
    scan.value(0)?;
    Ok(())
}

fn event_hash(event_without_hash: &Value) -> String {
    let mut canonical = String::new();
    write_canonical(event_without_hash, &mut canonical);
    let digest = Sha256::digest(canonical.as_bytes());
    digest.iter().map(|b| format!("{:02x}", b)).collect()
}

// ---------------------------------------------------------------------
// Store reading + verification (mirrors agenttrace/store.py)
// ---------------------------------------------------------------------

enum Failure {
    Broken { seq: u64, detail: String },
    Schema(String),
}

fn read_lines(path: &str) -> Result<Vec<String>, Failure> {
    let text = std::fs::read_to_string(path)
        .map_err(|e| Failure::Schema(format!("cannot read {path}: {e}")))?;
    Ok(text.lines().filter(|l| !l.trim().is_empty()).map(str::to_string).collect())
}

fn parse_event(line: &str, position: usize) -> Result<Value, Failure> {
    reject_duplicate_keys(line).map_err(|e| {
        Failure::Schema(format!("line {position}: {e}"))
    })?;
    let entry: Value = serde_json::from_str(line).map_err(|e| {
        Failure::Schema(format!("line {position}: invalid JSON: {e}"))
    })?;
    let version = entry.get("schema_version").and_then(Value::as_str);
    if version != Some(SUPPORTED_VERSION) {
        return Err(Failure::Schema(format!(
            "unsupported schema_version {:?} (supported: [\"1\"]); refusing \
             to verify an event this build does not understand",
            version
        )));
    }
    Ok(entry)
}

fn verify(path: &str) -> Result<usize, Failure> {
    let lines = read_lines(path)?;
    let mut prev = GENESIS.to_string();
    for (i, line) in lines.iter().enumerate() {
        let position = (i + 1) as u64;
        let entry = parse_event(line, i + 1)?;
        let seq = entry.get("seq").and_then(Value::as_u64).unwrap_or(position);
        if seq != position {
            return Err(Failure::Broken {
                seq,
                detail: format!(
                    "seq discontinuity: position {position} holds seq {seq}"
                ),
            });
        }
        if entry.get("prev_hash").and_then(Value::as_str) != Some(prev.as_str()) {
            return Err(Failure::Broken {
                seq,
                detail: "prev_hash does not match the previous event's hash"
                    .to_string(),
            });
        }
        let mut body = entry.clone();
        let stored_hash = body
            .as_object_mut()
            .and_then(|o| o.remove("hash"))
            .and_then(|h| h.as_str().map(str::to_string));
        match stored_hash {
            Some(h) if event_hash(&body) == h => prev = h,
            _ => {
                return Err(Failure::Broken {
                    seq,
                    detail: "hash mismatch: stored event content was altered"
                        .to_string(),
                })
            }
        }
    }
    Ok(lines.len())
}

fn count_by_producer(path: &str) -> Result<BTreeMap<String, usize>, Failure> {
    let lines = read_lines(path)?;
    let mut counts: BTreeMap<String, usize> = BTreeMap::new();
    for (i, line) in lines.iter().enumerate() {
        let entry = parse_event(line, i + 1)?;
        let source = entry
            .get("source")
            .and_then(Value::as_str)
            .unwrap_or("<unknown>")
            .to_string();
        *counts.entry(source).or_insert(0) += 1;
    }
    Ok(counts)
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().collect();
    let (mode, path) = match (args.get(1).map(String::as_str),
                              args.get(2).map(String::as_str)) {
        (Some("verify"), Some(p)) => ("verify", p),
        (Some("count"), Some(p)) => ("count", p),
        (Some(p), None) if !p.starts_with('-') => ("verify", p),
        _ => {
            eprintln!("usage: agenttrace-verify <verify|count> <store.jsonl>");
            return ExitCode::from(2);
        }
    };
    let result = if mode == "verify" {
        verify(path).map(|n| format!("Chain OK — {n} events, every hash verified."))
    } else {
        count_by_producer(path).map(|counts| {
            let total: usize = counts.values().sum();
            let mut out = String::new();
            for (source, n) in &counts {
                out.push_str(&format!("{source}: {n}\n"));
            }
            out.push_str(&format!("total: {total}"));
            out
        })
    };
    match result {
        Ok(msg) => {
            println!("{msg}");
            ExitCode::SUCCESS
        }
        Err(Failure::Broken { seq, detail }) => {
            println!("Chain BROKEN at seq {seq}: {detail}");
            ExitCode::from(1)
        }
        Err(Failure::Schema(msg)) => {
            eprintln!("schema error: {msg}");
            ExitCode::from(2)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn num(raw: &str) -> String {
        let v: Value = serde_json::from_str(raw).unwrap();
        match &v {
            Value::Number(n) => canonical_number(n),
            _ => panic!("not a number"),
        }
    }

    #[test]
    fn floats_render_python_repr() {
        // The shapes the 2026-12-29 scan found diverging (backlog 43).
        assert_eq!(num("1.5e-7"), "1.5e-07");
        assert_eq!(num("123456789.123456789"), "123456789.12345679");
        assert_eq!(num("2.0"), "2.0");
        assert_eq!(num("-0.0"), "-0.0");
        assert_eq!(num("0.1"), "0.1");
        assert_eq!(num("1e16"), "1e+16");
        assert_eq!(num("100.0"), "100.0");
        assert_eq!(num("5e-324"), "5e-324");
        assert_eq!(num("1.7976931348623157e308"),
                   "1.7976931348623157e+308");
    }

    #[test]
    fn integers_render_exactly_at_any_width() {
        assert_eq!(num("9007199254740993"), "9007199254740993");
        assert_eq!(num("9223372036854775807"), "9223372036854775807");
        assert_eq!(num("9223372036854775808"), "9223372036854775808");
        assert_eq!(num("-9223372036854775808"), "-9223372036854775808");
        assert_eq!(num("1000000000000000000000000000000"),
                   "1000000000000000000000000000000");
        assert_eq!(num("-0"), "0");
        assert_eq!(num("42"), "42");
    }

    #[test]
    fn del_is_escaped_in_values_and_keys() {
        let v: Value = serde_json::from_str("{\"a\\u007fb\": \"x\\u007fy\"}").unwrap();
        let mut out = String::new();
        write_canonical(&v, &mut out);
        assert_eq!(out, "{\"a\\u007fb\":\"x\\u007fy\"}");
    }

    #[test]
    fn duplicate_keys_are_refused_at_any_depth() {
        assert!(reject_duplicate_keys("{\"x\": 1, \"x\": 2}").is_err());
        assert!(reject_duplicate_keys("{\"x\": {\"y\": 1, \"\\u0079\": 2}}").is_err());
        assert!(reject_duplicate_keys("{\"x\": [{\"z\": 1, \"z\": 2}]}").is_err());
        assert!(reject_duplicate_keys("{\"x\": 1, \"y\": 2}").is_ok());
        assert!(reject_duplicate_keys("{\"x\": \"a,b}c\", \"y\": 2}").is_ok());
    }
}
