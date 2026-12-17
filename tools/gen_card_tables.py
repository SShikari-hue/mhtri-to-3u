"""DEV ONLY (needs the game's code.bin): extracts the small 3U data tables the guild card / awards need.
Output: tri2u3/data/card_tables.json"""
import json, os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
code = open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'rom3u', 'code.bin'), 'rb').read()

def rd(a, n):
    o = a - 0xB84000 + 0xA84000 if a >= 0xB84000 else a - 0xB00000 + 0xA00000
    return code[o:o + n]

card_monsters = list(struct.unpack('<50I', rd(0xb07770, 200)))          # card monster rows -> monster id
title_rows = []
for i in range(0x4c // 8):
    r = struct.unpack('<4H', rd(0xb075f8 + 8 * i, 8))
    if r[0] == 0xFFFF:
        break
    title_rows.append(r)                                                 # (HR needed, flag, first title, end)
crowns = [list(struct.unpack('<3H', rd(0xbeb338 + 6 * m, 6))) for m in range(90)]   # per monster id
sys.path.insert(0, os.path.join(ROOT, 'work'))
from gmd import read_gmd                                                 # English monster names (report texts)
names = read_gmd(os.path.join(ROOT, 'rom3u', 'arcx', 'GUI', 'font', 'Monster_eng.242bb29a'))[:90]
json.dump(dict(card_monsters=card_monsters, title_rows=title_rows, crowns=crowns, monster_names=names),
          open(os.path.join(ROOT, 'tri2u3', 'data', 'card_tables.json'), 'w'))
print(card_monsters[:12], title_rows, crowns[1:4])
