#!/usr/bin/env python3
"""
r3pl.py - jedno polecenie do wszystkiego w projekcie polskiego tłumaczenia Rayman 3 HD Recompiled.

    py narzedzia\\r3pl.py zbuduj     dopasowanie tekstów z wersji PC, arkusze robocze i budowa moda
                                    (to samo robi dwuklik na zbuduj.cmd)
    py narzedzia\\r3pl.py edytor     edytor tłumaczeń w przeglądarce z odsłuchem dialogów
                                    (nagrania wyciąga sam przy pierwszym uruchomieniu; --od-nowa: jeszcze raz)
    py narzedzia\\r3pl.py zapisz     zapis Twoich tłumaczeń do repozytorium i postęp w README - przed commitem

Pojedyncze kroki (rzadko potrzebne):
    py narzedzia\\r3pl.py dopasuj    samo dopasowanie PC -> HD (np. po zmianie tlumaczenie/poprawki_dopasowania.txt)
    py narzedzia\\r3pl.py arkusze    same arkusze robocze
    py narzedzia\\r3pl.py mod        samo budowanie moda

Ścieżki do gier są brane z sciezki.cmd (zapisuje je zbuduj.cmd) albo z opcji --port / --pc.
Pomoc do polecenia:  py narzedzia\\r3pl.py <polecenie> --help

Układ projektu (ścieżki poniżej liczone od położenia tego pliku, więc folder uruchomienia nie ma znaczenia):
    narzedzia/     skrypty: r3pl.py, teksty.py, mod.py, edytor.py
    tlumaczenie/   Twoja praca: tlumaczenie_wlasne.csv, poprawki_dopasowania.txt
    robocze/       arkusze generowane z plików gry (do_przetlumaczenia.csv, tlumaczenia_z_PC.csv, ...)
    wynik/         zbudowany mod (mod_pl/, rayman3-pl-<wersja>.zip)
    postep/        paski postępu (SVG) do README
    prywatne/      nagrania dialogów i narzędzia (vgmstream, FFmpeg) - nie trafia do repozytorium
"""
import os
import re
import sys

sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

KATALOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _w(*czesci):
    return os.path.join(KATALOG, *czesci)


TLUMACZENIE = _w('tlumaczenie')
ROBOCZE = _w('robocze')
WYNIK = _w('wynik')
POSTEP = _w('postep')

WLASNE = _w('tlumaczenie', 'tlumaczenie_wlasne.csv')
POPRAWKI = _w('tlumaczenie', 'poprawki_dopasowania.txt')

AUTO = _w('robocze', 'tlumaczenie_pl.csv')
RAPORT = _w('robocze', 'podglad_dopasowania.txt')
BRAKUJACE = _w('robocze', 'do_przetlumaczenia.csv')
Z_PC = _w('robocze', 'tlumaczenia_z_PC.csv')
PODGLAD_LITER = _w('robocze', 'podglad_liter.png')

MOD = _w('wynik', 'mod_pl')
ZIP = _w('wynik', 'rayman3-pl-{wersja}.zip')   # {wersja} = zawartość wersja.txt

README = _w('README.md')
WERSJA = _w('wersja.txt')


def wzgledna(p):
    """Ścieżka do wyświetlenia w komunikatach (względem katalogu projektu)."""
    try:
        return os.path.relpath(p, KATALOG)
    except ValueError:
        return p


def sciezka(zmienna):
    """Ścieżka PORT albo PC zapamiętana przez zbuduj.cmd w sciezki.cmd (albo None)."""
    p = _w('sciezki.cmd')
    if os.path.exists(p):
        m = re.search(r'set "' + zmienna + r'=(.*)"', open(p, encoding='utf-8', errors='replace').read())
        if m:
            return m.group(1).strip()
    return None


def zbuduj(argv):
    import argparse
    import mod
    import teksty
    ap = argparse.ArgumentParser(prog='r3pl.py zbuduj', description='Dopasowanie tekstów, arkusze robocze i mod.')
    ap.add_argument('--port', default=sciezka('PORT'), help='folder Rayman 3 HD Recompiled (z app\\, data\\)')
    ap.add_argument('--pc', default=sciezka('PC'), help='folder polskiej wersji Rayman 3 PC')
    a = ap.parse_args(argv)
    if not a.port or not a.pc:
        sys.exit('Podaj --port i --pc albo uruchom zbuduj.cmd, który o nie zapyta i je zapamięta.')
    print('\n[1/3] Dopasowanie tekstów z polskiej wersji PC do Rayman 3 HD...')
    teksty.dopasuj_main(['--pc', a.pc, '--hd', os.path.join(a.port, 'data', 'content')])
    print('\n[2/3] Arkusze do tłumaczenia (robocze/do_przetlumaczenia.csv, robocze/tlumaczenia_z_PC.csv)...')
    teksty.przygotuj_main(['--port', a.port])
    print('\n[3/3] Budowanie moda...')
    mod.mod_main(['--port', a.port])


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ('-h', '--help', 'pomoc'):
        print(__doc__)
        return
    polecenie, reszta = argv[0], argv[1:]
    if polecenie == 'zbuduj':
        zbuduj(reszta)
    elif polecenie == 'edytor':
        import edytor
        edytor.edytor_main(reszta)
    elif polecenie in ('zapisz', 'dopasuj', 'arkusze'):
        import teksty
        {'zapisz': teksty.zapisz_main, 'dopasuj': teksty.dopasuj_main,
         'arkusze': teksty.przygotuj_main}[polecenie](reszta)
    elif polecenie == 'mod':
        import mod
        mod.mod_main(reszta)
    else:
        sys.exit(f'Nieznane polecenie: {polecenie}\n\n{__doc__}')


if __name__ == '__main__':
    main()
