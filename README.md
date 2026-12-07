# Rayman 3 HD PL – prywatne repozytorium robocze

**Tylko lokalnie. Nie publikować, nie dodawać remote.** Zawiera dane pochodzące z gier
(teksty Ubisoftu z wersji PC i HD, atlas czcionki), których nie wolno udostępniać.

Publiczna część projektu (skrypty, własne tłumaczenia): `..\Rayman3HD-pl` → GitHub.

## Zawartość

| folder | co to jest |
|---|---|
| `robocze/` | zrzuty arkuszy roboczych (`do_przetlumaczenia.csv`, `tlumaczenia_z_PC.csv`, `tlumaczenie_pl.csv`), podgląd dopasowania, folder `mod_pl` |
| `wersje/` | zbudowane mody, po jednym na wersję (`rayman3-pl-0.2.1.zip`…) |
| `czcionka/` | oryginalny atlas czcionki gry (`typoray3.png`) i nagłówek `fix.lvl` z rekordami czcionki |

## Zapisywanie stanu prac

Po pracy w `..\Rayman3HD-pl` (tłumaczenie, `zbuduj.cmd`) uruchom **`synchronizuj.cmd`**: kopiuje aktualne
arkusze, `mod_pl` i zbudowany `.zip` (jako `wersje\rayman3-pl-<wersja>.zip`) i robi commit.

Przywracanie starszego arkusza: `git log -- robocze/do_przetlumaczenia.csv`, potem
`git show <commit>:robocze/do_przetlumaczenia.csv > stary.csv` i skopiuj potrzebne wiersze.
