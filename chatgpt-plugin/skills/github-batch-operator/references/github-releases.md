# GitHub Releases — kontrolowana publikacja (0.39.5-7)

GitHub Release, tag, artefakt Actions i wydanie Plugin Creator to odrębne obiekty. Sam commit ani artefakt CI nie stanowi publikacji. Publiczne repozytorium oznacza publiczną dystrybucję pliku; przed publikacją sprawdź jawne upoważnienie, licencję i brak danych poufnych. Nie zmieniaj widoczności repozytorium ani prywatnej instalacji ChatGPT.

## Polecenia i stany
- RELEASE LIST / STATUS: odczytaj rzeczywiste Releases, tag, ID, draft/prerelease, target, assets, rozmiary i sumy; np. GitHub fetch GET /repos/{owner}/{repo}/releases oraz /releases/tags/{tag}. Odczyt nie nadaje prawa zapisu.
- RELEASE PREPARE: ustal repo, wersję, dokładny SHA i tree, reguły gałęzi, wymagane CI, run/attempt/job ID, oryginalny artefakt i jego digest; zweryfikuj manifesty, inwentarz i wszystkie bajty. Odróżniaj wersje stabilne od prerelease.
- RELEASE PUBLISH: tylko w autoryzowanym zakresie. Jeśli istnieje rzeczywiste narzędzie publikacji, użyj go zgodnie ze schematem. Jeżeli nie ma, wykorzystaj już zatwierdzony workflow wydawniczy danego repo lub przygotuj jawnie autoryzowaną wąską procedurę. Nie próbuj omijać uprawnień, zakazów lub ochrony repo. Brak transportu = BLOCKED.
- RELEASE VERIFY: odczytaj tag i jego commit, release ID i stan, listę plików, rozmiary, digest oraz pobierz pełne opublikowane bajty; porównaj SHA-256. Przy nieznanym skutku sprawdź stan przed ponowieniem. Nie usuwaj, nie nadpisuj, nie przesuwaj tagów; konflikty wymagają uzgodnienia.
- RELEASE REPORT: osobno przygotowany pakiet, draft, publikacja, readback i stabilność hosta. Nie zwiększaj licznika celów na podstawie samych wywołań.

## Własne repo github-autopilot: gotowy mechanizm GitHub Actions
Po scaleniu i zaliczeniu CI na dokładnym aktualnym main odczytaj run, attempt i artefakt, wszystkie wymagane jobs verify oraz bwe-cpu; użyj tylko zweryfikowanego ZIP w artefakcie. Przy jawnym żądaniu publicznej publikacji oraz kontroli zawartości utwórz nową gałąź release/request/v<wersja> bezpośrednio od tego SHA. Dodaj wyłącznie .autopilot-release/request.json w jednym commicie. Nie edytuj workflow ani kodu na gałęzi żądania. Przykład struktury (wartości SHA/ID uzupełnij wyłącznie z rzeczywistych odczytów):

```json
{
  "schemaVersion": 1,
  "repository": "bartoszruta26-droid/github-autopilot",
  "version": "0.39.5-7",
  "sourceSha": "<pełne SHA>",
  "sourceTree": "<pełne SHA drzewa>",
  "runId": 0,
  "runAttempt": 0,
  "artifactId": 0,
  "artifactSha256": "<64 znaki>",
  "zipSha256": "<64 znaki>",
  "publicDistributionAuthorized": true
}
```

Zera i znaczniki są wyłącznie przykładem i nie przejdą walidacji. Repozytorium workflow akceptuje tylko numeryczne prerelease zgodne z manifestem; stabilna publikacja ma odrębne bramki, nie obchodź ich przez zmianę nazwy. Workflow github-release.yml uruchamia się wyłącznie po dodaniu żądania na gałęzi release/request/**. Kontroluje dokładny rodzic i diff, main, CI, zewnętrzny i wewnętrzny SHA-256, wersję i wszystkie pliki. Tworzy draft, sprawdza jego pliki i dopiero publikuje prerelease; odczytuje tag oraz oba opublikowane pliki. Istniejący zgodny publiczny release można tylko ponownie zweryfikować. Istniejący draft lub obcy tag wymaga ręcznego uzgodnienia. Nie ponawiaj nieznanego zapisu. Brak dostępu/zgody, niewłaściwy SHA, błąd lub oczekiwanie CI pozostają jawne.

Nie przenoś do wydania całego artefaktu Actions (może zawierać prywatny stan), jedynie zweryfikowany ZIP i SHA256SUMS.txt. Moduł publication.github_release działa w autoryzowanym wykonawcy GitHub Actions z ograniczonym GITHUB_TOKEN; sam skill nie tworzy tokenów ani nie wywołuje niedostępnego endpointu. Dla innych repo stosuj protokół ogólny i faktyczne narzędzia; nie kopiuj ślepo workflow przypiętego do github-autopilot.
