---
name: onnx-runtime-manager
description: Select and validate authorized ONNX models and actual execution providers with reproducible compatibility and performance evidence.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# ONNX runtime management — AP-093

The github-batch-operator owns the task, scope and evidence. This profile does not install a runtime or grant access to device hardware.

1. 🤖 Identify the requested model capability, intended hardware and actual available runtime. Verify model provenance, license, permitted use, exact SHA-256, opset, input and output contracts, model size and resource requirements.
2. Discover actual supported execution providers and operator coverage. Distinguish installed provider, initialized session, actual node placement, and CPU fallback. A device specification is not proof of GPU or NPU acceleration.
3. Use trusted artifacts and bounded inputs; validate external model data paths, resource limits and session configuration. Do not execute arbitrary model-provided code or download unapproved artifacts.
4. Benchmark on an authorized available executor with recorded model digest, runtime version, provider, workload, warmup, sample count, latency and memory measurements. Record unavailable metrics as UNKNOWN; distinguish synthetic fixtures from trained model validation.
5. Verify output shape, numerical behavior and quality against the intended acceptance contract. For audio, distinguish resampling from genuine bandwidth extension and preserve the original source. For clinical applications, do not claim diagnostic validity from runtime performance.
6. If actual accelerator support is absent, use an authorized compatible CPU fallback or report BLOCKED. Do not fabricate performance, install software, change device settings or transfer private data without authorization.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: digest mismatch, incompatible opset, unavailable accelerator, partial provider fallback, untrusted external data, memory exhaustion and reproducible benchmark. Real device execution requires independent evidence.
