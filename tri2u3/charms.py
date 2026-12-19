"""MH3 Ultimate / 3G talismans: the game's own charm generation, the hunter's charm table, legal talismans.

3U makes a talisman from a charm item with routine USA 0x897d40 (3G 0x88de80, same code; tables in data/charms.json,
see tools/gen_charms.py). Every random number comes from channel 1 of the game's random ring: x -> 176 * x mod 65363
(func 0x590c80, 0 counts as 1). The four channels are saved in the hunter file (block 0x56C8, 3G 0x56E0) and loaded
back (sUserData_pack / unpack), so a hunter never leaves the cycle its channel 1 is on. The ring has 17 cycles
(12 of 5400 values, 2 of 200, 3 of 54): these are the "charm tables" players talk about. A talisman can exist for a
hunter only if some value of its cycle produces it.

Tri makes talismans differently (fixed rows, fixed points), so most Tri talismans cannot come out of 3U at all. The
converter gives every converted hunter random channels on one of the 12 full cycles, like a hunter made in 3U, and
turns each Tri talisman into the closest one its table can produce (legalize).
"""
import functools
import random
import struct

from .datafiles import load_json

MOD, MUL = 65363, 176
ITEMS = (37, 38, 39, 40)              # Mystery, Shining, Timeworn, Enduring Charm
FULL = 5400                           # length of the 12 normal cycles
SLOT_COST = 2                         # one slot counts as 2 skill points when looking for the closest talisman


def nxt(x):
    """func_00590c80, exactly (its multiply-high reduction included)."""
    if x == 0:
        x = 1
    r0 = x * 176
    q = ((r0 * 0x2015AEA7 + 0x2015AEA7) >> 32) >> 13
    return (r0 + q * 173) & 0xFFFF


def _f32(v):
    return struct.unpack('<f', struct.pack('<f', v))[0]


_TENTH = _f32(0.1)                    # 0x3dcccccd


def _points(row, rand):
    lo, hi = row[1], row[2]
    if hi > 0 and lo <= 0:
        if rand() & 1:
            base, n = 1, hi
        else:
            base, n = lo, 1 - lo
    else:
        base, n = lo, hi - lo + 1
    if n:
        base += rand() % n
    return base


def _s8(v):
    v &= 0xFF
    return v - 256 if v > 127 else v


def generate(item, x):
    """The talisman the game makes from charm `item` when channel 1 holds x:
    (type id 1-10, slots, skill 1, points 1, skill 2, points 2)."""
    t = load_json('charms.json')[str(item)]
    st = [x]

    def rand():
        st[0] = nxt(st[0])
        return st[0]

    row1 = t['t1'][rand() % len(t['t1'])]
    v1 = _points(row1, rand)
    rec4, rec5 = (row1[0] if v1 else 0), v1 & 0xFF
    sk2, v2, row2 = 0, 0, None
    if not t['skill2'] > rand() % 100:
        row2 = t['t2'][rand() % len(t['t2'])]
        v2 = _points(row2, rand)
        sk2 = row2[0] if v2 else 0
    rec6, rec7 = sk2 & 0xFF, v2 & 0xFF
    if rec4 == rec6:
        rec6 = rec7 = 0
    if rec5 == 0:
        rec4, rec5, rec6, rec7 = rec6, rec7, 0, 0
    score = 0.0
    for row, v in ((row1, _s8(rec5)), (row2, _s8(rec7))):
        if row is None:
            continue
        d = _f32(_f32(row[2]) * _TENTH)
        score = _f32(score + (0.0 if v < 0 else _f32(v / d)))
    score = min(max(score, 0.0), 20.0)
    r = rand() % 100
    acc, slots = 0, 0
    for w in t['slots'][int(score)]:
        acc += w
        if r < acc:
            break
        slots += 1
    v = _f32(slots * 2 + score)
    if item == 37:
        tid = 1 if v >= 8 else 0
    elif item == 38:
        tid = 3 if v >= 8 else 2
    elif item == 39:
        tid = 6 if v >= 13 else 5 if v >= 8 else 4
    else:
        tid = 9 if v >= 16 else 8 if v >= 10 else 7
    return (tid + 1, slots, rec4, _s8(rec5), rec6, _s8(rec7))


@functools.lru_cache(maxsize=1)
def _cycles():
    """{value: cycle index} for the values on a cycle, and the cycles."""
    where, cycles = {}, []
    for s in range(1, 0x10000):
        if s in where:
            continue
        path, pos, x = [], {}, s
        while x not in where and x not in pos:
            pos[x] = len(path)
            path.append(x)
            x = nxt(x)
        if x in pos:
            cyc = path[pos[x]:]
            for y in cyc:
                where[y] = len(cycles)
            cycles.append(cyc)
    return where, cycles


def cycle_of(x):
    """The cycle (list of values) channel value x is on; 0 counts as 1, a value off every cycle (65363 and up) is
    on the cycle it falls into."""
    where, cycles = _cycles()
    x = x or 1
    while x not in where:
        x = nxt(x)
    return cycles[where[x]]


def random_channels(rng=None):
    """Four channel values on full cycles, like the ones a hunter made in the game carries."""
    rng = rng or random.SystemRandom()
    where, cycles = _cycles()
    out = []
    while len(out) < 4:
        x = rng.randrange(1, MOD)
        if x in where and len(cycles[where[x]]) == FULL:
            out.append(x)
    return out


@functools.lru_cache(maxsize=4)
def possible(ch1):
    """Every talisman a hunter whose channel 1 is on the cycle of ch1 can get from a charm item."""
    cyc = cycle_of(ch1)
    return frozenset(generate(it, x) for it in ITEMS for x in cyc)


def _skills(c):
    d = {}
    if c[2]:
        d[c[2]] = c[3]
    if c[4]:
        d[c[4]] = d.get(c[4], 0) + c[5]
    return d


class Legalizer:
    """Finds, for a talisman, the closest one the hunter's charm table can produce."""

    def __init__(self, ch1):
        self.ok = possible(ch1)
        self.cands = [(c, _skills(c)) for c in self.ok]
        self.by_skill = {}
        for c, sk in self.cands:
            for s in sk:
                self.by_skill.setdefault(s, []).append((c, sk))

    def fix(self, charm):
        """charm = (type id, slots, skill 1, points 1, skill 2, points 2). Returns the same tuple if the table can
        produce it, else the closest such talisman: fewest skill points changed (a slot counts as SLOT_COST points),
        then not better than the Tri one, then the same type, then the same skill order."""
        charm = tuple(charm)
        if charm in self.ok:
            return charm
        want = _skills(charm)
        pool = [x for s in want for x in self.by_skill.get(s, [])] or self.cands
        best, key = None, None
        for c, sk in pool:
            diff = sum(abs(want.get(s, 0) - sk.get(s, 0)) for s in set(want) | set(sk))
            gain = sum(max(0, sk.get(s, 0) - want.get(s, 0)) for s in sk) + max(0, c[1] - charm[1]) * SLOT_COST
            k = (diff + abs(c[1] - charm[1]) * SLOT_COST, gain, c[0] != charm[0], c[2] != charm[2], c)
            if key is None or k < key:
                best, key = c, k
        return best
