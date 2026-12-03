# Audyt rzeczywistego checkout CI — kandydat 0.39.5

Data odczytu: 3 grudnia 2026 r. Zakres: 10 przebiegów źródłowych macierzy 337 powiązań implementacyjnych. Wykonano niezależny odczyt logów obu zadań, wiersza `git log -1 --format=%H` i obiektu Git commit (pole `tree.sha`) dla deklarowanego oraz rzeczywiście pobranego SHA.

**Wynik: 20/20 zadań z identycznym drzewem Git.** Cztery przebiegi pobierały dokładny SHA gałęzi, sześć syntetyczny commit scalający PR. We wszystkich sześciu przypadkach drzewo syntetycznego commitu było identyczne z drzewem deklarowanego kandydata. Nie utożsamiamy pola API `head_sha` z rzeczywistym checkout. Powiązania metod z kodem pozostają uzasadnione identycznością drzew, a nie twierdzeniem o identyczności obiektu commit.

| CI run | Deklarowany HEAD | Rzeczywisty checkout obu zadań | Wspólne drzewo | verify / bwe-cpu | Wynik |
|---|---|---|---|---|---|
| [47146610997](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47146610997) | `42c108b9730040b46295e705ce5c62866fcdb593` | `42c108b9730040b46295e705ce5c62866fcdb593` | `0ae61e7176259a55db377e97cc7536cac61f6f46` | 144396242015 / 144396242644 | HEAD_IDENTICAL |
| [47151531647](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47151531647) | `a64c9947ec19df94dab7fbfe8a84bc3e99207e2a` | `4ba6e0c6a857e9a39cdc63068b58a83987852dbe` | `314c17515b616a4057e75f6c4e9b3b34594535dd` | 144414219806 / 144414219518 | TREE_IDENTICAL |
| [47157473216](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47157473216) | `fc8036b8f13b818b6a73f08280af114597239c5c` | `dfab848898e7bdd129264f00f285f964cc7d7ab6` | `a12e919268432ba7044831dc528c85859bb89a8f` | 144435353896 / 144435353125 | TREE_IDENTICAL |
| [47158534307](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47158534307) | `05ca765f515d0e8c30091e33342c8cb9afbe7fe7` | `05ca765f515d0e8c30091e33342c8cb9afbe7fe7` | `6f56671c78dffc1bbf3c2aff660b7797e1fe4d3e` | 144439184006 / 144439183240 | HEAD_IDENTICAL |
| [47163485452](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47163485452) | `4d36b6bdefae75fe1da7d247eb83e7dc5464b107` | `4d36b6bdefae75fe1da7d247eb83e7dc5464b107` | `34f181e4100d3c20ed919a2b76d641f5b5ba2e34` | 144457078676 / 144457078244 | HEAD_IDENTICAL |
| [47167142841](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47167142841) | `9e6fb30827d63a2ab7350fac23544e87079c2016` | `6d57de31827a6fa0527e1bf3a41edc312949e7be` | `defbcee2ff1f75c9e5315528c97b1d32295eaf23` | 144470358741 / 144470358126 | TREE_IDENTICAL |
| [47167967279](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47167967279) | `66f19e13a8a2b1994c6ddd33b56882411dffed94` | `609fc89c58af0c273a270ca1f0eade7d5e7434e2` | `900bdd0d3170561fed57fbd4a76ed96495692a43` | 144473348832 / 144473349655 | TREE_IDENTICAL |
| [47168200200](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47168200200) | `b439c496d4effc20e554492912beff0fc5646471` | `e0cec210a84ebceb8c467dbb9955f217d44588c4` | `9712e4f46346870614ec7241d875a17244ec0388` | 144474021015 / 144474021436 | TREE_IDENTICAL |
| [47169385043](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47169385043) | `3badf2a5cb74cf9c448aefff84592ad7dfe718d2` | `3badf2a5cb74cf9c448aefff84592ad7dfe718d2` | `2dad9d7d9607172900ba713463f7e9dd4df2fe82` | 144481211575 / 144481211961 | HEAD_IDENTICAL |
| [47174801936](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47174801936) | `ce730e5f36120b98cebcc8c6fe73dad39daa8d12` | `235f2eff6c5e23005a1373a9b6733e157917f7d7` | `7c25d6bbd6b4df89e6ebd8fe80e8423f63241f46` | 144497606163 / 144497606497 | TREE_IDENTICAL |

## Granice wniosku
- To dowód tożsamości drzewa śledzonych plików i zapisanych wyników CI, nie identyczności wszystkich zależności wykonawcy, nie pomiar środowiska ChatGPT ani dowód publikacji.
- Dla przyszłych testów wymagamy jawnego checkout SHA gałęzi, porównania odczytanego HEAD i rejestracji drzewa. Test dokładnego kandydata nie zastępuje niezależnej kontroli scalenia z aktualną bazą; po zmianie bazy należy uzgodnić drzewo, przegląd i testy.
- Macierz nadal obejmuje 337/375 powiązań, nie 337 niezależnych testów hosta. Statusy hosta pozostają bez zmian.
