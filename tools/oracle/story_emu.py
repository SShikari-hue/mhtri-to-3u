"""Story chain = game updateKey (0x60c4c4 USA) run in Unicorn; when it stalls on a 3U-only key quest (or a dialogue
step) before the furthest point justified by the hunter's real progress, the missing step is filled in."""
import sys, struct
from . import emu as _emu
from .emu import Emu
from .region import A, BLK
SB, QB = BLK(0x5E46), BLK(0x6E74)   # story flag bits, quest-clear bits (block offsets)
code = _emu.code_bytes()
def cd(a, n):
    o = a - 0x100000
    return code[o:o + n]
def flag_list(p):
    out = []
    o = 0
    while True:
        v = struct.unpack('<H', cd(p + o, 2))[0]
        if v == 0xFFFF: return out
        out.append(v); o += 2
PHASE = []          # village phases 0..0x30: list of required flags
for k in range(0x31):
    p = struct.unpack('<I', cd(A(0xbffdb8) + 4 * k, 4))[0]
    PHASE.append(flag_list(p) if p else [])
QT = []
while True:
    v = struct.unpack('<H', cd(A(0xc43370) + 2 * len(QT), 2))[0]
    if v == 0xFFFF: break
    QT.append(v)
QIDX = {q: i for i, q in reversed(list(enumerate(QT)))}
# updateKey case (= phase - 5) -> key quests (decoded from A(0x60c4c4))
CASE_Q = {1: [1101], 2: [1102, 1103], 3: [2201], 4: [1205], 5: [1204], 6: [2301], 7: [1302], 8: [1304], 9: [1306],
          10: [2401], 11: [1402, 1403, 1404, 1405, 1406], 12: [2402], 13: [1407], 14: [2501], 15: [1502, 1503],
          16: [2503], 17: [1506, 1507], 19: [1508, 1509], 21: [1512], 22: [2502], 23: [2601], 26: [1605, 1607, 1611],
          28: [2701], 29: [1702, 1704, 1711], 30: [2801], 31: [1803, 1805, 1807], 32: [2901], 33: [1901, 1902],
          35: [1903, 1904, 1907, 1908], 36: [1903, 1904, 1907, 1908], 37: [1903, 1904, 1907, 1908], 38: [2902], 40: [2904]}
def bits(b): return {i for i in range(0x74 * 8) if b[SB + (i >> 4) * 2 + ((i & 15) >> 3)] >> (i & 7) & 1}
def phase(bs):
    for k in range(0x30, -1, -1):
        if PHASE[k] and all(f in bs for f in PHASE[k]): return k
    return 0
def qclr(b, q):
    i = QIDX[q]; return b[QB + i // 8] >> (i % 8) & 1
PORT_PHASE = {}
for k in range(0x31, 0x48):
    p = struct.unpack('<I', cd(A(0xbffe7c) + 4 * (k - 0x31), 4))[0]
    PORT_PHASE[k] = flag_list(p) if p else []
from tri2u3.keys import PCASE
def pphase(bs):
    for k in range(0x47, 0x31, -1):
        if PORT_PHASE[k] and all(f in bs for f in PORT_PHASE[k]): return k
    return 0x31
def run(data, real_cleared, log=None, port=True, intro=(), unlocks=()):
    log = log or (lambda *a: None)
    f = bytearray(data)
    E = Emu({A(0x590c80): 0, A(0x5dfcb4): 0, A(0x41561c): 0})
    obj = E.alloc(0x8600); blk = obj + 0x18
    E.w32(A(0xc43360), obj); E.w32(obj + 0x14, blk); E.u.mem_write(obj + 0x10, b'\1')
    E.u.mem_write(blk, bytes(f[4:4 + 0x7A00]))
    for g in (0xc3b978, 0xc406a0, 0xc40728, 0xc406c0, 0xc1bd40, 0xc179d0, 0xc179a8, 0xc40738):
        g = A(g)
        if E.r32(g) == 0: E.w32(g, E.fake_obj({}))
    me = E.fake_obj({})
    B = lambda: bytes(E.u.mem_read(blk, 0x7A00))
    # intro + extra unlocks through the game's own unlock helper (side effects: e.g. 0x17 opens two farm areas)
    for fl in list(intro) + list(unlocks):
        b = B(); o = SB + (fl >> 4) * 2 + ((fl & 15) >> 3)
        E.u.mem_write(blk + o, bytes([b[o] & ~(1 << (fl & 7)) & 0xFF]))
        E.call(A(0x5f2cb0), me, fl)
    # furthest case justified by real clears
    target = max([c for c, qs in CASE_Q.items() if any(q in real_cleared for q in qs)], default=0)
    filled, forced = [], []
    for it in range(200):
        b0 = B(); ph = phase(bits(b0)); case = ph - 5
        E.call(A(0x60c4c4), me)
        b1 = B()
        if bits(b1) != bits(b0) or b1 != b0 and phase(bits(b1)) != ph:
            continue
        if case > target: break
        qs = CASE_Q.get(case)
        if qs:
            miss = [q for q in qs if not qclr(b1, q)]
            if not miss:
                qs = None               # quests done but stalled: an event flag is missing -> force below
            for q in miss:
                i = QIDX[q]; E.u.mem_write(blk + QB + i // 8, bytes([b1[QB + i // 8] | 1 << (i % 8)]))
                b1 = B()
            if qs: filled += miss
        if not qs:                            # dialogue step: raise the next phase flag through the game's own unlock
            nxt = PHASE[ph + 1] if ph + 1 < len(PHASE) else []
            if not nxt: break
            bs = bits(b1)
            for fl in nxt:
                if fl not in bs:
                    E.call(A(0x5f2cb0), me, fl)
            forced.append(ph + 1)
    # ---- port (Tanzia): updater A(0x606f3c), phases 0x31..0x47, entry flag 0x60 = first arrival
    ptarget = max([c for c, qs in PCASE.items() if any(q in real_cleared for q in qs)], default=0)
    pfilled, pforced = [], []
    if port and any(q >= 10000 for q in real_cleared):
        for it in range(200):
            b0 = B(); ph = pphase(bits(b0))
            if ph == 0x31:
                E.call(A(0x5f2cb0), me, 0x60); pforced.append(0x32); continue
            E.call(A(0x606f3c), me)
            b1 = B()
            if bits(b1) != bits(b0):
                continue
            if ph > ptarget: break
            qs = PCASE.get(ph)
            miss = [q for q in (qs or []) if not qclr(b1, q)]
            if miss:
                for q in miss:
                    i = QIDX[q]; bb = B(); E.u.mem_write(blk + QB + i // 8, bytes([bb[QB + i // 8] | 1 << (i % 8)]))
                pfilled += miss
            else:
                nxt = PORT_PHASE.get(ph + 1) or []
                if not nxt: break
                bs = bits(b1)
                for fl in nxt:
                    if fl not in bs: E.call(A(0x5f2cb0), me, fl)
                pforced.append(ph + 1)
    filled += pfilled; forced += pforced
    f[4:4 + 0x7A00] = B()
    log('port phase %x (target %x), filled %s, forced %s' % (pphase(bits(B())), ptarget, pfilled, pforced))
    log('phase %d (target case %d), filled %s, forced %s' % (phase(bits(B())), target, filled, forced))
    return bytes(f), filled, forced
