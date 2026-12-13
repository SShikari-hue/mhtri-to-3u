"""DEV ONLY (needs the Tri files): Tri item sell prices -> tri2u3/data/tri_sell.json.

Tri items with no 3U item are sold at the Tri price when converting (zenny added to the 3U hunter).
Source: Tri PAL DATA partition (MHTRI_DATA): files/01/com_data.rso export Item_data, 747 records of 0x14 bytes
(menu_item.h ItemDataRecord): +0x03 max in the pouch, +0x0C s32 buy price, +0x10 u32 sell price (eft052_box_sell
sums +0x10). Checked: Potion 66z / 7z, Mega Potion 165z / 16z, Max Potion 2138z / 210z.
Run:  MHTRI_DATA=... python3 tools/gen_tri_prices.py
"""
import json, os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.gen_bowgun_tables import rso_exports, GAME

N_ITEMS = 747
d, exp = rso_exports(os.path.join(GAME, 'com_data.rso'))
base = exp['Item_data']
sell = [struct.unpack_from('>I', d, base + 0x14 * i + 0x10)[0] for i in range(N_ITEMS)]
buy = [struct.unpack_from('>i', d, base + 0x14 * i + 0x0C)[0] for i in range(N_ITEMS)]
assert (buy[13], sell[13], buy[14], sell[14]) == (66, 7, 165, 16), 'unexpected Item_data layout'
json.dump(sell, open(os.path.join(ROOT, 'tri2u3', 'data', 'tri_sell.json'), 'w'), separators=(',', ':'))
print(f'{N_ITEMS} sell prices written')
