#![forbid(unsafe_code)]
use std::collections::HashSet;

pub const MAGIC: &[u8] = b"APNC1\n";
pub const MAX_INPUT: usize = 1024 * 1024;
const MAX_ROWS: usize = 10000;

fn component(s: &str) -> bool {
    !s.is_empty() && s != "." && s != ".."
}

pub fn canonicalize_frame(frame: &[u8]) -> Result<Vec<u8>, ()> {
    canonicalize_with_reuse(frame, false)
}

pub fn canonicalize_with_reuse(frame: &[u8], reuse: bool) -> Result<Vec<u8>, ()> {
    if frame.len() > MAX_INPUT || !frame.starts_with(MAGIC) {
        return Err(());
    }
    let body = &frame[MAGIC.len()..];
    if (!body.is_empty() && !body.ends_with(b"\n"))
        || body.iter().filter(|&&b| b == b'\n').count() > MAX_ROWS
    {
        return Err(());
    }
    let mut output = MAGIC.to_vec();
    let mut seen: HashSet<(String, &str, &str)> = HashSet::new();
    let mut validated: HashSet<&[u8]> = HashSet::new();
    if body.is_empty() {
        return Ok(output);
    }
    for line in body[..body.len() - 1].split(|&b| b == b'\n') {
        if reuse && validated.contains(line) { continue; }
        if reuse { validated.insert(line); } // Invalid records abort the entire frame.
        let line = std::str::from_utf8(line).map_err(|_| ())?;
        let mut fields = line.split('\t');
        let repo = fields.next().ok_or(())?;
        let sha = fields.next().ok_or(())?;
        let path = fields.next().ok_or(())?;
        if fields.next().is_some() {
            return Err(());
        }
        let mut parts = repo.split('/');
        let owner = parts.next().ok_or(())?;
        let name = parts.next().ok_or(())?;
        if parts.next().is_some()
            || !component(owner)
            || !component(name)
            || ![owner, name].iter().all(|s| {
                s.bytes().all(|b| b.is_ascii_alphanumeric() || b"_.-".contains(&b))
            })
            || sha.len() != 40
            || !sha.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
            || !path.split('/').all(component)
            || path.chars().any(|c| c < '\u{20}' || c == '\u{7f}' || c == '\\')
        {
            return Err(());
        }
        let canonical = repo.to_ascii_lowercase();
        if seen.insert((canonical.clone(), sha, path)) {
            output.extend_from_slice(canonical.as_bytes());
            output.push(b'\t');
            output.extend_from_slice(sha.as_bytes());
            output.push(b'\t');
            output.extend_from_slice(path.as_bytes());
            output.push(b'\n');
        }
    }
    Ok(output)
}

