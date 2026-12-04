# AP-097–099 — protocol for measured performance
Status: PARTIAL, reference implementation only. No host benchmark collected in this change.

## Protocol
1. Freeze workload, source SHA (same task baseline for paired runs), host, model, protocol, scope, version and policy digest. Compare independent branches and sessions with distinct receipts. Run at least three comparable pairs; define small/medium/large fixtures and 3/9/27 unit workloads without interpreting planned units as completed units.
2. Collect wall time, reads, writes, verified units, interventions, regressions, termination and receipts. Unknown values remain null. Record exclusive observed intervals only, on one trace clock. Do not infer hidden model reasoning time from an unexplained gap. Concurrent activity needs separate overlap analysis.
3. Analyze paired median, nearest-rank p95, and verified units/hour using benchmark.py. Censored or mismatched runs cannot pass the host gate. Use performance_trace.py to report covered/unclassified time and hypothetical Amdahl bounds; these are not observed speed gains.
4. performance_gate.py compares a frozen policy, independent evidence and mandatory checks. REVIEW_READY is a review recommendation only, not a publication authorization. Any required evidence unavailable = PARTIAL; observed regression or insufficient verified work = NO_GO. Synthetic and local fixtures are never host evidence.
5. Keep exact-head CI and security gates. Do not reduce verification, invent tool calls, bypass provider quotas or claim native execution from a repository file. Report sample size and limitations; p95 with small samples is descriptive, not statistical significance.
6. For AP-100–105, repeat the same workload before/after, isolate communication cost, cache reuse, bytes, test selection and verified work. Real host execution requires independently available transport. No benchmark thresholds or speedup claims may be retrospectively selected.

## Current evidence
PR #83 exact-head CI passed before this branch. Existing private release remains 0.39.9-9. Local tests of the new helpers are separate from AP-025 and actual host acceptance. No 0.41 release is implied.

## AP-100–102 — immutable communication reference
Cache exact bytes only under one authorized caller scope, immutable repo/commit/path, regular complete blob, expected size and Git digest. Limit entries and bytes; verify against observed tree on every credited hit. Cache misses and evictions remain outstanding reads. The read planner groups duplicate immutable reads under budgets, reserves mandatory sources first, and reconciles each planned remote response by exact byte identity. Context packaging deduplicates identical payloads while retaining every source path and commit. Required missing data blocks, optional missing data remains explicit. Counts describe payload bytes and planned reads, not token savings or actual network calls. No mutable-state cache, actual batch transport, automatic summarization, provider quota change or independent host access is supplied. Caller authorization and provenance are external. AP-100–102 remain PARTIAL until real measurements and supported host transport.
