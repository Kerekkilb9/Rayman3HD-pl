#!/usr/bin/env python3
"""
dopasuj_pl.py - dopasowuje polskie teksty z Rayman 3 PC (fix.lvl, cp1250)
do slotów angielskich w Rayman 3 HD (Xbox 360, fix.lvl) i zapisuje arkusz CSV
w formacie zgodnym z narzędziami tłumaczenia PT-BR (tipo;chave;bytes_orig;...).

Użycie:
    py narzedzia\\dopasuj_pl.py --pc "C:\\Games\\prok\\Rayman 3 PC" --hd "C:\\Games\\prok\\Rayman 3 X360" -o tlumaczenie_pl.csv

Jak to działa:
  * Oba fix.lvl mają tablicę lokalizacji: 5 języków, każdy = lista wskaźników na stringi
    (plus osobną tablicę "B" z tekstami interfejsu / nazwami poziomów).
  * W PC wszystkie 5 slotów językowych ma polski tekst (patch PL), w HD bierzemy blok
    angielski (indeks 1), bo port i mody PT-BR/TR podmieniają właśnie angielski.
  * Kolejność tekstów w PC i HD jest prawie ta sama, ale HD ma wstawione nowe teksty
    (konsola, osiągnięcia, napisy dialogów), a PC ma teksty klawiaturowe. Dlatego
    sekwencje są wyrównywane algorytmem Needlemana-Wunscha (jak diff) z oceną podobieństwa
    opartą na cechach niezależnych od języka: kody sterujące (\\jc, \\z, \\l), imiona,
    liczby, prefiks (MANUAL)/(PODRĘCZNIK), długość, identyczne stringi (ID, nazwy).
  * Napisy do dialogów w grze (ok. 615 tekstów) istnieją tylko w HD - w PC nie ma ich
    polskiego odpowiednika, więc w arkuszu zostają puste (uwagi: "dialog_HD").
"""
import argparse, csv, hashlib, math, os, re, struct, sys, unicodedata
import projekt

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


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pc', required=True, help='folder Rayman 3 PC (polski)')
    ap.add_argument('--hd', required=True, help='folder Rayman 3 X360 (rozpakowany pakiet)')
    ap.add_argument('-o', '--out', default=projekt.AUTO)
    ap.add_argument('--raport', default=projekt.RAPORT, help='plik z podglądem dopasowania (txt)')
    ap.add_argument('--poprawki', default=projekt.POPRAWKI, help='plik z ręcznymi poprawkami dopasowania')
    a = ap.parse_args()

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

if __name__ == '__main__':
    main()
