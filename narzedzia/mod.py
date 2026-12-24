#!/usr/bin/env python3
"""
mod.py - buduje polski mod tekstowy do Rayman 3 HD Recompiled (polskie litery w czcionce, mod.json,
pakowanie i walidacja narzędziem portu). Uruchamiaj przez:  py narzedzia\\r3pl.py zbuduj
"""
import argparse, csv, json, os, subprocess, sys, tempfile

# Nie zostawiaj plików .pyc (__pycache__) w folderze portu: wersja portable traktuje je jako obce pliki programu
sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import r3pl as projekt

# buduje polski mod tekstowy do Rayman 3 HD Recompiled.
#
# Co robi (wszystko lokalnie, z Twoich własnych plików - w skrypcie nie ma żadnych danych gry):
#   1. Prosi narzędzie portu o polskie litery (r3hd_modkit.py glyphs, od wersji 1.8.0 portu). Port składa je
#      z liter i znaków własnej czcionki gry, a mod dostaje tylko ich opis (nadpisania "glyph"), bez obrazków.
#   2. Z arkusza tlumaczenie_pl.csv (r3pl.py dopasuj) i Twoich arkuszy robi nadpisania "text" i "subtitle".
#   3. Pakuje moda narzędziem portu (r3hd_modkit.py pack) - ono sprawdza wszystko względem plików gry.
#
# Użycie (z folderu narzedzia):
#     py narzedzia\r3pl.py mod --port "C:\Recomp Library\rayman3-hd-recompiled"
#
# Wynik: folder wynik\mod_pl\ i plik wynik\rayman3-pl-<wersja>.zip -> w grze: Settings > Mods > Install .zip.
# Gra musi mieć ustawiony Game language = English (mod podmienia angielskie teksty).
#
# Gotowy .zip zawiera teksty z Twojej polskiej wersji PC.

PORT_MIN = '1.8.0'        # pierwszy port, który dodaje do czcionki dowolne litery
# litery, których czcionka gry nie ma (ó i Ó ma); każda zajmuje w tekście 1 bajt
POLSKIE = 'ąćęłńśźżĄĆĘŁŃŚŹŻ'
# tekst z tym znacznikiem nie trafia do moda (zostaje angielski), builder go tylko wypisuje
ZNACZNIK = 'DO ZROBIENIA'
CISZA = '[CISZA]'   # napis do filmiku, który ma zniknąć (w dubbingu nikt tu nie mówi)
# znaki, których czcionka nie ma -> zamienniki
ZAMIENNIKI = {'„': '"', '”': '"', '“': '"', '’': "'", '‘': "'", '–': '-', '—': '-', '…': '...',
              ';': ',', '<': '(', '>': ')', '{': '(', '}': ')', '\u00a0': ' '}


# ---------------------------------------------------------------- tekst
def map_text(s):
    return ''.join(ZAMIENNIKI.get(c, c) for c in s)


def check_text(s, defined):
    return {c for c in s if c != '\\' and c not in POLSKIE and (ord(c) > 255 or ord(c) not in defined)}


def polskie_litery(py, tools, port):
    """Nadpisania "glyph" z polskimi literami, zrobione narzędziem portu z czcionki gry."""
    modkit = os.path.join(tools, 'r3hd_modkit.py')
    if not os.path.exists(modkit):
        sys.exit(f'Nie ma pliku {modkit} - czy --port to folder Rayman 3 HD Recompiled (ten z app i data)?')
    if 'GLYPH_PORT_MIN' not in open(modkit, encoding='utf-8').read():
        sys.exit(f'Ten port nie potrafi dodać polskich liter do czcionki. Zaktualizuj Rayman 3 HD Recompiled '
                 f'do wersji {PORT_MIN} lub nowszej.')
    with tempfile.TemporaryDirectory() as td:
        plik = os.path.join(td, 'litery.json')
        r = subprocess.run([py, modkit, '--home', port, 'glyphs', POLSKIE, plik], capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        if r.returncode != 0:
            sys.exit('Nie udało się zrobić polskich liter:\n' + r.stdout + r.stderr)
        return json.load(open(plik, encoding='utf-8'))


def mod_main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', required=True, help='folder Rayman 3 HD Recompiled (z app\\, data\\)')
    ap.add_argument('--csv', default=projekt.AUTO)
    ap.add_argument('--out', default=projekt.MOD, help='folder moda')
    ap.add_argument('--wlasne', nargs='*', default=[projekt.Z_PC, projekt.BRAKUJACE],
                    help='arkusze z Twoimi tłumaczeniami (r3pl.py arkusze); mają pierwszeństwo')
    ap.add_argument('--zip', default=projekt.ZIP, help='plik zip; {wersja} zostanie zastąpione wersją moda')
    ap.add_argument('--wersja', default=(open(projekt.WERSJA, encoding='utf-8').read().strip()
                                         if os.path.exists(projekt.WERSJA) else '0.1.0'),
                    help='wersja moda (domyślnie z pliku wersja.txt)')
    ap.add_argument('--autor', default='Karol Kielkowski')
    ap.add_argument('--bez-pakowania', action='store_true', help='tylko folder moda, bez r3hd_modkit pack')
    ap.add_argument('--bez-zwalniania', action='store_true',
                    help='nie skracaj nieużywanych komunikatów kart pamięci PS2 (mniej miejsca na polski tekst)')
    a = ap.parse_args(argv)
    a.zip = a.zip.replace('{wersja}', a.wersja)

    port = os.path.abspath(a.port)
    py = os.path.join(port, 'app', 'python', 'python.exe')
    if os.name != 'nt' or not os.path.exists(py):
        py = sys.executable
    tools = os.path.join(port, 'app', 'tools')
    fixp = os.path.join(port, 'data', 'content', 'GAMEDATAbin', 'fix.lvl')

    os.makedirs(a.out, exist_ok=True)
    stary = os.path.join(a.out, 'textures', 'typoray3_pl.png')     # obrazek czcionki z moda 1.0.x, już niepotrzebny
    if os.path.exists(stary):
        os.remove(stary)
        os.rmdir(os.path.dirname(stary))

    litery = polskie_litery(py, tools, port)
    print('Polskie litery w czcionce:', ''.join(o['char'] for o in litery))

    # teksty
    rows = list(csv.DictReader(open(a.csv, encoding='utf-8-sig'), delimiter=';'))
    overrides = list(litery)
    # te same reguły slotu co w narzędziu portu (np. string musi zaczynać się po bajcie 0)
    fixdata = open(fixp, 'rb').read()
    sys.path.insert(0, tools)
    import bisect
    from pathlib import Path
    from r3hd_mods import FONT_CODES, text_slot, Refusal, text_refs, _pointed_inside
    refs = text_refs(Path(os.path.dirname(os.path.dirname(fixp))))
    inside = _pointed_inside(refs)
    locs = sorted(l for v in refs.values() for l in v)

    def pinned(lo, hi):
        """Jak w pack_compact: tekst, którego nie da się przenieść, musi zmieścić się w swoim slocie."""
        i = bisect.bisect_left(locs, lo - 3)
        return inside(lo, hi) or (i < len(locs) and locs[i] < hi) or not refs.get(lo)

    za_dlugie = []
    do_zrobienia = []           # teksty oznaczone "DO ZROBIENIA" - zostają po angielsku
    problems, skipped, n = [], [], 0
    # Twój arkusz (r3pl.py arkusze) ma pierwszeństwo: dla klucza, który w nim jest, liczy się tylko
    # kolumna "polski" (pusta = zostaje angielski).
    wlasne = {}
    for plik in a.wlasne or []:
        if not os.path.exists(plik):
            continue
        n_pl = 0
        for w in csv.DictReader(open(plik, encoding='utf-8-sig'), delimiter=';'):
            if w['klucz'] not in wlasne or w['polski'].strip():
                wlasne[w['klucz']] = w
            n_pl += bool(w['polski'].strip())
        print(f'Twoje tłumaczenia: {projekt.wzgledna(plik)} ({n_pl} wypełnionych)')
    for r in rows:
        if r['chave'] in wlasne:
            src = wlasne[r['chave']]['polski'].replace('\r', '').replace('\n', '\\l')
        else:
            src = r.get('pl_pad') or r['pl']
        if not src.strip() or src == r['ingles']:
            continue
        if ZNACZNIK in src.upper():
            do_zrobienia.append(r['hd'])
            continue
        try:
            text_slot(fixdata, int(r['chave']))
        except Refusal as e:
            skipped.append((r['hd'], r['ingles'][:40], str(e)[:80]))
            continue
        txt = map_text(src)
        bad = check_text(txt, FONT_CODES)
        if bad:
            problems.append((r['hd'], ''.join(sorted(bad)), src[:60]))
            for c in bad:
                txt = txt.replace(c, '?')
        off = int(r['chave'])
        if len(txt) + 1 > int(r['bytes_orig']) and pinned(off, off + int(r['bytes_orig'])):
            za_dlugie.append((r['hd'], int(r['bytes_orig']) - 1, len(txt), src[:60]))
            continue
        overrides.append({'type': 'text', 'file': 'GAMEDATAbin/fix.lvl', 'offset': int(r['chave']),
                          'slot_sha256': r['hash_orig'], 'text': txt})
        n += 1
    # napisy do filmików (VS.sub) z Twojego arkusza
    nsub = 0
    for w in wlasne.values():
        if w['typ'] != 'subtitle':
            continue
        src = w['polski'].replace('\r', '').replace('\n', ' ').strip()
        if not src or src == w['angielski']:
            continue
        if ZNACZNIK in src.upper():
            do_zrobienia.append(w['klucz'])
            continue
        if src.upper() == CISZA:
            # port nie przyjmuje pustego napisu, więc dajemy spację: na ekranie nic się nie pokaże
            overrides.append({'type': 'subtitle', 'id': w['klucz'], 'source_sha256': w['hash'], 'text': ' '})
            nsub += 1
            continue
        txt = map_text(src)
        bad = check_text(txt, FONT_CODES)
        if bad:
            problems.append((w['klucz'], ''.join(sorted(bad)), src[:60]))
            for c in bad:
                txt = txt.replace(c, '?')
        if len(txt) > 400:
            za_dlugie.append((w['klucz'], 400, len(txt), src[:60]))
            continue
        overrides.append({'type': 'subtitle', 'id': w['klucz'], 'source_sha256': w['hash'], 'text': txt})
        nsub += 1
    if nsub:
        print(f'Napisów do filmików: {nsub}')
    # Miejsce na dłuższe polskie teksty: narzędzie portu przesuwa teksty tylko w obrębie slotów zmienianych przez
    # mod. Komunikaty kart pamięci PS2 (pozostałość po PS2, wersja Xbox 360 ich nie wyświetla) skracamy do spacji.
    zwolnione = 0
    if not a.bez_zwalniania:
        for r in rows:
            if 'PlayStation' in r['ingles'] and not r['pl']:
                overrides.append({'type': 'text', 'file': 'GAMEDATAbin/fix.lvl', 'offset': int(r['chave']),
                                  'slot_sha256': r['hash_orig'], 'text': ' '})
                zwolnione += int(r['bytes_orig']) - 4
    print(f'Nadpisań tekstu: {n} (+ zwolnione miejsce po komunikatach PS2: {zwolnione} B)')
    if do_zrobienia:
        print(f'  "{ZNACZNIK}" - zostają po angielsku ({len(do_zrobienia)}): {", ".join(do_zrobienia)}')
    for s in skipped:
        print('  pominięty slot (narzędzie portu nie pozwala go zmieniać):', s)
    for s in za_dlugie:
        print('  ZA DŁUGI (tego tekstu nie da się przenieść, musi zmieścić się w slocie; zostaje po angielsku) '
              f'{s[0]}: slot {s[1]} B, tekst {s[2]} B: {s[3]!r}')
    for p in problems:
        print('  znaki spoza czcionki (zamienione na ?):', p)

    manifest = {
        'format': 1,
        'id': 'pl.rayman3-hd-tlumaczenie',
        'name': 'Rayman 3 HD - polska wersja (teksty)',
        'version': a.wersja,
        'description': 'Polskie teksty: z polskiej wersji PC (zbudowane z Twoich plików) i nowe tłumaczenia tekstów '
                       'dodanych w HD, oraz polskie litery w czcionce. Wymaga Game language = English.',
        'authors': [a.autor],
        'license': 'Do użytku prywatnego',
        'target': {'title_id': '5841123F', 'releases': ['x360-xbla-5841123F-v1'], 'min_port_version': PORT_MIN},
        'requires': [],
        'conflicts': [],
        'overrides': overrides,
    }
    with open(os.path.join(a.out, 'mod.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print('Zapisano', os.path.join(a.out, 'mod.json'))

    if a.bez_pakowania:
        return
    print('Pakowanie i walidacja względem plików gry (r3hd_modkit pack)...')
    r = subprocess.run([py, os.path.join(tools, 'r3hd_modkit.py'), '--home', port, 'pack',
                        os.path.abspath(a.out), os.path.abspath(a.zip)], capture_output=True, text=True)
    print(r.stdout.strip()); print(r.stderr.strip())
    if r.returncode == 0:
        print(f'\nGotowe: {projekt.wzgledna(a.zip)}\nW grze: Settings > Mods > Install .zip, Game language = English.')
    else:
        sys.exit('Pakowanie nie powiodło się - komunikat powyżej mówi, co poprawić.')


if __name__ == '__main__':      # py narzedzia\mod.py działa tak samo jak r3pl.py mod
    mod_main()
