"""DEV ONLY: compares the full texts (objectives, client, description) of the Tri quests that have no 3U match with
every 3U quest, to find quests 3U only renamed. Prints the best candidates; a quest is mapped by hand (build_maps.py
QUEST_OVERRIDE) only when objectives, client and description are all identical.
Needs MHTRI_DATA (Tri DATA partition) and rom3u/arcx/quest/us (3U quest files, QTDS).
"""
import difflib, glob, json, os, re, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRI = os.path.join(os.environ.get('MHTRI_DATA', ''), 'files', '05')


def tri_blocks(path):
    d = open(path, 'rb').read()
    n = struct.unpack_from('>I', d, 4)[0]
    out = []
    for i in range(n):
        o, s = struct.unpack_from('>II', d, 8 + 8 * i)
        out.append([x.decode('latin1') for x in d[o:o + s].split(b'\0') if len(x) > 1])
    return out


def u3_texts(path):
    """English strings of a 3U quest file (QTDS): every text is a u32 length + UTF-8 string, in groups of the 5
    languages (eng, fre, ger, ita, spa), with binary fields between the groups."""
    d = open(path, 'rb').read()
    assert d[:4] == b'QTDS'
    o, strs = 8, []
    while o + 4 <= len(d):
        ln = struct.unpack_from('<I', d, o)[0]
        if 2 <= ln <= 0x600 and o + 4 + ln <= len(d):
            try:
                t = d[o + 4:o + 4 + ln].decode('utf-8')
                if all(c.isprintable() or c in '\r\n' for c in t):
                    strs.append(t); o += 4 + ln; continue
            except UnicodeDecodeError:
                pass
        o += 1
    return strs[0::5]


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()


if __name__ == '__main__':
    tq = json.load(open(os.path.join(ROOT, 'tools/data/tri_quests.json')))
    maps = json.load(open(os.path.join(ROOT, 'tri2u3/data/maps.json')))
    files = {f: tri_blocks(os.path.join(TRI, f + '_eng.bin')) for f in {v['file'] for v in tq.values()}}
    u3 = {}
    for p in glob.glob(os.path.join(ROOT, 'rom3u/arcx/quest/us/q_*')):
        q = int(re.search(r'q_(\d+)', p).group(1))
        u3[q] = u3_texts(p)
    json.dump({'tri': {q: files[v['file']][v['idx']] for q, v in tq.items()}, 'u3': u3},
              open(sys.argv[1], 'w'), indent=0) if len(sys.argv) > 1 else None
    miss = [q for q in tq if q not in maps['quests']]
    for q in sorted(miss, key=int):
        t = files[tq[q]['file']][tq[q]['idx']]
        tset = {norm(x) for x in t[1:] if norm(x)}
        tdesc = norm(' '.join(t[1:]))
        res = []
        for k, s in u3.items():
            if len(s) < 4:
                continue
            same = len(tset & {norm(x) for x in s[1:]})
            r = difflib.SequenceMatcher(None, tdesc, norm(' '.join(s[1:]))).ratio()
            res.append((r, same, k))
        res.sort(reverse=True)
        r, same, k = res[0]
        flag = 'IDENTICAL' if norm(' '.join(t[1:])) == norm(' '.join(u3[k][1:])) else ('LIKELY' if r > 0.8 else '')
        print(f'{q:>6} {t[0][:32]:32} -> {k:>6} {u3[k][0][:32]:32} ratio {r:.2f} shared {same} {flag}')
