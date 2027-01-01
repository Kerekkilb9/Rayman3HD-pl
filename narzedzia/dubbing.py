#!/usr/bin/env python3
"""
dubbing.py - pełna polska wersja Rayman 3 HD Recompiled: teksty, dialogi i filmy w jednym modzie.

Dubbing jest składany na Twoim komputerze z Twoich własnych plików: polskiej wersji Rayman 3 PC i gry HD, którą ma już
port. Gotowy mod od razu trafia do portu i zastępuje mod z samymi napisami. Pliki obu gier się nie zmieniają.

Zwykle uruchamia go okno (okno.py, otwierane przez Zbuduj-dubbing.exe albo Zbuduj-dubbing.sh). Bez okna:
    python dubbing.py --port "folder Rayman 3 HD Recompiled" --pc "folder polskiej wersji Rayman 3 PC"
    python dubbing.py ... --zip mod.zip      zapisuje mod do pliku i niczego nie instaluje

W gotowym modzie są głosy i filmy z gry. Nie udostępniaj go nikomu. Udostępniaj ten skrypt.
"""
# Python dołączony do portu nie ma multiprocessing ani concurrent, dlatego równoległe zadania to osobne uruchomienia tego
# samego skryptu (--robotnik), które dostają opis pracy na standardowym wejściu.
import argparse, glob, json, os, queue, re, shutil, struct, subprocess, sys, threading, zipfile

sys.dont_write_bytecode = True
TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)     # Python z portu sam tego nie robi
import dialogi
import filmy

KATALOG = os.path.dirname(TU)
PORT_MIN = '2.0.0'         # pierwszy port, w którym mod może podmienić głosy i filmy
NAJMNIEJ_INNYCH = 500      # nagrań o innej długości niż angielskie w HD; polska wersja PC ma ich 796, angielska prawie żadnego
PORCJA = 25                # nagrań na jedno zadanie
MIEJSCE = 1_300_000_000    # bajty: pliki robocze i zainstalowany mod


# Python z portu w wersji z konsolą: tylko on ma działające wejście i wyjście. Okna konsoli i tak nie widać.
PYTHON = re.sub(r'pythonw(\.exe)?$', r'python\1', sys.executable or 'python3', flags=re.I)
BEZ_KONSOLI = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class Blad(Exception):
    pass


class Przerwane(Exception):
    pass


class Przebieg:
    """Co się właśnie dzieje. Tutaj trafia to do konsoli, a okno.py pokazuje to po swojemu."""

    def __init__(self):
        self.przerwij = threading.Event()

    def etap(self, nr, opis):
        print(f'\n[{nr}/3] {opis}...', flush=True)

    def uwaga(self, tekst):
        print(f'  {tekst}', flush=True)

    def dialogi(self, ile, z):
        if ile and (ile % 200 < PORCJA or ile == z):
            print(f'  dialogi: {ile} / {z}', flush=True)

    def filmy(self, ile, z, opis=''):
        if ile:
            print(f'  filmy: {ile} / {z}  ({opis})', flush=True)


# ------------------------------------------------------------------------------------------------ foldery
def zapytaj(tytul):
    """Okno wyboru folderu, a gdy nie da się go pokazać, pytanie w konsoli."""
    print(tytul, flush=True)
    try:
        import tkinter
        from tkinter import filedialog
        okno = tkinter.Tk()
        okno.withdraw()
        okno.attributes('-topmost', True)
        p = filedialog.askdirectory(parent=okno, title=tytul, mustexist=True)
        okno.destroy()
    except Exception:  # noqa: BLE001 - brak tkintera albo ekranu
        try:
            p = input('Ścieżka: ')
        except EOFError:
            p = ''
    if not p:
        raise Blad('nie wybrano folderu')
    return p


def folder(p):
    p = os.path.abspath(os.path.expanduser(p.strip().strip('"\'')))
    if not os.path.isdir(p):
        raise Blad(f'nie ma folderu {p}')
    return p


def wersja(tekst):
    return tuple(int(x) for x in re.findall(r'\d+', tekst)[:3])


def folder_portu(p, narzedzia=None):
    """(folder portu, folder jego narzędzi, folder gry HD)"""
    p = podany = folder(p)
    while not narzedzia and not os.path.isdir(os.path.join(p, 'app', 'tools')) and os.path.dirname(p) != p:
        p = os.path.dirname(p)      # wybrany folder w środku portu, np. app
    n = narzedzia or os.path.join(p, 'app', 'tools')
    if not os.path.isfile(os.path.join(n, 'r3hd_mods.py')):
        raise Blad(f'{podany} to nie jest folder Rayman 3 HD Recompiled (powinien w nim być folder app)')
    try:
        with open(os.path.join(p, 'installer.json'), encoding='utf-8') as f:
            ma = json.load(f)['version']
    except (OSError, ValueError, KeyError):
        raise Blad('port nie był jeszcze uruchomiony. Uruchom go raz, wskaż swoją kopię Rayman 3 HD i spróbuj ponownie')
    if wersja(ma) < wersja(PORT_MIN) or not os.path.isfile(os.path.join(n, 'r3hd_media.py')):
        raise Blad(f'masz port w wersji {ma}, a dubbing wymaga co najmniej {PORT_MIN}. Zaktualizuj Rayman 3 HD Recompiled')
    gra = os.path.join(p, 'data', 'content')
    if not os.path.isdir(os.path.join(gra, 'GAMEDATAbin')):
        raise Blad('w porcie nie ma jeszcze gry. Uruchom go i wskaż swoją kopię Rayman 3 HD')
    return p, n, gra


def folder_pc(p):
    """Folder z Gamedatabin i videos: podany, jego podfolder albo folder nad nim (np. po wybraniu Gamedatabin)."""
    p = folder(p)

    def podfoldery(d):
        try:
            return [x.name for x in os.scandir(d) if x.is_dir()]
        except OSError:
            return []

    def pasuje(d):
        return {'gamedatabin', 'videos'} <= {x.lower() for x in podfoldery(d)}
    wyzej = [p]
    while os.path.dirname(wyzej[-1]) != wyzej[-1] and len(wyzej) < 5:
        wyzej.append(os.path.dirname(wyzej[-1]))
    for d in wyzej + [os.path.join(p, x) for x in podfoldery(p)]:
        if pasuje(d):
            return d
    raise Blad(f'{p} to nie jest folder Rayman 3 PC (powinny w nim być foldery Gamedatabin i videos)')


def pytaj_o_pc():
    while True:      # do skutku; zamknięcie okna wyboru kończy program
        p = zapytaj('Wybierz folder polskiej wersji Rayman 3 na PC (ten, w którym są foldery Gamedatabin i videos)')
        try:
            return folder_pc(p)
        except Blad as e:
            print(f'\n{e}.\nSpróbuj jeszcze raz.\n', flush=True)


def sprawdz_miejsce(port):
    praca = os.path.join(KATALOG, 'robocze-dubbing')
    for miejsce in {praca if os.path.isdir(praca) else KATALOG, port}:
        if shutil.disk_usage(miejsce).free < MIEJSCE:
            raise Blad(f'potrzeba {MIEJSCE / 1e9:.1f} GB wolnego miejsca na dysku z folderem {miejsce}')


def napisy():
    """Mod z tekstami leżący obok (paczka) albo zbudowany w projekcie (wynik/)."""
    zipy = [z for d in (KATALOG, os.path.join(KATALOG, 'wynik')) for z in glob.glob(os.path.join(d, 'rayman3-pl-*.zip'))
            if re.fullmatch(r'rayman3-pl-\d+\.\d+\.\d+\.zip', os.path.basename(z))]
    if not zipy:
        raise Blad('brak pliku rayman3-pl-*.zip z polskimi tekstami. Rozpakuj całą paczkę jeszcze raz')
    return max(zipy, key=lambda z: wersja(os.path.basename(z)[11:]))


# ------------------------------------------------------------------------------------------------ praca
def robotnik():
    z = json.load(sys.stdin)
    try:
        if 'film' in z:
            wynik = filmy.zrob(z['film'], z['pc'], z['hd'], z['out'])
        else:
            for nazwa, n in z['nagrania'].items():
                dialogi.zapisz_wav(n, os.path.join(z['out'], nazwa + '.wav'))
            wynik = len(z['nagrania'])
        print(json.dumps({'wynik': wynik}))
    except (filmy.Blad, OSError, ValueError, IndexError, struct.error) as e:
        print(json.dumps({'blad': str(e)}))


def rownolegle(zadania, po_kazdym, przerwij):
    """Zadania [(opis, dane)] na wszystkich rdzeniach. po_kazdym(opis, wynik) działa w wątku, który to wywołał."""
    do_zrobienia, gotowe, stop = queue.Queue(), queue.Queue(), threading.Event()
    procesy, zamek = set(), threading.Lock()
    for z in zadania:
        do_zrobienia.put(z)

    def watek():
        while True:
            try:
                opis, dane = do_zrobienia.get_nowait()
            except queue.Empty:
                return
            try:
                with zamek:         # po ustawieniu stop nie rusza już żaden nowy proces
                    if stop.is_set():
                        return
                    r = subprocess.Popen([PYTHON, '-B', os.path.abspath(__file__), '--robotnik'], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8',
                                         errors='replace', creationflags=BEZ_KONSOLI)
                    procesy.add(r)
                wyjscie, bledy = r.communicate(json.dumps(dane))
                with zamek:
                    procesy.discard(r)
                w = json.loads(wyjscie) if r.returncode == 0 else {'blad': bledy.strip()[-400:]}
            except (OSError, ValueError) as e:
                w = {'blad': str(e)}
            gotowe.put((opis, w))
    watki = [threading.Thread(target=watek, daemon=True) for _ in range(min(len(zadania), os.cpu_count() or 1))]
    for w in watki:
        w.start()
    try:
        zostalo = len(zadania)
        while zostalo:
            if przerwij.is_set():
                raise Przerwane
            try:
                opis, w = gotowe.get(timeout=0.2)
            except queue.Empty:
                continue
            if 'blad' in w:
                raise Blad(f'{opis or "dialogi"}: {w["blad"]}')
            zostalo -= 1
            po_kazdym(opis, w['wynik'])
    finally:
        with zamek:
            stop.set()
            for r in procesy:
                r.kill()
        for w in watki:
            w.join()


def narzedzie(narzedzia, dom, skrypt, *argumenty):
    r = subprocess.run([PYTHON, '-B', os.path.join(narzedzia, skrypt), *argumenty, '--home', dom], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=BEZ_KONSOLI)
    if r.returncode:
        raise Blad(f'{skrypt} {argumenty[0]}: {(r.stdout + r.stderr).strip()[-900:]}')
    return r.stdout


def zloz(narzedzia, gra, pc, mod, przebieg):
    """Folder moda: teksty, dialogi i filmy."""
    sys.path.insert(0, narzedzia)
    import r3hd_media as media    # port wie najlepiej, jakie nagrania ma gra
    from pathlib import Path

    przebieg.etap(1, 'Szukam polskich nagrań')
    hd = {}
    try:
        for (nazwa, jezyk), wpisy in media.voice_index(Path(gra)).items():
            if jezyk == 'en':
                w = media.wave_record(wpisy[0][2])
                hd[nazwa] = w['length'] / w['rate']
    except media.MediaError as e:
        raise Blad(f'pliki gry HD: {e}')
    nagrania_pc = dialogi.nagrania(dialogi.folder_dzwieku(pc))
    wybrane, inne, bez = dialogi.wybierz(nagrania_pc, hd)
    przebieg.uwaga(f'{len(wybrane)} nagrań, {sum(s for _, s in wybrane) / 60:.0f} min')
    if bez:
        przebieg.uwaga('bez polskiego nagrania (zostają angielskie): ' + ', '.join(bez))
    if inne < NAJMNIEJ_INNYCH:
        raise Blad('to nie wygląda na polską wersję Rayman 3 PC: prawie wszystkie nagrania są takie same jak angielskie')

    przebieg.etap(2, 'Składam dialogi i filmy (kilka minut)')
    glosy, bik = os.path.join(mod, 'voices'), os.path.join(mod, 'movies')
    os.makedirs(glosy)
    os.makedirs(bik)
    zadania = [(f'film {n}', {'film': n, 'pc': pc, 'hd': gra, 'out': bik}) for n in filmy.FILMY]   # najdłuższe najpierw
    nazwy = [n for n, _ in wybrane]
    zadania += [(None, {'nagrania': {n: nagrania_pc[n] for n in nazwy[i:i + PORCJA]}, 'out': glosy})
                for i in range(0, len(nazwy), PORCJA)]
    ile = {'dialogi': 0, 'filmy': 0}
    przebieg.dialogi(0, len(nazwy))
    przebieg.filmy(0, len(filmy.FILMY))

    def postep(opis, wynik):
        if opis:
            ile['filmy'] += 1
            przebieg.filmy(ile['filmy'], len(filmy.FILMY), f'{opis}: {wynik}')
        else:
            ile['dialogi'] += wynik
            przebieg.dialogi(ile['dialogi'], len(nazwy))
    rownolegle(zadania, postep, przebieg.przerwij)

    with zipfile.ZipFile(napisy()) as z:
        if z.namelist() != ['mod.json']:
            raise Blad('mod z tekstami ma nieznaną budowę')
        m = json.loads(z.read('mod.json'))
    m['name'] = 'Rayman 3 HD - polska wersja (teksty i dubbing)'
    m['description'] = ('Polskie teksty, dialogi i filmy. Dubbing pochodzi z polskiej wersji PC i został złożony z Twoich '
                        'plików, więc nie udostępniaj tego moda. Wymaga Game language = English.')
    m['target']['min_port_version'] = PORT_MIN
    m['overrides'] += [{'type': 'movie', 'name': n, 'video': f'movies/{n}.bik'} for n in filmy.FILMY]
    m['overrides'] += [{'type': 'voice', 'line': n, 'language': 'en', 'sound': f'voices/{n}.wav'} for n in nazwy]
    with open(os.path.join(mod, 'mod.json'), 'w', encoding='utf-8') as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    return m['version']


def zbuduj(port, narzedzia, gra, pc, plik_zip=None, przebieg=None):
    """Składa mod i instaluje go w porcie (albo tylko zapisuje do plik_zip). Zwraca wersję moda."""
    przebieg = przebieg or Przebieg()
    sprawdz_miejsce(port)
    praca = os.path.join(KATALOG, 'robocze-dubbing')
    mod = os.path.join(praca, 'mod')
    try:
        shutil.rmtree(praca, ignore_errors=True)
        try:
            os.makedirs(mod)
        except OSError as e:
            raise Blad(f'nie mogę zapisywać w folderze {KATALOG}. Przenieś rozpakowaną paczkę w inne miejsce, np. do Dokumentów ({e})')
        w = zloz(narzedzia, gra, pc, mod, przebieg)
        if przebieg.przerwij.is_set():
            raise Przerwane
        if plik_zip:
            przebieg.etap(3, 'Pakuję i sprawdzam')
            narzedzie(narzedzia, port, 'r3hd_modkit.py', 'pack', mod, os.path.abspath(plik_zip))
            return w
        przebieg.etap(3, 'Sprawdzam i instaluję w porcie')
        narzedzie(narzedzia, port, 'r3hd_mods.py', 'import', mod, '--replace', '--enable')
        # Mod jest w miejscu angielskiego, więc tylko przy tym języku gry go widać i słychać.
        narzedzie(narzedzia, port, 'r3hd_installer.py', 'set-preferences', '--set', 'game_language=en')
        return w
    finally:
        shutil.rmtree(praca, ignore_errors=True)


BLEDY = (Blad, dialogi.Blad, filmy.Blad, OSError, zipfile.BadZipFile)


def main(argv=None):
    for s in (sys.stdin, sys.stdout, sys.stderr):
        if s and hasattr(s, 'reconfigure'):
            s.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', help='folder Rayman 3 HD Recompiled')
    ap.add_argument('--pc', help='folder polskiej wersji Rayman 3 PC')
    ap.add_argument('--zip', help='zapisz mod do tego pliku i niczego nie instaluj')
    ap.add_argument('--narzedzia', help=argparse.SUPPRESS)   # folder tools repozytorium portu, dla wersji deweloperskiej
    ap.add_argument('--robotnik', action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.robotnik:
        return robotnik()
    try:
        dane = folder_portu(a.port or zapytaj('Wybierz folder Rayman 3 HD Recompiled (ten z podfolderem app)'), a.narzedzia)
        print('Port:', dane[0])
        pc = folder_pc(a.pc) if a.pc else pytaj_o_pc()
        print('Rayman 3 PC:', pc)
        w = zbuduj(*dane, pc, a.zip)
        if a.zip:
            print(f'\nGotowe: {a.zip}  (tylko dla Ciebie: są w nim głosy i filmy z gry)')
        else:
            print(f'\nGotowe. Polska wersja {w} z dubbingiem jest zainstalowana i włączona.\n'
                  'Uruchom grę jak zwykle. Game language ma zostać na English: w tym miejscu jest teraz polski.')
    except BLEDY as e:
        sys.exit(f'\nBŁĄD: {e}')
    except KeyboardInterrupt:
        sys.exit('\nPrzerwane. W grze nic się nie zmieniło.')


if __name__ == '__main__':
    main()
