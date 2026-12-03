# Moodle — bramki jakości i postęp rozdziałów

Odczytaj rzeczywisty course.md, standard konkretnego kursu, aktualny HEAD i checkpoint. Kwalifikuj ID przez kurs/rozdział/etap. Nie stosuj jednego arbitralnego standardu do wszystkich kursów.

1. Ilościowo: znaki, sekcje, tabele, diagramy, przypadki, pytania, źródła i multimedia. Mierz na pełnym odczycie wskazanego SHA, nie na fragmencie lub szacunku. Zdefiniuj metodę liczenia i nie dubluj elementów.
2. Jakościowo: niezależny audyt treści, weryfikacja źródeł, działanie multimediów, format GIFT, struktura i rzeczywisty import Moodle. Każda bramka ma oddzielny dowód PASS/FAIL albo NOT_RUN. Nie utożsamiaj liczby źródeł z ich trafnością, ani walidacji składni z importem. Opracowania medyczne wymagają odpowiedniej kontroli naukowej i klinicznej; rozróżniaj aktualne zalecenia od poglądów.
3. Zachowaj dokładny commit i świeży HEAD oraz dowody dla tej wersji. Po zmianie zweryfikuj adekwatność dowodów; nie kopiuj automatycznie PASS ze starszego SHA. Oddziel przygotowanie redakcyjne od importu, nie zmieniaj Moodle ani nie publikuj treści bez upoważnienia.
4. `autopilot.course_progress.review_chapter` przyjmuje jawny standard i pomiary oraz odrębne bramki dla dokładnego SHA. Zwraca READY wyłącznie przy spełnieniu standardu i wszystkich bramek, IMPORT_UNCONFIRMED przy zaliczonych pozostałych kryteriach i niewykonanym imporcie, w pozostałych przypadkach REVIEW_REQUIRED. Helper nie dokonuje importu, audytu merytorycznego ani odczytu pliku. Zaufany wykonawca odpowiada za dowody.
5. W kolejce portfela wybieraj rzeczywiste brakujące etapy, nie ponownie zaliczone cele. Przy nieznanym skutku zapisu użyj Watchdog i Recovery. Po każdym bloku wykonaj commit i odczyt; aktualizuj spis treści, checkpoint i rejestr multimediów zgodnie ze standardem repozytorium. Zbiorczy raport do Julii nie zawiera prywatnych danych pacjentów ani innych niepotrzebnych identyfikatorów.

## Artifact Transfer
Materiały generowane przez wtyczki zapisuj w repozytorium zgodnie z artifact-transfer.md, po sprawdzeniu praw i dostępności bajtów. Uzupełniaj odsyłacze w treści i rejestr multimediów, weryfikuj oba. Nie utożsamiaj zapisu z importem Moodle.
