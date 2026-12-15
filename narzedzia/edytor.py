#!/usr/bin/env python3
"""
edytor.py - edytor tłumaczeń w przeglądarce z odsłuchem dialogów: polskie nagrania z wersji PC
i angielskie z HD. Przy pierwszym uruchomieniu sam wyciąga nagrania (vgmstream: polskie, FFmpeg: angielskie).

    py narzedzia\\r3pl.py edytor              (--od-nowa: wyciągnij nagrania jeszcze raz)
"""
import argparse, concurrent.futures, csv, glob, http.server, json, os, re, shutil, struct, subprocess, sys
import threading, urllib.parse, wave, webbrowser

sys.dont_write_bytecode = True
import r3pl as projekt

NADPISZ = False                     # --od-nowa: konwertuj nagrania od nowa


# ====================================================================================================
# Wyciąganie nagrań dialogów (dawniej wyciagnij_dialogi.py)
# ====================================================================================================
# Polskie nagrania dialogów z wersji PC i angielskie z wersji HD - do odsłuchu w edytorze:
#   1. czyta banki dźwięku Hxaudio (PC: Gamedatabin/World/Sound/*.hxc, HD: .hxx) i znajduje kwestie dialogowe (VD_...),
#      np. VD_KN10_Ptz4_03_01 = poziom KN10, postać Ptz, dialog 4, kwestia 3, wariant 01 (w obu wersjach te same nazwy);
#   2. wycina polskie nagrania z Data.hst / Data.hos (polski dubbing jest w miejscu angielskiego) do
#      prywatne/dialogi_pl/surowe/ (kodek Ubisoft ADPCM) i zamienia je na WAV przez vgmstream (prywatne/dialogi_pl/wav/);
#   3. angielskie nagrania z HD (XMA w STREAM.H0x) dekoduje FFmpeg do prywatne/dialogi_pl/wav_en/
#      (vgmstream dekoduje je tylko do połowy);
#   4. zapisuje listę nagrań prywatne/dialogi_pl/kwestie.json dla edytora.
#
# Nagrania pochodzą z gry - folder prywatne/ jest w .gitignore i nie trafia do repozytorium.
# vgmstream: https://vgmstream.org (vgmstream-win64.zip) -> prywatne\vgmstream\; FFmpeg -> prywatne\ffmpeg\ albo PATH.

WYJSCIE = os.path.join(projekt.KATALOG, 'prywatne', 'dialogi_pl')


# ------------------------------------------------------------------ Hxaudio (.hxc, little-endian)
def czytaj_indeks(d, e='<'):
    """Indeks banku: lista obiektów (klasa, id, offset, rozmiar, linki, języki).
    e='<' dla PC (.hxc), '>' dla Xbox 360 (.hxx, wersja HD)."""
    io = struct.unpack_from(e + 'I', d, 0)[0]
    if d[io:io + 4] not in (b'INDX', b'XDNI'):
        raise ValueError('brak indeksu INDX')
    _, n = struct.unpack_from(e + 'II', d, io + 4)
    p = io + 12
    obiekty = []
    for _ in range(n):
        dl = struct.unpack_from(e + 'I', d, p)[0]; p += 4
        klasa = d[p:p + dl].decode('ascii'); p += dl
        oid = d[p:p + 8]; p += 8
        off, size, _unk, nl = struct.unpack_from(e + 'IIII', d, p); p += 16
        p += 8 * nl
        nj = struct.unpack_from(e + 'I', d, p)[0]; p += 4
        jezyki = {}
        for _ in range(nj):
            kod = (d[p:p + 4][::-1] if e == '<' else d[p:p + 4]).decode('ascii', 'replace').strip()
            jezyki[kod] = d[p + 8:p + 16]
            p += 16
        obiekty.append({'klasa': klasa, 'id': oid, 'off': off, 'size': size, 'jezyki': jezyki})
    return obiekty


def chunki_riff(b, start):
    """Chunki RIFF/WAVE zaczynającego się w b[start]: {nazwa: dane}."""
    out = {}
    p = start + 12
    koniec = min(len(b), start + 8 + struct.unpack_from('<I', b, start + 4)[0])
    while p + 8 <= koniec:
        nazwa = b[p:p + 4]
        dl = struct.unpack_from('<I', b, p + 4)[0]
        out.setdefault(nazwa, b[p + 8:p + 8 + dl])
        p += 8 + dl + (dl & 1)
    return out


def znajdz_kwestie(folder_dzwieku, jezyk):
    """Wszystkie kwestie dialogowe (nazwa VD_...) z danym językiem: nazwa -> opis nagrania."""
    obiekty, kwestie = {}, {}
    banki = sorted(glob.glob(os.path.join(folder_dzwieku, '*.hxc')) + glob.glob(os.path.join(folder_dzwieku, '*.HXC')))
    dane = {}
    for plik in banki:
        d = open(plik, 'rb').read()
        dane[plik] = d
        for o in czytaj_indeks(d):
            obiekty.setdefault(o['id'], (plik, o))
    for plik in banki:
        d = dane[plik]
        for o in (x for _, x in obiekty.values() if _ == plik):
            if o['klasa'] != 'CPCWavResData' or jezyk not in o['jezyki']:
                continue
            m = re.search(rb'(VD_[A-Za-z0-9_]+)', d[o['off']:o['off'] + o['size']])
            if not m or m.group(1).decode() in kwestie:
                continue
            nazwa = m.group(1).decode()
            cel = obiekty.get(o['jezyki'][jezyk])
            if not cel:
                print(f'  {nazwa}: brak nagrania w języku {jezyk}')
                continue
            cd, co = dane[cel[0]], cel[1]
            ob = cd[co['off']:co['off'] + co['size']]
            r = ob.find(b'RIFF')
            if r < 0:
                print(f'  {nazwa}: nieznany format nagrania')
                continue
            ch = chunki_riff(ob, r)
            zew = re.search(rb'DATA\.H[A-Z]{2}', ob[:r])
            if b'datx' in ch and zew:
                rozmiar, offset = struct.unpack_from('<II', ch[b'datx'], 0)
                zrodlo = (zew.group(0).decode(), offset, rozmiar)
            elif b'data' in ch:
                zrodlo = (None, ch[b'data'])
            else:
                print(f'  {nazwa}: brak danych nagrania')
                continue
            uuid = '%08x-%08x' % struct.unpack('<II', o['jezyki'][jezyk])    # tak vgmstream podaje id nagrania
            kwestie[nazwa] = {'nazwa': nazwa, 'bank': os.path.basename(plik), 'fmt': ch[b'fmt '], 'zrodlo': zrodlo,
                              'uuid': uuid}
    return kwestie


def znajdz_kwestie_hd(folder_hd, jezyk='en'):
    """Kwestie dialogowe z banków wersji HD (.hxx): nazwa -> bank i id nagrania angielskiego dla vgmstream."""
    kwestie = {}
    for plik in sorted(glob.glob(os.path.join(folder_hd, '*.hxx')) + glob.glob(os.path.join(folder_hd, '*.HXX'))):
        d = open(plik, 'rb').read()
        try:
            obiekty = czytaj_indeks(d, '>')
        except (ValueError, struct.error):
            continue
        po_id = {o['id']: o for o in obiekty}
        for o in obiekty:
            if not o['klasa'].endswith('WavResData') or jezyk not in o['jezyki']:
                continue
            m = re.search(rb'(VD_[A-Za-z0-9_]+)', d[o['off']:o['off'] + o['size']])
            if m and m.group(1).decode() not in kwestie:
                wid = o['jezyki'][jezyk]
                kwestie[m.group(1).decode()] = {'bank': os.path.basename(plik),
                                               'uuid': '%08x-%08x' % struct.unpack('>II', wid),
                                               'strumien': strumien_xma(d, po_id.get(wid))}
    return kwestie


def strumien_xma(d, o):
    """Położenie nagrania XMA w STREAM.H0x: (plik, offset, rozmiar) albo None (nagranie w innym miejscu)."""
    if not o or 'Stream' not in o['klasa']:
        return None
    ob = d[o['off']:o['off'] + o['size']]
    dl = struct.unpack_from('>I', ob, 0)[0]
    offset, rozmiar = struct.unpack_from('>II', ob, 4 + dl + 8)
    m = re.search(rb'STREAM\.H\d\d', ob)
    return (m.group(0).decode(), offset, rozmiar) if m else None


def znajdz_ffmpeg(podany):
    for p in ([podany] if podany else []) + [
            os.path.join(projekt.KATALOG, 'prywatne', 'ffmpeg', 'ffmpeg.exe'),
            os.path.join(projekt.KATALOG, 'prywatne', 'ffmpeg', 'bin', 'ffmpeg.exe'),
            shutil.which('ffmpeg'), shutil.which('ffmpeg.exe')]:
        if p and os.path.isfile(p) and (os.name == 'nt' or not p.lower().endswith('.exe')):
            return p
    return None


def dekoduj_xma(ffmpeg, folder_hd, strumien, cel):
    """Nagranie XMA z wersji HD -> WAV przez FFmpeg (opakowane w nagłówek XMA2; mono, 22050 Hz)."""
    nazwa, offset, rozmiar = strumien
    with open(plik_danych(folder_hd, nazwa), 'rb') as f:
        f.seek(offset)
        dane = f.read(rozmiar)
    ramki = sum(dane[i] >> 2 for i in range(0, len(dane), 2048))      # nagłówek pakietu XMA: liczba ramek
    probki = ramki * 512
    if not NADPISZ and os.path.exists(cel) and os.path.getsize(cel) > 44:
        try:                                # gotowy plik zostaje, chyba że jest ucięty (np. stary z vgmstream)
            with wave.open(cel) as w:
                if w.getnframes() >= 0.9 * probki:
                    return True, ''
        except (wave.Error, EOFError):
            pass
    ext = struct.pack('<HIIIIIIIBBH', 1, 4, probki, 0x10000, 0, probki, 0, 0, 0, 4, 1)
    fmt = struct.pack('<HHIIHHH', 0x166, 1, 22050, 44100, 2048, 16, len(ext)) + ext
    tresc = b'WAVE' + b'fmt ' + struct.pack('<I', len(fmt)) + fmt + b'data' + struct.pack('<I', len(dane)) + dane
    os.makedirs(os.path.dirname(cel), exist_ok=True)
    r = subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'wav', '-i', 'pipe:0',
                        '-ac', '1', cel], input=b'RIFF' + struct.pack('<I', len(tresc)) + tresc, capture_output=True)
    ok = r.returncode == 0 and os.path.exists(cel) and os.path.getsize(cel) > 44
    return ok, r.stderr.decode('utf-8', 'replace')[-300:]


def plik_danych(folder_dzwieku, nazwa):
    for f in os.listdir(folder_dzwieku):
        if f.lower() == nazwa.lower():
            return os.path.join(folder_dzwieku, f)
    raise FileNotFoundError(nazwa)


def zapisz_surowe(folder_dzwieku, kw, cel):
    """Nagranie jako RIFF/WAVE z oryginalnym nagłówkiem fmt (kodek Ubisoft ADPCM albo PCM)."""
    if kw['zrodlo'][0]:
        nazwa, offset, rozmiar = kw['zrodlo']
        with open(plik_danych(folder_dzwieku, nazwa), 'rb') as f:
            f.seek(offset)
            dane = f.read(rozmiar)
    else:
        dane = kw['zrodlo'][1]
    fmt = kw['fmt']
    tresc = b'WAVE' + b'fmt ' + struct.pack('<I', len(fmt)) + fmt + b'data' + struct.pack('<I', len(dane)) + dane
    os.makedirs(os.path.dirname(cel), exist_ok=True)
    with open(cel, 'wb') as f:
        f.write(b'RIFF' + struct.pack('<I', len(tresc)) + tresc)
    tag, kanaly, czest = struct.unpack_from('<HHI', fmt, 0)
    if tag == 1:
        probki = len(dane) // (2 * kanaly)
    else:                                   # Ubisoft ADPCM: liczba próbek w nagłówku danych
        probki = struct.unpack_from('<I', dane, 4)[0] if len(dane) >= 8 else 0
    return round(probki / czest, 1) if czest else 0


def znajdz_vgmstream(podany):
    for p in ([podany] if podany else []) + [
            os.path.join(projekt.KATALOG, 'prywatne', 'vgmstream', 'vgmstream-cli.exe'),
            os.path.join(projekt.KATALOG, 'prywatne', 'vgmstream', 'vgmstream-cli'),
            shutil.which('vgmstream-cli'), shutil.which('vgmstream-cli.exe')]:
        if p and os.path.isfile(p) and (os.name == 'nt' or not p.lower().endswith('.exe')):
            return p
    return None


def json_obiekty(tekst):
    """Wszystkie obiekty JSON z wyjścia vgmstream -I (jeden na podutwór)."""
    dec, out, i = json.JSONDecoder(), [], 0
    while True:
        i = tekst.find('{', i)
        if i < 0:
            return out
        try:
            o, j = dec.raw_decode(tekst, i)
            out.append(o)
            i = j
        except ValueError:
            i += 1


def nazwa_podutworu(o):
    si = o.get('streamInfo') or {}
    for k in ('name', 'streamName'):
        if isinstance(si, dict) and si.get(k):
            return str(si[k])
        if o.get(k):
            return str(o[k])
    return ''


def indeks_podutworu(o, domyslny):
    si = o.get('streamInfo') or {}
    return int(si.get('index') or domyslny) if isinstance(si, dict) else domyslny


def podutwory(vgm, bank, diag):
    """Lista (numer, nazwa) wszystkich podutworów banku według vgmstream."""
    r = subprocess.run([vgm, '-m', '-I', '-s', '1', '-S', '0', bank], capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    obj = json_obiekty(r.stdout)
    if len(obj) <= 1:                   # -S z -m nieobsługiwane: pytamy o każdy podutwór osobno
        total = 0
        if obj:
            si = obj[0].get('streamInfo') or {}
            total = int(si.get('total') or 0) if isinstance(si, dict) else 0
        obj = []
        for n in range(1, total + 1):
            r2 = subprocess.run([vgm, '-m', '-I', '-s', str(n), bank], capture_output=True, text=True,
                                encoding='utf-8', errors='replace')
            obj += json_obiekty(r2.stdout)[:1]
    out = [(indeks_podutworu(o, i + 1), nazwa_podutworu(o)) for i, o in enumerate(obj)]
    diag.append(f'== {os.path.basename(bank)}: {len(out)} podutworów, kod wyjścia {r.returncode}')
    if not out:
        diag.append('stdout: ' + r.stdout[:1500])
        diag.append('stderr: ' + r.stderr[:1500])
    else:
        diag.extend(f'  {i}: {n}' for i, n in out[:12])
    return out


def wybierz(podutw, nazwa, jezyk, uuid=None):
    """Numer podutworu z nagraniem: najpierw po id nagrania w wybranym języku (vgmstream: hx/N/<id>/DATA.HST/nazwa),
    potem po nazwie i kodzie języka."""
    if uuid:
        po_id = [i for i, n in podutw if '/' + uuid + '/' in n.lower()]
        if len(po_id) == 1:
            return po_id[0]
    kand = [(i, n) for i, n in podutw if re.search(r'(^|[^A-Za-z0-9_])' + re.escape(nazwa) + r'($|[^A-Za-z0-9_])', n)]
    if not kand:
        return None
    jez = [(i, n) for i, n in kand if re.search(r'(^|[^a-z])' + jezyk + r'($|[^a-z])', n.replace(nazwa, ''), re.I)]
    if len(jez) == 1:
        return jez[0][0]
    if len(kand) == 1:
        return kand[0][0]
    return None


def konwertuj_bank(vgm, bank, kwestie_banku, wav, jezyk, diag, prefiks='wav'):
    podutw = podutwory(vgm, bank, diag)
    wynik = {}
    for k in kwestie_banku:
        n = wybierz(podutw, k['nazwa'], jezyk, k.get('uuid'))
        if n is None:
            diag.append(f'  nie znaleziono podutworu dla {k["nazwa"]}')
            continue
        cel = os.path.join(wav, k['poziom'], k['nazwa'] + '.wav')
        os.makedirs(os.path.dirname(cel), exist_ok=True)
        if NADPISZ or not (os.path.exists(cel) and os.path.getsize(cel) > 44):     # pusty/uszkodzony plik robimy od nowa
            r = subprocess.run([vgm, '-i', '-s', str(n), '-o', cel, bank], capture_output=True, text=True,
                               encoding='utf-8', errors='replace')
            if r.returncode != 0 or not os.path.exists(cel) or os.path.getsize(cel) <= 44:
                diag.append(f'  błąd {k["nazwa"]} (podutwór {n}): {(r.stderr or r.stdout).strip()[-300:]}')
                continue
        wynik[k['nazwa']] = f"{prefiks}/{k['poziom']}/{k['nazwa']}.wav"
    return wynik


# ------------------------------------------------------------------ strona do odsłuchu






# ------------------------------------------------------------------ wyciagnij_main


def wyciagnij_main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pc', default=projekt.sciezka('PC'), help='folder polskiej wersji Rayman 3 PC (domyślnie z sciezki.cmd)')
    ap.add_argument('--port', default=projekt.sciezka('PORT'),
                    help='folder Rayman 3 HD Recompiled - z niego angielskie nagrania (domyślnie z sciezki.cmd)')
    ap.add_argument('--vgmstream', default=None, help='ścieżka do vgmstream-cli(.exe)')
    ap.add_argument('--ffmpeg', default=None, help='ścieżka do ffmpeg(.exe) - do angielskich nagrań z HD (XMA)')
    ap.add_argument('--jezyk', default='en', help='slot językowy z polskim dubbingiem (domyślnie en)')
    ap.add_argument('--od-nowa', action='store_true', help='przekonwertuj wszystkie nagrania od nowa')
    a = ap.parse_args(argv)
    global NADPISZ
    NADPISZ = a.od_nowa
    if not a.pc:
        sys.exit('Podaj --pc "folder Rayman 3 PC" (albo uruchom najpierw zbuduj.cmd, który zapamiętuje ścieżkę).')
    dzwiek = None
    for root, dirs, files in os.walk(a.pc):
        if os.path.basename(root).lower() == 'sound' and any(f.lower().endswith('.hxc') for f in files):
            dzwiek = root
            break
    if not dzwiek:
        sys.exit(f'Nie znaleziono folderu Sound z plikami .hxc w {a.pc}')

    print('Czytanie banków dźwięku...')
    kwestie = znajdz_kwestie(dzwiek, a.jezyk)
    print(f'Kwestii dialogowych: {len(kwestie)}')

    surowe = os.path.join(WYJSCIE, 'surowe')
    wav = os.path.join(WYJSCIE, 'wav')
    lista = []
    def poziom_kwestii(n):              # VD_KN10_... -> KN10, VD_GENE_... -> GENE (kwestie ogólne), reszta -> INNE
        t = n.split('_')[1]
        return t if re.fullmatch(r'[A-Z]{2}\d\d|GENE', t) else 'INNE'

    for nazwa in sorted(kwestie, key=lambda n: (poziom_kwestii(n) in ('GENE', 'INNE'), poziom_kwestii(n), n)):
        kw = kwestie[nazwa]
        poziom = poziom_kwestii(nazwa)
        sciezka = os.path.join(surowe, poziom, nazwa + '.wav')
        sek = zapisz_surowe(dzwiek, kw, sciezka)
        lista.append({'nazwa': nazwa, 'poziom': poziom, 'bank': kw['bank'], 'sek': sek, 'surowy': sciezka,
                      'uuid': kw['uuid']})
    print(f'Zapisano nagrania (Ubisoft ADPCM) do {projekt.wzgledna(surowe)}')

    vgm = znajdz_vgmstream(a.vgmstream)
    ffmpeg = znajdz_ffmpeg(a.ffmpeg)
    plik_diag = os.path.join(WYJSCIE, 'vgmstream_diag.txt')
    diag_txt = []
    wav = os.path.join(WYJSCIE, 'wav')
    if vgm:
        print(f'Polskie nagrania -> WAV przez vgmstream ({vgm})...')
        banki = {}
        for k in lista:
            banki.setdefault(k['bank'], []).append(k)
        diagi = {b: [] for b in banki}
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            prace = [ex.submit(konwertuj_bank, vgm, os.path.join(dzwiek, b), ks, wav, a.jezyk, diagi[b])
                     for b, ks in banki.items()]
            for f in concurrent.futures.as_completed(prace):
                f.result()
        for b in sorted(diagi):
            diag_txt += diagi[b]
    for k in lista:                         # gotowe pliki (także z poprzednich uruchomień)
        p = os.path.join(wav, k['poziom'], k['nazwa'] + '.wav')
        if os.path.exists(p) and os.path.getsize(p) > 44:
            k['wav'] = f"wav/{k['poziom']}/{k['nazwa']}.wav"
    print(f'Polskich nagrań WAV: {sum(1 for k in lista if "wav" in k)} / {len(lista)}')
    if not vgm and not any('wav' in k for k in lista):
        print('Nie znaleziono vgmstream-cli - pobierz vgmstream-win64.zip z https://vgmstream.org\n'
              'i rozpakuj do prywatne\\vgmstream\\, potem uruchom skrypt ponownie.')

    # angielskie nagrania tych samych kwestii z wersji HD (te same nazwy VD_...)
    folder_hd = None
    if a.port:
        for root, dirs, files in os.walk(os.path.join(a.port, 'data')):
            if os.path.basename(root).lower() == 'sound' and any(f.lower().endswith('.hxx') for f in files):
                folder_hd = root
                break
    if folder_hd:
        hd = znajdz_kwestie_hd(folder_hd)
        po_nazwie = {k['nazwa']: k for k in lista}
        for nazwa in hd:                    # kwestie, których nie ma w wersji PC, też dostają wiersz
            if nazwa not in po_nazwie:
                k = {'nazwa': nazwa, 'poziom': poziom_kwestii(nazwa), 'bank': '', 'sek': 0}
                lista.append(k); po_nazwie[nazwa] = k
        wav_en = os.path.join(WYJSCIE, 'wav_en')
        if ffmpeg:
            # vgmstream dekoduje te nagrania XMA tylko do połowy - FFmpeg odczytuje je w całości
            print(f'Angielskie nagrania z wersji HD -> WAV przez FFmpeg ({ffmpeg})...')
            with concurrent.futures.ThreadPoolExecutor(4) as ex:
                prace = {ex.submit(dekoduj_xma, ffmpeg, folder_hd, v['strumien'],
                                   os.path.join(wav_en, po_nazwie[n]['poziom'], n + '.wav')): n
                         for n, v in hd.items() if v['strumien']}
                for f in concurrent.futures.as_completed(prace):
                    ok, msg = f.result()
                    if not ok:
                        diag_txt.append(f'  ffmpeg {prace[f]}: {msg}')
            brak = [n for n, v in hd.items() if not v['strumien']]
            if brak:
                diag_txt.append('  bez strumienia XMA (pominięte): ' + ', '.join(brak))
        elif vgm:
            print('Uwaga: brak FFmpeg - angielskie nagrania przez vgmstream będą ucięte w połowie.\n'
                  'Pobierz FFmpeg dla Windows i rozpakuj do prywatne\\ffmpeg\\ (albo podaj --ffmpeg).')
            banki_hd = {}
            for n, v in hd.items():
                banki_hd.setdefault(v['bank'], []).append({'nazwa': n, 'poziom': po_nazwie[n]['poziom'],
                                                           'uuid': v['uuid']})
            for b, ks in banki_hd.items():
                konwertuj_bank(vgm, os.path.join(folder_hd, b), ks, wav_en, 'en', diag_txt, 'wav_en')
        for k in lista:
            p = os.path.join(wav_en, k['poziom'], k['nazwa'] + '.wav')
            if os.path.exists(p) and os.path.getsize(p) > 44:
                k['wav_en'] = f"wav_en/{k['poziom']}/{k['nazwa']}.wav"
        lista.sort(key=lambda k: (k['poziom'] in ('GENE', 'INNE'), k['poziom'], k['nazwa']))
        print(f'Angielskich nagrań WAV: {sum(1 for k in lista if "wav_en" in k)} / {len(hd)}')
    else:
        print('Nie znaleziono banków dźwięku wersji HD (podaj --port "folder Rayman 3 HD Recompiled") - '
              'bez angielskich nagrań.')
    with open(plik_diag, 'w', encoding='utf-8') as f:
        f.write('\n'.join(diag_txt) + '\n')

    for k in lista:
        k.pop('surowy', None); k.pop('uuid', None)
    with open(os.path.join(WYJSCIE, 'kwestie.json'), 'w', encoding='utf-8') as f:   # dla narzedzia/edytor.py
        json.dump(lista, f, ensure_ascii=False)
    print(f'Lista nagrań: {projekt.wzgledna(os.path.join(WYJSCIE, "kwestie.json"))}')


# ====================================================================================================
# Edytor w przeglądarce
# ====================================================================================================
# Uruchamia mały serwer tylko na Twoim komputerze (http://127.0.0.1:8765, z zewnątrz niedostępny) i otwiera
# przeglądarkę. Po prawej są teksty z robocze/do_przetlumaczenia.csv: piszesz polski tekst pod angielskim, zapis do
# pliku następuje po wyjściu z pola (Tab / Ctrl+Enter: zapis i następny tekst). Po lewej nagrania PL i EN.
# Zamykasz: Ctrl+C w oknie PowerShell.
#
# Nie edytuj w tym samym czasie robocze/do_przetlumaczenia.csv w Notepad++ - edytor przy każdym zapisie
# wczytuje plik od nowa i zmienia tylko jeden wiersz, ale Notepad++ mógłby potem nadpisać plik starą wersją.
# Przed commitem jak zwykle: py narzedzia\r3pl.py zapisz

KWESTIE = os.path.join(projekt.KATALOG, 'prywatne', 'dialogi_pl', 'kwestie.json')
WAV = os.path.join(projekt.KATALOG, 'prywatne', 'dialogi_pl', 'wav')
blokada = threading.Lock()


def czytaj_arkusz():
    with open(projekt.BRAKUJACE, encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f, delimiter=';')
        return r.fieldnames, list(r)


def zapisz_wiersz(klucz, polski):
    with blokada:
        pola, wiersze = czytaj_arkusz()
        for w in wiersze:
            if w['klucz'] == klucz:
                w['polski'] = polski
                break
        else:
            return False
        tmp = projekt.BRAKUJACE + '.tmp'
        with open(tmp, 'w', encoding='utf-8-sig', newline='') as f:
            wr = csv.DictWriter(f, fieldnames=pola, delimiter=';', quoting=csv.QUOTE_ALL)
            wr.writeheader(); wr.writerows(wiersze)
        os.replace(tmp, projekt.BRAKUJACE)
        return True


def dane():
    _, wiersze = czytaj_arkusz()
    kw = json.load(open(KWESTIE, encoding='utf-8')) if os.path.exists(KWESTIE) else []
    for k in kw:
        for pole in ('wav', 'wav_en'):
            if pole in k:
                k[pole] = '/' + k[pole]
    return {'kwestie': kw, 'wiersze': [
        {'klucz': w['klucz'], 'a': w['miejsce'] if w['typ'] == 'text' else w['kategoria'].replace('film_', 'film ')
         + ' ' + w['miejsce'], 'kat': w['kategoria'], 'en': w['angielski'], 'pl': w['polski'],
         'limit': w['limit_bajtow']} for w in wiersze]}


STRONA = r'''<!DOCTYPE html>
<html lang="pl"><head><meta charset="utf-8"><title>Rayman 3 PL - edytor</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;color:#222;background:#fafafa}
header{padding:8px 16px;background:#2d3e50;color:#fff;display:flex;gap:16px;align-items:center}
header small{opacity:.8}
edytor_main{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);height:calc(100vh - 44px)}
section{overflow:auto;padding:8px 16px}
h2{font-size:15px;margin:14px 0 4px}
.k{display:grid;grid-template-columns:22px 50px 50px 190px 42px;gap:6px;align-items:center;padding:2px 0;border-bottom:1px solid #eee}
.k button{width:48px;height:22px;padding:0;cursor:pointer;font-size:12px}.k button.gra{background:#2d3e50;color:#fff}
.k.z{opacity:.45} .k code{font-size:12px}
.pasek{position:sticky;top:-8px;background:#fafafa;padding:6px 0;display:flex;gap:8px;flex-wrap:wrap;align-items:center;z-index:1}
.strony{display:flex;gap:4px;flex-wrap:wrap;align-items:center;font-size:13px;margin:6px 0}
.strony button{min-width:30px;height:26px;cursor:pointer;border:1px solid #bbb;background:#fff;border-radius:4px}
.strony button.akt{background:#2d3e50;color:#fff;border-color:#2d3e50}.strony button:disabled{opacity:.4;cursor:default}
#szukaj{flex:1;min-width:200px;font-size:15px;padding:5px}
.d{padding:6px 0;border-bottom:1px solid #e4e4e4}
.d .pl{font-size:14px;padding:5px;margin-top:3px;border:1px dashed #ccc;border-radius:4px;cursor:text;min-height:18px;white-space:pre-wrap}
.d .pl.pusty{color:#999} .d .pl:hover{border-color:#2d3e50;background:#fff}
.d .en{font-size:14px} .d b{color:#2d3e50;margin-right:8px}
textarea{width:100%;box-sizing:border-box;font:14px/1.4 system-ui,sans-serif;padding:4px;margin-top:3px;resize:vertical;min-height:32px;border:1px solid #bbb;border-radius:4px}
textarea.zm{border-color:#c90;background:#fffbe6}
.inf{font-size:12px;color:#666;display:flex;gap:10px} .inf .zle{color:#b00} .inf .ok{color:#2a7a2a}
</style></head><body>
<header><b>Rayman 3 PL - edytor</b><small id="stan"></small></header>
<edytor_main>
<section><div class="pasek">Poziom: <select id="poziom"><option value="">wszystkie</option></select>
<label><input type="checkbox" id="ukryj"> ukryj przepisane</label></div><div id="kwestie"></div></section>
<section><div class="pasek"><input id="szukaj" placeholder="Szukaj (angielski, polski albo numer A)…">
<select id="kat"><option value="">wszystkie kategorie</option><option value="dialog">dialogi</option><option value="tylko_HD">teksty HD</option><option value="film">napisy do filmów</option></select>
<label><input type="checkbox" id="puste"> tylko nieprzetłumaczone</label></div><div id="lista"></div></section>
</edytor_main>
<script>
let KW=[],W=[];const gracz=new Audio();let grajacy=null;
function graj(src,btn){if(grajacy===btn&&!gracz.paused){gracz.pause();return}
 if(grajacy){grajacy.className='';grajacy.textContent=grajacy.dataset.et}gracz.src=src;gracz.play();grajacy=btn;btn.className='gra';btn.textContent='■ '+btn.dataset.j}
gracz.onpause=gracz.onended=()=>{if(grajacy){grajacy.className='';grajacy.textContent=grajacy.dataset.et}};
function przycisk(src,j){if(!src){const s=document.createElement('span');s.textContent='–';s.title='brak nagrania '+j;return s}
 const b=document.createElement('button');b.dataset.j=j;b.dataset.et='▶ '+j;b.textContent=b.dataset.et;
 b.title=(j==='PL'?'polskie nagranie (PC)':'angielskie nagranie (HD)')+' - odtwórz / zatrzymaj';b.onclick=()=>graj(src,b);return b}
let zrobione={};try{zrobione=JSON.parse(localStorage.getItem('r3pl_zrobione')||'{}')}catch(e){}
function zap(){try{localStorage.setItem('r3pl_zrobione',JSON.stringify(zrobione))}catch(e){}}
const $=id=>document.getElementById(id);
function rysujKwestie(){const box=$('kwestie');box.innerHTML='';const p=$('poziom').value,uk=$('ukryj').checked;let ost='';
 if(!KW.length){box.textContent='Brak nagrań - uruchom edytor z --od-nowa (potrzebne vgmstream i FFmpeg)';return}
 for(const k of KW){if(p&&k.poziom!==p)continue;if(uk&&zrobione[k.nazwa])continue;
  if(k.poziom!==ost){const h=document.createElement('h2');h.textContent=k.poziom;box.appendChild(h);ost=k.poziom}
  const r=document.createElement('div');r.className='k'+(zrobione[k.nazwa]?' z':'');
  const c=document.createElement('input');c.type='checkbox';c.checked=!!zrobione[k.nazwa];c.title='przepisane';
  c.onchange=()=>{if(c.checked)zrobione[k.nazwa]=1;else delete zrobione[k.nazwa];zap();r.className='k'+(c.checked?' z':'')};
  const n=document.createElement('code');n.textContent=k.nazwa.slice(3);
  const t=document.createElement('span');t.textContent=k.sek?k.sek+' s':'';
  r.append(c,przycisk(k.wav,'PL'),przycisk(k.wav_en,'EN'),n,t);box.appendChild(r)}}
function uwagi(w,tx){const s=[];const pl=tx;
 if(w.limit&&pl.length>+w.limit)s.push(['zle','za długi: '+pl.length+' / '+w.limit]);
 else s.push(['',pl.length+(w.limit?' / '+w.limit:'')+' znaków']);
 if(/[;<>{}]/.test(pl))s.push(['zle','niedozwolony znak ; < > { }']);
 if(/Ą/.test(pl))s.push(['zle','Ą zamieni się w A']);
 if(/\\l /.test(pl))s.push(['zle','spacja po \\l']);
 const kod=x=>(x.match(/\\(f1:|jc|l|z|c|hm)/g)||[]).filter(k=>k!=='\\l').sort().join();
 if(pl&&kod(pl)!==kod(w.en))s.push(['zle','inne kody sterujące niż w angielskim']);
 return s}
function rysujInfo(el,w,tx){el.innerHTML='';for(const[c,t]of uwagi(w,tx)){const s=document.createElement('span');s.className=c;s.textContent=t;el.appendChild(s)}}
async function zapisz(w,ta,info){if(ta.value===w.pl)return;const nowy=ta.value;
 const r=await fetch('/api/zapisz',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({klucz:w.klucz,polski:nowy})});
 const j=await r.json().catch(()=>({ok:false}));
 if(j.ok){w.pl=nowy;ta.className='';const s=document.createElement('span');s.className='ok';s.textContent='zapisano';info.appendChild(s);licz()}
 else{const s=document.createElement('span');s.className='zle';s.textContent='BŁĄD ZAPISU: '+(j.blad||r.status);info.appendChild(s)}}
function gotowy(w){return w.pl.trim()&&!/DO ZROBIENIA/i.test(w.pl)}
function licz(){const g=W.filter(gotowy).length;$('stan').textContent=g+' / '+W.length+' tekstów w arkuszu ma polski tekst · zapis od razu do robocze/do_przetlumaczenia.csv'}
const NA_STRONE=150;let strona=1;try{strona=+localStorage.getItem('r3pl_strona')||1}catch(e){}
function przefiltruj(){const q=$('szukaj').value.trim().toLowerCase(),kat=$('kat').value,pu=$('puste').checked;
 return W.filter(w=>!(kat&&!(kat==='film'?w.kat.startsWith('film'):w.kat===kat))&&!(pu&&gotowy(w))&&
  !(q&&!(w.a.toLowerCase()===q||w.en.toLowerCase().includes(q)||w.pl.toLowerCase().includes(q))))}
function pager(n,ile){const p=document.createElement('div');p.className='strony';
 const btn=(t,nr,akt,dis)=>{const b=document.createElement('button');b.textContent=t;if(akt)b.className='akt';b.disabled=!!dis;
  b.onclick=()=>{strona=nr;try{localStorage.setItem('r3pl_strona',strona)}catch(e){}rysujListe();$('lista').parentElement.scrollTop=0};p.appendChild(b)};
 btn('‹',strona-1,0,strona<=1);for(let i=1;i<=ile;i++)btn(String(i),i,i===strona);btn('›',strona+1,0,strona>=ile);
 const s=document.createElement('span');s.textContent=' strona '+strona+' z '+ile+' · teksty '+((strona-1)*NA_STRONE+1)+'–'+Math.min(strona*NA_STRONE,n)+' z '+n;p.appendChild(s);return p}
function rysujListe(){const box=$('lista');box.innerHTML='';const lista=przefiltruj(),ile=Math.max(1,Math.ceil(lista.length/NA_STRONE));
 if(strona>ile)strona=ile;if(strona<1)strona=1;box.appendChild(pager(lista.length,ile));
 for(const w of lista.slice((strona-1)*NA_STRONE,strona*NA_STRONE)){
  const d=document.createElement('div');d.className='d';
  const e=document.createElement('div');e.className='en';const b=document.createElement('b');b.textContent=w.a;e.append(b,document.createTextNode(w.en));
  const pl=document.createElement('div');pokazPl(pl,w);
  const info=document.createElement('div');info.className='inf';rysujInfo(info,w,w.pl);
  pl.onclick=()=>edytuj(w,d,pl,info);d.append(e,pl,info);box.appendChild(d)}
 box.appendChild(pager(lista.length,ile))}
function pokazPl(el,w){el.className='pl'+(w.pl?'':' pusty');el.textContent=w.pl||'kliknij, aby wpisać tłumaczenie'}
// jedno pole edycji naraz: kliknięty tekst zamienia się w pole, po wyjściu z pola zapis i powrót do zwykłego tekstu
function edytuj(w,d,pl,info){const ta=document.createElement('textarea');ta.value=w.pl;ta.spellcheck=true;ta.lang='pl';
 ta.rows=Math.max(2,Math.ceil((w.en.length+20)/90));pl.replaceWith(ta);ta.focus();ta.setSelectionRange(ta.value.length,ta.value.length);
 let tInfo,dalej=0;
 ta.oninput=()=>{const zm=ta.value!==w.pl?'zm':'';if(ta.className!==zm)ta.className=zm;
  clearTimeout(tInfo);tInfo=setTimeout(()=>rysujInfo(info,w,ta.value),250)};
 ta.onkeydown=ev=>{if((ev.key==='Enter'&&ev.ctrlKey)||(ev.key==='Tab'&&!ev.shiftKey)){ev.preventDefault();dalej=1;ta.blur()}
  else if(ev.key==='Escape'){ta.value=w.pl;ta.blur()}};
 ta.onblur=async()=>{clearTimeout(tInfo);rysujInfo(info,w,ta.value);await zapisz(w,ta,info);pokazPl(pl,w);ta.replaceWith(pl);
  if(dalej){const nast=d.nextElementSibling&&d.nextElementSibling.querySelector('.pl');if(nast)nast.click()}}}
window.onbeforeunload=e=>{if(document.querySelector('textarea.zm')){e.preventDefault();return''}};

fetch('/api/dane').then(r=>r.json()).then(j=>{KW=j.kwestie;W=j.wiersze;
 [...new Set(KW.map(k=>k.poziom))].forEach(p=>{const o=document.createElement('option');o.textContent=p;$('poziom').appendChild(o)});
 rysujKwestie();rysujListe();licz()});
$('poziom').onchange=rysujKwestie;$('ukryj').onchange=rysujKwestie;
const odNowa=()=>{strona=1;rysujListe()};
let t;$('szukaj').oninput=()=>{clearTimeout(t);t=setTimeout(odNowa,200)};$('kat').onchange=odNowa;$('puste').onchange=odNowa;
</script></body></html>'''


class Obsluga(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def wyslij(self, kod, tresc, typ):
        self.send_response(kod)
        self.send_header('Content-Type', typ)
        self.send_header('Content-Length', str(len(tresc)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(tresc)

    def do_GET(self):
        sciezka = urllib.parse.urlparse(self.path).path
        if sciezka == '/':
            return self.wyslij(200, STRONA.encode('utf-8'), 'text/html; charset=utf-8')
        if sciezka == '/api/dane':
            return self.wyslij(200, json.dumps(dane(), ensure_ascii=False).encode('utf-8'),
                               'application/json; charset=utf-8')
        m = re.fullmatch(r'/(wav|wav_en)/([A-Za-z0-9_]+)/([A-Za-z0-9_]+\.wav)', sciezka)
        if m:
            p = os.path.join(os.path.dirname(WAV), m.group(1), m.group(2), m.group(3))
            if os.path.isfile(p):
                return self.wyslij(200, open(p, 'rb').read(), 'audio/wav')
        self.wyslij(404, b'brak', 'text/plain')

    def do_POST(self):
        if urllib.parse.urlparse(self.path).path != '/api/zapisz':
            return self.wyslij(404, b'brak', 'text/plain')
        if self.headers.get('Origin') not in (None, f'http://{self.headers.get("Host")}'):
            return self.wyslij(403, b'{"ok":false,"blad":"obce zrodlo"}', 'application/json')
        try:
            n = int(self.headers.get('Content-Length', 0))
            j = json.loads(self.rfile.read(min(n, 100000)).decode('utf-8'))
            polski = str(j['polski']).replace('\r', '').replace('\n', '')
            ok = zapisz_wiersz(str(j['klucz']), polski)
            odp = {'ok': ok} if ok else {'ok': False, 'blad': 'nie ma takiego klucza'}
        except Exception as e:
            odp = {'ok': False, 'blad': str(e)}
        self.wyslij(200, json.dumps(odp, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')


def edytor_main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--od-nowa', action='store_true', help='wyciągnij nagrania dialogów jeszcze raz')
    ap.add_argument('--pc', default=None, help='folder polskiej wersji Rayman 3 PC (domyślnie z sciezki.cmd)')
    ap.add_argument('--port', default=None, help='folder Rayman 3 HD Recompiled (domyślnie z sciezki.cmd)')
    ap.add_argument('--vgmstream', default=None)
    ap.add_argument('--ffmpeg', default=None)
    ap.add_argument('--http', type=int, default=8765, help='port serwera edytora (domyślnie 8765)')
    ap.add_argument('--bez-przegladarki', action='store_true')
    a = ap.parse_args(argv)
    if not os.path.exists(projekt.BRAKUJACE):
        raise SystemExit('Brak robocze/do_przetlumaczenia.csv - najpierw uruchom zbuduj.cmd.')
    if a.od_nowa or not os.path.exists(KWESTIE):
        print('Wyciąganie nagrań dialogów (tylko za pierwszym razem albo z --od-nowa)...')
        opcje = [o for k, v in (('--pc', a.pc), ('--port', a.port), ('--vgmstream', a.vgmstream),
                                ('--ffmpeg', a.ffmpeg)) if v for o in (k, v)] + (['--od-nowa'] if a.od_nowa else [])
        try:
            wyciagnij_main(opcje)
        except SystemExit as e:             # bez nagrań edytor i tak działa
            print(f'Nagrania niedostępne: {e}' if e.code not in (None, 0) else '')
        except Exception as e:
            print(f'Nie udało się wyciągnąć nagrań ({e}) - edytor działa bez odsłuchu.')
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', a.http), Obsluga)
    url = f'http://127.0.0.1:{a.http}/'
    print(f'Edytor działa: {url}  (zamknij: Ctrl+C)')
    if not a.bez_przegladarki:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('Zamknięto edytor.')


if __name__ == '__main__':      # py narzedzia\edytor.py działa tak samo jak r3pl.py edytor
    edytor_main()
