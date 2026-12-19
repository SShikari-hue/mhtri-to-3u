"""Reads a Monster Hunter Tri (Wii) save: the NAND file `data00` (0x14000 bytes, big-endian).

Layout from the InusualZ/mhtri-decomp `Q_UserData` (quest/quest_types.h), checked against real saves.
Read-only: this module never writes anything.
"""
import struct

SAVE_SIZE = 0x14000
SLOT_BASE, SLOT_SIZE = 0x48, 0x6000
# Tri PAL main.dol 0x80581940: event-flag bit index -> quest/event id (event_flag_id_table)
EVENT_IDS = [1000, 1001, 1002, 1003, 1004, 1005, 1010, 1011, 1012, 1013, 1014, 1020, 1021, 1022, 1023, 1024,
             1025, 1026, 1027, 1028, 1030, 1031, 1032, 1033, 1034, 1035, 1036, 1037, 1038, 1039, 1040, 1041,
             1042, 1043, 1044, 1045, 1046, 1047, 1048, 1049, 1050, 1060, 1061, 1062, 1063, 1064, 1065, 2000,
             2001, 2002, 2003, 2004, 2005, 2006, 9000, 9001, 9002, 9003, 9004, 9005, 9006, 9007, 9008, 9009,
             10000, 10001, 10002, 10003, 10004, 10005, 10006, 10007, 10008, 10009, 10010, 10011, 10012, 10013,
             10050, 10051, 10052, 10053, 10054, 10055, 10056, 10057, 10058, 10059, 10060, 10061, 10062, 10063,
             10064, 10100, 10101, 10102, 10103, 10104, 10105, 10106, 10107, 10108, 10109, 10110, 10111, 10112,
             10113, 10114, 10115, 10116, 15000, 15001, 15002, 15003, 15004, 15005, 15006, 15007, 15008, 15009,
             15010, 15011, 15012, 15013, 15014, 15015, 15016, 15017, 15018, 15050, 15051, 15052, 15053, 15054,
             15055, 15056, 15057, 15058, 15059, 15060, 15061, 15062, 15063, 15064, 15065, 15066, 15067, 15100,
             15101, 15102, 15103, 15105, 15106, 15107, 15108, 14000, 14001, 14002, 19000, 19001]


class SaveError(Exception):
    pass


def tri_name(raw):
    """Hunter name: UTF-8 in the North American and European games, Shift-JIS in the Japanese one (its texts are all
    Shift-JIS; a Shift-JIS name is not valid UTF-8 unless it is plain ASCII, which reads the same either way)."""
    raw = raw.split(b'\0')[0]
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('cp932', 'replace')


def be16(b, o): return struct.unpack_from('>H', b, o)[0]
def be32(b, o): return struct.unpack_from('>I', b, o)[0]
def bes32(b, o): return struct.unpack_from('>i', b, o)[0]


def equip(b, o):
    """_EQUIP (12 B): kind, deco_count (slots of a talisman), item id, u16 level/colour, 3 u16."""
    kind, dc, item, lv = struct.unpack_from('>BBHH', b, o)
    return dict(kind=kind, slots=dc, id=item, lv=lv, sk=list(struct.unpack_from('>3H', b, o + 6)))


def items(b, o, n):
    out = []
    for i in range(n):
        it, c = struct.unpack_from('>Hh', b, o + 4 * i)
        if it and c > 0:
            out.append((it, c))
    return out


def read(path):
    d = open(path, 'rb').read()
    if len(d) != SAVE_SIZE:
        raise SaveError(f'{path}: size {len(d)}, expected {SAVE_SIZE} (not a MH Tri data00 file)')
    ok = be32(d, 4) == sum(d[8:]) & 0xFFFFFFFF
    used = list(d[0x1A:0x1D])
    return dict(raw=d, checksum_ok=ok, used=used, current=d[0x19])


def slot(save, n):
    d = save['raw']
    if not save['used'][n]:
        raise SaveError(f'slot {n + 1} is empty')
    u = d[SLOT_BASE + SLOT_SIZE * n: SLOT_BASE + SLOT_SIZE * (n + 1)]
    flags = struct.unpack_from('>16I', u, 0x512C)
    done = [q for i, q in enumerate(EVENT_IDS) if flags[i // 32] >> (i % 32) & 1]
    return dict(
        slot=n,
        raw=u,
        sex=u[0], face=u[1], hair=u[2],
        name=tri_name(u[3:0x14]),
        hair_color=be32(u, 0x14),
        zenny=bes32(u, 0x18),
        playtime=be32(u, 0x1C),
        weapon=equip(u, 0x20), parts=[equip(u, 0x2C), equip(u, 0x38)],
        armor=[equip(u, 0x44 + 12 * i) for i in range(6)],
        worn_box=[be16(u, 0x8C + 2 * i) for i in range(9)],
        equip_set=u[0x9E], voice=u[0x9F],
        # saved equipment sets (Q_MySet 0x2A: weapon, 2 parts, 6 armour box indices) and bowgun sets (Q_GunSet 0x1E)
        my_sets=[struct.unpack_from('>9H', u, 0x3380 + 0x2A * i) for i in range(20)],
        gun_sets=[struct.unpack_from('>3H', u, 0x36C8 + 0x1E * i) for i in range(20)],
        pouch_blade=items(u, 0xA0, 0x18), pouch_gunner=items(u, 0x100, 0x20),
        box=items(u, 0x180, 800),
        equip_box=[(i, e) for i, e in ((i, equip(u, 0xE00 + 12 * i)) for i in range(800)) if e['kind']],
        face_type=u[0x39A0], face_eye=u[0x39A1], inner_color=be32(u, 0x39BC),
        sizes=[(be16(u, 0x3BC0 + 4 * i), be16(u, 0x3BC2 + 4 * i)) for i in range(0x29)],
        count_a=list(struct.unpack_from('>41H', u, 0x39C0)), count_b=list(struct.unpack_from('>41H', u, 0x3AC0)),
        count_c=list(struct.unpack_from('>36H', u, 0x490)), count_d=list(struct.unpack_from('>36H', u, 0x4E2)),
        hrp=bes32(u, 0x3DE0), hr=be16(u, 0x3DE4), makeup=u[0x3DE6], makeup_color=u[0x3DE7],
        res_points=bes32(u, 0x3F04),
        quests_done=done,
        chacha_exp=be16(u, 0x51A0),
        combos_known=[i for i in range(512) if u[0x3960 + i // 8] >> (i % 8) & 1],
        equip_flags=bytes(u[0x4B50:0x4B50 + 1500]),   # per equipment: bit0 obtained once, bit1 seen at the smithy
        pig_name=u[0x483A], pig_dress=u[0x483B],    # Poogie: name list index, costume 0-7
        farm=list(u[0x4654:0x4658]),     # Tri farm levels: fields, shrooms, honey, insects (same order as 3U)
        progress=[i for i in range(0x30 * 16) if be16(u, 0x47DA + 2 * (i // 16)) >> (i % 16) & 1],
        items_seen=[i for i in range(747) if struct.unpack_from('>I', u, 0x4AD8 + 4 * (i // 32))[0] >> (i % 32) & 1],
        titles=[i for i in range(118) if struct.unpack_from('>I', u, 0x4104 + 4 * (i // 32))[0] >> (i % 32) & 1],
    )
