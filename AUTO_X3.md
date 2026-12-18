# AUTO ×3

W Chat lub Work wybierz GitHub AutoPilot i wpisz „AUTO ×3 w repozytorium właściciel/projekt, w zakresie …”. Akceptacja etapu uruchamia kolejny w ramach tej samej sesji. Zakończenie sesji zatrzymuje pracę. Wznowienie wymaga dostępnego punktu kontrolnego i ponownego wywołania. Tryb nie uruchamia samodzielnie systemd.

## POWTÓRZ N RAZY · AUTO ×N · REPEAT N

Gdy użytkownik podaje liczbę i jedną komendę, np. „Powtórz 15 razy: uruchom testy modułu”, wykonuj tę samą komendę kolejno N razy łącznie w bieżącym Chat albo Work. Nie oczekuj „kontynuuj” między iteracjami. Jawna liczba ma pierwszeństwo przed domyślną pętlą czasową, cyklem pięciu i AUTO ×3. Samo AUTO ×3 bez żądania powtórzenia konkretnej komendy nadal oznacza naprawę, rozwój i optymalizację. Nie mnoż liczby przez trzy.

1. Ustal komendę, liczbę, repozytorium i zakres. Przy „powtórz poprzednią” użyj ostatniej jednoznacznej komendy użytkownika. Przy braku komendy lub liczby doprecyzuj raz przed startem. Nie uruchamiaj rekurencyjnie polecenia powtarzania.
2. Zachowaj identyfikator serii, komendę bez sekretów, pierwotny termin, licznik i wyniki. Przed iteracją sprawdź stop, budżet, uprawnienia i efekty poprzedniej operacji. Dla „kontynuuj rozwój” każda iteracja pobiera kolejne gotowe zadanie z aktualnej kolejki. Dla testów wykonaj faktycznie każde powtórzenie bez zastępowania go wynikiem z pamięci podręcznej.
3. Po potwierdzeniu wyniku zapisz numer i dowód, następnie od razu wykonaj kolejną iterację. Raportuj zwięźle postęp i na końcu wynik K/N. Nie uznawaj samego planu ani ponowienia błędu za kolejną ukończoną iterację.
4. Zatrzymaj serię przy pierwszym nieusuniętym błędzie, niepewnym skutku, wymaganej zgodzie, wyczerpaniu kolejki lub budżetu. Nie powtarzaj nieodwracalnego działania bez jednoznacznej autoryzacji każdego skutku. Nie obchodź zatwierdzeń hosta. Przy wznowieniu uzgodnij stan, pomiń potwierdzone wykonania i zachowaj pierwotny limit. Nie obiecuj pracy po zamknięciu sesji.

### Linux — jedna komenda bez przygotowywania planu JSON

Z katalogu repozytorium wykonaj serię 15 uruchomień testów.

```bash
install -d -m 700 "$HOME/.local/state/auto-x3"
state="$HOME/.local/state/auto-x3/testy-01.json"
python3 -m autopilot.auto_x3 --repeat 15 "$state" -- python3 -m unittest discover -s tests -p test_auto_x3.py
python3 -m autopilot.auto_x3 --status "$state"
```

Wykonawca przyjmuje 1–100 powtórzeń. Argumenty po separatorze trafiają bezpośrednio do programu. Cała seria ma wspólny limit 45 minut i 480 sekund na pojedyncze wykonanie. Licznik rośnie tylko po kodzie 0. Błąd zatrzymuje serię bez automatycznej ponownej próby. Status pokazuje completed, target oraz nextPhase. Ta sama komenda z tą samą ścieżką stanu wznawia serię od potwierdzonej granicy. Po zakończeniu ponowne wywołanie niczego nie powtarza. Dla nowej serii wybierz nową nazwę pliku. Przy blocked lub uncertain najpierw sprawdź skutki operacji. Wykonawca Linux uruchamia programy lokalne, nie wysyła wiadomości do ChatGPT.

## Opcjonalny wykonawca Linux na Raspberry Pi

Osobny program Python 3.10+ wykonuje zatwierdzone lokalne polecenia. Nie generuje kodu samodzielnie. Aby wykonywać prace programistyczne, podaj własny program wykonawczy w run i sprawdzian w verify. Plan jest wykonywalnym kodem z uprawnieniami użytkownika. Przechowuj go i stan poza repozytorium, w prywatnym katalogu. Nigdy nie uruchamiaj niezaufanych planów ani kodu PR z sekretami.

Z katalogu zaufanej kopii repozytorium uruchom poniższy przykładowy plan diagnostyczny. Testuje trzy fazy bez modyfikacji projektu.

```bash
install -d -m 700 "$HOME/.local/state/auto-x3"
cd_state="$HOME/.local/state/auto-x3"
cat > "$cd_state/demo.json" <<'JSON'
[
 {"id":"status","phase":"repair","run":["git","status","--short"],"readonly":true},
 {"id":"suite","phase":"develop","needs":["status"],"run":["python3","-m","unittest","discover","-s","tests","-p","test_auto_x3.py"],"readonly":true},
 {"id":"check","phase":"optimize","needs":["suite"],"run":["git","diff","--check"],"readonly":true}
]
JSON
systemd-run --user --unit=auto-x3 --working-directory="$PWD" \
  --property=Restart=on-abnormal --property=RestartSec=10s \
  /usr/bin/python3 -m autopilot.auto_x3 "$cd_state/demo.json" "$cd_state/demo.state"
journalctl --user -u auto-x3
```

Usługa wymaga działającego menedżera użytkownika systemd. Po wylogowaniu zależy od konfiguracji linger. Po restarcie urządzenia uruchom ponownie to samo polecenie z tym samym stanem. Do pracy bez systemd użyj ostatniego polecenia python3 bez otoczki systemd-run. Nowy cykl wymaga nowej ścieżki stanu. Nie uruchamiaj dwóch cykli na tej samej kopii roboczej.

- needs wskazuje wcześniejsze zadania. Domyślnie wykonanie jest szeregowe. Podaj resources jako listę wszystkich współdzielonych zasobów, aby dopuścić do trzech rozłącznych zadań jednocześnie. Wspólne repozytorium zapisuj pod jednym kluczem. Niezależne zadania mogą działać w trakcie verify.
- verify musi być kontrolą tylko do odczytu. Do CI podaj sprawdzian oczekujący na właściwy SHA, np. gh run watch z konkretnym ID i --exit-status. Kod 0 oznacza sukces. 75 oznacza błąd przejściowy, 124 limit czasu. Do trzech ponowień dla verify, readonly lub idempotent. Inne błędy blokują zadanie. Limit polecenia 480 s, cyklu 2700 s.
- audit_inputs podawaj tylko dla deterministycznych readonly razem ze wszystkimi plikami zależności i konfiguracji. Klucz zawiera polecenia i SHA-256 zawartości. Cache działa w obrębie cyklu. Nie używaj dla CI ani zmiennego stanu zewnętrznego.
- Stan zawiera liczbę prób, czas pracy procesów, wynik i trafienia cache. Przy uncertain lub blocked sprawdź skutki, popraw przyczynę i przygotuj nowy plan wyłącznie dla pozostałej pracy. Nie usuwaj dowodów. Puste fazy zawierają zero zadań.

## Podgląd postępu bez uruchamiania poleceń

W drugim terminalu można odczytać ostatni zapis stanu, również w trakcie pracy wykonawcy.

```bash
python3 -m autopilot.auto_x3 --status "$HOME/.local/state/auto-x3/demo.state"
```

Wynik JSON zawiera ukończone etapy (`completedPhases`), pierwszy nieukończony etap (`nextPhase`), pozostały czas oraz stany i liczniki prób zadań już wpisanych do dziennika. Kod wyjścia 0 potwierdza odczyt. Zakończenie wszystkich etapów potwierdza `complete: true`. Stan `running` opisuje ostatni zapis i sam nie potwierdza działania procesu.

Pola `readonly` i `idempotent` przyjmują wyłącznie wartości logiczne JSON. Tekst `"false"` powoduje odrzucenie całego planu przed pierwszym poleceniem. Pliki audytu są haszowane blokami po 256 KiB. Brak pliku lub zmiana jego zawartości wykryta pomiędzy początkiem a końcem audytu blokuje to zadanie. Niezależne zadania w tym samym etapie mogą się zakończyć.

## Pauza i wznowienie AUTO ×N

Domyślnie wykonuj serię bez przerw na potwierdzenie. „Pauza po K” oznacza K ukończonych iteracji łącznie. Przy „pauza” nie rozpoczynaj następnej operacji. Po uzgodnieniu skutku trwającej operacji zapisz PAUSED, identyfikator serii, K/N, pierwotny termin, ostatni potwierdzony wynik i następne zadanie. Potwierdź, czy stan zapisano trwale, czy jest dostępny tylko w rozmowie. „Status” zwraca postęp bez wykonywania pracy. „Wznów” kontynuuje tę samą serię od K+1 po weryfikacji celu, uprawnień, czasu i aktualnego stanu repozytorium. Nie powtarzaj potwierdzonych zapisów. Jeśli minął termin, zgłoś TIME_END. Jeśli nie można ustalić skutku operacji, zatrzymaj serię do uzgodnienia wyniku. Nie zakładaj, że wiadomość dotrze podczas trwającego wywołania narzędzia.

### Linux

```bash
state="$HOME/.local/state/auto-x3/seria-02.json"
mkdir -p "$(dirname "$state")"
python3 -m autopilot.auto_x3 --repeat 15 --pause-after 5 "$state" -- python3 --version
python3 -m autopilot.auto_x3 --status "$state"
python3 -m autopilot.auto_x3 --repeat 15 --resume "$state" -- python3 --version
```

W drugim terminalu można też wykonać `python3 -m autopilot.auto_x3 --pause "$state"` dla istniejącej serii. Żądanie obowiązuje na najbliższej granicy iteracji. Jeśli ostatnie wykonanie już trwa, seria może się zakończyć. `pauseRequested` oznacza oczekiwanie, a `paused` potwierdzoną przerwę. Kod wyjścia 3 oznacza pauzę. Przy wznowieniu zachowaj katalog, argumenty, licznik docelowy i ścieżkę stanu. Czas pauzy wlicza się do wspólnego limitu. Flagi pauzy dotyczą tylko trybu --repeat.
