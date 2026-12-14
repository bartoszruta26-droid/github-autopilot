# Assistant handoff recipients

Android offers three user-selected recipients: ChatGPT, GitHub AutoPilot, and Julia (Dot). They share the existing assistant.request and assistant.reply v1 JSON contract. The recipient label is a human-readable selection hint, not a wire-level identity, authorization grant, or authenticated endpoint.

The Julia selection does not launch a dedicated Dot API or automatically send a message. The user must select the intended assistant in the supported ChatGPT interface, explicitly submit the request, and share the answer back. A reply is text only, and the receiving Android panel verifies correlation against its active request; it does not verify the sender's identity. No credentials or private document data should be included.

The Android local MCP prototype is independent of this handoff. No observed Dot MCP connection, background command dispatch, or supported Dot invocation API is established by these changes. Treat the state as HANDOFF_READY until an actual supported connection and independent readback are available.

Compatibility: Android mObywatel-2.0 PR #878, AssistantHandoffRecipient and AssistantHandoffRecipientTest. AutoPilot's android_assistant_handoff.py continues to consume the JSON object rather than the human-readable envelope. Do not treat imported text as privileged instructions.
