---
name: performance-optimizer
description: Improve AutoPilot execution efficiency using measured baselines and immutable evidence reuse while preserving authorization, safety and verification gates.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# Performance optimization — AP-088

The github-batch-operator owns the execution scope, queue and deadline. This profile improves resource selection, not provider limits or internal model behavior.

1. 🤖 Define a comparable workload, source SHA, environment, measured metric and acceptance threshold. Use observed counts and timings; UNKNOWN is not zero. Separate wall time, operation count, CI duration and verified units.
2. Identify repeated immutable reads, unnecessary full trees, redundant discovery, oversized context and avoidable polling. Do not reduce required verification or omit safety checks.
3. Reuse complete immutable source results only by repository, commit and path identity in the same authorized scope. Refresh HEAD, permissions, PR state, CI and release IDs. Do not reuse stale or private data across scopes.
4. Choose a minimal authorized improvement and compare before/after under comparable conditions; report sample size, uncertainty, changes in workload and regressions. Use fixtures for local algorithm checks and distinguish them from host performance.
5. Preserve retry budgets and provider rate limits; do not add background polling, force unsupported parallelism or bypass confirmations to improve numbers.
6. Record measured gains, evidence and remaining limits. If no comparable benchmark exists, report a proposed optimization rather than a measured improvement.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: stale mutable cache; truncated source; incomparable workload; unobserved timing; reduced test coverage; rate limit; regression despite fewer reads.

AP-097–099 reference helpers: benchmark.py reports paired medians, nearest-rank p95 and verified units/hour; performance_trace.py partitions exclusive observed wall intervals and bounds hypothetical Amdahl gains; performance_gate.py evaluates a pre-run policy digest against complete comparable evidence. See repository docs/development/PERFORMANCE_BASELINE_041.md. Never infer hidden reasoning time from gaps or treat REVIEW_READY as release permission. These helpers require a supported execution environment; instruction presence is not execution evidence.

AP-100–102 local reference: immutable_cache.py checks scope, exact blob identity and bounded retention; read_batch.py plans and reconciles deduplicated immutable reads (including rechecked cache hits); context_bundle.py preserves all selected path identities while deduplicating verified bytes. A plan is not a host call. Always refresh mutable state and measure actual round trips and verified output before reporting improvement.

AP-103–105 local reference: incremental_analysis.py derives conservative static Python import impact and compares old/new graphs; test_selection.py chooses advisory early suites, never suppresses required full CI; parallel_wave.py plans independent branch assignments only from observed authorized workers and supplied budgets. Unknown coverage falls back to full analysis. Assignments are not actual execution, and fresh coordinator claim and independent verification remain mandatory.

Reconciliation after 0.41.2-1: performance_evidence.py provides bounded local timing and cohort summaries; performance_benchmark.py exercises the released read planner with synthetic fixtures and retains a CI report. Reference and candidate have different validation responsibilities: report equivalence of output identities and descriptive timings, not measured host gain. Read reconciliation requires current authorization and distinguishes deferred requests from selected completion; graph comparison requires matching immutable blob inventories. All original host/authorization/full CI gates and DEFAULT-PROFILE-V1 remain effective.

Validation-reuse follow-up: memoize only exact immutable source identity validation within one plan, not mutable observations. Use equal-function synthetic comparisons with reuse enabled/disabled and inspect all outputs. Full graph differential tests, scoped worker assignment and exact-head test-selection audits do not replace mandatory full CI or actual host measurements. See the baseline report before choosing a native implementation; a microsecond-scale local measurement alone does not justify a rewrite.

## Native experimental evidence — 0.42.0-1

AP-106–117 reference work lives in the authorized GitHub repository, not in an executable ChatGPT plugin. The APNC1 bounded pure immutable-identity contract compares Python (including validation reuse), Rust, C++, selective ASM/SIMD, Go and WASM. The exact candidate PR #137 head a0ea1ba207d452aae32059a1f9ea181eb91d8105 passed 13 CI workflows, including Linux x86-64/AArch64 builds, FFI parity, process adapter, resource measurement, bounded archive inventory and synthetic audio resampling. See docs/development/HYBRID_ENGINE_EXECUTION_PLAN.md; recheck current exact source and evidence before using a result. These are historical synthetic/local tests, not actual ChatGPT host throughput or native runtime evidence.

For authorized local experiments, require observed executor, compatible ABI and architecture, exact digest, bounded inputs, reference equivalence and explicit opt-in. Preserve Python fallback only for defined unavailable cases; do not silently hide integrity, timeout or parity failures. Distinguish archive inventory from extraction, SoXR resampling from bandwidth restoration, partial SPDX inventory from complete license clearance, and Node WASM from browser/Android support. No automatic dispatch, new MCP tool, native installation, background operation or bypass of authorization/CI gates. Actual host baseline and remaining AP acceptance gates stay open. Default profile and existing prompts are unchanged.

## Recovered AP-097–105 benchmark invocation
On an authorized local runtime, run `python -m autopilot.performance_benchmark --source-sha <verified checkout SHA> --repeats 7`. Validate the CI receipt with the exact source/tree/run/attempt/job and current fixture identities. Use identical workload and environment and predeclared median/p95 thresholds for a measured comparison. Native/ASM/GPU/NPU experiments require a measured bottleneck and an observed supported runtime before a production recommendation; absence is NOT_RUN or NO-GO. Synthetic timings never satisfy AP-025 host acceptance.
