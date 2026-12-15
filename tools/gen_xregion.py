"""Builds tri2u3/data/xregion.json: equipment and items that exist in only one of MH3 Ultimate and Monster Hunter 3G.

Both games number items and equipment the same way; each keeps the other's exclusive entries as "DUMMY" (or has no
entry at all). Read from the name lists (GUI/font/<kind>_eng in 3U, <kind>_jpn in 3G, archive ID/ID_lb*.arc).

Run from the repository root: python3 tools/gen_xregion.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'work'), HERE]
from arc import read_arc            # noqa: E402
from textfmt import read_gmd        # noqa: E402

KIND_FILE = {1: 'Body', 2: 'Arm', 3: 'Waist', 4: 'Leg', 5: 'Helm', 6: 'Acce', 7: 'Lsword', 8: 'Sword',
             9: 'Hammer', 10: 'Lance', 11: 'Hbg', 13: 'Lbg', 14: 'Lsword2', 15: 'Axe', 16: 'Gunlance',
             17: 'Bow', 18: 'WSword', 19: 'Pipe'}


def lists(path, lang):
    out = {}
    with tempfile.TemporaryDirectory() as td:
        for name, _, data in read_arc(path):
            base = name.split('\\')[-1]
            if data[:4] == b'GMD\0' and base.endswith('_' + lang):
                p = os.path.join(td, 'x.gmd')
                open(p, 'wb').write(data)
                out[base[:-len(lang) - 1]] = read_gmd(p)
    return out


def bad(s):
    return s is None or s == '' or 'DUMMY' in s.upper() or 'ダミー' in s or s == 'Invalid Message' or \
        s.strip('-－ー') == ''


def main():
    u = lists(os.path.join(ROOT, 'rom3u/romfs/arc/ID/ID_lb_eng.arc'), 'eng')
    g = lists(os.path.join(ROOT, 'rom3g/romfs/arc/ID/ID_lb.arc'), 'jpn')
    out = {'u3_only': {}, 'g3_only': {}, 'count_u3': {}, 'count_3g': {}}
    for key, f in [('item', 'Item00')] + [(str(k), v) for k, v in KIND_FILE.items()]:
        a, b = u[f], g[f]
        out['count_u3'][key], out['count_3g'][key] = len(a), len(b)
        n = max(len(a), len(b))
        at = lambda L, i: L[i] if i < len(L) else None
        out['u3_only'][key] = {i: at(a, i) for i in range(1, n) if not bad(at(a, i)) and bad(at(b, i))}
        out['g3_only'][key] = {i: at(b, i) for i in range(1, n) if bad(at(a, i)) and not bad(at(b, i))}
    dst = os.path.join(ROOT, 'tri2u3/data/xregion.json')
    with open(dst, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=0, sort_keys=True)
    for side in ('u3_only', 'g3_only'):
        print(side, {k: len(v) for k, v in out[side].items() if v})


if __name__ == '__main__':
    main()
