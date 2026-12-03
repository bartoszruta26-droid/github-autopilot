# 0.39.5 — domknięcie zaległości 0.12–0.38

Zakres zatwierdzony przez użytkownika: wszystkie siedem grup historycznych L-01..L-07. Nie są to nowe wersje wsteczne ani gwarancja ukończenia testów hosta. R39-04..07 pozostają w zakresie. Nie przenoś centralnego koordynatora 0.40, Julia Bridge ani pełnego ONNX Edge Runtime do 0.39.5. Audyt Androida w historycznej grupie obejmuje rzeczywiste możliwości i pomiary, nie obietnicę GPU/NPU.

## Kolejka z kryteriami akceptacji

| ID | Linia źródłowa | Zadanie 0.39.5 | Kryterium |
|---|---|---|---|
| LEG-01 | 0.12–0.16 | Ciągłość i kolejka | Nie kończ po pierwszym zadaniu, zachowaj ACTIVE/VERIFY, nie licz commitów jako celów. |
| LEG-02 | 0.12–0.16 | Wznowienie | Świeży HEAD przed pracą, uzgodnienie skutku po przerwaniu i brak ślepego replay. |
| LEG-03 | 0.12–0.16 | Odzyskiwanie | Test timeoutu, restartu, nieznanego zapisu i konkurencyjnego ref; maksymalnie trzy próby. |
| LEG-04 | 0.17–0.19 | Adaptacja | Odtwarzanie N, wzrost N+1 po sukcesie, N-1 po przeciążeniu/regresji, zachowanie N przy awarii lub niepełnym przebiegu. |
| LEG-05 | 0.17–0.19 | Test rzeczywisty | Udokumentowany przebieg N oraz wznowienie z utrwalonym celem; brak dowodu = NOT_RUN. |
| LEG-06 | 0.17–0.19 | Integralność zadań | Niepowtarzalne ID, operationKey, zależności, dowody DONE, walidacja JSON i rewizji. |
| LEG-07 | 0.20–0.24 | Integracje | Rozpoznanie rdzenia i adekwatnych wtyczek, rzeczywiste dowody, retry tylko w zakresie. |
| LEG-08 | 0.20–0.24 | Android | Osobne testy Chat Android, przeglądarki i Work; identyfikacja brakujących możliwości i rzeczywisty pomiar E54–58. |
| LEG-09 | 0.20–0.24 | Raportowanie | VERBOSE/DEBUG 3, ASCII fallback, czasy rzeczywiste, wynik, dowody i następny krok. |
| LEG-10 | 0.20–0.24 | Wydajność | Porównanie ilości odczytów, czasu i zweryfikowanych zadań w porównywalnych sesjach; nie zgaduj oszczędności limitów. |
| LEG-11 | 0.25–0.28 | Portfel | Rozłączne kolejki, priorytet, rotacja, zależności między repozytoriami i wspólna deduplikacja. |
| LEG-12 | 0.25–0.28 | Bootstrap | NATIVE/FALLBACK/DIRECT_GITHUB, niezmienny SHA źródła, rzeczywisty odczyt celu przed raportem. |
| LEG-13 | 0.25–0.28 | Bezpieczeństwo | Walidacja identyfikatorów, zakresu i uprawnień, bez sekretów w logach, odrzucanie niepoprawnego stanu. |
| LEG-14 | 0.29–0.32 | Rejestr możliwości | Zastrzeżone przestrzenie repo/ci/plugin tylko dla właściwych dostawców, niekanoniczne ID odrzucone. |
| LEG-15 | 0.29–0.32 | Mapa repozytorium | Pełny SHA, ograniczony zakres, pominięcie sekretów i symlinków, jawne obcięcie drzewa. |
| LEG-16 | 0.29–0.32 | Selekcja kontekstu | Źródła wymagane przed opcjonalnymi, limit bajtów, świeże bloby, deterministyczny ranking. |
| LEG-17 | 0.29–0.32 | Wybór zadań | Priorytety, odblokowania, wpływ, nakład, odzyskanie znanego skutku przed nową mutacją. |
| LEG-18 | 0.33–0.36 | Tryby | ASK/PLAN/ARCHITECT bez zapisu, ACT/EDIT z kontrolą zakresu, AUTO jako jawne przejście. |
| LEG-19 | 0.33–0.36 | Diagnostyka CI | Rozróżnienie przerwania i błędu kodu, weryfikacja run/job/SHA/próby, ścisła walidacja. |
| LEG-20 | 0.33–0.36 | Przegląd kodu | Pokrycie aktualnego diff, deduplikacja usterek, ponowna kontrola po zmianie SHA. |
| LEG-21 | 0.37–0.38 | Wydanie | Aktualna baza, CI, review, dokładny ZIP, oczekiwany release ID i readback; merge/publikacja tylko po zgodzie. |
| LEG-22 | 0.37–0.38 | Pamięć | Aktualny SHA i bloby, prywatny zakres, nie ujawniaj cudzych rekordów i nie traktuj pamięci jako uprawnień. |
| LEG-23 | 0.37–0.38 | Chat/Work | Bezpośrednie integracje, kontrolowane przekazanie istniejącej sesji, receipt z właściwą tożsamością. |
| LEG-24 | 0.12–0.38 | Ewaluacja | Rozliczenie E01–E375 i pozostałych związanych z 0.39.5; kompletna macierz E01–E447, bez wymyślonych wyników. |

## Zasady rozliczenia
READY: zadanie oczekuje; ACTIVE: faktycznie wybrane; VERIFY: kod lub dokument zapisany, oczekuje na dowody; DONE: wszystkie kryteria spełnione; BLOCKED: rzeczywisty udokumentowany brak. Osobno oznaczaj testy jednostkowe, symulacje, CI i rzeczywiste testy hosta. Wymagania niedostępnego hosta pozostają jawnie otwarte. Nie wymuszaj uruchamiania innych rozmów, nie instaluj i nie publikuj bez odrębnej autoryzacji.

Początkowy stan: wszystkie LEG-01..24 wymagają rozliczenia. Poprzednie wydanie 0.39.4 ma CI 47126365436 (775 testów, 19 pominiętych); gałąź 0.40 ma potwierdzony osobny CI 47128584000 (790 testów, 19 pominiętych). Te wyniki nie stanowią dowodu zakończenia nowego zakresu 0.39.5.

## Pierwszy checkpoint
8d4fce3b4d46a4fe66eedcec2380eedadecd566f — testy regresji LEG-02, LEG-06, LEG-14, LEG-19 zapisane; CI 47129779910 oczekuje. Następny krok: rzeczywista reprodukcja i naprawa; potem niezależna weryfikacja. Zachowaj priorytet użytkownika, VERBOSE 3 / DEBUG 3 oraz profil ASCII.

## Checkpoint: utrzymanie 0.39.5
- 625fd923b7043a6a797918f54af0eb1ece119ad8: LEG-02/06/13 — wymagany obserwowany HEAD pełnego checkpointu, odrzucanie segmentów . i .. oraz NaN/Infinity; dostosowane wywołania testowe. Stan VERIFY, pełne CI oczekuje.
- 7a90a85c094bf46ad872c885c866b93bcce42dc6: LEG-14/19 — zastrzeżone przestrzenie możliwości, walidacja wejść i przerwane CI. Stan VERIFY, pełne CI oczekuje.
- e5741e5ec1b19d02a06ab3e8d83eabad83cc1636: LEG-09 — backport LIVE-ASCII, 3 testy z gałęzi 0.40, źródłowy CI 47128584000 success. Pełne CI po połączeniu pozostaje VERIFY.
- Izolowana reprodukcja 7 usterek we fragmentach poprzedniego kodu: brak świeżego HEAD, segmenty repozytorium, JSON NaN, 3 błędne przestrzenie dostawców, nieprawidłowy typ statusu CI. Nie jest pełnym uruchomieniem testów repozytorium ani testem hosta.
- LEG-24: szczegółowa macierz wszystkich 447 kryteriów w docs/verification/HOST_EVALUATION.md. Nie oznacza zaliczenia scenariuszy.
- Następna czynność: sprawdź CI dla najnowszego HEAD; napraw regresje, jeśli wystąpią. Kontynuuj LEG-01..24 w kolejności zależności, szczególnie adaptację i portfel; nie resetuj celu ani nie deklaruj rzeczywistych testów Android/Work bez dowodu.

## Kontrola rejestru dowodów
Uruchom `python -m autopilot.evidence_ledger` oraz `python -m unittest discover -s tests -p test_evidence_ledger.py -v`. Sprawdzają format i unikalność ID, przypięte odsyłacze do testów, licznik pokrycia i kompletny spis 447 scenariuszy hosta. CI_TEST_OK należy wyłącznie do macierzy implementacyjnej. W rejestrze hosta NOT_RUN wymaga pustych pól wersji/dowodu (—), a PASS/FAIL/BLOCKED wymaga dokładnej wersji kandydata 0.39.5, SHA, środowiska, poprawnego czasu UTC i niepustego odsyłacza lub opisu niezależnego dowodu. UNKNOWN dopuszczalne wyłącznie dla BLOCKED; dowody starszej wersji nie są wynikami kandydata. Liczba reported opisuje wpisy, nie zweryfikowane rzeczywiste wykonanie. Narzędzie nie odczytuje zdalnych logów ani nie potwierdza autentyczności deklaracji. Zestaw włączono do Core preflight i pełnego CI.

## Wiązanie źródła i przebiegu CI
Każdy z 15 etapów macierzy ma jedną kanoniczną deklarację SHA, run ID i odsyłacz, job ID, numer próby, liczbę powiązań oraz liczbę testów/pominiętych. `audit_stage_sources` sprawdza kolejność, kompletność i sprzeczne identyfikatory oraz dopasowanie SHA każdego wpisu do etapu. Nie pobiera logów. Osobna kontrola zdalna potwierdziła 337/337 odsyłaczy i wszystkie 10 przebiegów, oba zadania CI i dokładne head_sha; przyszłe wpisy wymagają ponownego zdalnego odczytu. Nie jest to dowód wykonania hosta.
