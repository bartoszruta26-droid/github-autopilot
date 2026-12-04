#![forbid(unsafe_code)]
use std::collections::HashSet;
use std::io::{self, Read, Write};

const MAGIC: &[u8] = b"APNC1\n";
const MAX_INPUT: usize = 1024 * 1024;
const MAX_ROWS: usize = 10000;

fn component(s: &str) -> bool {
    !s.is_empty() && s != "." && s != ".."
}

fn canonicalize_frame(frame: &[u8]) -> Result<Vec<u8>, ()> {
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
    if body.is_empty() {
        return Ok(output);
    }
    for line in body[..body.len() - 1].split(|&b| b == b'\n') {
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

fn main() -> std::process::ExitCode {
    let mut data = Vec::new();
    if io::stdin().lock().take((MAX_INPUT + 1) as u64).read_to_end(&mut data).is_err() {
        eprintln!("APNC1 I/O error");
        return std::process::ExitCode::from(3);
    }
    match canonicalize_frame(&data) {
        Ok(out) => {
            if io::stdout().lock().write_all(&out).is_err() {
                eprintln!("APNC1 I/O error");
                return std::process::ExitCode::from(3);
            }
            std::process::ExitCode::SUCCESS
        }
        Err(()) => {
            eprintln!("APNC1 invalid frame");
            std::process::ExitCode::from(2)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn row(repo: &str, path: &str) -> String {
        format!("{}\t{}\t{}\n", repo, "a".repeat(40), path)
    }

    #[test]
    fn stable_unique_and_unicode() {
        let input = format!("APNC1\n{}{}{}", row("Owner/Repo", "Łódź.py"),
                            row("owner/repo", "b"), row("owner/repo", "Łódź.py"));
        let expected = format!("APNC1\n{}{}", row("owner/repo", "Łódź.py"), row("owner/repo", "b"));
        assert_eq!(canonicalize_frame(input.as_bytes()).unwrap(), expected.as_bytes());
        assert_eq!(canonicalize_frame(MAGIC).unwrap(), MAGIC);
    }

    #[test]
    fn rejects_bad_paths_and_frames() {
        for path in ["", "a/../b", "/a", "a/", "a//b", "a\\b", "a\r", "a\0", "a\tb"] {
            let frame = format!("APNC1\n{}", row("owner/repo", path));
            assert!(canonicalize_frame(frame.as_bytes()).is_err());
        }
        assert!(canonicalize_frame(b"APNC2\n").is_err());
        assert!(canonicalize_frame(b"APNC1\n\n").is_err());
        assert!(canonicalize_frame(b"APNC1\n\xff\n").is_err());
        assert!(canonicalize_frame(&vec![0; MAX_INPUT + 1]).is_err());
    }
}
