"""Farm requests and Hunting Fleet voyages under way: Tri -> 3U.

Both games keep the same records (Tri big-endian, 3U little-endian; tables in data/farm_fleet.json, see
tools/gen_farm_fleet.py):
- farm: 4 area levels, 3 requests of 8 bytes (u16 item, u16 bonus item, u8 cycles left, u8 cycles paid, u16 seed),
  request slots. Tri slot 0x4654..0x4671 = 3U block 0x5E24..0x5E41. A request is paid when it is placed (resource
  points per cycle) and pays out one harvest per quest; cycles already done wait at the farm until collected.
- fleet: 3 boats of 12 bytes (u8 state, u8 sea grade, u8 level, u8 destination, s8 days, u8 bonus, u16 tackle item,
  u16 seed, u8 grade / bonus when it left). Tri slot 0x3F38 = 3U block 0x5B44; the 12 destinations are the same.
A request whose item 3U does not grow on that area cannot continue: the cycles already done are paid out the way Tri
would (`lb_ship_holds_fill`, the request's own seed) and the cycles left are refunded.
"""
import json
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, 'data', 'farm_fleet.json')))
TRI_FARM, TRI_FLEET = 0x4654, 0x3F38
U3_FARM, U3_FLEET = 0x5E24 + 4, 0x5B44 + 4          # file offsets (block + 4)
BONUS_10 = (0xF4, 0xE0, 0xE2, 0xC5)                 # Tri bonus items: chance +10, rolls +2
BONUS_20 = (0xEE, 0xF7, 0x1A5, 0xE1)                #                  chance +20, rolls +2


def lcg(v):
    """Tri rand_lcg_step."""
    return ((v or 1) * 0xB0) % 0xFF53


def tri_table(item, levels):
    """lb_ship_goods_table_get: the first unlocked area listing the item (0 when none)."""
    for i in range(4):
        if levels[i] and any(g[0] == item for g in T['goods'][i]):
            return i
    return 0


def tri_price(item, levels):
    """lb_ship_price_get: resource points per cycle."""
    for i in range(4):
        if levels[i]:
            for it, pr in T['goods'][i]:
                if it == item:
                    return pr
    return 0


def tri_harvest(item, bonus, cycles, seed, levels):
    """lb_ship_holds_fill for one request: {Tri item: count} for `cycles` cycles, and the seed after them."""
    out = {}
    add = lambda it, n: out.__setitem__(it, out.get(it, 0) + n)
    table = tri_table(item, levels)
    for _ in range(cycles):
        seed = lcg(seed)
        w, acc, rolls = T['weights'], 0, 4
        for k in range(4):
            acc += w[k]
            if seed % 100 < acc:
                rolls = k
                break
        rolls += 1 + (levels[table] - 1) * 2
        chance = T['kind_chance'][T['item_level'][item]]
        if bonus in BONUS_10:
            chance, rolls = chance + 10, rolls + 2
        elif bonus in BONUS_20:
            chance, rolls = chance + 20, rolls + 2
        got = missed = 0
        for _ in range(rolls):
            seed = lcg(seed)
            if chance > seed % 100:
                got += 1
            else:
                missed += 1
        extra = 0
        if bonus == 0xF5:
            seed = lcg(seed)
            if levels[table] == 3:
                if seed % 100 < 20:
                    seed = lcg(seed)
                    extra = 0x9D if seed % 100 < 20 else 0xE3
            elif seed % 100 < 20:
                extra = 0xE3
        if got:
            add(item, got)
        if missed:
            add(T['filler'][table], missed)
        if extra:
            add(extra, 1)
    return out, seed


def convert(raw, d, map_item, name):
    """Writes the farm requests and fleet boats of Tri slot `raw` into 3U file bytes `d`.
    Returns (items {Tri item: count} to put in the box, resource points to refund, report lines)."""
    items, refund, notes = {}, 0, []
    levels = list(raw[TRI_FARM:TRI_FARM + 4])
    for k in range(3):
        o = TRI_FARM + 4 + 8 * k
        item, bonus, left, paid, seed = struct.unpack_from('>HHBBH', raw, o)
        rec = struct.pack('<HHBBH', 0, 0, 0, 0, seed)
        if item:
            table = tri_table(item, levels)
            j = map_item(item)
            ok = j is not None and any(g[0] == j for g in T['u3']['goods'][table])
            b = map_item(bonus) if bonus else 0
            if bonus and (b is None or b not in T['u3']['bonus'][table]):
                b = 0
                items[bonus] = items.get(bonus, 0) + 1          # given back (it was used when ordering)
                notes.append(f'farm request {k + 1}: its bonus item {name(bonus)} is not used by the 3U farm and is '
                             'put back in the box')
            if ok:
                rec = struct.pack('<HHBBH', j, b, left, paid, seed)
                notes.append(f'farm request {k + 1}: {name(item)}, {left} of {paid} cycles left'
                             + (f', {paid - left} harvests waiting at the farm' if paid > left else '')
                             + ' (continues in 3U)')
            else:
                got, _ = tri_harvest(item, bonus, paid - left, seed, levels)
                for it, n in got.items():
                    items[it] = items.get(it, 0) + n
                pts = tri_price(item, levels) * left
                refund += pts
                notes.append(f'farm request {k + 1}: {name(item)} is not grown on the 3U farm; '
                             + (f'its {paid - left} harvests already done were put in the box ('
                                + ', '.join(f'{name(it)} x{n}' for it, n in got.items()) + ')' if got else
                                'no harvest was done yet')
                             + (f', the {left} cycles left refunded ({pts} resource points)' if left else ''))
        if item:                                        # empty request: 3U's own seed is left as it is
            d[U3_FARM + 4 + 8 * k:U3_FARM + 12 + 8 * k] = rec
    states = ('in port', 'back with its catch', 'at sea')
    for k in range(3):
        o = TRI_FLEET + 12 * k
        st, grade, lv, dest, days, bon, tackle, seed, g0, b0 = struct.unpack_from('>BBBBbBHHBB', raw, o)
        t3 = map_item(tackle) if tackle else 0
        if tackle and t3 is None:
            t3 = 0
            items[tackle] = items.get(tackle, 0) + 1
            notes.append(f'fleet boat {k + 1}: its Tackle {name(tackle)} does not exist in 3U')
        if dest != 0xFF and dest >= len(T['dest']):
            st, dest = 0, 0xFF
        lv = max(lv, d[U3_FLEET + 12 * k + 2])
        d[U3_FLEET + 12 * k:U3_FLEET + 12 * k + 12] = struct.pack('<BBBBbBHHBB', st, grade, lv, dest, days, bon, t3,
                                                                  seed, g0, b0)
        if st:
            notes.append(f'fleet boat {k + 1}: {states[st] if st < 3 else "state %d" % st}'
                         + (f', {days} day(s) to go' if st == 2 else '') + (f', Tackle {name(tackle)}'
                                                                             if tackle else ''))
    return items, refund, notes
