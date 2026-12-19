"""DEV ONLY: the pure-Python converter must write exactly the same file as the emulated game code (the version
verified in the real game). Runs both on the given Tri save and on many variants of it (random subsets of the
cleared quests, both modes) and compares the outputs byte for byte."""
import os, random, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tri2u3.convert import convert
from tri2u3 import trisave
from tools.oracle import story_emu, awards_emu
from tri2u3.charms import random_channels
CH = random_channels()          # one charm table for both runs of a comparison

src = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
raw = bytearray(open(src, 'rb').read())
SL = trisave.SLOT_BASE
FL = SL + 0x512C                       # Tri event (quest clear) flags, 16 x u32 BE

def variant(seed):
    d = bytearray(raw)
    if seed:
        rnd = random.Random(seed)
        if seed % 2:                     # fewer quests than the given save
            keep = rnd.random()
            for i in range(0x40):
                d[FL + i] &= sum(1 << b for b in range(8) if rnd.random() < keep)
        else:                            # more quests (up to the whole Tri list), random awards, hunts and sizes
            add = rnd.random()
            for i in range(len(trisave.EVENT_IDS)):
                if rnd.random() < add:
                    w = i // 32
                    d[FL + 4 * w + 3 - (i % 32) // 8] |= 1 << (i % 8)
            aw = rnd.getrandbits(24)
            d[SL + 0x40F8:SL + 0x40FC] = (aw & 0xFFF).to_bytes(2, 'big') + (aw >> 12).to_bytes(2, 'big')
            for m in range(36):
                if rnd.random() < 0.5:
                    d[SL + 0x39C0 + 2 * m:SL + 0x39C2 + 2 * m] = rnd.randrange(0, 60).to_bytes(2, 'big')
                if rnd.random() < 0.5:
                    lo = rnd.randrange(80, 125); hi = rnd.randrange(lo, 130)
                    d[SL + 0x3BC0 + 4 * m:SL + 0x3BC4 + 4 * m] = lo.to_bytes(2, 'big') + hi.to_bytes(2, 'big')
        d[4:8] = (sum(d[8:]) & 0xFFFFFFFF).to_bytes(4, 'big')
    return d

bad = 0
tmp = tempfile.mkdtemp()
for seed in range(n):
    p = os.path.join(tmp, 'data00_%d' % seed)
    open(p, 'wb').write(variant(seed))
    for mode in ('auto', 'manual'):
        a = bytes(convert(p, port=mode, channels=CH)[0].d)
        b = bytes(convert(p, port=mode, channels=CH, engines=(story_emu, awards_emu))[0].d)
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        ok = 'OK' if not diff else 'DIFF %d %s' % (len(diff), [hex(x) for x in diff[:12]])
        if diff:
            bad += 1
        print(seed, mode, ok, flush=True)
print('mismatches:', bad)
