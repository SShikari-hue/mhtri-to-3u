"""DEV ONLY (needs code.bin + unicorn): which quest clears each 3U award check requires (awards whose check is a
plain set of quest clears). Method: all quests cleared -> award granted; clearing one quest at a time shows which
ones are required. Output: tri2u3/data/award_tables.json"""
import contextlib, io, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('MH3U_CODE', os.path.join(ROOT, 'rom3u', 'code.bin'))
from tools.oracle.emu import Emu
from tri2u3.u3save import U3
from tools.oracle import story_emu as st

QUEST_AWARDS = [0, 1, 3, 4, 5, 6, 11, 13]
E = Emu({0x590c80: 0, 0x5dfcb4: 0, 0x41561c: 0, 0x5ab7bc: 0, 0x5ab8e0: 2026, 0x5ab920: 1, 0x5ab8a8: 1})
obj = E.alloc(0x8600); blk = obj + 0x18
E.w32(0xc43360, obj); E.w32(obj + 0x14, blk); E.u.mem_write(obj + 0x10, b'\1')
for g in (0xc3b978, 0xc406a0, 0xc40728, 0xc406c0, 0xc1bd40, 0xc179d0, 0xc179a8, 0xc40738):
    if E.r32(g) == 0: E.w32(g, E.fake_obj({}))
me = E.fake_obj({})
OWN = 0xcc0298 + 0x62 * 0xE00
tpl = bytes(U3().d)
nq = len(st.QT)
def check(award, clear_bits):
    b = bytearray(tpl[4:4 + 0x7A00])
    for i in clear_bits:
        b[0x6E74 + i // 8] |= 1 << (i % 8)
    E.u.mem_write(blk, bytes(b)); E.u.mem_write(OWN, bytes(0xE00))
    with contextlib.redirect_stdout(io.StringIO()):
        return E.call(0x898d7c, me, award)
allq = [i for i in range(nq) if st.QT[i] != 0]
out = {}
for a in QUEST_AWARDS:
    assert check(a, allq) == 1, a
    req = [i for i in allq if check(a, [j for j in allq if j != i]) == 0]
    assert check(a, req) == 1
    out[str(a)] = sorted({st.QT[i] for i in req})
    print(a, len(out[str(a)]), out[str(a)][:8])
json.dump(out, open(os.path.join(ROOT, 'tri2u3', 'data', 'award_tables.json'), 'w'))

# items counted by the furnishing (36) and commodity (33) awards: pointers at 0xc06d40, u16 ids ending with 0xFFFF
# (3G has the same two lists)
CODE = open(os.environ.get('MH3U_CODE') or os.path.join(ROOT, 'rom3u', 'code.bin'), 'rb').read()


def id_list(a):
    ids, o = [], a - 0x100000
    while (v := int.from_bytes(CODE[o:o + 2], 'little')) != 0xFFFF:
        ids.append(v)
        o += 2
    return ids


json.dump({'furnishings': id_list(0xc06d00), 'commodities': id_list(0xc06cd0)},
          open(os.path.join(ROOT, 'tri2u3', 'data', 'award_items.json'), 'w'))
