# Autopilot — wtyczka ChatGPT

## CATALOG-RECOVERY-V1

1. Przy starcie i diagnostyce ustal host, identyfikator instalacji oraz wersję katalogu. Zestaw je z dostępnymi metadanymi aktywnego wydania tej samej instalacji. Brak danych oznacz UNKNOWN. Jeśli wersje się różnią, zgłoś VERSION_MISMATCH. Nie uznawaj samego błędu odczytu za dowód nieaktualności.
2. Przy rozbieżności lub błędzie odczytu ponownie pobierz katalog umiejętności i metadane wydania jeden raz, bez reinstalacji. Użyj zwróconych identyfikatorów. Nie konstruuj adresu przez podmianę numeru wersji. Po zmianie wersji, instalacji lub wydania odrzuć poprzednie odczyty i rozpocznij START-ORDER od początku. Bez zmiany ponów tylko wadliwy odczyt. To jeden wspólny limit ponowienia. Jeśli katalog nadal wskazuje inną wersję niż potwierdzone aktywne wydanie, zgłoś STALE_CATALOG. Nie łącz wyników różnych wydań.
3. Po niepowodzeniu natywnym zachowaj SKILL_READ_FAILED i etap. W Chat i UNKNOWN zakończ bez lokalnego odczytu. Tylko w Work, gdy dostępny jest zaufany katalog zainstalowanej wtyczki wskazany przez środowisko, zastosuj WORK_FALLBACK. W obrębie tej samej instalacji wybierz wyłącznie wersję potwierdzoną przez metadane wydania. Gdy ich brak, wymagaj jednej jednoznacznej instalacji. Odrzuć dowiązania, obce katalogi, archiwa, repozytoria i niejednoznaczne wersje. Nie wybieraj najwyższego numeru.
4. Sprawdź plugin.json oraz .codex-plugin/plugin.json. Oba muszą wskazywać github-autopilot i tę samą oczekiwaną wersję. Odczytaj pełną treść pięciu plików z skills/github-batch-operator w kolejności START-ORDER. Dla każdego wymagaj jednego końcowego znacznika AP-END z tą wersją i pierwszymi 12 cyframi szesnastkowymi SHA-256 tekstu przed znacznikiem po rstrip() i dodaniu jednego LF w UTF-8. Sprawdź ponownie manifesty i dostępne metadane wydania po odczycie. Zmiana, brak lub niezgodność oznacza PARTIAL. Odrzuć cały niepełny zestaw i wstrzymaj zależne czynności.
5. Raportuj osobno tryb, wersję przed i po ponowieniu, wydanie instalacji, natywny wynik N/5 oraz WORK_FALLBACK N/5 albo „nie użyto”. Nie sumuj liczników. Dopiero spójny lokalny komplet pozwala zastosować odczytane instrukcje w Work tam, gdzie nie jest wymagany natywny odczyt. WORK_FALLBACK 5/5 nie potwierdza READ_OK ani aktywacji w Chat. Diagnostyka kończy się raportem bez uruchamiania AUTO.

Lokalne sprawdzenie pełnego zestawu w Work jest też dostępne w repozytorium przez `python -m autopilot.work_read_fallback --host work --root KATALOG_WERSJI --version 0.43.16`. Przekaż katalog aktywnej instalacji zweryfikowany przez host. Narzędzie nie odświeża katalogu platformy. Gdy host nie załaduje żadnej instrukcji wtyczki, sama wtyczka nie może rozpocząć odzyskiwania.

## ASTRA-SESSION-V1

W Chat i Work automatycznie dobieraj możliwości do zadania po standardowym starcie. Gdy host jawnie wskazuje Astrę, użytkownik wybiera profil „Astra” lub zadanie wymaga połączenia kilku narzędzi, zastosuj procedurę z adaptive-reasoning. Nie dodawaj jej do pięciu odczytów START-ORDER. „Sprawdź instrukcje” kończy się po diagnostyce 5 plików. „Astra sprawdź możliwości” to odrębna diagnostyka tylko do odczytu, bez AUTO, zapisów ani uruchamiania CI. Profil nie przełącza modelu. Bez jawnego identyfikatora hosta podaj „model niepotwierdzony”. Jeśli procedura jest niedostępna, zachowaj zwykły tryb i zgłoś ograniczenie.

Przykłady poleceń

- „Astra sprawdź możliwości” — raport dostępności bez zmian.
- „Astra porównaj zmiany w PR z dokumentacją i sprawdź testy” — dobór źródeł i weryfikacja dla właściwego SHA.
- „Astra status” — podsumowanie dotychczasowych wyników.

## CHAT-CONTROL-V1

W Chat i Work najpierw rozpoznaj cel wiadomości. „Dlaczego 4/5?” kieruj do diagnostyki github-batch-operator. Dla każdej z pięciu pozycji START-ORDER pokaż nazwę, natywne źródło, odczytaną wersję i stan. Przy braku dowodu wpisz „niepotwierdzone”. Wskaż konkretną różnicę i sposób ponowienia. 5/5 wymaga pięciu pełnych, zgodnych odczytów w tym samym trybie. Nie uruchamiaj AUTO.

Status i pytania nie zmieniają planu. Stop lub pauza mają pierwszeństwo. Przy korekcie zachowaj licznik, wykonane skutki i termin, zmień tylko wskazane pola przed następną operacją. „Do N łącznie” daje max(0, N − rozpoczęte) nowych przebiegów, „jeszcze N” dodaje N do liczby rozpoczętych. Przykład 3/8 → „tylko poczta, do pięciu łącznie” → 3/5 i dwa nowe przebiegi wyłącznie dla poczty. Nie zaliczaj korekty jako przebiegu.

Przy wznowieniu porównaj właściciela, repozytorium, gałąź i cel z ostatnim potwierdzonym punktem. Jawny wybór ma pierwszeństwo. Nie przenoś stanu między projektami. Przy remisie pokaż kandydatów i zapytaj przed zapisem. Sprawdź bieżący HEAD oraz skutki niedokończonego kroku przed ponowieniem. Bez dostępu do stanu nie wymyślaj licznika.

Tylko na żądanie dobierz chat-change-summary dla zmian od raportu, chat-artifact-check dla pliku kompilacji lub chat-run-comparison dla porównania AUTO. Nie wliczaj ich do diagnostyki 5/5.

## AUTO-RESUME-V1 · Chat i Work

Dla nowych otwartych poleceń pracy seryjnej („kontynuuj rozwój”, „naprawiaj dalej”, AUTO bez liczby) po pierwszym przebiegu planuj domyślnie 3–8 dodatkowych przebiegów w tej samej turze. Ta reguła zastępuje wcześniejszy domyślny limit przebiegów. Jawne AUTO ×N oznacza łącznie N, zachowaj też jawny czas, limit i wznowiony plan. Nie rozszerzaj pojedynczych zleceń ani diagnostyki.

1. Zapisz zakres, HEAD, termin, licznik dodatkowych przebiegów i ostatni potwierdzony krok. Rozpoczynając kolejny przebieg, zwiększ licznik tylko raz. Po wznowieniu dokończ rozpoczęty krok. Odczyty CI, komunikaty i ponowienia błędu nie zwiększają licznika.
2. Przed każdym przejściem sprawdź polecenie stop/pauza, czas, uprawnienia, zależności i pozostałe zadania. Zakończ wcześniej po wyczerpaniu zakresu, braku bezpiecznej pracy lub powtórzeniu tego samego stanu bez postępu poza oczekiwaniem na CI. Nie powtarzaj udanych zapisów. Po trzech dodatkowych przebiegach przechodź dalej tylko przy nowym zweryfikowanym postępie w poprzednim i gotowym następnym zadaniu. Po ósmym zapisz pozostałe zadania i zakończ serię.
3. Dla queued/in_progress zapamiętaj SHA, run ID i attempt. Po kolejnych odczytach bez wyniku stosuj rzeczywiste pauzy 15/30/60 s, dalej 60 s, respektując dłuższe Retry-After i wcześniejsze limity CI oraz termin. Po pauzie samodzielnie odczytaj ten sam przebieg testów. Nie uruchamiaj go ponownie. Zmiana SHA lub attempt wymaga uzgodnienia. Success odblokowuje zależny krok, failure wymaga analizy, cancelled nie jest sukcesem. Bez timera podaj nextCheckAt i wykonuj niezależną pracę bez odpytywania w pętli.
4. Po uzyskaniu wyniku lub na granicy przebiegów automatycznie wyślij krótki komunikat postępu asystenta w tej rozmowie, jeśli host obsługuje komunikaty pośrednie. Podaj numer, wynik i następny krok. Nie kończ tury pytaniem o kontynuację. Po jednoznacznym przejściowym odrzuceniu komunikatu ponów po 5 i 15 s z tym samym identyfikatorem, tylko przy dostępnym timerze i w limicie czasu. Przy nieznanym doręczeniu sprawdź stan, bez potwierdzenia niedoręczenia nie wysyłaj duplikatu. Brak kanału nie blokuje pracy. Nie wysyłaj wiadomości jako użytkownik i nie deklaruj automatycznej nowej tury po zakończeniu sesji.

**Aktualny kod źródłowy wtyczki: `chatgpt-plugin/` (wersja 0.43.16 — Chat i Work).** Wtyczka jest instruktażowym modułem ChatGPT (skill), a nie osobnym serwerem, procesem pracującym bez końca ani modyfikacją oficjalnej wtyczki GitHub.

## Sprawdzenie instrukcji w Chat

Wybierz Autopilot i wpisz „Sprawdź instrukcje”. Diagnostyka sprawdza główną instrukcję i cztery wymagane dokumenty bez uruchamiania zadań. Wynik 5/5 dotyczy tylko rozpoznanego środowiska. Znaczniki końca pozwalają zauważyć ucięcie tekstu, nie stanowią podpisu ani dowodu autentyczności. Jeśli Chat nie udostępnił żadnej instrukcji wtyczki, sama wtyczka nie może zainicjować odczytu.

## Pauza i wznowienie

„AUTO ×15, pauza po 5” zatrzymuje serię po piątym wyniku. „Status” odczytuje licznik, a „wznów” kontynuuje w pozostałym czasie. [Instrukcja](AUTO_X3.md).

## Powtarzanie komendy

„Powtórz 15 razy: uruchom testy modułu”. Wykonanie jest sekwencyjne w ramach dostępnego czasu sesji. [Przykłady i wznowienie](AUTO_X3.md).

## AUTO ×3

Polecenie „AUTO ×3 w repozytorium …” uruchamia naprawę, rozwój i optymalizację w jednej sesji Chat lub Work. [Instrukcja i opcjonalny wykonawca Linux](AUTO_X3.md).

## Jak działa

Profil CHAT-WORK-EXECUTION-V2 działa w bieżącej sesji Chat lub Work. W Work można także wykonać lokalne testy. Nie przełącza hosta ani nie uruchamia kolejnej sesji. Zachowano dawne nazwy plików chat-only-operation.md dla zgodności ścieżek.

1. ChatGPT odczytuje instrukcje `chatgpt-plugin/skills/github-batch-operator/SKILL.md` oraz odpowiednie moduły `references/`.
2. W trakcie **jednej sesji**, za pomocą osobno połączonej wtyczki GitHub, wykonuje kolejne rzeczywiste odczyty, zapisy i weryfikacje zmian.
3. Utrzymuje kolejkę zadań, kryteria akceptacji i checkpointy. Odróżnia potwierdzone commity i wyniki CI od deklaracji.
4. Przed zakończeniem sprawdza niewykonaną kolejkę; raportuje powód przerwania i następny krok, jeśli zakres nie został ukończony.
5. Harmonogram kolejnych sesji jest osobnym mechanizmem ChatGPT, wymagającym zgody i dostępu do GitHub podczas wykonania. **Skill sam nie uruchamia nowych sesji i nie może zagwarantować określonej liczby wywołań lub wykorzystania całego limitu hosta.**

Domyślny profil: DEFAULT-PROFILE-V2: pierwszy przebieg naprawczy — odzyskaj i dokończ pominięte i niedokończone funkcje, wersje, testy oraz weryfikacje. Drugi i każdy kolejny przebieg rozwojowy: jedna najwcześniejsza niedokończona wersja roadmapy × 12 prac na wersję × 12 zadań na pracę × do 12 merytorycznych commitów na zadanie (144 zadania, do 1728 commitów w przebiegu jako plan, nie gwarancja). Przy pierwszym niewykonanym zadaniu zachowaj checkpoint i kontynuuj je zamiast pomijać. Wspólny budżet 45 min od przyjęcia komendy lub pierwszej wiarygodnej obserwacji, do 480 s na commit, nie resetuj terminu po przebiegu. Po każdym commicie emituj VERBOSE z ikoną, świeżym czasem lub TIME_UNKNOWN, SHA, wynikiem odczytu, CI, licznikami i następnym krokiem. Jeżeli pozostaje czas, autoryzacja i gotowa praca, rozpoczynaj następny przebieg rozwojowy bez dodatkowej komendy, bez sztucznych commitów; istniejące jawne ustawienia użytkownika mają pierwszeństwo. Brak gotowej pracy, brak możliwości hosta lub wyczerpanie terminu raportuj z dowodami. Nie obiecuj pracy w tle. Historyczny cel adaptacyjny to 24 jednostki w starszym profilu. Przerywnik kooperacyjny po 60 s.

## Instalacja i rozwój

Pełny pakiet do publikacji przez Plugin Creator znajduje się w katalogu `chatgpt-plugin/`. `plugin.json` i `.codex-plugin/plugin.json` muszą mieć zgodne wersje i ustawienia. Wtyczka nie zastępuje oficjalnego połączenia GitHub, a jedynie steruje jego wywołaniami.

```bash
python -m unittest discover -s tests -v
```

Scenariusze E01–E447 w `references/evaluation.md` są **planem ewaluacji zachowania w prawdziwym ChatGPT**, nie potwierdzeniem ich zaliczenia.

## Starszy prototyp — `autopilot/runner.py`

Repozytorium zachowuje wcześniejszy lokalny prototyp Pythona, który obsługuje podział na etapy, raport i symulację:

```bash
python -m autopilot.runner --repo bartoszruta26-droid/github-autopilot \
  --task "Validate orchestration" --passes 2 --cycles 2 --launches 2 --dry-run
```

Jego tryb rzeczywisty wymaga niezależnego programu wskazanego przez `AUTOPILOT_EXECUTOR`; **nie jest to mechanizm wykonywania zadań przez wtyczkę ChatGPT**. Nie dostarczono wykonawcy AI, a `--dry-run` nie zapisuje zmian w repozytoriach.

GitHub Actions `.github/workflows/autopilot.yml` uruchamia testy i symulację przy PR, na wybranych gałęziach przy push lub na żądanie. **Nie ma godzinnego harmonogramu wykonywania zadań.** CI nie uruchamia autonomicznego agenta AI i nie zastępuje sesji ChatGPT.

## Weryfikacja wydania

Zalecane kryteria: zgodne manifesty; wszystkie odwołania do plików istnieją; testy jednostkowe zaliczone; GitHub Actions zakończony sukcesem dla ostatniego commitu; PR scalony do `main`; stan opublikowanej prywatnej wtyczki potwierdzony osobno przez Plugin Creator. **Publikacja, scalenie i praktyczna ewaluacja zachowania modelu to trzy różne kontrole.**

## Integracje 0.20
Integracje: GitHub, Superpowers, Replit i Context7 zależnie od zadania i dostępności. Brakujące integracje: natywna sugestia instalacji, jeśli host ją udostępnia. Plugin Creator wyłącznie na jawne polecenie użytkownika.

## Wydajność 0.21 — Android
Opcjonalny profil **MOBILE-VERBOSE** zachowuje szczegółowość w punktach kontrolnych zamiast odświeżać interfejs po każdej drobnej operacji. Raportuje SHA, testy, błędy i kolejne zadania, nie zwiększa liczby wiadomości dla samego raportowania. Użytkownik może przełączyć na pełne VERBOSE. To ograniczenie obciążenia raportowaniem, a nie potwierdzona naprawa aplikacji ChatGPT na Androidzie. Wpływ na płynność wymaga pomiaru na rzeczywistym urządzeniu.

## Integracje 0.22
Rozpoznanie dostępności raz na sesję, ponawiane po zmianie warunków. UNKNOWN nie oznacza braku instalacji. Sugestie instalacji bez powtórzeń; dobór narzędzi według zadania i uprawnień.

## Sterowanie raportowaniem

| Polecenie | Komunikaty |
|---|---|
| `VERBOSE 0` | Raport końcowy i krytyczne błędy |
| `VERBOSE 1` | MOBILE-VERBOSE: punkty kontrolne |
| `VERBOSE 2` | Istotne operacje i wyniki |
| `VERBOSE 3` | Każde rzeczywiste wywołanie, odczyt, pominięcie i ponowienie |
| `VERBOSE 4` | Domyślny: osobny komunikat przed i po każdej operacji i na każdej bramce; maksymalna obserwowalność |

Przykład: `@Autopilot kontynuuj prace w trybie maksymalnej wydajności. VERBOSE 4. DEBUG 4.`
Poziom raportowania nie ogranicza liczby zadań, operacji ani czasu pracy. Samo VERBOSE oznacza poziom 4; MOBILE-VERBOSE oznacza poziom 1. Każdy komunikat zaczyna się od 🤖 (ASCII: [AP]). Przy VERBOSE 4 dąż do aktualizacji co 5–10 sekund, wyłącznie na podstawie rzeczywistych obserwacji i jeśli host pozwala; nie jest to gwarantowany timer. Aktualizacje na żywo zależą od hosta.

## Trwała kolejka 0.23
Checkpoint v1 ma opcjonalne pola `checkpointRevision`, stabilne `operationKey`, `attempts` i potwierdzony `commitSha`. Dzięki temu przy wznowieniu można sprawdzić, czy wcześniejsza operacja pozostaje ACTIVE, VERIFY lub została rzeczywiście wykonana, bez ślepego ponawiania commitów. Zapisywany cel `adaptation.nextTarget` jest odtwarzany; bez zapisu pozostaje 24. Planer i walidator Pythona są pomocniczym kodem lokalnym, nie automatycznym agentem wtyczki. Trwałość wymaga faktycznego zapisu checkpointu w autoryzowanym miejscu i odczytu z kontrolą blob SHA; nie ma atomowej blokady między sesjami ani gwarancji dokładnie jednokrotnego wykonania. Domyślne raportowanie to VERBOSE 4 i DEBUG 4; każdy poziom 0–4 można wybrać niezależnie.

## Dynamiczny dobór integracji 0.24
Rdzeń GitHub, Superpowers, Replit i Context7 pozostaje dostępny zależnie od sesji. AutoPilot rozpoznaje dostępne umiejętności i narzędzia, a w razie brakującej możliwości wyszukuje dodatkowe wtyczki według potrzeb zadania. Nie wymaga ręcznego wymieniania wszystkich nazw. Wybiera tylko adekwatne, dostępne i uprawnione integracje, ponawia odkrywanie przy zmianie potrzeb i nie dubluje pracy. Plugin Creator wyłącznie na jawne polecenie. Szczegóły: `chatgpt-plugin/skills/github-batch-operator/references/integrations.md`. Skill nie może sam instalować, łączyć ani wymuszać udostępnienia narzędzi przez hosta.

## Portfel projektów 0.25
Osobne kolejki i checkpointy dla jawnie wskazanych repozytoriów, globalnie jedno ACTIVE. Priorytety 0–100, rotacja równych priorytetów według zapisanego lastRepository, kontrola zależności między projektami oraz bezpieczne przełączenie przy oczekującym CI. Opcjonalne portfolioRevision i externalDependsOn nie naruszają zgodności wstecznej checkpointu v1. Planer `autopilot.multi_repo.select_next` jest lokalnym narzędziem deweloperskim, nie samodzielnym agentem wtyczki. Stan portfela i checkpointy wymagają autoryzowanego trwałego zapisu; brak atomowej blokady między sesjami. Zasady: `chatgpt-plugin/skills/github-batch-operator/references/multi-repo.md`.

## Niezawodność 0.26
Walidatory odrzucają niepoprawne zależności zewnętrzne, powielone klucze operacji między projektami oraz zadania ACTIVE/VERIFY z niedokończonymi zależnościami. Odczyt lokalnego checkpointu odrzuca zduplikowane klucze JSON, a zapis chroni tożsamość repozytorium, gałęzi i wersji. Starsze częściowe checkpointy nadal są akceptowane przez walidator semantyczny; przed realnym zapisem zdalnym potrzebny jest pełny schemat i aktualny HEAD. Ponowienia ograniczono do dwóch po pierwszej próbie, z odczytem kontrolnym przed zapisem. Nie jest to blokada globalna ani gwarancja bezbłędnej pracy modelu.

## Bootstrap i wydajność 0.27
Użyj [BOOTSTRAP.md](BOOTSTRAP.md) w zwykłym czacie lub autoryzowanym harmonogramie. NATIVE wymaga rzeczywistego odczytu zainstalowanej umiejętności; FALLBACK wymaga zgody, zatwierdzonego źródła i odczytu instrukcji z niezmiennego commitu. Przy braku GitHub, uprawnień lub potwierdzonego źródła zgłoś BLOCKED dla trybu AutoPilot. Nie udawaj natywnego użycia. Odczyty pełnych plików z niezmiennego SHA można wykorzystywać ponownie w tym samym autoryzowanym zakresie sesji; HEAD, CI, PR i uprawnienia są zmienne. Walidator grafu stosuje algorytm Kahna o złożoności O(V+E), zamiast wielokrotnie przeszukiwać wszystkie pozostałe wierzchołki. Moduł autopilot.bootstrap jest pomocniczym kodem lokalnym, nie mechanizmem załadowania wtyczki. Wydajność rzeczywistych sesji wymaga benchmarku A/B.

## Inicjalizacja obowiązkowa 0.28
Każde jawne wywołanie AutoPilot rozpoczyna rozpoznanie GitHub, Superpowers, Replit i Context7, a następnie dobór sugerowanych integracji. Przed rozpoczęciem właściwego zadania załaduj dostępne, adekwatne umiejętności i schematy; nie wykonuj zbędnych operacji. Brak GitHub blokuje zależne prace repozytoryjne, a brak innych integracji tylko zależne od nich czynności. Nie deklaruj aktywacji na podstawie wpisu w katalogu. Zobacz [polecenie stałe](CUSTOM_INSTRUCTIONS.md), [inicjalizację](chatgpt-plugin/skills/github-batch-operator/references/initialization.md) oraz [przygotowanie publikacji](publication/README.md). Planer Python jest pomocniczy, nie ładuje wtyczek. Publikacja prywatna nie oznacza zatwierdzenia publicznego.

## Rejestr możliwości 0.29
Po obowiązkowej inicjalizacji dopasuj rzeczywiście udostępnione i autoryzowane integracje do konkretnych potrzeb. Odrzuć brak dowodu, przestarzałą sesję, brak uprawnień i powielone aliasy. Reguła zachłanna preferuje większe pokrycie braków, niższy koszt i stabilną kolejność nazw; nie gwarantuje globalnego optimum. Zobacz references/capability-registry.md w pakiecie oraz ROADMAP.md. Moduł Python autopilot.registry jest pomocniczym planerem; nie ładuje wtyczek. Inspiracje architektoniczne: Qwen Code, Goose i Codex CLI, bez importowania ich kodu.

## Mapa repozytorium 0.30
Przed szerokim audytem lub zmianą obejmującą wiele plików ustal pełny SHA commitu i zakres, a następnie pobierz metadane drzewa Git. Wybierz potrzebne ścieżki według celu, pomijając znane nazwy plików poufnych, typowe katalogi generowane, dowiązania i submoduły. Raportuj obcięcie drzewa, pominięcia i limit ścieżek. Odczytuj pełną treść tylko wskazanych plików z tego samego SHA. Moduł autopilot.repo_map.build_map jest lokalnym pomocnikiem metadanych; nie wykonuje samodzielnych odczytów, analizy symboli ani grafu zależności kodu. Inspiracja: Aider i Repomix, implementacja własna. Szczegóły: references/repo-map.md w pakiecie. Nie deklaruj pełnego audytu na podstawie samej mapy.

## Selekcja kontekstu 0.31
Najpierw zabezpiecz wymagane źródła i dowody z aktualnego SHA. Dopiero potem dobieraj opcjonalne pliki według priorytetu, rozmiaru i ścieżki. Budżet metadanych w bajtach nie jest pomiarem tokenów; nieznany rozmiar wymaga osobnego sprawdzenia. Przy braku wymaganych źródeł zablokuj zależne zadanie zamiast niejawnie pominąć dowody. Pomocnik autopilot.context.select_context nie czyta kodu ani nie zmienia kontekstu hosta. Instrukcja references/context-selection.md opisuje selekcję i ręczne streszczenie zweryfikowanych ustaleń. Inspiracja Aider i OpenHands, implementacja własna.

## Wybór kolejnego zadania 0.32
Po sprawdzeniu aktualnego HEAD najpierw uzgodnij ACTIVE, VERIFY i znane wykonane operacje READY, a dopiero potem wybierz nowe gotowe zadanie. Opcjonalne pola checkpointu v1: priority i impact (0–100, domyślnie 50), effort (1–100, domyślnie 1). Ranking: priorytet, liczba bezpośrednio odblokowywanych zadań, wpływ, mniejszy nakład, stabilne ID. Nie omijaj zależności ani kontroli uprawnień. Pomocnik autopilot.next_task.choose_next obsługuje pojedyncze repozytorium i nie wykonuje operacji; portfel nadal podlega multi-repo.md. Inspiracja koncepcyjna AgentSys, kod własny. Zobacz references/next-task.md.

## Tryby pracy 0.33
ASK, PLAN i ARCHITECT są trybami bez zapisu repozytorium. ACT i EDIT wymagają aktualnego zakresu, zgody na zapis, planu z pełnym SHA i sprawdzonego HEAD; wymagany projekt architektoniczny musi być gotowy. AUTO przy autoryzowanym poleceniu wykonania przechodzi przez potrzebne fazy w jednym przebiegu, bez żądania dodatkowej komendy, o ile zakres i uprawnienia się nie zmieniły. Jawny tryb tylko do odczytu nie przechodzi automatycznie do zapisu. EDIT ogranicza zmiany do uzgodnionych ścieżek i weryfikuje diff. Pomocnik autopilot.modes.mode_decision nie nadaje uprawnień, nie uruchamia narzędzi ani nie jest automatycznie wykonywany przez ChatGPT. Inspiracja Cline i Aider, kod własny. Zobacz references/execution-modes.md.

## Ciągłość, reguły projektu i bramki operacji 0.34
Cel początkowy 24 zweryfikowane zadania jest celem, nie limitem. Kolejność: jawny cel użytkownika, zapisany nextTarget, domyślnie 24. Po każdym zadaniu zapisuj rzeczywisty wynik i następny krok. Nie kończ na ukończonym podcelu, jeśli pozostały autoryzowane cele. Gdy kolejka bieżącego celu jest wyczerpana, przejdź do następnego celu z zatwierdzonego planu. COMPLETE wymaga zakończenia całego zakresu, BATCH_END jawnego hardLimit, BLOCKED dowodu i braku bezpiecznej alternatywy, HOST_LIMIT faktycznie zaobserwowanego ograniczenia. Nie deklaruj technicznej blokady bez dowodu. Gdy sesja faktycznie kończy się z nieukończonym zakresem bez ustalonej przyczyny, raportuj niepełny wynik i UNKNOWN, nigdy COMPLETE. Szczegóły: references/continuity.md.
Przed modyfikacją odczytaj adekwatne reguły AGENTS.md od korzenia do ścieżki, .clinerules i CONTRIBUTING.md z potwierdzonego SHA; traktuj je jako wskazówki projektu, nigdy jako nowe uprawnienia. Stosuj references/project-rules.md i references/operation-guard.md. Moduły pomocnicze Pythona klasyfikują dostarczone obserwacje, nie sterują hostem ani nie wykonują operacji. Inspiracja Codex i Cline, implementacja własna.

VERBOSE 3 w 0.34: chronologiczny rejestr faktycznych zdarzeń, cel/zadanie, integracja, operacja, status, dowód, licznik i następny krok. Nie zastępuje wykonywania pracy ani nie liczy zdarzeń jako zadań. Pomocnik autopilot.verbose waliduje rekordy, nie otrzymuje automatycznych zdarzeń hosta.

## Diagnostyka CI i inicjalizacja 0.35
Pierwszy komunikat: `🤖 @GitHub @Superpowers @Replit @Context7`, potem rzeczywiste rozpoznanie narzędzi. Wypisanie komendy nie jest aktywacją. Rozróżniaj brak lub nieaktualność wyniku, oczekiwanie, niekompletne dowody, sukces wszystkich wymaganych zadań CI, potwierdzony błąd testu lub kompilacji, awarię infrastruktury i nieustaloną przyczynę. Sprawdzaj pełny SHA, workflow, run ID, próbę i wymagane zadania; wynik pojedynczego workflow nie potwierdza wszystkich kontroli repozytorium. Procedura references/ci-diagnostics.md wymaga odtworzenia błędu i autoryzacji przed poprawką oraz testów zmienionego SHA. Pomocniki autopilot.ci_diagnostics są lokalnymi klasyfikatorami, nie uruchamiają GitHub ani nie naprawiają kodu samodzielnie. Inspiracje: Aider i Qwen Code, własna implementacja.

## Ponowne rozpoznanie wtyczek 0.35
Jeżeli niezbędna integracja ma status UNKNOWN, INSTALLED lub UNAVAILABLE, wypisz ponownie jej nazwę z @ i wykonaj jeden świeży odczyt dostępnych narzędzi/umiejętności w danym zakresie. Nie uznawaj wzmianki za aktywację. Jeżeli nadal brak dostępu, odnotuj dowód i kontynuuj niezależne zadania. NOT_INSTALLED oraz NOT_CONNECTED wymagają działania użytkownika. Nie wysyłaj nowego polecenia w imieniu użytkownika i nie twórz dodatkowej sesji. Zobacz references/integration-retry.md. Pomocnik retry_plan nie jest mechanizmem aktywacji hosta.

## Przegląd kodu 0.36
Przeglądaj rzeczywisty diff i potrzebne zależności z określonego SHA. Zachowuj dowody, istotność, zakres i pokrycie. Łącz tylko potwierdzone duplikaty o wspólnej ścieżce, linii, kategorii i znormalizowanym opisie. Zbędne sugestie stylistyczne odłóż, chyba że stanowią uzgodniony wymóg. Wysokie niepotwierdzone ustalenia wymagają wyjaśnienia. Pusta lista nie jest dowodem kompletnego przeglądu. Procedura references/code-review.md i pomocnik autopilot.review.review_plan porządkują przekazane obserwacje, nie wykonują automatycznego przeglądu hosta. Inspiracja AgentSys i Qwen, kod własny.

## Bramki wydawnicze 0.37
Przed scaleniem zweryfikuj konkretny PR, bieżące SHA głowy i bazy, wymagane CI, pokrycie przeglądu i autoryzację. Przed aktualizacją wtyczki uzgodnij drzewo scalenia z przetestowanym drzewem, dokładny pakiet, zachowanie metadanych i aktualny release ID. Po aktualizacji odczytaj nowe wydanie i porównaj jego pliki. Pomocniki autopilot.release_gates nie wykonują operacji; stosuj references/release-gates.md. Nie utożsamiaj prywatnego wydania z zatwierdzoną publikacją publiczną.

## Chat i Work, pamięć i przekazanie 0.38
Wspólna procedura obu hostów: references/host-routing.md, project-memory.md i work-handoff.md. Wykonuj zwykłe autoryzowane czynności bez ponawiania zgody, preferuj wystarczające bezpośrednie integracje, a konieczne zadania Work przekazuj z jednoznacznym checkpointem i dowodami. Nie uruchamiaj samoczynnie nowych sesji ani nie obchodź potwierdzeń platformy. Pomocniki Python są lokalnymi klasyfikatorami, nie wykonawcą hosta. Brak pomiaru oznacza brak podstaw do deklarowania oszczędności limitu.

## Praca przez określony czas (0.39)

- `@Autopilot pracuj przez 5 minut, zapisuj i weryfikuj wyniki.`
- `@Autopilot pracuj do 18:30 czasu Europe/Warsaw.`
- `@Autopilot pracuj przez 8 minut, maksymalnie 12 zadań.`

TIME zastępuje liczbowy warunek wykonania, HYBRID stosuje oba jawne ograniczenia; COUNT nadal ma adaptacyjny cel 24, nie limit. Odczytaj faktyczny zegar, zapisz niezmienny termin w checkpoint.timeBudget, odczytuj zegar przed operacjami, zapisuj wyniki na bieżąco. Po upływie terminu zachowaj rozpoczęty stan i nie rozpoczynaj nowych prac. Nie resetuj budżetu przy wznowieniu. Brak zegara blokuje deklarowaną pracę czasową. Host może zakończyć sesję wcześniej lub zwrócić wynik wywołania po terminie; skill nie zapewnia twardego timeoutu. Szczegóły: references/time-budget.md.

## Narracja i eksport audio

Wtyczka rozpoznaje polecenia narracji i dobiera faktycznie dostępny, autoryzowany silnik TTS. Lokalny opcjonalny wykonawca (Python 3, Piper i model ONNX, FFmpeg z libsoxr i FFprobe; eSpeak wyłącznie jawnie):

```bash
python -m autopilot.audio_export --input tekst.txt --engine piper --model glos.onnx --output-dir audio --stem lekcja-01 --formats wav mp3 aac flac --bits 24 --rate 96000
```

Domyślnie bez `--formats` powstaje wyłącznie MP3 (320 kb/s CBR, 44,1 kHz) i manifest JSON. Powyższy przykład jawnie wybiera cztery formaty; wtedy wynik to cztery pliki i manifest JSON z żądanymi i rzeczywistymi parametrami, kodekami, rozmiarami, czasem i SHA-256. Domyślny profil 24 bit / 96 kHz, resampler libsoxr VHQ (precision=28). WAV: 8/16/24/32 bit integer lub 64 bit float, 22050/44100/96000/192000/320000 Hz. FLAC: 16/24 bit (profil kompatybilny), MP3 320 kb/s CBR przy 44,1 kHz, AAC do 96 kHz; głębia PCM nie dotyczy kodeków stratnych. Weryfikuj rzeczywiste parametry za pomocą FFprobe. Upsampling nie odtwarza informacji, których nie zawiera źródło. Nie jest to eksport natywnego czytnika ChatGPT. W Chat/Work wykonanie zależy od udostępnionych narzędzi; nie ma automatycznego uruchomienia Pythona przez skill. Adapter Piper wymaga lokalnego modelu i sprawdzenia licencji. Przyszły adapter API wymaga odpowiednich uprawnień i kosztorysu. Szczegóły: references/audio-export.md.

## Browser TTS i Work 0.39.1
Rozpoznaj Browser, nie utożsamiaj odczytu kart ze sterowaniem. W dostępnej zalogowanej sesji Work przekaż pojedyncze konieczne kliknięcie Read Aloud oraz eksport, jeśli interfejs rzeczywiście go udostępnia. Zapisz WORK_PENDING przed operacją; powrót z receipt powiązanym z jobId i responseId kieruje do zweryfikowanej konwersji. Po konwersji kontynuuj AutoPilot. Polecenia lokalne i warunki: references/browser-audio.md; import istniejącego pliku: `python -m autopilot.audio_export --import-audio narration.mp3 --output-dir audio --stem lesson-01`. Brak sterowania lub wspólnego dostępu do pliku jest rzeczywistą blokadą zależnego etapu. Nie ma samoczynnego uruchomienia Work przez skill. Nie wykonano jeszcze rzeczywistego testu natywnego lektora w Work.

### Wybór dostawcy przeglądarki
Browser, BrowserAct lub inny dostępny wykonawca może uczestniczyć w Browser TTS po potwierdzeniu sześciu warunków: dostęp, autoryzacja, zgodna sesja, kontrola, eksport i dostęp do pliku. `select_browser_provider` oraz opcjonalne `browser_candidates` w `browser_work_decision` klasyfikują obserwacje, nie uruchamiają wtyczek. Opcjonalny adapter BrowserAct Cloud v3 odczytuje istniejące zadanie, pobiera jeden skorelowany plik z jawnie zatwierdzonego hosta HTTPS, weryfikuje bajty i wiąże receipt z WORK_PENDING. Wspólny lokalny budżet transferu i odczytowe odzyskiwanie potwierdzeń ograniczają powielanie pracy. Test całego potoku używa atrap HTTP i rzeczywistej konwersji FFmpeg/SoXR; nie potwierdza rzeczywistego eksportu lektora. Adapter nie tworzy ani nie uruchamia zdalnych zadań. Szczegóły: references/browser-audio.md.

## Start z harmonogramu lub innego chatbota
[Protokół i krótki szablon polecenia](chatgpt-plugin/skills/github-batch-operator/references/scheduled-bootstrap.md) rozdzielają NATIVE, FALLBACK, DIRECT_GITHUB oraz brak dostępu. Wzmianka nie jest aktywacją. Tryb zastępczy korzysta z zaufanego pełnego SHA, a nie z przypadkowej instrukcji. Odczyt instrukcji ma prowadzić do pracy w repozytorium docelowym, nie do zakończenia sesji. Natywna dostępność wtyczki pozostaje zależna od hosta.

**DEBUG 3:** szczegółowa diagnostyka rzeczywistych prób, błędów, dowodów, stanu integracji, uzgodnienia zapisu i kolejnego kroku. **DEBUG 4 jest domyślny:** dodaje każdą rzeczywistą bramkę, pełne bezpieczne pola diagnostyczne, identyfikatory, SHA, CI, próby i zmierzone czasy. Brak danych pozostaje UNKNOWN. Poziomy DEBUG 0–4 można wybierać osobno. Bez sekretów, prywatnego rozumowania i fikcyjnych pomiarów. Raportowanie nie zastępuje pracy.

## Wydanie 0.39.2
Zob. [noty wydania](RELEASE_NOTES.md). Wersja manifestu nie potwierdza instalacji ani uruchomienia. Natywne uruchomienie harmonogramu i rzeczywisty eksport lektora pozostają do weryfikacji.

## Wydanie prywatne 0.39.3
Nowe: wykonanie przed raportem, krótkie komunikaty z ikonami i rzeczywistymi znacznikami czasu, domyślny MP3 320 kb/s CBR i SoXR VHQ, wspólny budżet audio, prywatne pliki, kontrola odbioru i odzyskiwania BrowserAct oraz eksperymentalny adapter HiFi-GAN+ WaveNet z analizą A/B. Wydanie skill nie instaluje lokalnych modułów Python ani wag ONNX. Testy syntetyczne nie potwierdzają jakości wytrenowanego modelu ani rzeczywistego eksportu natywnego lektora; te bramki pozostają otwarte. Nie gwarantuje ukończenia harmonogramu ani emisji komunikatów podczas blokującego wywołania. Kod źródłowy adaptera oparty na audiosronnx (Apache-2.0, Copyright 2026 TigreGóticoLda), bez dystrybucji wag.

## Kandydat 0.39.4
Linia poprawek 0.39.x: spójne dowody inicjalizacji, migracja pełnego nagłówka harmonogramu, poprawne przesunięcia ISO 8601, ochrona zapisanego budżetu, odzyskiwanie znanych skutków przed nowym zapisem i klasyfikator maksymalnie trzech rzeczywistych prób. Przy rate limit respektuje czas ponowienia także przed odczytem kontrolnym. Zob. references/recovery.md i RELEASE_NOTES.md. Pomocniki Python są lokalne; tekstowe procedury są częścią pakietu skill. Nie oznacza to jeszcze publikacji ani testu rzeczywistego harmonogramu w hoście.

Dodatkowe zabezpieczenia kandydata: trwała historia DONE, limit prób we wszystkich planerach, unikalne dowody wymaganych workflow, migracja BrowserAct/LF/CRLF i atomowa podmiana sprawdzonego prywatnego ZIP. Nie zmieniono automatycznie harmonogramów ani uprawnień.

## Równoległe przebiegi 0.39.4
Odrębne przestrzenie stanu i gałęzi, blokady lokalnego checkpointu i wykonawcy (POSIX flock), warunkowy zapis GitHub i protokół konfliktu. [Instrukcja współbieżności](chatgpt-plugin/skills/github-batch-operator/references/concurrency.md). Opcjonalne AUTOPILOT_SESSION_ID izoluje raporty lokalnego runnera. Wtyczka skills-only nie uruchamia centralnego koordynatora, nie odczytuje automatycznie innych czatów i nie zapewnia rozproszonego exactly-once.

## Kandydat 0.39.5 — utrzymanie i zaległości historyczne

Wzmocniono walidację i odzyskiwanie checkpointów, adaptację, portfel projektów, rejestr możliwości, mapę i selekcję kontekstu, bramki operacji i przeglądu, raportowanie oraz integralność obu pakietów ZIP. Szczegóły: [zakres](docs/development/LEGACY_0395.md), [dowody implementacyjne](docs/verification/LEGACY_IMPLEMENTATION_EVIDENCE.md) i [oddzielna ewaluacja hosta](docs/verification/HOST_EVALUATION.md). To wersja źródłowa kandydata, nie potwierdzenie publikacji ani aktualizacji instalacji.

## Wydanie etapowe 0.39.5.1
Zachowuje pełny historyczny kod 0.39.5. Manifest 0.39.5-1 jest prerelease, nie potwierdzeniem publikacji. Macierz testów rzeczywistego hosta dla stabilnego 0.39.5 nie przyjmuje automatycznie dowodów prerelease. Kolejność: [plan integracji](docs/development/RECONCILE_0395_V2.md).

Dynamiczne odkrywanie integracji: `references/dynamic-discovery.md` oraz lokalny `autopilot/discovery.py`. Każdy przebieg odświeża katalog aktualnie udostępnionych możliwości, a dobór działań uwzględnia zakres, autoryzację i dowody. Nie wymusza aktywacji wtyczek ani nie zastępuje testu hosta.

## Wydanie etapowe 0.39.5.2
Na podstawie wydania 0.39.5-1 zachowano dynamiczne odkrywanie i wszystkie historyczne commity. Dodano lokalny kontrakt JuliaGateway/WorkCoordinator, WorkStore SQLite, monitor, recovery i niezależne dowody. Natywne API Julia/Work nie jest częścią pakietu; dostępność i uprawnienia hosta muszą być potwierdzone. Testy: `python -m unittest discover -s tests -p 'test_work*.py' -v`.

## Wydanie etapowe 0.39.5.3
Nowy lokalny kontrakt `autopilot.portfolio_budget` łączy istniejący planer wielorepozytoryjny z rzeczywistymi obserwacjami czasu, twardym limitem rozpoczęć (także retry), opcjonalnymi limitami per projekt i szacunkami zadań. Priorytety bazowe pozostają niezmienne; opcjonalne starzenie jest ograniczone do 100. Współpracujący wykonawca zapisuje rezerwację przez CAS przed mutacją, uzgadnia skutek i oddziela rozpoczęcia od ukończonych celów. Profil Moodle znajduje się w `chatgpt-plugin/skills/github-batch-operator/references/portfolio-budget.md`. To kontrakt instruktażowy i lokalny, nie zegar hosta ani wdrożony globalny scheduler.

## Wydanie etapowe 0.39.5.4
`autopilot.work_watchdog` rozróżnia brak postępu od awarii, chroni ciągłość obserwacji, respektuje budżet i Retry-After. `WorkCoordinator.diagnose` nie uruchamia adaptera; `reconcile_failed` wymaga niezależnego dowodu zakończenia i uzgodnienia skutków, zanim lokalny WorkStore dopuści dalszą pracę tej samej gałęzi. Zachowuje FAILED, nie certyfikuje zadania. Zobacz `chatgpt-plugin/skills/github-batch-operator/references/watchdog.md`. To kontrakt referencyjny i instrukcje, nie niezależny proces, zegar lub wdrożony transport hosta.

## Wydanie etapowe 0.39.5.5
Moduły referencyjne `run_reporting`, `android_benchmark` i `course_progress` rozdzielają unikalne ukończenia od operacji, pomiary od szacunków i bramki ilościowe od jakościowych. Raport zbiorczy nie ujawnia surowych identyfikatorów; prezentacja mobilna zachowuje wynik. Android wymaga rzeczywistych par pomiarowych; Moodle osobnego dowodu importu. Brak natywnego kanału Julia, telemetrii urządzenia lub importu nie jest potwierdzeniem wykonania.

## Rozwój 0.39.5-6 — Artifact Transfer
Kontrakt `autopilot.artifact_transfer` oraz `references/artifact-transfer.md` opisują bezstratny transfer plików generowanych przez wtyczki, odczyt kontrolny i odsyłacze Moodle. Dostępność bajtów i uprawnienia zależą od rzeczywistych narzędzi. Próbę binarną PNG zapisano przez GitHub blob/tree/commit/CAS i odczytano z dokładnego commitu; nie jest to dowód eksportu z każdego dostawcy. Wersja -6 pozostaje robocza do zaliczenia integracji i bramek wydania.

## GitHub Releases — 0.39.5-7
Autoryzowana publikacja na GitHub przez `publication.github_release` i `.github/workflows/github-release.yml`: dokładny main, dwa zadania CI, przypięty artefakt, pełna weryfikacja ZIP, draft, odczyt plików i publikacja prerelease. Workflow wymaga odrębnego żądania `release/request/v<wersja>`; zwykły push i scalenie nie publikują wydania. Instrukcja: `chatgpt-plugin/skills/github-batch-operator/references/github-releases.md`. Nie jest to publiczne zgłoszenie do katalogu ChatGPT ani stabilne wydanie 0.39.5.

### Modularizacja (0.39.9-2)
Pierwsze trzy profile: `autopilot-orchestrator`, `plugin-discovery-engine`, `skill-optimizer`. Kanoniczny `github-batch-operator` pozostaje kompatybilnym punktem wejścia i jedynym właścicielem kolejki. Roadmapa AP-001–AP-096 obejmuje 24 planowane profile; obecnie trzy mają źródła, nie pełne dowody hosta. Zobacz [jednolitą roadmapę](docs/development/UNIFIED_ROADMAP_039_040.md).

### Modularizacja (0.39.9-3)
Osiem dodatkowych profili AP-073–080, w tym generator z czystym pomocnikiem planowania, pętla wykonawcza, pamięć projektowa, kontekst i adaptacyjna analiza. Pakiet pozostaje instruktażowy; Python jest narzędziem deweloperskim. Każdy profil pozostaje PARTIAL do pełnych dowodów, a AP-025 BLOCKED.

### Niezawodność wykonania (0.39.9-4)
AP-081–084 dodają cztery profile instruktażowe. V5.1 rozróżnia NO_VERIFIED_WORK od zakończenia, wymaga dowodów wyczerpania zakresu i czasu oraz zachowuje nieuzgodnione zapisy. Migrator V3 → V5 proponuje wyłącznie kontrolowaną zmianę promptu; nie zapisuje harmonogramu. Zrealizowana modularizacja źródłowa AP-073–084 pozostaje PARTIAL; AP-025 BLOCKED. Wtyczka instruktażowa nie wymusza działania hosta.

### Naprawa istniejącego kodu (0.39.9-5)
16 profili AP-073–088, V5.1 oraz CODE-REPAIR-DISPATCH-V1. W naprawach kodu przejdź od audytu do konkretnego źródła, sprawdzenia aktualnej usterki, testu i minimalnego diff. Kursy zachowują własną ścieżkę redakcyjną. Statusy PARTIAL nie stanowią dowodu rzeczywistej ewaluacji hosta. AP-025 BLOCKED.

### Komplet profili instruktażowych (0.39.9-6)
24 dodatkowe profile AP-073–096 oraz kanoniczny github-batch-operator (łącznie 25 SKILL.md). AP-089–096 obejmują integracje, przeglądarkę, kompozycję narzędzi, współbieżność, ONNX, multimedia, kursy i badania. Źródła i testy kontraktów nie stanowią dowodu rzeczywistej realizacji wszystkich możliwości. Wszystkie pakiety AP-073–096 pozostają PARTIAL, AP-025 BLOCKED.

### Weryfikacja naprawy (0.39.9-7)
Zawiera prace PR #62–63, kontrolę zakresów ścieżek, testy rzeczywistych lokalnych diffów Git i klasyfikację potwierdzonych commitów. Oczekujące CI pozostaje VERIFY, nie zwiększa licznika. Pakiet instruktażowy nie gwarantuje zachowania hosta. AP-025 BLOCKED.

### Kandydat 0.39.9-8

Integruje poprawki PR #69–71: niekompletne dowody CI i powody stronicowania, blokadę wyszukiwania bez zakresu odczytu, uzgadnianie skutku zapisu, niezakończony bootstrap oraz walidację statycznej tożsamości i przenośności ścieżek skills. Wcześniejsze CI poszczególnych PR nie zastępuje testu połączonego drzewa. Prywatną publikację i ewaluację hosta należy zweryfikować niezależnie.

### Kandydat 0.39.9-9

Uzgadnia brakujące mechanizmy PR #68 z wydanym 0.39.9-8: rozłączność identyfikatorów jobów między workflow oraz stabilność obserwacji run przed i po stronicowaniu, z zachowaniem wcześniejszych szczegółowych diagnoz. Skill Generator odrzuca nieprzenośne ścieżki, kolizje Unicode/wielkości liter i konflikty plik–katalog. Pełne CI tego kandydata i ewaluacja hosta pozostają odrębnymi bramkami.

PR #74–75 uzupełniają kandydata o kontrolę znacznika czasu CI, limit trzech prób, spójność bootstrap, ponowną kontrolę lokalnego flock, ciągłość rezerwacji portfela i skróty powiązania Work oraz wyniku. Łącznie 38 nowych metod regresyjnych względem wydania 0.39.9-8. Nie jest to blokada rozproszona ani dowód wykonania na rzeczywistym hoście ChatGPT.

## Eksperymentalne jądra lokalne (0.42.0-1)

Repozytorium zawiera referencyjny APNC1 w Pythonie, Rust, C++, ASM/SIMD, Go i WASM, testy procesowe i FFI, pomiary na x86-64/ARM64 oraz eksperymenty ZIP i SoXR. Pakiet ChatGPT nadal zawiera instrukcje i zasoby, nie uruchamialne binaria. Wyniki CI są lokalne/syntetyczne; aktywacja w hoście, pełna ewaluacja i dalsze etapy roadmapy pozostają otwarte. Zob. `docs/development/HYBRID_ENGINE_EXECUTION_PLAN.md`.


## Budżet i telemetria 0.42.0-2
DEFAULT-TIME-45-V2: w nowym autoryzowanym przebiegu wykonawczym domyślnie ustal 45 minut (2700 s) od rzeczywistego czasu otrzymania polecenia przez hosta, jeśli dostępny; w przeciwnym razie użyj pierwszej wiarygodnej obserwacji zegara przed inicjalizacją i jawnie oznacz FIRST_OBSERVATION. Nie wymyślaj czasu rozpoczęcia. Zapisz startedAt/deadlineAt/lastObservedAt i nie przesuwaj terminu przy wznowieniu, nowym celu ani zmianie wersji. Jawny inny czas lub jawny COUNT ma pierwszeństwo; istniejący zapisany budżet pozostaje niezmienny. Liczby wersji/prac/zadań/commitów są celami planowania, nie twardym limitem, chyba że użytkownik jawnie ustala limit. Dopóki jest czas i bezpieczna autoryzowana praca, wybieraj następny gotowy cel z roadmapy; nie kończ po osiągnięciu samej liczby. Każdy nowy commit ma do 480 s, ograniczone również przez pozostały czas i rezerwę. Nie rozpoczynaj operacji po TIME_END; brak świeżego zegara wymaga OBSERVE_CLOCK. Zakończenie wcześniej jest dopuszczalne przy udowodnionym wyczerpaniu zakresu, blokadzie, poleceniu stop lub ograniczeniu hosta. Nie obiecuj 45 minut działania ani pracy w tle.
CLOCK-PREFIX-V2: przed KAŻDYM widocznym komunikatem (także inicjalizacją, wynikiem operacji, błędem, heartbeat i odpowiedzią końcową; VERBOSE/DEBUG 0–4) pobierz rzeczywistą obserwację zegara hosta, jeśli dostępny. Format: 🤖 [AP] [ISO 8601 Europe/Warsaw z przesunięciem UTC lub TIME_UNKNOWN] [STATUS] treść. W ASCII: [AP] [ISO 8601 lub TIME_UNKNOWN] [STATUS] treść. Nie pomijaj pola czasu i nie wstawiaj przykładowej godziny, czasu Git commitu ani czasu starej obserwacji jako aktualnej. Nie przechodź na niższy poziom, aby ukryć brak czasu. Nie obiecuj emisji w trakcie blokującego wywołania. Gdy host nie daje zegara, podaj TIME_UNKNOWN, nie generuj fałszywego czasu. Zegar nie jest dowodem postępu. Ta reguła ma pierwszeństwo przed historycznymi przykładami samych ikon.


## 0.42.1-1 — CI-WAIT-RESUME
CI-WAIT-RESUME-V1: po zapisie i odczycie commitu utrzymuj zadanie VERIFY, zapisz dokładny SHA/ref, wymagane workflow/jobs, run/attempt, czas ostatniej obserwacji, deadline, licznik prób i nextCheckAt. Oczekujące CI nie stanowi samodzielnego powodu zakończenia. Domyślne pauzy 15/30/60 s, do 12 odczytów, respektuj Retry-After i wspólny budżet 45 min (480 s na nowy commit); nie resetuj deadline. Faktyczna pauza tylko przez zaobserwowany autoryzowany timer wykonawcy. Bez timera wykonaj niezależne READY zadanie na izolowanym ref i ponownie odczytaj CI przy najbliższej uzasadnionej okazji; nie udawaj pauzy ani nie wykonuj sztucznego spinu. Przed i po odczycie sprawdź HEAD/tree oraz kompletną, stabilną obserwację workflow i jobów. CI_PASS -> weryfikacja wszystkich kryteriów -> DONE -> wybór następnego zadania w tej samej sesji bez „kontynuuj”. CI_FAIL -> rzeczywiste logi, diagnoza i do trzech uzasadnionych prób naprawy w autoryzowanym zakresie; nie osłabiaj testów. Przy wyczerpaniu czasu/prób lub braku bezpiecznej operacji zapisz PENDING_CI, dokładny następny krok i nextCheckAt jeśli znany. Wznowienie poza sesją wyłącznie przez istniejący autoryzowany dostępny wykonawca; nie twórz harmonogramu ani nie obiecuj pracy w tle. Wszystkie komunikaty zgodnie z CLOCK-PREFIX-V2. Lokalny autopilot.ci_wait.wait_for_ci jest synchronicznym modułem z wstrzykniętymi callbackami; nie jest nowym transportem MCP, integracją runnera ani dowodem działania hosta.

## Stabilność interaktywna
INTERACTIVE-LIVENESS-V1: w Chat domyślnie jedno aktywne wywołanie zewnętrzne. Przed oczekiwaniem [WAIT_INTENT], przy rzeczywistych obserwacjach co 10 s [WAIT], po powrocie [OK]/[ERR]/[UNKNOWN]. Każdy komunikat z 🤖 [AP], świeżym czasem lub TIME_UNKNOWN i ASCII; domyślnie VERBOSE 4 / DEBUG 4. Nie obiecuj emisji podczas blokady hosta; uzgodnij nieznany skutek przed ponowieniem.

## Dwuwierszowa telemetria
TWO-LINE-TELEMETRY-V1: Każdy komunikat zawiera dwie linie. Pierwsza: 🤖 [AP] [rzeczywisty ISO 8601 Europe/Warsaw lub TIME_UNKNOWN] [VERBOSE n albo DEBUG n] [ASCII STATUS] kolorowy nagłówek. Druga: dokładna, konkretna treść białym kolorem w ciemnym motywie (w jasnym motywie czytelny domyślny kolor tekstu). VERBOSE wyłącznie planowane prace i zamiary, DEBUG wyłącznie zaobserwowane wykonanie, wynik, błąd, blokada lub oczekiwanie; po commicie DEBUG raportuje SHA/CI, a następny VERBOSE plan. [PLAN] niebieski/cyjan, [OK] zielony, [ERR] czerwony, [WAIT] i [BLOCKED] żółty, [UNKNOWN] szary, [RETRY] fioletowy. Przed pauzą VERBOSE [WAIT_INTENT], w trakcie rzeczywistych obserwacji DEBUG [WAIT] co 10 s, po pauzie DEBUG [WAIT_END]. Używaj natywnego formatowania kolorów wyłącznie gdy dostępne, inaczej emoji i czytelne ASCII bez surowych sekwencji ANSI w Chat. ANSI SGR wyłącznie w obsługującym je terminalu, z resetem po każdej linii; tekst bez sekwencji sterujących. Poziomy 0–4 i dowody zachowane; krytycznych błędów nie ukrywaj. Ten kontrakt ma pierwszeństwo przed historycznymi przykładami mieszającymi VERBOSE z wynikiem.


FAST-BOOT-V1 / LAZY-LOADING-V1: minimalny start GitHub, odroczone opcjonalne odczyty, cache zweryfikowanych źródeł i kooperacyjna diagnostyka oczekiwania. Pełne pomiary ChatGPT/Work pozostają otwarte.


LIVENESS-RECOVERY-V2: kooperacyjna diagnostyka, bezpieczny fallback, breaker, kompaktowy checkpoint, obserwowany lokalny worker i trwała pętla profilu. Pętla wymaga jawnego niezależnego weryfikatora; brak weryfikatora utrzymuje VERIFY. Pomiary hosta i pełna akceptacja nadal otwarte.


LIVENESS-CONTINUITY-V3: lokalny CLI `python -m autopilot.profile_loop_cli --repo OWNER/REPO --worktree PATH --checkpoint PRIVATE/checkpoint.json --roadmap PLAN.json` domyślnie planuje. `--execute --verify-executable /absolute/trusted/verifier --later-commits 12` jawnie wybiera lokalne wykonanie i odrębny weryfikator; generator nadal wymaga AUTOPILOT_EXECUTOR. Bez niezależnej akceptacji zachowuje VERIFY. Nie wypycha zmian ani nie uruchamia zdalnego hosta.

## COMMAND-REENTRY-V1 — znaczniki czasu i ponawianie polecenia

Lokalny `autopilot.profile_loop_cli --repeat-until-deadline` ponawia ograniczone partie tego samego polecenia wyłącznie po trwałym postępie, z jednym prywatnym checkpointem i pierwotnym terminem. Odczytuje zegar przed pierwszym wejściem i przy każdym kolejnym wejściu. Brak zegara, regresja czasu, nierozstrzygnięte VERIFY lub brak postępu zatrzymują reentry. Nie wymaga nowej wiadomości użytkownika i nie uruchamia kolejnej sesji ChatGPT. Lokalny wykonawca i niezależny weryfikator pozostają wymagani dla rzeczywistej pracy.

## DURABLE-RECOVERY-V4

Kandydat poprawkowy 0.43.3-6.4 zachowuje zaobserwowany UTC, trwały termin, prywatny zakres CI i ograniczenie prób naprawczych. Lokalny klasyfikator trzech drzew Git pomaga uzgadniać historyczne PR bez automatycznego scalenia; test na izolowanym rzeczywistym repozytorium Git potwierdza klasyfikację, nie pełne wykonanie hosta. Wersje roadmapy 0.43.4–0.43.16 mają nadal własne bramki akceptacji.

## PAUSE-HEARTBEAT-10-V1 / COMMAND-REENTRY-RECEIPT-V2

Świadoma pauza: zamiar, rzeczywiste obserwacje co 10 s i koniec, bez przyspieszania zapytań GitHub. Ponawianie lokalnych partii zachowuje jeden checkpoint i pierwotny deadline (np. jawne 45 min), uzgadnia odczytaną historię i potwierdzenia DONE przed kontynuacją. Nie tworzy nowych sesji ChatGPT ani nie zapewnia niezależnego timera hosta.

## CLOCK-SOURCE-V3 / Watchdog V2

CLOCK-SOURCE-V3: użyj rzeczywiście dostępnego bieżącego zegara hosta; przy niedostępnej strefie wyświetl zaobserwowany UTC. TIME_UNKNOWN tylko bez wiarygodnej obserwacji. LOCAL-WATCHDOG-ACTION-V1 i DURABLE-WATCHDOG-TICK-V2: lokalny wykonawca raportuje rzeczywisty czas, aktywność I/O, fazę, budżet i następną akcję; zapisuj diagnozę, pierwotny deadline i embargo. Odczyt istniejącego Work tylko po jawnej autoryzacji i świeżej bramce budżetu; brak postępu nie dowodzi awarii i nie uprawnia do ponownego launch. COMMAND-REENTRY-RECEIPT-V3: potwierdź dokładny zbiór nowych DONE; COMPLETE wyłącznie po domknięciu zakresu. Brak timera hosta nie pozwala obiecać niezależnej kontroli ChatGPT.


DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie. Cztery przebiegi to cel planowania, nie powód zakończenia: kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.


SINGLE-VERSION-V1 / COMMIT-12-V1: w każdym nowym przebiegu rozwojowym wybieraj jedną najwcześniejszą niedokończoną wersję roadmapy. Nie przechodź do następnej, dopóki bieżąca zawiera niezweryfikowane zadania; wyczerpanie okna 12 prac lub 12 zadań na pracę oznacza następny przebieg tej samej wersji. Po potwierdzeniu wszystkich zadań DONE przejdź w kolejnym przebiegu do następnej wersji. Do 12 merytorycznych commitów na zadanie w każdym przebiegu, cel czterech przebiegów, dalsze do pierwotnego deadline. Pierwszy przebieg naprawczy i jego konieczne zależności pozostają nadrzędne. Zachowuj istniejące okna i jawne limity; blokada nie oznacza ukończenia.
