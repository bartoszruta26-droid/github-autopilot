# Benchmark A/B
Porównuj identyczne zadania na osobnych gałęziach z tego samego SHA, z tym samym modelem i zakresem. A: bez AutoPilot; B: z AutoPilot. Minimum trzy pary sesji. Zapisuj wersję wtyczki, czas, liczbę odczytów, zapisów, błędów, zweryfikowanych jednostek, interwencji użytkownika i przyczynę końca. Nie utożsamiaj liczby commitów z liczbą zadań. Nie szacuj niedostępnych liczników tokenów. Wyniki nieobserwowane oznacz null. Porównuj medianę jednostek na sesję i interwencji na jednostkę; kontroluj regresje. Nie deklaruj poprawy bez wyników obu grup.

## Wydajność 0.27
Dla porównania NATIVE/FALLBACK zapisuj rzeczywisty tryb i źródłowy SHA w notatkach pomiaru; porównuj sesje o równoważnych uprawnieniach. Rozdziel rzeczywiste odczyty od wykorzystania niezmiennej treści. Nie licz CACHE_HIT jako nowego odczytu. Algorytm grafu jest testowany także na długim łańcuchu, lecz nie jest to dowód większej przepustowości ChatGPT.
