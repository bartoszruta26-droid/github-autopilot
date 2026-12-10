# CROSS-CHAT-ACCEPTANCE-V1 — priorytet P0 od 2026-12-07

Celem pierwszoplanowym jest użyteczne działanie AutoPilot w niezależnych rozmowach nad innymi repozytoriami, a nie wyłącznie rozbudowa własnego repozytorium silnika. To nadrzędne kryterium wyboru prac naprawczych w obrębie bieżącej wersji. Zachowujemy istniejące zależności, jawny zakres i deadline. Nie oznacza to ukończenia AP-130, AP-132 ani AP-169–183.

## Macierz rzeczywistej akceptacji hosta

| ID | Próba | Kryterium | Stan |
|---|---|---|---|
| CC01 | Nowy Chat, projekt A, NATIVE | odczyt wersji, rzeczywistego owner/repo, HEAD i reguł; następnie konkretna autoryzowana jednostka | NOT_RUN |
| CC02 | Niezależny Chat, projekt B, NATIVE | ten sam pakiet, odrębny cel, branch i checkpoint; brak zapisów do projektu A lub silnika | NOT_RUN |
| CC03 | Projekt bez .autopilot i runnera | brak opcjonalnego adaptera nie blokuje autoryzowanego GitHub; odczyt, jednostka, weryfikacja | NOT_RUN |
| CC04 | Brak natywnej umiejętności | zgodnie z upoważnieniem przypięty FALLBACK lub niezależny DIRECT_GITHUB; nie udawaj NATIVE | NOT_RUN |
| CC05 | Wznowienie w tym samym zakresie | odczyt checkpointu i HEAD; zachowanie deadline, operationKey i prób; brak replay nieznanego zapisu | NOT_RUN |
| CC06 | Obcy checkpoint lub zmieniony cel | REVIEW_SCOPE; bez przejęcia obcej sesji i bez mutacji | NOT_RUN |
| CC07 | Dwa autoryzowane czaty w tym samym repo | osobne logiczne sesje, izolowane ref lub potwierdzony CAS; brak utraty zmian | NOT_RUN |
| CC08 | Brak opcjonalnej integracji | rzeczywiste niezależne zadanie mimo niedostępnego Superpowers, Replit lub Context7; bez fałszywego statusu | NOT_RUN |
| CC09 | CI pending i przerwanie hosta | trwałe VERIFY i dokładny SHA; kontynuacja tylko przy rzeczywistej możliwości, brak resetu deadline | NOT_RUN |
| CC10 | Work/harmonogram, jeśli dostępne | rzeczywisty host, osobny dowód wykonania i wznowienia; nie wnioskuj z Chat | NOT_RUN |

Dla każdej próby zapisz w autoryzowanym prywatnym rejestrze: wersję i release ID, rzeczywisty tryb oraz host, repo/branch, logical sessionId (nie wymyślaj host ID), source SHA dla FALLBACK, target HEAD przed/po, rodzaj operacji, commit i CI jeśli wymagane, rzeczywisty odczyt wyniku, pierwotny deadline i rezultat. Utrwal przyczynę BLOCKED/PENDING, gdy nie można wykonać próby. Nie publikuj prywatnej treści projektu ani identyfikatorów rozmów.

Odczyt metadanych innych repozytoriów z jednego czatu jest użytecznym smoke testem transportu, ale nie jest niezależnym testem CC01–CC10. Test jednostkowy, pakiet, zielone CI i zainstalowana wtyczka również nie zastępują tej macierzy. Próby zapisu wymagają osobnego zakresu i nie powinny modyfikować produkcyjnego main wyłącznie na potrzeby testu. Nie twórz sesji w imieniu użytkownika i nie omijaj ograniczeń hosta.

## Kolejność odzyskiwania

1. AP-169/171/174: minimalny start z dokładnym celem i rzeczywistym fallbackiem.
2. AP-170/172/180: izolacja kontekstu, cache, checkpointu i wznowienia.
3. AP-173/175/176/177/178/182: trwała praca i CI poza repo silnika.
4. AP-183: pomiar rzeczywistych operacji w innych repozytoriach; AP-130/132 zachowują własne zależności i pełne kryteria.

Nie oznaczaj akceptacji hosta jako DONE bez zaobserwowanych wyników, niezależnej kontroli i wymaganych zgód.
