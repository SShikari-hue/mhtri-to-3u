"""DEV ONLY (needs rom3u/ and rom3g/: code.bin + romfs): the smallest and largest size each monster can have in
MH3U / MH3G -> tri2u3/data/u3_sizes.json.

A monster's size (percent) is the quest's base size moved by a roll of one of the game's size tables
(USA 0x5c0754, the same routine as Tri's em_size_scale_pick): size + pct - 100, pct from a weighted row
{weight, min, max} of table `variant`. Size 0 means 100. The tables are reached through the pointer array at USA
0xc39f04 (index 0 = none), stored by the enemy manager set-up at 0x5bff08.
Where the base size and the table come from:
- quests: every .quest file (rQuestData, loader rQuestData_vf11 0x15bc4c), 5 monster records of 11 bytes:
  byte 0 = monster, byte 8 = base size, byte 9 = size table (read back by 0x62e428 / 0x635110 from the quest);
- Moga Woods (sFreeQuest): 41 records of 16 bytes at USA 0xc00118 (byte 0 = monster, u16 +10 = base size,
  u16 +12 = size table), copied into the save by the new-hunter set-up 0x603aa4 and never changed after (a 40-hour
  3U save still holds them unchanged).
Both games have the same tables, the same Moga Woods records and the same quest records: the script checks it.
Run:  python3 tools/gen_sizes.py
"""
import glob
import json
import os
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Stream:
    def __init__(self, b, langs):
        self.b, self.o, self.langs = b, 0, langs

    def take(self, fmt):
        v = struct.unpack_from(fmt, self.b, self.o)
        self.o += struct.calcsize(fmt)
        return v

    def strings(self):
        for _ in range(self.langs):
            n, = self.take('<I')
            self.o += n


def quest_monsters(path, langs):
    """(quest number, [(monster, base size, size table)]) of one .quest file, read in the order of rQuestData_vf11."""
    s = Stream(open(path, 'rb').read(), langs)
    assert s.take('<II') == (0x53445451, 5), path          # 'QTDS', version 5
    s.strings()
    no, = s.take('<H')
    s.strings(); s.take('<2B'); s.strings(); s.take('<h'); s.strings(); s.take('<3H')
    s.strings(); s.strings(); s.take('<2B'); s.take('<2I')
    mons = []
    for _ in range(5):
        r = s.take('<11B')
        if r[0]:
            mons.append((r[0], r[8], r[9]))
    return no, mons


def size_tables(code, arr):
    out = {}
    for v in range(1, 256):
        p, = struct.unpack_from('<I', code, arr - 0x100000 + 4 * v)
        if not p:
            break
        rows, o = [], p - 0x100000
        while struct.unpack_from('<H', code, o)[0] != 0xFFFF:
            rows.append(struct.unpack_from('<3H', code, o))
            o += 6
        out[v] = rows
    return out


def span(tabs, size, var):
    if size == 0:
        return 100, 100
    rows = tabs.get(var)
    if not rows or not sum(r[0] for r in rows):
        return size, size
    return size + min(r[1] for r in rows) - 100, size + max(r[2] for r in rows) - 100


def ranges(rom, arr, moga, quest_glob, langs):
    code = open(os.path.join(ROOT, rom, 'code.bin'), 'rb').read()
    tabs = size_tables(code, arr)
    out = {}

    def add(em, lo, hi):
        r = out.setdefault(em, [lo, hi])
        r[0], r[1] = min(r[0], lo), max(r[1], hi)

    files = sorted(glob.glob(os.path.join(ROOT, rom, quest_glob)))
    assert len(files) > 300, rom
    for f in files:
        for em, size, var in quest_monsters(f, langs)[1]:
            add(em, *span(tabs, size, var))
    for i in range(41):
        o = moga - 0x100000 + 16 * i
        em = code[o]
        size, var = struct.unpack_from('<HH', code, o + 10)
        if em:
            add(em, *span(tabs, size, var))
    return tabs, out


U3 = open(os.path.join(ROOT, 'rom3u', 'code.bin'), 'rb').read()
G3 = open(os.path.join(ROOT, 'rom3g', 'code.bin'), 'rb').read()


def lit(code, a):
    return struct.unpack_from('<I', code, a - 0x100000)[0]


# USA: the pointer array and the Moga Woods table where the code loads them
assert lit(U3, 0x5c0028) == 0xc39f04 and lit(U3, 0x603b9c) == 0xc00118 and lit(U3, 0x603ba4) == 0xc001d8
tu, ru = ranges('rom3u', 0xc39f04, 0xc00118, 'romfs/quest/us/q_*.quest', 5)
# 3G: same tables and records at other addresses (found by content)
first = struct.pack('<3H', *tu[1][0]) + struct.pack('<3H', *tu[1][1])
t1 = G3.find(first) + 0x100000
arr = G3.find(struct.pack('<I', t1)) + 0x100000 - 4
moga = G3.find(U3[0xc00118 - 0x100000:0xc003a8 - 0x100000]) + 0x100000
assert t1 > 0x100000 and moga > 0x100000
tg, rg = ranges('rom3g', arr, moga, 'romfs/quest/q_*.quest', 1)
assert tu == tg, '3G size tables differ'
assert ru == rg, '3G size ranges differ'

out = {'ranges': {str(k): v for k, v in sorted(ru.items())}}
dst = os.path.join(ROOT, 'tri2u3', 'data', 'u3_sizes.json')
with open(dst, 'w') as f:
    json.dump(out, f, separators=(',', ':'))
print(f'{len(ru)} monsters -> {dst} (3G tables at {arr:#x}, Moga Woods at {moga:#x}: same results)')
