"""Builds tri2u3/data/u3_items.json: sell price and "Account Item" flag of every 3U / 3G item (ids < 1533).

Item table in code.bin: USA file 0xa92a78 (address 0xb92a78), 20 bytes per item: u8 type, u8 rarity, u8 flags,
u8 pouch max, u8 icon, u8 colour, u16 text, ..., u32 buy price at +0x0C, u32 sell price at +0x10 (same record as Tri's
Item_data; found by matching the Tri sell prices). Flag bit 0 = "Account Item": exactly the items whose description
ends with "(Account Item)", the ones that exist only to be sold. 3G has the same table (same flags and
prices; only the icons of 8 collaboration items differ).
The 18 items 3U appends after 1533 (coins, DLC tickets) are not in this table and are not Account Items.

Run from the repository root: python3 tools/gen_u3_items.py
"""
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from textfmt import read_gmd        # noqa: E402

N = 1533
U = open(os.path.join(ROOT, 'rom3u', 'code.bin'), 'rb').read()
G = open(os.path.join(ROOT, 'rom3g', 'code.bin'), 'rb').read()
base = 0xb92a78 - 0x100000
tab = U[base:base + 20 * N]
assert struct.unpack_from('<II', tab, 20 * 9 + 0xC) == (66, 7), 'Potion: unexpected item table'
g = G.find(tab[:20 * 64])
assert g >= 0 and all(G[g + 20 * i + 2] == tab[20 * i + 2] and G[g + 20 * i + 0xC:g + 20 * i + 0x14] ==
                      tab[20 * i + 0xC:20 * i + 0x14] for i in range(N)), '3G prices / flags differ'
desc = read_gmd(os.path.join(ROOT, 'rom3u', 'arcx', 'GUI', 'font', 'ItemDetail_eng.242bb29a'))
names = read_gmd(os.path.join(ROOT, 'rom3u', 'arcx', 'GUI', 'font', 'Item00_eng.242bb29a'))
sell = [struct.unpack_from('<I', tab, 20 * i + 0x10)[0] for i in range(N)]
account = [i for i in range(N) if tab[20 * i + 2] & 1 and 'DUMMY' not in names[i]]
assert account == [i for i in range(N) if '(Account Item)' in desc[i]], 'Account flag != description tag'
out = {'sell': sell, 'account': account}
with open(os.path.join(ROOT, 'tri2u3', 'data', 'u3_items.json'), 'w') as f:
    json.dump(out, f, separators=(',', ':'))
print(len(account), 'account items; 3G table at', hex(g + 0x100000))
