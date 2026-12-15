"""Finds the emulators' save folders: Monster Hunter Tri in Dolphin, MH3 Ultimate / 3G in Azahar.

Only reads folders and settings files; works on Windows, macOS and Linux (installed, Flatpak).
Azahar's forks/predecessors Lime3DS and Citra use the same layout and are searched too.
"""
import glob
import os
import re
import sys

from . import dolphin_save as ds

TRI_REGIONS = {'eu': 'Europe', 'us': 'North America', 'jp': 'Japan'}

# 3DS title id (low part, folder name) -> label, per target of the app
GAMES_3DS = {
    'na': [('000ae400', 'MH3 Ultimate, North America'), ('000b1d00', 'MH3 Ultimate, Europe')],
    'jp': [('00048100', 'Monster Hunter 3G, Japan')],
}
SLOTS = ('user1', 'user2', 'user3')


def _uniq(paths):
    out, seen = [], set()
    for p in paths:
        key = os.path.normcase(os.path.realpath(p))
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


# ---------------------------------------------------------------- Dolphin (Tri)
def tri_folders(user_dirs=None):
    """Dolphin folders holding Tri saves: [dict(region, label, folder, saves, mtime)], newest first.

    One entry per game version (Europe / North America / Japan) and per Dolphin installation."""
    found = []
    for ud in user_dirs or ds.dolphin_user_dirs():
        for root in ds.nand_roots(ud):
            for tid, (reg, _) in ds.TITLES.items():
                folder = os.path.join(root, 'title', '00010000', tid, 'data', 'nocopy')
                saves = [p for p in sorted(glob.glob(os.path.join(folder, 'data0[0-5]'))) if ds.is_save(p)]
                if saves:
                    found.append(dict(region=reg, label='Monster Hunter Tri, %s' % TRI_REGIONS[reg],
                                      folder=os.path.normpath(folder), saves=saves,
                                      mtime=max(os.path.getmtime(p) for p in saves)))
    keep = _uniq([f['folder'] for f in found])
    found = [next(f for f in found if f['folder'] == k) for k in keep]
    return sorted(found, key=lambda f: -f['mtime'])


# ---------------------------------------------------------------- Azahar (3U / 3G)
def _emulators():
    """[(emulator name, user folder, [settings files])], most likely first."""
    home = os.path.expanduser('~')
    names = [('Azahar', 'Azahar', 'azahar-emu', 'org.azahar_emu.Azahar'),
             ('Lime3DS', 'Lime3DS', 'lime3ds-emu', 'io.github.lime3ds.Lime3DS'),
             ('Citra', 'Citra', 'citra-emu', 'org.citra_emu.citra')]
    out = []
    for label, win, unix, flatpak in names:
        if os.name == 'nt':
            base = os.environ.get('APPDATA') or os.path.join(home, 'AppData', 'Roaming')
            ud = os.path.join(base, win)
            out.append((label, ud, [os.path.join(ud, 'config', 'qt-config.ini')]))
        elif sys.platform == 'darwin':
            ud = os.path.join(home, 'Library', 'Application Support', win)
            out.append((label, ud, [os.path.join(ud, 'config', 'qt-config.ini')]))
        else:
            fp = os.path.join(home, '.var', 'app', flatpak)
            out.append((label, os.path.join(fp, 'data', unix), [os.path.join(fp, 'config', unix, 'qt-config.ini')]))
            xdg_d = os.environ.get('XDG_DATA_HOME') or os.path.join(home, '.local', 'share')
            xdg_c = os.environ.get('XDG_CONFIG_HOME') or os.path.join(home, '.config')
            out.append((label, os.path.join(xdg_d, unix), [os.path.join(xdg_c, unix, 'qt-config.ini')]))
    return out


def _ini_sdmc(ini):
    """The SD card folder set in the emulator's settings (custom storage), or None."""
    vals = {}
    try:
        with open(ini, encoding='utf-8', errors='replace') as f:
            for line in f:
                m = re.match(r'\s*(use_custom_storage|sdmc_directory)\s*=\s*(.*?)\s*$', line)
                if m:
                    vals[m.group(1)] = m.group(2)
    except OSError:
        return None
    if vals.get('use_custom_storage', '').lower() == 'true' and vals.get('sdmc_directory'):
        return vals['sdmc_directory']
    return None


def sdmc_dirs():
    """[(emulator name, SD card folder)] that exist."""
    out = []
    for label, ud, inis in _emulators():
        cands = [s for s in (_ini_sdmc(i) for i in inis) if s] + [os.path.join(ud, 'sdmc')]
        for s in cands:
            if os.path.isdir(s):
                out.append((label, os.path.normpath(s)))
    keep = _uniq([s for _, s in out])
    return [next(o for o in out if o[1] == k) for k in keep]


def slots_used(folder):
    return [s for s in SLOTS if os.path.exists(os.path.join(folder, s))]


def save_folders_3ds(target):
    """Save folders of the target game (na = 3U, jp = 3G) in the 3DS emulators:
    [dict(emulator, label, folder, used)]. The folder exists only after the game has saved once."""
    found = []
    for emu, sd in sdmc_dirs():
        for tid, label in GAMES_3DS[target]:
            pat = os.path.join(glob.escape(sd), 'Nintendo 3DS', '*', '*', 'title', '00040000', tid, 'data', '00000001')
            for folder in sorted(glob.glob(pat)):
                if os.path.isdir(folder):
                    found.append(dict(emulator=emu, label=label, folder=os.path.normpath(folder),
                                      used=slots_used(folder)))
    return found
