# Qwen agent profile — local metadata contract

Android mObywatel PR #878 adds a default preference for Qwen2.5-Coder-0.5B-Instruct-GGUF, qwen2.5-coder-0.5b-instruct-q4_k_m.gguf. A saved valid user preference takes precedence. The existing public discovery list is not a signed installation descriptor and does not establish a model hash, installation, or runtime readiness.

The local MCP get_capabilities result now includes an agentProfile object:
- defaultModelId: Qwen2.5-Coder-0.5B-Instruct-GGUF/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf
- status: SKELETON_ONLY
- inferenceAvailable: false
- autonomousExecutionAvailable: false

These are static metadata, not proof of a running model or a connected device. The existing read-only tools remain get_app_version and get_capabilities. No new transport, authorization, remote execution, or agent tool invocation follows from this object.

A future local inference backend needs a verified model artifact, a pinned compatible native dependency, actual model load and a bounded generation test on Android. Distinguish model preference, verified installation, registry selection, model load and measured inference. The public catalog must not bypass the verified installation coordinator. No model or credential is transferred through this contract.

Keep MCP input validation independent of LLM output. Do not send sensitive device or document data to a model or another connector based on this metadata. ChatGPT/AutoPilot/Dot live connectivity remains unverified.
