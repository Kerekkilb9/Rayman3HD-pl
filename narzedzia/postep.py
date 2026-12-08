#!/usr/bin/env python3
"""
postep.py - liczy postęp tłumaczenia i wpisuje go do README.md (sekcja między znacznikami
<!-- POSTEP --> i <!-- /POSTEP -->, odznaka całkowitego postępu między <!-- ODZNAKA --> i <!-- /ODZNAKA -->).

Źródło: arkusze robocze do_przetlumaczenia.csv i tlumaczenia_z_PC.csv (albo ich kopie w robocze/).
Tekst liczy się jako przetłumaczony, gdy kolumna "polski" nie jest pusta i nie zawiera "DO ZROBIENIA".
Procent podawany jest od liczby tekstów i od liczby znaków angielskiego oryginału (dłuższe teksty ważą więcej).

Uruchamiany automatycznie przez zapisz_tlumaczenia.py; można też ręcznie:  py postep.py
"""
import csv, os, re, sys
from urllib.parse import quote
import projekt

README = projekt.README
ZNACZNIK = 'DO ZROBIENIA'
KATEGORIE = [            # (nazwa w README, funkcja: wiersz -> czy należy)
    ('Teksty z polskiej wersji PC', lambda r, plik: plik == 'pc'),
    ('Teksty dodane w HD', lambda r, plik: plik == 'hd' and r['kategoria'] == 'tylko_HD'),
    ('Dialogi w grze', lambda r, plik: plik == 'hd' and r['kategoria'] == 'dialog'),
    ('Napisy do filmików', lambda r, plik: plik == 'hd' and r['typ'] == 'subtitle'),
]


def znajdz(nazwa):
    p = os.path.join(projekt.ROBOCZE, nazwa)
    return p if os.path.exists(p) else None


def czytaj():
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


def policz():
    wiersze = czytaj()
    wyniki = []
    for nazwa, nalezy in KATEGORIE:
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
         'Aktualizowane przez `narzedzia/zapisz_tlumaczenia.py`.', '',
         '| Kategoria | Postęp | Teksty |', '|---|---|---|']
    for nazwa, ng, n, zg, z in wyniki + [razem]:
        pz = proc(zg, z)
        p = zapisz_svg(PLIKI.get(nazwa, nazwa), svg_pasek(pz))
        b = '**' if nazwa == 'Razem' else ''
        l.append(f'| {b}{nazwa}{b} | ![{pz:.1f}%]({p}) | {b}{ng}&nbsp;/&nbsp;{n}{b} |')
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


def main():
    wyniki, razem = policz()
    for nazwa, ng, n, zg, z in wyniki + [razem]:
        print(f'  {nazwa:30} {proc(zg, z):5.1f}%  {pasek(proc(zg, z))}  ({ng}/{n} tekstów)')
    if aktualizuj_readme(wyniki, razem):
        print('Zaktualizowano sekcję „Postęp” w README.md')


if __name__ == '__main__':
    main()
