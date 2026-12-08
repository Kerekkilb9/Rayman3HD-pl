#!/usr/bin/env python3
"""
przygotuj_do_tlumaczenia.py - tworzy / uzupełnia arkusze do ręcznego tłumaczenia:
  do_przetlumaczenia.csv  - teksty BEZ odpowiednika w polskiej wersji PC (kolumna "polski" pusta),
  tlumaczenia_z_PC.csv    - teksty z polskim tekstem z PC (do ewentualnych poprawek).

Arkusz zawiera każdy tekst gry, który da się przetłumaczyć modem:
  * teksty z GAMEDATAbin/fix.lvl (menu, podpowiedzi, dialogi, komunikaty, napisy końcowe),
  * napisy do filmików z GAMEDATAbin/VS.sub (typ "subtitle").
Kolumna "polski" jest wypełniona tym, co już mamy z polskiej wersji PC; puste = do przetłumaczenia.

Ponowne uruchomienie NIE nadpisuje tego, co wpisałeś: zachowuje każdą niepustą komórkę "polski"
z istniejącego pliku i tylko dopisuje nowe wiersze.

Użycie (z folderu narzedzia):
    py przygotuj_do_tlumaczenia.py --port "C:\\Recomp Library\\rayman3-hd-recompiled"
"""
import argparse, csv, os, re, sys
import projekt

sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

KOLUMNY = ['klucz', 'typ', 'kategoria', 'angielski', 'polski', 'limit_bajtow', 'miejsce', 'hash']

KATEGORIE = {
    'dialog_HD': 'dialog',
    'tylko_HD': 'tylko_HD',
    'reczna_bez_PL': 'tylko_HD',
    'pc_po_angielsku': 'tylko_HD',
}


def identyfikator(t):
    """Nazwy techniczne (cine_..., Intro_15, Salle_01, cacacaca1...) - gra ich nie pokazuje graczowi."""
    s = t.strip()
    return (not s) or (re.fullmatch(r'[A-Za-z0-9_]+', s) and ('_' in s or re.search(r'\d', s))) \
        or s in ('Antibug',) or s.startswith('cacacaca')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', required=True)
    ap.add_argument('--auto', default=projekt.AUTO, help='wynik dopasuj_pl.py')
    ap.add_argument('--brakujace', default=projekt.BRAKUJACE,
                    help='teksty BEZ odpowiednika w polskiej wersji PC (do przetłumaczenia)')
    ap.add_argument('--z-pc', default=projekt.Z_PC,
                    help='teksty, które mają polski odpowiednik z PC (do ewentualnych poprawek)')
    a = ap.parse_args()

    port = os.path.abspath(a.port)
    sys.path.insert(0, os.path.join(port, 'app', 'tools'))
    import bisect
    from pathlib import Path
    import r3hd_mods as m
    game = Path(port) / 'data' / 'content'
    fix = (game / 'GAMEDATAbin' / 'fix.lvl').read_bytes()
    refs = m.text_refs(game)
    inside = m._pointed_inside(refs)
    locs = sorted(l for v in refs.values() for l in v)

    def pinned(lo, hi):
        i = bisect.bisect_left(locs, lo - 3)
        return inside(lo, hi) or (i < len(locs) and locs[i] < hi) or not refs.get(lo)

    # istniejące wpisy użytkownika (także ze starego, wspólnego pliku wlasne_tlumaczenia.csv)
    STARY = os.path.join(projekt.KATALOG, 'wlasne_tlumaczenia.csv')
    stare = {}
    # najpierw plik repozytorium (tlumaczenie_wlasne.csv), potem arkusze robocze (nowsze, mają pierwszeństwo)
    for p in (projekt.WLASNE, STARY, a.z_pc, a.brakujace):
        if os.path.exists(p):
            for r in csv.DictReader(open(p, encoding='utf-8-sig'), delimiter=';'):
                if r.get('polski', '').strip():
                    stare[r['klucz']] = r

    wiersze = []
    for r in csv.DictReader(open(a.auto, encoding='utf-8-sig'), delimiter=';'):
        t = r['ingles']
        if 'PlayStation' in t or identyfikator(t):
            continue
        hd = r['hd'].split(',')[0]
        if hd.startswith('B') and int(hd[1:]) < 67:          # francuskie nazwy debugowe przeciwników
            continue
        off = int(r['chave'])
        try:
            m.text_slot(fix, off)
        except m.Refusal:
            continue
        if r['pl'] and r['pl'] == t and r['chave'] not in stare:
            continue                    # w PC identyczne (nazwy wewnętrzne, OK, Album...) - zostaje jak jest,
                                        # chyba że już coś tu wpisałeś
        pl = '' if r['pl'] == t else (r.get('pl_pad') or r['pl'])
        uw = r['uwagi'].split(' ')[0]
        kat = KATEGORIE.get(uw, 'z_PC' if pl else 'tylko_HD')
        if hd.startswith('A') and 99 <= int(hd[1:]) <= 151:
            continue                    # napisy końcowe: pomijamy, zostają po angielsku
        if pl and 'kody_sterujace' in r['uwagi']:
            kat = 'z_PC_sprawdz_kody'
        lim = str(int(r['bytes_orig']) - 1) if pinned(off, off + int(r['bytes_orig'])) else ''
        tab, idx = hd[0], int(hd[1:])
        if r['chave'] not in stare:
            # nie-tekst dla gracza: alfabet do wpisywania imienia, same kody ikon, nazwy wewnętrzne
            bez_kodow = re.sub(r'\\(?:jc|l|z\d+:|c\d+:\d+:\d+:|hm\d+:|b.|f\d:\s*[a-z0-9]?)', '', t)
            if (tab, idx) in (('A', 194), ('A', 196), ('B', 265)) or 'cacacaca' in t \
                    or not re.search(r'[A-Za-z]{2,}', bez_kodow):
                continue
        if tab == 'A' and 507 <= idx and kat == 'tylko_HD':
            kat = 'dialog'              # A507-A561: pierwsza część bloku dialogów (głośniki w fabryce, Globox...)
        wiersze.append(((0 if tab == 'A' else 1, idx), {
            'klucz': str(off), 'typ': 'text', 'kategoria': kat, 'angielski': t, 'polski': pl,
            'limit_bajtow': lim, 'miejsce': r['hd'], 'hash': r['hash_orig']}))

    sub = m.parse_vs_sub((game / 'GAMEDATAbin' / 'VS.sub').read_bytes())
    for sid, i in sorted(sub['ids'].items(), key=lambda kv: kv[1]):
        lang, movie, start, end, _, _ = sub['cues'][i]
        if lang != 'en':
            continue
        wiersze.append(((2, i), {
            'klucz': sid, 'typ': 'subtitle', 'kategoria': f'film_{movie}',
            'angielski': sub['strings'][i].decode('latin-1'), 'polski': '', 'limit_bajtow': '',
            'miejsce': f'{start / 1000:.1f}-{end / 1000:.1f} s', 'hash': m.sub_hash(sub, i)}))

    wiersze.sort(key=lambda x: x[0])
    z_pc, brak = [], []
    zachowane = 0
    for _, w in wiersze:
        (z_pc if w['polski'] else brak).append(w)      # podział według tego, czy PC ma polski odpowiednik
        s = stare.get(w['klucz'])
        if s and s['polski'] != w['polski']:
            w['polski'] = s['polski']
            zachowane += 1

    for path, rows in ((a.brakujace, brak), (a.z_pc, z_pc)):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            wr = csv.DictWriter(f, fieldnames=KOLUMNY, delimiter=';', quoting=csv.QUOTE_ALL)
            wr.writeheader(); wr.writerows(rows)
    if os.path.exists(STARY):
        os.replace(STARY, os.path.join(projekt.ROBOCZE, 'wlasne_tlumaczenia_stare.csv'))
        print(f'Stary wspólny plik {STARY} przeniesiony do robocze/wlasne_tlumaczenia_stare.csv (jego wpisy są już w nowych plikach)')

    from collections import Counter
    print(f'Zachowanych Twoich wpisów: {zachowane}')
    print(f'{a.brakujace}: {len(brak)} tekstów bez odpowiednika w PC '
          f'({sum(1 for w in brak if w["polski"])} już przetłumaczonych)')
    for k, n in sorted(Counter('napisy_filmow' if w['kategoria'].startswith('film_') else w['kategoria']
                               for w in brak).items()):
        print(f'  {k:20} {n}')
    print(f'{a.z_pc}: {len(z_pc)} tekstów z polskiej wersji PC (do ewentualnych poprawek)')


if __name__ == '__main__':
    main()
