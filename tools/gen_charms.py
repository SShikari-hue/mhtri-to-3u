"""DEV ONLY (needs rom3u/code.bin and rom3g/code.bin): MH3U / MH3G charm generation tables -> tri2u3/data/charms.json.

The routine that turns a charm item into a talisman is USA 0x897d40 (3G 0x88de80, same code: only branch targets and
data addresses differ). For charm item 37 Mystery, 38 Shining, 39 Timeworn, 40 Enduring:
- skill 1: a row of list T1 (rand % n1); each row = u8 skill tree, u8 ?, s8 min, s8 max of the points;
- skill 2: only if rand % 100 >= the item's threshold (100 = never, 35, 25, 20), then a row of list T2 (rand % n2);
- points: max > 0 and min <= 0 -> a coin (rand & 1) picks 1..max or min..0, else min..max (rand % range);
- slots: score = sum of points / (row max * 0.1), clamped 0..20; weights row int(score) of 4 bytes (0-3 slots),
  rand % 100; talisman type from slots * 2 + score (thresholds in the code, see tri2u3/charms.py).
The list pointers are at USA 0xc41d24 (T1, T2 per item), the slot weights (21 rows x 4) at 0xc41d44 + 0x54 * k.
Run:  python3 tools/gen_charms.py
"""
import json
import os
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U3 = open(os.path.join(ROOT, 'rom3u', 'code.bin'), 'rb').read()
G3 = open(os.path.join(ROOT, 'rom3g', 'code.bin'), 'rb').read()


def off(a):
    if a >= 0xB84000:
        return a - 0xB84000 + 0xA84000
    if a >= 0xB00000:
        return a - 0xB00000 + 0xA00000
    return a - 0x100000


def word(code, a):
    return struct.unpack_from('<I', code, off(a))[0]


# the counts and thresholds are immediates of the routine: check them where the code loads them
FN, FN_3G = 0x897d40, 0x88de80
EXPECT = {0x897da0: 0xe3a0803c, 0x897db0: 0xe3a0803e, 0x897dc4: 0xe3a08023, 0x897dd8: 0xe3a08037,   # n1 60 62 35 55
          0x897d70: 0xe3a0b064, 0x897db4: 0xe3a0b023, 0x897dc8: 0xe3a0b019, 0x897ddc: 0xe3a0b014,   # 100 35 25 20
          0x897f64: 0xe3a0803e, 0x897f74: 0xe3a08039, 0x897f84: 0xe3a08053}                          # n2 62 57 83
for a, w in EXPECT.items():
    assert word(U3, a) == w, f'unexpected instruction at {a:#x}'
    assert word(G3, a - FN + FN_3G) == w, f'3G differs at {a - FN + FN_3G:#x}'
N1 = {37: 60, 38: 62, 39: 35, 40: 55}
N2 = {37: 0, 38: 62, 39: 57, 40: 83}
SKILL2 = {37: 100, 38: 35, 39: 25, 40: 20}

ptrs = [word(U3, 0xc41d24 + 4 * i) for i in range(8)]
out = {}
for k, it in enumerate((37, 38, 39, 40)):
    t1 = [list(struct.unpack_from('<BBbb', U3, off(ptrs[2 * k]) + 4 * i)) for i in range(N1[it])]
    t2 = [list(struct.unpack_from('<BBbb', U3, off(ptrs[2 * k + 1]) + 4 * i)) for i in range(N2[it])]
    sw = off(0xc41d44 + 0x54 * k)
    slots = [list(U3[sw + 4 * i:sw + 4 * i + 4]) for i in range(21)]
    assert all(sum(r) == 100 for r in slots)
    for lst in (t1, t2):
        if lst:
            b = b''.join(struct.pack('<BBbb', *r) for r in lst)
            assert G3.find(b) >= 0, f'3G list of item {it} differs'
    assert G3.find(bytes(sum(slots, []))) >= 0, f'3G slot weights of item {it} differ'
    out[str(it)] = dict(t1=[[r[0], r[2], r[3]] for r in t1], t2=[[r[0], r[2], r[3]] for r in t2],
                        skill2=SKILL2[it], slots=slots)
json.dump(out, open(os.path.join(ROOT, 'tri2u3', 'data', 'charms.json'), 'w'), separators=(',', ':'))
print('charms.json written:', {k: (len(v['t1']), len(v['t2'])) for k, v in out.items()})
