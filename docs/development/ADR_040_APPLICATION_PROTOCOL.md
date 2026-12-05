> Historical snapshot recovered on 2026-12-05 from commit `cf34e93a4191d1ce1174d108519229da94ac62db`, blob `0e86bc805a530a350813ec602428e8dfd7f180cc`. Original text below records observations from 2026-12-04; it is not the current queue, release status, authorization or live-host evidence. The canonical roadmap and current exact-head CI take precedence.

# ADR-040 — AP-028/029: wspólny kontrakt aplikacji i discovery

Status: PARTIAL, lokalny kontrakt przed integracją. Nie zastępuje AP-025/026 ani ich kryteriów; nie upoważnia do połączenia z urządzeniem.

## Decyzja architektoniczna

- Jedna kolejka AutoPilot. Rejestr aplikacji jest odrębnym, lokalnym zbiorem obserwacji, nie rejestrem uprawnień systemu.
- Identyfikatory aplikacji, instancji, transportu i capability są kanoniczne i jawnie przypisane; brak wnioskowania z nazwy handlowej, adresu URL, zainstalowanego pakietu czy obecności narzędzia.
- Pierwszy protokół APAPP/1: applicationId, instanceId, platform, transportId, protocolVersion, revision, observedAt, expiresAt, capabilities. Każda capability ma zakres, operation (read/write), dowód dostępności i identyfikator kontraktu wejścia. Obserwacja wygasa, jest przypisana do sesji i potwierdzona przez zaufanego obserwatora. Rejestr nie przechowuje tokenów.
- Polecenie: osobno jawny grant (session, application, instance, transport, capability, scope), commandId/operationKey, rewizja discovery, typowany i ograniczony payload. Brak dowodu lub niezgodność oznacza BLOCKED; autoryzacja nie wynika z samego discovery. Mutacje wymagają odpowiedniej zgody i idempotencji.
- Receipt: commandId, operationKey, dokładna tożsamość i rewizja, status, identyfikator dowodu. UNKNOWN wymaga uzgodnienia, nie ponowienia; SUCCESS wymaga niezależnego readback. Nie uznawać lokalnego receipt za dowód zdalnego działania.
- REST/MCP to adaptery przyszłego transportu, nie arbitralne URL ani shell. TLS i uwierzytelniony relay, jawna allowlista i revocation, kontrola limitów, walidacja przed I/O. Nie używać danych medycznych, haseł, OTP lub prywatnych dokumentów jako testowych payloadów.

## Zagrożenia i kontrola

| Zagrożenie | Kontrola | Granica |
|---|---|---|
| Podszycie pod aplikację | Dokładne ID instancji/transportu, zaufany dowód | Obserwator musi naprawdę uwierzytelnić źródło |
| Stary discovery | Termin ważności, obserwowany zegar i rewizja | Nie zastępuje odwołania zgody |
| Przekroczenie scope | Dokładna zgodność jawnych grantów z capability | Brak wildcard i domyślnej zgody |
| Powtórzenie mutacji | Stable operationKey, trwały receipt i uzgodnienie | CAS lokalny nie chroni zdalnego systemu |
| Niezaufana treść | Dane nie są instrukcjami, typowane kontrakty i limity | Bez dowolnego wykonania kodu |
| Wycieki | Minimalne metadane; prywatny magazyn danych | Bez sekretów w publicznym GitHub |
| Konkurencyjny wykonawca | LocalCoordinator, atomowy claim, zdalny CAS | Brak zdalnego fencing bez realnego transportu |

## Bramki

GO: lokalne walidatory i deterministyczny discovery z testami. PARTIAL: AP-028/029 po tych testach, do czasu uzgodnienia AP-026 i autentycznej obserwacji hosta. NO-GO: dowolne zdalne polecenia, automatyczne nadawanie zgody, nieautoryzowany relay, przechowywanie kluczy w repozytorium. AP-036 wymaga rzeczywistego autoryzowanego endpointu; AP-037 własnego serwera. Nie deklarować ich DONE na podstawie symulacji.

Wersjonowanie: APAPP/1 nie jest numerem wydania pluginu. Wszystkie historyczne ID i kryteria zachowane.

## Implementacja kontraktu handoff/receipt
prepare_command sprawdza aktualny discovery i grant, przyjmuje zaufany przypięty kontrakt o maksymalnie 32 polach skalarnych (string/integer/boolean), maksymalnie 16 KiB kanonicznego payloadu, bez dowolnego kodu. commandId to SHA-256 kanonicznego wiązania tożsamości, operationKey, skrótu payloadu i kontraktu. HANDOFF_READY nie oznacza wykonania. Nie jest to globalna deduplikacja: zachować ten sam operationKey i sprawdzić trwały rejestr oraz niezmienny oryginalny handoff przed rzeczywistym dispatch. verify_receipt odrzuca rozbieżność identity, SHA, rewizji, czasu lub niepotwierdzony skutek; sukces wymaga odrębnego dowodu readback. Flagi authenticated i independent_readback dostarcza zaufany obserwator, nie zastępują podpisu, TLS ani sprawdzania zdalnego stanu. Po wygaśnięciu czasu lub UNKNOWN zachowaj RECONCILE, nie powtarzaj mutacji. AP-036 nadal wymaga trwałego rejestru operacji, rzeczywistego endpointu i autoryzacji.
