"""DEV ONLY: the 3G output of the pure-Python converter must equal what Monster Hunter 3G's own code produces.
Run:  MH3_REGION=jp python tools/compare_engines_3g.py <data00> [n]   (needs rom3g/code.bin + unicorn)
For the given Tri save and n variants (both port modes) it converts with the built-in engines and with the
3G-code engines (tools/oracle/engines_3g.py), turns both into 3G files and compares them byte for byte; it also
fails if the 3G code wrote outside the fields tri2u3.region3g carries."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('MH3_REGION', 'jp')
from tri2u3.convert import convert            # noqa: E402
from tri2u3.u3save import U3                   # noqa: E402
from tri2u3 import region3g                    # noqa: E402
from tools.oracle import engines_3g            # noqa: E402
from tri2u3.charms import random_channels      # noqa: E402
CH = random_channels()                         # one charm table for both runs of a comparison

src = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
code = open(os.path.join(ROOT, 'tools', 'compare_engines.py')).read()
ns = {'__file__': os.path.join(ROOT, 'tools', 'compare_engines.py')}
exec(code.split('bad = 0')[0].replace("src = sys.argv[1]", "src = %r" % src), ns)
variant = ns['variant']

base = bytes(U3().d)
bad = 0
tmp = tempfile.mkdtemp()
for seed in range(n):
    p = os.path.join(tmp, 'data00_%d' % seed)
    open(p, 'wb').write(variant(seed))
    for mode in ('auto', 'manual'):
        a, _ = region3g.to_3g(bytes(convert(p, port=mode, channels=CH)[0].d), base)
        n0 = len(engines_3g.UNMAPPED)
        b, _ = region3g.to_3g(bytes(convert(p, port=mode, channels=CH, engines=(engines_3g.story, engines_3g.awards))[0].d), base)
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        un = engines_3g.UNMAPPED[n0:]
        ok = 'OK' if not diff and not un else 'DIFF %d %s unmapped %s' % (
            len(diff), [hex(x) for x in diff[:12]], [(w, [hex(x) for x in l[:8]]) for w, l in un])
        if diff or un:
            bad += 1
        print(seed, mode, ok, flush=True)
print('mismatches:', bad)
