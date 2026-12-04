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

## Evidence checkpoint — compiler and local concurrency
PR #98 exact head 7e499fd41743928ff541e4cc566124135e30927e: five workflows SUCCESS, including SIMD run 47398177223, main CI 47398177038. O2/O3/O3-LTO each passed 9,499,139 comparisons for 4 available variants (113,989,668 total). AVX-512BW NOT_RUN due to observed unavailable instruction support. O3 AVX2 medians 24.7865 ns (1024 B) and 91.66 ns (4096 B); O3-LTO 25.4875 and 92.371 ns. No evidence of material LTO benefit. Artifact 15877051220, server-reported digest sha256:03771c8e7734acb378386a538e6fe86692f2c9e359cf4a48c4116d3e77fada04.

Independent PR #99 exact head b25ffc1b82adbbc9e374761c3430d3ac67fc29dc: CI 47398492407 and 47398492177 SUCCESS. Four logical/affinity CPUs; Python, Rust, C++ and C++ SSE2, 1/2/4/8/16 workers; 11 samples each with exact output checks. Best 27 rows/frame: C++ SSE2 1 worker 233715.6 frames/s. Best 270 rows/frame: C++ 1 worker 46075.4 frames/s. Best 2700 rows/frame: C++ SSE2 4 workers 12433.4 frames/s vs 883.9 for Python 1 worker. Artifact 15875972537, server-reported digest sha256:3f117c4ad476227c3fadc53e3b6a5a60e15471e1412cc8aeb2061153c8fed99a. Small batches favor serial operation; pool overhead included, not persistent workers. No claim about GitHub tasks or real host throughput.

## AP-112.b — independent PGO training
Experimental fourth profile O3-PGO. Instrumented training executes only lengths 19/37/79/181/509/997/3071 with patterned valid data and deterministic invalid positions, never the timed workload or exhaustive correctness tests. Use generated profiles only for final compilation, treat missing-profile warning as error, retain profile digests, training time and separate instrumented/final build times. Timed test is unchanged from O2/O3/LTO profiles, run on the same runner. Acceptance: exact output, guard pages, sanitizers, all raw samples; report p50/p95 and amortization of extra build/training cost. Prior thresholds and second-environment requirement remain unchanged. No promotion or merge from this experiment alone.

## Evidence checkpoint — PGO and AVX-512
PR #100 exact head 2115fcb5aaee7c5031fe15bd370baea1dd06bba1; all five workflows SUCCESS (47399086784, 47399086744, 47399086824, 47399086872, 47399086830). SIMD job 145272336948 compiled and executed AVX-512BW on supported hardware, five available variants × four profiles × 9,499,139 equivalence checks = 189,982,780. Sanitizer and guard-page steps succeeded. Training 143,360 calls, 0.01 s, instrument build 1.34 s; final PGO compile 1.14 s versus O3 1.10 s on this runner. Artifact 15877018147, server-reported digest sha256:9aaf58dbd582c445f301aa4bcae5433b06bfba001ec7739613e41cadc87747d2. O3 vs PGO AVX-512 medians ns: 64 B 3.31414/2.21504; 256 B 5.77778/4.46339; 1024 B 13.892/15.145; 4096 B 57.3075/56.851. PGO not universally beneficial. No claim of energy saving, production speedup or repeatable results across two AVX-512 environments.

## AP-109.a / AP-113.a — full-pipeline integration candidate
On the isolated branch perf/0.43-adaptive-ffi-integration, compile three separately digest-pinned experimental FFI libraries (128/256/512 ceiling). CPU and OS feature detection via GCC builtins; thread-safe static initialization; SSE2 tail; no global AVX flags. Ceiling limits rather than forces ISA, thresholds 64/256 bytes are trial hypotheses. Scalar and original SSE2 libraries remain unchanged in default builds. Record actual detected capabilities, do not claim unsupported instructions ran. Full APNC1 output/rejection comparison, ABI boundary checks and timings versus Python, Rust and existing C++/SSE2. Restore the exact reference_checked parity function and seven regression tests from PR #95 on top of PR #96 workspace changes; this reconciles source changes but does not merge or close either PR. No production promotion. Acceptance still requires exact-head CI, repeated representative workload and host throughput evidence. AP-109/113 remain PARTIAL.
