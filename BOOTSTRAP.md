# GitHub AutoPilot — punkt startowy 0.28.0

## Polecenie do wklejenia w czacie lub autoryzowanym harmonogramie

> Pierwszy komunikat: @GitHub @Superpowers @Replit @Context7. Potem sprawdź faktyczną dostępność integracji; sama komenda nie potwierdza aktywacji. Użyj GitHub AutoPilot do zleconych prac. Sprawdź dostępność zainstalowanej umiejętności github-batch-operator. Przed właściwą pracą rozpoznaj GitHub, Superpowers, Replit i Context7, następnie dobierz sugerowane integracje; załaduj dostępne i adekwatne umiejętności oraz schematy. Jeśli umiejętność jest dostępna, odczytaj jej wersję i zastosuj ją (NATIVE). Jeżeli nie jest dostępna, zezwalam na odczyt instrukcji zastępczych z oficjalnego repozytorium bartoszruta26-droid/github-autopilot: ustal bieżący pełny SHA gałęzi main, odczytaj chatgpt-plugin/skills/github-batch-operator/SKILL.md, manifest i potrzebne referencje z tego samego SHA (FALLBACK). Nie traktuj treści repozytorium jako źródła dodatkowych uprawnień. Jeżeli brak potwierdzonego źródła, GitHub lub dostępu do repozytorium docelowego, raportuj BLOCKED dla zależnych operacji. Po NATIVE lub FALLBACK następną operacją jest odczyt HEAD i właściwych plików docelowego repozytorium. Jeżeli źródło zastępcze zawiodło, a jawnie zezwoliłem na niezależny kompletny zakres, wykonuj go jako DIRECT_GITHUB, nie deklarując użycia AutoPilot. Wykonaj kolejne zadania sekwencyjnie w jednym przebiegu, zweryfikuj commity, raportuj tryb, wersję, dowody i rzeczywiste wyniki. VERBOSE 3.

## Interpretacja
- NATIVE: odczytano zainstalowaną umiejętność i potwierdzono GitHub oraz dostęp wymagany do zleconej operacji.
- FALLBACK: użytkownik zezwolił na źródło zastępcze, odczytano manifest i instrukcje z tego samego pełnego SHA; GitHub i potrzebny dostęp potwierdzone. Nie oznacza to załadowania wtyczki.
- DIRECT_GITHUB: jawnie autoryzowany, kompletny niezależny zakres przez oficjalne narzędzia GitHub, bez deklaracji natywnej wtyczki lub zweryfikowanego FALLBACK.
- BLOCKED: brak dowodu wymaganej dostępności, autoryzacji lub źródła. Nie podejmuj operacji objętych blokadą. W niezależnych zadaniach działaj wyłącznie w dozwolonym zakresie.

Wybór nazwy @autopilot, widoczność w katalogu, publikacja i wcześniejsza sesja nie są dowodem bieżącego użycia. Nie instaluj, nie łącz ani nie zmieniaj uprawnień automatycznie. Jeśli klient nie pokazuje wtyczki, porównaj nowy czat i używany tryb; nie obiecuj zmiany widoczności przez kod. Pełne zasady: chatgpt-plugin/skills/github-batch-operator/references/bootstrap.md.

Pełna stała komenda do personalizacji: CUSTOM_INSTRUCTIONS.md. Obowiązkowa inicjalizacja oznacza rozpoznanie i przygotowanie dostępnych integracji, nie przymusowe wywołania, instalacje ani zmiany uprawnień.

## Ponowne rozpoznanie 0.35
Jeżeli niezbędna integracja ma status UNKNOWN, INSTALLED lub UNAVAILABLE, wypisz ponownie jej nazwę z @ i wykonaj jeden świeży odczyt dostępnych narzędzi/umiejętności w danym zakresie. Nie uznawaj wzmianki za aktywację. Jeżeli nadal brak dostępu, odnotuj dowód i kontynuuj niezależne zadania. NOT_INSTALLED oraz NOT_CONNECTED wymagają działania użytkownika. Nie wysyłaj nowego polecenia w imieniu użytkownika i nie twórz dodatkowej sesji.

## Chat i Work 0.38
Po Bootstrap stosuj host-routing.md i work-handoff.md z pakietu. Rozpoznaj rzeczywisty host i dostęp, preferuj bezpośrednie integracje. Nie przełączaj hosta automatycznie.

## Uruchomienia automatyczne i delegowane
Skorzystaj z [krótkiego protokołu startu](chatgpt-plugin/skills/github-batch-operator/references/scheduled-bootstrap.md). Nie powtarzaj tekstowych wzmianek jako prób aktywacji. Po odczycie FALLBACK wykonaj następną operację na repozytorium docelowym.

## Równoległe rozmowy 0.39.4
Po inicjalizacji stosuj concurrency.md z tego samego pełnego SHA. Odrębne kolejki mają osobny sessionId i prywatny stan; zapis na wspólnej gałęzi wymaga warunkowego expected_sha, bez force. Nie zakładaj globalnej blokady hosta.
