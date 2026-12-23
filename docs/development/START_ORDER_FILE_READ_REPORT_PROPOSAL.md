# Propozycja zapisu kontroli START-ORDER per plik

Stan źródłowy: `4a269c0e7a19ed842edcbd731509d03ae0250c6a`, wersja 0.43.13. To propozycja formatu raportu, nie zmiana obowiązującego kontraktu, pakietu ani dowód odczytu w Chat.

Polecenie diagnostyczne ma pięć podstawowych odczytów na podstawie START-ORDER. Dodatkowe zasoby są wymagane warunkowo. Poniższe przykłady rozdzielają dwie informacje, które obecny zbiorczy `startup_diagnostics.packageRead` traktuje łącznie.

| Zasób | Rodzaj | Przykładowy stan kontroli |
|---|---|---|
| github-batch-operator/SKILL.md | podstawowy | READ_OK |
| references/host-execution-contract.md | podstawowy | READ_OK |
| references/default-profile.md | podstawowy | READ_OK |
| references/bootstrap.md | podstawowy | READ_OK |
| references/initialization.md | podstawowy | SKILL_READ_FAILED |
| references/auto-x3.md | warunkowy | NOT_REQUESTED |
| references/verification.md | warunkowy | NOT_REQUESTED |

Przykładowy wynik: **4/5, PARTIAL**. Nie zwiększaj licznika o zasoby niepotrzebne w teście. Jeśli wszystkie pięć odczytów się powiedzie, a polecenie AUTO ×3 wymaga dodatkowego zasobu, ale ten zawiedzie, raport rozdziela 5/5 podstawowych od jednego wymaganego warunkowo, którego nie odczytano. W takim przypadku wykonanie zależnego polecenia nadal pozostaje niepotwierdzone.

Raport musi również wskazać, skąd pochodziła obserwacja: repozytorium lub ZIP, natywny odczyt w bieżącym hoście, albo źródło nieustalone. Dla każdej rzeczywiście odczytanej instrukcji zachowaj jej ścieżkę, zaobserwowaną wersję i końcowy znacznik zgodnie z kontraktem. Przykładowe stany z tabeli nie są rzeczywistą obserwacją. Rozbieżna wersja wymaga VERSION_MISMATCH. Odczyt pakietu nie potwierdza natywnego odczytu ani wykonania.

Aktualny zbiorczy CLI: `autopilot/startup_diagnostics.py`. Kanoniczne instrukcje: `chatgpt-plugin/skills/github-batch-operator/SKILL.md`. Zmiany wykonawczego formatu wymagają osobnych testów i odbioru hosta; nie zmieniono historycznych PR.
