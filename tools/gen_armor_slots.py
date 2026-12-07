"""DEV ONLY (needs the game's code.bin): jewel slots of every 3U armour piece.
The armour data object (createInstance 0x895a08, global 0xc40738) points +0x84 at the table 0xbc0038: one pointer per
kind 1-6 to 24-byte rows, row count per kind at 0xb02854 (accessor 0x893008, out of range -> row 0). The slot count
is row byte +0xD (func_00894d64, used by the smithy's socketing check 0x894378 / 0x8958ec).
Output: tri2u3/data/armor_slots.json = {kind: [slots of id 0, 1, ...]} for kinds 1-5."""
import json, os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
code = open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'rom3u', 'code.bin'), 'rb').read()


def rd(a, n):
    return code[a - 0x100000:a - 0x100000 + n]


ptrs = struct.unpack('<6I', rd(0xbc0038, 24))
counts = struct.unpack('<6i', rd(0xb02854, 24))
out = {}
for k in range(1, 6):
    rows = rd(ptrs[k - 1], 24 * counts[k - 1])
    out[str(k)] = [rows[24 * i + 0xD] for i in range(counts[k - 1])]
    assert all(s <= 3 for s in out[str(k)])
json.dump(out, open(os.path.join(ROOT, 'tri2u3', 'data', 'armor_slots.json'), 'w'), separators=(',', ':'))
print({k: len(v) for k, v in out.items()})
