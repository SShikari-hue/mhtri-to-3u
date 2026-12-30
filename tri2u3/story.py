"""MH3U story chain, rebuilt without the game.

The village (updateKey 0x60c4c4) and port (0x606f3c) chains of MH3U advance one step at a time: a step either
needs some key quests cleared, or an event flag. data/story_tables.json holds what the game does, recorded from the
game's own code (tools/gen_story_tables.py):
  - table["<village case>,<port case|none>"]: the story flags and the other bytes the chain leaves set when it is
    pushed to those targets (missing key quests filled in, event steps forced);
  - rules["v<case>" / "p<case>"]: which subsets of a case's key quests let the game advance by itself (bit i = the
    i-th quest of the case), so the quests that have to be filled in are known exactly.
Unlock side effects (farm levels, argosy ships) and Kayamba joining (flag 0x28: Cha-Cha's record is merged into
Kayamba's) are applied here as the game's unlock routine (0x5f2cb0) does.
"""
from .datafiles import load_json

D = load_json('story_tables.json')
CASE_Q = {int(k): v for k, v in D['case_q'].items()}
PCASE = {int(k): v for k, v in D['pcase'].items()}
QUESTS = D['quest_bits']                         # quest-clear bit index -> quest id (0 = unused)
QIDX = {}
for _i, _q in enumerate(QUESTS):
    QIDX.setdefault(_q, _i)
B = 4                                            # file offset of the save block
FLAGS = B + 0x5E46                               # story flag bitfield
QUEST_CLEAR = B + 0x6E74
CHACHA, KAYAMBA = B + 0x6F40, B + 0x7088         # companion records, 0x148 bytes each
MASK_LEVELS = (20, 60, 120, 200, 300)            # mask experience -> level (code 0x5ae0dc, table 0xb00a28)
# unlock flags with side effects (raise a level byte to at least the value), from the game's unlock routine
SIDE = {0x7F: (B + 0x5E25, 2), 0x80: (B + 0x5E25, 3), 0x81: (B + 0x5E24, 2), 0x82: (B + 0x5E24, 3),
        0x83: (B + 0x5E27, 1), 0x84: (B + 0x5E27, 2), 0x85: (B + 0x5E27, 3),
        0x86: (B + 0x5E26, 1), 0x87: (B + 0x5E26, 2), 0x88: (B + 0x5E26, 3),
        0x8F: (B + 0x5E40, 2), 0x90: (B + 0x5E40, 3),
        # Hunting Fleet boats 1-3 (records of 0xC at block 0x5B44, level at +2): 0x00-0x02 level 1, 0x03-0x05 level 2
        # (the same flags and levels as Tri's lb_progress_unlock, Tri records at slot 0x3F38)
        0x00: (B + 0x5B46, 1), 0x01: (B + 0x5B52, 1), 0x02: (B + 0x5B5E, 1),
        0x03: (B + 0x5B46, 2), 0x04: (B + 0x5B52, 2), 0x05: (B + 0x5B5E, 2)}


def flag(d, i):
    return d[FLAGS + (i >> 4) * 2 + ((i & 15) >> 3)] >> (i & 7) & 1


def set_flag(d, i):
    d[FLAGS + (i >> 4) * 2 + ((i & 15) >> 3)] |= 1 << (i & 7)


def cleared(d, q):
    i = QIDX[q]
    return d[QUEST_CLEAR + i // 8] >> (i % 8) & 1


def set_cleared(d, q):
    i = QIDX[q]
    d[QUEST_CLEAR + i // 8] |= 1 << (i % 8)


def _u(d, o, n):
    return int.from_bytes(d[o:o + n], 'little')


def kayamba_join(d):
    """Flag 0x28: Kayamba takes the best of Cha-Cha's experience, the u16 after it and each mask's experience."""
    for off, n in [(0xC, 4), (0x10, 2)] + [(0x12 + 2 * k, 2) for k in range(23)]:
        if _u(d, CHACHA + off, n) > _u(d, KAYAMBA + off, n):
            d[KAYAMBA + off:KAYAMBA + off + n] = d[CHACHA + off:CHACHA + off + n]
            if off >= 0x12:
                k = (off - 0x12) // 2
                d[KAYAMBA + 0xEA + 4 * k] = sum(1 for t in MASK_LEVELS if _u(d, KAYAMBA + off, 2) >= t)


def unlock(d, fl):
    """The game's unlock: sets the flag and applies its side effect."""
    set_flag(d, fl)
    if fl in SIDE:
        off, v = SIDE[fl]
        d[off] = max(d[off], v)


def companion_exp_flag(d):
    """Flag 0x37E = the Felyne in Port Tanzia (Npc084) has a present from "one of your friends": one every 20000 points
    of Cha-Cha's + Kayamba's experience (block 0x5E22 counts the presents taken). The game recomputes it at the end of
    both chains (0x60d1c8, 3G 0x604390) and clears 0x37F, "present taken" in that talk."""
    for i in (0x37E, 0x37F):
        d[FLAGS + (i >> 4) * 2 + ((i & 15) >> 3)] &= ~(1 << (i & 7)) & 0xFF
    exp = _u(d, CHACHA + 0xC, 4) + _u(d, KAYAMBA + 0xC, 4) - 20000 * d[B + 0x5E22]
    if (exp & 0xFFFFFFFF) >= 20000:
        set_flag(d, 0x37E)


def hr_points_present_flag(d):
    """Flag 0x37A = the same Felyne has a present for your HR points: one every 20000 points (u16 block 0x5E20 counts
    the presents taken). Recomputed at the end of the chains (0x60f430 -> 0x6089fc(0); 3G the same): clears
    0x37A-0x37D and sets 0x37A when (points - 1) / 20000 is more than the presents taken. (0x6089fc(1), flag 0x37C, reads
    no save data the converter writes and stays off.)"""
    for i in range(0x37A, 0x37E):
        d[FLAGS + (i >> 4) * 2 + ((i & 15) >> 3)] &= ~(1 << (i & 7)) & 0xFF
    pts = _u(d, B + 0x5A1C, 4)
    if _u(d, B + 0x5E20, 2) < (pts - 1) // 20000 if pts else False:
        set_flag(d, 0x37A)


def _fill(d, cases, rules, prefix, target):
    filled = []
    for c in sorted(cases):
        if c > target:
            break
        qs = cases[c]
        mask = sum(1 << i for i, q in enumerate(qs) if cleared(d, q))
        if mask in rules['%s%d' % (prefix, c)]:
            continue                              # the game advances by itself
        for q in qs:
            if not cleared(d, q):
                set_cleared(d, q)
                filled.append(q)
    return filled


def run(data, real_cleared, port=True, intro=(), unlocks=(), log=None):
    """Returns (new file bytes, quests filled in, number of story steps forced)."""
    d = bytearray(data)
    before = {i for i in range(0xE8 * 8) if flag(d, i)}
    target = max([c for c, qs in CASE_Q.items() if any(q in real_cleared for q in qs)], default=0)
    has_port = port and any(q >= 10000 for q in real_cleared)
    ptarget = max([c for c, qs in PCASE.items() if any(q in real_cleared for q in qs)], default=0)
    row = D['table']['%d,%s' % (target, ptarget if has_port else 'none')]
    for fl in row['flags']:
        set_flag(d, fl)
    for off, v in row['set'].items():
        off = int(off)
        if not KAYAMBA <= off < KAYAMBA + 0x148:
            d[off] = v
    for fl in list(intro) + list(unlocks):
        unlock(d, fl)
    if 0x28 not in before and flag(d, 0x28):
        kayamba_join(d)
    companion_exp_flag(d)
    hr_points_present_flag(d)
    filled = _fill(d, CASE_Q, D['rules'], 'v', target)
    if has_port:
        filled += _fill(d, PCASE, D['rules'], 'p', ptarget)
    return bytes(d), filled, list(range(row['forced']))
