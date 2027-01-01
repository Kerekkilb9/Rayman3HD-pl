"""
filmy.py - spolszczone filmy (.bik), składane z Twoich własnych plików gry (część dubbing.py).

Obraz i pozostałe ścieżki zostają z wersji HD (Xbox 360), bez ponownej kompresji. Angielska ścieżka jest zastępowana
polską z wersji PC, przekodowaną na odmianę dźwięku, którą rozumie wersja HD (bink_audio.py).
"""
# Jak to działa. Oba wydania mają w tych filmach po 5 ścieżek językowych o tych samych numerach (id 1-5). W polskiej
# wersji PC pierwsza jest polska, w HD angielska, a cztery pozostałe są w obu takie same i równe co do milisekundy.
# Plik Bink (BIKi) to nagłówek, tabela pozycji klatek i klatki. Klatka = dla każdej ścieżki [długość u32][pakiet],
# potem obraz. Pakiet dźwięku zaczyna się od liczby bajtów po rozpakowaniu. PC ma 25 klatek/s, HD 30, ale pakiety
# dźwięku są w obu tej samej długości, więc wystarczy włożyć je w te klatki, w których HD miało angielskie. Samych
# pakietów z PC odtwarzacz HD nie rozumie (ciche harczenie), dlatego są przekodowane.
import os, struct

import bink_audio

FILMY = ('fact22', 'kna60', 'menu10', 'menu20', 'menu30', 'outro')  # te mają polski dubbing w wersji PC
SCIEZKA = 0  # polska w wersji PC, angielska w HD
WSPOLNE = 0x6000FFFF  # częstotliwość, 16 bitów, stereo
DCT = 0x10000000  # odmiana kompresji: ustawiona w HD, nie ma jej w PC
MAX_ROZNICA = 0.25  # sekundy między długością dźwięku na PC i w HD


class Blad(Exception):
    pass


class Bik:
    def __init__(self, plik):
        self.plik = plik
        with open(plik, 'rb') as f:
            self.b = b = f.read()
        if len(b) < 44 or b[:4] != b'BIKi':
            raise Blad(f'{plik}: to nie jest film Bink w wersji "BIKi"')
        self.pola = list(struct.unpack_from('<10I', b, 4))  # rozmiar-8, klatki, największa klatka, klatki, w, h, fps, /, flagi, ścieżki
        rozmiar, self.klatki, _, _, self.w, self.h, _, _, _, n = self.pola
        if rozmiar + 8 != len(b) or not 0 < n <= 16 or not 0 < self.klatki < 100000:
            raise Blad(f'{plik}: uszkodzony nagłówek')
        self.max_pcm = list(struct.unpack_from(f'<{n}I', b, 44))
        self.format = list(struct.unpack_from(f'<{n}I', b, 44 + 4 * n))  # częstotliwość i flagi
        self.id = list(struct.unpack_from(f'<{n}I', b, 44 + 8 * n))
        o = 44 + 12 * n
        tabela = struct.unpack_from(f'<{self.klatki + 1}I', b, o)
        self.kluczowe = [x & 1 for x in tabela]
        self.poz = [x & ~1 for x in tabela]
        if self.poz[0] != o + 4 * len(tabela) or self.poz[-1] != len(b) or any(
                p > q for p, q in zip(self.poz, self.poz[1:])):
            raise Blad(f'{plik}: uszkodzona tabela klatek')

    def klatka(self, i):
        """([pakiet dźwięku każdej ścieżki], obraz)"""
        o, koniec, dzwiek = self.poz[i], self.poz[i + 1], []
        for _ in self.id:
            n = struct.unpack_from('<I', self.b, o)[0]
            if o + 4 + n > koniec:
                raise Blad(f'{self.plik}: klatka {i} jest uszkodzona')
            dzwiek.append(self.b[o + 4:o + 4 + n])
            o += 4 + n
        return dzwiek, self.b[o:koniec]


def pcm(pakiet):
    """Liczba bajtów dźwięku po rozpakowaniu."""
    return struct.unpack_from('<I', pakiet)[0] if len(pakiet) >= 4 else 0


def przekoduj(pakiety, hz):
    """Pakiety z PC (RDFT) -> te same pakiety w odmianie z HD (DCT)."""
    odczyt, zapis = bink_audio.Odczyt(hz), bink_audio.Zapis(hz)
    if any(pcm(p) % zapis.bajty_bloku for p in pakiety[:-1]):  # ostatni zwykle jest krótszy
        raise Blad('pakiet dźwięku ma niepełny blok')
    probki = []
    for p in pakiety:
        probki += odczyt.pakiet(p)
    nowe, blok = [], 0
    for p in pakiety:
        ile = -(-pcm(p) // zapis.bajty_bloku)
        nowe.append(zapis.pakiet(probki, blok, ile, pcm(p)))
        blok += ile
    return nowe


def zloz(pc, hd):
    """Bajty filmu: obraz i ścieżki z hd, pierwsza ścieżka z pc."""
    s = SCIEZKA
    if pc.id != hd.id or len(hd.id) < 2:
        raise Blad(f'inne ścieżki językowe: PC {pc.id}, HD {hd.id}')
    if pc.format[s] & WSPOLNE != hd.format[s] & WSPOLNE:
        raise Blad(f'inny format dźwięku: PC {pc.format[s]:08x}, HD {hd.format[s]:08x}')
    if pc.format[s] & DCT or not hd.format[s] & DCT or not hd.format[s] & 0x20000000:
        raise Blad(f'nieznana odmiana dźwięku: PC {pc.format[s]:08x}, HD {hd.format[s]:08x}')
    polskie = [p for p in (pc.klatka(i)[0][s] for i in range(pc.klatki)) if pcm(p)]
    klatki = [hd.klatka(i) for i in range(hd.klatki)]
    bajty_s = (hd.format[s] & 0xFFFF) * (4 if hd.format[s] & 0x20000000 else 2)
    dl_pc = sum(map(pcm, polskie)) / bajty_s
    dl_hd = sum(pcm(k[0][s]) for k in klatki) / bajty_s
    if abs(dl_pc - dl_hd) > MAX_ROZNICA:
        raise Blad(f'dźwięk ma inną długość: PC {dl_pc:.2f} s, HD {dl_hd:.2f} s')

    # Polskie pakiety idą po kolei w te same klatki co angielskie. Dźwięk z PC bywa dłuższy o jeden pakiet (43 ms);
    # wtedy zajmuje dodatkowo ostatnią klatkę bez dźwięku, więc końcówka jest wczytywana odrobinę wcześniej.
    miejsca = [i for i, (d, _) in enumerate(klatki) if pcm(d[s])]
    wolne = [i for i, (d, _) in enumerate(klatki) if not pcm(d[s])]
    brakuje = len(polskie) - len(miejsca)
    if brakuje > len(wolne):
        raise Blad('za dużo pakietów dźwięku')
    if brakuje > 0:
        miejsca = sorted(miejsca + wolne[-brakuje:])
    polskie = przekoduj(polskie, hd.format[s] & 0xFFFF)
    nowe = [b''] * len(klatki)
    for i, pakiet in zip(miejsca, polskie):
        nowe[i] = pakiet

    tresc, poz = [], [hd.poz[0]]
    for (dzwiek, obraz), nowy in zip(klatki, nowe):
        dzwiek[s] = nowy
        k = b''.join(struct.pack('<I', len(d)) + d for d in dzwiek) + obraz
        if len(k) & 1:
            raise Blad('klatka o nieparzystej długości')
        tresc.append(k)
        poz.append(poz[-1] + len(k))
    pola = list(hd.pola)
    pola[0] = poz[-1] - 8
    pola[2] = max(map(len, tresc))
    maxy = list(hd.max_pcm)
    maxy[s] = max(maxy[s], pc.max_pcm[s])
    n = len(hd.id)
    glowa = (b'BIKi' + struct.pack('<10I', *pola) + struct.pack(f'<{n}I', *maxy) + struct.pack(f'<{n}I', *hd.format) +
             struct.pack(f'<{n}I', *hd.id) + struct.pack(f'<{len(poz)}I', *(p | k for p, k in zip(poz, hd.kluczowe))))
    assert len(glowa) == poz[0]
    return glowa + b''.join(tresc), dl_pc


def znajdz(folder, nazwa):
    """Plik nazwa.bik w folderze gry albo w jego podfolderze videos (wielkość liter bez znaczenia)."""
    foldery = [folder] + [os.path.join(folder, d) for d in os.listdir(folder) if d.lower() == 'videos']
    for f in reversed(foldery):
        for p in os.listdir(f):
            if p.lower() == nazwa + '.bik':
                return os.path.join(f, p)
    raise Blad(f'brak filmu {nazwa}.bik w {folder}')


def zrob(nazwa, folder_pc, folder_hd, out):
    """Jeden film do pliku out/nazwa.bik. Zwraca opis."""
    pc, hd = Bik(znajdz(folder_pc, nazwa)), Bik(znajdz(folder_hd, nazwa))
    dane, sekundy = zloz(pc, hd)
    with open(os.path.join(out, nazwa + '.bik'), 'wb') as f:
        f.write(dane)
    return f'{hd.w}x{hd.h}, {int(sekundy) // 60}:{int(sekundy) % 60:02d}, {len(dane) / 1e6:.1f} MB'
