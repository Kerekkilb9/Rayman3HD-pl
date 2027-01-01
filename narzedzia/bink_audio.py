"""
bink_audio.py - dźwięk Bink Audio w czystym Pythonie: odczyt odmiany z PC (RDFT) i zapis odmiany z Xboxa 360 (DCT).

Odtwarzacz w wersji HD rozumie tylko DCT, a filmy z PC mają RDFT. Bez danych gry i bez dodatkowych bibliotek.
Budowa bloku (obie odmiany): 2 współczynniki jako liczby zmiennoprzecinkowe, krok kwantyzacji każdego z 25 pasm, potem
współczynniki w grupach o wspólnej liczbie bitów. Bloki zachodzą na siebie na 1/16 długości (liniowe przejście).
"""
import math

PASMA_HZ = (100, 200, 300, 400, 510, 630, 770, 920, 1080, 1270, 1480, 1720, 2000, 2320, 2700, 3150, 3700, 4400, 5300,
            6400, 7700, 9500, 12000, 15500, 24500)
SERIE = (2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 32, 64)  # długości grup, w ósemkach współczynników
KROK = [math.exp(i * 0.15289164787221953823) for i in range(96)]
PROG = 1.0   # najmniejszy krok kwantyzacji
SZUM = 0.03  # błąd zaokrągleń względem głośności pasma (ok. -30 dB); mniejszy = większy plik; 0.03 daje rozmiar jak na PC


def pasma(dl, polowa_hz):
    n = 1
    while n < 25 and polowa_hz > PASMA_HZ[n - 1]:
        n += 1
    return [2] + [(PASMA_HZ[i - 1] * dl // polowa_hz) & ~1 for i in range(1, n)] + [dl]


# --------------------------------------------------------------------------------------------------- transformaty
_obroty = {}


def _w(n):
    if n not in _obroty:
        _obroty[n] = [complex(math.cos(2 * math.pi * k / n), -math.sin(2 * math.pi * k / n)) for k in range(n // 2)]
    return _obroty[n]


def fft(x):
    """FFT o długości 2^n (lista liczb zespolonych)."""
    n = len(x)
    if n == 4:
        a, b, c, d = x
        p, q, r, s = a + c, a - c, b + d, (b - d) * -1j
        return [p + r, q + s, p - r, q - s]
    if n == 2:
        return [x[0] + x[1], x[0] - x[1]]
    e = fft(x[0::2])
    o = [w * v for w, v in zip(_w(n), fft(x[1::2]))]
    return [a + b for a, b in zip(e, o)] + [a - b for a, b in zip(e, o)]


def rfft(x):
    """Widmo rzeczywistego sygnału, składowe 0..n/2."""
    n = len(x)
    h = n // 2
    z = fft([complex(a, b) for a, b in zip(x[0::2], x[1::2])])
    z.append(z[0])
    w = _w(n)
    wyn = [0.5 * (z[k] + (c := z[h - k].conjugate()) - 1j * w[k] * (z[k] - c)) for k in range(h)]
    wyn.append(complex(z[0].real - z[0].imag, 0.0))
    return wyn


def irfft_suma(re, im):
    """x[n] = re[0] + (-1)^n re[N/2] + 2 * suma po k (re[k] cos + im[k] sin)(2 pi k n / N), długość N = 2 * (len(re) - 1)."""
    h = len(re) - 1
    n = 2 * h
    w = _w(n)
    x = [complex(a, b) for a, b in zip(re, im)]          # X[k] = re + i im, x[n] = suma X[k] exp(-2 pi i k n / N)
    z = []
    for k in range(h):
        c = x[h - k].conjugate()
        z.append(x[k] + c + 1j * w[k] * (x[k] - c))
    y = fft(z)
    wyn = [0.0] * n
    wyn[0::2] = [v.real for v in y]
    wyn[1::2] = [v.imag for v in y]
    return wyn


_faza = {}


def dct2(x):
    """c[k] = suma x[n] cos(pi k (2n + 1) / (2N))."""
    n = len(x)
    if n not in _faza:
        _faza[n] = [complex(math.cos(math.pi * k / (2 * n)), -math.sin(math.pi * k / (2 * n))) for k in range(n)]
    f = rfft(x[0::2] + x[1::2][::-1])
    h = n // 2
    p = _faza[n]
    pol = [f[k] * p[k] for k in range(h + 1)]
    return [v.real for v in pol] + [-pol[n - k].imag for k in range(h + 1, n)]


# -------------------------------------------------------------------------------------------------------- odczyt
class Odczyt:
    """Dekoder RDFT (wersja PC), stereo. Kolejne pakiety -> próbki naprzemiennie L, P (float, zakres 16 bitów)."""

    def __init__(self, hz):
        self.dl = 4096 if hz >= 44100 else 2048 if hz >= 22050 else 1024
        self.zakladka = self.dl // 16
        self.pasma = pasma(self.dl, hz)  # stereo liczone jest jak jeden kanał o podwójnej częstotliwości
        self.skala = 1.0 / math.sqrt(self.dl)
        self.ogon = None

    def pakiet(self, p):
        bity = int.from_bytes(p[4:], 'little')
        razem, o, wyn = (len(p) - 4) * 8, 0, []
        ile = int.from_bytes(p[:4], 'little') // 2
        while len(wyn) < ile and o < razem:
            kawalek, o = self._blok(bity, o)
            wyn += kawalek
        return wyn[:ile]

    def _blok(self, bity, o):
        dl, granice = self.dl, self.pasma
        b = (bity >> o) & ((1 << (dl * 17 + 1024)) - 1)  # jeden blok, żeby przesunięcia były tanie
        start, o = o, 0
        c = [0.0] * dl
        for i in (0, 1):
            v = b >> o
            f = math.ldexp((v >> 5) & 0x7FFFFF, (v & 31) - 23)
            c[i] = -f if (v >> 28) & 1 else f
            o += 29
        kroki = []
        for _ in range(len(granice) - 1):
            kroki.append(KROK[min((b >> o) & 255, 95)])
            o += 8
        q = [k for k, (a, z) in zip(kroki, zip(granice, granice[1:])) for _ in range(z - a)]
        i = 2
        while i < dl:
            v = (b >> o) & 0x1FF
            if v & 1:
                j, v, o = i + SERIE[(v >> 1) & 15] * 8, v >> 5, o + 5
            else:
                j, v, o = i + 8, v >> 1, o + 1
            szer, o, j = v & 15, o + 4, min(j, dl)
            if szer:
                m = (1 << szer) - 1
                s = (b >> o) & ((1 << ((szer + 1) * (j - i))) - 1)
                n = 0
                for i in range(i, j):
                    v = (s >> n) & m
                    n += szer
                    if v:
                        c[i] = (-v if (s >> n) & 1 else v) * q[i - 2]
                        n += 1
                o += n
            i = j
        x = irfft_suma(c[0::2] + [c[1]], [0.0] + c[3::2] + [0.0])
        s = self.skala
        x = [v * s for v in x]
        z = self.zakladka
        if self.ogon:
            x[:z] = [(a * (z - i) + b * i) / z for i, (a, b) in enumerate(zip(self.ogon, x))]
        self.ogon = x[dl - z:]
        return x[:dl - z], start + ((o + 31) & ~31)


# --------------------------------------------------------------------------------------------------------- zapis
class Zapis:
    """Koder DCT (wersja HD), stereo. Wejście: cała ścieżka jako lista próbek L, P, L, P..."""

    def __init__(self, hz):
        self.dl = 2048 if hz >= 44100 else 1024 if hz >= 22050 else 512
        self.krok = self.dl - self.dl // 16          # nowych próbek na blok i kanał
        self.bajty_bloku = self.krok * 4             # po rozpakowaniu: 2 kanały po 16 bitów
        self.pasma = pasma(self.dl, (hz + 1) // 2)
        self.jedn = math.sqrt(self.dl)               # skala współczynników dekodera
        self.serie = {n: i for i, n in enumerate(SERIE)}

    def pakiet(self, probki, blok, ile, bajty):
        """Pakiet z bloków [blok, blok + ile); bajty = długość dźwięku po rozpakowaniu (ostatni blok może być ucięty)."""
        return bajty.to_bytes(4, 'little') + b''.join(self._blok(probki, blok + i) for i in range(ile))

    def _blok(self, probki, nr):
        a = nr * self.krok * 2
        okno = probki[a:a + self.dl * 2]
        okno += [0.0] * (self.dl * 2 - len(okno))
        bity, n = 0, 2  # blok zaczyna się od 2 nieużywanych bitów
        for kanal in (0, 1):
            v, ile = self._kanal(dct2(okno[kanal::2]))
            bity |= v << n
            n += ile
        return bity.to_bytes((n + 31) // 32 * 4, 'little')

    def _kanal(self, c):
        dl, granice = self.dl, self.pasma
        s = 1.0 / self.jedn
        c = [v * s for v in c]
        c[0] *= 0.5
        czesci = []  # (wartość, liczba bitów)
        for v in c[:2]:
            m, e = math.frexp(abs(v))
            m = int(m * (1 << 23))
            czesci.append((max(0, min(e, 31)) | (m if e >= 0 else m >> min(-e, 23)) << 5 | (v < 0) << 28, 29))
        q = [0, 0]
        for a, z in zip(granice, granice[1:]):
            p = c[a:z]
            k = 0
            if p:
                srednia = math.sqrt(sum(v * v for v in p) / len(p))
                # krok daje zadany błąd, ale nie mniejszy niż zaokrąglenie do 16 bitów; największa liczba musi się zmieścić
                cel = max(srednia * SZUM * 3.4641, PROG, max(map(abs, p)) / 32767)
                k = min(95, max(0, math.ceil(math.log(cel) / 0.15289164787221953823)))
                o = 1.0 / KROK[k]
                q += [int(v * o + 0.5) if v >= 0 else -int(0.5 - v * o) for v in p]
            czesci.append((k, 8))
        grupy = [q[i:i + 8] for i in range(2, dl, 8)]
        szer = [min(15, max(map(abs, g)).bit_length()) for g in grupy]
        i = 0
        while i < len(grupy):
            w, j = szer[i], i + 1
            while j < len(grupy) and szer[j] == w:
                j += 1
            seria = next((n for n in reversed(SERIE) if n <= j - i), 1)
            if seria > 1:
                czesci.append((1 | self.serie[seria] << 1 | w << 5, 9))
            else:
                czesci.append((w << 1, 5))
            if w:
                for g in grupy[i:i + seria]:
                    for v in g:
                        czesci.append((v, w + 1) if v > 0 else (-v | 1 << w, w + 1) if v else (0, w))
            i += seria
        # składanie po kawałku: długie liczby są w Pythonie wolne
        calosc, n, kawalek, m = 0, 0, 0, 0
        for v, ile in czesci:
            kawalek |= v << m
            m += ile
            if m > 512:
                calosc |= kawalek << n
                n += m
                kawalek = m = 0
        return calosc | kawalek << n, n + m
