# AP-021 — porównanie BWE z referencją i resamplingiem

Stan: lokalny mechanizm pomiarowy, nie certyfikat jakości wytrenowanego modelu.
Wykorzystaj legalnie dostępne, niepoufne próbki PCM16 mono 48 kHz, zachowaj
referencję i jej SHA-256. Przygotuj wąskopasmowy sygnał wejściowy z tej samej
próbki udokumentowanym filtrem i resamplingiem. Wykonaj niezależnie zwykły
resampling SoXR VHQ do 48 kHz i inferencję wybranego modelu na identycznym
wejściu, z rzeczywistym receipt modelu, licencji, SHA-256 i providera.
Udokumentuj wyrównanie czasowe i poziom sygnału, nie koryguj wyniku w sposób
preferujący jedną metodę. Nie używaj prywatnych nagrań pacjentów.

```bash
python -m autopilot.audio_bwe_benchmark --source narrow.wav --reference clean.wav --baseline soxr.wav --candidate bwe.wav --aligned --authorized
```

Porównanie wykorzystuje okna Hann 2048, krok 1024, RMSE i względny błąd
widmowy (zespolony, zależny od fazy) w pełnym zakresie i powyżej częstotliwości
Nyquista wejścia. Wartość null oznacza brak wystarczającej energii odniesienia,
nie wynik zero. Niższy błąd oznacza większe podobieństwo do wyrównanej próbki,
nie automatycznie lepszą zrozumiałość ani naturalność. Użyj wielu reprezentatywnych
próbek i niezależnej oceny odsłuchowej. Raportuj wyniki osobno dla CPU i
faktycznie użytego akceleratora oraz wersji modelu. Nie licz upsamplingu jako
odzyskania rzeczywistej informacji. Model i SoXR nie są uruchamiane przez
sam helper. Syntetyczne fixture nie potwierdzają działania wytrenowanego modelu.

Próby pełnego cyklu z rzeczywistymi wagami, porównanie jakości odsłuchowej,
pomiary urządzenia i limity RAM pozostają otwarte.
