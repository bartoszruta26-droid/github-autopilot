# Bramki wydawnicze 0.37 — inspiracja AgentSys Ship

1. PREPARE: ustal dokładny zakres wydania, tożsamość repozytorium i PR, głowę i bazę, wymagania ochrony gałęzi, kryteria akceptacji oraz autoryzację. Zweryfikuj diff i aktualne wyniki wszystkich wymaganych workflow zgodnie z ci-diagnostics.md. Każdy wymagany przebieg musi mieć właściwe SHA, run ID, próbę i wymagane job ID. Nie dobieraj dowolnego zielonego workflow ani nie pomijaj wymaganych kontroli. Zastosuj code-review.md; brak dowodu pokrycia, wysokie potwierdzone usterki lub wysokie nierozwiązane ustalenia blokują odpowiednią bramkę.
2. MERGE: scalaj wyłącznie na jawne upoważnienie, przy niedraftowym PR możliwym do scalenia i aktualnych obserwacjach. Porównaj głowę i bazę z przeglądanym stanem; przy zmianie odśwież dowody i testy. Użyj oczekiwanego head SHA, jeśli narzędzie to wspiera. Nie obchodź ochrony gałęzi. Po zapisie odczytaj faktyczny commit scalający i HEAD gałęzi docelowej oraz porównaj drzewo z przetestowanym. Przy różnicy przeprowadź wymagane testy na nowym drzewie i ponownie zweryfikuj przed wydaniem.
3. PACKAGE: wybierz niezmienne źródło ze zweryfikowanego commitu; porównaj inwentarz pakietu i zawartość wszystkich dodanych/zmienionych plików. Zbadaj zachowanie niezmienionych plików i metadanych, obu manifestów, umiejętności, referencji, poleceń startowych, identyfikatora oraz widoczności. Zgodność generowanego manifestu kompatybilności można potwierdzić semantycznie po jawnej kontroli. Zadbaj o licencje i brak danych poufnych. Nie deklaruj integralności ZIP bez sprawdzenia archiwum.
4. PUBLISH: odrębna zgoda obejmuje konkretną aktualizację wtyczki. Odczytaj rzeczywistą tożsamość, aktualne release ID i wersję, sprawdź zgodność pakietu i drzew oraz wzrost wersji semantycznej (metadane build nie zwiększają pierwszeństwa). Przekaż expected_release_id, gdy narzędzie go wymaga. Przy konflikcie odśwież stan i uzgodnij zmiany, nie publikuj ślepo ponownie. Nie zmieniaj widoczności ani nie zgłaszaj do publicznego katalogu bez oddzielnego upoważnienia i spełnienia warunków.
5. READBACK: po aktualizacji niezależnie odczytaj identyfikator, wersję, nowe release ID, pliki i metadane. Sam komunikat o sukcesie nie wystarcza. Przy nieznanym wyniku najpierw sprawdź rzeczywisty stan, żeby uniknąć powielenia aktualizacji. Nie nazywaj prywatnej publikacji publicznym wydaniem. Jeśli to samo wydanie już zweryfikowano, nie wykonuj zbędnej aktualizacji.
6. Raportuj stan każdej bramki, konkretne dowody, przyczynę blokady i następną operację. Dalsze niezależne zadania realizuj w zakresie, zachowując continuity.md. Nie utożsamiaj gotowości do scalenia, scalenia, publikacji i potwierdzonej publikacji.

Pomocniki autopilot.release_gates.merge_gate, publication_gate i readback_gate oceniają przekazane obserwacje; nie ustalają prawdziwości dowodów, nie nadają zgody i nie wykonują operacji hosta. Kod własny, bez importowania kodu AgentSys.

Nie wykorzystuj tego samego run ID ani job ID jako dowodu dwóch odrębnych wymaganych workflow. Jeśli jeden workflow zawiera wiele wymaganych zadań, weryfikuj je razem jako jeden przebieg. CI_EVIDENCE_REUSED blokuje scalenie do uzgodnienia źródeł; odrębność identyfikatorów nie zastępuje niezależnej kontroli tożsamości workflow.

## Współbieżne wydania
Stosuj concurrency.md. Odczytaj świeże head/base PR i expected_release_id; nie anuluj obcych CI, nie scalaj cudzego PR poza zakresem. Powtórzenie nieznanej aktualizacji wtyczki wymaga uzgodnienia z niezależnym odczytem wydania.

## Utrzymanie 0.39.5 — tożsamość przeglądu
Bramka MERGE wymaga zgodności review.baseSha z aktualną przeglądaną bazą, review.headSha z głową PR oraz jawnie potwierdzonego coverageComplete i reviewComplete. Nie podstawiaj bazowego SHA do starego raportu bez ponownego przeglądu. Sama flaga nie zastępuje dowodów przejrzenia wszystkich ścieżek. Wartość samych zer nie jest identyfikatorem istniejącego obiektu Git. Jeżeli obserwowana głowa i baza to ten sam commit, `NO_DISTINCT_HEAD` oznacza brak odrębnego kandydata do scalenia; bez zapisu, ponów odczyt tylko gdy nadal spodziewasz się zmian.

## 0.39.5 — integralność etykiet wydania
Nazwy wymaganych workflow i identyfikatory plugin/release nie mogą zawierać znaków sterujących ASCII ani DEL. Odrzucenie nieprawidłowej etykiety jest kontrolą danych, nie potwierdzeniem autoryzacji lub rzeczywistej tożsamości dostawcy. Zachowuj dokładne odczyty identyfikatorów i świeże dowody.

## GitHub Releases
Stosuj github-releases.md dla jawnie autoryzowanej publikacji na GitHub. Oddziel release, tag, asset i Plugin Creator; weryfikuj pełne bajty przed i po publikacji, nie publikuj całego artefaktu CI, nie nadpisuj konfliktów. Brak bezpośredniego narzędzia oznacza wybór zatwierdzonego workflow lub BLOCKED.
