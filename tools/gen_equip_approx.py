"""DEV ONLY: Tri "+" pieces with no 3U match whose base piece (same name without "+") exists in 3U ->
tri2u3/data/equip_approx.json.

Tri's online "+" versions of the Helios / Selene / Yamato / Mutsu / Amagi armour and of some weapons (Barbarian
Blade+, Inceadeus+...) have no piece of their own in 3U, but 3U has the base piece (the one Tri's base piece maps to, else the
same name). The converter gives that base piece (reported as approximated) instead of dropping the "+" one. The monster armour "+" pieces are
not here: tools/build_maps.py already maps them onto 3U's "S" pieces. Bowgun parts (Tri kinds 11-13) follow the
bowgun rules (convert.py), never this table.
Run:  python3 tools/gen_equip_approx.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tri2u3.convert import M, N     # noqa: E402


def main():
    u3 = {k: {n: i for i, n in enumerate(v) if n} for k, v in N['u3_equip'].items()}
    out = {}
    for k, names in N['tri_equip'].items():
        if int(k) in (11, 12, 13):
            continue
        for i, n in enumerate(names):
            if not n or not n.endswith('+') or M['equip'].get(k, {}).get(str(i)):
                continue
            base = n[:-1].rstrip()
            # the base Tri piece's own 3U match first (Yamato Muneate -> Yamato Doate, Hinata -> Hyuga), else
            # the 3U piece with the same name
            b = next((str(t) for t, tn in enumerate(names) if tn == base), None)
            hit = M['equip'].get(k, {}).get(b) if b is not None else None
            if hit:
                out.setdefault(k, {})[str(i)] = [int(hit[0]), int(hit[1])]
                continue
            j = u3.get(k, {}).get(base)
            if j is not None:
                out.setdefault(k, {})[str(i)] = [int(k), j]
    path = os.path.join(ROOT, 'tri2u3', 'data', 'equip_approx.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, sort_keys=True)
    print(path, sum(len(v) for v in out.values()), 'pieces')


if __name__ == '__main__':
    main()
