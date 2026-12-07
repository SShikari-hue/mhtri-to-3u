"""DEV ONLY (needs the game's code.bin + unicorn): records what the 3U story chain does, so the app can rebuild it
without the game. For every (village target case, port target case) it runs the emulated chain (tri2u3/story.py)
on two different bases and stores the resulting block changes. Output: tri2u3/data/story_tables.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('MH3U_CODE', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'rom3u', 'code.bin'))
from tools.oracle import story_emu as st
from tri2u3.keys import PCASE
from tri2u3.u3save import U3
from tri2u3.convert import INTRO_FLAGS

QC0, QC1 = 0x6E74 + 4, 0x6E74 + 4 + 0x40          # quest-clear bitset (file offsets): handled by the converter
FL0, FL1 = 0x5E46 + 4, 0x5E46 + 4 + 0xE8           # story flag bitfield (file offsets, 0xE8 bytes): OR semantics
NFLAGS = 0xE8 * 8

def allbits(d):
    return {i for i in range(NFLAGS) if d[FL0 + (i >> 4) * 2 + ((i & 15) >> 3)] >> (i & 7) & 1}

def run(base, tv, tp):
    real = set()
    if tv:
        real.add(st.CASE_Q[tv][0])
    if tp is not None:
        real.add(PCASE[tp][0] if tp else 11101)       # 11101 = a non-key port quest: port present, no key target
    out, filled, forced = st.run(base, real, log=lambda *a: None, port=tp is not None, intro=INTRO_FLAGS)
    return out, filled, forced

def delta(base, out):
    return {o: out[o] for o in range(len(out)) if out[o] != base[o] and not QC0 <= o < QC1}

def case_rules():
    """For each chain case with key quests: which subsets of its quests let the game advance by itself.
    Returns {'v<case>': [mask, ...], 'p<case>': [...]} (mask bit i = i-th quest of the case cleared)."""
    from itertools import combinations
    A = bytes(U3().d)
    rules = {}
    for kind, table in (('v', st.CASE_Q), ('p', PCASE)):
        for c, qs in sorted(table.items()):
            ok = []
            # state just before case c: chain advanced (and filled) up to the previous case
            prev = max([k for k in table if k < c], default=0)
            for m in range(1 << len(qs)):
                base = bytearray(A)
                for i, q in enumerate(qs):
                    if m >> i & 1:
                        j = st.QIDX[q]; base[4 + 0x6E74 + j // 8] |= 1 << (j % 8)
                if kind == 'v':
                    out, filled, forced = st.run(bytes(base), set(st.CASE_Q[prev][:1]) if prev else set(),
                                                 log=lambda *a: None, port=False, intro=INTRO_FLAGS)
                    adv = st.phase(st.bits(out[4:])) - 5 > c
                else:
                    real = {PCASE[prev][0]} if prev else {11101}
                    out, filled, forced = st.run(bytes(base), real, log=lambda *a: None, port=True, intro=INTRO_FLAGS)
                    adv = st.pphase(st.bits(out[4:])) > c
                if adv:
                    ok.append(m)
            rules['%s%d' % (kind, c)] = ok
            print(kind, c, len(qs), 'advance masks', ok)
    return rules


if __name__ == '__main__':
    A = bytes(U3().d)
    B = bytearray(open(sys.argv[1], 'rb').read())   # a converted file built with story=False (other base)
    B[QC0:QC1] = bytes(QC1 - QC0)                    # no quest clears: the chain must only see the synthetic set
    B = bytes(B)
    tvs = [0] + sorted(st.CASE_Q)
    tps = [None, 0] + sorted(PCASE)
    table, statedep = {}, set()
    for tv in tvs:
        for tp in tps:
            oa, fa, ka = run(A, tv, tp)
            ob, fb, kb = run(B, tv, tp)
            da, db = delta(A, oa), delta(B, ob)
            for o in set(da) | set(db):
                va, vb = da.get(o), db.get(o)
                if FL0 <= o < FL1:
                    # flag bytes: the chain only ORs bits in
                    if (va or 0) | A[o] != va and va is not None: statedep.add(o)
                    continue
                if va != vb: statedep.add(o)
            key = '%d,%s' % (tv, 'none' if tp is None else tp)
            flags = sorted(allbits(oa) - allbits(A))
            other = {str(o): v for o, v in da.items() if not FL0 <= o < FL1}
            table[key] = dict(flags=flags, set=other, forced=len(ka))
    rules = case_rules()
    json.dump(dict(table=table, statedep=sorted(statedep), rules=rules, case_q={str(k): v for k, v in st.CASE_Q.items()},
                   pcase={str(k): v for k, v in PCASE.items()}, phase=st.PHASE,
                   port_phase={str(k): v for k, v in st.PORT_PHASE.items()}, quest_bits=st.QT), open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tri2u3', 'data', 'story_tables.json'), 'w'))
    print('combos', len(table), 'state-dependent offsets', [hex(o) for o in sorted(statedep)])
