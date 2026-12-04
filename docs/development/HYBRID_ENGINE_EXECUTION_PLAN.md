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
