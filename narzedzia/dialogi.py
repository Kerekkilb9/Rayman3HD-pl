"""
dialogi.py - polskie nagrania z wersji PC jako pliki WAV, w postaci, którą przyjmuje port (część dubbing.py).

Każde nagranie z podziałem na języki (dialogi VD_..., okrzyki VO_...) ma w obu wersjach gry tę samą nazwę. W polskiej
wersji PC w miejscu angielskiego jest polskie. Same nagrania odczytuje ubi_adpcm.py.
"""
import array, glob, os, re, struct, sys

import ubi_adpcm

GLOSNOSC = 10 ** (2 / 20)   # HD ma nagrania z PC podniesione o 2 dB
TA_SAMA_DLUGOSC = 0.0015    # względna różnica
NAJKROTSZE, NAJDLUZSZE = 0.05, 60.0   # sekundy, ograniczenia portu


class Blad(Exception):
    pass


def folder_dzwieku(gra):
    """Folder ...World/Sound wersji PC (z bankami .hxc)."""
    for root, _, pliki in os.walk(gra):
        if os.path.basename(root).lower() == 'sound' and any(p.lower().endswith('.hxc') for p in pliki):
            return root
    raise Blad(f'w {gra} nie ma folderu Gamedatabin/World/Sound z plikami .hxc')


def czytaj_indeks(d):
    """Indeks banku .hxc: lista obiektów (id, offset, rozmiar, języki)."""
    io = struct.unpack_from('<I', d)[0]
    if d[io:io + 4] not in (b'INDX', b'XDNI'):
        raise Blad('nieznany plik .hxc')
    p, obiekty = io + 12, []
    for _ in range(struct.unpack_from('<I', d, io + 8)[0]):
        p += 4 + struct.unpack_from('<I', d, p)[0]                       # nazwa klasy
        oid = d[p:p + 8]
        off, size, _, laczy = struct.unpack_from('<IIII', d, p + 8)
        p += 24 + 8 * laczy
        ile, jezyki = struct.unpack_from('<I', d, p)[0], {}
        p += 4
        for _ in range(ile):
            jezyki[d[p:p + 4][::-1].decode('ascii', 'replace').strip()] = d[p + 8:p + 16]
            p += 16
        obiekty.append({'id': oid, 'off': off, 'size': size, 'jezyki': jezyki})
    return obiekty


def chunki_riff(b, start):
    """Części pliku RIFF zaczynającego się w b[start]: {nazwa: dane}."""
    out, p = {}, start + 12
    koniec = min(len(b), start + 8 + struct.unpack_from('<I', b, start + 4)[0])
    while p + 8 <= koniec:
        n = struct.unpack_from('<I', b, p + 4)[0]
        out.setdefault(b[p:p + 4], b[p + 8:p + 8 + n])
        p += 8 + n + (n & 1)
    return out


def nazwa_nagrania(ob):
    """Nazwa z obiektu ...WavResData: klasa, 2 liczby, nazwa (każdy napis z długością na początku)."""
    n = struct.unpack_from('<I', ob)[0]
    for p in range(4 + n, min(len(ob) - 8, 4 + n + 32)):
        d = struct.unpack_from('<I', ob, p)[0]
        if 3 < d < 64 and re.fullmatch(rb'[A-Za-z_][A-Za-z0-9_]*', ob[p + 4:p + 4 + d]):
            return ob[p + 4:p + 4 + d].decode()
    return None


def nagrania(folder, jezyk='en'):
    """Nagrania wersji PC: nazwa -> {hz, kanaly, kodek, plik, offset, rozmiar}"""
    dane, obiekty = {}, {}
    for plik in sorted(set(glob.glob(os.path.join(folder, '*.hxc')) + glob.glob(os.path.join(folder, '*.HXC')))):
        with open(plik, 'rb') as f:
            dane[plik] = f.read()
        for o in czytaj_indeks(dane[plik]):
            obiekty.setdefault(o['id'], (plik, o))
    pliki, out = {p.lower(): os.path.join(folder, p) for p in os.listdir(folder)}, {}
    for plik, o in obiekty.values():
        if jezyk not in o['jezyki']:
            continue
        nazwa = nazwa_nagrania(dane[plik][o['off']:o['off'] + o['size']])
        cel = obiekty.get(o['jezyki'][jezyk])
        if not nazwa or not cel:
            continue
        w = cel[1]
        ob = dane[cel[0]][w['off']:w['off'] + w['size']]
        r = ob.find(b'RIFF')
        zew = re.search(rb'DATA\.H[A-Z]{2}', ob[:max(r, 0)])           # nagranie leży w osobnym, dużym pliku
        ch = chunki_riff(ob, r) if r >= 0 else {}
        if not zew or b'datx' not in ch or b'fmt ' not in ch:
            continue
        kodek, kanaly, hz = struct.unpack_from('<HHI', ch[b'fmt '])
        rozmiar, offset = struct.unpack_from('<II', ch[b'datx'])
        plik_nagran = pliki.get(zew[0].decode().lower())
        if plik_nagran:
            out[nazwa] = {'hz': hz, 'kanaly': kanaly, 'kodek': kodek, 'plik': plik_nagran, 'offset': offset,
                          'rozmiar': rozmiar}
    return out


def wybierz(pc, hd):
    """Które nagrania podmienić. hd: nazwa -> długość w sekundach.
    Zwraca ([(nazwa, sekundy)], ile z nich ma inną długość niż w HD, [nazwy bez polskiego nagrania])."""
    # Nagrań o tej samej długości nie wolno pomijać: kilkanaście polskich kwestii ma długość angielskich co do milisekundy.
    # Reszta z nich to okrzyki wspólne dla wszystkich języków, a ich podmiana niczego nie zmienia.
    wybrane, inne, bez, otwarte = [], 0, [], {}
    for nazwa in sorted(hd):
        n = pc.get(nazwa)
        if not n or n['kanaly'] != 1 or n['kodek'] not in (1, 2):
            bez.append(nazwa)
            continue
        f = otwarte.get(n['plik']) or otwarte.setdefault(n['plik'], open(n['plik'], 'rb'))
        f.seek(n['offset'] + 4)
        sek = (struct.unpack('<I', f.read(4))[0] if n['kodek'] == 2 else n['rozmiar'] // 2) / n['hz']
        if NAJKROTSZE <= sek <= NAJDLUZSZE:   # krótsze to cisza
            wybrane.append((nazwa, sek))
            inne += abs(sek / hd[nazwa] - 1) >= TA_SAMA_DLUGOSC
    for f in otwarte.values():
        f.close()
    return wybrane, inne, bez


def zapisz_wav(n, plik):
    """Jedno nagranie jako WAV: 16 bitów, mono, głośność jak w HD."""
    with open(n['plik'], 'rb') as f:
        f.seek(n['offset'])
        d = f.read(n['rozmiar'])
    if n['kodek'] == 2:
        probki = ubi_adpcm.dekoduj(d)
    else:
        probki = array.array('h', d[:len(d) // 2 * 2])
        if sys.byteorder == 'big':
            probki.byteswap()
    a = array.array('h', [-32768 if v < -32768 else 32767 if v > 32767 else v
                          for v in (round(v * GLOSNOSC) for v in probki)])
    if sys.byteorder == 'big':
        a.byteswap()
    d = a.tobytes()
    with open(plik, 'wb') as f:
        f.write(b'RIFF' + struct.pack('<I', 36 + len(d)) + b'WAVEfmt ' +
                struct.pack('<IHHIIHH', 16, 1, 1, n['hz'], 2 * n['hz'], 2, 16) + b'data' + struct.pack('<I', len(d)) + d)
