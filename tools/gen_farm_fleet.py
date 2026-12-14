"""DEV ONLY (needs both games' files): farm requests and Hunting Fleet tables -> tri2u3/data/farm_fleet.json.

Tri (decomp names are swapped: its `lb_ship_*` / `ship_0x4654` is the FARM, its `lb_farm_*` / 0x3F38 is the FLEET):
  farm   slot 0x4654: u8 level[4] (fields, mushrooms, honey, insects), 3 requests of 8 B at 0x4658 (u16 item, u16 bonus
         item, u8 cycles left, u8 cycles paid, u16 seed), u8 request slots at 0x4670. Harvest `lb_ship_holds_fill`,
         price `lb_ship_price_get` (resource points per cycle, paid when ordering).
  fleet  slot 0x3F38: 3 boats of 0xC B (u8 state 0 port / 1 back / 2 at sea, u8 sea grade, u8 level, u8 destination,
         s8 days, u8 bonus, u16 tackle item, u16 seed, u8 grade and bonus when it left); destinations
         `lb_farm_seed_rows` (12 x {level, days, u16 cost}).
3U keeps both systems with the same records (little-endian): farm block 0x5E24..0x5E41, fleet block 0x5B44; the
destination table (USA 0xb9a944, 3G 0xb9092c) and the farm goods tables (USA 0xbfffe8.., pointer array 0xbfffc8;
3G 0xbf6150..) hold the same values, minus the Tri items 3U does not have.

Sources: Tri USA sys/main.dol (MHTRI_USA_DOL; the PAL tables are identical, checked by byte search), Tri PAL com_data
Item_data (MHTRI_DATA), rom3u/code.bin and rom3g/code.bin.
"""
import json, os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.gen_bowgun_tables import rso_exports, GAME

DOL = open(os.environ['MHTRI_USA_DOL'], 'rb').read()
PAL = open(os.path.join(os.environ['MHTRI_DATA'], 'sys', 'main.dol'), 'rb').read()
offs, addrs, sizes = (struct.unpack_from('>18I', DOL, o) for o in (0, 0x48, 0x90))


def rd(a, n):
    for o, s, z in zip(offs, addrs, sizes):
        if s <= a < s + z:
            return DOL[o + a - s:o + a - s + n]
    raise KeyError(hex(a))


def zlist(a, fmt):
    out, w = [], struct.calcsize(fmt)
    while True:
        v = struct.unpack(fmt, rd(a + w * len(out), w))
        if v[0] == 0:
            return out
        out.append(v if len(v) > 1 else v[0])


goods = [zlist(a, '>HH') for a in struct.unpack('>4I', rd(0x805BA7E8, 16))]
bonus = [zlist(a, '>H') for a in struct.unpack('>4I', rd(0x805BA7F8, 16))]
filler = list(struct.unpack('>4H', rd(0x80791EF0, 8)))
weights = list(struct.unpack('>4h', rd(0x80791F00, 8)))
kind_chance = list(rd(0x80791F08, 8))
dest = [list(struct.unpack('>BBH', rd(0x805B82D8 + 4 * i, 4))) for i in range(12)]
for blob in (rd(0x805BA750, 0x54), rd(0x805B82D8, 0x30), rd(0x80791EF0, 0x20)):
    assert PAL.find(blob) != -1, 'PAL table differs from USA'

d, ex = rso_exports(os.path.join(GAME, 'com_data.rso'))
item_level = [d[ex['Item_data'] + 0x14 * i + 1] for i in range(747)]   # GetItemData()->level_0x01

u3 = {}
for tag, path, dest_at, ptrs_at in (('us', 'rom3u', 0xb9a944, 0xbfffc8), ('jp', 'rom3g', 0xb9092c, 0xbf6130)):
    p = os.path.join(ROOT, path, 'code.bin')
    if not os.path.exists(p):
        continue
    c = open(p, 'rb').read()
    assert [list(struct.unpack_from('<BBH', c, dest_at - 0x100000 + 4 * i)) for i in range(12)] == dest, tag
    ptrs = struct.unpack_from('<8I', c, ptrs_at - 0x100000)   # 4 goods lists (u16 item, u16 price), 4 bonus lists

    def lst(a, w):
        out, o = [], a - 0x100000
        while struct.unpack_from('<H', c, o)[0]:
            out.append(list(struct.unpack_from('<HH', c, o)) if w == 4 else struct.unpack_from('<H', c, o)[0])
            o += w
        return out
    u3[tag] = dict(goods=[lst(a, 4) for a in ptrs[:4]], bonus=[lst(a, 2) for a in ptrs[4:]])
assert u3['us'] == u3.get('jp', u3['us']), '3G farm lists differ'

out = dict(goods=goods, bonus=bonus, filler=filler, weights=weights, kind_chance=kind_chance, dest=dest,
           item_level=item_level, u3=u3['us'])
json.dump(out, open(os.path.join(ROOT, 'tri2u3', 'data', 'farm_fleet.json'), 'w'), separators=(',', ':'))
print('farm goods', [len(g) for g in goods], '-> 3U', [len(g) for g in u3['us']['goods']], '; destinations', len(dest))
