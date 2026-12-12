#!/usr/bin/env python3
"""
edytor.py - edycja tłumaczeń w przeglądarce, razem z odsłuchem polskich dialogów z wersji PC.

    py narzedzia\\edytor.py

Uruchamia mały serwer tylko na Twoim komputerze (http://127.0.0.1:8765, z zewnątrz niedostępny) i otwiera
przeglądarkę. Po prawej są teksty z robocze/do_przetlumaczenia.csv: piszesz polski tekst w polu pod angielskim,
a zapis do pliku następuje po wyjściu z pola (albo Ctrl+Enter). Po lewej nagrania z wyciagnij_dialogi.py
(jeśli były wyciągnięte). Zamykasz: Ctrl+C w oknie PowerShell.

Nie edytuj w tym samym czasie robocze/do_przetlumaczenia.csv w Notepad++ - edytor przy każdym zapisie
wczytuje plik od nowa i zmienia tylko jeden wiersz, ale Notepad++ mógłby potem nadpisać plik starą wersją.
Przed commitem jak zwykle: py narzedzia\\zapisz_tlumaczenia.py
"""
import argparse, csv, http.server, json, os, re, threading, urllib.parse, webbrowser
import projekt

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
        if 'wav' in k:
            k['wav'] = '/' + k['wav']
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
main{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);height:calc(100vh - 44px)}
section{overflow:auto;padding:8px 16px}
h2{font-size:15px;margin:14px 0 4px}
.k{display:grid;grid-template-columns:22px 190px 42px 1fr;gap:6px;align-items:center;padding:2px 0;border-bottom:1px solid #eee}
.k.z{opacity:.45} .k code{font-size:12px} audio{height:26px;width:100%}
.pasek{position:sticky;top:-8px;background:#fafafa;padding:6px 0;display:flex;gap:8px;flex-wrap:wrap;align-items:center;z-index:1}
#szukaj{flex:1;min-width:200px;font-size:15px;padding:5px}
.d{padding:6px 0;border-bottom:1px solid #e4e4e4}
.d .en{font-size:14px} .d b{color:#2d3e50;margin-right:8px}
textarea{width:100%;box-sizing:border-box;font:14px/1.4 system-ui,sans-serif;padding:4px;margin-top:3px;resize:vertical;min-height:32px;border:1px solid #bbb;border-radius:4px}
textarea.zm{border-color:#c90;background:#fffbe6}
.inf{font-size:12px;color:#666;display:flex;gap:10px} .inf .zle{color:#b00} .inf .ok{color:#2a7a2a}
</style></head><body>
<header><b>Rayman 3 PL - edytor</b><small id="stan"></small></header>
<main>
<section><div class="pasek">Poziom: <select id="poziom"><option value="">wszystkie</option></select>
<label><input type="checkbox" id="ukryj"> ukryj przepisane</label></div><div id="kwestie"></div></section>
<section><div class="pasek"><input id="szukaj" placeholder="Szukaj (angielski, polski albo numer A)…">
<select id="kat"><option value="">wszystkie kategorie</option><option value="dialog">dialogi</option><option value="tylko_HD">teksty HD</option><option value="film">napisy do filmów</option></select>
<label><input type="checkbox" id="puste"> tylko nieprzetłumaczone</label></div><div id="lista"></div></section>
</main>
<script>
let KW=[],W=[];let zrobione={};try{zrobione=JSON.parse(localStorage.getItem('r3pl_zrobione')||'{}')}catch(e){}
function zap(){try{localStorage.setItem('r3pl_zrobione',JSON.stringify(zrobione))}catch(e){}}
const $=id=>document.getElementById(id);
function rysujKwestie(){const box=$('kwestie');box.innerHTML='';const p=$('poziom').value,uk=$('ukryj').checked;let ost='';
 if(!KW.length){box.textContent='Brak nagrań - uruchom najpierw py narzedzia\\wyciagnij_dialogi.py';return}
 for(const k of KW){if(p&&k.poziom!==p)continue;if(uk&&zrobione[k.nazwa])continue;
  if(k.poziom!==ost){const h=document.createElement('h2');h.textContent=k.poziom;box.appendChild(h);ost=k.poziom}
  const r=document.createElement('div');r.className='k'+(zrobione[k.nazwa]?' z':'');
  const c=document.createElement('input');c.type='checkbox';c.checked=!!zrobione[k.nazwa];c.title='przepisane';
  c.onchange=()=>{if(c.checked)zrobione[k.nazwa]=1;else delete zrobione[k.nazwa];zap();r.className='k'+(c.checked?' z':'')};
  const n=document.createElement('code');n.textContent=k.nazwa.slice(3);
  const t=document.createElement('span');t.textContent=k.sek+' s';
  let a;if(k.wav){a=document.createElement('audio');a.controls=true;a.preload='none';a.src=k.wav}else{a=document.createElement('span');a.textContent='brak WAV'}
  r.append(c,n,t,a);box.appendChild(r)}}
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
function rysujListe(){const q=$('szukaj').value.trim().toLowerCase(),kat=$('kat').value,pu=$('puste').checked,box=$('lista');box.innerHTML='';let n=0;
 for(const w of W){if(kat&&!(kat==='film'?w.kat.startsWith('film'):w.kat===kat))continue;if(pu&&gotowy(w))continue;
  if(q&&!(w.a.toLowerCase()===q||w.en.toLowerCase().includes(q)||w.pl.toLowerCase().includes(q)))continue;
  if(++n>300){const m=document.createElement('p');m.textContent='… pokazano 300 pierwszych - zawęź wyszukiwanie';box.appendChild(m);break}
  const d=document.createElement('div');d.className='d';
  const e=document.createElement('div');e.className='en';const b=document.createElement('b');b.textContent=w.a;e.append(b,document.createTextNode(w.en));
  const ta=document.createElement('textarea');ta.value=w.pl;ta.spellcheck=true;ta.lang='pl';
  const info=document.createElement('div');info.className='inf';rysujInfo(info,w,w.pl);
  ta.oninput=()=>{ta.className=ta.value!==w.pl?'zm':'';rysujInfo(info,w,ta.value)};
  ta.onblur=()=>zapisz(w,ta,info);ta.onkeydown=ev=>{if(ev.key==='Enter'&&ev.ctrlKey){ev.preventDefault();zapisz(w,ta,info)}};
  d.append(e,ta,info);box.appendChild(d)}}
window.onbeforeunload=e=>{if(document.querySelector('textarea.zm')){e.preventDefault();return''}};
fetch('/api/dane').then(r=>r.json()).then(j=>{KW=j.kwestie;W=j.wiersze;
 [...new Set(KW.map(k=>k.poziom))].forEach(p=>{const o=document.createElement('option');o.textContent=p;$('poziom').appendChild(o)});
 rysujKwestie();rysujListe();licz()});
$('poziom').onchange=rysujKwestie;$('ukryj').onchange=rysujKwestie;
let t;$('szukaj').oninput=()=>{clearTimeout(t);t=setTimeout(rysujListe,200)};$('kat').onchange=rysujListe;$('puste').onchange=rysujListe;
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
        m = re.fullmatch(r'/wav/([A-Za-z0-9_]+)/([A-Za-z0-9_]+\.wav)', sciezka)
        if m:
            p = os.path.join(WAV, m.group(1), m.group(2))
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--bez-przegladarki', action='store_true')
    a = ap.parse_args()
    if not os.path.exists(projekt.BRAKUJACE):
        raise SystemExit('Brak robocze/do_przetlumaczenia.csv - najpierw uruchom zbuduj.cmd.')
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', a.port), Obsluga)
    url = f'http://127.0.0.1:{a.port}/'
    print(f'Edytor działa: {url}  (zamknij: Ctrl+C)')
    if not a.bez_przegladarki:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('Zamknięto edytor.')


if __name__ == '__main__':
    main()
