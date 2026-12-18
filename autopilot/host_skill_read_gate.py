"""Advisory verification of supplied native host read observations, not a loader."""
import re


def host_skill_read_gate(plugin_id, release_id, expected, observations, *, required_hosts=('chat',)):
    """Verify Chat by default; historical cross-host diagnostics require explicit selection."""
    def label(value):
        return isinstance(value, str) and bool(value.strip())

    if not label(plugin_id) or not label(release_id) or not isinstance(expected, dict) or not expected:
        raise ValueError('Expected plugin, release and nonempty skill inventory')
    if any(not label(skill) or not isinstance(digest, str)
           or not re.fullmatch(r'[0-9a-f]{64}', digest) for skill, digest in expected.items()):
        raise ValueError('Invalid skill inventory')
    if not isinstance(observations, (list, tuple)) or any(not isinstance(row, dict) for row in observations):
        raise ValueError('Expected observation records')
    if (not isinstance(required_hosts, (tuple, list)) or not required_hosts
            or any(host not in ('chat', 'work') for host in required_hosts)
            or len(set(required_hosts)) != len(required_hosts)
            or 'chat' not in required_hosts):
        raise ValueError('Expected unique host requirements including chat')
    reasons = []
    for host in required_hosts:
        for skill, digest in sorted(expected.items()):
            rows = [r for r in observations if r.get('host') == host and r.get('skill') == skill]
            key = f'{host}:{skill}'
            if len(rows) != 1:
                reasons.append('MISSING_OR_AMBIGUOUS:' + key)
                continue
            row = rows[0]
            if (row.get('plugin_id') != plugin_id or row.get('release_id') != release_id
                    or row.get('source') != 'native' or row.get('outcome') != 'READ_OK'
                    or row.get('sha256') != digest):
                reasons.append('NATIVE_READ_UNVERIFIED:' + key)
    return {'verified': not reasons, 'reasons': reasons}


def inspect_instruction(text, version):
    """Check completeness of supplied text, never confer native host status."""
    import hashlib

    if not isinstance(text, str) or not isinstance(version, str) or not version:
        raise ValueError("Expected text and version")
    match = re.search(r'\n<!-- AP-END ([^\s]+) ([0-9a-f]{12}) -->\n?\Z', text)
    if not match:
        return "PARTIAL"
    if match[1] != version:
        return "VERSION_MISMATCH"
    content = text[:match.start()]
    if hashlib.sha256(content.encode("utf-8")).hexdigest()[:12] != match[2]:
        return "CONTENT_MISMATCH"
    return "TEXT_COMPLETE"
