# Jak pracować z projektem

Wszystko robisz w folderze repozytorium (u autora: `C:\Games\prok\Rayman3HD-pl`).
Komendy wpisuj w PowerShell otwartym w tym folderze.

```
Rayman3HD-pl/
  zbuduj.cmd      jedyne, co uruchamiasz dwuklikiem
  wersja.txt      numer wersji moda
  narzedzia/      skrypty Pythona (r3pl.py - jedno polecenie do wszystkiego)
  tlumaczenie/    Twoja praca (trafia do repozytorium)
  robocze/        arkusze generowane z plików gry
  wynik/          zbudowany mod
  dubbing/        instrukcja i skrypty uruchamiające do paczki z builderem dubbingu
  postep/         paski postępu do README
  notepadpp/      kolorowanie składni
```

## Pliki: które edytujesz, a których nie

| plik | edytujesz? | co to jest |
|---|---|---|
| `robocze/do_przetlumaczenia.csv` | **tak** – kolumna `polski` | teksty bez odpowiednika w wersji PC: dialogi, napisy do filmików, teksty dodane w HD |
| `robocze/tlumaczenia_z_PC.csv` | tak, rzadko – kolumna `polski` | teksty z polskiej wersji PC; tu poprawiasz np. „klawisz skoku” na ikonę przycisku |
| `tlumaczenie/poprawki_dopasowania.txt` | rzadko | ręczne poprawki, gdy tekst z PC trafił do złego miejsca w HD |
| `wersja.txt` | przy nowej wersji | numer wersji moda, np. `0.3.0` |
| `README.md` | gdy chcesz zmienić opis | strona główna repozytorium (sekcje „Postęp” i odznakę zmienia skrypt – ich nie ruszaj) |
| `robocze/tlumaczenie_pl.csv`, `robocze/podglad_dopasowania.txt` | **nie** | wynik dopasowania (`r3pl.py zbuduj`) – nadpisywane przy każdym budowaniu |
| `tlumaczenie/tlumaczenie_wlasne.csv` | **nie** | wynik `r3pl.py zapisz` – to, co trafia do repozytorium |
| `postep/*.svg` | **nie** | paski postępu – wynik `r3pl.py zapisz` |
| `wynik/mod_pl/`, `wynik/rayman3-pl-<wersja>.zip` | **nie** | wynik budowania |
| `sciezki.cmd` | nie (chyba że zmieniasz ścieżki) | zapamiętane ścieżki do gry; usuń go, by `zbuduj.cmd` zapytał od nowa |

## Typowy cykl pracy

1. **Tłumacz** – `py narzedzia\r3pl.py edytor` (edytor w przeglądarce z odsłuchem dialogów) albo
   `robocze/do_przetlumaczenia.csv` w Notepad++ / LibreOffice (patrz niżej) – uzupełniasz kolumnę `polski`.
2. **Zbuduj** – dwuklik na `zbuduj.cmd`. Po kilku sekundach powstaje `wynik/rayman3-pl-<wersja>.zip`.
   Przeczytaj komunikaty na końcu (patrz „Komunikaty buildera”).
3. **Przetestuj** – Rayman Settings → Mods → Install .zip → `wynik/rayman3-pl-<wersja>.zip` (zastępuje poprzednią wersję),
   Game language = English, uruchom grę przez launcher albo `Play.cmd`.
4. **Zapisz do repozytorium** – `py narzedzia\r3pl.py zapisz` (przenosi tłumaczenia do `tlumaczenie/tlumaczenie_wlasne.csv`
   i odświeża postęp w README).
5. **Wyślij na GitHuba**:
   ```
   git pull --rebase
   git add -A
   git status
   git commit -m "Tłumaczenia: krótki opis"
   git push
   ```
   `git pull --rebase` na początku pobiera zmiany zrobione w przeglądarce (np. edycje README na GitHubie).
   W `git status` nie powinno być nic z `wynik/` – pilnuje tego `.gitignore`.

Kroki 2–3 powtarzasz tak często, jak chcesz; kroki 4–5 – gdy chcesz zapisać postęp na GitHubie.

## Polecenia

Wszystko robi jedno polecenie `py narzedzia\r3pl.py <polecenie>` (bez polecenia wypisuje pomoc):

| polecenie | kiedy | co robi |
|---|---|---|
| `zbuduj` (albo dwuklik `zbuduj.cmd`) | po każdej zmianie tłumaczeń, którą chcesz przetestować; po pobraniu repozytorium | dopasowanie tekstów PC → HD, arkusze robocze (**zachowuje wszystko, co wpisałeś**) i budowa moda |
| `edytor` | gdy tłumaczysz | edytor w przeglądarce: pole na polski tekst pod angielskim, licznik znaków i ostrzeżenia, zapis od razu do `robocze/do_przetlumaczenia.csv`; po lewej odsłuch nagrań PL i EN. Za pierwszym razem sam wyciąga nagrania do `prywatne/dialogi_pl/` (polskie: vgmstream w `prywatne/vgmstream/`; angielskie: FFmpeg w `prywatne/ffmpeg/` albo w PATH); `--od-nowa` wyciąga je jeszcze raz. Nie edytuj w tym czasie arkusza w Notepad++. Zamykasz Ctrl+C |
| `zapisz` | przed każdym commitem | zapisuje tłumaczenia do `tlumaczenie/tlumaczenie_wlasne.csv`, wypisuje procenty i odświeża postęp w README |
| `dopasuj` | rzadko – po zmianie `poprawki_dopasowania.txt`, żeby obejrzeć `robocze/podglad_dopasowania.txt` | samo dopasowanie PC → HD |
| `wydanie` | przy nowej wersji | oba pliki na release w `wynik/wydanie/`: same napisy i napisy z builderem dubbingu |
| `mod` | rzadko – gdy zmieniłeś tylko tłumaczenia i chcesz szybciej | samo budowanie moda (`--port "folder portu"`) |

Skrypty same znajdują pliki projektu, więc możesz je uruchamiać z dowolnego folderu. Jeśli `py` nie działa, użyj `python`.

## Edycja arkuszy CSV

Arkusze mają kodowanie **UTF-8 z BOM**, separator **`;`**, każde pole w cudzysłowach.

**Notepad++ (zalecane)**
- jednorazowo: Język → Zdefiniuj własny język → Importuj → `notepadpp/Rayman3_PL_CSV.xml` (i
  `Rayman3_PL_poprawki.xml`), restart; potem Język → „Rayman3 PL CSV” – kody `\l`, `\jc`, ikony przycisków
  są pokolorowane;
- piszesz tylko między cudzysłowami w kolumnie `polski`; cudzysłów w tekście wpisuj podwójnie: `""`;
- kodowanie zostaw **UTF-8-BOM** (menu Kodowanie);
- jeśli plik zmienił się na dysku (np. po `zbuduj.cmd`), przy pytaniu o ponowne wczytanie kliknij **Tak** –
  inaczej zapis nadpisze nowszą wersję.

**LibreOffice Calc**
- przy otwieraniu: Zestaw znaków **UTF-8**, separator tylko **średnik**, ogranicznik tekstu `"`,
  zaznacz wszystkie kolumny i ustaw typ **Tekst** (żeby nic nie zamieniło się w liczby ani daty);
- zapis: Plik → Zapisz jako → Tekst CSV, **zachowaj format**, te same ustawienia, cytuj wszystkie pola.

**Excela lepiej nie używać** – potrafi zmienić kodowanie, separator i zamienić długie liczby (`hash`) na
notację naukową.

## Zasady pisania tłumaczeń

- polskie litery wpisuj normalnie, także **Ą** (od wersji 1.1.0 moda jest w czcionce);
- nie używaj `; < > { }`; cudzysłowy „ ” i myślniki – są zamieniane automatycznie;
- kody sterujące przepisuj jak w angielskim:
  - `\l` – nowa linia (**bez spacji po nim**), łam mniej więcej tam, gdzie angielski,
  - `\jc` – wyśrodkowanie (np. tytuły w galerii: `\jcMistrz Kaag`),
  - `\f1:c\f0:` – ikona przycisku pada (litera w środku = który przycisk, zostaw jak w oryginale),
  - `\z…:`, `\c…:`, `\hm30:`, `$…$` – przepisz bez zmian;
- `limit_bajtow` – jeśli wypełniony, tekst musi się zmieścić w tylu bajtach (znak = 1 bajt, `\l` = 2);
- `DO ZROBIENIA` w tekście – builder pominie ten wiersz (w grze zostanie angielski);
- puste pole – zostaje angielski;
- `[CISZA]` (cała komórka, tylko napisy do filmików) – napis znika z ekranu; dla kwestii, których w dubbingu nikt nie mówi;
- nazwy własne – według słowniczka w README.

## Komunikaty buildera

| komunikat | co znaczy | co zrobić |
|---|---|---|
| `R3HD_MODKIT PACK OK`, `Gotowe` | mod zbudowany | zainstaluj `wynik/rayman3-pl-<wersja>.zip` |
| `ZA DŁUGI` | tekst nie mieści się w `limit_bajtow` – zostaje angielski | skróć tekst |
| `znaki spoza czcionki (zamienione na ?)` | znak, którego czcionka nie ma | zamień go na inny |
| `"DO ZROBIENIA" - zostają po angielsku` | lista niedokończonych wierszy | informacja |
| `pominięty slot … A0 'Antibug'` | tekst deweloperski, którego port nie pozwala zmienić | nic – ignoruj |
| `TEXT_TOO_LONG … shorten this mod's texts by at least N bytes` | wszystkie teksty razem są za długie | skróć łącznie o N bajtów najdłuższe tłumaczenia |

## Nowa wersja moda

1. Zmień numer w `wersja.txt` (np. `0.3.0`), zbuduj, przetestuj, zapisz i wyślij (cykl wyżej).
2. Zrób oba pliki na release: `py narzedzia\r3pl.py wydanie`. Powstaną w `wynik/wydanie/`: same napisy i paczka z
   builderem dubbingu. Nie ma w nich głosów ani filmów z gry.
3. Oznacz wersję tagiem:
   ```
   git tag -a v0.3.0 -m "Wersja 0.3.0"
   git push origin v0.3.0
   ```

## Gdy coś pójdzie nie tak

- **`PORTABLE_DAMAGED: Unlisted program files`** przy starcie gry – ktoś uruchomił `bin\r3hd.exe` bezpośrednio
  i zostały logi w `bin\logs`; uruchamiaj grę tylko przez launcher albo `Play.cmd`.
- **`git push` → `rejected (fetch first)`** – na GitHubie są zmiany, których nie masz: `git pull --rebase`,
  potem `git push`.
- **Złe ścieżki w `zbuduj.cmd`** – usuń `sciezki.cmd` i uruchom ponownie.
- **Zniknęło tłumaczenie** – ostatnia zapisana wersja jest w `tlumaczenie/tlumaczenie_wlasne.csv` (i w historii Gita);
  `r3pl.py zbuduj` wczytuje ją przy odtwarzaniu arkuszy.
