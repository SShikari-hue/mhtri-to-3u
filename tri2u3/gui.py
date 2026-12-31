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
import re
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

APP_TITLE = 'MHTri -> MH3U/MH3G save converter'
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


# what the system's dynamic loader prints when a program cannot load its libraries
LOADER_ERROR = re.compile(r"error while loading shared libraries|version `[^']*' not found|symbol lookup error|"
                          r"undefined symbol")


def host_env():
    """Environment for the desktop's own programs (file dialogs, file manager, settings).
    A PyInstaller app on Linux puts its bundled libraries first in LD_LIBRARY_PATH; a system program started with
    them (kdialog, zenity, xdg-open) loads the bundled, older copies and crashes. The original value is restored."""
    env = dict(os.environ)
    if getattr(sys, 'frozen', False) and os.name != 'nt' and sys.platform != 'darwin':
        for var in ('LD_LIBRARY_PATH',):
            orig = env.pop(var + '_ORIG', None)
            if orig is not None:
                env[var] = orig
            else:
                env.pop(var, None)
    return env


def system_dark():
    try:
        if os.name == 'nt':
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k:
                return winreg.QueryValueEx(k, 'AppsUseLightTheme')[0] == 0
        if sys.platform == 'darwin':
            r = subprocess.run(['defaults', 'read', '-g', 'AppleInterfaceStyle'], capture_output=True, text=True,
                               timeout=2, env=host_env())
            return 'dark' in r.stdout.lower()
        r = subprocess.run(['gsettings', 'get', 'org.gnome.desktop.interface', 'color-scheme'],
                           capture_output=True, text=True, timeout=2, env=host_env())
        if 'dark' in r.stdout.lower():
            return True
        kde = os.path.expanduser('~/.config/kdeglobals')
        if os.path.exists(kde):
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


def error_text(e):
    """What went wrong, in words, for the error screen."""
    import errno
    where = getattr(e, 'filename', None)
    if isinstance(e, FileExistsError):
        return ('The file %s already exists: nothing was overwritten. Another hunter is in that slot (maybe written '
                'meanwhile): choose an empty slot.' % where)
    if isinstance(e, PermissionError):
        return 'The app may not write in %s: choose another folder.' % (os.path.dirname(where) if where else 'it')
    if isinstance(e, OSError) and e.errno == errno.ENOSPC:
        return 'The disk is full: free some space or choose another folder.'
    if isinstance(e, OSError) and where:
        return 'Cannot use %s: %s.' % (where, e.strerror or e)
    if isinstance(e, ValueError):
        return str(e)
    return '%s: %s' % (type(e).__name__, e)


def unique_dir(parent, name):
    d, n = os.path.join(parent, name), 1
    while os.path.exists(d):
        n += 1
        d = os.path.join(parent, '%s (%d)' % (name, n))
    return d


def hunter_name(data):
    return data[7:7 + 0x19].split(b'\0')[0].decode('utf-8', 'replace')


def relocate_hunter(path, how, target):
    """Moves the hunter file at path out of the way: how = ('slot', 'user3') into another slot of the same folder,
    or ('folder', dir) into a new folder inside dir. The copy is written and read back before the original goes.
    Returns the report line."""
    if not how:
        raise RuntimeError('slot %s is taken' % os.path.basename(path))
    data = open(path, 'rb').read()
    name, slot = hunter_name(data), os.path.basename(path)
    if how[0] == 'slot':
        dst = os.path.join(os.path.dirname(path), how[1])
        where = 'slot %s' % how[1]
    else:
        safe = ''.join(c if c.isalnum() or c in ' -_' else '_' for c in name) or 'hunter'
        d = unique_dir(how[1], '%s - %s (was %s)' % (VERSIONS[target][3], safe, slot))
        os.makedirs(d)
        dst = os.path.join(d, slot)
        where = d
    with open(dst, 'xb') as f:                       # 'x': never overwrites
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if open(dst, 'rb').read() != data:
        raise OSError('the copy of %s in %s does not match: nothing was changed' % (slot, where))
    os.remove(path)
    return 'The hunter that was in %s (%s) was moved to %s.' % (slot, name, where)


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
        for k in ('out_dir', 'tri_path', 'move_path'):   # folders are never remembered (older versions saved them)
            self.settings.pop(k, None)
        self.mode = None
        self.target = self.settings.get('target') if self.settings.get('target') in VERSIONS else 'na'
        self.tri = None
        self.q = queue.Queue()
        self.k = max(1.0, float(self.tk.call('tk', 'scaling')) / (96 / 72))   # 1 at 96 dpi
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
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.minsize(min(self.px(720), sw - 40), min(self.px(520), sh - 80))
        self.geometry('%dx%d' % (min(self.px(860), sw - 40), min(self.px(760), sh - 80)))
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
        for ev in ('<Button-4>', '<Button-5>', '<MouseWheel>'):    # wheel bindings of the previous screen's list
            self.unbind_all(ev)
        for w in self.body.winfo_children():
            w.destroy()

    def card(self, parent, title=None, hint=None):
        f = ttk.Frame(parent, style='Card.TFrame', padding=(16, 12))
        f.pack(fill='x', pady=(0, 12))
        if title:
            ttk.Label(f, text=title, style='H2.TLabel').pack(anchor='w')
        if hint:
            ttk.Label(f, text=hint, style='CardMuted.TLabel', wraplength=self.px(720), justify='left').pack(anchor='w',
                                                                                             pady=(2, 8))
        return f

    def px(self, n):
        """n pixels at 100 % scaling -> pixels on this screen (Windows 125-200 %, HiDPI Linux): fonts grow with the
        DPI, so window size and text widths must grow with them."""
        return round(n * self.k)

    def scrolled(self):
        """A vertically scrolling area filling the rest of the screen; the scroll bar shows only when needed."""
        outer = ttk.Frame(self.body)
        outer.pack(fill='both', expand=True)
        canvas = tk.Canvas(outer, bg=self.C['bg'], highlightthickness=0)
        sb = ttk.Scrollbar(outer, orient='vertical', command=canvas.yview)
        inner = ttk.Frame(canvas)
        win = canvas.create_window((0, 0), window=inner, anchor='nw')

        def fit(_e=None):
            canvas.configure(scrollregion=(0, 0, inner.winfo_reqwidth(), inner.winfo_reqheight()))
            if inner.winfo_reqheight() > canvas.winfo_height() > 1:
                sb.pack(side='right', fill='y', before=canvas)
            else:
                sb.pack_forget()
                canvas.yview_moveto(0)
        inner.bind('<Configure>', fit)
        canvas.bind('<Configure>', lambda e: (canvas.itemconfigure(win, width=e.width), fit()))
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side='left', fill='both', expand=True)

        def wheel(units):
            if sb.winfo_ismapped():
                canvas.yview_scroll(units, 'units')
        for ev, dlt in (('<Button-4>', -1), ('<Button-5>', 1)):
            canvas.bind_all(ev, lambda e, dlt=dlt: wheel(dlt))
        canvas.bind_all('<MouseWheel>', lambda e: wheel(-1 if e.delta > 0 else 1))
        return inner

    def bottom_bar(self):
        """The row with the main button: packed first at the bottom, so a small window squeezes the list, never it."""
        bar = ttk.Frame(self.body)
        bar.pack(side='bottom', fill='x', pady=(10, 0), before=self.body.winfo_children()[0])
        return bar

    def ask_path(self, folder, title, start=None):
        """The desktop's native dialog where available (Windows/macOS: Tk's own; Linux: kdialog/zenity)."""
        if getattr(self, '_asking', False):
            return ''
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

                def run():
                    try:
                        res['r'] = subprocess.run(cmd, capture_output=True, text=True, env=host_env())
                    except OSError:
                        pass
                th = threading.Thread(target=run, daemon=True)
                th.start()
                self._asking = True                      # a second click does not open a second dialog
                try:
                    while th.is_alive():
                        self.update()
                        time.sleep(0.03)
                finally:
                    self._asking = False
                r = res.get('r')
                if r is not None and r.returncode == 0:
                    return r.stdout.strip()
                broken = r is None or LOADER_ERROR.search(r.stderr or '') or 'cannot open display' in r.stderr
                if r is not None and r.returncode == 1 and not broken:   # closed / cancelled (kdialog, zenity)
                    return ''
                # the program could not start or crashed: fall back to Tk's own dialog
        if folder:
            return filedialog.askdirectory(parent=self, initialdir=start, title=title)
        return filedialog.askopenfilename(parent=self, initialdir=start, title=title)

    # ------------------------------------------------------------------ screen 1: game version
    def show_versions(self):
        self.clear()
        ttk.Label(self.body, text='Monster Hunter Tri to 3DS', style='H1.TLabel').pack(anchor='w')
        inner = self.scrolled()
        ttk.Label(inner, text='Converts a Monster Hunter Tri (Wii) hunter into a hunter for the 3DS game. Your '
                                  'Tri save is only read: the new hunter is created in a folder of your choice.\n'
                                  'Which version of the game do you have?',
                  style='Muted.TLabel', wraplength=self.px(760), justify='left').pack(anchor='w', pady=(4, 22))
        for key in ('na', 'jp'):
            title, region, _, _, comment = VERSIONS[key]
            f = self.card(inner)
            ttk.Button(f, text='%s  —  %s' % (title, region), style='Mode.TButton',
                       command=lambda k=key: self.pick_version(k)).pack(fill='x')
            ttk.Label(f, text=comment, style='CardMuted.TLabel', wraplength=self.px(720),
                      justify='left').pack(anchor='w', pady=(8, 2))
        ttk.Label(inner, text='Already playing on 3DS?', style='Muted.TLabel').pack(anchor='w', pady=(14, 6))
        f = self.card(inner)
        ttk.Button(f, text='Move a hunter between MH3 Ultimate and Monster Hunter 3G', style='Mode.TButton',
                   command=self.show_move).pack(fill='x')
        ttk.Label(f, text='Takes a hunter file (user1, user2 or user3) of either 3DS game and makes the same hunter '
                          'for the other one, both ways. No Tri save needed.', style='CardMuted.TLabel',
                  wraplength=self.px(720), justify='left').pack(anchor='w', pady=(8, 2))
        f = self.card(inner)
        ttk.Button(f, text='Merge hunters into a new one', style='Mode.TButton',
                   command=self.show_merge).pack(fill='x')
        ttk.Label(f, text='Adds up one or more Tri hunters and one or more MH3 Ultimate / 3G hunters into a NEW hunter '
                          'for the game you choose: money, items, equipment, hunts, quests and unlocks of all of '
                          'them.', style='CardMuted.TLabel', wraplength=self.px(720), justify='left').pack(anchor='w',
                                                                                                pady=(8, 2))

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
        inner = self.scrolled()
        ttk.Label(inner, text='How should the story be converted?',
                  style='Muted.TLabel', wraplength=self.px(760), justify='left').pack(anchor='w', pady=(10, 22))
        for key in ('auto', 'manual'):
            title, comment = MODES[key]
            f = self.card(inner)
            ttk.Button(f, text=title, style='Mode.TButton',
                       command=lambda k=key: self.show_config(k)).pack(fill='x')
            ttk.Label(f, text=comment, style='CardMuted.TLabel', wraplength=self.px(720),
                      justify='left').pack(anchor='w', pady=(8, 2))
        ttk.Label(inner, text='Both conversions carry over equipment, items, logs, farm, Cha-Cha, guild card and '
                                  'the village story. At the end you get a report of what was carried over and what '
                                  'was not.',
                  style='Muted.TLabel', wraplength=self.px(760), justify='left').pack(anchor='w', pady=(10, 0))

    # ------------------------------------------------------------------ screen 3: configuration
    def show_config(self, mode):
        self.mode = mode
        self.tri = None
        self.clear()
        top = ttk.Frame(self.body)
        top.pack(fill='x', pady=(0, 12))
        ttk.Button(top, text='← Back', command=self.show_menu).pack(side='left')
        ttk.Label(top, text='%s · %s' % (MODES[mode][0], self.game(0)), style='H1.TLabel').pack(side='left', padx=14)

        inner = self.scrolled()

        # --- 1. Tri save
        f = self.card(inner, '1. Tri save file', 'Any Tri version works (Europe, North America, Japan). The files are '
                                                 'data00 to data05, one per game FILE (FILE1 = data00); Dolphin: '
                                                 'Wii/title/00010000/524d4850 (Europe), 524d4845 (North America) or '
                                                 '524d484a (Japan), then data/nocopy/. It is only read.')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x')
        self.tri_lbl = ttk.Label(row, text='No file chosen', style='CardMuted.TLabel', wraplength=self.px(560),
                                 justify='left')
        self.tri_lbl.pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Choose file…', command=self.pick_tri).pack(side='right')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x', pady=(6, 0))
        ttk.Button(row, text='Find in Dolphin', command=lambda: self.find_dolphin(self.set_tri, self.tri_msg)).pack(
            side='right')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x', pady=(8, 0))
        ttk.Label(row, text='Character:', style='Card.TLabel').pack(side='left')
        self.char_var = tk.StringVar()
        self.char_cb = ttk.Combobox(row, textvariable=self.char_var, state='readonly', width=24)
        self.char_cb.pack(side='left', padx=8)
        self.char_cb.bind('<<ComboboxSelected>>', lambda e: self.char_changed())
        self.tri_msg = ttk.Label(f, text='', style='CardMuted.TLabel', wraplength=self.px(720), justify='left')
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
                                                           'to put it on your 3DS or emulator. "Find in Azahar" '
                                                           'instead puts the hunter file straight into the game\'s '
                                                           'saves, in the slot you pick: a hunter already there '
                                                           'is first moved to a free slot or a folder.')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x')
        ttk.Label(row, text='%s save slot you will put it in:' % self.game(), style='Card.TLabel').pack(side='left')
        self.slot_var = tk.StringVar(value=self.settings.get('slot', 'user2'))
        ttk.Combobox(row, textvariable=self.slot_var, state='readonly', width=8,
                     values=['user1', 'user2', 'user3']).pack(side='left', padx=8)
        ttk.Label(f, text='The slot must be empty in the game: it is the name of the file (user1, user2 or user3).',
                  style='CardMuted.TLabel', wraplength=self.px(720), justify='left').pack(anchor='w', pady=(4, 8))
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x')
        self.out_var = tk.StringVar()
        self.out_var.trace_add('write', lambda *a: self.validate())
        ttk.Label(row, textvariable=self.out_var, style='Path.TLabel', wraplength=self.px(560),
                  justify='left').pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Choose folder…', command=self.pick_out).pack(side='right')
        self.out_extras(f)

        bar = self.bottom_bar()
        self.go = ttk.Button(bar, text='Convert', style='Accent.TButton', command=self.start)
        self.go.pack(side='right')
        self.go_msg = ttk.Label(bar, text='', style='Muted.TLabel', wraplength=self.px(600), justify='left')
        self.go_msg.pack(side='left')

        self.validate()

    # ------------------------------------------------------------------ 3U <-> 3G
    def show_move(self):
        self.mode = 'move'
        self.mv = None
        self.clear()
        top = ttk.Frame(self.body)
        top.pack(fill='x', pady=(0, 12))
        ttk.Button(top, text='← Back', command=self.show_versions).pack(side='left')
        ttk.Label(top, text='MH3 Ultimate ⇄ Monster Hunter 3G', style='H1.TLabel').pack(side='left', padx=14)
        inner = self.scrolled()

        f = self.card(inner, '1. Hunter file', 'The file user1, user2 or user3 of MH3 Ultimate (North America / '
                                                   'Europe) or Monster Hunter 3G: the game is recognised from the '
                                                   'file. It is only read.')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x')
        self.mv_lbl = ttk.Label(row, text='No file chosen', style='CardMuted.TLabel', wraplength=self.px(560),
                                justify='left')
        self.mv_lbl.pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Choose file…', command=self.pick_move).pack(side='right')
        self.mv_msg = ttk.Label(f, text='', style='CardMuted.TLabel', wraplength=self.px(720), justify='left')
        self.mv_msg.pack(anchor='w', pady=(6, 0))

        f = self.card(inner, '2. Name', 'At most 10 characters (6 Japanese ones in 3G); MH3 Ultimate cannot show '
                                            'Japanese characters.')
        self.name_var = tk.StringVar()
        self.name_var.trace_add('write', lambda *a: self.validate_move())
        ttk.Entry(f, textvariable=self.name_var, width=24, font=self.F['h2']).pack(anchor='w')
        self.name_msg = ttk.Label(f, text='', style='CardMuted.TLabel')
        self.name_msg.pack(anchor='w', pady=(4, 0))

        f = self.card(inner, '3. Where to save the hunter', 'A new folder is created inside the folder you '
                                                               'choose, with the file, the report and the '
                                                               'instructions. "Find in Azahar" instead puts the file '
                                                               'straight into the game\'s saves, in the slot you '
                                                               'pick: a hunter already there is first moved to a '
                                                               'free slot or a folder.')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x')
        ttk.Label(row, text='Save slot you will put it in:', style='Card.TLabel').pack(side='left')
        self.slot_var = tk.StringVar(value=self.settings.get('slot', 'user2'))
        ttk.Combobox(row, textvariable=self.slot_var, state='readonly', width=8,
                     values=['user1', 'user2', 'user3']).pack(side='left', padx=8)
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x', pady=(8, 0))
        self.out_var = tk.StringVar()
        self.out_var.trace_add('write', lambda *a: self.validate_move())
        ttk.Label(row, textvariable=self.out_var, style='Path.TLabel', wraplength=self.px(560),
                  justify='left').pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Choose folder…', command=self.pick_out).pack(side='right')
        self.out_extras(f)

        bar = self.bottom_bar()
        self.go = ttk.Button(bar, text='Move', style='Accent.TButton', command=self.start_move)
        self.go.pack(side='right')
        self.go_msg = ttk.Label(bar, text='', style='Muted.TLabel', wraplength=self.px(600), justify='left')
        self.go_msg.pack(side='left')
        self.validate_move()

    def pick_move(self):
        p = self.ask_path(False, 'Choose the hunter file (user1, user2 or user3)')
        if not p:
            return
        from . import xregion
        self.mv_lbl.configure(text=p, style='Path.TLabel')
        try:
            data = open(p, 'rb').read()
            side = xregion.detect(data)
        except (OSError, ValueError) as e:
            self.mv = None
            self.mv_msg.configure(text='This file cannot be used: %s' % e, style='Bad.TLabel')
            self.validate_move()
            return
        name = data[7:7 + 0x19].split(b'\0')[0].decode('utf-8', 'replace')
        hr = int.from_bytes(data[4 + 0x5A20:4 + 0x5A22] if side == 'u3' else data[4 + 0x5BA8:4 + 0x5BAA], 'little')
        self.mv = dict(path=p, data=data, side=side, dst='jp' if side == 'u3' else 'na')
        self.target = self.mv['dst']
        self.mv_msg.configure(text='%s hunter "%s", HR %d  →  will become a %s hunter.' % (
            'MH3 Ultimate' if side == 'u3' else 'Monster Hunter 3G', name, hr,
            'Monster Hunter 3G' if side == 'u3' else 'MH3 Ultimate'), style='CardMuted.TLabel')
        self.name_var.set(name)
        self.validate_move()

    def validate_move(self):
        if not hasattr(self, 'go'):
            return
        from . import xregion
        problems = []
        if not self.mv:
            problems.append('choose the hunter file')
        else:
            n = self.name_var.get().strip()
            err = ('The name is empty.' if not n else
                   'At most 10 characters.' if len(n) > 10 or len(n.encode('utf-8')) >= 0x19 else
                   xregion.name_problem(n, 'u3' if self.mv['dst'] == 'na' else '3g'))
            self.name_msg.configure(text=err or '%d/10 characters' % len(n),
                                    style='Bad.TLabel' if err else 'CardMuted.TLabel')
            if err:
                problems.append('fix the name')
        problems += self.out_problems()
        self.go.state(['disabled'] if problems else ['!disabled'])
        self.go_msg.configure(text=('First: ' + '; '.join(problems) + '.') if problems else '')

    def start_move(self):
        self.settings.update(slot=self.slot_var.get())
        self.save_settings()
        self.target = self.mv['dst']
        job = dict(data=self.mv['data'], name=self.name_var.get().strip(), out=self.out_var.get(),
                   u3slot=self.slot_var.get(), target=self.target, install=bool(self.out_auto),
                   relocate=self.out_relocate())
        self.show_progress()
        threading.Thread(target=self.worker_move, args=(job,), daemon=True).start()
        self.after(100, self.poll)

    def worker_move(self, job):
        try:
            from . import xregion
            from .region3g import TARGETS
            data, dst, rep = xregion.translate(job['data'], job['name'])
            name = job['name']
            r = rep.as_dict()
            if job['install']:
                r['info'] = [x for x in r.get('info', []) if not x.startswith('Put the file in')]
                folder, moved = self.install(job, data)
                if moved:
                    r['info'] = [moved] + r['info']
                self.q.put(('done', dict(report=r, name=name, folder=folder, path=os.path.join(folder, job['u3slot']),
                                         installed=True)))
                return
            safe = ''.join(c if c.isalnum() or c in ' -_' else '_' for c in name)
            folder = unique_dir(job['out'], '%s - %s' % (VERSIONS[job['target']][3], safe))
            os.makedirs(folder)
            path = os.path.join(folder, job['u3slot'])
            with open(path + '.tmp', 'wb') as f:
                f.write(data)
            os.replace(path + '.tmp', path)
            with open(os.path.join(folder, 'report.txt'), 'w', encoding='utf-8') as f:
                f.write(report_text(r))
            with open(os.path.join(folder, 'README.txt'), 'w', encoding='utf-8') as f:
                game, title = TARGETS[job['target']]
                f.write(README.format(name=name, slot=job['u3slot'], n=job['u3slot'][-1], game=game, title=title,
                                      mode='moved from %s' % ('Monster Hunter 3G' if dst == 'u3' else
                                                              'MH3 Ultimate'))
                        .replace('converted from Monster Hunter Tri', 'moved'))
            self.q.put(('done', dict(report=r, name=name, folder=folder, path=path)))
        except Exception as e:                       # noqa: BLE001 - shown to the user
            self.q.put(('error', error_text(e)))

    # ------------------------------------------------------------------ merge
    def show_merge(self):
        self.mode = 'merge'
        self.mg = []                                   # dict(kind 'tri'/'3ds', path, slot, label, name)
        self.clear()
        top = ttk.Frame(self.body)
        top.pack(fill='x', pady=(0, 8))
        ttk.Button(top, text='← Back', command=self.show_versions).pack(side='left')
        ttk.Label(top, text='Merge hunters', style='H1.TLabel').pack(side='left', padx=14)

        inner = self.scrolled()

        f = self.card(inner, '1. Hunters to merge', 'Add as many as you like (at least two): Tri saves (data00-data05, '
                                                    'then pick the character) and MH3 Ultimate / 3G hunter files '
                                                    '(user1-user3). They are only read. Pick with the dot the hunter '
                                                    'whose name, looks and worn gear you keep.')
        self.mg_list = ttk.Frame(f, style='Row.TFrame')
        self.mg_list.pack(fill='x')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x', pady=(8, 0))
        ttk.Button(row, text='+ Tri save…', command=self.merge_add_tri).pack(side='left')
        ttk.Button(row, text='+ 3U / 3G hunter…', command=self.merge_add_3ds).pack(side='left', padx=8)
        ttk.Button(row, text='+ Tri save from Dolphin',
                   command=lambda: self.find_dolphin(self.merge_add_tri, self.mg_msg)).pack(side='left')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x', pady=(6, 0))
        ttk.Button(row, text='+ 3U / 3G hunter from Azahar', command=self.merge_from_azahar).pack(side='left')
        self.mg_msg = ttk.Label(f, text='', style='CardMuted.TLabel', wraplength=self.px(720), justify='left')
        self.mg_msg.pack(anchor='w', pady=(6, 0))
        self.ident_var = tk.IntVar(value=0)
        self.mg_ident = None                          # the entry of self.mg whose looks / name / gear are kept

        f = self.card(inner, '2. Game of the new hunter', None)
        self.mg_target = tk.StringVar(value=self.settings.get('target', 'na'))
        for key in ('na', 'jp'):
            title, region = VERSIONS[key][:2]
            ttk.Radiobutton(f, text='%s (%s)' % (title, region), value=key, variable=self.mg_target,
                            command=self.validate_merge).pack(anchor='w')
        self.mg_port = tk.StringVar(value='auto')
        self.mg_port_box = ttk.Frame(f, style='Row.TFrame')
        self.mg_port_box.pack(fill='x', pady=(8, 0))
        ttk.Label(self.mg_port_box, text='Tri port story:', style='Card.TLabel').pack(side='left')
        for key in ('auto', 'manual'):
            ttk.Radiobutton(self.mg_port_box, text=MODES[key][0], value=key, variable=self.mg_port).pack(side='left',
                                                                                                         padx=6)
        # experience: by default the highest of the hunters is kept; these add it up instead
        self.mg_sum_hr = tk.BooleanVar(value=False)
        self.mg_sum_comp = tk.BooleanVar(value=False)
        ttk.Label(f, text='Experience (unticked: the highest of the hunters is kept):',
                  style='Card.TLabel').pack(anchor='w', pady=(10, 0))
        ttk.Checkbutton(f, text='Add up the HR points of all hunters', variable=self.mg_sum_hr).pack(anchor='w')
        ttk.Checkbutton(f, text="Add up Cha-Cha's and Kayamba's experience of all hunters",
                        variable=self.mg_sum_comp).pack(anchor='w')

        f = self.card(inner, '3. Name', 'Filled in from the hunter you keep; you can change it.')
        self.name_var = tk.StringVar()
        self.name_var.trace_add('write', lambda *a: self.validate_merge())
        ttk.Entry(f, textvariable=self.name_var, width=24, font=self.F['h2']).pack(anchor='w')
        self.name_msg = ttk.Label(f, text='', style='CardMuted.TLabel')
        self.name_msg.pack(anchor='w', pady=(4, 0))

        f = self.card(inner, '4. Where to save the new hunter', 'A new folder is created inside the folder you choose, '
                                                               'with the file, the report and the instructions. '
                                                               '"Find in Azahar" instead puts the file straight into '
                                                               'the game\'s saves, in the slot you pick: a '
                                                               'hunter already there is first moved to a free '
                                                               'slot or a folder.')
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x')
        ttk.Label(row, text='Save slot you will put it in:', style='Card.TLabel').pack(side='left')
        self.slot_var = tk.StringVar(value=self.settings.get('slot', 'user2'))
        ttk.Combobox(row, textvariable=self.slot_var, state='readonly', width=8,
                     values=['user1', 'user2', 'user3']).pack(side='left', padx=8)
        row = ttk.Frame(f, style='Row.TFrame')
        row.pack(fill='x', pady=(8, 0))
        self.out_var = tk.StringVar()
        self.out_var.trace_add('write', lambda *a: self.validate_merge())
        ttk.Label(row, textvariable=self.out_var, style='Path.TLabel', wraplength=self.px(560),
                  justify='left').pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Choose folder…', command=self.pick_out).pack(side='right')
        self.out_extras(f)

        bar = self.bottom_bar()
        self.go = ttk.Button(bar, text='Merge', style='Accent.TButton', command=self.start_merge)
        self.go.pack(side='right')
        self.go_msg = ttk.Label(bar, text='', style='Muted.TLabel', wraplength=self.px(600), justify='left')
        self.go_msg.pack(side='left')
        self.merge_redraw()

    def merge_add_tri(self, p=None):
        p = p or self.ask_path(False, 'Choose a Monster Hunter Tri save (data00-data05)')
        if not p:
            return
        try:
            info = ds.read_file(p)
        except (OSError, ValueError) as e:
            self.mg_msg.configure(text='%s cannot be used: %s.' % (os.path.basename(p), {
                'size': 'not a Tri save', 'empty': 'no characters'}.get(str(e), e)), style='Bad.TLabel')
            return
        added = 0
        for slot, name in info['chars']:              # every character of the file; remove the ones you do not want
            added += self.merge_append(dict(kind='tri', path=p, slot=slot, name=name,
                                            label='Tri  ·  %s  (%s, character %d)' % (name, os.path.basename(p),
                                                                                     slot + 1)))
        self.mg_msg.configure(text='' if added else '%s is already in the list.' % os.path.basename(p),
                              style='CardMuted.TLabel' if added else 'Bad.TLabel')
        self.merge_redraw()

    def merge_from_azahar(self):
        """Adds MH3 Ultimate / 3G hunters from the emulators' save folders (Azahar, Lime3DS, Citra)."""
        from . import emufind
        found = []
        for target in ('na', 'jp'):
            for f in emufind.save_folders_3ds(target):
                for slot in f['used']:
                    p = os.path.join(f['folder'], slot)
                    try:
                        name = hunter_name(open(p, 'rb').read())
                    except OSError:
                        continue
                    found.append((p, '%s  ·  %s  (%s, %s)\n%s' % (name, slot, f['label'], f['emulator'], f['folder'])))
        if not found:
            self.mg_msg.configure(text='No MH3 Ultimate or 3G hunter found in Azahar\'s save folders. Choose the file '
                                       'yourself (user1-user3).', style='Bad.TLabel')
            return
        picked = [0] if len(found) == 1 else self.choose_one(
            'Hunters in Azahar', 'Which hunters do you want to add?', [o for _, o in found], many=True)
        if not picked:
            return
        for i in picked:
            self.merge_add_3ds(found[i][0], redraw=False)
        self.merge_redraw()

    def merge_add_3ds(self, p=None, redraw=True):
        p = p or self.ask_path(False, 'Choose an MH3 Ultimate or 3G hunter file (user1, user2 or user3)')
        if not p:
            return
        from . import xregion
        try:
            data = open(p, 'rb').read()
            side = xregion.detect(data)
        except (OSError, ValueError) as e:
            self.mg_msg.configure(text='%s cannot be used: %s' % (os.path.basename(p), e), style='Bad.TLabel')
            return
        name = hunter_name(data)
        game = '3U' if side == 'u3' else '3G'
        added = self.merge_append(dict(kind='3ds', path=p, slot=None, name=name,
                                       label='%s  ·  %s  (%s)' % (game, name, os.path.basename(p))))
        self.mg_msg.configure(text='' if added else '%s is already in the list.' % os.path.basename(p),
                              style='CardMuted.TLabel' if added else 'Bad.TLabel')
        if redraw:
            self.merge_redraw()

    def merge_append(self, m):
        """Adds a hunter unless the same file (and Tri character) is already listed: it would be counted twice."""
        key = (os.path.normcase(os.path.realpath(m['path'])), m['slot'])
        if any((os.path.normcase(os.path.realpath(x['path'])), x['slot']) == key for x in self.mg):
            return False
        self.mg.append(m)
        return True

    def merge_remove(self, k):
        del self.mg[k]
        self.merge_redraw()

    def merge_ordered(self):
        """Tri sources first (the merge engine numbers them that way)."""
        return [m for m in self.mg if m['kind'] == 'tri'] + [m for m in self.mg if m['kind'] == '3ds']

    def merge_redraw(self):
        for w in self.mg_list.winfo_children():
            w.destroy()
        self.mg[:] = self.merge_ordered()
        if not self.mg:
            ttk.Label(self.mg_list, text='No hunter added yet.', style='CardMuted.TLabel').pack(anchor='w')
        for k, m in enumerate(self.mg):
            row = ttk.Frame(self.mg_list, style='Row.TFrame')
            row.pack(fill='x', pady=1)
            ttk.Radiobutton(row, text=m['label'], value=k, variable=self.ident_var,
                            command=lambda m=m: self.merge_set_ident(m)).pack(side='left')
            ttk.Button(row, text='Remove', command=lambda k=k: self.merge_remove(k)).pack(side='right')
        # the chosen hunter is followed by identity, not by position: the list is reordered (Tri first) and shrinks
        if not any(m is self.mg_ident for m in self.mg):
            self.merge_set_ident(self.mg[0] if self.mg else None)
        else:
            self.ident_var.set(next(k for k, m in enumerate(self.mg) if m is self.mg_ident))
            self.merge_ident_changed()

    def merge_set_ident(self, m):
        """A new hunter chosen to keep: its name is proposed (a name typed for the same hunter stays)."""
        if m is not self.mg_ident and m is not None:
            self.name_var.set(m['name'])
        self.mg_ident = m
        if m is not None:
            self.ident_var.set(next(k for k, x in enumerate(self.mg) if x is m))
        self.merge_ident_changed()

    def merge_ident_changed(self):
        if any(m['kind'] == 'tri' for m in self.mg):
            self.mg_port_box.pack(fill='x', pady=(8, 0))
        else:
            self.mg_port_box.pack_forget()
        self.validate_merge()

    def validate_merge(self):
        if not hasattr(self, 'go'):
            return
        from .convert import name_error
        problems = []
        tgt = 'jp' if self.mg_target.get() == 'jp' else 'us'
        if len(self.mg) < 2:
            problems.append('add at least two hunters')
        if self.mg:
            err = name_error(self.name_var.get().strip(), tgt)
            self.name_msg.configure(text=err or '%d/10 characters' % len(self.name_var.get().strip()),
                                    style='Bad.TLabel' if err else 'CardMuted.TLabel')
            if err:
                problems.append('fix the name')
        problems += self.out_problems()
        self.go.state(['disabled'] if problems else ['!disabled'])
        self.go_msg.configure(text=('First: ' + '; '.join(problems) + '.') if problems else '')

    def start_merge(self):
        self.target = self.mg_target.get()
        self.settings.update(slot=self.slot_var.get(), target=self.target)
        self.save_settings()
        job = dict(tris=[(m['path'], m['slot']) for m in self.mg if m['kind'] == 'tri'],
                   u3s=[m['path'] for m in self.mg if m['kind'] == '3ds'],
                   identity=next(k for k, m in enumerate(self.mg) if m is self.mg_ident),
                   name=self.name_var.get().strip(), port=self.mg_port.get(), out=self.out_var.get(),
                   u3slot=self.slot_var.get(), target=self.target, install=bool(self.out_auto),
                   sum_hr=self.mg_sum_hr.get(), sum_comp=self.mg_sum_comp.get(), relocate=self.out_relocate())
        self.show_progress()
        threading.Thread(target=self.worker_merge, args=(job,), daemon=True).start()
        self.after(100, self.poll)

    def worker_merge(self, job):
        try:
            from . import merge
            from .region3g import TARGETS
            src = merge.load_sources(job['tris'], job['u3s'], job['port'], progress=lambda m: self.q.put(('step', m)))
            self.q.put(('step', 'Merging %d hunters' % len(src)))
            data, rep = merge.merge(src, job['identity'], 'jp' if job['target'] == 'jp' else 'us', job['name'],
                                    sum_hr=job['sum_hr'], sum_companions=job['sum_comp'])
            name = job['name']
            r = rep.as_dict()
            if job['install']:
                r['info'] = [x for x in r.get('info', []) if not x.startswith('Put the file in')]
                folder, moved = self.install(job, data)
                if moved:
                    r['info'] = [moved] + r['info']
                self.q.put(('done', dict(report=r, name=name, folder=folder, path=os.path.join(folder, job['u3slot']),
                                         installed=True)))
                return
            safe = ''.join(c if c.isalnum() or c in ' -_' else '_' for c in name)
            folder = unique_dir(job['out'], '%s - %s (merged)' % (VERSIONS[job['target']][3], safe))
            os.makedirs(folder)
            path = os.path.join(folder, job['u3slot'])
            with open(path + '.tmp', 'wb') as f:
                f.write(data)
            os.replace(path + '.tmp', path)
            with open(os.path.join(folder, 'report.txt'), 'w', encoding='utf-8') as f:
                f.write(report_text(r))
            with open(os.path.join(folder, 'README.txt'), 'w', encoding='utf-8') as f:
                game, title = TARGETS[job['target']]
                f.write(README.format(name=name, slot=job['u3slot'], n=job['u3slot'][-1], game=game, title=title,
                                      mode='merge of %d hunters' % len(src))
                        .replace('converted from Monster Hunter Tri', 'merged from several hunters'))
            self.q.put(('done', dict(report=r, name=name, folder=folder, path=path)))
        except Exception as e:                       # noqa: BLE001 - shown to the user
            self.q.put(('error', error_text(e)))

    # --- Tri
    def pick_tri(self):
        p = self.ask_path(False, 'Choose your Monster Hunter Tri save (data00-data05)')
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
            self.out_auto = None
            self.out_var.set(p)
            self.out_msg.configure(text='')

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
        problems += self.out_problems()
        self.go.state(['disabled'] if problems else ['!disabled'])
        self.go_msg.configure(text=('First: ' + '; '.join(problems) + '.') if problems else '')

    # ------------------------------------------------------------------ emulator folders
    def revalidate(self):
        {'move': self.validate_move, 'merge': self.validate_merge}.get(self.mode, self.validate)()

    def out_target(self):
        """Game of the hunter being written ('na' / 'jp'), or None while it is not known yet (move screen)."""
        if self.mode == 'move':
            return self.mv['dst'] if getattr(self, 'mv', None) else None
        if self.mode == 'merge':
            return self.mg_target.get()
        return self.target

    def out_extras(self, card):
        """Under "Choose folder…": the Azahar finder and its message."""
        self.out_auto = None                          # dict(folder, target, label) when found by the finder
        row = ttk.Frame(card, style='Row.TFrame')
        row.pack(fill='x', pady=(6, 0))
        ttk.Button(row, text='Find in Azahar', command=self.find_azahar).pack(side='right')
        self.out_msg = ttk.Label(card, text='', style='CardMuted.TLabel', wraplength=self.px(720), justify='left')
        self.out_msg.pack(anchor='w', pady=(4, 0))
        # a taken slot in the save folder found: the hunter there is moved first, to a free slot or to a folder
        self.old_box = ttk.Frame(card, style='Row.TFrame')
        self.old_lbl = ttk.Label(self.old_box, text='', style='Card.TLabel', wraplength=self.px(720),
                                 justify='left')
        self.old_lbl.pack(anchor='w')
        self.old_var = tk.StringVar(value='slot')
        row = ttk.Frame(self.old_box, style='Row.TFrame')
        row.pack(fill='x', pady=(4, 0))
        self.old_rb_slot = ttk.Radiobutton(row, text='moves to the free slot', value='slot', variable=self.old_var,
                                           command=self.revalidate)
        self.old_rb_slot.pack(side='left')
        self.old_slot = tk.StringVar()
        self.old_slot_cb = ttk.Combobox(row, textvariable=self.old_slot, state='readonly', width=8)
        self.old_slot_cb.pack(side='left', padx=8)
        self.old_slot_cb.bind('<<ComboboxSelected>>', lambda e: self.revalidate())
        row = ttk.Frame(self.old_box, style='Row.TFrame')
        row.pack(fill='x', pady=(4, 0))
        ttk.Radiobutton(row, text='is moved out of the game, into a new folder inside:', value='folder',
                        variable=self.old_var, command=self.revalidate).pack(side='left')
        ttk.Button(row, text='Choose folder…', command=self.pick_old_dir).pack(side='right')
        self.old_dir = tk.StringVar()
        ttk.Label(self.old_box, textvariable=self.old_dir, style='Path.TLabel', wraplength=self.px(720),
                  justify='left').pack(anchor='w', pady=(2, 0))
        self.slot_var.trace_add('write', lambda *a: self.revalidate())

    def out_taken(self):
        """(path, free slots) when the slot chosen is taken in the save folder found, else None."""
        from . import emufind
        out, a = self.out_var.get(), self.out_auto
        if not a or not out or not os.path.isdir(out):
            return None
        path = os.path.join(out, self.slot_var.get())
        if not os.path.exists(path):
            return None
        return path, [s for s in emufind.SLOTS if not os.path.exists(os.path.join(out, s))]

    def old_refresh(self):
        """Shows the choice for the hunter in a taken slot, only while there is one."""
        t = self.out_taken()
        if not t:
            self.old_box.pack_forget()
            return
        path, free = t
        try:
            name = hunter_name(open(path, 'rb').read())
        except OSError:
            name = '?'
        self.old_lbl.configure(text='Slot %s already holds the hunter %s. It is not overwritten: before the new '
                                    'hunter is written, %s' % (self.slot_var.get(), name, name))
        self.old_slot_cb.configure(values=free)
        if self.old_slot.get() not in free:
            self.old_slot.set(free[0] if free else '')
        if free:
            self.old_rb_slot.state(['!disabled'])
            self.old_slot_cb.state(['!disabled', 'readonly'])
        else:
            self.old_rb_slot.state(['disabled'])
            self.old_slot_cb.state(['disabled'])
            if self.old_var.get() == 'slot':
                self.old_var.set('folder')
        if not self.old_box.winfo_ismapped():
            self.old_box.pack(fill='x', pady=(8, 0))

    def pick_old_dir(self):
        p = self.ask_path(True, 'Folder in which to put the hunter that is in the slot', self.old_dir.get() or None)
        if p:
            self.old_dir.set(p)
            self.old_var.set('folder')
            self.revalidate()

    def out_relocate(self):
        """Where the hunter in the taken slot goes, for the job (None: the slot is empty)."""
        if not self.out_auto or not self.out_taken():
            return None
        if self.old_var.get() == 'slot':
            return ('slot', self.old_slot.get())
        return ('folder', self.old_dir.get())

    def out_problems(self):
        out = self.out_var.get()
        if not out:
            return ['choose where to save it']
        if not os.path.isdir(out):
            return ['the chosen folder no longer exists']
        a = self.out_auto
        if not a:
            return []
        if self.out_target() and a['target'] != self.out_target():
            return ['the save folder found is for %s: press "Find in Azahar" again' % a['label']]
        self.old_refresh()
        t = self.out_taken()
        if t:
            path, free = t
            if self.old_var.get() == 'slot':
                if self.old_slot.get() not in free:
                    return ['choose where the hunter now in %s goes' % self.slot_var.get()]
            else:
                d = self.old_dir.get()
                if not d:
                    return ['choose the folder for the hunter now in %s' % self.slot_var.get()]
                if not os.path.isdir(d):
                    return ['the folder for the hunter now in %s no longer exists' % self.slot_var.get()]
                if os.path.normcase(os.path.realpath(d)) == os.path.normcase(os.path.realpath(out)):
                    return ['the hunter now in %s needs a folder other than the save folder' % self.slot_var.get()]
        return []

    def choose_one(self, title, text, options, many=False):
        """Small modal list; returns the index chosen, or None (many: tick boxes, returns the list of indexes)."""
        C = self.C
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.configure(bg=C['bg'])
        dlg.transient(self)
        fr = ttk.Frame(dlg, padding=(20, 16))
        fr.pack(fill='both', expand=True)
        ttk.Label(fr, text=text, wraplength=self.px(640), justify='left').pack(anchor='w', pady=(0, 10))
        var = tk.IntVar(value=0)
        ticks = [tk.BooleanVar(value=False) for _ in options]
        for i, o in enumerate(options):
            head, _, detail = o.partition('\n')      # a long second line (a folder) is wrapped under the choice
            if many:
                ttk.Checkbutton(fr, text=head, variable=ticks[i]).pack(anchor='w', pady=(4, 0))
            else:
                ttk.Radiobutton(fr, text=head, value=i, variable=var).pack(anchor='w', pady=(4, 0))
            if detail:
                ttk.Label(fr, text=detail, style='Muted.TLabel', wraplength=self.px(600),
                          justify='left').pack(anchor='w', padx=(self.px(24), 0))
        res = {}
        bar = ttk.Frame(fr)
        bar.pack(fill='x', pady=(14, 0))
        ttk.Button(bar, text='Add' if many else 'Use this folder', style='Accent.TButton',
                   command=lambda: (res.update(i=[k for k, t in enumerate(ticks) if t.get()] if many else var.get()),
                                    dlg.destroy())).pack(side='right')
        ttk.Button(bar, text='Cancel', command=dlg.destroy).pack(side='right', padx=8)
        dlg.bind('<Escape>', lambda e: dlg.destroy())
        dlg.wait_visibility()
        dlg.grab_set()
        self.wait_window(dlg)
        return res.get('i')

    def find_dolphin(self, use, msg):
        """Finds the Tri save folder in Dolphin (Europe / North America / Japan); asks which one if there are
        several, then the save file (directly if the folder holds only one)."""
        from . import emufind
        found = emufind.tri_folders()
        if not found:
            msg.configure(text='No Monster Hunter Tri save found in Dolphin\'s folders. Choose the file yourself '
                               '(data00-data05 in Wii/title/00010000/...).', style='Bad.TLabel')
            return
        i = 0
        if len(found) > 1:
            i = self.choose_one('Tri saves in Dolphin', 'Dolphin has saves of more than one Monster Hunter Tri '
                                'version. Which folder do you want to use?',
                                ['%s  ·  %d save file%s, last saved %s\n%s' % (
                                    f['label'], len(f['saves']), '' if len(f['saves']) == 1 else 's',
                                    ds.fmt_time(f['mtime']), f['folder']) for f in found])
            if i is None:
                return
        f = found[i]
        p = f['saves'][0] if len(f['saves']) == 1 else \
            self.ask_path(False, 'Choose the save (%s: data00 = FILE1)' % f['label'], f['folder'])
        if p:
            use(p)

    def find_azahar(self):
        """Finds the save folder of the game being written in Azahar (or Lime3DS / Citra)."""
        from . import emufind
        target = self.out_target()
        if not target:
            self.out_msg.configure(text='First choose the hunter file: it decides the game.', style='Bad.TLabel')
            return
        found = emufind.save_folders_3ds(target)
        game = VERSIONS[target][0]
        if not found:
            self.out_msg.configure(text='No %s save folder found in Azahar. Start the game in Azahar and save once, '
                                        'or choose the folder yourself.' % game, style='Bad.TLabel')
            return
        i = 0
        if len(found) > 1:
            i = self.choose_one('%s saves' % game, 'There is more than one %s save folder. Which one should the '
                                'hunter go into?' % game,
                                ['%s (%s)  ·  slots taken: %s\n%s' % (f['label'], f['emulator'],
                                                                      ', '.join(f['used']) or 'none', f['folder'])
                                 for f in found])
            if i is None:
                return
        f = found[i]
        free = [s for s in emufind.SLOTS if s not in f['used']]
        self.out_auto = dict(folder=f['folder'], target=target, label=f['label'])
        if free and self.slot_var.get() not in free:
            self.slot_var.set(free[0])
        self.out_var.set(f['folder'])
        self.out_msg.configure(
            text=('%s save folder (%s). The hunter file goes straight in here, as %s. Close the game in the '
                  'emulator before converting.' % (f['label'], f['emulator'], self.slot_var.get())) if free else
            ('%s save folder (%s): all three slots are taken. Choose the slot for the new hunter: the one there is '
             'moved out to a folder you choose. Close the game in the emulator before converting.'
             % (f['label'], f['emulator'])), style='CardMuted.TLabel')
        self.revalidate()

    @staticmethod
    def install(job, data):
        """Writes the hunter file straight into the save folder found: only into an empty slot. A hunter already in
        that slot is first moved (never overwritten) where job['relocate'] says. Returns (folder, report line or
        None)."""
        folder = job['out']
        path = os.path.join(folder, job['u3slot'])
        moved = None
        if os.path.exists(path):
            moved = relocate_hunter(path, job.get('relocate'), job['target'])
        with open(path, 'xb') as f:                  # 'x': fails if the slot is taken, never overwrites
            try:
                f.write(data)
            except BaseException:
                f.close()
                os.remove(path)
                raise
        return folder, moved

    # ------------------------------------------------------------------ screen 3: conversion
    def start(self):
        target = self.target
        self.settings.update(slot=self.slot_var.get())
        self.save_settings()
        job = dict(tri=self.tri['path'], slot=self.tri['slot'], name=self.name_var.get().strip(), mode=self.mode,
                   out=self.out_var.get(), u3slot=self.slot_var.get(), target=target, install=bool(self.out_auto),
                   relocate=self.out_relocate())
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
            r = rep.as_dict()
            if job['install']:
                r['info'] = [x for x in r.get('info', []) if not x.startswith('Put the file in')]
                folder, moved = self.install(job, data)
                if moved:
                    r['info'] = [moved] + r['info']
                self.q.put(('done', dict(report=r, name=name, folder=folder, path=os.path.join(folder, job['u3slot']),
                                         installed=True)))
                return
            safe = ''.join(c if c.isalnum() or c in ' -_' else '_' for c in name)
            folder = unique_dir(job['out'], '%s - %s' % (VERSIONS[job['target']][3], safe))
            os.makedirs(folder)
            path = os.path.join(folder, job['u3slot'])
            with open(path + '.tmp', 'wb') as f:
                f.write(data)
            os.replace(path + '.tmp', path)
            with open(os.path.join(folder, 'report.txt'), 'w', encoding='utf-8') as f:
                f.write(report_text(r))
            with open(os.path.join(folder, 'README.txt'), 'w', encoding='utf-8') as f:
                game, title = TARGETS[job['target']]
                f.write(README.format(name=name, slot=job['u3slot'], n=job['u3slot'][-1], game=game, title=title,
                                      mode=MODES[job['mode']][0]))
            self.q.put(('done', dict(report=r, name=name, folder=folder, path=path)))
        except Exception as e:                       # noqa: BLE001 - shown to the user
            self.q.put(('error', error_text(e)))

    def show_progress(self):
        self.clear()
        ttk.Label(self.body, text={'move': 'Moving…', 'merge': 'Merging…'}.get(self.mode, 'Converting…'),
                  style='H1.TLabel').pack(anchor='w')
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
        ttk.Label(self.body, text={'move': 'Move failed', 'merge': 'Merge failed'}.get(self.mode, 'Conversion failed'),
                  style='H1.TLabel').pack(anchor='w', pady=(0, 12))
        f = self.card(self.body)
        ttk.Label(f, text=msg, style='Bad.TLabel', wraplength=self.px(720), justify='left').pack(anchor='w')
        ttk.Label(f, text='Your save was not modified.', style='CardMuted.TLabel').pack(anchor='w', pady=(6, 0))
        ttk.Button(self.body, text='← Back to the settings',
                   command=lambda: {'move': self.show_move, 'merge': self.show_merge}.get(
                       self.mode, lambda: self.show_config(self.mode))()).pack(anchor='w')

    def show_result(self, res):
        self.clear()
        ttk.Label(self.body, text='Done: %s is ready for %s' % (res['name'], self.game()), style='H1.TLabel').pack(anchor='w')
        f = self.card(self.body)
        f.pack_configure(pady=(12, 12))
        if res.get('installed'):
            ttk.Label(f, text='The hunter file "%s" is in the %s saves:' % (os.path.basename(res['path']), self.game()),
                      style='Card.TLabel').pack(anchor='w')
            ttk.Label(f, text=res['folder'], style='Path.TLabel', wraplength=self.px(760), justify='left').pack(anchor='w')
            ttk.Label(f, text='Start the game: the hunter is in save slot %s. What was carried over and what was not '
                              'is listed below.' % res['path'][-1], style='CardMuted.TLabel', wraplength=self.px(760),
                      justify='left').pack(anchor='w', pady=(6, 0))
        else:
            ttk.Label(f, text='Created the folder:', style='Card.TLabel').pack(anchor='w')
            ttk.Label(f, text=res['folder'], style='Path.TLabel', wraplength=self.px(760), justify='left').pack(anchor='w')
            ttk.Label(f, text='Inside you will find the file "%s" to copy into your %s saves, report.txt and '
                              'README.txt with the instructions for 3DS (Checkpoint) and emulators.'
                              % (os.path.basename(res['path']), self.game()), style='CardMuted.TLabel',
                      wraplength=self.px(760), justify='left').pack(anchor='w', pady=(6, 0))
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
                subprocess.Popen(['open', d], env=host_env())
            else:
                subprocess.Popen(['xdg-open', d], env=host_env())
        except OSError:
            pass


def main():
    App().mainloop()


if __name__ == '__main__':
    main()
