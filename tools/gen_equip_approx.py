"""DEV ONLY: Tri "+" pieces with no 3U match whose base piece (same name without "+") exists in 3U ->
tri2u3/data/equip_approx.json.

Tri's online "+" versions of the Helios / Selene / Yamato / Mutsu / Amagi armour and of some weapons (Barbarian
Blade+, Inceadeus+...) have no piece of their own in 3U, but 3U has the base piece with the same name. The converter
gives that base piece (reported as approximated) instead of dropping the "+" one. The monster armour "+" pieces are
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
            j = u3.get(k, {}).get(n[:-1].rstrip())
            if j is not None:
                out.setdefault(k, {})[str(i)] = [int(k), j]
    path = os.path.join(ROOT, 'tri2u3', 'data', 'equip_approx.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, sort_keys=True)
    print(path, sum(len(v) for v in out.values()), 'pieces')


if __name__ == '__main__':
    main()
