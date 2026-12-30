"""DEV ONLY (needs the Tri PAL main.dol and rom3u/ + rom3g/ code.bin): the Hunter Rank point curves of both games
-> tri2u3/data/hr_points.json.

Both games compute "points needed for rank n" the same way: a table of the first ranks, then steps of a fixed number
of points per rank up to a rank limit, list ended by 0xFFFF (rank 0 = 0, above 999 = 10,000,000).
- Tri: hunter_rank_points_get (PAL 0x8004DDD4, same address as the US build): 50 ranks at PAL 0x80581A88, steps of
  50 ranks at 0x80581DA8 ({u32 rank limit, u32 points per rank}); the addresses are read back from the function's
  lis/addi pairs.
- 3U: 0x998e8c (3G 0x98e878): 51 ranks at USA 0xc43764 (3G 0xc398cc), steps at table + 0x2C4, read from the function's
  literal pool. 3U ranks 1-8 need 0 points: they come from the port urgent quests until story flag 731 (0x2DB) is
  set (HR from points: 0x9995dc), set by a talk record (USA 0xb8f666) after port phase flag 0x70.
The two 3DS games have the same tables: the script checks it.
Run:  MHTRI_DATA=<Tri DATA partition> python3 tools/gen_hr_points.py
"""
import json
import os
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B3 = 0x100000


def dol_reader(path):
    d = open(path, 'rb').read()
    offs, addrs, sizes = (struct.unpack_from('>18I', d, x) for x in (0, 0x48, 0x90))

    def rd(a, n):
        for o, ad, sz in zip(offs, addrs, sizes):
            if ad <= a < ad + sz:
                return d[o + a - ad:o + a - ad + n]
        raise KeyError(hex(a))
    return rd


def tri_curve(dol):
    rd = dol_reader(dol)
    code = struct.unpack('>18I', rd(0x8004DE60, 18 * 4))
    # lis r3,-0x7fa8 / addi r4,r3,X (first ranks) ... lis r3,-0x7fa8 / addi r7,r3,Y (steps)
    his = [(w & 0xFFFF) for w in code if w >> 26 == 15]
    los = [(w & 0xFFFF) for w in code if w >> 26 == 14]
    hi = ((his[0] ^ 0x8000) - 0x8000) << 16 & 0xFFFFFFFF
    sx = lambda v: (v ^ 0x8000) - 0x8000
    first, steps_at = hi + sx(los[0]), hi + sx(los[1])
    assert (first, steps_at) == (0x80581A88, 0x80581DA8), (hex(first), hex(steps_at))
    table = list(struct.unpack('>50I', rd(first, 200)))
    steps = []
    a = steps_at
    while True:
        lim, per = struct.unpack('>2I', rd(a, 8))
        if lim == 0xFFFF:
            break
        steps.append([lim, per])
        a += 8
    return {'first': table, 'base_rank': 50, 'steps': steps}


def u3_curve(path, fn, tbl):
    c = open(path, 'rb').read()
    w = lambda a: struct.unpack_from('<I', c, a - B3)[0]
    assert w(fn + 0x7C + 4) == tbl, hex(w(fn + 0x7C + 4))
    table = [w(tbl + 4 * k) for k in range(51)]
    steps, a = [], tbl + 0x2C4
    while w(a) != 0xFFFF:
        steps.append([w(a), w(a + 4)])
        a += 8
    return {'first': table, 'base_rank': 51, 'steps': steps}


def main():
    tri = tri_curve(os.path.join(os.environ['MHTRI_DATA'], 'sys', 'main.dol'))
    u3 = u3_curve(os.path.join(ROOT, 'rom3u', 'code.bin'), 0x998e8c, 0xc43764)
    g3 = u3_curve(os.path.join(ROOT, 'rom3g', 'code.bin'), 0x98e878, 0xc398cc)
    assert u3 == g3, '3U and 3G curves differ'
    out = os.path.join(ROOT, 'tri2u3', 'data', 'hr_points.json')
    with open(out, 'w') as f:
        json.dump({'tri': tri, 'u3': u3}, f)
    print('written', out)


if __name__ == '__main__':
    main()
