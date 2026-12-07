"""The hunter's own guild card (file 0x7A04, 0xE00 bytes), rebuilt the way MH3U's card refresh does it
(code.bin USA 0x99ac20), without the game: plain copies of save fields, the hunting records of the card's monster
rows, the crown marks and the title words unlocked by HR / story flags.

Flags that live in the 3DS system file (DLC, StreetPass...) are not known here and stay off; the game refreshes the
card by itself whenever it needs to.
"""
import json
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, 'data', 'card_tables.json')))
B = 4                    # file offset of the save block
CARD = 0x7A04            # file offset of the card
TITLES = B + 0x7478      # title-word bitset (18 x u32)
PLAYTIME_MAX = 0x22550FF


def _u16(d, o):
    return struct.unpack_from('<H', d, o)[0]


def _crown_class(monster, value):
    """func 0x99d208: 0x63 = no crown table, else 1/2/3 by the monster's thresholds, 0 otherwise."""
    if monster >= len(T['crowns']):
        return 0
    t0, t1, t2 = T['crowns'][monster]
    if not (t0 | t1 | t2):
        return 0x63
    if value == 0:
        return 0
    if t1 and t1 <= value:          # gold (largest)
        return 1
    if t0 and t0 <= value:          # silver
        return 2
    if t2 and value <= t2:          # mini
        return 3
    return 0


def story_flag(d, i):
    return d[B + 0x5E46 + (i >> 4) * 2 + ((i & 15) >> 3)] >> (i & 7) & 1


def refresh(d, playtime=None):
    """Refreshes the card inside the whole 3U file `d` (bytearray) in place; returns the number of title words
    newly unlocked."""
    blk = B
    c = CARD
    pt = struct.unpack_from('<I', d, blk + 0x24)[0] if playtime is None else playtime
    struct.pack_into('<I', d, c + 0x168, min(pt, PLAYTIME_MAX))
    d[c + 0xA:c + 0xA + 0x19] = d[blk + 3:blk + 3 + 0x19]                   # name
    struct.pack_into('<H', d, c + 8, _u16(d, blk + 0x5A20))                 # HR
    d[c + 0xF9] = d[blk + 0]                                                # sex
    d[c + 0x30:c + 0xA0] = d[blk + 0x28:blk + 0x98]                         # worn gear, 7 x 16 bytes
    d[c + 0x100] = d[blk + 0xA6]
    d[c + 0x102] = d[blk + 2]
    d[c + 0xFA] = d[blk + 1]
    d[c + 0xFD] = d[blk + 0x5A23]
    d[c + 0x101] = d[blk + 0x5766]
    d[c + 0xFB] = d[blk + 0xA7]
    d[c + 0xFE] = d[blk + 0x5748]
    d[c + 0xFF] = d[blk + 0x5749]
    d[c + 0xFC] = d[blk + 0x5A22]
    d[c + 0x104:c + 0x108] = d[blk + 0x5768:blk + 0x576C]
    d[c + 0x108:c + 0x10C] = d[blk + 0x1C:blk + 0x20]
    d[c + 0x11C:c + 0x120] = d[blk + 0x73E0:blk + 0x73E4]
    d[c + 0xDE0:c + 0xDE4] = d[blk + 0x73E8:blk + 0x73EC]
    d[c + 0xDE4:c + 0xDE8] = d[blk + 0x73EC:blk + 0x73F0]
    d[c + 0x116] = d[blk + 0x6F40]
    d[c + 0x117] = d[blk + 0x7088]

    # hunting records of the card's monster rows (kills, captures, smallest/largest size) + crown marks
    for row in range(50):
        m = T['card_monsters'][row]
        if not m:
            continue
        e = c + row * 10 + 0x7B4
        kills = _u16(d, blk + 0x576C + 2 * m)
        caps = _u16(d, blk + 0x5818 + 2 * m)
        small = _u16(d, blk + 0x58C4 + 4 * m)
        large = _u16(d, blk + 0x58C6 + 4 * m)
        if m == 7:                       # merged with monster 71 (same species, second variant)
            kills += _u16(d, blk + 0x57FA)
            caps += _u16(d, blk + 0x57FA + 0xAC)
            s2, l2 = _u16(d, blk + 0x59E0), _u16(d, blk + 0x59E2)
            if small == 0 or (s2 and small > s2):
                small = s2
            if large == 0 or (l2 and l2 > large):
                large = l2
        struct.pack_into('<HHHH', d, e, min(kills, 9999), min(caps, 9999), large, small)
        flags = d[e + 8] & ~0x18
        if _crown_class(m, small) == 3:
            flags |= 8
        r = _crown_class(m, large)
        flags &= ~6
        if r == 1:
            flags |= 4
        elif r == 2:
            flags |= 2
        d[e + 8] = flags

    # title words: rows (HR needed, story flag or 0xFFFF, first, end)
    hr = _u16(d, blk + 0x5A20)
    new = 0
    for need, flag, first, end in T['title_rows']:
        if d[TITLES + first // 8] >> (first % 8) & 1:
            continue
        if hr >= need or (flag != 0xFFFF and story_flag(d, flag)):
            for t in range(first, end):
                if not d[TITLES + t // 8] >> (t % 8) & 1:
                    d[TITLES + t // 8] |= 1 << (t % 8)
                    new += 1
    return new
