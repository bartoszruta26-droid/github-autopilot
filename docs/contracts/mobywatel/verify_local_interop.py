"""Explicit local interop probe; compile the documented Kotlin jar before invoking."""
import base64
import json
from pathlib import Path
import subprocess
import sys

from autopilot import android_bridge_protocol as p


def wire(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode()


def run(jar):
    root = Path(__file__).resolve().parent
    base = json.loads((root / "bridge-v1.local-manifest.json").read_text())
    cases = json.loads((root / "bridge-v1.manifest-fixtures.json").read_text())["cases"]
    request = dict(protocolVersion="1.0", requestId="request-1", sessionId="session-1",
                   operationKey="op-1", target="mobywatel", command="health",
                   issuedAtMs=1000, expiresAtMs=2000, arguments={})
    receipt = {k: request[k] for k in p.IDENTITY} | dict(completedAtMs=1100, result={"kind": "health"})
    checks = []

    def add(kind, raw, now, expected):
        checks.append((kind, raw, now, expected))

    for case in cases:
        add("manifest", wire(case["value"]), 1100, str(case["valid"]).lower())
    manifest = wire(base)
    for raw in [manifest+b'{}',
                manifest.replace(b'"transport":', b'"transport":"NONE","transport":'),
                manifest.replace(b'LOCAL_MODEL', b'LOCAL_\xffMODEL'),
                manifest.replace(b'LOCAL_MODEL', b'LOCAL_\\u007fMODEL'),
                manifest.replace(b'"NONE"', b'true')]:
        add("manifest", raw, 1100, "false")

    req = wire(request)
    for raw, expected in [
        (req, True), (b' \t'+req+b'\n', True),
        (req.replace(b'request-1', b'request-\\u0031'), True),
        (req.replace(b'"requestId":', b'"requestId":"other","requestId":'), False),
        (req.replace(b'"requestId":', b'"requestId":"other","requestI\\u0064":'), False),
        (req.replace(b'"issuedAtMs":1000', b'"issuedAtMs":1000.0'), False),
        (req.replace(b'"issuedAtMs":1000', b'"issuedAtMs":1e3'), False),
        (req.replace(b'"issuedAtMs":1000', b'"issuedAtMs":true'), False),
        (req.replace(b'"issuedAtMs":1000', b'"issuedAtMs":null'), False),
        (req.replace(b'"issuedAtMs":1000', b'"issuedAtMs":01000'), False),
        (req.replace(b'"issuedAtMs":1000', b'"issuedAtMs":9223372036854775808'), False),
        (req.replace(b'"arguments":{}', b'"arguments":{"a":{"b":{}}}'), False),
        (req.replace(b'"arguments":{}', b'"arguments":[]'), False),
        (req.replace(b'request-1', b'request-\\u007f'), False),
        (req.replace(b'request-1', b'request-\\ud800'), False),
        (req.replace(b'request-1', 'ręquest-1'.encode()), False),
        (b'\xef\xbb\xbf'+req, False), (req+b' '*4096, False),
    ]:
        add("request", raw, 1100, str(expected).lower())

    for now, expected in [(1100, "true:true"), (1999, "true:true"),
                          (2000, "true:false"), (2001, "true:false"),
                          (1099, "false:false"), (-1, "false:false")]:
        add("receipt", wire(receipt), now, expected)
    add("receipt", wire(dict(receipt, sessionId="other")), 1100, "false:false")
    add("receipt", wire(dict(receipt, result={"kind": "error", "code": "DENIED"})), 1100, "true:true")
    add("receipt", wire(dict(receipt, result={"kind": "health", "private": "synthetic"})), 1100, "false:false")

    def python_result(kind, raw, now):
        if kind == "manifest":
            return str(p.matches_local_manifest(raw)).lower()
        try:
            value = p.decode_message(raw)
        except ValueError:
            return "false:false" if kind == "receipt" else "false"
        if kind == "request":
            return str(p.valid_request(value, now)).lower()
        return ":".join(str(x).lower() for x in [
            p.valid_receipt(value, request, now), p.valid_live_receipt(value, request, now)])

    inputs = "".join(f"{kind} {now} {base64.b64encode(raw).decode()}\n"
                     for kind, raw, now, _ in checks)
    output = subprocess.run(["java", "-jar", str(jar)], input=inputs, text=True,
                            capture_output=True, check=True, timeout=30).stdout.splitlines()
    if len(output) != len(checks):
        raise AssertionError("Unexpected number of Kotlin results")
    counts = {}
    for i, ((kind, raw, now, expected), kotlin) in enumerate(zip(checks, output)):
        py = python_result(kind, raw, now)
        if kotlin != py or py != expected:
            raise AssertionError((i, kind, now, expected, kotlin, py))
        counts[kind] = counts.get(kind, 0) + 1
    print(f"Local Kotlin/Python {len(checks)}/{len(checks)} passed: {counts}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: PYTHONPATH=. python docs/contracts/mobywatel/verify_local_interop.py <compiled-jar>")
    run(Path(sys.argv[1]))
