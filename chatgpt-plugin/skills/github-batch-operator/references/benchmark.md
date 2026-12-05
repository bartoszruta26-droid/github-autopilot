# Benchmark A/B
Porównuj identyczne zadania na osobnych gałęziach z tego samego SHA, z tym samym modelem i zakresem. A: bez AutoPilot; B: z AutoPilot. Minimum trzy pary sesji. Zapisuj wersję wtyczki, czas, liczbę odczytów, zapisów, błędów, zweryfikowanych jednostek, interwencji użytkownika i przyczynę końca. Nie utożsamiaj liczby commitów z liczbą zadań. Nie szacuj niedostępnych liczników tokenów. Wyniki nieobserwowane oznacz null. Porównuj medianę jednostek na sesję i interwencji na jednostkę; kontroluj regresje. Nie deklaruj poprawy bez wyników obu grup.

## Wydajność 0.27
Dla porównania NATIVE/FALLBACK zapisuj rzeczywisty tryb i źródłowy SHA w notatkach pomiaru; porównuj sesje o równoważnych uprawnieniach. Rozdziel rzeczywiste odczyty od wykorzystania niezmiennej treści. Nie licz CACHE_HIT jako nowego odczytu. Algorytm grafu jest testowany także na długim łańcuchu, lecz nie jest to dowód większej przepustowości ChatGPT.

## 0.39.5 — analiza par i granice dowodów
Pomocnik autopilot.benchmark.analyze_benchmark porównuje pary A/B z tym samym SHA, modelem, hostem, zakresem i protokołem pomiaru (obejmującym budżet oraz ustawienia). Używaj oddzielnych gałęzi, niepowtarzalnych logicznych sessionId i odrębnych odnośników evidenceRef. Nie zapisuj rzeczywistych prywatnych identyfikatorów rozmów w publicznym raporcie. observation=HOST oznacza udokumentowaną obserwację, SYNTHETIC oznacza symulację. Wykonawca niezależnie sprawdza dowody; sam znacznik HOST niczego nie dowodzi. Starsze rekordy bez metadanych pozostają odczytywalne, ale nie kwalifikują się do porównania. Minimum trzy kompletne pary o jednolitym kontekście i wersji B dla bramki hostEvidenceReady. Brak danych nie jest zerem; każda metryka ma własną liczbę par, medianę A, medianę B i medianę różnic B-A. Zero ukończonych jednostek nie jest mianownikiem. Nie mieszaj wyników symulacji i hosta. Bramka nie potwierdza przewagi, przyczynowości ani istotności statystycznej; osobno oceniaj regresje i ograniczenia. Testy E54–58 wymagają rzeczywistego Androida, a nie danych syntetycznych.

## 0.39.5-5
Stosuj android-measurement.md do osobnego porównania FULL/MOBILE. Nie mieszaj go z A/B AutoPilot ani wynikami syntetycznymi; nie deklaruj rzeczywistej poprawy bez pomiarów.


LIVENESS-CONTINUITY-V3: stosuj kanoniczny kontrakt host-execution-contract.md. Lokalna pętla wymaga niezależnego weryfikatora; nieznany efekt, niezweryfikowane CI lub niespełnione kryteria pozostają ACTIVE/VERIFY. Pomiary lokalne nie są pomiarami hosta. Nie kończ na samym odczycie, jeżeli istnieje autoryzowana gotowa jednostka.
