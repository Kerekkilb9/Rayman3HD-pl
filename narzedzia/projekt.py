"""
projekt.py - wspólne ścieżki projektu. Liczone od położenia tego pliku, więc skrypty działają
niezależnie od tego, z jakiego folderu je uruchomisz.

    Rayman3HD-pl/
      narzedzia/     skrypty (ten plik)
      tlumaczenie/   Twoja praca: tlumaczenie_wlasne.csv, poprawki_dopasowania.txt
      robocze/       arkusze generowane z plików gry (do_przetlumaczenia.csv, tlumaczenia_z_PC.csv, ...)
      wynik/         zbudowany mod (mod_pl/, rayman3-pl.zip)
      postep/        paski postępu (SVG) do README
"""
import os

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
ZIP = _w('wynik', 'rayman3-pl.zip')

README = _w('README.md')
WERSJA = _w('wersja.txt')


def wzgledna(p):
    """Ścieżka do wyświetlenia w komunikatach (względem katalogu projektu)."""
    try:
        return os.path.relpath(p, KATALOG)
    except ValueError:
        return p
