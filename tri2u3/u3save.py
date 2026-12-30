"""Writes a Monster Hunter 3 Ultimate (3DS) hunter file (`user1`/`user2`/`user3`, 0x8A00 bytes, little-endian).

The file is the game's `sUserData` block (file offset = block offset + 4) followed by the slot's own guild card
(file 0x7A04, 0xE00 bytes). There is no checksum. Offsets come from the MH3U decompilation
(Cheeenxiii/mh3u-decomp, code.bin USA) and the Wii U save editors (Wii U offset = 3DS offset + 0x24).
"""
import os
import struct
from .datafiles import load_bytes

FILE_SIZE = 0x8A00
HEADER = 0x2C            # u32 at file+0 in every 3U save seen
BLOCK = 4                # file offset of the sUserData block

# file offsets
SEX, FACE, HAIR, NAME, NAME_LEN = 0x04, 0x05, 0x06, 0x07, 0x19
HAIR_COLOR, ZENNY, PLAYTIME = 0x20, 0x24, 0x28
WORN = 0x2C              # weapon, 5 armour (body, arms, waist, legs, head), talisman: 7 x 16 B copies
WORN_IDX = 0x9C          # 7 x u16 equipment-box index of the worn pieces, 0xFFFF = none
EQUIP_SET, VOICE = 0xAA, 0xAB
POUCH, POUCH_N = 0xAC, 24
POUCH2, POUCH2_N = 0x10C, 32
BOX, BOX_N = 0x18C, 1000
EQBOX, EQBOX_N = 0x112C, 1000
# equipment sets (block 0x4FA8, 24 x 0x4C; read by the set loader 0x5ffb60, 3G same block offsets):
# +0x00 7 x u16 box index in WORN order (0xFFFF = none), +0x0E 7 x 3 u16 decorations each piece had when the set
# was registered (piece order weapon, head, body, arms, waist, legs, talisman: the loader moves decorations to match
# them), +0x38 name, 20 bytes UTF-8 (a hunter made in the game has "Set 1".."Set 24", 3G "セット1"..)
MYSET, MYSET_N, MYSET_SIZE = 0x4FA8 + BLOCK, 24, 0x4C
MYSET_DECO_ORDER = (0, 5, 1, 2, 3, 4, 6)   # worn slot of decoration list n
HUNTED = 0x577C          # u16 per monster: entry n = monster name id n + 6
HR, QUEST_POINTS = 0x5A24, 0x5A22
RES_POINTS = 0x5B2C
EQUIP_SEEN = 0x617C + BLOCK   # one byte per equipment (base[kind] + id), bit 0 = obtained (new)
QUEST_CLEAR = 0x6E74 + BLOCK  # bit per quest, order = code.bin table 0xc43370
CARD = 0x7A04            # the slot's guild card (0xE00 bytes)
CARD_USAGE_VILLAGE, CARD_USAGE_PORT = 0x7B24, 0x7B3C   # 12 u16 weapon usage counts each
USAGE_KINDS = [7, 8, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19]
# equipment-seen byte base per kind (code.bin table 0xc43a00)
SEEN_BASE = [0, 0, 382, 745, 1116, 1493, 1873, 1883, 2019, 2160, 2295, 2441, 2441, 2538, 2630, 2745, 2859,
             2974, 3090, 3216]



def template():
    """A brand-new 3U hunter: the block the game's own new-character init (0x99b128) produces."""
    blk = load_bytes('newgame_block.bin')
    f = bytearray(FILE_SIZE)
    struct.pack_into('<I', f, 0, HEADER)
    f[BLOCK:BLOCK + len(blk)] = blk
    return f


SET_NAME_U3, SET_NAME_3G = 'Set {}', 'セット{}'


def rename_default_sets(d, src_fmt, dst_fmt):
    """Equipment sets that still have the game's default name get the other game's default name (3U "Set 1",
    3G "セット1"); names the player gave are kept. d = file bytes (bytearray), changed in place."""
    for n in range(MYSET_N):
        o = MYSET + MYSET_SIZE * n + 0x38
        if bytes(d[o:o + 20]).rstrip(b'\0') == src_fmt.format(n + 1).encode('utf-8'):
            b = dst_fmt.format(n + 1).encode('utf-8')
            d[o:o + 20] = b + bytes(20 - len(b))


class U3:
    def __init__(self, data=None):
        self.d = bytearray(data) if data is not None else template()
        assert len(self.d) == FILE_SIZE

    # --- scalar helpers
    def u8(self, o, v=None):
        if v is None:
            return self.d[o]
        self.d[o] = v & 0xFF

    def u16(self, o, v=None):
        if v is None:
            return struct.unpack_from('<H', self.d, o)[0]
        struct.pack_into('<H', self.d, o, v & 0xFFFF)

    def u32(self, o, v=None):
        if v is None:
            return struct.unpack_from('<I', self.d, o)[0]
        struct.pack_into('<I', self.d, o, v & 0xFFFFFFFF)

    # --- character
    def set_name(self, name):
        b = name.encode('utf-8')[:NAME_LEN - 1]
        self.d[NAME:NAME + NAME_LEN] = b + bytes(NAME_LEN - len(b))

    def name(self):
        return self.d[NAME:NAME + NAME_LEN].split(b'\0')[0].decode('utf-8', 'replace')

    # --- items
    def item_table(self, off, n):
        return [struct.unpack_from('<HH', self.d, off + 4 * i) for i in range(n)]

    def set_item_table(self, off, n, rows):
        assert len(rows) <= n
        for i in range(n):
            it, c = rows[i] if i < len(rows) else (0, 0)
            struct.pack_into('<HH', self.d, off + 4 * i, it, c)

    # --- equipment
    @staticmethod
    def pack_equip(kind, id_, byte1=0, skills=(0, 0, 0, 0), decos=(0, 0, 0), dye=None):
        """byte1 = armour level / talisman slots; bytes 4-7 = talisman skills or, for armour, the dye."""
        r = bytearray(16)
        struct.pack_into('<BBH', r, 0, kind, byte1, id_)
        struct.pack_into('<BbBb', r, 4, *skills)
        if dye:
            r[4:8] = dye
        struct.pack_into('<3H', r, 8, *decos)
        return bytes(r)

    def equip_box(self):
        out = []
        for i in range(EQBOX_N):
            r = self.d[EQBOX + 16 * i: EQBOX + 16 * i + 16]
            if r[0]:
                out.append((i, bytes(r)))
        return out

    def set_equip(self, i, rec):
        self.d[EQBOX + 16 * i: EQBOX + 16 * i + 16] = rec

    def set_worn(self, slot, rec, idx):
        """slot 0 weapon, 1-5 body/arms/waist/legs/head, 6 talisman."""
        self.d[WORN + 16 * slot: WORN + 16 * slot + 16] = rec
        self.u16(WORN_IDX + 2 * slot, idx)

    def set_myset(self, n, idx, name=None):
        """Equipment set n (0-23): idx = 7 box indices in WORN order (0xFFFF none); the decoration lists are the
        decorations those pieces have now in the box, as the game stores them when a set is registered."""
        o = MYSET + MYSET_SIZE * n
        struct.pack_into('<7H', self.d, o, *idx)
        for k, slot in enumerate(MYSET_DECO_ORDER):
            i = idx[slot]
            decos = (self.d[EQBOX + 16 * i + 8:EQBOX + 16 * i + 14] if i < EQBOX_N else bytes(6))
            self.d[o + 0x0E + 6 * k:o + 0x14 + 6 * k] = decos
        if name is not None:
            self.set_myset_name(n, name)

    def set_myset_name(self, n, name):
        b = name.encode('utf-8')[:19]
        o = MYSET + MYSET_SIZE * n + 0x38
        self.d[o:o + 20] = b + bytes(20 - len(b))

    def myset_names(self, fmt='Set {}'):
        for n in range(MYSET_N):
            self.set_myset_name(n, fmt.format(n + 1))

    def mark_seen(self, kind, id_):
        if 1 <= kind < len(SEEN_BASE) and id_:
            o = EQUIP_SEEN + SEEN_BASE[kind] + id_
            self.d[o] |= 1

    # --- story flags (bitfield of u16 at block 0x5E46; isFlag 0x99889c / setFlagBit 0x998e54)
    STORY = 0x5E46 + BLOCK

    def set_story_flag(self, i):
        self.d[self.STORY + (i >> 4) * 2 + ((i & 15) >> 3)] |= 1 << (i & 7)

    def story_flag(self, i):
        return self.d[self.STORY + (i >> 4) * 2 + ((i & 15) >> 3)] >> (i & 7) & 1

    # --- quests
    def set_quest_clear(self, bit):
        self.d[QUEST_CLEAR + bit // 8] |= 1 << (bit % 8)

    def quest_clear_bits(self, n=504):
        return [i for i in range(n) if self.d[QUEST_CLEAR + i // 8] >> (i % 8) & 1]

    def save(self, path):
        tmp = path + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(self.d)
        os.replace(tmp, path)
