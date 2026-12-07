"""Bowgun data for the converter -> tri2u3/data/bowguns.json.

make_cost[kind][id]: what making a part cost in Tri (lb_seisan_price_get = the part record's price, materials =
lb_seisan_materials_get(kind, id, 0) from buki_sei_tbl04/05/06 for kinds 11/12/13); parts with no make recipe were
never paid for. frame_upgrades[id][level]: what each frame level cost.

Tri builds a bowgun from three parts (frame kind 11, barrel 12, stock 13). Only frames are upgraded, in levels
(_EQUIP byte 1, up to 6); barrels and stocks have no upgrade tree (no kakou_tbl for kinds 11-13). Upgrading a frame to
level L costs int(price * lb_gun_upgrade_price_tbl[L]) zenny plus the materials lb_seisan_materials_get(11, id, L)
picks from the frame's make recipe (buki_sei_tbl04) by the level nibbles of its six conditions.

Sources (PAL disc, DATA partition given with the MHTRI_DATA environment variable):
  files/01/com_data.rso   export frame_data   (0x24 B rows: +3 growth row, +0xC price)
  files/01/lobby_data.rso export buki_sei_tbl04 (0x24 B rows: +2 item, +4 6x(item,count), +0x1C 6 condition bytes)
  gun_level_bonus_tbl (decomp Pl/pl_act_step_data.cpp, identical in the PAL main.dol)
"""
import json, os, struct

GAME = os.path.join(os.environ['MHTRI_DATA'], 'files', '01')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

GUN_LEVEL_BONUS = [
    0, 20, 20, 30, 10, 10, 10, 0, 20, 20,
    20, 20, 10, 10, 0, 20, 20, 10, 20, 20,
    10, 0, 10, 10, 20, 20, 20, 20, 0, 10,
    10, 10, 30, 20, 20, 1, 10, 10, 10, 0,
    0, 0, 1, 20, 10, 10, 0, 0, 0, 1,
    20, 20, 10, 0, 0, 0, 1, 20, 20, 20,
    0, 0, 0, 1, 30, 20, 20, 0, 0, 0,
    0, 0,
]
UPGRADE_FACTOR = [0.5, 0.2, 0.3, 0.8, 1.5, 2.0, 3.0]     # lb_gun_upgrade_price_tbl (f32)


def f32(x):
    return struct.unpack('>f', struct.pack('>f', x))[0]


def rso_exports(path):
    d = open(path, 'rb').read()
    nsec, secoff = struct.unpack_from('>II', d, 8)
    secs = [struct.unpack_from('>II', d, secoff + 8 * i) for i in range(nsec)]
    eo, es, en = struct.unpack_from('>III', d, 0x40)
    out = {}
    for i in range(es // 16):
        no, val, sec, _ = struct.unpack_from('>IIII', d, eo + 16 * i)
        name = d[en + no:d.index(b'\0', en + no)].decode('latin1')
        if sec < nsec:
            out[name] = (secs[sec][0] & ~1) + val
    return d, out


def level_materials(row, flag, level):
    """lb_seisan_materials_get: the (up to 4) materials of `row` used at `level` (0 = making the frame)."""
    out = []
    for i in range(6):
        n = row['cond'][i] >> 4
        if n == 0:
            use = level == 0
        elif n == 1:
            use = level == 0 or (flag == 0 and level < 4)
        elif n == 2:
            use = level == 0 or flag != 0 or level > 3
        elif n == 3:
            use = level != 0 and (flag != 0 or level > 2)
        elif n == 4:
            use = level != 0 and (flag != 0 or level >= 6) and (flag != 1 or level >= 3)
        elif n == 5:
            use = level != 0 and flag == 0 and level < 4
        elif n == 6:
            use = level != 0 and (flag != 0 or level > 3)
        elif n == 7:
            use = level != 0
        else:
            use = True              # retail's switch has no case for it: falls through to the add
        if use and len(out) <= 3:
            out.append(row['mats'][i])
    return [m for m in out if m[0]]


def main():
    com, cx = rso_exports(os.path.join(GAME, 'com_data.rso'))
    lob, lx = rso_exports(os.path.join(GAME, 'lobby_data.rso'))
    frames = {}
    o = cx['frame_data']
    end = cx['stock_data']
    for i in range((end - o) // 0x24):
        r = com[o + 0x24 * i:o + 0x24 * (i + 1)]
        frames[i] = dict(growth=r[3], price=struct.unpack_from('>i', r, 0xC)[0])
    def recipes(name):
        rows = {}
        o = lx[name]
        while True:
            item = struct.unpack_from('>H', lob, o + 2)[0]
            if item == 0xFFFF:
                break
            rows[item] = dict(mats=[list(struct.unpack_from('>HH', lob, o + 4 + 4 * j)) for j in range(6)],
                              cond=list(lob[o + 0x1C:o + 0x22]))
            o += 0x24
        return rows

    def prices(start, end):
        return {i: struct.unpack_from('>i', com, start + 0x24 * i + 0xC)[0] for i in range((end - start) // 0x24)}

    rows = recipes('buki_sei_tbl04')
    # part records: frame_data, then stock_data, then barrel_data (export order in com_data.rso)
    part_prices = {11: prices(cx['frame_data'], cx['stock_data']),
                   13: prices(cx['stock_data'], cx['barrel_data']),
                   12: prices(cx['barrel_data'], cx['barrel_data'] + 0x24 * 21)}
    make = {}
    for kind, tbl in ((11, 'buki_sei_tbl04'), (12, 'buki_sei_tbl05'), (13, 'buki_sei_tbl06')):
        make[str(kind)] = {}
        for i, r in recipes(tbl).items():
            flag = GUN_LEVEL_BONUS[frames[i]['growth'] * 7] if i in frames else 0
            make[str(kind)][str(i)] = dict(zenny=part_prices[kind].get(i, 0), mats=level_materials(r, flag, 0))
    out = {}
    for i, fr in frames.items():
        if i not in rows or not fr['price']:
            continue
        flag = GUN_LEVEL_BONUS[fr['growth'] * 7]
        levels = {}
        for lv in range(1, 7):
            levels[lv] = dict(zenny=int(f32(f32(float(fr['price'])) * f32(UPGRADE_FACTOR[lv]))),
                              mats=level_materials(rows[i], flag, lv))
        out[str(i)] = dict(price=fr['price'], growth=fr['growth'], levels=levels)
    path = os.path.join(ROOT, 'tri2u3', 'data', 'bowguns.json')
    json.dump({'frame_upgrades': out, 'make_cost': make}, open(path, 'w'), indent=1)
    print(f'{len(out)} frames, make costs {[len(v) for v in make.values()]} -> {path}')


if __name__ == '__main__':
    main()
