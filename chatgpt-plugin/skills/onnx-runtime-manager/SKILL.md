---
name: onnx-runtime-manager
description: Select and validate authorized ONNX models and actual execution providers with reproducible compatibility and performance evidence.
---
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
