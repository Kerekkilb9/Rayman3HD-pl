#!/usr/bin/env python3
"""
wyciagnij_dialogi.py - wyciąga polskie nagrania dialogów z polskiej wersji Rayman 3 PC i robi stronę do odsłuchu,
żeby łatwiej przepisywać kwestie do robocze/do_przetlumaczenia.csv.

Co robi:
  1. czyta banki dźwięku Hxaudio (Gamedatabin/World/Sound/*.hxc) i znajduje wszystkie kwestie dialogowe (VD_...),
     np. VD_KN10_Ptz4_03_01 = poziom KN10, postać Ptz, dialog 4, kwestia 3, wariant 01;
  2. wycina polskie nagranie każdej kwestii z Data.hst / Data.hos (polska wersja ma polski dubbing
     w miejscu angielskiego) do prywatne/dialogi_pl/surowe/ - to pliki RIFF w kodeku Ubisoft ADPCM;
  3. jeśli jest vgmstream-cli, zamienia je na zwykłe WAV (prywatne/dialogi_pl/wav/), które odtworzy przeglądarka;
  4. zapisuje prywatne/dialogi_pl/odsluch.html: nagrania pogrupowane według poziomów i obok lista angielskich
     dialogów z HD (z wyszukiwarką), żeby znaleźć numer A i wpisać polski tekst.

Nagrania pochodzą z gry - folder prywatne/ jest w .gitignore i nie trafia do repozytorium.

vgmstream (darmowy, https://vgmstream.org): pobierz wersję dla Windows (vgmstream-win64.zip) i rozpakuj do
prywatne\\vgmstream\\ (tak, żeby był plik prywatne\\vgmstream\\vgmstream-cli.exe) albo podaj ścieżkę --vgmstream.

    py narzedzia\\wyciagnij_dialogi.py
    py narzedzia\\wyciagnij_dialogi.py --pc "C:\\Games\\prok\\Rayman 3 PC" --vgmstream "C:\\narzedzia\\vgmstream-cli.exe"
"""
import argparse, concurrent.futures, csv, glob, html, json, os, re, shutil, struct, subprocess, sys, wave
import projekt

sys.dont_write_bytecode = True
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
    if os.path.exists(cel) and os.path.getsize(cel) > 44:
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
        if not (os.path.exists(cel) and os.path.getsize(cel) > 44):     # pusty/uszkodzony plik robimy od nowa
            r = subprocess.run([vgm, '-i', '-s', str(n), '-o', cel, bank], capture_output=True, text=True,
                               encoding='utf-8', errors='replace')
            if r.returncode != 0 or not os.path.exists(cel) or os.path.getsize(cel) <= 44:
                diag.append(f'  błąd {k["nazwa"]} (podutwór {n}): {(r.stderr or r.stdout).strip()[-300:]}')
                continue
        wynik[k['nazwa']] = f"{prefiks}/{k['poziom']}/{k['nazwa']}.wav"
    return wynik


# ------------------------------------------------------------------ strona do odsłuchu
def dialogi_hd():
    if not os.path.exists(projekt.BRAKUJACE):
        return []
    out = []
    for r in csv.DictReader(open(projekt.BRAKUJACE, encoding='utf-8-sig'), delimiter=';'):
        if r['kategoria'] in ('dialog', 'tylko_HD') and r['typ'] == 'text':
            out.append({'a': r['miejsce'], 'en': r['angielski'], 'pl': r['polski'], 'k': r['kategoria']})
    return out


STRONA = r'''<!DOCTYPE html>
<html lang="pl"><head><meta charset="utf-8"><title>Rayman 3 - polskie dialogi do odsłuchu</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;color:#222;background:#fafafa}
header{padding:10px 16px;background:#2d3e50;color:#fff}
header small{opacity:.8}
main{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);height:calc(100vh - 58px)}
section{overflow:auto;padding:8px 16px}
h2{font-size:16px;margin:18px 0 6px;position:sticky;top:-8px;background:#fafafa;padding:4px 0}
.k{display:grid;grid-template-columns:22px 210px 46px 1fr;gap:6px;align-items:center;padding:3px 0;border-bottom:1px solid #eee}
.k.z{opacity:.45}
.k code{font-size:12px}
audio{height:28px;width:100%}
.brak{font-size:12px;color:#a33}
#szukaj{width:100%;font-size:15px;padding:6px;box-sizing:border-box;position:sticky;top:-8px}
.d{padding:5px 0;border-bottom:1px solid #eee;font-size:14px}
.d b{display:inline-block;width:52px;color:#2d3e50}
.d .pl{color:#2a7a2a;margin-left:52px;display:block}
.d.zrob .pl{color:#a33}
.filtr{font-size:13px;margin:6px 0}
</style></head><body>
<header><b>Polskie dialogi z Rayman 3 PC</b> <small>__LICZBA__ nagrań · lewa strona: polskie nagrania (zaznacz pole, gdy przepiszesz kwestię), prawa: dialogi HD - wpisz słowo z tłumaczonego zdania po angielsku albo numer A</small></header>
<main>
<section id="lewa"><div class="filtr">Poziom: <select id="poziom"><option value="">wszystkie</option></select>
<label><input type="checkbox" id="ukryj"> ukryj przepisane</label></div><div id="kwestie"></div></section>
<section id="prawa"><input id="szukaj" placeholder="Szukaj w angielskich dialogach (np. manual, A756)…"><div id="lista"></div></section>
</main>
<script>
const KW=__KWESTIE__, DL=__DIALOGI__;
let zrobione={};try{zrobione=JSON.parse(localStorage.getItem('r3pl_zrobione')||'{}')}catch(e){}
function zapisz(){try{localStorage.setItem('r3pl_zrobione',JSON.stringify(zrobione))}catch(e){}}
const poziomy=[...new Set(KW.map(k=>k.poziom))];
const sel=document.getElementById('poziom');poziomy.forEach(p=>{const o=document.createElement('option');o.textContent=p;sel.appendChild(o)});
function rysujKwestie(){
 const box=document.getElementById('kwestie');box.innerHTML='';const p=sel.value,uk=document.getElementById('ukryj').checked;let ost='';
 for(const k of KW){ if(p&&k.poziom!==p)continue; if(uk&&zrobione[k.nazwa])continue;
  if(k.poziom!==ost){const h=document.createElement('h2');h.textContent=k.poziom;box.appendChild(h);ost=k.poziom}
  const r=document.createElement('div');r.className='k'+(zrobione[k.nazwa]?' z':'');
  const c=document.createElement('input');c.type='checkbox';c.checked=!!zrobione[k.nazwa];
  c.onchange=()=>{if(c.checked)zrobione[k.nazwa]=1;else delete zrobione[k.nazwa];zapisz();r.className='k'+(c.checked?' z':'')};
  const n=document.createElement('code');n.textContent=k.nazwa.slice(3);n.title=k.bank;
  const t=document.createElement('span');t.textContent=k.sek+' s';
  let a;if(k.wav){a=document.createElement('audio');a.controls=true;a.preload='none';a.src=k.wav}else{a=document.createElement('span');a.className='brak';a.textContent='brak WAV (uruchom z vgmstream)'}
  r.append(c,n,t,a);box.appendChild(r)}
}
function rysujDialogi(){
 const q=document.getElementById('szukaj').value.trim().toLowerCase(),box=document.getElementById('lista');box.innerHTML='';
 for(const d of DL){ if(q&&!(d.a.toLowerCase()===q||d.en.toLowerCase().includes(q)||d.pl.toLowerCase().includes(q)))continue;
  const e=document.createElement('div');e.className='d'+(d.pl&&!/DO ZROBIENIA/i.test(d.pl)?'':' zrob');
  const b=document.createElement('b');b.textContent=d.a;e.append(b,document.createTextNode(d.en.replace(/\\l/g,' / ')));
  const p=document.createElement('span');p.className='pl';p.textContent=d.pl||'—';e.appendChild(p);box.appendChild(e)}
}
sel.onchange=rysujKwestie;document.getElementById('ukryj').onchange=rysujKwestie;document.getElementById('szukaj').oninput=rysujDialogi;
rysujKwestie();rysujDialogi();
</script></body></html>
'''


def strona(kwestie, cel):
    js = lambda o: json.dumps(o, ensure_ascii=False).replace('</', '<\\/')
    s = (STRONA.replace('__LICZBA__', str(len(kwestie))).replace('__KWESTIE__', js(kwestie))
         .replace('__DIALOGI__', js(dialogi_hd())))
    open(cel, 'w', encoding='utf-8').write(s)


# ------------------------------------------------------------------ main
def sciezka_z_pliku(zmienna='PC'):
    p = os.path.join(projekt.KATALOG, 'sciezki.cmd')
    if os.path.exists(p):
        m = re.search(r'set "' + zmienna + r'=(.*)"', open(p, encoding='utf-8', errors='replace').read())
        if m:
            return m.group(1).strip()
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pc', default=sciezka_z_pliku('PC'), help='folder polskiej wersji Rayman 3 PC (domyślnie z sciezki.cmd)')
    ap.add_argument('--port', default=sciezka_z_pliku('PORT'),
                    help='folder Rayman 3 HD Recompiled - z niego angielskie nagrania (domyślnie z sciezki.cmd)')
    ap.add_argument('--vgmstream', default=None, help='ścieżka do vgmstream-cli(.exe)')
    ap.add_argument('--ffmpeg', default=None, help='ścieżka do ffmpeg(.exe) - do angielskich nagrań z HD (XMA)')
    ap.add_argument('--jezyk', default='en', help='slot językowy z polskim dubbingiem (domyślnie en)')
    a = ap.parse_args()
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
    cel = os.path.join(WYJSCIE, 'odsluch.html')
    strona(lista, cel)
    print(f'Strona do odsłuchu: {projekt.wzgledna(cel)}')


if __name__ == '__main__':
    main()
