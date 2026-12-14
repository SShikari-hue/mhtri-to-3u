"""Finds and reads Monster Hunter Tri saves in Dolphin's NAND.

Module shared by the MH Tri tools (furnishings, crowns): the same copy in every project.
Works on Windows, macOS and Linux (installed, Flatpak, portable), on any architecture:
it only reads files, no dependency beyond the standard library.
"""
import glob, os, re, struct, sys, time
from .trisave import tri_name

SAVE_SIZE = 0x14000
SLOT_BASE, SLOT_SIZE = 0x48, 0x6000
# title id (NAND folder) -> (region, game code)
TITLES = {'524d4850': ('eu', 'RMHP08'), '524d4845': ('us', 'RMHE08'), '524d484a': ('jp', 'RMHJ08')}
FLATPAK = os.path.join('.var', 'app', 'org.DolphinEmu.dolphin-emu')


def dolphin_user_dirs():
    """Possible Dolphin user folders on this system, most likely first."""
    home = os.path.expanduser('~')
    c = []
    if os.name == 'nt':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Dolphin Emulator') as k:
                for name in ('UserConfigPath', 'LocalUserConfig'):
                    try:
                        val = winreg.QueryValueEx(k, name)[0]
                        if isinstance(val, str) and val:
                            c.append(val)
                    except OSError:
                        pass
        except Exception:
            pass
        if os.environ.get('APPDATA'):
            c.append(os.path.join(os.environ['APPDATA'], 'Dolphin Emulator'))
        prof = os.environ.get('USERPROFILE', home)
        for docs in ('Documents', 'Documenti', os.path.join('OneDrive', 'Documents'),
                     os.path.join('OneDrive', 'Documenti')):
            c.append(os.path.join(prof, docs, 'Dolphin Emulator'))
    elif sys.platform == 'darwin':
        c.append(os.path.join(home, 'Library', 'Application Support', 'Dolphin'))
    else:
        xdg = os.environ.get('XDG_DATA_HOME') or os.path.join(home, '.local', 'share')
        c += [os.path.join(home, FLATPAK, 'data', 'dolphin-emu'),
              os.path.join(xdg, 'dolphin-emu'),
              os.path.join(home, '.dolphin-emu'),
              os.path.join(home, 'snap', 'dolphin-emulator', 'current', '.local', 'share', 'dolphin-emu')]
    out = []
    for p in c:
        p = os.path.normpath(p)
        if p not in out:
            out.append(p)
    return out


def _ini_nand(ini):
    try:
        with open(ini, encoding='utf-8', errors='replace') as f:
            for line in f:
                m = re.match(r'\s*NANDRootPath\s*=\s*(.+?)\s*$', line)
                if m and m.group(1):
                    return m.group(1)
    except OSError:
        pass
    return None


def nand_roots(user_dir):
    """Dolphin's NAND: <user>/Wii, or NANDRootPath if set in Dolphin.ini."""
    home = os.path.expanduser('~')
    inis = [os.path.join(user_dir, 'Config', 'Dolphin.ini')]
    if os.name != 'nt' and sys.platform != 'darwin':
        if FLATPAK in user_dir:
            inis.append(os.path.join(home, FLATPAK, 'config', 'dolphin-emu', 'Dolphin.ini'))
        else:
            xdg = os.environ.get('XDG_CONFIG_HOME') or os.path.join(home, '.config')
            inis.append(os.path.join(xdg, 'dolphin-emu', 'Dolphin.ini'))
    roots = [os.path.join(user_dir, 'Wii')]
    for ini in inis:
        r = _ini_nand(ini)
        if r and r not in roots:
            roots.insert(0, r)
    return roots


def region_of(path):
    low = path.replace('\\', '/').lower()
    for tid, (reg, _) in TITLES.items():
        if '/%s/' % tid in low:
            return reg
    return None


def is_save(path):
    """True if the file looks like an MH Tri save with at least one character."""
    try:
        if os.path.getsize(path) != SAVE_SIZE:
            return False
        with open(path, 'rb') as f:
            d = f.read(0x20)
        return struct.unpack('>i', d[:4])[0] == 1 and any(d[0x1A:0x1D])
    except (OSError, struct.error):
        return False


def _save_entry(p):
    p = os.path.normpath(p)
    return {'path': p, 'mtime': os.path.getmtime(p), 'region': region_of(p) or 'eu'}


def _from_nand(root):
    out = []
    for tid in TITLES:
        folder = os.path.join(root, 'title', '00010000', tid, 'data', 'nocopy')
        for p in sorted(glob.glob(os.path.join(folder, 'data0[0-5]'))):
            if is_save(p):
                out.append(_save_entry(p))
    return out


def _dedup(found):
    uniq = {}
    for f in found:
        uniq[f['path']] = f
    return sorted(uniq.values(), key=lambda f: -f['mtime'])


def find_saves(user_dirs=None):
    """Saves in Dolphin's standard folders, newest first."""
    found = []
    for ud in user_dirs or dolphin_user_dirs():
        for root in nand_roots(ud):
            found += _from_nand(root)
    return _dedup(found)


def find_saves_in(folder, max_dirs=20000):
    """Saves inside a folder chosen by the user.

    The folder can be Dolphin's user folder, the NAND (Wii), the game's folder or any folder
    holding a copy of the data0X files.
    """
    folder = os.path.normpath(os.path.expanduser(folder))
    found = []
    for root in nand_roots(folder) + [folder]:
        found += _from_nand(root)
    seen = 0
    for cur, dirs, files in os.walk(folder):
        seen += 1
        if seen > max_dirs:
            break
        if cur[len(folder):].count(os.sep) >= 8:
            dirs[:] = []
        for name in files:
            if re.fullmatch(r'data0[0-5]', name) and is_save(os.path.join(cur, name)):
                found.append(_save_entry(os.path.join(cur, name)))
    return _dedup(found)


def read_file(path):
    """Save contents + list of characters [(slot, name)] + active slot."""
    with open(path, 'rb') as f:
        d = f.read()
    if len(d) != SAVE_SIZE:
        raise ValueError('size')
    used = list(d[0x1A:0x1D])
    if not any(used):
        raise ValueError('empty')
    chars = []
    for s in range(3):
        if used[s]:
            b = d[SLOT_BASE + SLOT_SIZE * s + 3:SLOT_BASE + SLOT_SIZE * s + 3 + 16].split(b'\0')[0]
            chars.append((s, tri_name(b).strip() or '#%d' % (s + 1)))
    cur = d[0x19] if d[0x19] < 3 and used[d[0x19]] else chars[0][0]
    ok = struct.unpack('>I', d[4:8])[0] == sum(d[8:]) & 0xFFFFFFFF
    return {'data': d, 'chars': chars, 'current': cur, 'checksum_ok': ok}


def slot_block(d, slot):
    return d[SLOT_BASE + SLOT_SIZE * slot:SLOT_BASE + SLOT_SIZE * (slot + 1)]


def short_path(p, keep=3):
    parts = os.path.normpath(p).split(os.sep)
    return p if len(parts) <= keep + 1 else os.sep.join(['…'] + parts[-keep:])


def fmt_time(t):
    return time.strftime('%d/%m %H:%M', time.localtime(t))
