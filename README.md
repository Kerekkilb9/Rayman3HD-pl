# Rayman 3 HD Recompiled – polska wersja

<!-- ODZNAKA -->
![Tłumaczenie 100.0%](postep/odznaka.svg)
<!-- /ODZNAKA -->

Nieoficjalne spolszczenie do [Rayman 3 HD Recompiled](https://github.com/MysteriousAeon/rayman3-hd-recompiled)
w formie moda (Settings → Mods). Łączy oficjalne polskie tłumaczenie z wersji PC (2003) z nowymi tłumaczeniami
tekstów, które pojawiły się dopiero w wersji HD, i dodaje polskie litery do czcionki gry.

*Unofficial Polish translation mod for Rayman 3 HD Recompiled..*

> [!NOTE]
> **Użycie AI w projekcie.** Skrypty i narzędzia w tym repozytorium powstały z pomocą asystenta AI
> (Claude, Anthropic). Nowe tłumaczenia (`tlumaczenie/tlumaczenie_wlasne.csv`) są mojego autorstwa.
>
> **Dla współtwórców:** zmiany przygotowane z pomocą AI są mile widziane w narzędziach, skryptach
> i dokumentacji. Nie przyjmuję natomiast tłumaczeń wygenerowanych przez AI – teksty w kolumnie `polski`
> muszą być pisane samodzielnie, a zmiany w obecnych tłumaczeniach mają być uzasadnione.

<!-- POSTEP -->
## Postęp

Procent liczony od liczby znaków angielskiego oryginału (dłuższe teksty ważą więcej). Aktualizowane przez `py narzedzia\r3pl.py zapisz`.

| Kategoria | Postęp | Teksty |
|---|---|---|
| Teksty z polskiej wersji PC | ![100.0%](postep/pc.svg) | 289&nbsp;/&nbsp;289 |
| Teksty dodane w HD | ![100.0%](postep/hd.svg) | 135&nbsp;/&nbsp;135 |
| Dialogi w grze | ![100.0%](postep/dialogi.svg) | 592&nbsp;/&nbsp;592 |
| Napisy do filmików | ![100.0%](postep/filmy.svg) | 69&nbsp;/&nbsp;69 |
| **Razem** | ![100.0%](postep/razem.svg) | **1085&nbsp;/&nbsp;1085** |

Poza licznikiem: **78 kwestii dialogowych do sprawdzenia w grze** – nie wiadomo, gdzie padają (często nie mają polskiego nagrania), więc na razie zostają po angielsku. Uzupełniane po zgłoszeniach.
<!-- /POSTEP -->

Mod jest praktycznie gotowy. Możliwe przeoczenia wynikają, z braku polskich kwestii.

## Co pobrać

| plik z [Releases](https://github.com/Kerekkilb9/Rayman3HD-pl/releases) | co daje | czego potrzebujesz |
|---|---|---|
| `rayman3-pl-<wersja>.zip` | polskie teksty i napisy, angielskie głosy | portu 1.8.0 lub nowszego |
| `rayman3-pl-dubbing-builder-<wersja>.zip` | polskie teksty, **dialogi i filmy z polskim dubbingiem** | portu **2.0.0** lub nowszego i polskiej wersji Rayman 3 na PC |

**Same napisy:** Rayman Settings → Mods → Install .zip, a potem Game language = English.

**Z dubbingiem:** rozpakuj paczkę i uruchom `Zbuduj-dubbing.exe` (Linux: `Zbuduj-dubbing.sh`). Otworzy się okno, w którym
wybierasz foldery i klikasz „Zbuduj i zainstaluj”. Program składa dialogi i filmy
na Twoim komputerze z Twoich własnych plików i sam instaluje gotowy mod. Trwa to kilka minut, a Pythona nie trzeba
instalować. Szczegóły są w pliku `CZYTAJ.txt`. W paczce nie ma żadnych głosów ani filmów z gry. Gotowego moda nie udostępniaj,
bo on już je zawiera.

## Co jest przetłumaczone

- menu, opcje, ekrany zapisu, menu pauzy, nazwy krain, galeria stworów, podręcznik Murfy'ego, podpowiedzi
  – z polskiej wersji PC,
- teksty dodane w HD (porady, tryb zdjęć, nowe stwory, menu Xboxa) – nowe tłumaczenia,
- napisy do dialogów w grze – przepisane z polskiego dubbingu wersji PC, a tam, gdzie go nie było, nowe tłumaczenia,
- napisy do filmików – z polskiego dubbingu filmów z wersji PC,
- polskie litery ą ć ę ł ń ś ź ż Ą Ć Ę Ł Ń Ś Ź Ż w czcionce gry.

Kilkadziesiąt kwestii dialogowych nie ma jeszcze tłumaczenia – części nie da się dopasować bez grania
(np. kwestie bez polskiego nagrania albo gry słów), więc w grze zostają po angielsku. Zgłoszenia z miejsca
w grze, gdzie pojawia się angielski tekst, są mile widziane.

Dubbing obejmuje 861 nagrań (dialogi i okrzyki) i 6 filmów. Ruch ust jest dopasowany do angielskich nagrań, więc nie
zawsze się zgadza.

## Wymagania

 **Rayman 3 HD Recompiled** 1.8.0 lub nowszy (portable albo przez Recomp Launcher), z zaimportowanym pakietem gry.

Grę uruchamiaj przez launcher albo `Play.cmd`, nigdy przez `bin\r3hd.exe`.

Polskie litery (wszystkie, także **Ą**) dodaje do czcionki narzędzie portu. Składa je z liter i znaków własnej
czcionki gry, a mod zawiera tylko ich opis, bez obrazków z gry. Port potrafi to od wersji 1.8.0, na starszym mod się nie
włączy.

## Budowanie moda ze źródeł

Do zbudowania moda potrzebujesz:

1. **Rayman 3 HD Recompiled** 1.8.0 lub nowszy z zaimportowanym pakietem gry,
2. **polskiej wersji Rayman 3 PC** (oficjalne wydanie z polskimi tekstami) – folder z `Gamedatabin`,
3. **Pythona 3** (np. `winget install Python.Python.3.12`) – bez dodatkowych bibliotek.

Uruchom **`zbuduj.cmd`** i podaj folder Rayman 3 HD Recompiled (ten z `app` i `data`) oraz folder polskiej
wersji PC (ścieżki zostaną zapamiętane w `sciezki.cmd`). Powstanie **`wynik/rayman3-pl-<wersja>.zip`** – w grze:
**Rayman Settings → Mods → Install .zip**, a potem **Game language = English** (mod podmienia angielskie teksty).

## Jak to działa

| plik | co robi |
|---|---|
| `zbuduj.cmd` | dwuklik: pyta o foldery gier (raz) i uruchamia `r3pl.py zbuduj` |
| `narzedzia/r3pl.py` | jedno polecenie do wszystkiego: `zbuduj`, `edytor`, `zapisz` (pomoc: `py narzedzia\r3pl.py`) |
| `narzedzia/teksty.py` | dopasowuje polskie teksty z `fix.lvl` wersji PC do slotów angielskich w HD (wyrównanie sekwencji + `tlumaczenie/poprawki_dopasowania.txt`), tworzy arkusze robocze, zapisuje tłumaczenia do `tlumaczenie/tlumaczenie_wlasne.csv` i liczy postęp do README |
| `narzedzia/mod.py` | bierze polskie litery z narzędzia portu (`r3hd_modkit glyphs`), tworzy `mod.json` i pakuje moda narzędziem portu (`r3hd_modkit pack`), które sprawdza wszystko względem plików gry; wynik trafia do `wynik/` |
| `narzedzia/edytor.py` | edytor tłumaczeń w przeglądarce (lokalnie) z odsłuchem dialogów; nagrania PL (z wersji PC) i EN (z HD) wyciąga sam do `prywatne/` |
| `narzedzia/okno.py` | okno buildera dubbingu; `start.ps1` znajduje port i je otwiera (uruchamia go `Zbuduj-dubbing.exe` albo `uruchom.cmd`) |
| `narzedzia/dubbing.py` | składa mod z dubbingiem i instaluje go w porcie; `dialogi.py` i `ubi_adpcm.py` odczytują nagrania z wersji PC, `filmy.py` i `bink_audio.py` wkładają polską ścieżkę do filmów z HD |
| `dubbing/` | instrukcja, ikona i źródła programów uruchamiających do paczki z builderem; `Zbuduj-dubbing.exe` kompiluje polecenie `wydanie` |
| `tlumaczenie/tlumaczenie_wlasne.csv` | nowe tłumaczenia tekstów z HD (klucz, polski tekst, hash slotu) |
| `tlumaczenie/poprawki_dopasowania.txt` | ręczne poprawki dopasowania PC → HD |
| `robocze/` | arkusze generowane z plików gry (do tłumaczenia i podglądy) |
| `wynik/` | zbudowany mod (`mod_pl/`, `rayman3-pl-<wersja>.zip`), nie trafia do repozytorium |
| `notepadpp/` | kolorowanie składni arkuszy dla Notepad++ (Język → Zdefiniuj własny język → Importuj) |

## Tłumaczenie

Szczegółowa instrukcja: **[JAK_PRACOWAC.md](JAK_PRACOWAC.md)** – które pliki edytować, kiedy uruchamiać który skrypt, edycja CSV, komunikaty buildera.

1. Uruchom `zbuduj.cmd` – powstanie `robocze/do_przetlumaczenia.csv` (teksty bez odpowiednika w wersji PC: dialogi,
   napisy do filmików, teksty dodane w HD).
2. Uzupełniaj kolumnę **`polski`** (Notepad++, LibreOffice Calc; separator `;`, kodowanie UTF-8):
   - kody sterujące przepisuj jak w angielskim: `\l` nowa linia (bez spacji po nim), `\jc` wyśrodkowanie,
     `\f1:c\f0:` ikona przycisku, `\z…:`, `\c…:`, `$…$`;
   - `limit_bajtow` – jeśli wypełniony, tekst musi się zmieścić w tylu bajtach;
   - nie używaj `; < > { }`;
   - `DO ZROBIENIA` w tekście = builder go pominie (zostanie angielski).
3. Zbuduj (`zbuduj.cmd`) i sprawdź w grze.
4. Przed commitem uruchom **`py narzedzia\r3pl.py zapisz`** – dopiero to przenosi tłumaczenia do `tlumaczenie/tlumaczenie_wlasne.csv`.

## Słowniczek

Źródło: **PC** – oficjalne polskie tłumaczenie wersji PC, **nowe** – ustalone w tym projekcie (nazwy, których
w wersji PC nie było).

### Postacie i stworzenia

| Angielski (HD) | Polski | Źródło |
|---|---|---|
| Hoodlum / Hoodlums | Mroklum / Mroklumy | PC |
| Hoodlum Headquarters | Kwatera Mroklumów | PC |
| Hoodmonger Soldier | Żołnierz Mroklum | PC |
| Hoodmonger Officer | Oficer Mroklum | PC |
| Hoodmonger Private First Class | Elitarny szeregowiec | PC |
| Hoodstormer | Szturmak | PC |
| Hoodboom | Wybuchniak | PC |
| Stumbleboom | Bombiak | PC |
| Hoodoo | Abradak | PC |
| Muddibog | Bagniak | PC |
| Slapdash | Osiłek | PC |
| Grims | Posępniaki | PC |
| Grim Keeper | Posępny Powiernik | PC |
| Heckler | Drażniak | PC |
| Spinneroo | Świrus | PC |
| Slobberpillar | Śluzonica | PC |
| Podocrock | Sporołak | PC |
| Meadowscrew | Tawuła szerokolistna | PC |
| Ninja Crab | Krab Ninja | PC |
| Piranha | Pirania | PC |
| Rat | Szczur | PC |
| Tortoise | Żółw | PC |
| Teensies | Małaki | PC |
| Fairy / Fairy Council | Rusałka / Rada Rusałek | PC |
| Glute | Żarłak | PC |
| Knaaren | Knaarenowie (Knaarenów) | PC |
| Begoniax | Bégoniaksa | PC |
| André, Reflux, Razoff, Leptys, Gumsi, Murfy, Otto, Roméo, Globox, Xowar | bez zmian (odmiana: Refluxa, Razoffa, Leptysa, Gumsiego) | PC |
| Snowman | Bałwan | nowe |
| Master Kaag | Mistrz Kaag | nowe |
| Zombie Chicken | Kurczak Zombie | nowe |
| Matuvu | Makuku | nowe |
| Tribelle | Płochliwka | nowe |

### Przedmioty i obiekty

| Angielski (HD) | Polski | Źródło |
|---|---|---|
| Lums / red lums | Lumki / czerwone Lumki | PC |
| Plum | Śliwka | PC |
| Cage | Klatka | PC |
| Switch | Przełącznik | PC |
| Door | Drzwi | PC |
| Nettles | Pokrzywy | PC |
| Porkibank | Skarbonka | PC |
| Begoniax' Potion | Eliksir Begoniaksy | PC |
| Lavomatrix | Lawomatrix | nowe |
| Superpower Cans | Puszki Supermocy | nowe |
| Jewel | Klejnot | nowe |
| Medallion | Medalion | nowe |

### Krainy

| Angielski (HD) | Polski | Źródło |
|---|---|---|
| The Fairy Council | Rada Rusałek | PC |
| Clearleaf Forest | Las Czystoliść | PC |
| The Bog of Murk | Bagna Mroku | PC |
| The Land of the Livid Dead | Ziemia Żywych Umarlaków | PC |
| The Desert of the Knaaren | Pustynia Knaarenów | PC |
| The Longest Shortcut | Najdłuższy Skrót | PC |
| The Summit Beyond the Clouds | Szczyt za Chmurami | PC |
| Hoodlum Headquarters | Kwatera Mroklumów | PC |
| The Tower of the Leptys | Wieża Leptysa | PC |

### Sterowanie i tryby gry

| Angielski (HD) | Polski | Źródło |
|---|---|---|
| Look Mode | Tryb obserwacji | PC |
| Grimace | Grymas | PC |
| Roll | Fikołek | PC |
| left stick | lewa gałka (analogowa) | PC |
| right trigger | prawy spust | nowe |

## Licencja

| co | licencja |
|---|---|
| skrypty i narzędzia (`narzedzia/`, `zbuduj.cmd`, `tlumaczenie/poprawki_dopasowania.txt`, `notepadpp/`, `postep/`) | [GPL-3.0](LICENSE) |
| nowe tłumaczenia (`tlumaczenie/tlumaczenie_wlasne.csv`) | [CC BY 4.0](LICENSE-tlumaczenia.md) |

Licencje nie obejmują tekstów i plików pochodzących z gier (teksty z polskiej wersji PC i z wersji HD, czcionka
gry, pliki w `robocze/` i `wersje/`) – prawa do nich należą do ich właścicieli.

## Podziękowania

- **[MysteriousAeon](https://github.com/MysteriousAeon)** – [Rayman 3 HD Recompiled](https://github.com/MysteriousAeon/rayman3-hd-recompiled) i system modów,
- **[PINHATT](https://github.com/crispinhatt)** – [tłumaczenie PT-BR](https://github.com/crispinhatt/Rayman3HD-Traducao-PTBR), które pokazało drogę,
- [Ubisoft](https://www.ubisoft.com) – Rayman 3,
- Licomp Empik Multimedia (LEM) – polski wydawca wersji PC z 2003 roku, z której pochodzi oficjalne polskie tłumaczenie.

Rayman jest znakiem towarowym Ubisoft Entertainment. Projekt nie jest związany z Ubisoftem.
