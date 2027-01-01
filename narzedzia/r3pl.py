#!/usr/bin/env python3
"""
r3pl.py - jedno polecenie do wszystkiego w projekcie polskiego tłumaczenia Rayman 3 HD Recompiled.

    py narzedzia\\r3pl.py zbuduj     dopasowanie tekstów z wersji PC, arkusze robocze i budowa moda
                                    (to samo robi dwuklik na zbuduj.cmd)
    py narzedzia\\r3pl.py edytor     edytor tłumaczeń w przeglądarce z odsłuchem dialogów
                                    (nagrania wyciąga sam przy pierwszym uruchomieniu; --od-nowa: jeszcze raz)
    py narzedzia\\r3pl.py zapisz     zapis Twoich tłumaczeń do repozytorium i postęp w README - przed commitem

    py narzedzia\\r3pl.py wydanie    obie wersje na release w folderze wynik/wydanie: same napisy i napisy z builderem dubbingu

Pojedyncze kroki (rzadko potrzebne):
    py narzedzia\\r3pl.py dopasuj    samo dopasowanie PC -> HD (np. po zmianie tlumaczenie/poprawki_dopasowania.txt)
    py narzedzia\\r3pl.py arkusze    same arkusze robocze
    py narzedzia\\r3pl.py mod        samo budowanie moda

Ścieżki do gier są brane z sciezki.cmd (zapisuje je zbuduj.cmd) albo z opcji --port / --pc.
Pomoc do polecenia:  py narzedzia\\r3pl.py <polecenie> --help

Układ projektu (ścieżki poniżej liczone od położenia tego pliku, więc folder uruchomienia nie ma znaczenia):
    narzedzia/     skrypty: r3pl.py, teksty.py, mod.py, edytor.py; dubbing: okno.py, dubbing.py, dialogi.py, filmy.py
    dubbing/       pliki paczki z builderem dubbingu (instrukcja i skrypty uruchamiające)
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


# Pliki paczki z builderem dubbingu: (w projekcie, w paczce)
BUILDER = [(('dubbing', n), n) for n in ('Zbuduj-dubbing.sh', 'CZYTAJ.txt')] + [
    (('narzedzia', n), f'narzedzia/{n}')
    for n in ('start.ps1', 'uruchom.cmd', 'ikona.png', 'okno.py', 'dubbing.py', 'dialogi.py', 'filmy.py', 'ubi_adpcm.py', 'bink_audio.py')] + [(('LICENSE',), 'LICENSE')]


def zbuduj_exe(wersja, cel):
    """Zbuduj-dubbing.exe z dubbing/Zbuduj-dubbing.cs: ma ikonę i otwiera okno buildera. Kompilator C# jest w Windowsie."""
    import glob
    import shutil
    import subprocess
    import tempfile
    csc = sorted(glob.glob(os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Microsoft.NET', 'Framework*', 'v4*', 'csc.exe')))
    kompilator = csc[-1] if csc else shutil.which('mcs')    # mcs: kompilator z Mono, gdy wydanie powstaje na Linuksie
    if not kompilator:
        sys.exit('Nie ma kompilatora C# (csc.exe z .NET Framework 4, na Linuksie mcs z Mono).')
    with open(_w('dubbing', 'Zbuduj-dubbing.cs'), encoding='utf-8-sig') as f:
        kod = f.read().replace('WERSJA', wersja)
    with tempfile.TemporaryDirectory() as praca:
        cs = os.path.join(praca, 'Zbuduj-dubbing.cs')
        with open(cs, 'w', encoding='utf-8-sig') as f:
            f.write(kod)
        r = subprocess.run([kompilator, '-nologo', '-target:winexe', '-optimize+', '-out:' + cel, '-win32icon:' + _w('dubbing', 'ikona.ico'),
                            '-r:System.Windows.Forms.dll', cs], capture_output=True, text=True, errors='replace')
    if r.returncode:
        sys.exit(f'Nie udało się zbudować Zbuduj-dubbing.exe:\n{r.stdout}{r.stderr}')


def wydanie():
    """Dwa pliki na release: mod z napisami i ten sam mod z builderem dubbingu. Bez głosów i filmów z gry."""
    import shutil
    import zipfile
    wersja = open(WERSJA, encoding='utf-8').read().strip()
    mod = ZIP.replace('{wersja}', wersja)
    if not os.path.exists(mod):
        sys.exit(f'Nie ma {wzgledna(mod)}. Uruchom najpierw zbuduj.cmd.')
    zmienione = [p for p in (WERSJA, BRAKUJACE, Z_PC, POPRAWKI) if os.path.exists(p) and os.path.getmtime(p) > os.path.getmtime(mod)]
    if zmienione:
        sys.exit(f'{wzgledna(mod)} jest starszy niż {", ".join(map(wzgledna, zmienione))}. Uruchom najpierw zbuduj.cmd.')
    folder = os.path.join(WYNIK, 'wydanie')
    os.makedirs(folder, exist_ok=True)
    shutil.copyfile(mod, os.path.join(folder, os.path.basename(mod)))
    exe = _w('wynik', 'Zbuduj-dubbing.exe')
    zbuduj_exe(wersja, exe)
    paczka = os.path.join(folder, f'rayman3-pl-dubbing-builder-{wersja}.zip')
    with zipfile.ZipFile(paczka, 'w', zipfile.ZIP_DEFLATED) as z:
        for zrodlo, nazwa in [((exe,), 'Zbuduj-dubbing.exe')] + BUILDER + [((mod,), os.path.basename(mod))]:
            with open(_w(*zrodlo), 'rb') as f:   # _w z pełną ścieżką daje tę ścieżkę
                dane = f.read()
            if nazwa.endswith('.sh'):
                dane = dane.replace(b'\r\n', b'\n')
            if nazwa == 'CZYTAJ.txt':
                dane = dane.replace(b'WERSJA', wersja.encode())
            i = zipfile.ZipInfo(f'rayman3-pl-dubbing-builder-{wersja}/{nazwa}', (1980, 1, 1, 0, 0, 0))
            i.compress_type, i.create_system = zipfile.ZIP_DEFLATED, 3
            i.external_attr = (0o100755 if nazwa.endswith('.sh') else 0o100644) << 16
            z.writestr(i, dane)
    print(f'Gotowe do wydania {wersja} (bez głosów i filmów z gry):')
    for p in (os.path.join(folder, os.path.basename(mod)), paczka):
        print(f'  {wzgledna(p)}  {os.path.getsize(p) / 1024:.0f} KB')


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
    elif polecenie == 'wydanie':
        wydanie()
    elif polecenie == 'mod':
        import mod
        mod.mod_main(reszta)
    else:
        sys.exit(f'Nieznane polecenie: {polecenie}\n\n{__doc__}')


if __name__ == '__main__':
    main()
