---
name: performance-optimizer
description: Improve AutoPilot execution efficiency using measured baselines and immutable evidence reuse while preserving authorization, safety and verification gates.
---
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

## AP-097–105: measured performance reference
The repository contains optional Python reference helpers in performance_evidence.py, performance_reads.py, incremental_analysis.py and performance_benchmark.py. They do not execute inside ChatGPT merely because this skill is loaded. On an authorized local runtime, run `python -m autopilot.performance_benchmark --source-sha <verified checkout SHA> --repeats 7`. The report is SYNTHETIC, compares equivalent local planning outputs, and is not a measurement of GitHub API calls, model reasoning, provider quotas or host speedup. Required full CI, independent receipt/readback, scope and rate limits remain mandatory. Use complete verified blob bytes for cache reuse, fresh mutable observations, required-path checks and conservative impact fallback. Branch waves are advisory only, with repository-level exclusion for shared resources. Use identical workload/environment and predeclared median/p95 thresholds, retain sample counts and unknown observations. AP-106–123 native/ASM/GPU/NPU work requires measured evidence of a bottleneck and an actual supported runtime; absence of either is NOT_RUN or NO-GO, not a reason to assert acceleration. Do not equate synthetic timings with AP-025 host acceptance.
