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

## Installed artifact preflight

The Android catalog now provides a user-initiated read-only check for installed models when an authenticated catalog and installation coordinator are available. The coordinator reuses its existing activation validation: current catalog trust, installed identity and task, managed artifact path, recorded digest and full artifact size/SHA-256, and current device requirements. This preflight does not set the registry active flag, start a model, or invoke inference.

The result is a local observation at the time of the check. It cannot replace a fresh check when loading a model, an actual backend initialization, or a generation test. No new fields have been added to the static MCP agentProfile object. AutoPilot must not interpret a successful preflight as evidence of live inference or a remote connection.

## Local generation diagnostic

The Android native llama.cpp provider already exists. The new user-initiated catalog diagnostic binds the request to the exact active verified GGUF version and submits a fixed synthetic text prompt with at most 16 output tokens. It requires a correlated completed local stream and releases the provider afterwards. The cooperative timeout is 120 seconds; native cleanup can take longer. No model output is exported to MCP, no tools are invoked and no persistent readiness flag is set.

This diagnostic remains conditional on a provisioned signed catalog and an active verified model. A successful local generation is not evidence that ChatGPT, AutoPilot or Dot are connected. The static MCP profile is unchanged. Android physical-device execution remains to be verified.

## Local conversation integration

The configured Android AI settings conversation can now request a single text reply using the active verified LLM and exact installed version. The local adapter collects a correlated complete stream, limits generation to 128 tokens and 4096 UTF-16 units, requests cancellation after 120 seconds, and releases native resources. It supplies only the user's current text, not the document store or prior conversation history. Replies are displayed as text, never executed as instructions. Failure does not silently trigger external processing. An unconfigured UI continues to provide deterministic local help.

This code does not provision a signed catalog or activate a model; physical Android generation and current CI must still be verified. No change to MCP tools or remote connectivity follows from the local conversation integration.

## Bounded local context extension

The Android local reply adapter accepts an optional text history from the selected conversation only. It retains at most two complete recent user/assistant pairs and at most 1000 UTF-16 units, without truncating individual messages or inserting tool results. The current question is separate. History inclusion requires a local UI selection and is disabled by default. This is not a new MCP tool or permission to access stored conversations remotely. The token budget remains enforced by the native provider, which may reject a request that does not fit.

## Local reply diagnostics and cancellation

Local reply collection now records a correlated VERBOSE start and DEBUG completion or cancellation, or ERROR failure, using the existing Android diagnostic buffer. Records contain enumerated stage/outcome/error categories, an operation identifier and elapsed time, not questions, answers, document content, credentials, or raw exception messages. DEBUG and ERROR enter the existing notification buffer subject to configured levels; VERBOSE stays in the diagnostic log. The user can stop generation before history persistence starts. Cancellation propagates and native resources are released. No additional MCP tools, remote access or live connection claims are introduced.

## Provisional local reply preview

The local reply adapter exposes accumulated, size-bounded text after each validated text event. The configured Android conversation displays it as provisional during generation and clears it on completion, failure or cancellation. Only a successfully completed correlated stream is eligible for history persistence. Preview text is never added to diagnostic logs or forwarded to another application. The MCP metadata remains static and does not attest live inference or remote connectivity.

## Local performance observations

The reply adapter reports input/output token counts from a successfully completed, correlated provider stream and monotonic elapsed milliseconds, including model resolution, generation and resource release (excluding UI history persistence). This is an in-memory local observation, not a pure decoding throughput benchmark. Native generation timing and first-token measurements remain separate diagnostics. No question, answer, model artifact path or credential is added to telemetry. No MCP capability or external execution permission follows from a successful local reply.

## Local CPU preference

The Android settings now allow choosing 1–4 CPU threads (limited further by the processor count reported at runtime), with a default preference of two. The next local conversation request applies a bounded snapshot of this preference when constructing its provider. Invalid stored values are constrained locally. The separate synthetic diagnostic retains its fixed configuration. This is a conservative configuration policy, not measured thermal, memory or throughput performance. It does not change MCP metadata, expose device controls to other applications, or grant any remote execution permissions.

## Local heap observations

Successful local replies can now display optional process-wide managed heap and native allocated heap samples before inference and after provider release. These are point-in-time samples, not peak memory, model-specific allocation, mapped model pages, or full process PSS. Missing samples do not imply zero allocation or invalidate an otherwise successful reply. The UI associates observations with the current conversation and does not persist or export them. Existing DEBUG, VERBOSE and ERROR diagnostics remain unchanged. No MCP access, permissions or transport changes follow from these observations.

## Local generation profiles

The Android user can choose SHORT (1024 context / 64 output tokens), STANDARD (2048 / 128, default), or EXTENDED (2048 / 256). Stable profile names are stored locally; unknown values fall back to STANDARD. The verified model coordinator configures the native provider with the selected context limit, and the reply adapter validates the corresponding output budget. A request exceeding the actual native token budget may fail rather than silently truncate history. These settings neither prove measured performance nor create new MCP access. The Python compatibility classifier now also checks the entire static capabilities object, including its confirmation requirement and nested agent profile; compatibility is not a live receipt.

## Local resource admission

The Android model coordinator now shares a process-local non-queuing inference admission gate between conversation replies and synthetic generation checks. A concurrent request is rejected before resolving or allocating a second model, with a redacted ERROR conflict diagnostic. The owner retains admission through cancellation cleanup and provider release. This is scoped to these coordinator entry points, not a system-wide RAM guarantee; it does not add any MCP method, remote permission, or transport.

## Fresh pre-load compatibility and failure diagnostics

The verified Android model resolver now refreshes its device compatibility observation after artifact hashing and before native allocation. A change in the observed available RAM or ABI can prevent loading; this is not a reservation or guarantee of future memory availability. The pre-load threshold is not reapplied during token decoding. Local replies retain structured diagnostic categories for provider failures, distinguish cancellation from runtime failure, and reject usage outside the selected input-token budget. These changes do not expose new MCP functions or establish external connectivity.

## Active artifact preflight and provisioning gate

Android AI settings distinguish a missing authenticated installation catalog from a configured one. An explicit local preflight verifies the exact active model version, current catalog proof, managed artifact hash and observed device compatibility without starting JNI. It records only fixed diagnostic categories and does not activate or download models. A successful preflight is not a successful generation test. Production deployment still requires an authorized root public key, its signed key bundle, independently authenticated current catalog checkpoint, signed model manifest, the matching artifact, and a release-supplied management instance. Test keys or discovery links are not substitutes. MCP remains metadata-only; no external connection is attested.

## JNI diagnostic admission

The settings JNI session check now uses the same process-local admission gate as model replies, synthetic generation checks and active-artifact preflight. It creates and closes only a small native session; a busy gate prevents native allocation. The diagnostic distinguishes contention, unavailable JNI and other failure using fixed categories and records no prompt, credentials or model path. Successful session creation is not evidence of model inference or external connectivity.

## Correlated local diagnostics

The JNI session check and active artifact preflight record a VERBOSE start and one DEBUG success or cancellation, or ERROR failure, correlated by a local operation identifier and monotonic elapsed milliseconds. DEBUG and ERROR enter the existing notification buffer subject to configured levels. The standalone Python static profile validator now provides the same fixed reason vocabulary as its capability validator; neither includes input text in its result. These are local observations or static metadata validations, not live transport receipts.

## Local text and response completion

The Android local reply path validates UTF-16 before inference, rejecting NUL and malformed surrogate sequences while preserving valid Unicode. Stored history is opt-in and limited to complete contiguous recent turns. A normal provider STOP does not guarantee factual or semantic completeness. A LENGTH completion is explicitly marked as potentially incomplete in the conversation UI. The AutoPilot static metadata decoder rejects invalid UTF-8 and escaped unpaired surrogates, while preserving the distinction between syntactically valid JSON and a compatible static profile. None of these observations attest a live remote connection.

## Completion metadata and encoding compatibility

Android PR #885 persists the optional boolean endedByLimit on the assistant message only, within the existing encrypted version-1 conversation history. Older messages remain readable without inventing a completion reason. A LENGTH marker is a local warning, not proof of semantic completeness or any remote capability. The local profile schema remains unchanged.

The static Python decoder counts UTF-8 bytes, rejects a BOM and non-JSON whitespace, and compares decoded keys, including escaped spellings, before detecting duplicates. Valid escaped Unicode keys preserve compatibility; a valid but unexpected shape remains UNVERIFIED. These checks do not attest a running model or grant access to conversation history. Physical-device generation and authenticated catalog provisioning remain separate release gates.

## Release verification

Use the [Qwen Android release checklist](qwen-release-checklist.md) to record independent catalog, device, conversation and packaging evidence. Static compatibility and desktop BWE remain distinct from physical Android Qwen inference.
