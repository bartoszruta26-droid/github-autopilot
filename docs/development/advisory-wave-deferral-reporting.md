# Jak czytać odroczenia w planie doradczym

`plan_wave` zwraca rekomendacje ze znacznikiem `ADVISORY_ONLY`. Nie potwierdza uruchomienia,
rezerwacji zasobu ani zakończenia zadania. Poniższe stany opisują jedną obserwację,
nie trwały problem i nie upoważnienie do poszerzenia zakresu.

| Wynik planera | Co wpisać do raportu |
| --- | --- |
| `HEAD_CHANGED` / `DEPENDENCY_UNVERIFIED` | Zadanie pominięte, bo stan gałęzi lub zależność nie zostały potwierdzone dla bieżącego planu. |
| `ESTIMATE_MISSING` / `TIME_FIT` | Brak oszacowania albo zadanie nie mieści się w zaobserwowanym budżecie. Nie licz go jako rozpoczętego. |
| `BRANCH_OCCUPIED` | Zasób zajęty w danych wejściowych albo już użyty przez inną rekomendację. Sam wynik nie wskazuje, która z tych sytuacji zaszła. |
| `START_LIMIT` / `NO_OBSERVED_SLOT` | Limit startów albo brak wolnego miejsca w tej obserwacji. To nie jest dowód wyczerpania limitu dostawcy. |
| `NO_AUTHORIZED_RESOURCE_SLOT` | Nie znaleziono pasującego wykonawcy w zaobserwowanym, dozwolonym zakresie. |

Licz rekomendacje oddzielnie od faktycznych startów i od zakończeń. Jeśli nie ma
potwierdzenia faktycznego startu, zapisz „start niepotwierdzony”; nie wstawiaj
zera w miejsce brakującej obserwacji. Nie ujawniaj identyfikatorów prywatnych
wykonawców ani ich zakresów w publicznym raporcie.

Źródło stanów: [lokalny planer doradczy](../../autopilot/parallel_wave.py).
