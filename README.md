# Rayman 3 HD Recompiled – polska wersja

Nieoficjalne spolszczenie do [Rayman 3 HD Recompiled](https://github.com/MysteriousAeon/rayman3-hd-recompiled)
w formie moda (Settings → Mods). Łączy oficjalne polskie tłumaczenie z wersji PC (2003) z nowymi tłumaczeniami
tekstów, które pojawiły się dopiero w wersji HD, i dodaje polskie litery do czcionki gry.

*Unofficial Polish translation mod for Rayman 3 HD Recompiled. The mod is built locally from your own game files
(the official Polish PC release and the Xbox 360 package); this repository contains only tools and original
translations, no game data.*

## Co jest przetłumaczone

- menu, opcje, ekrany zapisu, menu pauzy, nazwy krain, galeria stworów, podręcznik Murfy'ego, podpowiedzi
  – z polskiej wersji PC,
- teksty dodane w HD (porady, tryb zdjęć, nowe stwory, menu Xboxa) – nowe tłumaczenia,
- polskie litery ą ć ę ł ń ś ź ż Ć Ę Ł Ń Ś Ź Ż w czcionce gry.

W trakcie prac: napisy do dialogów w grze, napisy do filmików. Polskiego dźwięku na razie nie ma
(port nie pozwala modom podmieniać dźwięku ani filmów).

## Wymagania

1. **Rayman 3 HD Recompiled** 1.5.0 (portable albo przez Recomp Launcher), z zaimportowanym pakietem gry.
2. **Polska wersja Rayman 3 PC** (oficjalne wydanie z polskimi tekstami) – folder z `Gamedatabin`.
3. **Python 3** (np. `winget install Python.Python.3.12`). Nie są potrzebne żadne dodatkowe biblioteki.

## Budowanie i instalacja

1. Pobierz repozytorium (Code → Download ZIP) i rozpakuj.
2. Uruchom **`zbuduj.cmd`** i podaj:
   - folder Rayman 3 HD Recompiled (ten, w którym są `app` i `data`),
   - folder polskiej wersji Rayman 3 PC.

   Ścieżki zostaną zapamiętane w `sciezki.cmd`.
3. Powstanie **`rayman3-pl.zip`**. W grze: **Rayman Settings → Mods → Install .zip**.
4. Ustaw **Game language = English** – mod podmienia angielskie teksty.

Grę uruchamiaj przez launcher albo `Play.cmd`, nigdy przez `bin\r3hd.exe`.

**Nie udostępniaj zbudowanego `rayman3-pl.zip`** – zawiera teksty z polskiej wersji PC i czcionkę wyciągniętą
z Twoich plików gry. Każdy buduje moda u siebie.

## Jak to działa

| plik | co robi |
|---|---|
| `dopasuj_pl.py` | dopasowuje polskie teksty z `fix.lvl` wersji PC do slotów angielskich w HD (wyrównanie sekwencji + `poprawki_dopasowania.txt`) |
| `przygotuj_do_tlumaczenia.py` | tworzy arkusze robocze `do_przetlumaczenia.csv` i `tlumaczenia_z_PC.csv` |
| `zbuduj_mod_pl.py` | składa polskie litery w atlasie czcionki, tworzy `mod.json` i pakuje moda narzędziem portu (`r3hd_modkit pack`), które sprawdza wszystko względem plików gry |
| `zapisz_tlumaczenia.py` | zapisuje Twoje tłumaczenia do `tlumaczenie_wlasne.csv` (plik repozytorium) |
| `tlumaczenie_wlasne.csv` | nowe tłumaczenia (klucz, polski tekst, hash slotu) – bez tekstów angielskich i z PC |
| `poprawki_dopasowania.txt` | ręczne poprawki dopasowania PC → HD |
| `notepadpp/` | kolorowanie składni arkuszy dla Notepad++ (Język → Zdefiniuj własny język → Importuj) |

Polskie litery: port pozwala dodać do czcionki tylko 9 znaków, więc polskie litery są rysowane w komórkach
nieużywanych znaków Latin-1 (np. ą w ÿ, ł w î), złożone z elementów tej samej czcionki gry.

## Tłumaczenie

1. Uruchom `zbuduj.cmd` – powstanie `do_przetlumaczenia.csv`.
2. Uzupełniaj kolumnę **`polski`** (Notepad++, LibreOffice Calc; separator `;`, kodowanie UTF-8).
   - kody sterujące przepisuj jak w angielskim: `\l` nowa linia (bez spacji po nim), `\jc` wyśrodkowanie,
     `\f1:c\f0:` ikona przycisku, `\z…:`, `\c…:`, `$…$`;
   - `limit_bajtow` – jeśli wypełniony, tekst musi się zmieścić w tylu bajtach;
   - nie używaj `; < > { }`, litery Ą czcionka nie ma (zamienia się w A);
   - `DO ZROBIENIA` w tekście = builder go pominie (zostanie angielski).
3. Zbuduj (`zbuduj.cmd`) i sprawdź w grze.
4. Przed commitem uruchom **`py zapisz_tlumaczenia.py`** – dopiero to przenosi tłumaczenia do repozytorium.

Słowniczek nazw z polskiej wersji PC: Hoodlum = Mroklum, Lums = Lumki, Teensies = Małaki, Fairy = Rusałka,
Glute = Żarłak, Plum = Śliwka, Cage = Klatka, Begoniax = Bégoniaksa, Knaaren = Knaarenowie, Grim Keeper =
Posępny Powiernik, Clearleaf Forest = Las Czystoliść, The Bog of Murk = Bagna Mroku.

## Podziękowania

- **MysteriousAeon** – Rayman 3 HD Recompiled i system modów,
- **PINHATT** – tłumaczenie PT-BR, które pokazało drogę,
- Ubisoft – Rayman 3 i oryginalne polskie tłumaczenie wersji PC (nie jest częścią tego repozytorium).

Rayman jest znakiem towarowym Ubisoft Entertainment. Projekt nie jest związany z Ubisoftem.
