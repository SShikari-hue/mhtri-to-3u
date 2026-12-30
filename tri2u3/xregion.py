"""Moves a played hunter between MH3 Ultimate (3DS, North America / Europe) and Monster Hunter 3G (3DS, Japan).

    python -m tri2u3.xregion <user1|user2|user3> <new file> [--name NAME] [--force] [--report FILE]

The direction comes from the file itself (version word 0x2C = 3U, 0x2B = 3G). The source file is only read.

Both games save the same structure (sUserData, 0x7A00 bytes from file +4, then the slot's guild card), with the same
item / equipment / monster / quest numbering, but 3G keeps room for more monsters in a few arrays and has some fields
3U removed, so from block 0x56C8 on the fields sit at other offsets. SEGMENTS lists every 3U range with its 3G place;
each one was read from the two games' code (same functions in both: the save writer 0x99dd54 / 3G 0x99364c, the
new-character routine 0x99b128 / 3G 0x990ae8, and the accessors through the sUserData pointer 0xc43360 / 3G 0xc394c8).
See GAME_DATA.md, "3U <-> 3G".

What cannot cross:
- equipment and items that exist in only one of the two games (3G collaboration gear, 3U DLC gear and coins:
  data/xregion.json, tools/gen_xregion.py) are taken out and listed in the report;
- the few bytes of each game that have no place in the other (listed in the report when they are not at their
  new-hunter value);
- names with Japanese characters cannot be shown by 3U (use --name).
"""
import argparse
import json
import os
import struct
import sys

from .u3save import (FILE_SIZE, SEEN_BASE, POUCH, POUCH_N, POUCH2, POUCH2_N, BOX, BOX_N, EQBOX, EQBOX_N, WORN,
                     WORN_IDX, NAME, NAME_LEN, CARD)
from .u3save import template as u3_template, rename_default_sets, SET_NAME_U3, SET_NAME_3G
from .region3g import template as g3_template, SEEN_BASE_3G, SEEN_END_3G, SEEN_END_U3
from .datafiles import load_json

B = 4                                   # file offset of the block (both games)
VER_U3, VER_3G = 0x2C, 0x2B

# (3U block offset, length, 3G block offset): plain copies
SEGMENTS = [
    (0x0000, 0x56C8, 0x0000),   # character, pouches, boxes, equipment, 24 equipment sets (0x4FA8, 0x4C each)
    (0x56C8, 0x00A4, 0x56E0),   # RNG words (save writer), recipe bits 0x5708, card looks/features, monster 0x5766...
    (0x5A1C, 0x0008, 0x5BA4),   # quest points, HR, card bytes
    (0x5A24, 0x0108, 0x5BC4),   # ... resource points 0x5B28 (addGaugeValue 0x99a7f0 / 3G 0x9901b0)
    (0x5B2D, 0x0001, 0x5CCF),   # byte read with the card refresh (0x9992d4 / 3G 0x98ecc8)
    (0x5B30, 0x0004, 0x5CD4),   # resource points earned in total (addGaugeValue)
    (0x5B34, 0x0034, 0x5CF0),   # 4 floats (0x99da4c / 3G 0x993344), Hunting Fleet boats 0x5B44 (3 x 0xC)
    (0x5B68, 0x0003, 0x5D5D),   # three new-hunter bytes 0x2C, 9, 0x10 (new-character routine)
    (0x5B6C, 0x02B8, 0x5D60),   # 0x2AC-byte record table (new-character memset), ..., presents taken 0x5E22
    (0x5E24, 0x0022, 0x6128),   # farm
    (0x5E46, 0x0114, 0x62AE),   # story / event flags, Poogie, ... (memsets 0x5ECA / 0x5EE2 -> 0x6332 / 0x634A)
    (0x60B2, 0x00CA, 0x65C2),   # item log bits 0x60B4 (0xC8 bytes in both)
    (0x6E74, 0x0056, 0x6E5C),   # quest-clear bits and the flags after them up to 0x6EC9 (0x005ddb3c)
    (0x6ECA, 0x06C2, 0x6EC2),   # Cha-Cha, looks, title words, announced awards 0x7574, 24 x 5 bits 0x757C
    (0x758C, 0x045C, 0x75A4),   # 0x758C (updateLotteryTable) ... 0x79E8: the rest of the block
]
# per-monster arrays: (3U offset, 3G offset, element size); 86 monsters in 3U, room for 128 in 3G
N_U3, N_3G = 86, 128
MON_ARRAYS = [(0x576C, 0x5784, 2), (0x5818, 0x5884, 2), (0x58C4, 0x5984, 4),   # kills, captures, sizes
              (0x5F5A, 0x63C2, 2), (0x6006, 0x64C2, 2)]                         # (0x5edb40 / new-character)
SEEN_U3, SEEN_3G = 0x617C, 0x668C       # equipment obtained/seen bytes, per-kind bases SEEN_BASE / SEEN_BASE_3G
CARD_LEN = FILE_SIZE - CARD             # guild card: same layout in both games

X = load_json('xregion.json')
NAMES = load_json('maps.json')['names']


class Report:
    def __init__(self):
        self.info, self.lost, self.deep = [], [], []

    def as_dict(self):
        return {'info': self.info, 'lost': self.lost, 'deep': self.deep}


def _maps(src):
    """(src block offset -> dst block offset) for every byte the plain segments carry; src = 'u3' or '3g'."""
    m = {}
    for a, n, b in SEGMENTS:
        for i in range(n):
            if src == 'u3':
                m[a + i] = b + i
            else:
                m[b + i] = a + i
    for a, b, size in MON_ARRAYS:
        for k in range(N_U3 * size):
            if src == 'u3':
                m[a + k] = b + k
            else:
                m[b + k] = a + k
    for k in range(1, len(SEEN_BASE)):
        cap_u3 = (SEEN_BASE[k + 1] if k + 1 < len(SEEN_BASE) else SEEN_END_U3) - SEEN_BASE[k]
        cap_3g = (SEEN_BASE_3G[k + 1] if k + 1 < len(SEEN_BASE_3G) else SEEN_END_3G) - SEEN_BASE_3G[k]
        for i in range(min(cap_u3, cap_3g)):
            a, b = SEEN_U3 + SEEN_BASE[k] + i, SEEN_3G + SEEN_BASE_3G[k] + i
            if src == 'u3':
                m[a] = b
            else:
                m[b] = a
    return m


MAP_U3 = _maps('u3')
MAP_3G = _maps('3g')


def detect(data):
    if len(data) != FILE_SIZE:
        raise ValueError(f'Not a 3U / 3G hunter file: {len(data)} bytes instead of {FILE_SIZE}.')
    v = struct.unpack_from('<I', data, 0)[0]
    if v == VER_U3:
        return 'u3'
    if v == VER_3G:
        return '3g'
    raise ValueError(f'Unknown version word {v:#x} (3U files start with 0x2C, 3G files with 0x2B).')


def _item_name(i, side):
    if side == 'u3':
        L = NAMES['u3_items']
        return L[i] if i < len(L) else f'item #{i}'
    return X['g3_only']['item'].get(str(i), f'item #{i}')


def _equip_name(k, i, side):
    if side == 'u3':
        L = NAMES['u3_equip'].get(str(k), [])
        return L[i] if i < len(L) else f'kind {k} #{i}'
    return X['g3_only'].get(str(k), {}).get(str(i), f'kind {k} #{i}')


def remove_exclusives(d, side, rep, layout=None):
    """Takes out of the file `d` (bytearray) the items and equipment that exist only in `side` ('u3' / '3g'), i.e.
    that the other game lacks. `layout` = the file's layout ('u3' / '3g'), by default `side`."""
    layout = layout or side
    only = X['u3_only' if side == 'u3' else 'g3_only']
    other = '3G' if side == 'u3' else '3U'
    names_side = side
    bad_items = {int(i) for i in only['item']}
    for name, off, n in (('pouch', POUCH, POUCH_N), ('ammo pouch', POUCH2, POUCH2_N), ('item box', BOX, BOX_N)):
        for i in range(n):
            it, c = struct.unpack_from('<HH', d, off + 4 * i)
            if it in bad_items and c:
                struct.pack_into('<HH', d, off + 4 * i, 0, 0)
                rep.lost.append(f'{_item_name(it, names_side)} x{c} ({name}): does not exist in {other}, taken out.')
    removed = {}
    for i in range(EQBOX_N):
        r = d[EQBOX + 16 * i:EQBOX + 16 * i + 16]
        k, eid = r[0], struct.unpack_from('<H', r, 2)[0]
        if k and str(eid) in only.get(str(k), {}):
            removed[i] = _equip_name(k, eid, names_side)
            d[EQBOX + 16 * i:EQBOX + 16 * i + 16] = bytes(16)
            rep.lost.append(f'{_equip_name(k, eid, side)} (equipment box): does not exist in {other}, taken out.')
    for slot in range(7):
        idx = struct.unpack_from('<H', d, WORN_IDX + 2 * slot)[0]
        if idx in removed:
            struct.pack_into('<H', d, WORN_IDX + 2 * slot, 0xFFFF)
            d[WORN + 16 * slot:WORN + 16 * slot + 16] = bytes(16)
            d[CARD + 0x30 + 16 * slot:CARD + 0x30 + 16 * slot + 16] = bytes(16)
            rep.lost.append(f'{removed[idx]} was worn: that {"weapon" if slot == 0 else "equipment"} slot is now '
                            'empty, pick another piece from the box.')
    for s in range(24):
        o = B + 0x4FA8 + 0x4C * s
        for j in range(7):
            if struct.unpack_from('<H', d, o + 2 * j)[0] in removed:
                struct.pack_into('<H', d, o + 2 * j, 0xFFFF)
    # "obtained" marks and item-log bits of what was taken out: the other game has no entry for them
    base = SEEN_BASE if layout == 'u3' else SEEN_BASE_3G
    seen = B + (SEEN_U3 if layout == 'u3' else SEEN_3G)
    log = B + (0x60B4 if layout == 'u3' else 0x65C4)
    for k, ids in only.items():
        if k == 'item':
            for i in map(int, ids):
                d[log + i // 8] &= ~(1 << (i % 8)) & 0xFF
        elif int(k) < len(base):
            cap = ((base[int(k) + 1] if int(k) + 1 < len(base) else
                    (SEEN_END_U3 if layout == 'u3' else SEEN_END_3G)) - base[int(k)])
            for i in map(int, ids):
                if i < cap:
                    d[seen + base[int(k)] + i] = 0


def _unmapped_changes(d, tpl, mapped, rng):
    """Block offsets in `rng` outside `mapped` whose byte differs from the new-hunter template."""
    return [o for o in rng if o not in mapped and d[B + o] != tpl[B + o]]


def _ranges(offs):
    out = []
    for o in offs:
        if out and o - out[-1][1] <= 4:
            out[-1][1] = o
        else:
            out.append([o, o])
    return ', '.join(f'{a:#x}' if a == b else f'{a:#x}-{b:#x}' for a, b in out)


def name_problem(name, dst):
    if dst == 'u3':
        import unicodedata
        if any(unicodedata.east_asian_width(c) in ('W', 'F') for c in name):
            return 'MH3 Ultimate cannot show Japanese characters in the hunter name.'
    elif len(name) > 10:
        return '3G names are at most 10 characters (6 Japanese ones).'
    return None


def translate(src_bytes, name=None, keep_exclusives=False):
    """Returns (destination file bytes, destination side 'u3' / '3g', Report).
    keep_exclusives=True leaves the other game's exclusive ids in (only for an intermediate file that goes back)."""
    side = detect(src_bytes)
    dst = '3g' if side == 'u3' else 'u3'
    rep = Report()
    s = bytearray(src_bytes)
    if name is not None:
        b = name.encode('utf-8')
        if len(b) >= NAME_LEN or not name:
            raise ValueError('The name is too long or empty.')
        s[NAME:NAME + NAME_LEN] = b + bytes(NAME_LEN - len(b))
    cur = s[NAME:NAME + NAME_LEN].split(b'\0')[0].decode('utf-8', 'replace')
    p = name_problem(cur, dst)
    if p:
        raise ValueError(p)
    if not keep_exclusives:
        remove_exclusives(s, side, rep)

    tpl_src = u3_template() if side == 'u3' else g3_template()
    out = g3_template() if dst == '3g' else u3_template()
    m = MAP_U3 if side == 'u3' else MAP_3G
    for a, b in m.items():
        out[B + b] = s[B + a]
    out[CARD:CARD + CARD_LEN] = s[CARD:CARD + CARD_LEN]
    rename_default_sets(out, *((SET_NAME_U3, SET_NAME_3G) if dst == '3g' else (SET_NAME_3G, SET_NAME_U3)))
    lost = _unmapped_changes(s, tpl_src, m, range(0x7A00))
    seen_lo, seen_hi = (SEEN_U3, 0x6E74) if side == 'u3' else (SEEN_3G, 0x6E5C)
    marks = [o for o in lost if seen_lo <= o < seen_hi]
    lost = [o for o in lost if not seen_lo <= o < seen_hi]
    if marks:
        msg = (f'Equipment register: 3G keeps "obtained" marks for fewer pieces of each kind than 3U (its own limit); '
               f'{len(marks)} marks of later pieces were left out (the pieces themselves are all carried over).')
        if side == '3g':
            msg = (f'Equipment register: {len(marks)} "obtained" marks have no place in 3U and were left out '
                   '(the pieces themselves are all carried over).')
        rep.info.append(msg)
    if lost:
        rep.lost.append(f'{len(lost)} byte(s) of the {"3U" if side == "u3" else "3G"} save have no place in '
                        f'{"3G" if dst == "3g" else "3U"} and were left at the new-hunter value '
                        f'(block offsets {_ranges(lost)}).')
    rep.info.append(f'Hunter "{cur}" moved from {"MH3 Ultimate" if side == "u3" else "Monster Hunter 3G"} to '
                    f'{"Monster Hunter 3G" if dst == "3g" else "MH3 Ultimate"}.')
    if dst == '3g':
        rep.info.append('Put the file in the 3G save folder (title 0004000000048100) as user1, user2 or user3.')
    else:
        rep.info.append('Put the file in the MH3 Ultimate save folder (North America 00040000000AE400, '
                        'Europe 00040000000B1D00) as user1, user2 or user3.')
    return bytes(out), dst, rep


def main():
    ap = argparse.ArgumentParser(prog='tri2u3.xregion', description='Moves a hunter between MH3 Ultimate (North '
                                 'America / Europe) and Monster Hunter 3G (Japan). The source file is only read.')
    ap.add_argument('src', help='the hunter file (user1, user2 or user3) of either game')
    ap.add_argument('out', help='the hunter file to create for the other game')
    ap.add_argument('--name', help='new hunter name (needed when a 3G name has Japanese characters)')
    ap.add_argument('--force', action='store_true', help='overwrite an existing output file')
    ap.add_argument('--report', help='also write the report as JSON to this file')
    a = ap.parse_args()
    if os.path.exists(a.out) and not a.force:
        sys.exit(f'{a.out} already exists: choose another name (existing hunters are never overwritten).')
    try:
        data, dst, rep = translate(open(a.src, 'rb').read(), a.name)
    except ValueError as e:
        sys.exit(f'{e} Choose a name with --name.' if 'name' in str(e).lower() else str(e))
    with open(a.out, 'wb') as f:
        f.write(data)
    r = rep.as_dict()
    for k, t in (('info', 'Done'), ('deep', 'DEEP DISCREPANCIES'), ('lost', 'Not carried over')):
        if r[k]:
            print(f'\n== {t} ({len(r[k])})')
            for x in r[k]:
                print(' -', x)
    if a.report:
        with open(a.report, 'w', encoding='utf-8') as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
    print(f'\nWritten {a.out}')


if __name__ == '__main__':
    main()
