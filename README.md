# Rayman 3 HD Recompiled – polska wersja

<!-- ODZNAKA -->
![Tłumaczenie 66.6%](postep/odznaka.svg)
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

Procent liczony od liczby znaków angielskiego oryginału (dłuższe teksty ważą więcej). Aktualizowane przez `narzedzia/zapisz_tlumaczenia.py`.

| Kategoria | Postęp | Teksty |
|---|---|---|
| Teksty z polskiej wersji PC | ![100.0%](postep/pc.svg) | 289&nbsp;/&nbsp;289 |
| Teksty dodane w HD | ![100.0%](postep/hd.svg) | 136&nbsp;/&nbsp;136 |
| Dialogi w grze | ![54.6%](postep/dialogi.svg) | 323&nbsp;/&nbsp;670 |
| Napisy do filmików | ![0.0%](postep/filmy.svg) | 0&nbsp;/&nbsp;69 |
| **Razem** | ![66.6%](postep/razem.svg) | **748&nbsp;/&nbsp;1164** |
<!-- /POSTEP -->

Mod nie jest gotowy ale na etapie pełnej grywalności.

## Co jest przetłumaczone

- menu, opcje, ekrany zapisu, menu pauzy, nazwy krain, galeria stworów, podręcznik Murfy'ego, podpowiedzi
  – z polskiej wersji PC,
- teksty dodane w HD (porady, tryb zdjęć, nowe stwory, menu Xboxa) – nowe tłumaczenia,
- polskie litery ą ć ę ł ń ś ź ż Ć Ę Ł Ń Ś Ź Ż w czcionce gry.

W trakcie prac: napisy do dialogów w grze, napisy do filmików. Polskiego dźwięku na razie nie ma
(port nie pozwala modom podmieniać dźwięku ani filmów).

## Wymagania

 **Rayman 3 HD Recompiled** 1.5.0 lub nowszy (portable albo przez Recomp Launcher), z zaimportowanym pakietem gry.

Grę uruchamiaj przez launcher albo `Play.cmd`, nigdy przez `bin\r3hd.exe`.

Polskie litery: port pozwala dodać do czcionki tylko 9 znaków, więc polskie litery są rysowane w komórkach
nieużywanych znaków Latin-1 (np. ą w ÿ, ł w î), złożone z elementów tej samej czcionki gry.

## Znane problemy

- **Ikony przycisków są zawsze z Xboxa**, nawet przy ustawieniu PlayStation w Settings. Port dorysowuje
  ikony PS do atlasu czcionki gry, a mod podmienia cały ten atlas (inaczej nie da się dodać polskich liter).
  Gdy mod zmienia atlas, port zostawia wersję moda i ikony PS nie są dodawane. Do rozwiązania po stronie portu.
- **Brak wielkiej litery Ą** – w czcionce nie ma na nią wolnej komórki, w grze wyświetla się jako A.

## Budowanie moda ze źródeł

Do zbudowania moda potrzebujesz:

1. **Rayman 3 HD Recompiled** 1.5.0 lub nowszy z zaimportowanym pakietem gry,
2. **polskiej wersji Rayman 3 PC** (oficjalne wydanie z polskimi tekstami) – folder z `Gamedatabin`,
3. **Pythona 3** (np. `winget install Python.Python.3.12`) – bez dodatkowych bibliotek.

Uruchom **`zbuduj.cmd`** i podaj folder Rayman 3 HD Recompiled (ten z `app` i `data`) oraz folder polskiej
wersji PC (ścieżki zostaną zapamiętane w `sciezki.cmd`). Powstanie **`wynik/rayman3-pl.zip`** – w grze:
**Rayman Settings → Mods → Install .zip**, a potem **Game language = English** (mod podmienia angielskie teksty).

## Jak to działa

| plik | co robi |
|---|---|
| `zbuduj.cmd` | uruchamia po kolei trzy pierwsze skrypty z `narzedzia/` |
| `narzedzia/dopasuj_pl.py` | dopasowuje polskie teksty z `fix.lvl` wersji PC do slotów angielskich w HD (wyrównanie sekwencji + `tlumaczenie/poprawki_dopasowania.txt`) |
| `narzedzia/przygotuj_do_tlumaczenia.py` | tworzy arkusze robocze `robocze/do_przetlumaczenia.csv` i `robocze/tlumaczenia_z_PC.csv` |
| `narzedzia/zbuduj_mod_pl.py` | składa polskie litery w atlasie czcionki, tworzy `mod.json` i pakuje moda narzędziem portu (`r3hd_modkit pack`), które sprawdza wszystko względem plików gry; wynik trafia do `wynik/` |
| `narzedzia/zapisz_tlumaczenia.py` | zapisuje nowe tłumaczenia do `tlumaczenie/tlumaczenie_wlasne.csv` i aktualizuje sekcję „Postęp” |
| `narzedzia/postep.py` | liczy procent przetłumaczonych tekstów (od znaków i od liczby tekstów) i wpisuje go do README |
| `narzedzia/edytor.py` | edytor tłumaczeń w przeglądarce (lokalnie, z odsłuchem dialogów) |
| `narzedzia/wyciagnij_dialogi.py` | wyciąga polskie nagrania dialogów z wersji PC do odsłuchu (tylko lokalnie, `prywatne/`) |
| `narzedzia/projekt.py` | wspólne ścieżki do plików projektu |
| `tlumaczenie/tlumaczenie_wlasne.csv` | nowe tłumaczenia tekstów z HD (klucz, polski tekst, hash slotu) |
| `tlumaczenie/poprawki_dopasowania.txt` | ręczne poprawki dopasowania PC → HD |
| `robocze/` | arkusze generowane z plików gry (do tłumaczenia i podglądy) |
| `wynik/` | zbudowany mod (`mod_pl/`, `rayman3-pl.zip`), nie trafia do repozytorium |
| `notepadpp/` | kolorowanie składni arkuszy dla Notepad++ (Język → Zdefiniuj własny język → Importuj) |

## Tłumaczenie

Szczegółowa instrukcja: **[JAK_PRACOWAC.md](JAK_PRACOWAC.md)** – które pliki edytować, kiedy uruchamiać który skrypt, edycja CSV, komunikaty buildera.

1. Uruchom `zbuduj.cmd` – powstanie `robocze/do_przetlumaczenia.csv` (teksty bez odpowiednika w wersji PC: dialogi,
   napisy do filmików, teksty dodane w HD).
2. Uzupełniaj kolumnę **`polski`** (Notepad++, LibreOffice Calc; separator `;`, kodowanie UTF-8):
   - kody sterujące przepisuj jak w angielskim: `\l` nowa linia (bez spacji po nim), `\jc` wyśrodkowanie,
     `\f1:c\f0:` ikona przycisku, `\z…:`, `\c…:`, `$…$`;
   - `limit_bajtow` – jeśli wypełniony, tekst musi się zmieścić w tylu bajtach;
   - nie używaj `; < > { }`; litery Ą czcionka nie ma (zamienia się w A);
   - `DO ZROBIENIA` w tekście = builder go pominie (zostanie angielski).
3. Zbuduj (`zbuduj.cmd`) i sprawdź w grze.
4. Przed commitem uruchom **`py narzedzia\zapisz_tlumaczenia.py`** – dopiero to przenosi tłumaczenia do `tlumaczenie/tlumaczenie_wlasne.csv`.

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
- [Ubisoft](https://www.ubisoft.com) – Rayman 3 i oryginalne polskie tłumaczenie wersji PC.

Rayman jest znakiem towarowym Ubisoft Entertainment. Projekt nie jest związany z Ubisoftem.
