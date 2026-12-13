"""DEV ONLY (needs both games' files): combination recipes -> tri2u3/data/combos.json, {Tri known bit: 3U known bit}.

Both games list the recipes of each first ingredient in order: index rows (u16 item, u8 count, u8 -) ending with item
0xFFFF, then 8-byte recipes (u16 second ingredient, u16 result, u8 yield, u8 -, u16 known bit + flags).
  Tri PAL sys/main.dol: index at file 0x600760, 131 recipes at 0x600348 (known bit = high byte of the last word)
  3U code.bin:          index at file 0xa91ce2, 176 recipes at 0xa91762 (known bit = low 9 bits)
Two recipes are the same when both ingredients and the result are the same items (data/maps.json)."""
import json, os, struct
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'tri2u3', 'data')
items = {int(k): v for k, v in json.load(open(os.path.join(DATA, 'maps.json')))['items'].items()}
tri = open(os.path.join(os.environ['MHTRI_DATA'], 'sys', 'main.dol'), 'rb').read()
u3 = open(os.path.join(ROOT, 'rom3u', 'code.bin'), 'rb').read()


def recipes(b, e, index, rows, bit):
    out, n = {}, 0
    while True:
        item, count, _ = struct.unpack_from(e + 'HBB', b, index)
        if item == 0xFFFF:
            return out
        for _ in range(count):
            other, result, _, _, word = struct.unpack_from(e + 'HHBBH', b, rows + 8 * n)
            out[bit(word)] = (frozenset((item, other)), result)
            n += 1
        index += 4


T = recipes(tri, '>', 0x600760, 0x6004d0 - 8 * 0x31, lambda w: w >> 8)
U = recipes(u3, '<', 0xa91ce2, 0xa91ada - 8 * 0x6f, lambda w: w & 0x1FF)
by_items = {v: k for k, v in U.items()}
out = {}
for bit, (pair, result) in sorted(T.items()):
    hit = by_items.get((frozenset(items.get(i) for i in pair), items.get(result)))
    if hit is not None:
        out[str(bit)] = hit
json.dump(out, open(os.path.join(DATA, 'combos.json'), 'w'))
print(len(T), 'Tri recipes,', len(U), '3U recipes,', len(out), 'matched')
