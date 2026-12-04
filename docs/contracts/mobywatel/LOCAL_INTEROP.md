# Local Python → Kotlin → Python interop evidence

Date: 2026-12-04. Android prototype source: [PR #290, b81adf7](https://github.com/bartoszruta26-droid/mObywatel-2.0/tree/b81adf7136f6b4d848c53ad4d43e4b3732c10ab6). Python source: this branch with encode_request/encode_receipt. Local compiler kotlinc + JVM and Python; no network, Android device, relay, actual health or remote execution. All identifiers and timestamps are synthetic.

Observed 4/4:
- health: Python encoded request, Kotlin decoded, local endpoint with explicit test grant produced Health, Kotlin encoded receipt, Python decoded and validated correlation.
- capabilities: identical path with Capabilities.
- denied: local authority returned null; correlated typed DENIED (not success).
- wrong_session: request session-2 with local caller session-1; no receipt.

Reproduction: obtain exact six Kotlin source files BridgeRequest, BridgeReceipt, BridgeWireCodec, BridgeGrant, BridgeLocalEndpoint, BridgeWireEncoder from the Android commit. Build with kotlinc and this minimal test-only runner:

```kotlin
package pl.gov.obywatel.android
fun main(args: Array<String>) {
    val now = 1_000_050L
    val caller = BridgeCaller("client-1", "session-1")
    val raw = System.`in`.readBytes()
    val request = BridgeWireCodec.decodeRequest(raw, now) ?: return
    val endpoint = BridgeLocalEndpoint { c ->
        if (args.firstOrNull() == "deny") null
        else BridgeGrant(c.principalId, c.sessionId, "mobywatel",
            setOf("health", "capabilities"), 999_000, 1_100_000, false)
    }
    val receipt = endpoint.handle(raw, caller, now) ?: return
    val wire = BridgeWireEncoder.receipt(receipt, request, now) ?: return
    System.out.write(wire)
}
```

Compile those six files and runner into a local jar. From AutoPilot repository root use the shared fixture and Python functions:
```python
import json
import subprocess
from pathlib import Path
from autopilot.android_bridge_protocol import encode_request, decode_message, valid_receipt

fixture = json.loads(Path("docs/contracts/mobywatel/bridge-v1.fixtures.json").read_text())
now = fixture["observedAtMs"]
base = fixture["request"]
cases = [
    ({}, "", {"kind": "health"}),
    ({"command": "capabilities"}, "", {"kind": "capabilities"}),
    ({}, "deny", {"kind": "error", "code": "DENIED"}),
    ({"sessionId": "session-2"}, "", None),
]
for changes, mode, wanted in cases:
    request = dict(base, **changes)
    output = subprocess.run(["java", "-jar", "interop.jar", mode],
                            input=encode_request(request, now), capture_output=True, check=True).stdout
    if wanted is None:
        assert output == b""
    else:
        receipt = decode_message(output)
        assert valid_receipt(receipt, request, now) and receipt["result"] == wanted
```

Production transport, authenticated authority, durable ledger, Android instrumentation, actual device and independent readback are still NOT_RUN. Do not mark AP-046/AP-069/AP-089 complete from this local interop evidence.

## Exact-source local cross-check — 2026-12-04

Observed 44/44 cases agree in Python and Kotlin: 17 static manifests (12 shared value cases + 5 malformed raw messages), 18 raw requests and 9 receipt correlation/freshness cases. Local JVM and Python only, no Android, no network, no remote health. Four source blobs were checked with git hash-object before compiling/testing:

| Source | Immutable commit | Git blob |
|---|---|---|
| BridgeRequest.kt | Android 72aea6666c9d3f9fef688fd8cbcb646d2b04f71b | faf8e88598b2b2ec2a5f967b86eb103ec9616442 |
| BridgeReceipt.kt | same | 6286445764f7aac3bbfa3c23730540db7250a071 |
| BridgeWireCodec.kt | same | 355ed14ec948eeefe67700f58436b95fe35e709e |
| autopilot/android_bridge_protocol.py | AutoPilot 87c2029458b90e9b8fa7d96ebe9e98523cef1b1c | c285256d9a8f928d456cbdd78c85d9bc1ac81b49 |

The probe sources below reproduce the local checks. The recorded result was obtained with equivalent temporary probe files and the exact implementation blobs above; this committed reproduction is not a host or Android execution receipt.

From a checkout of this AutoPilot branch, obtain the three exact Android files from the pinned commit in a local directory, verify the hashes above, then compile and run:

```sh
kotlinc /path/to/BridgeRequest.kt /path/to/BridgeReceipt.kt /path/to/BridgeWireCodec.kt docs/contracts/mobywatel/LocalInteropProbe.kt -include-runtime -d /tmp/bridge-interop.jar
PYTHONPATH=. python docs/contracts/mobywatel/verify_local_interop.py /tmp/bridge-interop.jar
```

A correlated DENIED remains an error; historical receipt correlation remains valid after expiry, active correlation does not. A static manifest never establishes transport identity or capability authorization. AP-046/AP-069/AP-089 remain partial.
