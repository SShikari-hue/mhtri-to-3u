"""DEV ONLY (run with MH3_REGION=jp): story and award engines that run Monster Hunter 3G's own code.

They take the converter's 3U-layout file, lay it out as a 3G file (tri2u3.region3g), run the 3G routines in the
emulator and bring the result back to the 3U layout. Any byte the 3G code writes outside the fields region3g knows
is recorded in UNMAPPED (the test fails on it)."""
import os
import sys

from .region import REGION
from . import story_emu, awards_emu

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tri2u3 import region3g as R  # noqa: E402

assert REGION == 'jp', 'set MH3_REGION=jp'
UNMAPPED = []


def _mapped_3g():
    s = set()
    for a, n, b in R.FIELDS:
        s.update(range(b, b + n))
    s.update(range(R.MON_3G, R.MON_3G + 8 * R.N_3G))
    s.update(range(R.SEEN_3G, R.SEEN_3G + R.SEEN_END_3G))
    return s


MAPPED = _mapped_3g()


def lay_3g(u3):
    g = R.template()
    for a, n, b in R.FIELDS:
        g[b:b + n] = u3[a:a + n]
    for part, size in ((0, 2), (2 * R.N_U3, 2), (4 * R.N_U3, 4)):
        for m in range(R.N_U3):
            src = R.MON_U3 + part + size * m
            dst = R.MON_3G + part * R.N_3G // R.N_U3 + size * m
            g[dst:dst + size] = u3[src:src + size]
    for k in range(1, len(R.SEEN_BASE)):
        cu, cg = R._seen_cap(R.SEEN_BASE, k), R._seen_cap(R.SEEN_BASE_3G, k)
        for i in range(min(cu, cg)):
            g[R.SEEN_3G + R.SEEN_BASE_3G[k] + i] = u3[R.SEEN_U3 + R.SEEN_BASE[k] + i]
    return bytes(g)


def _back(g_in, g_out, u3, what):
    bad = [i for i in range(len(g_out)) if g_out[i] != g_in[i] and i not in MAPPED]
    if bad:
        UNMAPPED.append((what, bad))
    return R.from_3g(g_out, u3)


class story:
    @staticmethod
    def run(data, real_cleared, log=None, port=True, intro=(), unlocks=()):
        g = lay_3g(data)
        out, filled, forced = story_emu.run(g, real_cleared, log=log, port=port, intro=intro, unlocks=unlocks)
        return _back(g, out, data, 'story'), filled, forced


class awards:
    A = awards_emu.A
    tri_awards = staticmethod(awards_emu.tri_awards)
    u3_name = staticmethod(awards_emu.u3_name)
    why_not = staticmethod(awards_emu.why_not)

    @staticmethod
    def run(data, wanted, date=None):
        g = lay_3g(data)
        out, granted, failed, extra = awards_emu.run(g, wanted, date=date)
        return _back(g, out, data, 'awards'), granted, failed, extra
