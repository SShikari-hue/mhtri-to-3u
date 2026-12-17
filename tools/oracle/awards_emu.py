"""Guild card awards: a Tri award is carried over only when 3U has the same award AND the game's own 3U award
check (func_00898d7c, run in the ARM emulator on the converted file) confirms the 3U requirement is met.

3U layout (code.bin USA):
- the slot's own guild card = file 0x7A04 (0xE00 bytes), loaded at card buffer 0xcc0298 + (0x62 + slot) * 0xE00;
  earned awards = 2 x u32 bit set at card +0x7AC (file 0x81B0), card log entries (stride 0xA0) from card +0x168;
- block +0x7574 (file 0x7578) = 2 x u32 "award already announced" bits, set together with the earned bit.
The check for award i returns 1 and, through func_0099c350, sets both bit sets and writes the "Earned the award"
log entry exactly as the game does after a quest.
"""
import contextlib
import io
import json
import os

from .emu import Emu
from .region import A as AD, BLK

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tri2u3')
A = json.load(open(os.path.join(HERE, 'data', 'awards.json'), encoding='utf-8'))
CARDBUF = AD(0xcc0298)
OWN = CARDBUF + 0x62 * 0xE00
CARD, CARD_LEN = 0x7A04, 0xE00
CHECK = AD(0x898d7c)
# awards the 3U check routine never grants itself (farm, argosy, fleet, Cha-Cha, combos...: other game code does)
NOT_BY_CHECK = {2, 12, 24, 25, 26, 27, 28, 32, 33, 34, 35, 36, 37, 38, 40}
STUBS = {AD(0x590c80): 0, AD(0x5dfcb4): 0, AD(0x41561c): 0,
         AD(0x5ab7bc): 0, AD(0x5ab8e0): 2026, AD(0x5ab920): 12, AD(0x5ab8a8): 6}
TITLES = BLK(0x7478)                 # title-word bits (block offset)   # RTC for the card log date


def tri_awards(tri_slot):
    raw = tri_slot['raw']
    lo, hi = int.from_bytes(raw[0x40F8:0x40FA], 'big'), int.from_bytes(raw[0x40FA:0x40FC], 'big')
    bits = lo | hi << 12
    return [i for i in range(24) if bits >> i & 1]


def u3_name(i):
    return A['u3_eng']['name'][i]


def run(data, wanted, date=None):
    """data = whole 3U file; wanted = 3U award ids to try. Returns (new data, granted, failed{id: reason})."""
    stubs = dict(STUBS)
    if date is None:
        import datetime
        t = datetime.date.today()
        date = (t.year, t.month, t.day)
    if date:
        stubs.update({AD(0x5ab8e0): date[0], AD(0x5ab920): date[1], AD(0x5ab8a8): date[2]})
    f = bytearray(data)
    E = Emu(stubs)
    obj = E.alloc(0x8600)
    blk = obj + 0x18
    E.w32(AD(0xc43360), obj); E.w32(obj + 0x14, blk); E.u.mem_write(obj + 0x10, b'\1')
    E.u.mem_write(blk, bytes(f[4:4 + 0x7A00]))
    E.u.mem_write(obj + 0x7A18, bytes(f[CARD:CARD + CARD_LEN]))
    E.u.mem_write(OWN, bytes(f[CARD:CARD + CARD_LEN]))
    for g in (0xc3b978, 0xc406a0, 0xc40728, 0xc406c0, 0xc1bd40, 0xc179d0, 0xc179a8, 0xc40738):
        g = AD(g)
        if E.r32(g) == 0:
            E.w32(g, E.fake_obj({}))
    me = E.fake_obj({})
    # the game's own "update my guild card" routine (0x99ac20): copies name, HR, worn gear, looks and play time into
    # the card and unlocks the title words the 3U rules give for this hunter. Equipment data tables are loaded from
    # romfs at run time, so their lookup (0x893f38) returns an empty record here (on a real 3U hunter file the
    # routine reproduces its card byte for byte apart from the play-time stamp).
    E.stubs[AD(0x893f38)] = E.alloc(0x400)
    E.w32(E.r32(AD(0xc40738)) + 0x94, E.alloc(0x1000))
    E.w32(E.r32(AD(0xc3b978)) + 0xd4, int.from_bytes(f[0x28:0x2C], 'little'))
    titles_before = bin(int.from_bytes(f[4 + TITLES:4 + TITLES + 0x48], 'little')).count('1')
    card_ok = True
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            E.call(AD(0x99ac20), obj)
    except Exception:
        card_ok = False
    titles = bin(int.from_bytes(bytes(E.u.mem_read(obj + 0x18 + TITLES, 0x48)), 'little')).count('1') - titles_before
    granted, failed = [], {}
    for i in wanted:
        if i in NOT_BY_CHECK:
            failed[i] = 'nocheck'
            continue
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                r = E.call(CHECK, me, i)
        except Exception:
            failed[i] = 'error'
            continue
        if r:
            granted.append(i)
        else:
            failed[i] = 'requirement'
    f[4:4 + 0x7A00] = bytes(E.u.mem_read(blk, 0x7A00))
    f[CARD:CARD + CARD_LEN] = bytes(E.u.mem_read(OWN, CARD_LEN))
    return bytes(f), granted, failed, (card_ok, titles)


def earned(data):
    b = int.from_bytes(data[0x81B0:0x81B8], 'little')
    return [i for i in range(44) if b >> i & 1]


def why_not(d, award):
    """Report text only (no game code needed): the same explanation as the built-in engine."""
    from tri2u3.awards import why_not as text
    return text(d, award)
