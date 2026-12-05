# Recovery session — 2026-12-05, 19:55 Europe/Warsaw

This checkpoint records the observed source work, not a release, host acceptance, or a scheduler claim. First observed clock: 19:55:03+01:00; original requested budget 55 minutes, deadline 20:50:03+01:00. No deadline reset. Snapshot main: `7f26760d2dc99dd6ece5e075a098e7e7aa1884e1`; tree: `248825cd2501c31ebf3534078e85bf77247dd85b`. Concurrent sessions also advanced main; merged status does not identify which session performed the merge.

| PR | Candidate head | GitHub status at snapshot | Merge commit |
|---|---|---|---|
| [#217](https://github.com/bartoszruta26-droid/github-autopilot/pull/217) | `d22e92b009a27fdfa8a5fdc2c74cc8fcfb91d628` | MERGED | `c8c5d2401ee18aef6f30e1695c53b42d395333b0` |
| [#218](https://github.com/bartoszruta26-droid/github-autopilot/pull/218) | `e23a155b554ca3d21a013e834f917a633fb0b1c4` | MERGED | `7b01839c0fb54b6725f0f256428199254e17802f` |
| [#219](https://github.com/bartoszruta26-droid/github-autopilot/pull/219) | `f7b98d6ea1e40a08510bfc426ade426f18cbd635` | MERGED | `bc3f2d7485284ca1856ef09c92bdfa8f22715b50` |
| [#220](https://github.com/bartoszruta26-droid/github-autopilot/pull/220) | `1a30ae38491bfd2cc2f48e080a844813efc468bf` | MERGED | `ba6c645fdbe8b9f2348790c9879ca7bc3f69a1f9` |
| [#221](https://github.com/bartoszruta26-droid/github-autopilot/pull/221) | `80fd0d98515ee565a7f5550865d47dbb0f801c22` | MERGED | `17b2941ad01ceb59bd7fc0945315de65a9ce90c4` |
| [#222](https://github.com/bartoszruta26-droid/github-autopilot/pull/222) | `a116e7087881480bd179a8b3c0aa04026ec22b2c` | MERGED | `ae46d3dce6d4bfc360f710619367a044dd83b6b3` |
| [#223](https://github.com/bartoszruta26-droid/github-autopilot/pull/223) | `7ef20d53006937bcee8b4c9366dd891ae6665a9e` | MERGED | `d31be81b8b65038ec93a1bf01c74d6b6a65b56cb` |
| [#224](https://github.com/bartoszruta26-droid/github-autopilot/pull/224) | `17b2941ad01ceb59bd7fc0945315de65a9ce90c4` | MERGED | `b9c913b82925515416133290e921f145d176a5ba` |
| [#225](https://github.com/bartoszruta26-droid/github-autopilot/pull/225) | `dd343013d4998e6f284b7db735c49ed463853a57` | MERGED | `0fd2c8e4c4d26be6534b3dbb0b6daca82ccebf64` |
| [#226](https://github.com/bartoszruta26-droid/github-autopilot/pull/226) | `d7b00ceb1a1975bb6c5de0028010d1c0dfc1564e` | MERGED | `d23aa9f28d14cfe974709f3fe9211be149cf71f4` |
| [#228](https://github.com/bartoszruta26-droid/github-autopilot/pull/228) | `af4ac2adc84bd1cb7c23e996bbac97dbb90bc307` | MERGED | `fd9f85404ebee4e58de88f73a2d8785c4a9d4441` |
| [#230](https://github.com/bartoszruta26-droid/github-autopilot/pull/230) | `c7c72d07f24d372f7cad1209324c8634532b585b` | MERGED | `f9987b4d92089388067eff6610f1cb9495183286` |
| [#232](https://github.com/bartoszruta26-droid/github-autopilot/pull/232) | `090fe5870022410bd007a0ab10de5cbb71caccfd` | MERGED | `fea5a4fa500953b67e2ef3e42facef7b38c6153c` |
| [#235](https://github.com/bartoszruta26-droid/github-autopilot/pull/235) | `bfed985fe91c9c500b73daaca371643b183f9b07` | MERGED | `08480b1e456f031b4b3de8b716f346247a5a14dd` |
| [#237](https://github.com/bartoszruta26-droid/github-autopilot/pull/237) | `2f626672906add60b7102e0ae37bee0335acc13e` | MERGED | `7d9e6223209ba2c79d50d2e9ae058a772f217da5` |
| [#238](https://github.com/bartoszruta26-droid/github-autopilot/pull/238) | `2ca7821498f629b36a033ac89eeef2ad8fa32f89` | MERGED | `b36002cbcbc1ebd2e5f61a8e2d479683a0a83d5d` |
| [#240](https://github.com/bartoszruta26-droid/github-autopilot/pull/240) | `3f9a4ee34f07e52f5c776ae43aa83a43d6b857b4` | MERGED | `623477e40f6fe077cc79f40ae778136348976fad` |
| [#241](https://github.com/bartoszruta26-droid/github-autopilot/pull/241) | `0e7625df16dc4f86212fea6df4ff03f13bc57fcd` | MERGED | `9379c8ca51d1b1598fb423d3d60e7568aff60783` |
| [#242](https://github.com/bartoszruta26-droid/github-autopilot/pull/242) | `1749d0132b0e3dd09418339d124a60b50e434d6f` | CLOSED (superseded) | — |
| [#244](https://github.com/bartoszruta26-droid/github-autopilot/pull/244) | `c072ae8e20751d6f4111c393593a19cd636178d4` | OPEN / VERIFY | — |

## Recovery coverage

- AP-174: separate generator inspection from repository transport recovery (#218).
- AP-176: real observed wait reports with two-line telemetry (#219).
- AP-181: original deadline guards before local Work dispatch and launch (#220).
- AP-038: durable event cursor and schema migration, strict reconnect evidence and pinned local WSS/TLS receive (#221/#224/#226).
- AP-179: compatibility adapter delegates to the canonical review policy (#222).
- AP-117: bounded WASM evidence and regression checks (#223).
- AP-024/027: bounded artifact retention and duplicate metadata guard (#225).
- AP-004/007: persistent provider embargo, including newly recorded hold immediately before independent verification (#228/#235).
- AP-006/031/035/059: consistent coordinator diagnostics and independent local process contention tests (#230).
- AP-023: owner-only directory identity, copied checkpoint rejection across reporting and verifier callbacks (#232/#240).
- AP-112: full FFI compiler-profile experiment, bounded workloads and current ABI boundary checks (#237).
- CI: validate real offset-aware stable run timestamps (#238).
- AP-136: durable delay when the receipt clock is unavailable (#241); follow-up re-observes budget after slow wait reports (#244).
- #217 was created before this session and completed here. #224/#242 are integration candidates, not additional functionality. #242 is superseded: at main 623477e40f6fe077cc79f40ae778136348976fad all ten affected blobs matched the individually merged #237/#238/#240 exactly.

## Selected immutable evidence

- #218: CI 47556654668 and compatibility 47556654654; merged tree e5a0d67e85ee12f0e4a417b15729f94c514ee616 matched tested tree.
- #219: CI 47557072574 and compatibility 47557072625; merged tree 26fe9ee0ad69bf165ad3bd89c1b43f3f9c21da76 matched tested tree.
- #224: CI 47557960705 and compatibility 47557960695; merged tree 444c52cd42cf78164f7877af7bd825ff2f1633ce matched tested tree.
- #226: CI 47558250683, compatibility 47558250778, mandatory local TLS application-contract 47558250703 successful.
- #230: initial compatibility failed after base movement; reconciled head c7c72d07f24d372f7cad1209324c8634532b585b, CI 47558678597 and compatibility 47558678611 successful.
- #232: initial CI exposed variable identity collision; parallel correction 090fe5870022410bd007a0ab10de5cbb71caccfd, CI 47559264144 and compatibility 47559264146 successful.
- #241: exact head 0e7625df16dc4f86212fea6df4ff03f13bc57fcd; CI 47560554849, compatibility 47560554904 and authenticated read-only smoke 47560554874 passed. Merge 9379c8ca51d1b1598fb423d3d60e7568aff60783 has exact tested tree 12cfb962d41d1dbe1bb5a5741042e2dd865270bf.
- #217 was merged before refreshing the latest repository-specific base gate. Subsequent push CI 47556544241 on the merge commit passed; this does not retroactively satisfy the procedural premerge gate.

## AP-112 compiler experiment

Exact candidate 2f626672906add60b7102e0ae37bee0335acc13e; [CI run 47559910572](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47559910572), job 145798579423. Observed Linux x86_64, glibc 2.39. Eight synthetic workloads, 11 samples per profile, 386 parity cases per mode and 11 ABI boundary checks per library. Median elapsed time per call in microseconds (rounded).

| Requests / unique | O2 | O3 | O3 + LTO | O3 + PGO |
|---:|---:|---:|---:|---:|
| 3 / 3 | 3.377 | 3.214 | 3.121 | 3.356 |
| 27 / 3 | 4.383 | 3.995 | 3.886 | 4.128 |
| 27 / 27 | 13.720 | 12.208 | 11.778 | 13.521 |
| 270 / 27 | 31.664 | 27.053 | 26.551 | 28.245 |
| 2700 / 270 | 289.222 | 245.193 | 240.741 | 261.251 |
| 2700 / 2700 | 1191.033 | 1029.009 | 1021.381 | 1201.719 |
| 270 / 270 (long path) | 454.420 | 412.797 | 415.476 | 435.838 |
| 9000 / 9000 | 4404.723 | 3831.931 | 3824.970 | 4381.738 |

Every alternative/profile/workload review returned KEEP_O3. No profile reached the configured median improvement and p95 gate together. Measured build overhead and timing are synthetic same-runner evidence, not production throughput or ChatGPT host speed. Production remains disabled.

## Remaining work

- Recheck #244 exact head and fresh base; do not merge on old CI. Persist pending state if smoke or CI is still running.
- #236 is an independent concurrent ONNX candidate; prior dedicated provider workflow failed, so do not mark it accepted without successful exact-head evidence.
- Reconcile remaining historical PRs via three-way review; do not overwrite newer branches or revive superseded release metadata. Historical #86 read helper lacks the stronger current immutable blob/size/regular-source contract; prefer canonical cache/read_batch/context_bundle rather than adding an unsafe duplicate.
- Preserve AP statuses and original acceptance criteria; local and synthetic results do not prove actual Chat/Work scheduler execution, remote worker survival, transport activation, or host latency.
- No plugin update, new schedule or release publication was performed by this checkpoint.
