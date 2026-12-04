# Ciągłość przebiegu 0.34

Przypadek regresji: wykonano 2 z 24 zadań, GitHub i zapis dostępne, kolejka niepusta, brak potwierdzonej blokady. To nie jest COMPLETE ani BATCH_END. Następna operacja to wybór gotowego zadania, wykonanie, zapis i weryfikacja w ramach dostępnego czasu sesji.

1. Na wejściu ustal zatwierdzony zakres oraz kilka konkretnych celów, jeśli zlecenie obejmuje kilka etapów. Dla każdego celu zaplanuj samodzielnie weryfikowalne jednostki z kryteriami. Nie dziel jednej operacji na sztuczne jednostki. Licz unikalne ID zadań faktycznie zweryfikowanych w tej sesji; odczyty, commity, testy i komunikaty same w sobie nie są zadaniami.
2. Cel: jawny target użytkownika > jawny utrwalony profil > DEFAULT-PROFILE-V1 (default-profile.md, 27 zadań, do 81 commitów); starszy profil adaptacyjny zachowuje adaptation.nextTarget > 24. Cel nie jest hardLimit. Ustal jawny limit tylko wtedy, gdy użytkownik faktycznie go wymaga. Nie reinterpretuj „24 zadania” jako automatycznego zakazu kontynuacji, jeśli użytkownik określił cel. Nie rozszerzaj zakresu na nieautoryzowane projekty.
3. Przed kolejną mutacją uzgodnij HEAD, odzyskaj ACTIVE, zweryfikuj VERIFY i znane skutki READY zgodnie z next-task.md. Następnie wybierz gotowe zadanie. Po zapisie odczytaj faktyczny commit i utrwal stan, dowód oraz kolejną konkretną operację w autoryzowanym checkpointcie. Gdy nie ma uprawnień do trwałego checkpointu, raportuj stan i brak trwałości; nie udawaj zapisu.
4. Gdy ukończono bieżący cel albo jego zadania są zablokowane, sprawdź niezależne cele z zatwierdzonego zakresu. PLAN_NEXT_GOAL oznacza uzupełnienie kolejki bez odrębnej sesji. Zachowaj ID i dowody ukończonych zadań, aby nie liczyć ich ponownie. Nie zmieniaj planu bez powodu ani nie generuj sztucznej pracy. Nie wykonuj nowej mutacji tej samej gałęzi podczas nieuzgodnionego VERIFY.
5. Przed zakończeniem zastosuj bramkę: COMPLETE tylko gdy cały zakres ukończony i dowody zweryfikowane. BATCH_END tylko po osiągnięciu jawnego hardLimit; wcześniej rozpoczęte operacje należy uzgodnić bez nowych zadań. BLOCKED tylko gdy nie ma niezależnej bezpiecznej operacji i podano rzeczywistą przyczynę. USER_STOP wymaga rzeczywistego polecenia; HOST_LIMIT wymaga zaobserwowanego ograniczenia. Jeśli przyczyna niedokończonego przebiegu jest nieznana, raportuj UNKNOWN i pozostałe zadania, nie przypisuj błędu limitom. Oczekujące CI, osiągnięcie celu i raport cząstkowy nie są samodzielnymi powodami zakończenia.
6. Raportuj liczbę unikalnych zweryfikowanych jednostek, ukończone cele, pozostałą kolejkę, ostatni SHA i przyczynę zakończenia. Nie deklaruj 24/24 bez dowodów. Po raporcie cząstkowym kontynuuj, jeżeli istnieje bezpieczna następna operacja i host pozwala. Nie próbuj obchodzić ograniczeń hosta ani samodzielnie uruchamiać nowych sesji.

Pomocnik autopilot.continuity.decide_run działa na checkpointcie i przekazanych obserwacjach. Nie steruje cyklem życia ChatGPT, nie potwierdza samodzielnie dowodów i nie gwarantuje wykonania 24 zadań. Procedura instruktażowa obowiązuje również wtedy, gdy Python nie jest wykonywany.

## Czas 0.39
Jeżeli checkpoint zawiera timeBudget, stosuj time-budget.md przed wyborem zadania. TIME_END i TIME_DRAIN są odrębnymi przyczynami zatrzymania, nie COMPLETE. Brak zegara lub jego regresja wymaga odświeżenia obserwacji.

## Rozliczenie adaptacji 0.39.5
Utrwal początkowy snapshot tej sesji i zachowaj go przez wznowienia. Na końcu porównaj go z aktualnym checkpointem przy potwierdzonym HEAD. Licz dokładnie różnicę zbiorów DONE, po niezależnej weryfikacji każdego nowego ID; nie licz ponownie historii ani powtórzonych dowodów. Zachowaj stare DONE i ich kryteria. Stosuj jawny target albo odtworzony cel początkowy. Powtórne rozliczenie tej samej pary snapshotów musi dać ten sam wynik, a sprzeczny wynik wymaga uzgodnienia. Pomocnik record_run_outcome przygotowuje nowy snapshot bez zapisu; utrwal z kontrolą rewizji i blob SHA. Nie zastępuje testu rzeczywistej adaptacji hosta.

## 0.39.5 — rozliczenie adaptacji nie omija historii
Przed zaliczeniem nowych DONE sprawdź względem startowego snapshotu również rozpoczęte i zablokowane zadania oraz zaplanowane operationKey, stosując wspólną bramkę historii checkpointu. Nie licz jednostki po podmianie kryteriów, zależności, commitu lub licznika prób; nie pozwalaj na utratę wcześniejszych dowodów. Zadania rzeczywiście nierozpoczęte nadal mogą zmienić plan w autoryzowanym zakresie.

## Regresja raportu bez pracy — V5
NO_VERIFIED_WORK opisuje licznik, nie warunek terminalny. W przebiegach zaplanowanych stosuj scheduled_run_decision oraz EXECUTION-GATE-V5. Nie kończ po samym odczycie audytu i PR. Gdy istnieje dalszy niezależny autoryzowany zakres, wykonaj nextAction, a dopiero po udokumentowanym warunku końcowym raportuj wynik.
