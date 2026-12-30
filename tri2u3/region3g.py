"""Monster Hunter 3G (3DS, Japan) hunter file from a converted MH3 Ultimate one.

3G is the game 3U was made from: same file size (0x8A00), same block (0x7A00 at file +4), same guild card layout
(file 0x7A04), same item / equipment / monster / quest / recipe / story-flag numbering. What differs:

- the version word at file+0 is 0x2B (3U: 0x2C);
- from block ~0x5700 on, fields sit at other offsets: the monster records (kills, captures, sizes) have room for
  128 monsters instead of 86, and the following fields are shifted by different amounts (see FIELDS);
- the "equipment obtained / seen" bytes have smaller per-kind areas (base table 3G 0xc39b68, 3U 0xc43a00).

Every offset here was read from the two games' code (the same functions in both, see GAME_DATA.md) and the result
is checked against 3G's own code run in an emulator (tools/compare_engines_3g.py).
The 3G hunter starts from the block 3G's own new-character routine (0x990ae8) writes; only the fields the
converter fills are copied over, and any converted byte outside the known fields stops the conversion.
"""
import struct

from .u3save import EQBOX, EQBOX_N, FILE_SIZE, SET_NAME_U3, SET_NAME_3G, rename_default_sets, MYSET, MYSET_N, MYSET_SIZE, SEEN_BASE, POUCH, POUCH_N, POUCH2, POUCH2_N, BOX, BOX_N
from .datafiles import load_bytes

VERSION = 0x2B
B = 4                                  # file offset of the block (both games)

# (3U file offset, length, 3G file offset): plain copies
FIELDS = [
    (0x0004, 0x4FA8, 0x0004),          # character, pouches, item box, equipment box (identical layout)
    (0x4FAC, 0x0720, 0x4FAC),          # 24 equipment sets (block 0x4FA8, 0x4C each; default names translated)
    (0x56CC, 0x0008, 0x56E4),          # the 4 random channels = charm table (block 0x56C8 -> 0x56E0, save writers
                                       # 0x99dd54 / 0x99364c)
    (0x570C, 0x0040, 0x5724),          # combination list bits (block 0x5708, +0x18)
    (0x574C, 0x0024, 0x5764),          # card looks / features / clothing colour (block 0x5748-0x576C, +0x18)
    (0x5A20, 0x0008, 0x5BA8),          # quest points, HR, card bytes (block 0x5A1C-0x5A24, +0x188)
    (0x5A28, 0x0108, 0x5BC8),          # block 0x5A24-0x5B2C (+0x1A0): ..., resource points (block 0x5B28)
    (0x5B48, 0x0024, 0x5D04),          # Hunting Fleet boats, 3 x 0xC, level at +2 (block 0x5B44, +0x1BC; unlock
                                       # helper 3G 0x5e9fe0, flags 0x00-0x05 -> block 0x5D02/0x5D0E/0x5D1A)
    (0x5E28, 0x001E, 0x612C),          # farm levels ... (block 0x5E24-0x5E42, +0x304)
    (0x5E4A, 0x00A0, 0x62B2),          # story / event flags, Poogie (block 0x5E46-0x5EE6, +0x468)
    (0x60B8, 0x00C0, 0x65C8),          # item log bits (block 0x60B4, +0x510)
    (0x6E78, 0x0040, 0x6E60),          # quest-clear bits (block 0x6E74, -0x18)
    (0x6EC4, 0x06BC, 0x6EBC),          # block 0x6EC0-0x757C (-8): Cha-Cha, looks, title words, announced awards
    (0x7A04, FILE_SIZE - 0x7A04, 0x7A04),   # the slot's guild card (same layout)
]
# monster records: u16 kills[N], u16 captures[N], (u16 small, u16 large)[N]
MON_U3, MON_3G, N_U3, N_3G = 0x5770, 0x5788, 86, 128
# equipment obtained/seen: one byte per (kind, id) at base[kind] + id
SEEN_U3, SEEN_3G = 0x6180, 0x6690
SEEN_BASE_3G = [0, 0, 140, 270, 400, 530, 680, 690, 800, 910, 1020, 1130, 1190, 1250, 1310, 1410, 1510, 1610, 1710,
                1810]
SEEN_END_3G = 2000                     # 3G area ends where the quest-clear bits start (0x6690 + 2000 = 0x6E60)
SEEN_END_U3 = 0x6E78 - SEEN_U3
N_ITEMS_3G = 1533                      # 3G item list (3U appends its new items after these, same ids before)
ITEM_TABLES = ((POUCH, POUCH_N), (POUCH2, POUCH2_N), (BOX, BOX_N))


class UnmappedField(Exception):
    pass


def template():
    """A brand-new 3G hunter (3G's own new-character routine, emulated once: tools/... newgame_jp)."""
    blk = load_bytes('newgame_block_3g.bin')
    f = bytearray(FILE_SIZE)
    struct.pack_into('<I', f, 0, VERSION)
    f[B:B + len(blk)] = blk
    return f


def _seen_cap(base, k):
    nxt = base[k + 1] if k + 1 < len(base) else (SEEN_END_3G if base is SEEN_BASE_3G else SEEN_END_U3)
    return nxt - base[k]


def covered_u3():
    """3U file offsets the translation carries over."""
    s = set()
    for a, n, _ in FIELDS:
        s.update(range(a, a + n))
    s.update(range(MON_U3, MON_U3 + 8 * N_U3))
    s.update(range(SEEN_U3, SEEN_U3 + SEEN_END_U3))
    return s


def to_3g(u3, u3_template):
    """u3 = converted 3U file, u3_template = the brand-new 3U hunter it was built from.
    Returns (3G file, notes). Raises UnmappedField if the conversion changed a byte this module cannot place."""
    u3 = bytes(u3)
    changed = [i for i in range(4, FILE_SIZE) if u3[i] != u3_template[i]]
    cov = covered_u3()
    out = [i for i in changed if i not in cov]
    if out:
        raise UnmappedField('3U bytes with no known 3G place: ' + ', '.join(hex(i) for i in out[:20]))
    bad_items = sorted({struct.unpack_from('<H', u3, o + 4 * i)[0] for o, n in ITEM_TABLES for i in range(n)
                        if struct.unpack_from('<H', u3, o + 4 * i)[0] >= N_ITEMS_3G})
    if bad_items:
        raise UnmappedField('items that exist only in 3U: ' + ', '.join(map(str, bad_items)))
    from .convert import weapon_row          # equipment both games lack data for (never written by the converter)
    bad_eq = [(u3[o], struct.unpack_from('<H', u3, o + 2)[0]) for o in range(EQBOX, EQBOX + 16 * EQBOX_N, 16)
              if u3[o] and not weapon_row(u3[o], struct.unpack_from('<H', u3, o + 2)[0])]
    if bad_eq:
        raise UnmappedField('equipment with no weapon data in 3G: ' + ', '.join(map(str, bad_eq)))
    g = template()
    for a, n, b in FIELDS:
        # copy only what the conversion changed: everything else keeps 3G's own new-hunter values
        for i in range(n):
            if u3[a + i] != u3_template[a + i]:
                g[b + i] = u3[a + i]
    # equipment sets whole (3G's new hunter already has its default names, 3U's converted one "Set N")
    g[MYSET:MYSET + MYSET_N * MYSET_SIZE] = u3[MYSET:MYSET + MYSET_N * MYSET_SIZE]
    rename_default_sets(g, SET_NAME_U3, SET_NAME_3G)
    for part, size in ((0, 2), (2 * N_U3, 2), (4 * N_U3, 4)):
        for m in range(N_U3):
            src = MON_U3 + part + size * m
            dst = MON_3G + part * N_3G // N_U3 + size * m
            g[dst:dst + size] = u3[src:src + size]
    notes = []
    dropped = 0
    for k in range(1, len(SEEN_BASE)):
        cap_u3, cap_3g = _seen_cap(SEEN_BASE, k), _seen_cap(SEEN_BASE_3G, k)
        for i in range(cap_u3):
            v = u3[SEEN_U3 + SEEN_BASE[k] + i]
            if not v:
                continue
            if i < cap_3g:
                g[SEEN_3G + SEEN_BASE_3G[k] + i] = v
            else:
                dropped += 1
    if dropped:
        notes.append(f'Equipment register: 3G keeps "obtained" marks for fewer pieces per kind than 3U; {dropped} '
                     'marks of pieces beyond that limit were left out (the pieces themselves are in the box).')
    return bytes(g), notes


def from_3g(g, u3_base):
    """Inverse of to_3g on the carried fields (used by the tests): 3G file -> 3U layout on top of `u3_base`."""
    u = bytearray(u3_base)
    for a, n, b in FIELDS:
        u[a:a + n] = g[b:b + n]
    rename_default_sets(u, SET_NAME_3G, SET_NAME_U3)
    for part, size in ((0, 2), (2 * N_U3, 2), (4 * N_U3, 4)):
        for m in range(N_U3):
            src = MON_3G + part * N_3G // N_U3 + size * m
            dst = MON_U3 + part + size * m
            u[dst:dst + size] = g[src:src + size]
    for k in range(1, len(SEEN_BASE)):
        cap_u3, cap_3g = _seen_cap(SEEN_BASE, k), _seen_cap(SEEN_BASE_3G, k)
        for i in range(min(cap_u3, cap_3g)):
            u[SEEN_U3 + SEEN_BASE[k] + i] = g[SEEN_3G + SEEN_BASE_3G[k] + i]
    struct.pack_into('<I', u, 0, struct.unpack_from('<I', u3_base, 0)[0])
    return bytes(u)


TARGETS = {
    'us': ('MH3 Ultimate (North America)', '00040000000AE400'),
    'eu': ('MH3 Ultimate (Europe)', '00040000000B1D00'),
    'jp': ('Monster Hunter 3G (Japan)', '0004000000048100'),
    'na': ('MH3 Ultimate (North America / Europe)', '00040000000AE400 (North America) or 00040000000B1D00 (Europe)'),
}


def export(u, rep, target):
    """Bytes of the hunter file for the chosen game version (u = converted 3U hunter, rep = its report).
    3U USA and Europe share the very same file; 3G gets the 3G layout."""
    if target != 'jp':
        return bytes(u.d)
    from .u3save import U3
    import unicodedata
    if any(ord(c) > 0x7E and unicodedata.east_asian_width(c) not in ('W', 'F') for c in u.name()):
        rep.deep.append('The 3G name entry is Japanese: accented or other non-Japanese letters may not display '
                        'correctly. Convert again with a plain-letter or Japanese name if they look wrong.')
    g, notes = to_3g(bytes(u.d), bytes(U3().d))
    rep.info.extend(notes)
    return g
