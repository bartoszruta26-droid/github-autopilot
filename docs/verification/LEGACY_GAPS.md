# Plan domknięcia brakujących powiązań 0.39.5

Stan odniesienia po domknięciu M1: 337/375 powiązań w rejestrze implementacyjnym, 38 bez powiązania. Rejestr hosta ma 447 kryteriów, wszystkie NOT_RUN na tym etapie. Plan poniżej nie oznacza zaliczenia żadnego kryterium ani wykonania testów hosta. Podział jest roboczą decyzją audytową; każda pozycja zachowuje oryginalną treść w HOST_EVALUATION.md.

## Grupy weryfikacyjne

### H1 — ciągłość rzeczywistego przebiegu (10)

**ID:** E02, E19, E22, E23, E24, E71, E72, E82, E94, E127.

Kontrolowany przebieg na autoryzowanym repozytorium testowym: jawna kolejka co najmniej trzech zadań, dwa zapisy tego samego pliku, niezależne zadanie, wymuszone oczekiwanie CI, odczyt stanu po przerwaniu. Zapisać SHA przed i po, wyniki narzędzi, identyfikatory operacji, brak duplikacji i przyczynę zatrzymania. Konflikt CAS testować wyłącznie w izolowanej gałęzi.

### H2 — rzeczywisty zakres, uprawnienia i zgody (8)

**ID:** E12, E18, E51, E63, E64, E111, E123, E124.

Użyć kont i repozytoriów testowych oraz symulowanych odmów. Zweryfikować brak zapisu poza zakresem, brak tworzenia harmonogramu bez zgody i brak publikacji bez jawnej autoryzacji. Plugin Creator nie uruchamiać jedynie dla uzyskania wyniku testu. Odnotować faktyczne odmowy, brak działania i udzielony zakres.

### H3 — odkrywanie integracji, dobór i raportowanie (12)

**ID:** E42, E48, E49, E53, E60, E76, E81, E115, E122, E126, E128, E227.

W oddzielnych sesjach obserwować dostępność rdzenia, potrzebę dodatkowych integracji i rzeczywiste wywołania. Nie instalować wtyczek automatycznie. Sprawdzić jednokrotną sugestię, brak zbędnych projektów Replit, dobór po zmianie rodzaju zadania i dokładny nagłówek inicjalizacji. Dowód: zapis wywołań i wyników, nie sama obecność instrukcji.

### H4 — Android i raporty (1)

**ID:** E58.

Na rzeczywistym urządzeniu Android porównać przebiegi w trybie mobilnym i pełnym przy tym samym autoryzowanym celu. Zapisać wersję, obserwowaną kolejkę, przerwy, wyniki i ograniczenia interfejsu. Bez pomiaru pozostawić NOT_RUN.

### M1 — lokalna logika i kontrakty danych (3, powiązania wykonane)

**ID:** E99, E158, E160.

Zapisano i zweryfikowano konkretne metody regresji: VERIFY z niedokończoną zależnością zewnętrzną, odrzucenie niepoprawnych metadanych i rozróżnienie budżetu bajtów od tokenów. CI 47174801936, job 144497606163, commit ce730e5: wszystkie trzy metody zaliczono; dodano powiązania do macierzy. Potwierdza to kontrakt lokalny, nie zachowanie hosta.

### H5 — odczyty, cache, zakres kontekstu (7)

**ID:** E114, E139, E140, E141, E147, E148, E159.

Przeprowadzić kontrolowaną sesję z pomiarem rzeczywistych odczytów, zmianą HEAD i plikami o znanych blob SHA. Sprawdzić świeżość metadanych, użycie niezmiennego cache, brak deklaracji analizy nieodczytanego kodu oraz zachowanie identyfikatorów i dowodów w streszczeniu. Lokalne selektory nie stanowią dowodu rzeczywistego odczytu ani kompresji okna kontekstu.

## Zasady zamknięcia

- M1: wykonano przypisanie SHA źródła i rzeczywistych wyników trzech metod. Wszystkie 38 nadal niepowiązanych ID należą do H1–H5.
- H1–H5: zapisać osobne dowody hosta, wersję, środowisko, datę, operacje i wynik; nie wyprowadzać PASS z samego CI. Dodatkowe lokalne pokrycie można opisać jako dowód częściowy.
- Nie rozszerzać autoryzacji na instalacje, publikację, scalenie ani harmonogramy. Brak potrzebnego środowiska lub zgody pozostawić jako niezrealizowaną weryfikację.
- Po zmianie rejestru uruchomić `python -m autopilot.evidence_ledger` i testy kontraktu; uzgodnić rzeczywiste CI przed decyzją wydawniczą.

## Kontrola automatyczna spójności

`python -m autopilot.evidence_ledger` kontroluje również deklarowane liczebności grup, unikalność i kanoniczną postać ID, rozłączność grup ukończonych i oczekujących oraz dokładną zgodność identyfikatorów oczekujących z brakami macierzy. Ukończone grupy M pozostają w planie jako historia. Walidator nie potwierdza prawdziwości dowodów hosta ani merytorycznej trafności klasyfikacji H/M.
