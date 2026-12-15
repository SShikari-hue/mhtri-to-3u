"""DEV ONLY: checks tri2u3.xregion with the two games' own code (needs rom3u/code.bin, rom3g/code.bin, unicorn).

    python tools/check_xregion.py <3U or 3G hunter file>

The hunter is moved to the other game with tri2u3.xregion; then each game's own guild card refresh (3U 0x99ac20,
3G 0x9905e0) and award check (3U 0x898d7c, 3G 0x88eebc, every award) run on its own file in the emulator. The card
refresh copies name, HR, worn gear, looks, play time and the hunting records of 50 monsters into the card; the award
checks read kills, captures, quests, farm, fleet, Cha-Cha... So the two games must produce the same card and grant
the same awards: any field xregion put in the wrong place shows up here.
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CHILD = r'''
import contextlib, io, json, os, sys
sys.path.insert(0, %(root)r)
from tools.oracle import awards_emu as W
from tools.oracle.emu import Emu
from tools.oracle.region import A as AD
f = bytearray(open(sys.argv[1], 'rb').read())
# forget the awards already earned (card +0x7AC) and announced (block 3U 0x7574 / 3G 0x756C) so that every
# check really evaluates its requirement
f[W.CARD + 0x7AC:W.CARD + 0x7B4] = bytes(8)
ann = 4 + (0x756C if os.environ['MH3_REGION'] == 'jp' else 0x7574)
f[ann:ann + 8] = bytes(8)
n_aw = len(W.A['u3_eng']['name'])
out, granted, failed, (card_ok, titles) = W.run(bytes(f), list(range(n_aw)), date=(2026, 1, 1))
print(json.dumps({'card': out[W.CARD:W.CARD + W.CARD_LEN].hex(), 'granted': granted, 'card_ok': card_ok,
                  'titles': titles}))
'''


def run_game(path, region):
    env = dict(os.environ, MH3_REGION=region)
    if region == 'jp':
        env['MH3U_CODE'] = os.path.join(ROOT, 'rom3g', 'code.bin')
    r = subprocess.run([sys.executable, '-c', CHILD % {'root': ROOT}, path], env=env, capture_output=True,
                       text=True, cwd=ROOT)
    if r.returncode:
        sys.exit(r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])


def main():
    sys.path.insert(0, ROOT)
    from tri2u3 import xregion
    src = sys.argv[1]
    data = open(src, 'rb').read()
    out, dst, rep = xregion.translate(data, name=sys.argv[2] if len(sys.argv) > 2 else None)
    tmp = tempfile.mkdtemp()
    p = os.path.join(tmp, 'other')
    open(p, 'wb').write(out)
    side = xregion.detect(data)
    reg = {'u3': 'us', '3g': 'jp'}
    a = run_game(src, reg[side])
    b = run_game(p, reg[dst])
    ca, cb = bytes.fromhex(a['card']), bytes.fromhex(b['card'])
    diff = [i for i in range(len(ca)) if ca[i] != cb[i]]
    print('card refresh ok:', a['card_ok'], b['card_ok'], ' title words unlocked:', a['titles'], b['titles'])
    print('card bytes that differ:', len(diff), [hex(0x7A04 + i) for i in diff[:40]])
    print('awards granted:', len(a['granted']), len(b['granted']),
          ' only source:', sorted(set(a['granted']) - set(b['granted'])),
          ' only destination:', sorted(set(b['granted']) - set(a['granted'])))
    ok = not diff and a['granted'] == b['granted'] and a['titles'] == b['titles']
    print('OK' if ok else 'MISMATCH')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
