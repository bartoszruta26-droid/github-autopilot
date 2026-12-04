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
