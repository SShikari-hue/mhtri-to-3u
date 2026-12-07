"""Guild card awards, without the game.

A Tri award is carried over only when 3U has the same award AND 3U's own requirement for it is met by the converted
hunter. The requirements are MH3U's award checks (code.bin USA 0x898d7c) written out:
  - most awards need a fixed set of quests cleared (data/award_tables.json, recorded from the game's check);
  - 16 Jhen Crystal / 20 Alatreon's Ring: that monster hunted (killed or captured) at least once;
  - 41 / 42 / 43: every monster's record size reaches the silver / gold / mini crown (data/card_tables.json).
Granting does what the game does: the earned bit in the card (file 0x81B0), the "already announced" bit in the save
(file 0x7578) and a dated "Award earned" entry at the top of the card's 10-entry log.
"""
import datetime
import json
import os
import struct

from . import card

HERE = os.path.dirname(os.path.abspath(__file__))
A = json.load(open(os.path.join(HERE, 'data', 'awards.json'), encoding='utf-8'))
QUESTS_NEEDED = {int(k): v for k, v in json.load(open(os.path.join(HERE, 'data', 'award_tables.json'))).items()}
B = 4
CARD = card.CARD
EARNED = CARD + 0x7AC               # 2 x u32
ANNOUNCED = B + 0x7574              # 2 x u32
LOG = CARD + 0x16C                  # 10 entries x 0xA0
KILLS, CAPTURES, SIZES = B + 0x576C, B + 0x5818, B + 0x58C4
# awards 3U grants elsewhere (farm, argosy, fleet, Cha-Cha, combinations...): not checkable here
NOT_BY_CHECK = {2, 12, 24, 25, 26, 27, 28, 32, 33, 34, 35, 36, 37, 38, 40}
HUNTED = {16: 25, 20: 24}           # award -> monster id (Jhen Mohran, Alatreon)
CROWN_MODE = {41: 2, 42: 1, 43: 3}  # award -> 2 silver or better, 1 gold, 3 mini (code 0x89b42c)


def tri_awards(tri_slot):
    raw = tri_slot['raw']
    lo, hi = int.from_bytes(raw[0x40F8:0x40FA], 'big'), int.from_bytes(raw[0x40FA:0x40FC], 'big')
    bits = lo | hi << 12
    return [i for i in range(24) if bits >> i & 1]


def u3_name(i):
    return A['u3_eng']['name'][i]


def earned(data):
    b = int.from_bytes(data[EARNED:EARNED + 8], 'little')
    return [i for i in range(44) if b >> i & 1]


def _bit(d, off, i):
    return d[off + i // 8] >> (i % 8) & 1


def _quest_cleared(d, q):
    from .story import QIDX, QUEST_CLEAR
    i = QIDX.get(q)
    return i is not None and d[QUEST_CLEAR + i // 8] >> (i % 8) & 1


def _crowns_ok(d, mode):
    """func 0x89b42c: every monster 0..85 has the crown (monster 71 counts through monster 7's record)."""
    seven_ok = False
    for m in range(0x56):
        small = struct.unpack_from('<H', d, SIZES + 4 * m)[0]
        large = struct.unpack_from('<H', d, SIZES + 4 * m + 2)[0]
        if mode == 3:
            r = card._crown_class(m, small)
            ok = r in (0x63, 3)
        else:
            r = card._crown_class(m, large)
            ok = r in (0x63, 1) or (mode == 2 and r == 2)
        if m == 7:                   # monster 7 never fails by itself: it can stand for monster 71
            seven_ok = ok
            continue
        if m == 0x47 and seven_ok:
            continue
        if not ok:
            return False
    return True


def requirement_met(d, award):
    """True / False, or None when 3U decides this award somewhere else (or it cannot be checked here)."""
    if award in NOT_BY_CHECK:
        return None
    if award in QUESTS_NEEDED:
        return all(_quest_cleared(d, q) for q in QUESTS_NEEDED[award])
    if award in HUNTED:
        m = HUNTED[award]
        return bool(struct.unpack_from('<H', d, KILLS + 2 * m)[0] or struct.unpack_from('<H', d, CAPTURES + 2 * m)[0])
    if award in CROWN_MODE:
        return _crowns_ok(d, CROWN_MODE[award])
    if award == 7:                   # A rank in every arena quest: arena records are not converted
        return False
    return None


def grant(d, award, date):
    """What the game's grant (0x99c350) does."""
    if not _bit(d, EARNED, award):
        rec = bytearray(0xA0)
        rec[0], rec[1] = date.day, date.month
        struct.pack_into('<HHH', rec, 2, date.year, 9, award)
        d[LOG + 0xA0:LOG + 0xA0 * 10] = d[LOG:LOG + 0xA0 * 9]
        d[LOG:LOG + 0xA0] = rec
        d[EARNED + award // 8] |= 1 << (award % 8)
    d[ANNOUNCED + award // 8] |= 1 << (award % 8)


def run(data, wanted, date=None):
    """data = whole 3U file; wanted = 3U award ids to try (in this order).
    Returns (new data, granted, failed {id: 'requirement' | 'nocheck'}, (card_ok, new title words))."""
    date = date or datetime.date.today()
    d = bytearray(data)
    titles = card.refresh(d)
    granted, failed = [], {}
    for a in wanted:
        if _bit(d, EARNED, a):
            failed[a] = 'requirement'
            continue
        ok = requirement_met(d, a)
        if ok is None:
            failed[a] = 'nocheck'
        elif ok:
            grant(d, a, date)
            granted.append(a)
        else:
            failed[a] = 'requirement'
    return bytes(d), granted, failed, (True, titles)
