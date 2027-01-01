"""
ubi_adpcm.py - odczyt Ubisoft ADPCM (mono, 4 i 6 bitów), formatu nagrań z wersji PC, w czystym Pythonie.

Przepisane z ubi_adpcm_decoder.c projektu vgmstream (https://vgmstream.org, licencja ISC):
Copyright (c) 2008-2025 Adam Gashlin, Fastelbja, Ronny Elfert, bnnm, Christopher Snowhill, NicknineTheEagle, bxaimc,
Thealexbarney, CyberBotX, EdnessP, et al. Permission to use, copy, modify, and distribute this software for any purpose
with or without fee is hereby granted, provided that the above copyright notice and this permission notice appear in all
copies. THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES.
Kodek rozpracowali: Zench, sigsegv, bnnm, Nicknine.
"""
import struct

T6_1 = (-100000000, -369, -245, -133, -33, 56, 135, 207, 275, 338, 395, 448, 499, 548, 593, 635, 676, 717, 755, 791,
        825, 858, 889, 919, 948, 975, 1003, 1029, 1054, 1078, 1103, 1132, 1800)
T6_2 = (1800, 1800, 1800, 2048, 3072, 4096, 5000, 5056, 5184, 5240, 6144, 6880, 9624, 12880, 14952, 18040, 20480,
        22920, 25600, 28040, 32560, 35840, 40960, 45832, 51200, 56320, 63488, 67704, 75776, 89088, 102400, 0, 0)
T4_1 = (-100000000, 8, 269, 425, 545, 645, 745, 850, -1082465976)
T4_2 = (-1536, 2314, 5243, 8192, 14336, 25354, 45445, 143626, 0)
DELTA = (1024, 1031, 1053, 1076, 1099, 1123, 1148, 1172, 1198, 1224, 1251, 1278, 1306, 1334, 1363, 1393, 1423, 1454,
         1485, 1518, 1551, 1584, 1619, 1654, 1690, 1726, 1764, 1802, 1841, 1881, 1922, 1964, 2007)


def s16(v):
    return ((v + 32768) & 65535) - 32768


def clamp16(v):
    return -32768 if v < -32768 else 32767 if v > 32767 else v


def _kody(d, ile, bity):
    """Kody zapisane od najstarszych bitów w słowach 32-bitowych little-endian."""
    slow = min(-(-ile * bity // 32), len(d) // 4)
    v = int.from_bytes(b''.join(d[i:i + 4][::-1] for i in range(0, 4 * slow, 4)), 'big')
    s = bin(v | 1 << 32 * slow)[3:]
    kody = [int(s[i:i + bity], 2) for i in range(0, min(ile * bity, 32 * slow // bity * bity), bity)]
    # ostatnie słowo bywa ucięte: za brakujące kody zero, czyli łagodne wyciszenie
    return kody + [7 if bity == 4 else 31] * (ile - len(kody))


def _delta(krok, ujemny):
    if krok < 256:
        return 0
    d = DELTA[(krok >> 3) & 31] << min((krok >> 8) & 255, 31)
    return (-d if ujemny else d) >> 10


def _bity6(kody, st, out):
    krok, h1, d1 = st['step1'], st['hist1'], st['delta1']
    for k in kody:
        k -= 31
        a = k if k >= 0 else -k
        d = _delta(T6_1[a] + krok, k < 0)
        krok = ((krok & 0xFFFF) * 246 + T6_2[a]) >> 8
        krok = 271 if krok < 271 else 2560 if krok > 2560 else krok
        h1 = s16(d + d1 + h1)
        d1 = s16(d)
        out.append(h1)
    st.update(step1=krok, hist1=h1, delta1=d1)


def _bity4(kody, st, out):
    z = lambda v: -1 if v < 0 else 1  # noqa: E731
    krok, n1, n2, c1, c2, h1, h2 = (st[k] for k in ('step1', 'next1', 'next2', 'coef1', 'coef2', 'hist1', 'hist2'))
    m1, m2, m3, m4, d1, d2, d3, d4, d5 = (st[k] for k in ('mod1', 'mod2', 'mod3', 'mod4', 'delta1', 'delta2', 'delta3',
                                                         'delta4', 'delta5'))
    for k in kody:
        k -= 7
        a = abs(k)
        d = _delta(T4_1[a] + krok, k < 0)
        krok = min(max(((krok & 0xFFFF) * 246 + T4_2[a]) >> 8, 271), 2560)
        n0 = s16((m1 * d1 + m2 * d2 + m3 * d3 + m4 * d4) >> 10)
        x = s16(d + n0 + ((c1 * h1 + c2 * h2) >> 10))
        c1n, c2n = c1 * 255, c2 * 254
        d = s16(d)
        if d + n0:
            s1 = z(d + n0) * z(d1 + n1)
            s2 = z(d + n0) * z(d2 + n2)
            r = s16(((s1 * 3072 + c1n) >> 6) & ~3)
            r = clamp16(clamp16(r + 30719) - 30719)
            r = clamp16(clamp16(r - 30720) + 30720)
            r = (s16(s2 * 1024) - s16(s1 * r)) * 2
            c1n += s1 * 3072
            c2n += r
        h2, h1 = h1, x
        c2 = max(-768, min(768, s16(c2n >> 8)))
        g = 960 - c2
        c1 = max(-g, min(g, s16(c1n >> 8)))
        n2, n1 = n1, n0
        d5, d4, d3, d2, d1 = d4, d3, d2, d1, d
        m4 = clamp16(m4 * 255 + 2048 * z(d1) * z(d5)) >> 8
        m3 = clamp16(m3 * 255 + 2048 * z(d1) * z(d4)) >> 8
        m2 = clamp16(m2 * 255 + 2048 * z(d1) * z(d3)) >> 8
        m1 = clamp16(m1 * 255 + 2048 * z(d1) * z(d2)) >> 8
        out.append(x)


def dekoduj(d):
    """Dane nagrania (od nagłówka kodeka) -> lista próbek 16-bitowych."""
    sygn, ile, podramki, ost, kodow, na_ramke, _, _, _, bity, _, kanaly = struct.unpack_from('<12I', d)
    if sygn != 8 or na_ramke != 2 or bity not in (4, 6) or not 0 < kodow <= 1536 or ost > 1536:
        raise ValueError('to nie jest Ubisoft ADPCM')
    if kanaly != 1:
        raise ValueError('nagranie stereo')
    out, p, nr = [], 0x30, 0
    while nr < podramki and p + 0x34 <= len(d):
        w = struct.unpack_from('<4i18h', d, p)
        st = dict(zip(('sygn', 'step1', 'next1', 'next2', 'coef1', 'coef2', '_', '_', 'mod1', 'mod2', 'mod3', 'mod4',
                       'hist1', 'hist2', '_', '_', 'delta1', 'delta2', 'delta3', 'delta4', 'delta5'), w))
        p += 0x34
        kody = []
        for i in (nr, nr + 1):
            n = kodow if i + 1 < podramki else ost if i + 1 == podramki else 0
            if n:
                kody += _kody(d[p:p + 4 * -(-n * bity // 32)], n, bity)
                p += bity * n // 8 + 1
        (_bity6 if bity == 6 else _bity4)(kody, st, out)
        nr += 2
    return out[:ile]
