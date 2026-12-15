#!/usr/bin/env python3
"""
teksty.py - teksty moda: dopasowanie polskich tekstów z wersji PC do Rayman 3 HD, arkusze robocze
do tłumaczenia, zapis Twoich tłumaczeń do repozytorium i postęp w README.

Uruchamiaj przez r3pl.py:  zbuduj (dopasowanie + arkusze + mod), zapisz (tłumaczenia + postęp),
dopasuj / arkusze (pojedyncze kroki).
"""
import argparse, csv, hashlib, math, os, re, struct, sys, unicodedata
from urllib.parse import quote

sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import r3pl as projekt


# ====================================================================================================
# Dopasowanie PC -> HD (dawniej dopasuj_pl.py)
# ====================================================================================================
# dopasowuje polskie teksty z Rayman 3 PC (fix.lvl, cp1250)
# do slotów angielskich w Rayman 3 HD (Xbox 360, fix.lvl) i zapisuje arkusz CSV
# w formacie zgodnym z narzędziami tłumaczenia PT-BR (tipo;chave;bytes_orig;...).
#
# Użycie:
#     py narzedzia\r3pl.py dopasuj --pc "C:\Games\prok\Rayman 3 PC" --hd "C:\Games\prok\Rayman 3 X360"
#
# Jak to działa:
#   * Oba fix.lvl mają tablicę lokalizacji: 5 języków, każdy = lista wskaźników na stringi
#     (plus osobną tablicę "B" z tekstami interfejsu / nazwami poziomów).
#   * W PC wszystkie 5 slotów językowych ma polski tekst (patch PL), w HD bierzemy blok
#     angielski (indeks 1), bo port i mody PT-BR/TR podmieniają właśnie angielski.
#   * Kolejność tekstów w PC i HD jest prawie ta sama, ale HD ma wstawione nowe teksty
#     (konsola, osiągnięcia, napisy dialogów), a PC ma teksty klawiaturowe. Dlatego
#     sekwencje są wyrównywane algorytmem Needlemana-Wunscha (jak diff) z oceną podobieństwa
#     opartą na cechach niezależnych od języka: kody sterujące (\jc, \z, \l), imiona,
#     liczby, prefiks (MANUAL)/(PODRĘCZNIK), długość, identyczne stringi (ID, nazwy).
#   * Napisy do dialogów w grze (ok. 615 tekstów) istnieją tylko w HD - w PC nie ma ich
#     polskiego odpowiednika, więc w arkuszu zostają puste (uwagi: "dialog_HD").

# ---------------------------------------------------------------- pliki OpenSpace
class Lvl:
    """fix.lvl + fix.ptr. Wskaźnik w pamięci 'mem' = offset w pliku - 4."""
    def __init__(self, lvl, ptr, endian, enc):
        self.d = open(lvl, 'rb').read()
        p = open(ptr, 'rb').read()
        self.e, self.enc = endian, enc
        n, = struct.unpack_from(endian + 'I', p, 0)
        self.rels = set(struct.unpack_from(endian + 'I', p, 4 + 8 * i + 4)[0] for i in range(n))
        self.rel = sorted(self.rels)

    def u32(self, mem):
        return struct.unpack_from(self.e + 'I', self.d, mem + 4)[0]

    def u16pair(self, mem):
        return struct.unpack_from(self.e + 'HH', self.d, mem + 4)

    def slot(self, mem):
        """(offset_w_pliku, bajty_stringa, bajty_slotu)"""
        o = mem + 4
        z = self.d.index(b'\x00', o)
        size = (z - o + 1 + 3) // 4 * 4
        return o, self.d[o:z], self.d[o:o + size]

    def table(self, mem, n):
        out = []
        for i in range(n):
            a = mem + 4 * i
            if a in self.rels:
                o, s, sl = self.slot(self.u32(a))
                out.append({'idx': i, 'off': o, 'raw': s, 'slot': sl, 'txt': s.decode(self.enc)})
            else:
                out.append({'idx': i, 'off': None, 'raw': None, 'slot': None, 'txt': None})
        return out

    def find_loc(self):
        """Szuka struktury: 5 x (ptr_tablica, u16, u16) + 5 x małe tablice; potem ptr na tablicę B."""
        for r in self.rel:
            if not all(r + 8 * k in self.rels for k in range(10)):
                continue
            cnt = [self.u16pair(r + 8 * k + 4) for k in range(5)]
            if len(set(cnt)) != 1 or cnt[0][0] < 100:
                continue
            tabs = [self.u32(r + 8 * k) for k in range(5)]
            if not all(t in self.rels for t in tabs):
                continue
            small = [self.u32(r + 8 * k) for k in range(5, 10)]
            scnt = self.u16pair(r + 44)[1]
            bptr = small[-1] + 4 * scnt          # zaraz za ostatnią małą tablicą
            if bptr in self.rels and self.u32(bptr) == bptr + 8:
                bcnt = self.u16pair(bptr + 4)[1]
            else:
                bptr, bcnt = None, 0
            return {'langs': tabs, 'count': cnt[0][0], 'btab': (bptr + 8) if bptr else None, 'bcount': bcnt}
        raise RuntimeError('Nie znaleziono tablicy lokalizacji')


# ---------------------------------------------------------------- cechy / ocena
CTRL = re.compile(r'\\(?:jc|l|z\d+:|c\d+:\d+:\d+:|f\d:)')

def ascii_fold(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))

def feats(t):
    if t is None:
        return None
    s = t.strip()
    body = CTRL.sub(' ', s)
    caps = set()
    words = re.findall(r"[^\W\d_]{3,}", body)
    for i, w in enumerate(words):
        if w[0].isupper() and not w.isupper():
            caps.add(ascii_fold(w).lower()[:4])
    return {
        'blank': body.strip() == '',
        'jc': '\\jc' in s,
        'z': frozenset(re.findall(r'\\z\d+:', s)),
        'col': frozenset(re.findall(r'\\c\d+:\d+:\d+:', s)),
        'lines': s.count('\\l'),
        'nums': frozenset(re.findall(r'\d+', body)),
        'manual': s.startswith('(MANUAL') or s.startswith('(PODR') or s.startswith('(MANUEL'),
        'caps': caps,
        'upper': body.strip().isupper() and len(body.strip()) > 1,
        'len': len(body.strip()),
        'raw': s,
    }

def score(fp, fe):
    """Podobieństwo tekstu PL (PC) i EN (HD). >0 = pasuje, <0 = nie pasuje."""
    if fp is None or fe is None:
        return -4.0
    if fp['raw'] == fe['raw']:
        return 10.0 if fp['len'] > 0 else 4.0
    if fp['blank'] or fe['blank']:
        return 3.0 if (fp['blank'] and fe['blank']) else -4.0
    s = 1.0
    s += 2.5 if fp['jc'] == fe['jc'] else -3.0
    s += 2.0 * len(fp['z'] & fe['z']) - 2.0 * len(fp['z'] ^ fe['z'])
    s += 1.5 * len(fp['col'] & fe['col']) - 1.5 * len(fp['col'] ^ fe['col'])
    if fp['manual'] or fe['manual']:
        s += 5.0 if (fp['manual'] and fe['manual']) else -5.0
    common = fp['caps'] & fe['caps']
    s += 2.5 * len(common)
    s += 2.0 * len(fp['nums'] & fe['nums']) - 1.0 * len(fp['nums'] ^ fe['nums'])
    s -= 0.6 * abs(fp['lines'] - fe['lines'])
    if fp['upper'] != fe['upper']:
        s -= 1.0
    r = (fp['len'] + 6) / (fe['len'] + 6)
    s -= 2.5 * abs(math.log(r / 1.15))
    return s

def align(A, B, gap=-2.0):
    """Needleman-Wunsch. A = lista cech PL, B = lista cech EN. Zwraca pary (i|None, j|None, score)."""
    n, m = len(A), len(B)
    S = [[score(A[i], B[j]) for j in range(m)] for i in range(n)]
    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    T = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        D[i][0] = D[i - 1][0] + gap; T[i][0] = 1
    for j in range(1, m + 1):
        D[0][j] = D[0][j - 1] + gap; T[0][j] = 2
    for i in range(1, n + 1):
        Si = S[i - 1]; Di = D[i]; Dp = D[i - 1]; Ti = T[i]
        for j in range(1, m + 1):
            a = Dp[j - 1] + Si[j - 1]; b = Dp[j] + gap; c = Di[j - 1] + gap
            if a >= b and a >= c: Di[j] = a; Ti[j] = 0
            elif b >= c: Di[j] = b; Ti[j] = 1
            else: Di[j] = c; Ti[j] = 2
    i, j, out = n, m, []
    while i > 0 or j > 0:
        t = T[i][j]
        if i > 0 and j > 0 and t == 0:
            out.append((i - 1, j - 1, S[i - 1][j - 1])); i -= 1; j -= 1
        elif i > 0 and (j == 0 or t == 1):
            out.append((i - 1, None, None)); i -= 1
        else:
            out.append((None, j - 1, None)); j -= 1
    return out[::-1]

def dialog_start(tab):
    """Początek najdłuższego ciągłego bloku stringów (napisy dialogów HD)."""
    best, cur, start = (0, None), 0, None
    for k, e in enumerate(tab):
        if e['off'] is not None and e['raw']:
            if cur == 0: start = k
            cur += 1
            if cur > best[0]: best = (cur, start)
        else:
            cur = 0
    return best[1] if best[0] > 300 else len(tab)

def pewnosc(sc):
    if sc is None: return ''
    if sc == 'reczna': return 'reczna'
    return 'wysoka' if sc >= 6 else ('srednia' if sc >= 2 else 'niska')

# Klawisze z wersji PC -> ikony przycisków pada w HD (\f1:X\f0:). Tylko propozycja (kolumna pl_pad).
PAD = [
    (r'naciśnięty klawisz ruchu w bok', r'prawy spust'),
    (r'klawisz(?:a)? ruchu w bok', r'prawy spust'),
    (r'klawisz(?:a|em)? skoku( \\l| |\\l)lub strzału', r'\\f1:c\\f0:\1lub \\f1:b\\f0:'),
    (r'klawisz(?:a|em)? skoku', r'\\f1:c\\f0:'),
    (r'klawisz(?:a|em)? strzału', r'\\f1:b\\f0:'),
    (r'klawisz(?:a|em)? obserwacji', r'\\f1:d\\f0:'),
    (r'klawisz(?:a|em)? Esc', r'\\f1:a\\f0:'),
    (r'Naciśnij Enter', r'Naciśnij \\f1:c\\f0:'),
    (r'przycisku GRYMAS', r'\\f1:2\\f0:'),
    (r'przycisku WYBÓR', r'\\f1:3\\f0:'),
]

EN_WORDS = re.compile(r'\b(the|you|your|to|and|is|are|please|press|memory|card|save|load)\b', re.I)

def wyglada_na_angielski(t):
    """PC zostawił część tekstów po angielsku (np. komunikaty kart pamięci PS2)."""
    return t is not None and all(ord(c) < 128 for c in t) and len(EN_WORDS.findall(t)) >= 2

def wczytaj_poprawki(path):
    """Plik: każda linia 'HD;PC' np. 'A184;A160', 'A466;B70', 'A99-151;' (pusty PC = bez polskiego)."""
    out = {}
    for ln in open(path, encoding='utf-8-sig'):
        ln = ln.split('#', 1)[0].strip()
        if not ln:
            continue
        hd, _, pcref = (x.strip() for x in ln.partition(';'))
        tab = hd[0].upper()
        if '-' in hd:
            a, b = hd[1:].split('-')
            keys = [(tab, k) for k in range(int(a), int(b) + 1)]
        else:
            keys = [(tab, int(hd[1:]))]
        ref = (pcref[0].upper(), int(pcref[1:])) if pcref else None
        for k in keys:
            out[k] = ref
    return out


# ---------------------------------------------------------------- dopasuj_main
def dopasuj_main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pc', required=True, help='folder Rayman 3 PC (polski)')
    ap.add_argument('--hd', required=True, help='folder Rayman 3 X360 (rozpakowany pakiet)')
    ap.add_argument('-o', '--out', default=projekt.AUTO)
    ap.add_argument('--raport', default=projekt.RAPORT, help='plik z podglądem dopasowania (txt)')
    ap.add_argument('--poprawki', default=projekt.POPRAWKI, help='plik z ręcznymi poprawkami dopasowania')
    a = ap.parse_args(argv)

    def find(base, *names):
        for root, dirs, files in os.walk(base):
            low = {f.lower(): f for f in files}
            if all(n in low for n in names) and os.path.basename(root).lower() == 'gamedatabin':
                return [os.path.join(root, low[n]) for n in names]
        sys.exit(f'Nie znaleziono {names} w {base}')

    pcl, pcp = find(a.pc, 'fix.lvl', 'fix.ptr')
    hdl, hdp = find(a.hd, 'fix.lvl', 'fix.ptr')
    pc = Lvl(pcl, pcp, '<', 'cp1250')
    hd = Lvl(hdl, hdp, '>', 'latin-1')
    lp, lh = pc.find_loc(), hd.find_loc()
    print(f'PC: {lp["count"]} tekstów/język, tablica B: {lp["bcount"]}')
    print(f'HD: {lh["count"]} tekstów/język, tablica B: {lh["bcount"]}')

    pA = pc.table(lp['langs'][0], lp['count'])
    hA = hd.table(lh['langs'][1], lh['count'])        # 1 = English
    pB = pc.table(lp['btab'], lp['bcount']) if lp['btab'] else []
    hB = hd.table(lh['btab'], lh['bcount']) if lh['btab'] else []

    ds = dialog_start(hA)
    print(f'HD: napisy dialogów od indeksu {ds}')

    rows = {}        # off -> wiersz
    preview = []

    def add_hd(entry, tab, pl=None, sc=None, pidx=None, note=''):
        if entry['off'] is None or entry['raw'] is None:
            return
        off = entry['off']
        conf = pewnosc(sc) if pl is not None else ''
        new = {'tipo': 'text', 'chave': str(off), 'bytes_orig': str(len(entry['slot'])),
               'ingles': entry['txt'], 'pl': pl if pl is not None else '',
               'hash_orig': hashlib.sha256(entry['slot']).hexdigest(),
               'pewnosc': conf, 'ocena': '' if sc is None else ('99' if sc == 'reczna' else f'{sc:.1f}'),
               'hd': f'{tab}{entry["idx"]}', 'pc': '' if pidx is None else f'{tab}{pidx}', 'uwagi': note}
        old = rows.get(off)
        if old is None or (new['pl'] and (not old['pl'] or float(new['ocena'] or -99) > float(old['ocena'] or -99))):
            if old is not None:
                new['hd'] = old['hd'] + ',' + new['hd']
            rows[off] = new
        elif old is not None and new['hd'] not in old['hd']:
            old['hd'] += ',' + new['hd']

    PCT = {'A': pA, 'B': pB}
    HDT = {'A': hA, 'B': hB}
    pairs = {}                                        # (tab, hd_idx) -> (pc_tab, pc_idx, score) | None
    for tab, limit in [('A', ds), ('B', len(hB))]:
        P, H = PCT[tab], HDT[tab]
        al = align([feats(e['txt']) for e in P], [feats(e['txt']) for e in H[:limit]])
        for i, j, sc in al:
            if j is not None:
                pairs[(tab, j)] = (tab, i, sc) if i is not None else None
            else:
                preview.append(f'{tab} PC{i:4}  -> (brak w HD)      | {P[i]["txt"]!r:.90}')

    popr = {}
    if a.poprawki and os.path.exists(a.poprawki):
        popr = wczytaj_poprawki(a.poprawki)
        for k, ref in popr.items():
            pairs[k] = (ref[0], ref[1], 'reczna') if ref else None
        print(f'Zastosowano {len(popr)} poprawek ręcznych z {projekt.wzgledna(a.poprawki)}')

    for tab, limit in [('A', ds), ('B', len(hB))]:
        H = HDT[tab]
        for j, e in enumerate(H):
            if j >= limit:
                add_hd(e, tab, note='dialog_HD'); continue
            pr = pairs.get((tab, j))
            if pr is None:
                note = 'reczna_bez_PL' if (tab, j) in popr else 'tylko_HD'
                add_hd(e, tab, note=note)
                if e['txt'] is not None:
                    preview.append(f'{tab}            HD{j:4} ({note}) | {e["txt"]!r:.90}')
                continue
            ptab, i, sc = pr
            ptxt = PCT[ptab][i]['txt']
            if ptxt is None or e['txt'] is None:
                add_hd(e, tab, note='tylko_HD'); continue
            if ptxt.strip() == '' and e['txt'].strip() == '':
                ptxt = e['txt']                       # puste/spacje zostają jak w oryginale
            if ptxt != e['txt'] and wyglada_na_angielski(ptxt):
                add_hd(e, tab, note='pc_po_angielsku'); continue
            add_hd(e, tab, ptxt, sc, f'{i}' if ptab == tab else f'{ptab}{i}')
            s = sc if isinstance(sc, str) else f'{sc:5.1f}'
            preview.append(f'{tab} PC{ptab if ptab != tab else ""}{i:4} ~ HD{j:4} [{s}] {ptxt!r:.60}  ||  {e["txt"]!r:.60}')

    # kontrola kodów sterujących + propozycja zamiany klawiszy PC na ikony pada
    KODY = re.compile(r'\\(?:jc|z\d+:|c\d+:\d+:\d+:|f\d:[a-z0-9]?)|\$[^$]*\$')
    norm = lambda s: sorted(k.replace(' ', '') for k in KODY.findall(s.replace(': ', ':')))
    for r in rows.values():
        r['pl_pad'] = ''
        if not r['pl'] or r['pl'] == r['ingles']:
            continue
        prop = r['pl']
        for pat, rep in PAD:
            prop = re.sub(pat, rep, prop)
        if prop != r['pl']:
            r['pl_pad'] = prop
        if norm(r['ingles']) != norm(r['pl']):
            r['uwagi'] = (r['uwagi'] + ' kody_sterujace').strip()
            if prop != r['pl'] and norm(prop) == norm(r['ingles']):
                r['uwagi'] += ' (pl_pad_zgodne)'

    cols = ['tipo', 'chave', 'bytes_orig', 'ingles', 'pl', 'pl_pad', 'hash_orig', 'pewnosc', 'ocena', 'hd', 'pc', 'uwagi']
    out = sorted(rows.values(), key=lambda r: int(r['chave']))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter=';', quoting=csv.QUOTE_ALL)
        w.writeheader(); w.writerows(out)
    if a.raport:
        open(a.raport, 'w', encoding='utf-8').write('\n'.join(preview))

    from collections import Counter
    c = Counter(r['pewnosc'] or r['uwagi'].split(' ')[0] or 'puste' for r in out)
    print(f'Zapisano {len(out)} slotów do {projekt.wzgledna(a.out)}:', dict(c))
    print('Z niezgodnymi kodami sterującymi:', sum('kody_sterujace' in r['uwagi'] for r in out))


# ====================================================================================================
# Arkusze robocze (dawniej przygotuj_do_tlumaczenia.py)
# ====================================================================================================
# tworzy / uzupełnia arkusze do ręcznego tłumaczenia:
#   do_przetlumaczenia.csv  - teksty BEZ odpowiednika w polskiej wersji PC (kolumna "polski" pusta),
#   tlumaczenia_z_PC.csv    - teksty z polskim tekstem z PC (do ewentualnych poprawek).
#
# Arkusz zawiera każdy tekst gry, który da się przetłumaczyć modem:
#   * teksty z GAMEDATAbin/fix.lvl (menu, podpowiedzi, dialogi, komunikaty, napisy końcowe),
#   * napisy do filmików z GAMEDATAbin/VS.sub (typ "subtitle").
# Kolumna "polski" jest wypełniona tym, co już mamy z polskiej wersji PC; puste = do przetłumaczenia.
#
# Ponowne uruchomienie NIE nadpisuje tego, co wpisałeś: zachowuje każdą niepustą komórkę "polski"
# z istniejącego pliku i tylko dopisuje nowe wiersze.
#
# Użycie:
#     py narzedzia\r3pl.py arkusze --port "C:\Recomp Library\rayman3-hd-recompiled"

KOLUMNY_ARKUSZA = ['klucz', 'typ', 'kategoria', 'angielski', 'polski', 'limit_bajtow', 'miejsce', 'hash']

KATEGORIE_UWAG = {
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


def przygotuj_main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', required=True)
    ap.add_argument('--auto', default=projekt.AUTO, help='wynik dopasowania (r3pl.py dopasuj)')
    ap.add_argument('--brakujace', default=projekt.BRAKUJACE,
                    help='teksty BEZ odpowiednika w polskiej wersji PC (do przetłumaczenia)')
    ap.add_argument('--z-pc', default=projekt.Z_PC,
                    help='teksty, które mają polski odpowiednik z PC (do ewentualnych poprawek)')
    a = ap.parse_args(argv)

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
        kat = KATEGORIE_UWAG.get(uw, 'z_PC' if pl else 'tylko_HD')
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
            wr = csv.DictWriter(f, fieldnames=KOLUMNY_ARKUSZA, delimiter=';', quoting=csv.QUOTE_ALL)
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


# ====================================================================================================
# Postęp w README (dawniej postep.py)
# ====================================================================================================
# liczy postęp tłumaczenia i wpisuje go do README.md (sekcja między znacznikami
# <!-- POSTEP --> i <!-- /POSTEP -->, odznaka całkowitego postępu między <!-- ODZNAKA --> i <!-- /ODZNAKA -->).
#
# Źródło: arkusze robocze do_przetlumaczenia.csv i tlumaczenia_z_PC.csv (albo ich kopie w robocze/).
# Tekst liczy się jako przetłumaczony, gdy kolumna "polski" nie jest pusta i nie zawiera "DO ZROBIENIA".
# Procent podawany jest od liczby tekstów i od liczby znaków angielskiego oryginału (dłuższe teksty ważą więcej).
#
# Uruchamiany przez:  py narzedzia\r3pl.py zapisz

README = projekt.README
ZNACZNIK = 'DO ZROBIENIA'
KATEGORIE_POSTEPU = [            # (nazwa w README, funkcja: wiersz -> czy należy)
    ('Teksty z polskiej wersji PC', lambda r, plik: plik == 'pc'),
    ('Teksty dodane w HD', lambda r, plik: plik == 'hd' and r['kategoria'] == 'tylko_HD'),
    ('Dialogi w grze', lambda r, plik: plik == 'hd' and r['kategoria'] == 'dialog' and not do_sprawdzenia(r, plik)),
    ('Napisy do filmików', lambda r, plik: plik == 'hd' and r['typ'] == 'subtitle'),
]


def znajdz(nazwa):
    p = os.path.join(projekt.ROBOCZE, nazwa)
    return p if os.path.exists(p) else None


def czytaj_arkusze():
    out = []
    for nazwa, plik in (('tlumaczenia_z_PC.csv', 'pc'), ('do_przetlumaczenia.csv', 'hd')):
        p = znajdz(nazwa)
        if not p:
            sys.exit(f'Brak robocze/{nazwa} - najpierw uruchom zbuduj.cmd.')
        for r in csv.DictReader(open(p, encoding='utf-8-sig'), delimiter=';'):
            out.append((r, plik))
    return out


def gotowe(r):
    p = r['polski'].strip()
    return bool(p) and ZNACZNIK not in p.upper()


def dlugosc(r):
    return len(re.sub(r'\\(?:jc|l|z\d+:|c\d+:\d+:\d+:|hm\d+:|f\d:\s*[a-z0-9]?)', '', r['angielski']))


FOLDER = projekt.POSTEP            # obrazki SVG z paskami (commitowane razem z README)


def kolor(pr):
    return ('#44cc11' if pr >= 100 else '#a4a61d' if pr >= 75 else '#dfb317' if pr >= 50
            else '#fe7d37' if pr >= 25 else '#e05d44')


def _txt_w(t, px=6.8):
    return int(len(t) * px) + 10


def svg_pasek(pr, szer=240, wys=20):
    """Pasek postępu: szare tło, kolorowe wypełnienie, procent na środku."""
    w = max(0, min(szer, round(szer * pr / 100)))
    t = f'{pr:.1f}%'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{szer}" height="{wys}" role="img" aria-label="{t}">'
            f'<title>{t}</title><clipPath id="r"><rect width="{szer}" height="{wys}" rx="4"/></clipPath>'
            f'<g clip-path="url(#r)"><rect width="{szer}" height="{wys}" fill="#3d444d"/>'
            f'<rect width="{w}" height="{wys}" fill="{kolor(pr)}"/></g>'
            f'<g fill="#fff" text-anchor="middle" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11">'
            f'<text x="{szer / 2}" y="15" fill="#010101" fill-opacity=".3">{t}</text>'
            f'<text x="{szer / 2}" y="14">{t}</text></g></svg>')


def svg_odznaka(etykieta, pr):
    """Odznaka w stylu shields.io: etykieta | procent."""
    t = f'{pr:.1f}%'
    a, b = _txt_w(etykieta, 7.2), _txt_w(t, 7.2) + 8
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{a + b}" height="28" role="img" '
            f'aria-label="{etykieta}: {t}"><title>{etykieta}: {t}</title>'
            f'<clipPath id="r"><rect width="{a + b}" height="28" rx="4"/></clipPath><g clip-path="url(#r)">'
            f'<rect width="{a}" height="28" fill="#555"/><rect x="{a}" width="{b}" height="28" fill="{kolor(pr)}"/></g>'
            f'<g fill="#fff" text-anchor="middle" font-family="Verdana,DejaVu Sans,sans-serif" font-size="12" '
            f'font-weight="bold"><text x="{a / 2}" y="18">{etykieta}</text><text x="{a + b / 2}" y="18">{t}</text>'
            f'</g></svg>')


def zapisz_svg(nazwa, tresc):
    os.makedirs(FOLDER, exist_ok=True)
    open(os.path.join(FOLDER, f'{nazwa}.svg'), 'w', encoding='utf-8', newline='\n').write(tresc)
    return f'postep/{nazwa}.svg'          # ścieżka względem README (link w Markdownie)


def pasek(pr, szer=20):
    pelne = round(pr / 100 * szer)
    return '█' * pelne + '░' * (szer - pelne)


def do_sprawdzenia(r, plik):
    """Kwestia dialogowa bez tłumaczenia: nie wiadomo, gdzie pada w grze (często bez polskiego nagrania albo gra
    słów) - liczona osobno, poza procentami, do uzupełnienia po zgłoszeniach z gry."""
    return plik == 'hd' and r['kategoria'] == 'dialog' and not gotowe(r)


def ile_do_sprawdzenia():
    return sum(1 for r, plik in czytaj_arkusze() if do_sprawdzenia(r, plik))


def policz():
    wiersze = czytaj_arkusze()
    wyniki = []
    for nazwa, nalezy in KATEGORIE_POSTEPU:
        sel = [r for r, plik in wiersze if nalezy(r, plik)]
        n, z = len(sel), sum(dlugosc(r) for r in sel)
        ng, zg = sum(1 for r in sel if gotowe(r)), sum(dlugosc(r) for r in sel if gotowe(r))
        wyniki.append((nazwa, ng, n, zg, z))
    razem = tuple(sum(w[i] for w in wyniki) for i in range(1, 5))
    return wyniki, ('Razem',) + razem


def proc(a, b):
    return 100.0 * a / b if b else 100.0


PLIKI = {'Teksty z polskiej wersji PC': 'pc', 'Teksty dodane w HD': 'hd', 'Dialogi w grze': 'dialogi',
         'Napisy do filmików': 'filmy', 'Razem': 'razem'}


def sekcja(wyniki, razem):
    l = ['<!-- POSTEP -->', '## Postęp', '',
         'Procent liczony od liczby znaków angielskiego oryginału (dłuższe teksty ważą więcej). '
         'Aktualizowane przez `py narzedzia\\r3pl.py zapisz`.', '',
         '| Kategoria | Postęp | Teksty |', '|---|---|---|']
    for nazwa, ng, n, zg, z in wyniki + [razem]:
        pz = proc(zg, z)
        p = zapisz_svg(PLIKI.get(nazwa, nazwa), svg_pasek(pz))
        b = '**' if nazwa == 'Razem' else ''
        l.append(f'| {b}{nazwa}{b} | ![{pz:.1f}%]({p}) | {b}{ng}&nbsp;/&nbsp;{n}{b} |')
    ns = ile_do_sprawdzenia()
    if ns:
        l += ['', f'Poza licznikiem: **{ns} kwestii dialogowych do sprawdzenia w grze** – nie wiadomo, gdzie padają '
              '(często nie mają polskiego nagrania), więc na razie zostają po angielsku. Uzupełniane po zgłoszeniach.']
    l.append('<!-- /POSTEP -->')
    return '\n'.join(l)


def aktualizuj_readme(wyniki, razem):
    if not os.path.exists(README):
        return False
    s = open(README, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in s else '\n'
    s = s.replace('\r\n', '\n')
    nowa = sekcja(wyniki, razem)
    if '<!-- POSTEP -->' in s:
        s = re.sub(r'<!-- POSTEP -->.*?<!-- /POSTEP -->', lambda m: nowa, s, flags=re.S)
    else:                              # pierwsze uruchomienie: przed "Co jest przetłumaczone" albo na końcu
        m = re.search(r'^## Co jest przetłumaczone', s, flags=re.M)
        s = s[:m.start()] + nowa + '\n\n' + s[m.start():] if m else s.rstrip() + '\n\n' + nowa + '\n'
    pr = proc(razem[3], razem[4])
    p = zapisz_svg('odznaka', svg_odznaka('Tłumaczenie', pr))
    # znaczniki w osobnych liniach: linia zaczynająca się od <!-- to dla GitHuba blok HTML, w którym
    # składnia obrazka ![...](...) nie jest przetwarzana
    oz = f'<!-- ODZNAKA -->\n![Tłumaczenie {pr:.1f}%]({p})\n<!-- /ODZNAKA -->'
    if '<!-- ODZNAKA -->' in s:
        s = re.sub(r'<!-- ODZNAKA -->.*?<!-- /ODZNAKA -->', lambda m: oz, s, flags=re.S)
    else:                              # pod tytułem
        s = re.sub(r'^(# .*\n)', lambda m: m.group(1) + '\n' + oz + '\n', s, count=1, flags=re.M)
    open(README, 'w', encoding='utf-8', newline='').write(s.replace('\n', nl))
    return True


def postep_main(argv=None):
    wyniki, razem = policz()
    for nazwa, ng, n, zg, z in wyniki + [razem]:
        print(f'  {nazwa:30} {proc(zg, z):5.1f}%  {pasek(proc(zg, z))}  ({ng}/{n} tekstów)')
    ns = ile_do_sprawdzenia()
    if ns:
        print(f'  {"Do sprawdzenia w grze":30} {ns} kwestii dialogowych (poza licznikiem)')
    if aktualizuj_readme(wyniki, razem):
        print('Zaktualizowano sekcję „Postęp” w README.md')


# ====================================================================================================
# Zapis tłumaczeń do repozytorium (dawniej zapisz_tlumaczenia.py)
# ====================================================================================================
# zapisuje Twoje tłumaczenia z arkuszy roboczych do pliku repozytorium
# tlumaczenie_wlasne.csv. Uruchom przed każdym commitem.
#
# Plik repozytorium zawiera TYLKO Twoje teksty (klucz, typ, polski, hash slotu) - bez tekstów angielskich
# i bez tekstów z polskiej wersji PC, bo te należą do Ubisoftu. Arkusze robocze (do_przetlumaczenia.csv,
# tlumaczenia_z_PC.csv) każdy odtwarza u siebie z własnych plików gry: zbuduj.cmd.
#
# Poprawki tekstów pochodzących z PC (tlumaczenia_z_PC.csv) też są zapisywane (kategoria poprawka_PC),
# bo bez nich zmiana by przepadła - pamiętaj tylko, że zawierają tekst oparty na tłumaczeniu z PC.

REPO = projekt.WLASNE
KOLUMNY_WLASNE = ['klucz', 'typ', 'miejsce', 'kategoria', 'polski', 'hash']


def czytaj_csv(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig'), delimiter=';')) if os.path.exists(p) else []


def zapisz_main(argv=None):
    if not os.path.exists(projekt.BRAKUJACE):
        sys.exit('Brak robocze/do_przetlumaczenia.csv - najpierw uruchom zbuduj.cmd.')
    auto = {r['chave']: (r.get('pl_pad') or r['pl']) for r in czytaj_csv(projekt.AUTO)}
    out = []
    for r in czytaj_csv(projekt.BRAKUJACE):
        if r['polski'].strip():
            out.append({k: r[k] for k in KOLUMNY_WLASNE})
    poprawki = 0
    for r in czytaj_csv(projekt.Z_PC):
        if r['polski'].strip() and r['polski'] != auto.get(r['klucz']):
            w = {k: r[k] for k in KOLUMNY_WLASNE}
            w['kategoria'] = 'poprawka_PC'
            out.append(w)
            poprawki += 1
    os.makedirs(projekt.TLUMACZENIE, exist_ok=True)
    with open(REPO, 'w', newline='', encoding='utf-8-sig') as f:
        wr = csv.DictWriter(f, fieldnames=KOLUMNY_WLASNE, delimiter=';', quoting=csv.QUOTE_ALL)
        wr.writeheader(); wr.writerows(out)
    print(f'Zapisano {len(out)} tłumaczeń do {projekt.wzgledna(REPO)}' + (f' (w tym {poprawki} poprawek tekstów z PC)' if poprawki else ''))
    try:                                # postęp w README
        postep_main()
    except SystemExit:
        pass
    except Exception as e:
        print('Nie udało się zaktualizować postępu w README:', e)


if __name__ == '__main__':
    sys.exit('Uruchamiaj przez r3pl.py, np.:  py narzedzia\\r3pl.py zapisz   (bez polecenia: pomoc)')
