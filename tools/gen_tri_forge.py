"""DEV ONLY: what each Tri blade weapon and armour piece cost to get at the Tri smithy -> tri2u3/data/tri_forge.json.

The converter refunds this (zenny + Tri materials) for pieces that have no 3U equivalent, as it already does for
bowgun parts (data/bowguns.json make_cost / frame_upgrades). Run:

    MHTRI_DATA=<Tri PAL DATA partition> python3 tools/gen_tri_forge.py

Rules (Tri decomp, lobby/fn_80212810.cpp):
  - the smithy price of a piece is lb_seisan_price_get(kind, id) = lb_equip_base_price_get: blades = blade record
    (com_data.rso lsword_data / sword_data / hammer_data / lance_data / lsword2_data / axe_data, 0x18-byte rows) +4,
    armour = armor_data2 row (0x1C bytes, pointer per part) +8. Buying a piece at the shop costs twice that
    (lb_equip_price_get), with no materials;
  - making a weapon: its price + the materials of its buki_sei_tbl0N row (lobby_data.rso, 0x18-byte rows:
    u8, u8, u16 item, 4 x (u16 item, s16 count), 4 condition bytes);
  - upgrading into weapon W (lb_kakou_icon_build): W's price + the materials of kakou_tbl0N row W (0x18 bytes:
    3 x (item, count), u16 next[4]);
  - a weapon costs the cheapest way to get it (fewest zenny, then fewest materials): make, shop, or a parent's cost
    plus the upgrade. Roots with upgrades but no make recipe and no parent (relics dug up, Barbarian Blade) are found,
    not paid for: their own entry is absent, their upgrades are counted;
  - armour: the make recipe of its Helm/Body/Arm/Waist/Leg_sei_tbl row (rows with condition 0 cannot be made:
    earrings, bracelets...) or the shop (main.dol 0x805edac4, rows listed below); upgrade levels are refunded elsewhere
    (data/armor_levels.json).
Kinds as in tri2u3 (Tri _EQUIP.kind): 1 body, 2 arms, 3 waist, 4 legs, 5 head, 7 great sword, 8 sword and shield,
9 hammer, 10 lance, 14 long sword, 15 switch axe. Item ids are Tri item ids.
"""
import heapq
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
GAME = os.path.join(os.environ['MHTRI_DATA'], 'files', '01')

# kind -> (sei table, kakou table, com_data blade table, number of rows)
BLADES = {7: (0, 0, 'lsword_data'), 8: (1, 1, 'sword_data'), 9: (2, 2, 'hammer_data'), 10: (3, 3, 'lance_data'),
          14: (7, 7, 'lsword2_data'), 15: (8, 8, 'axe_data')}
KAKOU_ROWS = {0: 94, 1: 92, 2: 86, 3: 98, 7: 44, 8: 62}
# weapon shop (main.dol 0x805edad8, kinds [7, 8, 9, 10, 11]): the ids sold (decoded in mhtri-armi export_tree.py)
WEAPON_SHOP = {7: [1, 42, 12, 45], 8: [1, 30, 12, 32], 9: [1, 38, 41, 5], 10: [1, 40, 4, 43]}
# armour: tri2u3 kind -> (sei table name, index of the part in armor_data2); shop rows main.dol 0x805edac4
ARMOR = {1: ('Body', 0), 2: ('Arm', 1), 3: ('Waist', 2), 4: ('Leg', 3), 5: ('Helm', 4)}
ARMOR_SHOP = {5: [1, 3, 4, 5, 8, 9], 1: [1, 2, 4, 5, 8, 9], 2: [1, 2, 3, 4, 7, 8], 3: [1, 3, 5, 6, 9, 10],
              4: [1, 3, 5, 6, 9, 10]}


class RSO:
    """Section offsets, exports and R_PPC_ADDR32 relocations of a Tri .rso (in-file sections)."""
    def __init__(self, path):
        d = self.d = open(path, 'rb').read()
        g = lambda o: struct.unpack_from('>I', d, o)[0]
        so, n = g(0xC), g(0x8)
        secs = [(g(so + 8 * i) & ~1, g(so + 8 * i + 4)) for i in range(n)]
        self.rel = {}
        io, isz = g(0x30), g(0x34)
        for k in range(isz // 12):
            off, info, add = struct.unpack_from('>III', d, io + 12 * k)
            if info & 0xFF == 1:
                self.rel[off] = secs[info >> 8][0] + add
        self.sym = {}
        eo, es, en = g(0x40), g(0x44), g(0x48)
        for k in range(es // 16):
            no, off, sec, _ = struct.unpack_from('>IIII', d, eo + 16 * k)
            if sec < n:
                self.sym[d[en + no:d.index(b'\0', en + no)].decode('latin1')] = secs[sec][0] + off


def mats_of(raw):
    return [[x, n] for x, n in raw if x and n > 0]


def main():
    com = RSO(os.path.join(GAME, 'com_data.rso'))
    lob = RSO(os.path.join(GAME, 'lobby_data.rso'))
    from tri2u3.convert import N              # Tri equipment names, for the checks
    out = {}

    for kind, (st, kt, table) in BLADES.items():
        names = N['tri_equip'][str(kind)]
        price = lambda i: struct.unpack_from('>i', com.d, com.sym[table] + 0x18 * i + 4)[0]
        make = {}
        o = lob.sym['buki_sei_tbl0%d' % st]
        while True:
            item = struct.unpack_from('>H', lob.d, o + 2)[0]
            if item == 0xFFFF:
                break
            if item:
                make[item] = mats_of(struct.unpack_from('>Hh', lob.d, o + 4 + 4 * j) for j in range(4))
            o += 0x18
        kak = []
        a = lob.sym['kakou_tbl0%d' % kt]
        for i in range(KAKOU_ROWS[kt]):
            row = lob.d[a + 0x18 * i:a + 0x18 * i + 0x18]
            kak.append((mats_of(struct.unpack_from('>Hh', row, 4 * j) for j in range(3)),
                        [x for x in struct.unpack_from('>4H', row, 12) if x]))
        parents = {}
        for i, (_, nxt) in enumerate(kak):
            for c in nxt:
                parents.setdefault(c, []).append(i)
        # cheapest way to each weapon: Dijkstra on (zenny, number of materials)
        best = {}
        heap = []
        for i, m in make.items():
            heapq.heappush(heap, (price(i), sum(n for _, n in m), i, 'make', m))
        for i in WEAPON_SHOP.get(kind, []):
            heapq.heappush(heap, (2 * price(i), 0, i, 'shop', []))
        found = [i for i, (_, nxt) in enumerate(kak) if i and nxt and i not in make and i not in parents]
        for i in found:                                   # relics / off-smithy roots: found, not paid for
            heapq.heappush(heap, (0, 0, i, 'found', []))
        while heap:
            z, nm, i, how, m = heapq.heappop(heap)
            if i in best:
                continue
            best[i] = (z, how, m)
            for c in kak[i][1]:
                if c not in best:
                    um = kak[c][0]
                    tot = {}
                    for x, n in m + um:
                        tot[x] = tot.get(x, 0) + n
                    heapq.heappush(heap, (z + price(c), sum(tot.values()), c, 'upgrade', sorted(map(list, tot.items()))))
        out[str(kind)] = {}
        for i, (z, how, m) in sorted(best.items()):
            if how == 'found' or not 0 < i < len(names):
                continue
            out[str(kind)][str(i)] = dict(zenny=z, mats=m, how=how)

    for kind, (part, li) in ARMOR.items():
        a2 = com.rel[com.sym['armor_data2'] + 4 * li]
        price = lambda i: struct.unpack_from('>i', com.d, a2 + 0x1C * i + 8)[0]
        o = lob.sym[part + '_sei_tbl']
        later = [v for v in lob.sym.values() if v > o]
        end = min(later) if later else len(lob.d)
        rec = {}
        while o < end:
            item = struct.unpack_from('>H', lob.d, o + 2)[0]
            if item == 0xFFFF:
                break
            cond = lob.d[o + 20]
            if item and cond:
                rec[item] = dict(zenny=price(item), how='make',
                                 mats=mats_of(struct.unpack_from('>Hh', lob.d, o + 4 + 4 * j) for j in range(4)))
            o += 0x18
        for i in ARMOR_SHOP[kind]:
            if i not in rec:
                rec[i] = dict(zenny=2 * price(i), mats=[], how='shop')
        out[str(kind)] = {str(i): v for i, v in sorted(rec.items())}

    path = os.path.join(ROOT, 'tri2u3', 'data', 'tri_forge.json')
    json.dump(out, open(path, 'w'), separators=(',', ':'))
    print('written', path, {k: len(v) for k, v in out.items()})


if __name__ == '__main__':
    main()
