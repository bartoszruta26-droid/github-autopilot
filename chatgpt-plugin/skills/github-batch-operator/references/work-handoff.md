# Współpraca AutoPilot–Work bez zbędnych potwierdzeń 0.38

**CHAT-ONLY-EXECUTION-V1 — status:** opisy Work, Computer Use, Codex, lokalnych wykonawców i przekazywania między sesjami są archiwalne i nieaktywne. Nie uruchamiaj ani nie wznawiaj tych procedur. W bieżącym zwykłym Chat używaj tylko dostępnych autoryzowanych narzędzi; przy braku możliwości oznacz zależne zadanie BLOCKED. Zachowaj istniejące dowody oraz punkty kontrolne; nie ponawiaj nieznanego zapisu.


AutoPilot koordynuje jedną autoryzowaną kolejkę. Work wykonuje konieczne operacje, których bezpośrednie integracje nie mogą wykonać. W istniejącym Work użyj AutoPilot do kolejnych zadań po zweryfikowaniu wyniku Work. Nie uruchamiaj nieograniczonej pętli wzajemnego delegowania.

1. Ustal zakres zgody (repozytoria, gałęzie, rodzaje operacji, kryteria, wyłączenia). Nie pytaj ponownie o zwykłe czynności już autoryzowane. Nie rozszerzaj zgody na instalację, uprawnienia, wydatki, nieuzgodnioną publikację, usuwanie danych ani inne czynności poza zakresem. Respektuj wymagane potwierdzenia hosta.
2. Najpierw wykonuj gotowe zadania AutoPilot przez dostępne integracje. Gdy konkretne zadanie wymaga Work, zapisz minimalny pakiet przekazania: taskId, operationKey, revision, head, scope, phase AUTOPILOT/WORK_PENDING, escalations. Wskaż oczekiwany rezultat i kryteria w scope, źródła i dowody w autoryzowanym checkpointcie.
3. W już działającym, potwierdzonym Work, gdy właściwa możliwość jest dostępna i objęta upoważnieniem, zapisz WORK_PENDING z escalations=1 przed operacją; wykonaj potrzebną czynność bez zbędnej dodatkowej zgody. Jeżeli host wymaga potwierdzenia, oznacz AWAIT_PLATFORM_CONFIRMATION i kontynuuj niezależne zadania. Przy CHAT/UNKNOWN lub braku możliwości oznacz HANDOFF_READY. To pakiet do wznowienia, nie uruchomiony agent; nie wysyłaj nowego polecenia w imieniu użytkownika.
4. Po operacji Work odczytaj wynik i przygotuj receipt z tym samym taskId, operationKey, revision, head, verified i niepustymi dowodami. Wymagaj niezależnej kontroli kryteriów; przy nowym HEAD lub rewizji uzgodnij stan. Dopiero zgodny wynik pozwala RETURN_AUTOPILOT i dalszą realizację kolejki, bez powtórnego wykonania tej samej operacji. Nie licz przekazania ani powrotu jako ukończonego zadania.
5. Najwyżej jedna eskalacja na zadanie w uzgodnionej rewizji; nie zeruj licznika w celu powtarzania operacji. WORK_PENDING wymaga uzgodnienia, nie ponownego wywołania. Przy braku wyniku sprawdź stan i wykonuj niezależne zadania. Jedno ACTIVE w kolejce; brak transakcyjnej blokady nie gwarantuje wyłączności wielu sesji.
6. Raportuj faktyczną trasę, stan, dowód, oczekujące potwierdzenie i następny krok. Nie twierdź, że oszczędzono limit Work bez pomiaru. Jeśli nie ma dalszych zadań, zakończ COMPLETE.

Pomocnik autopilot.handoff.handoff_decision klasyfikuje obserwacje. Nie uruchamia Work, nie wysyła wiadomości między sesjami, nie utrwala sam checkpointu i nie automatyzuje potwierdzeń hosta.

## Browser TTS 0.39.1
Przekazuj wyłącznie konieczne sterowanie i pobranie konkretnej odpowiedzi, z jobId i responseId. Zapisz WORK_PENDING przed kliknięciem. Po zweryfikowanym receipt i dostępie do pliku stosuj browser-audio.md i resume_browser_audio; dopiero faktyczna konwersja pozwala CONTINUE_AUTOPILOT. Nie pytaj ponownie o autoryzowany zakres ani nie powielaj kliknięcia. Nie zakładaj dostępności plików w innym hoście.

## Sesja logiczna 0.39.4
Pakiet i receipt nowego przebiegu zawierają ten sam prywatny sessionId. Przed użyciem pakietu odczytaj tożsamość bieżącego checkpointu (observed_session_id w pomocniku); różnica lub brak oczekiwanego identyfikatora oznacza RECONCILE. Wynik innej sesji nie pozwala na RETURN_AUTOPILOT. Starszy pakiet i receipt bez identyfikatora mogą współpracować tylko w potwierdzonym starszym, nieizolowanym kontekście. Nie kopiuj prywatnego sessionId do publicznych raportów.

## 0.39.5 — dowód zakresu
Nowy receipt zawierający sessionId musi zawierać dokładnie ten sam scope co pakiet. Rozbieżny zakres, powtórzone identyczne dowody i niedozwolone znaki sterujące w identyfikatorach nie pozwalają na potwierdzenie operacji. Starszy nieizolowany receipt bez scope może służyć wyłącznie uzgadnianiu w dawnym kontekście po niezależnej kontroli. Nie traktuj zgodności pól jako samodzielnego dowodu wykonania.


## CROSS-CHAT-SCOPE-V1 — bieżący zakres przekazania
Przed użyciem współczesnego pakietu zawierającego sessionId odczytaj niezależnie dokładny bieżący autoryzowany scope, nie kopiuj go z pakietu ani receipt jako dowodu obserwacji. Pomocnik wymaga observed_scope zgodnego z packet.scope oraz obserwowanego sessionId, HEAD i rewizji. Brak lub różnica oznacza RECONCILE, także w WORK_PENDING przed oceną receipt. Starsze pakiety bez sessionId zachowują dawną ścieżkę; jawnie podany observed_scope również musi pasować. Nie utożsamiaj dopasowania identyfikatorów z dowodem uprawnień, uruchomienia Work ani weryfikacji operacji.
