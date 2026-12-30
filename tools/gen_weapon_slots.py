"""DEV ONLY (needs the games' code.bin): jewel slots and data-row counts of every 3U / 3G weapon.
The armour/weapon data object (createInstance 3U 0x895a08 / 3G 0x88bb60, global 0xc40738) points +0x94 at a table of
13 pointers (3U 0xba353c, 3G 0xb99524), one per weapon kind 7-19 (index = kind - 7; kind 12 has none). Rows: 28 bytes,
slot count at +0x14; kinds 11, 13, 17 (bowguns / bow) 100-byte rows, slot count at +0x11 (slot function 0x894d64,
values above 3 read as 0; kind 12 always 0). Row count per kind at 3U 0xb0286c / 3G 0xaf7858 (accessor 0x892d38).
The weapon path of 0x894d64 does not check the id against the row count: an id past the last row reads the next
kind's table (an empty weapon of another type), so a weapon id >= rows is broken in the game.
Both games have the same counts and the same slots (checked here).
Output: tri2u3/data/weapon_slots.json = {"rows": {kind: n}, "slots": {kind: [slots of id 0, 1, ...]}} for kinds 7-19.
Run:  python3 tools/gen_weapon_slots.py"""
import json, os, struct
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAMES = {'3U': (os.path.join(ROOT, 'rom3u', 'code.bin'), 0xba353c, 0xb0286c),
         '3G': (os.path.join(ROOT, 'rom3g', 'code.bin'), 0xb99524, 0xaf7858)}
BIG = {11: 0x11, 13: 0x11, 17: 0x11}          # 100-byte rows: slot offset


def read(path, tbl, cnt):
    code = open(path, 'rb').read()
    rd = lambda a, n: code[a - 0x100000:a - 0x100000 + n]
    ptrs = struct.unpack('<13I', rd(tbl, 52))
    counts = struct.unpack('<13i', rd(cnt, 52))
    rows, slots = {}, {}
    for k in range(7, 20):
        n, p = counts[k - 7], ptrs[k - 7]
        rows[str(k)] = n if p else 0
        if not p or k == 12:
            slots[str(k)] = [0] * rows[str(k)]
            continue
        size, off = (100, BIG[k]) if k in BIG else (28, 0x14)
        s = [rd(p + size * i + off, 1)[0] for i in range(n)]
        slots[str(k)] = [v if v <= 3 else 0 for v in s]
    return dict(rows=rows, slots=slots)


def main():
    u3 = read(*GAMES['3U'])
    g3 = read(*GAMES['3G'])
    assert u3 == g3, '3U and 3G weapon tables differ'
    assert u3['rows']['12'] == 0 and all(0 <= v <= 3 for s in u3['slots'].values() for v in s)
    # every weapon the converter maps to must have a data row, except the 7 Tri event weapons whose 3U id is only in
    # the 3U name list
    maps = json.load(open(os.path.join(ROOT, 'tri2u3', 'data', 'maps.json')))
    out_of_rows = sorted({tuple(h) for d in maps['equip'].values() for h in d.values()
                          if h and h[0] >= 7 and h[1] >= u3['rows'][str(h[0])]})
    print('mapped weapons with no data row:', out_of_rows)
    assert out_of_rows == [(7, 136), (10, 146), (10, 147), (14, 115), (14, 116), (14, 117), (15, 114)], out_of_rows
    json.dump(u3, open(os.path.join(ROOT, 'tri2u3', 'data', 'weapon_slots.json'), 'w'), separators=(',', ':'))
    print('rows', u3['rows'])


if __name__ == '__main__':
    main()
