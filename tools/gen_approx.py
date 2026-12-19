"""DEV ONLY (needs the Tri files and rom3u/code.bin): Tri items that become a DIFFERENT 3U item -> tri2u3/data/approx.json.

The report must say when a Tri item is replaced by a 3U item that is not the same thing:
- jewels 3U does not have: tools/build_maps.py maps each Tri jewel to the 3U jewel of the same skill with the same
  size and the closest points (else the closest size). 20 Tri jewels end on a 3U jewel with another size or other
  points (e.g. Leaping Jewel, size 3, Evade Dist +4 -> Jumping Jewel 1, size 1, Evade Dist +1);
- Tri's online-only Jhen Mohran materials -> the 3U high-rank ones the same recipes use (ITEM_APPROX in build_maps).
Output: {Tri item id: text} (the text says what the Tri item was and what 3U gives).
Run:  MHTRI_DATA=... python3 tools/gen_approx.py
"""
import json
import os
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = json.load(open(os.path.join(ROOT, 'tri2u3', 'data', 'maps.json')))
N = M['names']
dol = open(os.path.join(os.environ['MHTRI_DATA'], 'sys', 'main.dol'), 'rb').read()
code = open(os.path.join(ROOT, 'rom3u', 'code.bin'), 'rb').read()
SPEC = dol.find(b'\x02\x68', 0x5d0000) - 2 - 12          # Tri jewel table (same lookup as build_maps)
assert struct.unpack('>H', dol[SPEC + 14:SPEC + 16])[0] == 616
U3DECO = 0xa920F4                                         # 3U jewel table, file offset (build_maps U3DECO)


def skills_text(pairs):
    return ', '.join(f"{N['u3_skills'][s]} {p:+d}" for s, p in pairs if s)


out = {}
for d in range(1, 132):
    r = dol[SPEC + 12 * d:SPEC + 12 * d + 12]
    size, item = r[0], struct.unpack('>H', r[2:4])[0]
    j = M['decos'].get(str(d))
    if j is None:                                         # no 3U jewel at all: sold, reported as such
        continue
    tri = [(M['skills'].get(str(r[8])), struct.unpack('b', r[9:10])[0])]
    if r[10]:
        tri.append((M['skills'].get(str(r[10])), struct.unpack('b', r[11:12])[0]))
    ur = code[U3DECO + 12 * j:U3DECO + 12 * j + 12]
    s1, p1, s2, p2 = struct.unpack('<BbBb', ur[8:12])
    u3 = [(s1, p1)] + ([(s2, p2)] if s2 else [])
    if ur[0] == size and sorted(tri) == sorted(u3):
        continue
    name3 = N['u3_items'][struct.unpack('<H', ur[2:4])[0]]
    out[str(item)] = (f"{N['tri_items'][item]} (size {size}: {skills_text(tri)}) -> {name3} (size {ur[0]}: "
                      f"{skills_text(u3)}): 3U has no jewel like it")
for tri_name in ('Mohran Scale', 'Mohran Brace', 'Sturdy Fang', 'Mohran Shell'):
    i = N['tri_items'].index(tri_name)
    out[str(i)] = (f"{tri_name} -> {N['u3_items'][M['items'][str(i)]]}: 3U has only the high-rank Jhen Mohran "
                   'material, the one the same recipes use')
json.dump(out, open(os.path.join(ROOT, 'tri2u3', 'data', 'approx.json'), 'w'), indent=0, ensure_ascii=False)
print(len(out), 'approximated Tri items')
