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

README = 'README.md'
ZNACZNIK = 'DO ZROBIENIA'
KATEGORIE = [            # (nazwa w README, funkcja: wiersz -> czy należy)
    ('Teksty z polskiej wersji PC', lambda r, plik: plik == 'pc'),
    ('Teksty dodane w HD', lambda r, plik: plik == 'hd' and r['kategoria'] == 'tylko_HD'),
    ('Dialogi w grze', lambda r, plik: plik == 'hd' and r['kategoria'] == 'dialog'),
    ('Napisy do filmików', lambda r, plik: plik == 'hd' and r['typ'] == 'subtitle'),
]


def znajdz(nazwa):
    for p in (nazwa, os.path.join('robocze', nazwa)):
        if os.path.exists(p):
            return p
    return None


def czytaj():
    out = []
    for nazwa, plik in (('tlumaczenia_z_PC.csv', 'pc'), ('do_przetlumaczenia.csv', 'hd')):
        p = znajdz(nazwa)
        if not p:
            sys.exit(f'Brak {nazwa} - najpierw uruchom zbuduj.cmd.')
        for r in csv.DictReader(open(p, encoding='utf-8-sig'), delimiter=';'):
            out.append((r, plik))
    return out


def gotowe(r):
    p = r['polski'].strip()
    return bool(p) and ZNACZNIK not in p.upper()


def dlugosc(r):
    return len(re.sub(r'\\(?:jc|l|z\d+:|c\d+:\d+:\d+:|hm\d+:|f\d:\s*[a-z0-9]?)', '', r['angielski']))


def kolor(pr):
    return ('brightgreen' if pr >= 100 else 'yellowgreen' if pr >= 75 else 'yellow' if pr >= 50
            else 'orange' if pr >= 25 else 'red')


def odznaka(etykieta, pr, styl='flat-square'):
    lab = quote(etykieta.replace('-', '--').replace('_', '__'))
    val = quote(f'{pr:.1f}%')
    return f'![{etykieta} {pr:.1f}%](https://img.shields.io/badge/{lab}-{val}-{kolor(pr)}?style={styl})'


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


def sekcja(wyniki, razem):
    l = ['<!-- POSTEP -->', '## Postęp', '',
         'Procent liczony od liczby znaków angielskiego oryginału (dłuższe teksty ważą więcej); '
         'w nawiasie – liczba tekstów. Aktualizowane przez `zapisz_tlumaczenia.py`.', '',
         '| Kategoria | Postęp | Znaki | Teksty |', '|---|---|---|---|']
    for nazwa, ng, n, zg, z in wyniki + [razem]:
        pz = proc(zg, z)
        b = '**' if nazwa == 'Razem' else ''
        l.append(f'| {b}{nazwa}{b} | {odznaka(nazwa, pz)} `{pasek(pz)}` | {b}{pz:.1f}%{b} '
                 f'({zg:,}/{z:,}) | {ng}/{n} ({proc(ng, n):.1f}%) |'.replace(',', ' '))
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
    oz = f'<!-- ODZNAKA -->{odznaka("Tłumaczenie", proc(razem[3], razem[4]), "for-the-badge")}<!-- /ODZNAKA -->'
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
        print(f'Zaktualizowano sekcję „Postęp” w {README}')


if __name__ == '__main__':
    main()
