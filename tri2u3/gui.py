"""Graphical converter MH Tri (Wii) -> MH3 Ultimate (3DS, North America / Europe) or Monster Hunter 3G (Japan).
Stand-alone: works on any computer, needs no game.

    python -m tri2u3.gui

Game version (3U North America / Europe, or 3G) -> conversion type (automatic / manual) -> configuration (Tri save
file chosen by the user, character, hunter name, save slot, output folder) -> conversion with the report.
The Tri save is only read. The output is a NEW folder inside the folder the user picked, holding the hunter
file (user1/user2/user3), the report and the instructions to install it: nothing existing is ever overwritten.
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, font as tkfont, ttk

if __package__ in (None, ''):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = 'tri2u3'

from . import dolphin_save as ds              # noqa: E402

APP_TITLE = 'MH Tri to MH3 Ultimate / MH3G'
LIGHT = dict(bg='#edf2f1', surface='#ffffff', sunk='#e2eae8', line='#c9d5d2', ink='#13201f', muted='#566866',
             accent='#a95a17', accent_soft='#f4e3d2', sea='#1d6a65', sea_soft='#d6ebe8',
             ok='#26764a', ok_soft='#dcefe3', bad='#a83434', bad_soft='#f5dede', gold='#8a6400', gold_soft='#f7edc6')
DARK = dict(bg='#0e1615', surface='#15201e', sunk='#1b2826', line='#2b3b38', ink='#e3ebe9', muted='#92a4a0',
            accent='#e39445', accent_soft='#3a2a1a', sea='#5cbcb2', sea_soft='#173431',
            ok='#6cc48f', ok_soft='#173222', bad='#e78585', bad_soft='#3a1c1c', gold='#eac54f', gold_soft='#3a3213')

VERSIONS = {
    'na': ('MH3 Ultimate', 'North America / Europe', '3U', 'MH3U',
           'Monster Hunter 3 Ultimate for 3DS, North American or European version (the two use the same save file).'),
    'jp': ('Monster Hunter 3G', 'Japan', '3G', 'MH3G',
           'Monster Hunter 3G for 3DS, the Japanese version. The hunter file is laid out for 3G.'),
}
MODES = {
    'auto': ('Automatic conversion',
             'Your hunter arrives in the new game where you were in Tri: the port key quests you are missing are marked as '
             'cleared, and the Tanzia story and your HR advance by themselves up to your level.'),
    'manual': ('Manual conversion',
               'Every quest you cleared in Tri stays cleared, but the port story starts over: you clear the key '
               'quests you are missing and replay the urgent quests to raise your HR, rank after rank.'),
}
SECTIONS = [('deep', 'Deep discrepancies', 'bad'), ('lost', 'Not carried over', 'gold'),
            ('approx', 'Carried over approximately', 'sea'), ('info', 'Done', 'ok')]

README = """{name} - hunter converted from Monster Hunter Tri to {game}
==================================================================================

Hunter file: {slot}   (save slot {n} of {game}, save data folder of title {title})
Conversion: {mode}

The file goes into the {game} save folder. Slot {n} MUST be empty in the game: if there is already a
hunter there, do not overwrite it (convert again and choose a free slot).
Back up your saves of that game first.

3DS with Checkpoint
  1. Start Checkpoint, select {game} and make a backup (Backup).
  2. On the SD card open the folder of the backup you just made (under /3ds/Checkpoint/saves/...).
  3. Copy the file "{slot}" into it. If that folder already has a file named "{slot}", stop: the slot is taken.
  4. In Checkpoint select that backup and restore it (Restore).

3DS emulator (Azahar, Lime3DS, Citra)
  1. Close the game. Right-click {game} -> Open Save Data Location.
  2. Copy the file "{slot}" there. If a file named "{slot}" already exists, stop: the slot is taken.

What was carried over and what was not: see "report.txt".
"""


def config_dir():
    if os.name == 'nt':
        base = os.environ.get('APPDATA') or os.path.expanduser('~')
    elif sys.platform == 'darwin':
        base = os.path.expanduser('~/Library/Application Support')
    else:
        base = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
    return os.path.join(base, 'mhtri-tools', 'tri2u3')


def system_dark():
    try:
        if os.name == 'nt':
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k:
                return winreg.QueryValueEx(k, 'AppsUseLightTheme')[0] == 0
        if sys.platform == 'darwin':
            r = subprocess.run(['defaults', 'read', '-g', 'AppleInterfaceStyle'], capture_output=True, text=True,
                               timeout=2)
            return 'dark' in r.stdout.lower()
        r = subprocess.run(['gsettings', 'get', 'org.gnome.desktop.interface', 'color-scheme'],
                           capture_output=True, text=True, timeout=2)
        if 'dark' in r.stdout.lower():
            return True
        kde = os.path.expanduser('~/.config/kdeglobals')
        if os.path.exists(kde):
            import re
            txt = open(kde, encoding='utf-8', errors='replace').read()
            m = re.search(r'\[Colors:Window\][^\[]*?BackgroundNormal=(\d+),(\d+),(\d+)', txt)
            if m:
                return sum(int(x) for x in m.groups()) < 3 * 110
    except Exception:
        pass
    return False


def report_text(rep):
    out = []
    for key, title, _ in SECTIONS:
        items = rep.get(key) or []
        if items:
            out.append('%s (%d)' % (title, len(items)))
            out += ['  - ' + x for x in items]
            out.append('')
    return '\n'.join(out)


def unique_dir(parent, name):
    d, n = os.path.join(parent, name), 1
    while os.path.exists(d):
        n += 1
        d = os.path.join(parent, '%s (%d)' % (name, n))
    return d


class App(tk.Tk):
    def __init__(self):
        if os.name == 'nt':
            try:
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                pass
        super().__init__()
        self.C = DARK if system_dark() else LIGHT
        self.cfg_path = os.path.join(config_dir(), 'settings.json')
        try:
            self.settings = json.load(open(self.cfg_path, encoding='utf-8'))
        except (OSError, ValueError):
            self.settings = {}
        self.mode = None
        self.target = self.settings.get('target') if self.settings.get('target') in VERSIONS else 'na'
        self.tri = None
        self.q = queue.Queue()
        self._style()
        self.title(APP_TITLE)
        for icon in (os.path.join(getattr(sys, '_MEIPASS', ''), 'icon.png'),
                     os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'icon.png')):
            if os.path.exists(icon):
                try:
                    self.iconphoto(True, tk.PhotoImage(file=icon))
                except tk.TclError:
                    pass
                break
        self.minsize(720, 560)
        self.geometry('%dx%d' % (min(860, self.winfo_screenwidth() - 40), min(760, self.winfo_screenheight() - 80)))
        self._hidden_toggle()
        self.body = ttk.Frame(self, padding=(28, 22))
        self.body.pack(fill='both', expand=True)
        self.show_versions()
        # test hook: TRI2U3_DEMO='config:<mode>[:<tri file>:<output folder>]', TRI2U3_TARGET=na|jp
        demo = os.environ.get('TRI2U3_DEMO', '')
        self.target = os.environ.get('TRI2U3_TARGET', self.target)
        if demo.startswith('config:'):
            parts = demo.split(':')
            self.show_config(parts[1])
            if len(parts) == 4:
                self.set_tri(parts[2])
                self.out_var.set(parts[3])
                self.after(300, self.start)

    # ------------------------------------------------------------------ style / helpers
    def _style(self):
        C = self.C
        self.configure(bg=C['bg'])
        base = tkfont.nametofont('TkDefaultFont')
        fam = base.actual('family')
        size = 13 if sys.platform == 'darwin' else 10
        base.configure(size=size)
        tkfont.nametofont('TkTextFont').configure(family=fam, size=size)
        self.F = dict(base=base, small=tkfont.Font(family=fam, size=size - 1),
                      bold=tkfont.Font(family=fam, size=size, weight='bold'),
                      h1=tkfont.Font(family=fam, size=size + 8, weight='bold'),
                      h2=tkfont.Font(family=fam, size=size + 2, weight='bold'),
                      big=tkfont.Font(family=fam, size=size + 4, weight='bold'))
        st = ttk.Style(self)
        st.theme_use('clam')
        st.configure('.', background=C['bg'], foreground=C['ink'], bordercolor=C['line'], lightcolor=C['line'],
                     darkcolor=C['line'], troughcolor=C['sunk'], focuscolor=C['sea'], font=base,
                     selectbackground=C['sea'], selectforeground=C['surface'], fieldbackground=C['surface'])
        st.configure('TFrame', background=C['bg'])
        st.configure('Card.TFrame', background=C['surface'], relief='solid', borderwidth=1)
        st.configure('Row.TFrame', background=C['surface'], borderwidth=0, relief='flat')
        st.configure('TLabel', background=C['bg'], foreground=C['ink'])
        st.configure('Card.TLabel', background=C['surface'])
        st.configure('Path.TLabel', background=C['surface'], font=self.F['bold'])
        st.configure('Muted.TLabel', foreground=C['muted'], font=self.F['small'])
        st.configure('CardMuted.TLabel', background=C['surface'], foreground=C['muted'], font=self.F['small'])
        st.configure('Bad.TLabel', background=C['surface'], foreground=C['bad'], font=self.F['small'])
        st.configure('H1.TLabel', font=self.F['h1'])
        st.configure('H2.TLabel', background=C['surface'], font=self.F['h2'])
        st.configure('TButton', background=C['sunk'], foreground=C['ink'], padding=(12, 5), relief='solid',
                     borderwidth=1, bordercolor=C['line'])
        st.map('TButton', background=[('active', C['sunk']), ('pressed', C['line']), ('disabled', C['bg'])],
               foreground=[('disabled', C['muted'])])
        st.configure('Accent.TButton', background=C['accent'], foreground=C['surface'], bordercolor=C['accent'],
                     padding=(18, 8), font=self.F['bold'])
        st.map('Accent.TButton', background=[('active', C['accent']), ('pressed', C['ink']), ('disabled', C['line'])])
        st.configure('Mode.TButton', background=C['sea'], foreground=C['surface'], bordercolor=C['sea'],
                     padding=(20, 14), font=self.F['big'])
        st.map('Mode.TButton', background=[('active', C['sea']), ('pressed', C['ink'])])
        st.configure('TEntry', fieldbackground=C['surface'], foreground=C['ink'], padding=4)
        st.configure('TCombobox', arrowcolor=C['ink'], background=C['surface'], padding=4)
        st.map('TCombobox', fieldbackground=[('readonly', C['surface'])], foreground=[('readonly', C['ink'])],
               selectbackground=[('readonly', C['surface'])], selectforeground=[('readonly', C['ink'])])
        self.option_add('*TCombobox*Listbox.background', C['surface'])
        self.option_add('*TCombobox*Listbox.foreground', C['ink'])
        self.option_add('*TCombobox*Listbox.selectBackground', C['sea'])
        self.option_add('*TCombobox*Listbox.selectForeground', C['surface'])
        st.configure('Bar.Horizontal.TProgressbar', troughcolor=C['sunk'], background=C['sea'], thickness=8,
                     bordercolor=C['sunk'], lightcolor=C['sea'], darkcolor=C['sea'])
        st.configure('Vertical.TScrollbar', background=C['line'], troughcolor=C['bg'], arrowcolor=C['muted'],
                     bordercolor=C['bg'], lightcolor=C['line'], darkcolor=C['line'], gripcount=0)

    def _hidden_toggle(self):
        """Linux Tk file dialog: show the "hidden files" toggle (e.g. Flatpak's ~/.var), off at first."""
        if os.name == 'nt' or sys.platform == 'darwin':
            return
        try:
            self.tk.call('tk_getOpenFile', '-foobar')
        except tk.TclError:
            pass
        try:
            self.tk.call('set', '::tk::dialog::file::showHiddenBtn', '1')
            self.tk.call('set', '::tk::dialog::file::showHiddenVar', '0')
        except tk.TclError:
            pass

    def save_settings(self):
        try:
            os.makedirs(os.path.dirname(self.cfg_path), exist_ok=True)
            with open(self.cfg_path, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=1)
        except OSError:
            pass

    def clear(self):
        for w in self.body.winfo_children():
            w.destroy()

    def card(self, parent, title=None, hint=None):
        f = ttk.Frame(parent, style='Card.TFrame', padding=(16, 12))
        f.pack(fill='x', pady=(0, 12))
        if title:
            ttk.Label(f, text=title, style='H2.TLabel').pack(anchor='w')
        if hint:
            ttk.Label(f, text=hint, style='CardMuted.TLabel', wraplength=720, justify='left').pack(anchor='w',
                                                                                             pady=(2, 8))
        return f

    def ask_path(self, folder, title, start=None):
        """The desktop's native dialog where available (Windows/macOS: Tk's own; Linux: kdialog/zenity)."""
        start = start if start and os.path.isdir(start) else os.path.expanduser('~')
        if os.name != 'nt' and sys.platform != 'darwin':
            kde = 'kde' in os.environ.get('XDG_CURRENT_DESKTOP', '').lower()
            cmd = None
            if shutil.which('kdialog') and (kde or not shutil.which('zenity')):
                cmd = ['kdialog', '--title', title, '--getexistingdirectory' if folder else '--getopenfilename', start]
            elif shutil.which('zenity'):
                cmd = ['zenity', '--file-selection', '--title', title, '--filename', start.rstrip('/') + '/'] + \
                      (['--directory'] if folder else [])
            if cmd:
                res = {}
                th = threading.Thread(target=lambda: res.update(r=subprocess.run(cmd, capture_output=True,
                                                                                 text=True)), daemon=True)
                th.start()
                while th.is_alive():
                    self.update()
                    time.sleep(0.03)
                r = res.get('r')
                return r.stdout.strip() if r is not None and r.returncode == 0 else ''
        if folder:
            return filedialog.askdirectory(parent=self, initialdir=start, title=title)
        return filedialog.askopenfilename(parent=self, initialdir=start, title=title)

    # ------------------------------------------------------------------ screen 1: game version
    def show_versions(self):
        self.clear()
        ttk.Label(self.body, text='Monster Hunter Tri to 3DS', style='H1.TLabel').pack(anchor='w')
        ttk.Label(self.body, text='Converts a Monster Hunter Tri (Wii) hunter into a hunter for the 3DS game. Your '
                                  'Tri save is only read: the new hunter is created in a folder of your choice.\n'
                                  'Which version of the game do you have?',
                  style='Muted.TLabel', wraplength=760, justify='left').pack(anchor='w', pady=(4, 22))
        for key in ('na', 'jp'):
            title, region, _, _, comment = VERSIONS[key]
            f = self.card(self.body)
            ttk.Button(f, text='%s  —  %s' % (title, region), style='Mode.TButton',
                       command=lambda k=key: self.pick_version(k)).pack(fill='x')
            ttk.Label(f, text=comment, style='CardMuted.TLabel', wraplength=720,
                      justify='left').pack(anchor='w', pady=(8, 2))

    def pick_version(self, key):
        self.target = key
        self.settings['target'] = key
        self.save_settings()
        self.show_menu()

    def game(self, i=2):
        """Short game name ('3U' / '3G'), or another field of VERSIONS."""
        return VERSIONS[self.target][i]

    # ------------------------------------------------------------------ screen 2: conversion type
    def show_menu(self):
        self.clear()
        top = ttk.Frame(self.body)
        top.pack(fill='x')
        ttk.Button(top, text='← Back', command=self.show_versions).pack(side='left')
        ttk.Label(top, text='%s (%s)' % (self.game(0), self.game(1)), style='H1.TLabel').pack(side='left', padx=14)
        ttk.Label(self.body, text='How should the story be converted?',
                  style='Muted.TLabel', wraplength=760, justify='left').pack(anchor='w', pady=(10, 22))
        for key in ('auto', 'manual'):
            title, comment = MODES[key]
            f = self.card(self.body)
            ttk.Button(f, text=title, style='Mode.TButton',
                       command=lambda k=key: self.show_config(k)).pack(fill='x')
            ttk.Label(f, text=comment, style='CardMuted.TLabel', wraplength=720,
                      justify='left').pack(anchor='w', pady=(8, 2))
        ttk.Label(self.body, text='Both conversions carry over equipment, items, logs, farm, Cha-Cha, guild card and '
                                  'the village story. At the end you get a report of what was carried over and what '
                                  'was not.',
                  style='Muted.TLabel', wraplength=760, justify='left').pack(anchor='w', pady=(10, 0))

    # ------------------------------------------------------------------ screen 3: configuration
    def show_config(self, mode):
        self.mode = mode
        self.tri = None
        self.clear()
        top = ttk.Frame(self.body)
        top.pack(fill='x', pady=(0, 12))
        ttk.Button(top, text='← Back', command=self.show_menu).pack(side='left')
        ttk.Label(top, text='%s · %s' % (MODES[mode][0], self.game(0)), style='H1.TLabel').pack(side='left', padx=14)

        outer = ttk.Frame(self.body)
        outer.pack(fill='both', expand=True)
        canvas = tk.Canvas(outer, bg=self.C['bg'], highlightthickness=0)
        sb = ttk.Scrollbar(outer, orient='vertical', command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        win = canvas.create_window((0, 0), window=inner, anchor='nw')
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(win, width=e.width))
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        for ev, dlt in (('<Button-4>', -1), ('<Button-5>', 1)):
            canvas.bind_all(ev, lambda e, dlt=dlt: canvas.yview_scroll(dlt, 'units'))
        canvas.bind_all('<MouseWheel>', lambda e: canvas.yview_scroll(-1 if e.delta > 0 else 1, 'units'))

        # --- 1. Tri save
        f = self.card(inner, '1. Tri save file', 'Any Tri version works (Europe, North America, Japan). The files are '
                                                 'data00 to data05, one per game FILE (FILE1 = data00); Dolphin: '
                                                 'Wii/title/00010000/524d4850 (Europe), 524d4845 (North America) or '
                                                 '524d484a (Japan), then data/nocopy/. It is only read.')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x')
        self.tri_lbl = ttk.Label(row, text='No file chosen', style='CardMuted.TLabel', wraplength=560,
                                 justify='left')
        self.tri_lbl.pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Choose file…', command=self.pick_tri).pack(side='right')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x', pady=(8, 0))
        ttk.Label(row, text='Character:', style='Card.TLabel').pack(side='left')
        self.char_var = tk.StringVar()
        self.char_cb = ttk.Combobox(row, textvariable=self.char_var, state='readonly', width=24)
        self.char_cb.pack(side='left', padx=8)
        self.char_cb.bind('<<ComboboxSelected>>', lambda e: self.char_changed())
        self.tri_msg = ttk.Label(f, text='', style='CardMuted.TLabel', wraplength=720, justify='left')
        self.tri_msg.pack(anchor='w', pady=(6, 0))

        # --- 2. name
        f = self.card(inner, '2. Name in %s' % self.game(), 'It stays the Tri name, but you can change it (at most 10 '
                                              'characters%s). The new name also goes on the guild card.'
                      % (', or 6 Japanese ones' if self.target == 'jp' else '; Japanese characters cannot be shown'))
        self.name_var = tk.StringVar()
        self.name_var.trace_add('write', lambda *a: self.validate())
        ttk.Entry(f, textvariable=self.name_var, width=24, font=self.F['h2']).pack(anchor='w')
        self.name_msg = ttk.Label(f, text='', style='CardMuted.TLabel')
        self.name_msg.pack(anchor='w', pady=(4, 0))

        # --- 3. slot + output folder
        f = self.card(inner, '3. Where to save the hunter', 'Inside the folder you choose a new folder is created '
                                                           'with the hunter file, the report and the instructions '
                                                           'to put it on your 3DS or emulator. Nothing is ever '
                                                           'overwritten.')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x')
        ttk.Label(row, text='%s save slot you will put it in:' % self.game(), style='Card.TLabel').pack(side='left')
        self.slot_var = tk.StringVar(value=self.settings.get('slot', 'user2'))
        ttk.Combobox(row, textvariable=self.slot_var, state='readonly', width=8,
                     values=['user1', 'user2', 'user3']).pack(side='left', padx=8)
        ttk.Label(f, text='The slot must be empty in the game: it is the name of the file (user1, user2 or user3).',
                  style='CardMuted.TLabel', wraplength=720, justify='left').pack(anchor='w', pady=(4, 8))
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x')
        self.out_var = tk.StringVar()
        self.out_var.trace_add('write', lambda *a: self.validate())
        ttk.Label(row, textvariable=self.out_var, style='Path.TLabel', wraplength=560,
                  justify='left').pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Choose folder…', command=self.pick_out).pack(side='right')

        bar = ttk.Frame(self.body)
        bar.pack(fill='x', pady=(10, 0))
        self.go = ttk.Button(bar, text='Convert', style='Accent.TButton', command=self.start)
        self.go.pack(side='right')
        self.go_msg = ttk.Label(bar, text='', style='Muted.TLabel', wraplength=600, justify='left')
        self.go_msg.pack(side='left')

        if self.settings.get('out_dir') and os.path.isdir(self.settings['out_dir']):
            self.out_var.set(self.settings['out_dir'])
        self.validate()

    # --- Tri
    def pick_tri(self):
        start = os.path.dirname(self.settings.get('tri_path', '')) or None
        p = self.ask_path(False, 'Choose your Monster Hunter Tri save (data00-data05)', start)
        if p:
            self.set_tri(p)

    def set_tri(self, p):
        try:
            info = ds.read_file(p)
        except (OSError, ValueError) as e:
            self.tri = None
            self.char_cb['values'] = []
            self.char_var.set('')
            self.tri_lbl.configure(text=p, style='CardMuted.TLabel')
            why = {'size': 'it is not a Monster Hunter Tri save (wrong size)',
                   'empty': 'the save holds no characters'}.get(str(e), str(e))
            self.tri_msg.configure(text='This file cannot be used: %s.' % why, style='Bad.TLabel')
            self.validate()
            return
        self.tri = dict(path=p, info=info)
        self.settings['tri_path'] = p
        self.tri_lbl.configure(text=p, style='Path.TLabel')
        reg = next((v[0] for k, v in ds.TITLES.items() if k in p.lower()), None)
        self.tri['region'] = {'eu': 'Europe', 'us': 'North America', 'jp': 'Japan'}.get(reg)
        self.char_cb['values'] = ['%d · %s' % (slot + 1, name) for slot, name in info['chars']]
        cur = next((k for k, (slot, _) in enumerate(info['chars']) if slot == info['current']), 0)
        self.char_cb.current(cur)
        found = ('Tri version: %s (from the folder name). ' % self.tri['region']) if self.tri['region'] else ''
        self.tri_msg.configure(text=found if info['checksum_ok'] else
                               found + 'Warning: the file\'s integrity check does not match. If you can, save again '
                               'in the game and export the file again.',
                               style='CardMuted.TLabel' if info['checksum_ok'] else 'Bad.TLabel')
        self.char_changed()

    def char_changed(self):
        if not self.tri:
            return
        slot, name = self.tri['info']['chars'][self.char_cb.current()]
        self.tri['slot'] = slot
        self.name_var.set(name)
        self.validate()

    # --- output
    def pick_out(self):
        p = self.ask_path(True, 'Folder in which to create the %s hunter' % self.game(), self.out_var.get() or None)
        if p:
            self.out_var.set(p)

    # --- validation
    def validate(self):
        if not hasattr(self, 'go'):
            return
        from .convert import name_error
        problems = []
        if not self.tri:
            problems.append('choose the Tri save')
            self.name_msg.configure(text='Filled in when you choose the character.', style='CardMuted.TLabel')
        else:
            err = name_error(self.name_var.get(), self.target)
            self.name_msg.configure(text=err or '%d/10 characters' % len(self.name_var.get().strip()),
                                    style='Bad.TLabel' if err else 'CardMuted.TLabel')
            if err:
                problems.append('fix the name')
        if not self.out_var.get():
            problems.append('choose where to save it')
        elif not os.path.isdir(self.out_var.get()):
            problems.append('the chosen folder no longer exists')
        self.go.state(['disabled'] if problems else ['!disabled'])
        self.go_msg.configure(text=('First: ' + '; '.join(problems) + '.') if problems else '')

    # ------------------------------------------------------------------ screen 3: conversion
    def start(self):
        target = self.target
        self.settings.update(out_dir=self.out_var.get(), slot=self.slot_var.get())
        self.save_settings()
        job = dict(tri=self.tri['path'], slot=self.tri['slot'], name=self.name_var.get().strip(), mode=self.mode,
                   out=self.out_var.get(), u3slot=self.slot_var.get(), target=target)
        self.show_progress()
        threading.Thread(target=self.worker, args=(job,), daemon=True).start()
        self.after(100, self.poll)

    def worker(self, job):
        try:
            from .convert import convert
            u, rep, t = convert(job['tri'], job['slot'], port=job['mode'], name=job['name'],
                                progress=lambda m: self.q.put(('step', m)), target=job['target'])
            from .region3g import export, TARGETS
            data = export(u, rep, job['target'])
            name = u.name()
            self.q.put(('step', 'Writing the files'))
            safe = ''.join(c if c.isalnum() or c in ' -_' else '_' for c in name)
            folder = unique_dir(job['out'], '%s - %s' % (VERSIONS[job['target']][3], safe))
            os.makedirs(folder)
            path = os.path.join(folder, job['u3slot'])
            with open(path + '.tmp', 'wb') as f:
                f.write(data)
            os.replace(path + '.tmp', path)
            r = rep.as_dict()
            with open(os.path.join(folder, 'report.txt'), 'w', encoding='utf-8') as f:
                f.write(report_text(r))
            with open(os.path.join(folder, 'README.txt'), 'w', encoding='utf-8') as f:
                game, title = TARGETS[job['target']]
                f.write(README.format(name=name, slot=job['u3slot'], n=job['u3slot'][-1], game=game, title=title,
                                      mode=MODES[job['mode']][0]))
            self.q.put(('done', dict(report=r, name=name, folder=folder, path=path)))
        except Exception as e:                       # noqa: BLE001 - shown to the user
            self.q.put(('error', '%s: %s' % (type(e).__name__, e)))

    def show_progress(self):
        self.clear()
        ttk.Label(self.body, text='Converting…', style='H1.TLabel').pack(anchor='w')
        self.step_lbl = ttk.Label(self.body, text='', style='Muted.TLabel')
        self.step_lbl.pack(anchor='w', pady=(8, 6))
        self.pb = ttk.Progressbar(self.body, mode='indeterminate', style='Bar.Horizontal.TProgressbar')
        self.pb.pack(fill='x')
        self.pb.start(12)

    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == 'step':
                    self.step_lbl.configure(text=val)
                elif kind == 'done':
                    self.show_result(val)
                    return
                elif kind == 'error':
                    self.show_error(val)
                    return
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def show_error(self, msg):
        self.clear()
        ttk.Label(self.body, text='Conversion failed', style='H1.TLabel').pack(anchor='w', pady=(0, 12))
        f = self.card(self.body)
        ttk.Label(f, text=msg, style='Bad.TLabel', wraplength=720, justify='left').pack(anchor='w')
        ttk.Label(f, text='Your Tri save was not modified.', style='CardMuted.TLabel').pack(anchor='w', pady=(6, 0))
        ttk.Button(self.body, text='← Back to the settings',
                   command=lambda: self.show_config(self.mode)).pack(anchor='w')

    def show_result(self, res):
        self.clear()
        ttk.Label(self.body, text='Done: %s is ready for %s' % (res['name'], self.game()), style='H1.TLabel').pack(anchor='w')
        f = self.card(self.body)
        f.pack_configure(pady=(12, 12))
        ttk.Label(f, text='Created the folder:', style='Card.TLabel').pack(anchor='w')
        ttk.Label(f, text=res['folder'], style='Path.TLabel', wraplength=760, justify='left').pack(anchor='w')
        ttk.Label(f, text='Inside you will find the file "%s" to copy into your %s saves, report.txt and README.txt '
                          'with the instructions for 3DS (Checkpoint) and emulators.'
                          % (os.path.basename(res['path']), self.game()), style='CardMuted.TLabel', wraplength=760,
                  justify='left').pack(anchor='w', pady=(6, 0))
        bar = ttk.Frame(self.body)
        bar.pack(fill='x', pady=(0, 10))
        ttk.Button(bar, text='Open the folder', style='Accent.TButton',
                   command=lambda: self.open_folder(res['folder'])).pack(side='left')
        ttk.Button(bar, text='New conversion', command=self.show_versions).pack(side='left', padx=8)

        txtf = ttk.Frame(self.body)
        txtf.pack(fill='both', expand=True)
        C = self.C
        txt = tk.Text(txtf, wrap='word', bg=C['surface'], fg=C['ink'], relief='solid', bd=1, padx=14, pady=10,
                      font=self.F['base'], highlightthickness=0)
        sb = ttk.Scrollbar(txtf, orient='vertical', command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        for key, title, color in SECTIONS:
            items = res['report'].get(key) or []
            if not items:
                continue
            txt.tag_configure(key, foreground=C[color], font=self.F['h2'], spacing1=10, spacing3=4)
            txt.insert('end', '%s (%d)\n' % (title, len(items)), key)
            for it in items:
                txt.insert('end', '•  %s\n' % it)
        txt.configure(state='disabled')

    def open_folder(self, d):
        try:
            if os.name == 'nt':
                os.startfile(d)                       # noqa: S606
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', d])
            else:
                subprocess.Popen(['xdg-open', d])
        except OSError:
            pass


def main():
    App().mainloop()


if __name__ == '__main__':
    main()
