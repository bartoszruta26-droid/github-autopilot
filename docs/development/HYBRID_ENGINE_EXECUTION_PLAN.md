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
