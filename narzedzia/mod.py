#!/usr/bin/env python3
"""
mod.py - buduje polski mod tekstowy do Rayman 3 HD Recompiled (atlas czcionki z polskimi literami,
mod.json, pakowanie i walidacja narzędziem portu). Uruchamiaj przez:  py narzedzia\\r3pl.py zbuduj
"""
import argparse, csv, json, math, os, struct, subprocess, sys, zlib

# Nie zostawiaj plików .pyc (__pycache__) w folderze portu: wersja portable traktuje je jako obce pliki programu
sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import r3pl as projekt

# buduje polski mod tekstowy do Rayman 3 HD Recompiled.
#
# Co robi (wszystko lokalnie, z Twoich własnych plików - w skrypcie nie ma żadnych danych gry):
#   1. Eksportuje atlas czcionki gry (texts\typoray3) narzędziem portu (r3hd_mods.py texture-export).
#   2. Składa polskie litery (ą ć ę ł ń ś ź ż, Ć Ę Ł Ń Ś Ź Ż) z elementów tej samej czcionki:
#      litery bazowej + kreski z á/Á, kropki z i/Ä, ogonka (odbita cedylla z ç/Ç), kreski ł rysowanej
#      w grubości pnia litery. Rysuje je w komórkach nieużywanych znaków Latin-1 (patrz DAWCY).
#   3. Z arkusza tlumaczenie_pl.csv (r3pl.py dopasuj) robi nadpisania "text", podmieniając polskie
#      litery na znaki-dawców, i dodaje nadpisanie "texture" atlasu.
#   4. Pakuje moda narzędziem portu (r3hd_modkit.py pack) - ono sprawdza wszystko względem plików gry.
#
# Użycie (z folderu narzedzia):
#     py narzedzia\r3pl.py mod --port "C:\Recomp Library\rayman3-hd-recompiled"
#
# Wynik: folder wynik\mod_pl\ i plik wynik\rayman3-pl-<wersja>.zip -> w grze: Settings > Mods > Install .zip.
# Gra musi mieć ustawiony Game language = English (mod podmienia angielskie teksty).
#
# Uwaga: wynik\mod_pl\textures\typoray3_pl.png pochodzi z Twoich plików gry - nie publikuj go.
# Do dzielenia się modem udostępniaj skrypty, nie gotowy .zip.

# Nie zostawiaj plików .pyc (__pycache__) w folderze portu: wersja portable traktuje je jako obce pliki programu
# i odmawia startu (PORTABLE_DAMAGED: Unlisted program files).

# ---------------------------------------------------------------- czcionka gry
FONT_OFF = 0x2AF2          # FontRay w GAMEDATAbin/fix.lvl (wydanie x360-xbla-5841123F-v1)
FONT_SHA = "304e6f32e7f68b25065b5357c8fa880e72c0883b99c7f5d7f5bc6de6a9aae3e0"
ATLAS_ENTRY = "texts\\typoray3.dds"

# polska litera -> (znak-dawca Latin-1, przepis)
# przepis: (baza, znak, akcent-źródło)  znak: acute | dot | ogonek | stroke
DAWCY = {
    'ą': ('ÿ', 'a', 'ogonek'), 'ę': ('Ç', 'e', 'ogonek'), 'ć': ('ã', 'c', 'acute'),
    'ł': ('î', 'l', 'stroke'), 'ń': ('ñ', 'n', 'acute'), 'ś': ('ê', 's', 'acute'),
    'ź': ('â', 'z', 'acute'), 'ż': ('ä', 'z', 'dot'),
    'Ć': ('Ú', 'C', 'acute'), 'Ę': ('ß', 'E', 'ogonek'), 'Ł': ('Ý', 'L', 'stroke'),
    'Ń': ('Ñ', 'N', 'acute'), 'Ś': ('Ê', 'S', 'acute'), 'Ź': ('Û', 'Z', 'acute'),
    'Ż': ('Ü', 'Z', 'dot'),
}
# tekst z tym znacznikiem nie trafia do moda (zostaje angielski), builder go tylko wypisuje
ZNACZNIK = 'DO ZROBIENIA'
CISZA = '[CISZA]'   # napis do filmiku, który ma zniknąć (w dubbingu nikt tu nie mówi)
# znaki, których czcionka nie ma -> zamienniki
ZAMIENNIKI = {'„': '"', '”': '"', '“': '"', '’': "'", '‘': "'", '–': '-', '—': '-', '…': '...',
              ';': ',', '<': '(', '>': ')', '{': '(', '}': ')', '\u00a0': ' ', 'Ą': 'A'}


def font_records(fix: bytes):
    import hashlib
    blob = fix[FONT_OFF:FONT_OFF + 50 + 256 * 14]
    if hashlib.sha256(blob).hexdigest() != FONT_SHA:
        sys.exit('Czcionka w fix.lvl nie jest tą, dla której zrobiono ten skrypt (inne wydanie gry?)')
    recs = {}
    for c in range(256):
        x, y, h, w, ps, de, bm, df = struct.unpack_from('>5HhBB', blob, 50 + c * 14)
        if df:
            recs[c] = (x, y, w, h, de)
    return recs


# ---------------------------------------------------------------- PNG (RGBA 8-bit) bez zewnętrznych bibliotek
def read_png(data: bytes):
    assert data[:8] == b'\x89PNG\r\n\x1a\n', 'to nie jest PNG'
    pos, idat, w = 8, b'', 0
    while pos < len(data):
        ln, kind = struct.unpack_from('>I4s', data, pos)
        body = data[pos + 8:pos + 8 + ln]
        if kind == b'IHDR':
            w, h, bd, ct, _, _, il = struct.unpack('>IIBBBBB', body)
            assert bd == 8 and ct == 6 and il == 0, 'oczekiwano PNG RGBA 8-bit'
        elif kind == b'IDAT':
            idat += body
        pos += 12 + ln
    raw = zlib.decompress(idat)
    stride, bpp = w * 4, 4
    out = bytearray(h * stride)
    prev = bytearray(stride)
    i = 0
    for y in range(h):
        f = raw[i]; i += 1
        line = bytearray(raw[i:i + stride]); i += stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c; pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, h, out


def write_png(w, h, rgba) -> bytes:
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xFFFFFFFF)
    raw = b''.join(b'\0' + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


# ---------------------------------------------------------------- glify jako zbiory pikseli
# Glif = dict {(x, y): (r, g, b, a)}, x od lewej krawędzi komórki, y względem linii bazowej (ujemne = w górę).
class Atlas:
    def __init__(self, w, h, px, recs):
        self.w, self.h, self.px, self.recs = w, h, px, recs

    def glyph(self, ch):
        x0, y0, w, h, de = self.recs[ord(ch.encode('latin-1'))]
        base = h - de
        g = {}
        for r in range(h):
            for c in range(w):
                i = ((y0 + r) * self.w + x0 + c) * 4
                if self.px[i + 3]:
                    g[(c, r - base)] = tuple(self.px[i:i + 4])
        return g, w

    def paint(self, ch, g):
        """Czyści komórkę znaku-dawcy i rysuje w niej glif g. Zwraca liczbę uciętych pikseli."""
        x0, y0, w, h, de = self.recs[ord(ch.encode('latin-1'))]
        base = h - de
        for r in range(h):
            for c in range(w):
                i = ((y0 + r) * self.w + x0 + c) * 4
                self.px[i:i + 4] = b'\xff\xff\xff\x00'
        lost = 0
        for (x, y), v in g.items():
            r = y + base
            if 0 <= x < w and 0 <= r < h:
                i = ((y0 + r) * self.w + x0 + x) * 4
                self.px[i:i + 4] = bytes(v)
            elif v[3] > 40:
                lost += 1
        return lost


def bbox(g):
    xs = [p[0] for p in g]; ys = [p[1] for p in g]
    return min(xs), min(ys), max(xs), max(ys)


def shift(g, dx, dy):
    return {(x + dx, y + dy): v for (x, y), v in g.items()}


def union(*gs):
    out = {}
    for g in gs:
        for k, v in g.items():
            if k not in out or v[3] > out[k][3]:
                out[k] = v
    return out


def components_by_rows(g):
    """Dzieli glif na pasy wierszy rozdzielone pustym wierszem (od góry)."""
    rows = sorted({y for _, y in g})
    bands, cur = [], [rows[0]]
    for y in rows[1:]:
        if y == cur[-1] + 1: cur.append(y)
        else: bands.append(cur); cur = [y]
    bands.append(cur)
    return [{k: v for k, v in g.items() if k[1] in set(b)} for b in bands]


def strong(g, t=60):
    return {k: v for k, v in g.items() if v[3] >= t}


def mark_above(atlas, accented, plain):
    """Znak nad literą: górne pasy glifu z akcentem (np. á) + jego przesunięcie względem środka litery."""
    ga, _ = atlas.glyph(accented)
    bands = components_by_rows(strong(ga))
    mark_keys = set().union(*[set(b) for b in bands[:-1]]) if len(bands) > 1 else set()
    mark = {k: v for k, v in ga.items() if k in mark_keys or k[1] <= max(y for _, y in mark_keys)} if mark_keys else {}
    mark = {k: v for k, v in mark.items() if k[1] <= max(y for _, y in mark_keys)}
    letter = {k: v for k, v in ga.items() if k not in mark}
    mx0, _, mx1, _ = bbox(mark); lx0, _, lx1, _ = bbox(strong(letter))
    return mark, (mx0 + mx1) / 2 - (lx0 + lx1) / 2


def cedilla(atlas, ch):
    g, _ = atlas.glyph(ch)
    return {k: v for k, v in g.items() if k[1] >= 1}


def stroke(base, stem_cx, cy, half_len, slope, thick):
    """Ukośna kreska ł/Ł, wygładzona (supersampling 4x4), kolor z pnia litery."""
    col = max(base.values(), key=lambda v: v[3])[:3]
    x0, y0 = stem_cx - half_len, cy + half_len * slope
    x1, y1 = stem_cx + half_len, cy - half_len * slope
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    out = {}
    for py in range(int(min(y0, y1) - thick - 1), int(max(y0, y1) + thick + 2)):
        for px in range(int(x0 - thick - 1), int(x1 + thick + 2)):
            hit = 0
            for sy in range(4):
                for sx in range(4):
                    qx, qy = px + (sx + .5) / 4, py + (sy + .5) / 4
                    t = max(0, min(1, ((qx - x0) * dx + (qy - y0) * dy) / L2))
                    ex, ey = qx - (x0 + t * dx), qy - (y0 + t * dy)
                    if ex * ex + ey * ey <= (thick / 2) ** 2:
                        hit += 1
            if hit:
                out[(px, py)] = col + (round(255 * hit / 16),)
    return out


def compose(atlas, pl, base_ch, znak, max_desc=None):
    base, bw = atlas.glyph(base_ch)
    sb = strong(base)
    bx0, by0, bx1, by1 = bbox(sb)
    upper = base_ch.isupper()
    if znak == 'acute':
        mark, off = mark_above(atlas, 'Á' if upper else 'á', 'A' if upper else 'a')
        mx0, _, mx1, _ = bbox(mark)
        dx = round((bx0 + bx1) / 2 + off - (mx0 + mx1) / 2)
        # zachowaj odstęp akcentu od litery taki jak w á/Á
        ga, _ = atlas.glyph('A' if upper else 'a')
        dy = by0 - bbox(strong(ga))[1]
        g = union(base, shift(mark, dx, dy))
    elif znak == 'dot':
        if upper:
            ga, _ = atlas.glyph('Ä')
            bands = components_by_rows(strong(ga))
            dots = bands[0]
            mid = (bbox(dots)[0] + bbox(dots)[2]) / 2
            dot = {k: v for k, v in ga.items() if k[1] <= bbox(dots)[3] and k[0] < mid}
            ref = atlas.glyph('A')[0]
        else:
            gi, _ = atlas.glyph('i')
            bands = components_by_rows(strong(gi))
            dot = {k: v for k, v in gi.items() if k[1] <= bbox(bands[0])[3]}
            ref = atlas.glyph('a')[0]
        dy = by0 - bbox(strong(ref))[1]
        mx0, _, mx1, _ = bbox(dot)
        dx = round((bx0 + bx1) / 2 - (mx0 + mx1) / 2)
        g = union(base, shift(dot, dx, dy))
    elif znak == 'ogonek':
        ced = cedilla(atlas, 'Ç' if upper else 'ç')
        cx0, cy0, cx1, cy1 = bbox(ced)
        flip = {(cx0 + cx1 - x, y): v for (x, y), v in ced.items()}
        # ogonek pod prawą częścią litery
        dx = round(bx1 - (cx1 - cx0) - (cx0) - (1 if upper else 0))
        if pl in 'ęĘ':
            dx -= round((bx1 - bx0) * 0.25)
        dy = 0
        if max_desc is not None:
            sf = strong(flip)
            if sf and bbox(sf)[3] > max_desc - 1:
                dy = (max_desc - 1) - bbox(sf)[3]      # podciągnij ogonek, żeby zmieścił się w komórce
        g = union(base, shift(flip, dx, dy))
    elif znak == 'stroke':
        top_rows = [k for k in sb if k[1] <= by0 + 4]
        sx = sum(k[0] for k in top_rows) / len(top_rows) + .5
        stem_w = max(1, max(k[0] for k in top_rows) - min(k[0] for k in top_rows) + 1)
        cy = (by0 + by1) / 2 + (2 if upper else 1)
        g = union(base, stroke(base, sx, cy, 4.5 if not upper else 5.0, 0.55, stem_w * 0.75))
    return g, bw


def build_atlas(atlas_png, recs, preview=None):
    w, h, px = read_png(atlas_png)
    A = Atlas(w, h, px, recs)
    report = []
    glyphs = {}
    for pl, (donor, base_ch, znak) in DAWCY.items():
        dx0, dy0, dw, dh, dde = recs[ord(donor.encode('latin-1'))]
        g, bw = compose(A, pl, base_ch, znak, max_desc=dde)
        gx0, _, gx1, _ = bbox(strong(g))
        ink_w = gx1 - gx0 + 1
        # wyśrodkuj tusz w komórce dawcy, zachowując proporcję marginesów litery bazowej
        bx0, _, bx1, _ = bbox(strong(A.glyph(base_ch)[0]))
        left = bx0 * dw / bw if bw else 0
        ox = round(left) - bx0
        if gx0 + ox < 0: ox = -gx0
        if gx1 + ox >= dw: ox = dw - 1 - gx1
        glyphs[pl] = (donor, shift(g, ox, 0))
        report.append((pl, donor, ink_w, dw))
    lost_all = {}
    for pl, (donor, g) in glyphs.items():
        lost = A.paint(donor, g)
        if lost:
            lost_all[pl] = lost
    if preview:
        # podgląd: litery bazowe, polskie litery, na ciemnym tle, powiększone 3x
        sample = 'aąeęcćlłnńsśzźż AĄEĘCĆLŁNŃSŚZŹŻ'
        cells = []
        for ch in sample:
            if ch == ' ':
                cells.append(({}, 14)); continue
            code = DAWCY[ch][0] if ch in DAWCY else ('A' if ch == 'Ą' else ch)
            cells.append(A.glyph(code))
        W = sum(w for _, w in cells) + 20; H = 70; S = 3
        img = bytearray(b'\x28\x28\x5a\xff' * (W * S * H * S))
        xo = 10
        for g, gw in cells:
            for (x, y), v in g.items():
                yy = y + 50
                if 0 <= yy < H:
                    a = v[3] / 255
                    for sy in range(S):
                        for sx in range(S):
                            i = (((yy * S + sy) * W * S) + (xo + x) * S + sx) * 4
                            for k in range(3):
                                img[i + k] = round(img[i + k] * (1 - a) + v[k] * a)
            xo += gw
        open(preview, 'wb').write(write_png(W * S, H * S, img))
    return write_png(w, h, A.px), report, lost_all


# ---------------------------------------------------------------- tekst
def map_text(s):
    out = []
    for c in s:
        c = ZAMIENNIKI.get(c, c)
        if c in DAWCY:
            c = DAWCY[c][0]
        out.append(c)
    return ''.join(out)


def check_text(s, defined):
    bad = set()
    for c in s:
        o = ord(c)
        if c == '\\':
            continue
        if o > 255 or (0x80 <= o <= 0x9F) or o not in defined:
            bad.add(c)
    return bad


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
    ap.add_argument('--atlas', default=None, help='(test) gotowy PNG atlasu zamiast eksportu z gry')
    ap.add_argument('--fix', default=None, help='(test) ścieżka do fix.lvl zamiast danych portu')
    a = ap.parse_args(argv)
    a.zip = a.zip.replace('{wersja}', a.wersja)

    port = os.path.abspath(a.port)
    py = os.path.join(port, 'app', 'python', 'python.exe')
    if os.name != 'nt' or not os.path.exists(py):
        py = sys.executable
    tools = os.path.join(port, 'app', 'tools')
    fixp = a.fix or os.path.join(port, 'data', 'content', 'GAMEDATAbin', 'fix.lvl')
    recs = font_records(open(fixp, 'rb').read(0x8000))
    defined = set(recs)

    os.makedirs(os.path.join(a.out, 'textures'), exist_ok=True)
    atlas_path = a.atlas
    if not atlas_path:
        import tempfile
        atlas_path = os.path.join(tempfile.gettempdir(), 'r3hd_typoray3_oryginal.png')
        print('Eksport atlasu czcionki z gry...')
        r = subprocess.run([py, os.path.join(tools, 'r3hd_mods.py'), '--home', port, 'texture-export',
                            ATLAS_ENTRY, os.path.abspath(atlas_path)], capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit('texture-export nie powiódł się:\n' + r.stdout + r.stderr)

    png, report, lost = build_atlas(open(atlas_path, 'rb').read(), recs,
                                    preview=os.path.join(a.out, 'podglad_liter.png'))
    open(os.path.join(a.out, 'textures', 'typoray3_pl.png'), 'wb').write(png)
    if not a.atlas:
        try:
            os.remove(atlas_path)      # tymczasowy eksport z gry
        except OSError:
            pass
    print('Polskie litery w komórkach:', ' '.join(f'{pl}->{d}' for pl, d, _, _ in report))
    if lost:
        print('UWAGA: ucięte piksele (glif większy niż komórka):', lost)

    # teksty
    rows = list(csv.DictReader(open(a.csv, encoding='utf-8-sig'), delimiter=';'))
    overrides = [{'type': 'texture', 'entry': ATLAS_ENTRY, 'bundles': ['GAMEDATAbin/fix'],
                  'image': 'textures/typoray3_pl.png'}]
    # te same reguły slotu co w narzędziu portu (np. string musi zaczynać się po bajcie 0)
    fixdata = open(fixp, 'rb').read()
    try:
        sys.path.insert(0, tools)
        import bisect
        from pathlib import Path
        from r3hd_mods import text_slot, Refusal, text_refs, _pointed_inside
        refs = text_refs(Path(os.path.dirname(os.path.dirname(fixp))))
        inside = _pointed_inside(refs)
        locs = sorted(l for v in refs.values() for l in v)

        def pinned(lo, hi):
            """Jak w pack_compact: tekst, którego nie da się przenieść, musi zmieścić się w swoim slocie."""
            i = bisect.bisect_left(locs, lo - 3)
            return inside(lo, hi) or (i < len(locs) and locs[i] < hi) or not refs.get(lo)
    except Exception:
        text_slot, Refusal, pinned = None, Exception, lambda lo, hi: False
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
        if text_slot is not None:
            try:
                text_slot(fixdata, int(r['chave']))
            except Refusal as e:
                skipped.append((r['hd'], r['ingles'][:40], str(e)[:80]))
                continue
        txt = map_text(src)
        bad = check_text(txt, defined)
        if bad:
            problems.append((r['hd'], ''.join(sorted(bad)), src[:60]))
            for c in bad:
                txt = txt.replace(c, '?')
        off = int(r['chave'])
        if len(txt.encode('latin-1')) + 1 > int(r['bytes_orig']) and pinned(off, off + int(r['bytes_orig'])):
            za_dlugie.append((r['hd'], int(r['bytes_orig']) - 1, len(txt.encode('latin-1')), src[:60]))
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
        bad = check_text(txt, defined)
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
        'target': {'title_id': '5841123F', 'releases': ['x360-xbla-5841123F-v1'], 'min_port_version': '0.36.0'},
        'requires': [],
        'conflicts': [],
        'overrides': overrides,
    }
    with open(os.path.join(a.out, 'mod.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print('Zapisano', os.path.join(a.out, 'mod.json'))

    if a.bez_pakowania:
        return
    # podgląd nie może trafić do moda? .png jest dozwolony, ale nie jest potrzebny - przenieś obok
    pv = os.path.join(a.out, 'podglad_liter.png')
    if os.path.exists(pv):
        os.makedirs(projekt.ROBOCZE, exist_ok=True)
        import shutil
        shutil.move(pv, projekt.PODGLAD_LITER)   # move, nie replace: --out może być na innym dysku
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
