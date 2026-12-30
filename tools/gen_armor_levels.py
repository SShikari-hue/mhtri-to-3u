"""DEV ONLY (needs both games' files): armour upgrade levels and dye colours -> tri2u3/data/armor_levels.json.

The level of an armour piece is byte 1 of its record in both games (0 = level 1).
u3_max[kind][id]  last level of the 3U piece (level row 0xbc0050, byte +8 = end of the last stage; cap 0x8954cc)
u3_dye[kind][id]  default dye "rrggbb" of the 3U pieces that can be recoloured (armour row +4 == 2, colour index +5 into
                  the palette 0xb028a0), null for the others
tri_dye[kind][id] [default dye of the Tri piece as the game stores it (RGB565, equip_record_register),
                  always recolourable]
refund[kind][id]  Tri pieces whose last level is above the 3U one: cost of reaching each level above it, as
                  {level byte: [zenny, [[item, count], ...]]} (lb_armor_upgrade_price_get + lb_kakou_materials_get)
MH3 Ultimate USA, Europe and MH3G have the same tables (3G: level rows 0xbb6038, checked byte for byte below when
rom3g/code.bin is there).

Sources: rom3u/code.bin; Tri PAL DATA partition (MHTRI_DATA): files/01/com_data.rso exports armor_data / armor_data2
(pointers are RSO internal relocations), sys/main.dol palette armor_color_table (PAL file offset 0x5c2af8).
"""
import json, os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.gen_bowgun_tables import rso_exports, f32, GAME

code = open(os.path.join(ROOT, 'rom3u', 'code.bin'), 'rb').read()
maps = json.load(open(os.path.join(ROOT, 'tri2u3', 'data', 'maps.json')))
# Tri "+" pieces the converter gives as 3U's base piece (tools/gen_equip_approx.py) need the same rows
approx = json.load(open(os.path.join(ROOT, 'tri2u3', 'data', 'equip_approx.json')))
for _k, _v in approx.items():
    for _i, _hit in _v.items():
        maps['equip'].setdefault(_k, {}).setdefault(_i, _hit)
PRICE = [(0.08, 50.0), (0.11, 100.0), (0.14, 250.0), (0.17, 500.0), (0.2, 1500.0), (1.5, 4000.0)]
SPHERE = [0x147, 0x148, 0x1BC, 0x1BD, 0x1BE]      # item of stages 0-4; stage 5 uses the piece's own materials


def rd(c, a, n):
    return c[a - 0x100000:a - 0x100000 + n]


arm = struct.unpack('<6I', rd(code, 0xbc0038, 24))
lev = struct.unpack('<6I', rd(code, 0xbc0050, 24))
cnt = struct.unpack('<6i', rd(code, 0xb02854, 24))
pal3 = rd(code, 0xb028a0, 132)

d, exports = rso_exports(os.path.join(GAME, 'com_data.rso'))
secs = [struct.unpack_from('>II', d, struct.unpack_from('>I', d, 12)[0] + 8 * i)
        for i in range(struct.unpack_from('>I', d, 8)[0])]
rel_off, rel_size = struct.unpack_from('>II', d, 0x30)
rel = {}
for i in range(rel_size // 12):
    at, info, add = struct.unpack_from('>III', d, rel_off + 12 * i)
    if info & 0xFF == 1:
        rel[at] = (secs[info >> 8][0] & ~1) + add
tri_arm = [rel[exports['armor_data'] + 4 * i] for i in range(5)]
tri_lev = [rel[exports['armor_data2'] + 4 * i] for i in range(5)]
dol = open(os.path.join(os.environ['MHTRI_DATA'], 'sys', 'main.dol'), 'rb').read()
palT = dol[0x5c2af8:0x5c2af8 + 132]


def stage(top_step, ends, level):
    n = level + 1
    if n <= ends[0]: return 0
    if n <= ends[1]: return 1
    if n <= ends[2]: return 2
    if n == ends[2] + 1: return 5 if top_step else 3
    if n <= ends[3]: return 3
    if n <= ends[4]: return 4
    return 0


out = dict(u3_max={}, u3_dye={}, tri_dye={}, refund={})
for k in range(1, 6):
    out['u3_max'][k] = [rd(code, lev[k - 1] + 32 * i, 32)[8] for i in range(cnt[k - 1])]
    out['u3_dye'][k] = [(lambda r: pal3[3 * r[5]:3 * r[5] + 3].hex() if r[4] == 2 else None)
                        (rd(code, arm[k - 1] + 24 * i, 24)) for i in range(cnt[k - 1])]
    td, rf = {}, {}
    for i in sorted(map(int, maps['equip'][str(k)])):
        a = d[tri_arm[k - 1] + 24 * i:][:24]
        r = d[tri_lev[k - 1] + 28 * i:][:28]
        c = palT[3 * a[5]:3 * a[5] + 3]
        td[i] = [(c[0] & 0xF8) << 8 | (c[1] & 0xFC) << 3 | c[2] >> 3, a[4] == 2]
        hit = maps['equip'][str(k)][str(i)]
        if not hit or not i:
            continue
        ends, price = r[3:8], struct.unpack_from('>i', r, 8)[0]
        top3 = out['u3_max'][k][hit[1]]
        if ends[4] <= top3:
            continue
        own = [list(struct.unpack_from('>Hh', r, 12 + 4 * m)) for m in range(4)]
        rf[i] = {}
        for lv in range(top3, ends[4]):
            s = stage(a[1], ends, lv)
            z = int(f32(f32(price * f32(PRICE[s][0])) + PRICE[s][1]))
            rf[i][lv] = [z, [m for m in own if m[0] and m[1] > 0] if s == 5 else [[SPHERE[s], 1]]]
    out['tri_dye'][k], out['refund'][k] = td, rf
json.dump(out, open(os.path.join(ROOT, 'tri2u3', 'data', 'armor_levels.json'), 'w'), separators=(',', ':'))
print('refund:', out['refund'])

jp = os.path.join(ROOT, 'rom3g', 'code.bin')
if os.path.exists(jp):
    g = open(jp, 'rb').read()
    q = struct.unpack('<6I', rd(g, 0xbb6038, 24))
    same = all(rd(g, q[k], 32 * cnt[k]) == rd(code, lev[k], 32 * cnt[k]) for k in range(5))
    print('3G level rows identical:', same, '- palette identical:', rd(g, 0xaf788c, 132) == pal3)
