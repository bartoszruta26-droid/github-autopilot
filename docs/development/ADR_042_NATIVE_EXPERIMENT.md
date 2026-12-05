# ADR-042-EXPERIMENT — bounded native immutable identity kernel
Status: experimental preparation for AP-106–108; not an accepted version or released transport.

## Motivation and decision
Verified PR #90 baseline (CI 47384559023, synthetic) measured validating read planning at 286783 ns median for 27 requests with three unique identities. PR #91 compares equivalent planner modes with and without local validation reuse. No comparable host workload or measured CPU share exists. Keep Python orchestration and packaged Markdown/YAML as authoritative. Do not rewrite the coordinator, authorize a process, change provider limits or enable native execution merely because this experiment exists.

Compare a pure Python/Rust sub-operation: validate immutable repository/commit/path identity and deduplicate with stable first occurrence. This is a bounded sub-operation of read planning, not the full planner: secret/excluded paths, authorization, tree/blob size, required sources, evidence, CAS and mutable state remain the responsibility of the existing Python/host workflow. No claim of equivalent full AutoPilot work. C/C++, Go and WASM remain alternatives for separate equal-function evidence. Rust is a dependency-free candidate for this isolated experiment, not a GO decision. ASM is not justified yet.

## APNC1 wire protocol
- Binary stdin/stdout only; ASCII header `APNC1\n`, then zero or more UTF-8 records terminated by LF. Each record has exactly three TAB-separated fields: repository, 40 lowercase hex commit, normalized relative path. No CRLF, embedded TAB/LF, NUL or C0/DEL in fields; no replacement decoding. A header alone is valid. Input at most 1 MiB and 10,000 rows, output no larger than input. UTF-8 path semantics follow immutable_read_key; repository ASCII allowed alphabet and lowercase canonicalization; path case and Unicode are unchanged. No trailing blank rows, partial records or version negotiation.
- Stable first-occurrence unique keys (canonical lowercase repository, exact commit and path). Entire input is validated before any output; invalid input yields no stdout and exit 2, I/O failure exit 3. No sensitive source text in error messages. Success exit 0. No filesystem reads/writes, network, authorization decisions, shell invocation or dynamic code execution in the kernel.
- Python reference is the contract oracle; differential tests compare full bytes and rejection. Unsupported/unrepresentable data stays on existing Python path; no production dispatch added. Bound input externally, use a dedicated process with timeout and cancellation at caller, verify pinned binary and toolchain before any future integration. A failed native attempt may not trigger a retry of an external effect; this pure kernel has no such effect.
- Compare identical complete APNC1 outputs, reject mismatches, and include process startup, encoding, decoding and transfer in elapsed wall time. Report sample size, median/p95, exact source and actual compiler; retain results for small/large workloads. Native correctness is independent from speed. Experimental CI does not establish host/Android/ChatGPT runtime support or version acceptance.

## Acceptance gates
AP-106: verified host-phase baseline and actual supported transport, plus measured alternatives. AP-107: reviewed versioned contract, bounds, error and cancellation policy. AP-108: actual compile/test, differential cases, equal-function measurements, release build and proof of no production enablement. All remain subject to prior roadmap gates. A candidate may be evaluated on an isolated branch while 0.41 is PARTIAL. No publication.

## First observed experiment (unoptimized Python oracle)
Exact source f5f2e3e28bc2eb3dcde0dcbb1e25dc41c8aef41b, native CI 47387107517 and full CI 47387107884 both SUCCESS. Artifact 15866658260 SHA-256 8776199c50811451f65870c17040caaec2c7053827ed7fac259b34155d36c4c1 verified; binary SHA-256 e556c9d42e505f82b36774c3d924da22deddf977660dbf3af6a630d174e29962. Observed rustc/cargo 1.100.1, x86_64-unknown-linux-gnu; 115 differential cases, seven samples per variant. All outputs equivalent. Medians in ns:

| Rows/unique | Python oracle | Rust process inclusive |
|---|---:|---:|
| 3/3 | 27862 | 776618 |
| 9/3 | 62542 | 780353 |
| 27/3 | 181198 | 800744 |
| 27/27 | 193646 | 795856 |
| 270/27 | 953759 | 893000 |
| 2700/270 | 9334855 | 1814301 |

The native process is slower on small workloads and faster versus the uncached oracle at 2700 rows (~5.15x). This is not a full planner or host comparison. The follow-up adds memoized Python as an equal-function competitor, rotates timing order, and freezes a local advisory policy in source: at least seven samples and 115 differential cases, median ratio at least 1.2 and p95 ratio at most 1.0. Passing means REPEAT_LOCAL_EXPERIMENT, not production GO; failing means KEEP_PYTHON, missing evidence PARTIAL. The policy does not apply retrospectively as a predeclared threshold to the first experiment. Recheck exact candidate CI, actual compiler and artifact. No auto-dispatch, Android/host support or accepted 0.42 version.

## Follow-up verification and checkpoint (2026-12-04)
PR #135 source f00b6e3d075700cf00a9736b396d67973cd6d2f6: FFI CI 47429605903, C++/ASM CI 47429605934, and full CI 47429606009 all SUCCESS (compare, verify and bwe-cpu jobs successful). No transfer of those test results to a changed candidate. Follow-up branch fix/apnc-validation-followup-20261204 extends ABI argument/output checks (11 per library), preallocates only bounded synthetic frames, validates report source/binary identity, sample counts and statistics independently, rejects malformed advisory observations and FFI output framing, and adds a typed bounded request/canonical response codec. All three native workflows retain exact commit/tree/run/attempt/job provenance. The synthetic timing policy remains advisory; no host runtime, production dispatch, release or end-to-end speedup is established. AP-106–108 stay PARTIAL pending new CI and original host gates. Next: reconcile exact candidate job results, inspect raw reports, then assess further native transport/equivalence work without duplicating verified changes.
