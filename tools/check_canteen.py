"""DEV ONLY: checks the canteen levels of a converted hunter file with the game's own code (Unicorn).

1. clears the ingredient flags that CANTEEN_TALK sets, runs the game's setter (USA 0x6013DC, 3G 0x5f869c), which
   turns talk / quest flags into ingredient flags: the file must come back byte-identical;
2. prints the ingredient levels the game reads (USA 0x606698, 3G 0x5fd870; category 0-5).
Run:  python3 tools/check_canteen.py <3U user file>             (MH3_REGION=jp for a 3G file)
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.oracle.emu import Emu
from tools.oracle.region import REGION, A, BLK
from tri2u3.convert import CANTEEN_TALK

SETTER, LEVEL = (0x5f869c, 0x5fd870) if REGION == 'jp' else (0x6013dc, 0x606698)
CATS = ('meat', 'fish', 'grain', 'vegetables', 'dairy', 'drinks')

f = open(sys.argv[1], 'rb').read()
E = Emu({})
obj = E.alloc(0x8600); blk = obj + 0x18
E.w32(A(0xc43360), obj); E.w32(obj + 0x14, blk); E.u.mem_write(obj + 0x10, b'\1')
E.u.mem_write(blk, f[4:4 + 0x7A00])
for g in (0xc3b978, 0xc406a0, 0xc40728, 0xc406c0, 0xc1bd40, 0xc179d0, 0xc179a8, 0xc40738):   # as story_emu.py
    if E.r32(A(g)) == 0:
        E.w32(A(g), E.fake_obj({}))
SB = BLK(0x5E46)


def flag_pos(i):
    return SB + (i >> 4) * 2 + ((i & 15) >> 3), 1 << (i & 7)


b = bytearray(f[4:4 + 0x7A00])
cleared = []
for _, talk, ing, _ in CANTEEN_TALK:
    o, m = flag_pos(ing)
    if b[o] & m:
        b[o] &= ~m; cleared.append(hex(ing))
E.u.mem_write(blk, bytes(b))
E.call(SETTER)
after = bytes(E.u.mem_read(blk, 0x7A00))
same = after == f[4:4 + 0x7A00]
print(f'{REGION}: ingredient flags cleared {cleared}; game setter rebuilds the file identically: {same}')
if not same:
    print('  differences at block offsets', [hex(i) for i in range(len(after)) if after[i] != f[4 + i]][:20])
print('  levels:', ', '.join(f'{c} {E.call(LEVEL, 0, k)}' for k, c in enumerate(CATS)))
sys.exit(0 if same else 1)
