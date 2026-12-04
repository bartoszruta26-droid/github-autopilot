package pl.gov.obywatel.android

import java.util.Base64

// Local synthetic interop probe; no network, Android device, or transport.
fun main() {
    val request = BridgeRequest("1.0", "request-1", "session-1", "op-1",
        "mobywatel", "health", 1000, 2000, emptyMap())
    val decoder = Base64.getDecoder()
    System.`in`.bufferedReader().lineSequence().forEach { line ->
        val fields = line.split(' ', limit = 3)
        val data = decoder.decode(fields[2])
        val now = fields[1].toLong()
        val result = when (fields[0]) {
            "manifest" -> BridgeWireCodec.matchesLocalManifest(data).toString()
            "request" -> (BridgeWireCodec.decodeRequest(data, now) != null).toString()
            "receipt" -> BridgeWireCodec.decodeReceipt(data, request, now).let {
                "${it != null}:${it?.matchesLive(request, now) == true}"
            }
            else -> error("unknown probe mode")
        }
        println(result)
    }
}
