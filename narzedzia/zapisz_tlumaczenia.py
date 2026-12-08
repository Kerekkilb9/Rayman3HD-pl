#!/usr/bin/env python3
"""
zapisz_tlumaczenia.py - zapisuje Twoje tłumaczenia z arkuszy roboczych do pliku repozytorium
tlumaczenie_wlasne.csv. Uruchom przed każdym commitem.

Plik repozytorium zawiera TYLKO Twoje teksty (klucz, typ, polski, hash slotu) - bez tekstów angielskich
i bez tekstów z polskiej wersji PC, bo te należą do Ubisoftu. Arkusze robocze (do_przetlumaczenia.csv,
tlumaczenia_z_PC.csv) każdy odtwarza u siebie z własnych plików gry: zbuduj.cmd.

Poprawki tekstów pochodzących z PC (tlumaczenia_z_PC.csv) też są zapisywane (kategoria poprawka_PC),
bo bez nich zmiana by przepadła - pamiętaj tylko, że zawierają tekst oparty na tłumaczeniu z PC.
"""
import csv, os, sys
import projekt

REPO = projekt.WLASNE
KOLUMNY = ['klucz', 'typ', 'miejsce', 'kategoria', 'polski', 'hash']


def czytaj(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig'), delimiter=';')) if os.path.exists(p) else []


def main():
    if not os.path.exists(projekt.BRAKUJACE):
        sys.exit('Brak robocze/do_przetlumaczenia.csv - najpierw uruchom zbuduj.cmd (albo przygotuj_do_tlumaczenia.py).')
    auto = {r['chave']: (r.get('pl_pad') or r['pl']) for r in czytaj(projekt.AUTO)}
    out = []
    for r in czytaj(projekt.BRAKUJACE):
        if r['polski'].strip():
            out.append({k: r[k] for k in KOLUMNY})
    poprawki = 0
    for r in czytaj(projekt.Z_PC):
        if r['polski'].strip() and r['polski'] != auto.get(r['klucz']):
            w = {k: r[k] for k in KOLUMNY}
            w['kategoria'] = 'poprawka_PC'
            out.append(w)
            poprawki += 1
    os.makedirs(projekt.TLUMACZENIE, exist_ok=True)
    with open(REPO, 'w', newline='', encoding='utf-8-sig') as f:
        wr = csv.DictWriter(f, fieldnames=KOLUMNY, delimiter=';', quoting=csv.QUOTE_ALL)
        wr.writeheader(); wr.writerows(out)
    print(f'Zapisano {len(out)} tłumaczeń do {projekt.wzgledna(REPO)}' + (f' (w tym {poprawki} poprawek tekstów z PC)' if poprawki else ''))
    try:                                # postęp w README (postep.py)
        import postep
        postep.main()
    except SystemExit:
        pass
    except Exception as e:
        print('Nie udało się zaktualizować postępu w README:', e)


if __name__ == '__main__':
    main()
