# Hybrid Engine — rozszerzenie wykonawcze 0.42–0.44
Zatwierdzony kierunek: maksymalizować liczbę niezależnie zweryfikowanych zadań na godzinę, nie samą szybkość mikrojądra. Bazą jest PR #96, 85c413aced74cc899624f59565d852f6f7ed0039; CI 47396010280 i 47396010319 SUCCESS. PR #95 d11d438e0c279c347dbf05ed1c145f87fce16455: CI 47395677874 i 47395678012 SUCCESS; uzgodnić oba niezależne branche przed integracją. Brak upoważnienia do automatycznego scalenia lub publikacji.

## Decyzja architektoniczna (warunkowa)
Rust — koordynacja, izolacja, kolejki i stan; C++ — kandydat dla zmierzonych kosztownych obliczeń; ASM/intrinsics — tylko gorące ścieżki z równoważnością i wykazanym zyskiem; Python — adaptery, referencja, testy i fallback. Markdown pozostaje instrukcją hosta. Native runtime nie jest obecnie potwierdzony w ChatGPT. Nie przepisywać stabilnego koordynatora bez pomiarów pełnej sesji.

## Rozwinięcie kolejki
Identyfikatory poniżej są podzadaniami istniejących AP, nie nowymi pakietami ani zmianą numeracji AP-001–132. Wersje 0.42.2/0.42.3 i 0.43.2/0.43.3 są planowanymi etapami uzupełniającymi, nie wydaniami; 0.43.1 zachowuje dotychczasowe dokumenty/audio i dodatkową macierz wątków.

| Etap | Podzadanie | Kryterium akceptacji |
|---|---|---|
| 0.42.2 | AP-109.a | Uzgodnić PR #95 i #96, kontrakt Rust/C++ FFI, błędy, izolację i Python fallback; pełny CI. |
| 0.42.2 | AP-111.a | Macierz x86-64/AArch64, Linux/Windows warunkowo; ABI, ASan/UBSan, SBOM, SHA, licencje. |
| 0.42.3 | AP-109.b | Zmierzyć wywołanie zimne/ciepłe, kopie, batching, pamięć i wyzerowany workspace; bez niejawnego dispatch. |
| 0.43.0 | AP-112.a | Faktyczne capabilities CPU i OS, scalar fallback, AVX2/AVX-512/NEON wyłącznie po potwierdzonym wsparciu. |
| 0.43.0 | AP-113.a | Scalar/SSE2/AVX2 intrinsics/ASM: pełna równoważność bajtów, granice i brak overread; pomiar p50/p95. |
| 0.43.0 | AP-114.a | Ocenić ASM vs intrinsics/auto-vectorization; brak istotnej przewagi = pozostawić prostszy wariant. |
| 0.43.1 | AP-105.a | 1/2/4/8/16 wątków na rozłącznych fixture, wall time, throughput, contention, RAM; ograniczenia hosta odrębnie. |
| 0.43.2 | AP-112.b | O2/O3, LTO, PGO na identycznych fixture; rozdzielić trening/test PGO, koszt kompilacji i runtime. |
| 0.43.3 | AP-122.a | RSS, p50/p95, energia i temperatura tylko z rzeczywistego czujnika; UNKNOWN w przeciwnym razie. |
| 0.44.0 | AP-118.a | ONNX CPU/GPU/NPU, dokładność, transfer, init, RAM, licencje, SHA i fallback. |
| 0.44.1 | AP-121.a | Rekomendacja runtime per workload/host z pomiaru, nie z nazwy języka; nieaktywna bez właściwych bramek. |
| 0.44.1 | AP-123.a | A/B pełnej sesji 3/9/27 zadań, co najmniej trzy niezależne pary; commits i zweryfikowane zadania oddzielnie. |

## Protokół przyjęcia
Przed porównaniem ustalić workload, kompilatory, sprzęt, konfigurację i progi. Dla mikrojądra: identyczne wyniki, co najmniej 11 próbek na wariant, mediana i p95; promować wyłącznie gdy mediana poprawia się o >=10% i p95 nie pogarsza się o >5% w docelowej klasie danych, powtórzone na co najmniej dwóch właściwych środowiskach. To progi robocze, nie zmierzony zysk. Pełne CI, kontrola granic i autoryzacji obowiązują niezależnie od wyniku. End-to-end: weryfikowane jednostki/godzinę, brak regresji, rzeczywiste czasy I/O i CI; prawo Amdahla tylko model. Nie obchodzić limitów, nie obniżać testów, nie mylić pomiaru lokalnego z wykonaniem hosta.

## Bieżące zadanie
AP-113.a: izolowany test x86-64 SSE2 ASM vs AVX2 intrinsics vs scalar; brak uruchomienia AVX2 jeśli CPU/OS nie wspierają. W pierwszej kolejności test skanera; potem integracja do pełnego APNC1 i pomiar FFI. Nie włączać produkcyjnie.

## Evidence checkpoint — AP-113.a / AP-112.b
PR #97, exact head f8627d0d7a7fe56e77ae54f9eaba2ca300eae178: five CI workflows SUCCESS (47397197086, 47397197212, 47397197150, 47397197061, 47397197048). SIMD run 47397197212 job 145265771120 completed compile, sanitizer, guard-page tests, summary and upload. Artifact 15877010550, server-reported SHA-256 ad9b175fa90b7fb686d80d1baad04fe1b77e728eaac0a8b1185dbffbed358afd; values read from the exact job log, not a local rerun. 3,174,723 equivalent comparisons per variant, 11 samples per size. Median ns (scalar / SSE2 / AVX2): 16 B 13.6996 / 2.77789 / 14.3013; 32 B 25.8287 / 3.39578 / 4.01195; 64 B 58.7267 / 5.58256 / 4.32131; 256 B 208.087 / 16.3643 / 7.72299; 1024 B 805.33 / 60.8335 / 22.562; 4096 B 3192.63 / 245.713 / 94.2555. One environment, valid-path hot scanner only. No full APNC1 or host speedup inference. Keep AP-113.a PARTIAL pending second comparable environment and end-to-end checks.

Follow-up branch perf/0.43-avx512-adaptive-scan adds experimental AVX-512F/BW, gated at runtime, no globally enabled AVX instructions, SSE2 tail; fixed trial thresholds AVX2 >=64 B, AVX-512 >=256 B (hypotheses, not tuned conclusions). Expanded offsets 0–63, lengths 0–193, all byte values at boundary positions, guard pages, sanitizer halt-on-error. Each variant should pass 9,499,139 comparisons per compiler profile. Same runner O2, O3, O3-LTO; record compiler, CPU, binary SHA, compilation wall time, all raw samples, medians and p95. No runtime promotion before results. PGO needs independent training/test fixtures; AVX-512 thermal/frequency effects, mixed valid/invalid paths, AArch64/NEON, full FFI pipeline and real host throughput remain open. PR #95 integration prerequisite stays open. No version release or merge.


## Integrated candidate checkpoint — 2026-12-04
Base PR #136, exact SHA 0d48193c1a6e378db37911b0cd77994a58a03c9b: all four workflows SUCCESS (47431682743, 47431682873, 47431682746, 47431682774); all five jobs passed. This is the verified ancestor, not a result for the new candidate.

Reconciled source branches (no change to historical PRs):
| Package | Source PR and SHA | Integration |
|---|---|---|
| AP-109 | #109 18d655eeeb14d719591a5421e4ebedc53fa971e7 | Bounded local process adapter, corpus count from current oracle, cancellation group cleanup |
| AP-110 | #111 18b2c62bbac282e3b937129e7103ea9c6177c6ee | Go standard-library comparison on current corpus |
| AP-111 | #112 d66f1124d50fcbe207ba738382824a9e94bc2ea7 | Reproducible x86-64/AArch64 builds, partial SPDX inventory |
| AP-112–114 | #98 7e499fd41743928ff541e4cc566124135e30927e; #104 eff8a0ba07367d9b9f14a76c23ec13b84dca7a02 | Guarded SIMD scanner, adaptive C++ and NEON, isolated resource evidence and direct negative native tests |
| AP-105.a | #102 1147dfd59d091c9e686de4bf59988b05168872ea | Independent local worker and persistent pool benchmark |
| AP-115 | #106 fdf5817dcc7ab2746225e1dcfbc8aa2d6ec28542 | Bounded archive inventory, component trie collision checks and compression experiment |
| AP-116 | #108 337046b3d8a9af6b1a4d1a4cd7f74bc19a9730fb | SoXR/SWR experiment and bounded spectral analysis |
| AP-117 | #107 e435e57eb46e5747024e848e7d5fb91230b26ffa | Bounded WASM baseline/SIMD builds and current differential corpus |

Candidate branch: candidate/native-ap109-ap115-reconcile-20261204. Current work is VERIFY, not a published version or production enablement. All transferred modules require new exact-head CI, including ARM runner, synthetic benchmark equivalence, resource and binary identity checks. Process isolation is not a security sandbox; the WASM experiment is Node only; audio resampling does not establish restored bandwidth or listening quality; partial SPDX is not license clearance. Host-phase baseline, actual authorized transport, full historical acceptance and release gates remain open. Next action: review the integrated candidate CI/job and artifact evidence; correct actual failures, then reconcile still-independent compiler PGO, full FFI comparison and remaining historical branches. No merge or publication requested or performed.

## Historical AP-118 evidence recovered from PR #105

The following section is archived verbatim from candidate `69a737b9dc196cfc2a647a8d38703c3bf6186334`, document blob `a6702237c42930f4994fdc4ffb02ecddce600f6b`. Historical candidate statements do not describe the current queue or release state.

## 0.44.0 — AP-118 provider evidence candidate
PR #104 exact head eff8a0ba07367d9b9f14a76c23ec13b84dca7a02, all eight exact-head workflows SUCCESS. ARM and x86 resource evidence retained in PR #104; no Android runtime or power evidence. Start AP-118 on candidate/0.44.0-onnx-provider-evidence, without release or production activation. Existing BWE audio contracts remain intact. Added independent conservative classification of provider availability, initialized session and actual kernel profiling events; mixed or unattributed events never qualify as full requested placement. Non-CPU provider placement is not proof of physical accelerator execution (providers may use CPU internally). Original synthetic MatMul/Relu graph, opset 13, deterministic inputs, exact model SHA and numerical parity checks, 32/128/512 matrices, 1/2/4 threads as observed affinity permits, 3 warmups and 11 host-array latency samples. Profiled session and timed session distinct; timed node placement not independently reprofiled. CI uses existing pinned CPU runtime (numpy 2.2.6, onnx 1.18.0, ORT 1.22.1). CUDA/QNN/NNAPI requests unavailable are NOT_RUN, not successful tests. Model has no downloaded weights or external data. Device-only transfer, hardware utilization, energy, temperature and host speedup remain unknown. Context7 checked ORT Python provider/fallback API; current docs served because exact 1.22.1 version not indexed, so CI validates actual version. AP-118 PARTIAL until actual accelerator/model evidence, bounded real workload and independent repeat; AP-119/120 depend on authorized accessible hardware and remain open. No automatic installation on Android or changes to schedules.

## AP-118 integrated benchmark checkpoint — 2026-12-05

Merged PR #236, exact head `358d92507652289c24c9c17fc95dc63ebc2ff912`, merge `b15e33dca11ece0a9d411cc7b957729ce068b129`. All three workflows passed: 47560864333 (general CI), 47560864346 (release compatibility), 47560864382 (ONNX CPU). The exact ONNX job 145801575658 reported 17 tests, 9 CPU configurations with two CPU kernel events each and numerical parity, 11 samples each; 27 accelerator configurations explicitly NOT_RUN. ORT 1.22.1, Linux x86_64, 4 affinity CPUs. Median host-array latency including transfer (ns):

| Matrix | 1 thread | 2 threads | 4 threads |
|---|---:|---:|---:|
| 32 | 6531 | 6629 | 7244 |
| 128 | 34905 | 35731 | 42325 |
| 512 | 1806617 | 1272416 | 2681528 |

Artifact 15949263520, server-reported ZIP SHA-256 `8579a4eefe56bbabfe43e023850059efe5a3275e0e87c5608adbd741a3297efa`. Four duplicate auxiliary thread keys ignored in one profile under the narrow pinned-runtime rule; semantic evidence fields remain strict. Results are one synthetic runner observation, not a physical GPU/NPU benchmark, production acceleration or measured host improvement. AP-118 remains PARTIAL. No version release or deployment.

## Historical #149 candidate records — recovered 2026-12-06

The following two sections are transcribed verbatim from historical PR #149, exact head `76e7914c2dbd0bbcd06ad104dd0151be8278d536`, document blob `f252fc51057d4c15659e69dc67097c6b0990cb55`. They are preserved historical claims and references, not newly reproduced measurements or current release status. No old CI or artifact is treated as current acceptance; the current integrated gates remain mandatory.

## AP-112.b — held-out GCC PGO evidence, 2026-12-04
Exact measured candidate: PR #142, f640d8d95531d4cbb14e8d677aa8deb84e384eb5. SIMD CI 47441396196 SUCCESS; all eleven observed workflows succeeded at this exact head. Artifact 15898891949 downloaded; independently computed SHA-256 00fa228b0c19ae65663f64dc11ee851050d58d6cc9cac5d1fecfd6c228cfba31 matches the server receipt. Report APNC1-SIMD-3. Intel Xeon 6975P-C, fixed synthetic training lengths 19/37/79/191/333/777/1537; timed lengths disjoint from training sizes. GCC instrumented build 1.37 s; reported training wall time 0.00 s at the recording precision, not zero actual work. Missing-profile and coverage-mismatch warnings are errors. Profile digest recorded; each timed group has 11 samples and passes the existing differential/guard-page tests.

Adaptive scanner timings in ns (median / p95):

| Bytes | O3 | O3-LTO | O3-PGO |
|---:|---:|---:|---:|
| 16 | 2.633 / 2.725 | 2.845 / 3.158 | 3.251 / 3.498 |
| 64 | 4.212 / 4.716 | 3.590 / 4.473 | 4.615 / 4.852 |
| 256 | 6.055 / 7.201 | 5.004 / 6.934 | 4.622 / 5.069 |
| 1024 | 13.706 / 17.349 | 13.702 / 14.209 | 14.546 / 16.642 |
| 4096 | 55.833 / 57.309 | 55.673 / 57.394 | 56.692 / 58.608 |

Decision: PARTIAL / no universal PGO promotion. On this runner the 256-byte median improves by approximately 23.7% vs O3, but 16, 64, 1024 and 4096 regress. Retain O3 as existing baseline; repeat on another appropriate CPU, use full APNC1 FFI and mixed valid/invalid timed fixtures, compare total build/training amortization. This is a scanner experiment, not evidence of ChatGPT throughput or actual host SIMD dispatch. No production flag changed. Documentation commit refers to the measured predecessor, not to a newly executed benchmark.


## AP-105–118 integration checkpoint — 2026-12-05
Integrated parent 7671781d69c694de62b94d40b8d989c81d574b4b (PR #149): all thirteen exact-head workflows completed SUCCESS. Eight constituent PRs #141–148, 18 work commits, 21 exact source blobs. AP-118 real CPU trace test passed in CI 47443604222 (job 145427330980; 52 tests). Go fuzz 47442438751: 710691 executions, PASS; independent differential 386 per backend. WASM 47442460038: 772 verified cases per build; baseline and simd128-enabled memory ceiling 67108864 bytes, observed peak 6553600 bytes; actual SIMD instructions not confirmed. Audio 47443015477: 16/16 spectral gates, maximum selected image/alias amplitude 3.931619447e-6. All three downloaded artifact digests independently matched server receipts.

Second PGO measurement: parent 7671781d69c694de62b94d40b8d989c81d574b4b, run 47443967261, artifact 15897484819 SHA-256 2d5c6547b5969e4006bf6cc385cb3ba94a18492659d1391b8b01219f177e766d independently verified. AMD EPYC 7763, adaptive scanner 256 B O3 median/p95 9.979/10.506 ns, LTO 8.646/10.493 ns, PGO 9.571/10.936 ns. Intel result does not generalize to this second CPU: PGO gains only 4.1% median vs O3 at 256 B, with p95 higher. Retain conditional/no universal promotion. Different CPUs and separate runners; not full host evidence.

AP-115 follow-up PR #150 adce1b176ee4e4f366328f96eb0b354036e1d563: 47444488517 and 47444488492 SUCCESS. Physical stored/DEFLATE stream integrity closes forged-prefix-size/CRC regression; exact source blobs reconciled against prior b17ed0eb81a6da88afa84f61da759cdbbe16e558. Current candidate requires new exact-head integrated CI. No main merge, publication, native dispatch or hardware acceleration claim. Remaining: full end-to-end host throughput, GPU/NPU actual execution, production authorization and release gates.
