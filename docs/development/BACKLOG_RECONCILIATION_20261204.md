# Uzgodnienie zaległości AutoPilot — 2026-12-04

Baza obserwacji: PR #105, SHA 69a737b9dc196cfc2a647a8d38703c3bf6186334; dwa potoki CI 47405161157 i 47405160931 SUCCESS. Main 31265147bad8c0773a5736fa80a9b2d6c3fa5582, wersja pakietu 0.41.2-1. Odrębne gałęzie naprawcze nie są wydaniami. Nie zmieniono numeracji ani zależności. Nie uznano żadnego pakietu AP za DONE na podstawie samego benchmarku.

## Rozliczenie nowo uzupełnianych pakietów
| ID | Dowód kodu | CI na dokładnym HEAD | Pozostaje |
|---|---|---|---|
| AP-115 | PR #106, fdf5817dcc7ab2746225e1dcfbc8aa2d6ec28542 | 47406675761, 47406674169 SUCCESS; 9 testów | Reprezentatywne autoryzowane dokumenty, parser semantyczny, porównanie natywne, integracja |
| AP-116 | PR #108, 337046b3d8a9af6b1a4d1a4cd7f74bc19a9730fb | 47407357247, 47407357125 SUCCESS; 4 testy | Natywne mikrojądra, odsłuch, prawdziwe audio, integracja |
| AP-117 | PR #107, e435e57eb46e5747024e848e7d5fb91230b26ffa | 7/7 SUCCESS, w tym 47407085880, Node v22.23.5 | Browser/CSP, shared memory, porównanie w losowej kolejności JIT, dowód rzeczywistego SIMD i host |
| AP-109 | PR #109, 18d655eeeb14d719591a5421e4ebedc53fa971e7 | 47407849673 w toku, 47407849480 oczekuje w chwili obserwacji | Wyniki CI, izolacja potomków i zależności, wersja ABI, produkcyjny transport i pomiar |

AP-115: 3 syntetyczne korpusy x 4 warianty x 11 prób. Markdown: DEFLATE1 27891 B/8761283 ns, DEFLATE6 18346 B/16290038 ns, DEFLATE9 18227 B/16709046 ns, stored 2237934 B/7693701 ns. Artefakt 15879848439, digest serwera sha256:ffbceba76ce38303531434ccc0f5cdbc91c63e41bf37d782bfb0e70852a10de9. Nie jest to pełny parser DOCX/PDF.

AP-116: 4 obciążenia x 4 profile x 11 prób. FFmpeg 6.1.1-3ubuntu5, dla 16->96 kHz mediany SWR/SoXR20/28/33: 40.815/40.995/41.629/41.132 ms. Tłumienie wybranych obrazów i aliasów zmierzone na syntetycznych tonach; brak dowodu rekonstrukcji pasma lub jakości odsłuchowej. Artefakt 15880445821, digest serwera sha256:649df12d8f319c6b52db88051c7326487d9306766ba9a66a584317fb1b47acf3.

AP-117: 758 porównań na kompilację, 1516 łącznie, 8 workloadów x 2 tryby x 11 próbek na kompilację. 38409/38420 B, pamięć liniowa 5570560 B, limit 67108864 B, zero importów, brak dowodu realnego SIMD, wpływ kolejności JIT nierozstrzygnięty. Artefakt 15878499541, digest serwera sha256:7be9b3dd6aad3cf2b88593b1b5f01e50fa35b840aa9f8c2fba48dfb11a5500fd.

## Statusy z wcześniejszych eksperymentów
AP-106–108: ADR i prototyp APNC1, PR #92–94, brak pełnego transportu i integracji. AP-109–111: FFI/parity/workspace, PR #94–101, #109, macierz Linux x86/AArch64 #104; nadal Go, SBOM, pełna reprodukowalność, wydania. AP-112–114: eksperymenty SIMD/ASM/PGO #97–104, brak pełnej bramki optymalizacji, ASM AArch64. AP-118: CPU ORT #105; brak fizycznego GPU/NPU i rzeczywistych modeli. AP-122: #104 CPU/RSS; brak pomiaru temperatury/energii/Androida. AP-119–121 i AP-123 pozostają PROPOSED, bez fikcyjnej promocji.

## Kolejność odzyskania (nie zastępuje kanonicznej kolejki)
1. AP-003–025: uzgodnić dowody hosta, 447 wpisów NOT_RUN, transfer i audio, brakujące testy, autoryzacja wydania.
2. AP-026–068, AP-069–096: uzgodnić wcześniejsze gałęzie koordynatora i skills, Linux/MCP/Android/Julia/EDGE/Moodle, rzeczywiste integracje i bezpieczeństwo. Nie zastępować ich pracą nad SIMD.
3. AP-097–105: rzeczywisty A/B host, rozproszone wykonanie, przyrostowa analiza i bezpieczne CI.
4. AP-106–114: dokończyć adapter, Go, SBOM/licencje/reprodukowalne artefakty; zachować niepromowane eksperymenty.
5. AP-115–117: zweryfikować oraz zintegrować trzy niezależne gałęzie; PR #109 jest oddzielnym warunkiem dla integracji produkcyjnej. Nie zmieniać pierwotnego przypisania 0.43.1.
6. AP-118–123: modele, fizyczne providery, wybór runtime, testy A/B hosta. Dopiero potem AP-124–132.

Brak upoważnienia do automatycznego scalenia lub publikacji, brak potwierdzonego wykonawcy GPU/NPU/Android. Wersje 0.42.2/.3 i 0.43.2/.3 to dodatkowe etapy eksperymentalne, nie zamienniki zakresu historycznego. Aktualizować dowody w PR i rejestrze na podstawie dokładnego SHA. Nie tworzyć nowych numerów jako sposobu ominięcia zaległości.
