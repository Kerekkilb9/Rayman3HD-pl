#!/usr/bin/env python3
"""
okno.py - okno do składania polskiego dubbingu. Całą pracę wykonuje dubbing.py.

Otwiera je Zbuduj-dubbing.exe (Windows, Pythonem z portu) albo Zbuduj-dubbing.sh (Linux). Gdy nie da się pokazać okna,
np. na Linuksie bez pakietu python3-tk, zostaje wersja w konsoli.
"""
import os, queue, subprocess, sys, threading, traceback

sys.dont_write_bytecode = True
TU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TU)     # Python z portu sam tego nie robi
import dubbing

os.environ.pop('__COMPAT_LAYER', None)      # ostrość okna, ustawiona w start.ps1; gra ma jej nie dostać

TYTUL = 'Rayman 3 HD - polski dubbing'
IKONA = os.path.join(TU, 'ikona.png')
PAMIEC = os.path.join(TU, 'foldery.txt')    # wiersz 1: port (czyta go też start.ps1), wiersz 2: Rayman 3 PC
DOBRZE, ZLE, ZWYKLY = '#1a7f37', '#b3261e', '#444444'


def zapamietane():
    try:
        with open(PAMIEC, encoding='utf-8-sig') as f:
            return (f.read().splitlines() + ['', ''])[:2]
    except (OSError, ValueError):
        return ['', '']


def pierwszy_dobry(sprawdz, foldery):
    """Pierwszy folder, w którym naprawdę jest to, czego szukamy."""
    for f in foldery:
        try:
            if f:
                return sprawdz(f)
        except dubbing.BLEDY:
            pass
    return ''


def zdanie(e):
    t = str(e).strip()
    return t[:1].upper() + t[1:] + ('' if t.endswith(('.', '!', ')')) else '.')


class PrzebiegOkna(dubbing.Przebieg):
    """Praca idzie w osobnym wątku, a okno wolno zmieniać tylko z głównego, dlatego wszystko idzie przez kolejkę."""

    def __init__(self, kolejka):
        super().__init__()
        self.k = kolejka

    def etap(self, nr, opis):
        self.k.put(('etap', nr, opis))

    def uwaga(self, tekst):
        pass

    def dialogi(self, ile, z):
        self.k.put(('dialogi', ile, z))

    def filmy(self, ile, z, opis=''):
        self.k.put(('filmy', ile, z))


class Okno:
    def __init__(self, root, tk, ttk, port, narzedzia=None):
        self.root, self.tk, self.ttk, self.narzedzia = root, tk, ttk, narzedzia
        self.dane = self.pc = self.przebieg = self.czekam = None
        self.stan, self.zamknij_po = 'wybor', False      # wybor, praca, instalacja, koniec
        self.opis, self.kropki, self.k = '', 0, queue.Queue()
        skala = max(1.0, root.winfo_fpixels('1i') / 96)
        self.px = px = lambda n: round(n * skala)

        root.title(TYTUL)
        root.resizable(False, False)
        root.protocol('WM_DELETE_WINDOW', self.krzyzyk)
        ramka = ttk.Frame(root, padding=px(16))
        ramka.grid(sticky='nsew')
        ramka.columnconfigure(0, weight=1)

        self.pola, self.opisy, self.wybory = {}, {}, []
        for i, (co, nazwa) in enumerate((('port', 'Folder Rayman 3 HD Recompiled'), ('pc', 'Folder polskiej wersji Rayman 3 na PC'))):
            ttk.Label(ramka, text=nazwa).grid(row=i * 3, column=0, columnspan=2, sticky='w')
            v = self.pola[co] = tk.StringVar(root)
            e = ttk.Entry(ramka, textvariable=v, width=64)
            e.grid(row=i * 3 + 1, column=0, sticky='ew', pady=(px(3), 0))
            b = ttk.Button(ramka, text='Wybierz...', command=lambda co=co: self.wybierz(co))
            b.grid(row=i * 3 + 1, column=1, padx=(px(8), 0), pady=(px(3), 0))
            o = self.opisy[co] = ttk.Label(ramka, justify='left')
            o.grid(row=i * 3 + 2, column=0, columnspan=2, sticky='w', pady=(px(3), px(14)))
            self.wybory += [e, b]

        paski = ttk.Frame(ramka)
        paski.grid(row=6, column=0, columnspan=2, sticky='ew')
        paski.columnconfigure(1, weight=1)
        self.paski = {}
        for i, (co, nazwa) in enumerate((('dialogi', 'Dialogi'), ('filmy', 'Filmy'))):
            ttk.Label(paski, text=nazwa).grid(row=i, column=0, sticky='w', pady=px(3))
            p = ttk.Progressbar(paski, maximum=1)
            p.grid(row=i, column=1, sticky='ew', padx=px(10))
            n = ttk.Label(paski, width=10, anchor='e')
            n.grid(row=i, column=2)
            self.paski[co] = p, n

        self.status = ttk.Label(ramka, justify='left')
        self.status.grid(row=7, column=0, columnspan=2, sticky='w', pady=(px(12), px(12)))
        dol = ttk.Frame(ramka)
        dol.grid(row=8, column=0, columnspan=2, sticky='e')
        self.lewy = ttk.Button(dol, text='Zamknij', command=self.zamknij)
        self.lewy.grid(row=0, column=0, padx=(0, px(8)))
        self.glowny = ttk.Button(dol, command=self.start)
        self.glowny.grid(row=0, column=1)

        root.update_idletasks()     # opisy zawijają się na szerokości okna
        for o in [*self.opisy.values(), self.status]:
            o.configure(wraplength=ramka.winfo_reqwidth() - px(32))
        stare_port, stare_pc = zapamietane()
        programy = [os.environ.get(x, '') for x in ('ProgramFiles(x86)', 'ProgramFiles')]
        self.pola['port'].set(pierwszy_dobry(lambda f: dubbing.folder_portu(f, narzedzia)[0], (stare_port, port)) or port or '')
        self.pola['pc'].set(pierwszy_dobry(dubbing.folder_pc, [stare_pc] + [
            os.path.join(d, *f) for d in programy if d for f in (('Ubi Soft', 'Rayman 3'), ('Ubisoft', 'Rayman 3'))]))
        for v in self.pola.values():
            v.trace_add('write', self.zmiana)
        self.wyzeruj()
        self.sprawdz()
        root.after(100, self.odbierz)

    # -------------------------------------------------------------------------------- wybór folderów
    def wybierz(self, co):
        from tkinter import filedialog
        tytul = {'port': 'Wybierz folder Rayman 3 HD Recompiled (ten z podfolderem app)',
                 'pc': 'Wybierz folder polskiej wersji Rayman 3 na PC (ten, w którym są foldery Gamedatabin i videos)'}[co]
        teraz = self.pola[co].get()
        p = filedialog.askdirectory(parent=self.root, title=tytul, mustexist=True,
                                    **({'initialdir': teraz} if os.path.isdir(teraz) else {}))
        if p:
            p = os.path.normpath(p)
            try:        # np. Gamedatabin zamiast folderu nad nim: w polu ma być ten właściwy
                p = dubbing.folder_pc(p) if co == 'pc' else dubbing.folder_portu(p, self.narzedzia)[0]
            except dubbing.BLEDY:
                pass
            self.pola[co].set(p)

    def zmiana(self, *_):
        """Po wpisaniu czegoś w pole: sprawdza dopiero, gdy ktoś skończy pisać."""
        self.glowny.state(['disabled'])
        if self.czekam:
            self.root.after_cancel(self.czekam)
        self.czekam = self.root.after(300, self.sprawdz)

    def sprawdz(self):
        self.czekam = None
        self.dane = self.pc = None
        if self.stan == 'koniec':       # inny folder: można zacząć od nowa
            self.wyzeruj()
        self.napisz('')
        port, pc = (self.pola[x].get().strip() for x in ('port', 'pc'))
        try:
            if port:
                self.dane = dubbing.folder_portu(port, self.narzedzia)
                dubbing.sprawdz_miejsce(self.dane[0])
            self.oznacz('port', 'Znaleziony, wersja jest odpowiednia.' if port else 'Wybierz folder, w którym jest port.', port and DOBRZE)
        except dubbing.BLEDY as e:
            self.dane = None
            self.oznacz('port', zdanie(e), ZLE)
        try:
            if pc:
                self.pc = dubbing.folder_pc(pc)
            self.oznacz('pc', 'Znalezione pliki gry.' if pc else 'Wybierz folder, w którym są foldery Gamedatabin i videos.', pc and DOBRZE)
        except dubbing.BLEDY as e:
            self.oznacz('pc', zdanie(e), ZLE)
        self.glowny.state(['!disabled' if self.dane and self.pc else 'disabled'])

    def oznacz(self, co, tekst, kolor):
        znak = {DOBRZE: '\u2713 ', ZLE: '\u2717 '}.get(kolor, '')
        self.opisy[co].configure(text=znak + tekst, foreground=kolor or ZWYKLY)

    def napisz(self, tekst, kolor=ZWYKLY):
        self.opis = ''
        self.status.configure(text=tekst or 'Zamknij grę przed rozpoczęciem. Składanie trwa kilka minut.', foreground=kolor)

    def wyzeruj(self):
        self.stan = 'wybor'
        for co, (p, n) in self.paski.items():
            p.configure(value=0)
            n.configure(text='')
        for w in self.wybory:
            w.state(['!disabled'])
        self.glowny.configure(text='Zbuduj i zainstaluj', command=self.start)
        self.lewy.configure(text='Zamknij')
        self.lewy.state(['!disabled'])

    # -------------------------------------------------------------------------------- praca
    def start(self):
        try:
            with open(PAMIEC, 'w', encoding='utf-8') as f:
                f.write(f'{self.dane[0]}\n{self.pc}\n')
        except OSError:
            pass        # tylko wygoda przy następnym razie
        self.wyzeruj()
        self.stan = 'praca'
        for w in self.wybory + [self.glowny]:
            w.state(['disabled'])
        self.lewy.configure(text='Anuluj')
        self.przebieg = PrzebiegOkna(self.k)
        threading.Thread(target=self.pracuj, args=(self.dane, self.pc, self.przebieg), daemon=True).start()

    def pracuj(self, dane, pc, przebieg):
        try:
            self.k.put(('gotowe', dubbing.zbuduj(*dane, pc, przebieg=przebieg)))
        except dubbing.Przerwane:
            self.k.put(('przerwane',))
        except dubbing.BLEDY as e:
            self.k.put(('blad', zdanie(e)))
        except Exception:  # noqa: BLE001 - bez konsoli nikt inaczej nie zobaczy, co się stało
            self.k.put(('blad', 'Nieoczekiwany błąd: ' + traceback.format_exc()[-600:]))

    def odbierz(self):
        try:
            while True:
                co, *x = self.k.get_nowait()
                if co in self.paski:
                    p, n = self.paski[co]
                    p.configure(maximum=x[1], value=x[0])
                    n.configure(text=f'{x[0]} / {x[1]}')
                elif co == 'etap':
                    self.opis = x[1]
                    if x[0] == 3:       # mod trafia do portu: tego nie wolno urwać w połowie
                        self.stan = 'instalacja'
                        self.lewy.state(['disabled'])
                else:
                    self.koniec(co, *x)
                    if self.zamknij_po:
                        self.root.destroy()
                        return
        except queue.Empty:
            pass
        if self.opis:
            self.kropki += 1
            self.status.configure(text=self.opis + '.' * (self.kropki // 4 % 4), foreground=ZWYKLY)
        self.root.after(100, self.odbierz)

    def koniec(self, co, tekst=''):
        self.przebieg = None
        if co != 'gotowe':
            self.wyzeruj()
            self.glowny.state(['!disabled'])
            self.napisz('\u2717 ' + tekst if co == 'blad' else 'Przerwane. W grze nic się nie zmieniło.', ZLE if co == 'blad' else ZWYKLY)
            return
        self.stan = 'koniec'
        for w in self.wybory:
            w.state(['!disabled'])
        self.lewy.configure(text='Zamknij')
        self.lewy.state(['!disabled'])
        self.napisz(f'\u2713 Gotowe. Polska wersja {tekst} z dubbingiem jest zainstalowana i włączona.\n'
                    'Game language ma zostać na English: w tym miejscu jest teraz polski.', DOBRZE)
        if self.polecenie_gry():
            self.glowny.configure(text='Uruchom grę', command=self.graj)
            self.glowny.state(['!disabled'])

    # -------------------------------------------------------------------------------- koniec
    def polecenie_gry(self):
        """To samo, co robi Play.cmd albo Play.sh."""
        port = self.dane[0]
        skrypt = os.path.join(port, 'app', 'tools', 'r3hd_portable.py')
        if os.path.isfile(os.path.join(port, 'Play.cmd' if os.name == 'nt' else 'Play.sh')) and os.path.isfile(skrypt):
            return [dubbing.PYTHON, '-B', skrypt, 'play']

    def graj(self):
        try:
            nic = subprocess.DEVNULL
            subprocess.Popen(self.polecenie_gry(), cwd=self.dane[0], stdin=nic, stdout=nic, stderr=nic, creationflags=dubbing.BEZ_KONSOLI)
        except OSError as e:
            self.napisz('\u2717 Nie udało się uruchomić gry: ' + zdanie(e), ZLE)
            return
        self.root.destroy()

    def zamknij(self):
        """Przycisk Anuluj albo Zamknij. Pracę przerywa, a instalacji nie rusza."""
        if self.stan == 'praca':
            self.przebieg.przerwij.set()
            self.opis = 'Przerywam'
            self.lewy.state(['disabled'])
        elif self.stan != 'instalacja':
            self.root.destroy()

    def krzyzyk(self):
        """Jak przycisk, ale okno zamyka się samo, gdy praca się zatrzyma albo instalacja skończy."""
        self.zamknij_po = self.stan in ('praca', 'instalacja')
        self.zamknij()


def ikona(root, tk):
    """Ikona okna i paska zadań. Bez niej program działa tak samo."""
    try:
        root.ikona = tk.PhotoImage(file=IKONA)      # Tk nie trzyma obrazka samo
        root.iconphoto(True, root.ikona)
    except tk.TclError:
        pass


def wlasny_program():
    """Windows: bez tego pasek zadań pokazuje ikonę Pythona. Musi być przed otwarciem okna."""
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Rayman3HD-pl.dubbing')
    except (ImportError, AttributeError, OSError):
        pass


def main():
    narzedzia = os.environ.get('R3PL_NARZEDZIA')     # folder tools repozytorium portu, dla wersji deweloperskiej
    port = os.environ.get('R3PL_PORT', '')
    try:
        import tkinter as tk
        from tkinter import messagebox, ttk
        wlasny_program()
        root = tk.Tk()
    except Exception as e:  # noqa: BLE001 - brak tkintera albo ekranu
        print(f'Nie da się pokazać okna ({e}). Na Linuksie pomaga pakiet python3-tk. Dalej w konsoli.\n')
        return dubbing.main((['--port', port] if port else []) + (['--narzedzia', narzedzia] if narzedzia else []))
    ikona(root, tk)
    root.report_callback_exception = lambda *e: messagebox.showerror(TYTUL, ''.join(traceback.format_exception(*e))[-1500:])
    if root.tk.call('tk', 'windowingsystem') == 'x11' and 'clam' in ttk.Style().theme_names():
        ttk.Style().theme_use('clam')
        ttk.Style().configure('Horizontal.TProgressbar', background=DOBRZE)
    Okno(root, tk, ttk, port, narzedzia)
    root.mainloop()


if __name__ == '__main__':
    main()
