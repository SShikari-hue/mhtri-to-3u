"""Monster Hunter Tri (Wii) -> Monster Hunter 3 Ultimate (3DS, USA) hunter conversion.

Reads the Tri save and builds a brand-new 3U hunter file from scratch: nothing else is needed (no game files).
Never writes the Tri save. Everything that cannot be carried over is listed in the report; deep discrepancies (the
ones that may confuse the 3U save) are flagged.
"""
import re
import struct
import unicodedata
from collections import OrderedDict

from . import trisave
from . import farmfleet
from . import charms
from . import hrpoints
from .u3save import U3, EQUIP_SEEN, SEEN_BASE, HR_POINTS
from .keys import PORT_KEYS
from .datafiles import load_json

M = load_json('maps.json')
N = M['names']
MODES = ('auto', 'manual')
# jewel slots of every 3U armour piece, by kind (tools/gen_armor_slots.py)
ARMOR_SLOTS = load_json('armor_slots.json')
# armour levels and dyes of both games (tools/gen_armor_levels.py)
ARMOR_LV = load_json('armor_levels.json')
# Tri sell price of every item (tools/gen_tri_prices.py): Tri items with no 3U item are sold at this price
TRI_SELL = load_json('tri_sell.json')
# smallest / largest size of each 3U monster (quests + Moga Woods), tools/gen_sizes.py
U3_SIZES = {int(k): v for k, v in load_json('u3_sizes.json')['ranges'].items()}
# Tri "+" pieces 3U lacks -> 3U base piece of the same name (tools/gen_equip_approx.py)
EQUIP_APPROX = load_json('equip_approx.json')
# 3U weapon jewel slots and number of data rows per weapon kind, the same in 3G (tools/gen_weapon_slots.py). A weapon
# id beyond its kind's rows has a name in 3U's list but no data: the game would read another kind's empty row.
WEAPON_SLOTS = load_json('weapon_slots.json')
# what each Tri weapon / armour piece cost at the Tri smithy or shop (tools/gen_tri_forge.py): refunded for the pieces 3U
# does not have; pieces never sold or made there (event rewards) have no entry
TRI_FORGE = load_json('tri_forge.json')


def weapon_row(k3, id3):
    """True when 3U (and 3G) have a data row for weapon (kind, id); kinds below 7 (armour, talismans) always pass."""
    return k3 < 7 or id3 < WEAPON_SLOTS['rows'].get(str(k3), 0)


def weapon_slot_count(k3, id3):
    sl = WEAPON_SLOTS['slots'].get(str(k3), [])
    return min(sl[id3], 3) if id3 < len(sl) else 0
MONSTER_NAMES = load_json('card_tables.json')['monster_names']
# Tri items that become a different 3U item (jewels 3U lacks, Jhen Mohran materials): reported (tools/gen_approx.py)
APPROX = load_json('approx.json')
# Tri online event weapons came in colour versions, separate weapons; 3U kept one of each (build_maps.variants)
COLOUR_VARIANT = re.compile(r' \((?:R|Y|B|P|G)\)$')

RNG_CHANNELS = 0x56CC       # the game's 4 random channels (block 0x56C8); channel 1 = the charm table (charms.py)
KILLS, CAPTURES, SIZES, N_MON = 0x5770, 0x581C, 0x58C8, 86
# Tri keeps 41 hunting counters (Q_CountSet: 36 + 4 + 1, each capped at 9999). 3U's monster list is Tri's list
# extended: every monster Tri names sits at the same index. Two entries have no name in Tri but are the same ones
# 3U names: 35 Giggi Sac, 40 Rock (enemy em040, the Uragaan rocks). Tri counts Bnahabra in four counters 36-39 and shows
# their sum (quest_record_a_count_get); 3U counts every Bnahabra in 36 (37-39 stay 0), capped at 9999.
TRI_N_COUNT = 41
TRI_UNNAMED_MON = {35: 35, 40: 40}
BNAHABRA, BNAHABRA_TRI = 36, (36, 37, 38, 39)
ITEM_SEEN = 0x60B8          # u32 words LE, bit id&31 of word id>>5 == byte id>>3 bit id&7 (code 0x99b5c0)
# Cha-Cha experience needed for levels 1..30 (Tri main.dol 0x805D0C68 rows, = 3U table 0xb00698)
CHACHA_CURVE = [0, 4, 20, 56, 120, 220, 364, 560, 816, 1140, 1540, 2024, 2600, 3276, 4060, 4960, 5984, 7140, 8436,
                9880, 11480, 13244, 15180, 17296, 19600, 22100, 24804, 27720, 30856, 34220]
U3_STACK = 99
U3_ZENNY_MAX = 9_999_999
# village intro steps of the story chain (phases 1-6), skipped for a converted hunter
INTRO_FLAGS = [0x13, 0xad, 0x15, 0x16, 0x17, 0x18]
# 3U port urgent quests in order: clearing them is what raises HR 1 -> 6
PORT_URGENT = [12201, 12202, 12401, 12501, 12502]
NAME_MAX = 10               # characters the 3U name entry accepts
TRI_EQ_BASE = [0x000, 0x000, 0x08C, 0x10E, 0x190, 0x212, 0x2A8, 0x2B2, 0x320, 0x38E, 0x3FC, 0x46A, 0x4A6, 0x4E2,
               0x51E, 0x55A, 1500]   # Tri per-equipment flag table base per kind


class Report:
    def __init__(self):
        self.deep, self.lost, self.approx, self.info = [], [], [], []

    def as_dict(self):
        return OrderedDict(deep=self.deep, lost=self.lost, approx=self.approx, info=self.info)


NAME_MAX_WIDE = 6           # characters the 3G name entry accepts when the name has full-width (Japanese) ones


def wide(c):
    return unicodedata.east_asian_width(c) in ('W', 'F')


def name_error(n, target='us'):
    """None if the hunter name is usable in the target game (us / eu / na = MH3 Ultimate, jp = MH3G), else the reason."""
    if not n.strip():
        return 'The name cannot be empty.'
    if any(wide(c) for c in n):
        if target != 'jp':
            return ('MH3 Ultimate (North America / Europe) cannot show Japanese characters: choose a name in Latin '
                    'letters.')
        if len(n) > NAME_MAX_WIDE:
            return f'With Japanese characters the 3G name can be at most {NAME_MAX_WIDE} characters long.'
    if len(n) > NAME_MAX:
        return f'The name can be at most {NAME_MAX} characters long.'
    if len(n.encode('utf-8')) > 0x18:
        return 'The name is too long for the save (too many special characters).'
    if any(not c.isprintable() for c in n):
        return 'The name contains invalid characters.'
    return None


def tri_item_name(i):
    return N['tri_items'][i] if i < len(N['tri_items']) and N['tri_items'][i] else f'item #{i}'


def tri_equip_name(k, i):
    L = N['tri_equip'].get(str(k), [])
    return L[i] if i < len(L) else f'kind {k} #{i}'


def u3_equip_name(k, i):
    L = N['u3_equip'].get(str(k), [])
    return L[i] if i < len(L) else f'kind {k} #{i}'


def armor_dye(k, i, rgb565, kind3, id3):
    """Dye of a converted armour piece -> (record bytes 4-7 in 3U, True if a dye chosen in Tri is lost).
    Pieces that cannot be recoloured in 3U keep 0. A piece still in its Tri default colour gets its 3U default, as
    the game does when it files a new piece; a chosen one is widened like Tri does (equip_custom_color_rgba_get)."""
    tri_default, dyeable = ARMOR_LV['tri_dye'][str(k)][str(i)]
    chosen = rgb565 != tri_default and (rgb565 != 0 or dyeable)
    default3 = ARMOR_LV['u3_dye'][str(kind3)][id3]
    if default3 is None:
        return bytes(4), chosen
    if chosen:
        rgb = bytes([rgb565 >> 8 & 0xF8, rgb565 >> 3 & 0xFC, rgb565 << 3 & 0xF8])
    else:
        rgb = bytes.fromhex(default3)
    return b'\xff' + rgb[::-1], False               # u32 0xRRGGBBFF, little-endian


# Bowguns: Tri builds one from a frame (kind 11), a barrel (12) and a stock (13). A frame + barrel + stock of the same
# monster's series becomes that series' first bowgun in 3U (kind, id); frame upgrade levels are refunded (zenny and
# materials, data/bowguns.json from tools/gen_bowgun_tables.py). Parts not in such a set do not convert: what making
# them (and upgrading a frame) cost in Tri is refunded.
BOWGUN_SERIES = {   # series: ({frame ids}, {barrel ids}, {stock ids}, 3U (kind, id))
    'Royal Launcher': ({4}, {5}, {5}, (13, 22)),
    'Thundacrus': ({6}, {7, 8}, {6, 7}, (13, 60)),
    'Rathling Gun': ({7}, {9, 10}, {8, 9}, (13, 65)),
    'Tropeco Gun': ({11}, {13}, {12}, (11, 27)),
    'Diablazooka': ({12}, {14}, {13}, (11, 48)),
    'Chaos Wing': ({14}, {15}, {15}, (11, 77)),
    'Jhen Cannon': ({15}, {16}, {16}, (11, 65)),
    'Aquamatic': ({17, 18}, {4, 17, 18}, {4, 17, 18}, (11, 85)),
    'Vulcannon': ({19}, {19}, {19}, (11, 68)),
}
_BG = load_json('bowguns.json')
BOWGUN_DATA, BOWGUN_MAKE = _BG['frame_upgrades'], _BG['make_cost']

# Tri skin: average colour of the 4 skin textures the Tri slider blends (files/08/skin/m_skin.tpl, f_skin.tpl,
# images 0-3, darkest -> lightest), by sex (0 male, 1 female). 3U multiplies its skin texture by the colour stored at
# block 0x73E0 (new hunter: white = texture unchanged), so the Tri tone is written as its ratio to the lightest tone.
TRI_SKIN = {0: [(0x27, 0x19, 0x16), (0x6D, 0x3C, 0x2A), (0xA0, 0x68, 0x3F), (0xAD, 0x85, 0x69)],
            1: [(0x2D, 0x21, 0x1A), (0x94, 0x59, 0x38), (0x9C, 0x68, 0x40), (0xA3, 0x77, 0x5C)]}

# 3U "[Canteen]" quest -> (same quest in Tri: same objective, client and description; ingredient flag the game sets
# on clear, category)
# (11314 "[Canteen] Grab a Gobul!" is NOT Tri's "[Advanced] Grab a Gobul": 3U rewrote the description; the Tri quest's
#  own text is 3U 11625, mapped in tools/build_maps.py)
CANTEEN = {11107: ((1002, 10011, 15012), 0x2E8, 'Fish')}    # [Canteen] The Fisher King = Goldenfish Opportunity / Fine Kettle of Fish
CANTEEN_SRC = {q for srcs, _, _ in CANTEEN.values() for q in srcs}
# canteen levels the game gives by TALKING (not by quests), from the talk records of the Itinerant Cook (USA
# 0xb8b42e, 3G 0xb81416), the farm villager (0xb8cafa.., 3G 0xb82ae2..) and the drinks (0xb8ec6a, 3G 0xb84c52):
# (story flags the record needs, flag the talk sets, ingredient flag the game's setter 0x6013DC then sets, what).
# In order: a record may need the previous one. Fish 0x2FC, grain 0x2FD and dairy 0x2FE are not talks: they are Moga
# village improvements bought from the Chief's Son with resource points and materials (offer table USA 0xb9ac68,
# costs 0xb9aa86, list 0x5d6ae4, purchase 0x5ca728; offered from village phase 0x10 / 0x1F / 0x12 after his talks
# 0x32A / 0x32C / 0x32B). Tri has no such purchase, so they are left to the game, as are the [Canteen] quests (never
# marked cleared unless cleared in Tri: CANTEEN).
CANTEEN_TALK = [((0x1D,), 0x2FB, 0x2EA, 'grain ingredients +1 level (Itinerant Cook)'),
                ((0x23,), 0x2FF, 0x2EB, 'grain ingredients +1 level (Itinerant Cook)'),
                ((0x1F,), 0x2F8, 0x2ED, 'vegetable ingredients +1 level (Rapscallions, farm)'),
                ((0x28, 0x2F8), 0x2F9, 0x2EE, 'vegetable ingredients +1 level (Fatty Tomatoes, farm)'),
                ((0x48, 0x2F9), 0x2FA, 0x2EF, 'vegetable ingredients +1 level (King Truffles, farm)'),
                ((0x64,), 0x1F5, 0x2F3, 'drinks unlocked')]


def quest_name(q, tri=False):
    table = M['tri_quest_names'] if tri else M['u3_quest_names']
    return table.get(str(q), {}).get('eng') or str(q)


def map_item(i):
    return M['items'].get(str(i))


def convert(tri_path, slot=0, hr=None, rep=None, story=True, port='auto', name=None, progress=None, engines=None,
            target='us', channels=None):
    """port='auto': the Tanzia key quests needed to reach your Tri progress are marked cleared and the port story and
    HR advance; port='manual': every quest cleared in Tri stays cleared, but the port story starts over and the urgent
    quests must be cleared again to raise HR (the remaining key quests are done rank by rank).
    engines = (story module, awards module) replaces the built-in ones (used by the tests).
    channels = the 4 random channels of the new hunter (its charm table); None = random ones on a full table, like a
    hunter made in the game. The Tri talismans are made legal for that table."""
    assert port in MODES
    step = progress or (lambda msg: None)
    rep = rep or Report()
    save = trisave.read(tri_path)
    if not save['checksum_ok']:
        rep.deep.append('The Tri save checksum does not match: the file may already be damaged.')
    t = trisave.slot(save, slot)
    u = U3()
    if engines:
        st, aw = engines
    else:
        from . import story as st
        from . import awards as aw

    # ---------------- character
    step('Character')
    u.u8(4, t['sex'])
    u.u8(5, t['face'])
    u.u8(6, t['hair'])
    new_name = (name or '').strip() or t['name']
    err = name_error(new_name, target)
    if err:
        raise ValueError(err + ('' if name else ' (Tri name: ' + t['name'] + ')'))
    u.set_name(new_name)
    if new_name != t['name']:
        rep.info.append(f"Name changed: {t['name']} -> {new_name}")
    u.u32(0x20, t['hair_color'])                 # same 0xRRGGBBAA value, 3U stores it little-endian
    u.u8(0xAB, t['voice'])
    u.u32(0x24, min(max(t['zenny'], 0), U3_ZENNY_MAX))
    u.u32(0x28, t['playtime'])
    u.u32(0x5B2C, max(t['res_points'], 0))
    channels = list(channels) if channels else charms.random_channels()
    for k, v in enumerate(channels):
        u.u16(RNG_CHANNELS + 2 * k, v)
    legal = charms.Legalizer(channels[1])
    charms_fixed = []
    rep.info.append(f"Hunter: {t['name']} (Tri HR {t['hr']}), {t['zenny']}z, "
                    f"{t['playtime'] // 3600} h {t['playtime'] % 3600 // 60} min")
    # HR points: the 3U points of the rank Tri's points give, with the same share towards the next rank (3U needs
    # more points per rank). They count in 3U once HR can rise past the port urgent quests (story flag 731).
    if t['hr'] and t['hrp'] > 0:
        pts, tri_rank = hrpoints.tri_to_u3(t['hrp'])
        u.u32(HR_POINTS, pts)
        rep.info.append(f'HR points: Tri {t["hrp"]} (HR {tri_rank}) -> 3U {pts}, the points of the same HR in 3U. '
                        'Up to HR 8, 3U raises HR only with the port urgent quests: the points count from then on.')
        if (pts - 1) // 20000:
            rep.info.append(f'HR points: the Felyne in Port Tanzia gives a present every 20000 points, so '
                            f'{(pts - 1) // 20000} presents are waiting for you there, as for a 3U hunter with '
                            'these points.')
    # innerwear colour: Tri 0x39BC RGBA -> 3U "Clothing Color" block 0x5768 (same 0xRRGGBBAA value)
    u.u32(0x5768 + 4, t['inner_color'])
    # skin: Tri blends 4 skin textures with a slider tone = face_type + eye/100 (0 darkest .. 3 lightest); 3U tints
    # its skin texture with a colour (block 0x73E0). Approximation: tint = Tri tone / Tri lightest tone, per channel.
    tone = min(max(t['face_type'] + t['face_eye'] / 100, 0), 3)
    k = min(int(tone), 2)
    ramp = TRI_SKIN[1 if t['sex'] else 0]
    a, b, top = ramp[k], ramp[k + 1], ramp[3]
    rgb = [min(255, round((a[j] + (b[j] - a[j]) * (tone - k)) * 255 / top[j])) for j in range(3)]
    u.u32(0x73E0 + 4, rgb[0] << 24 | rgb[1] << 16 | rgb[2] << 8 | 0xFF)
    rep.approx.append('Looks: sex, face, hair, hair colour, voice and clothing colour copied; skin colour converted '
                      'approximately (Tri uses a skin slider, 3U a free colour). Tri\'s eye colour and face paint have no '
                      '3U equivalent (3U eyes come with the face, 3U features are light make-up drawn on each face): '
                      '3U default, you can pick features in game.')

    # ---------------- Poogie: same 8 costumes in the same order in both games. Costumes 3-7 are unlocked by Tri
    # progress flags 0x46-0x4A (bought once from the barter shop / one talk) and by 3U story flags 0x78-0x7C
    # (costume menu 0x5E3614, table 0xC06CA0). Worn costume: Tri 0x483B -> 3U block 0x5EC3; name: Tri 0x483A ->
    # 3U block 0x5EC2, same name list (GUI NameList) except 3 empty 3U entries at 50-52.
    step('Poogie')
    got = [k for k in range(3, 8) if 0x46 + k - 3 in t['progress']]
    for k in got:
        u.set_story_flag(0x78 + k - 3)
    dress = t['pig_dress'] if t['pig_dress'] < 3 or t['pig_dress'] in got else 0
    u.u8(0x5EC3 + 4, dress)
    pn = t['pig_name']
    if pn < 100:
        u.u8(0x5EC2 + 4, pn if pn < 50 else pn + 3)
    rep.info.append(f'Poogie: name and costume copied ({len(got)} of the 5 unlockable costumes owned).')

    # ---------------- items (pouches + box -> 3U box)
    step('Items')
    totals = OrderedDict()
    lost_items = OrderedDict()
    approx_used = OrderedDict()             # Tri item id -> how many became a different 3U item
    variants = OrderedDict()                # (Tri colour-version weapon, 3U weapon) -> count
    for src in (t['pouch_blade'], t['pouch_gunner'], t['box']):
        for it, c in src:
            j = map_item(it)
            if j:
                totals[j] = totals.get(j, 0) + c
                if str(it) in APPROX:
                    approx_used[it] = approx_used.get(it, 0) + c
            else:
                lost_items[it] = lost_items.get(it, 0) + c

    # ---------------- farm requests and Hunting Fleet voyages under way (same records in both games: farmfleet.py)
    ff_items, ff_refund, ff_notes = farmfleet.convert(t['raw'], u.d, map_item, tri_item_name)
    for it, c in ff_items.items():
        j = map_item(it)
        if j:
            totals[j] = totals.get(j, 0) + c
            if str(it) in APPROX:
                approx_used[it] = approx_used.get(it, 0) + c
        else:
            lost_items[it] = lost_items.get(it, 0) + c
    if ff_refund:
        u.u32(0x5B2C, min(u.u32(0x5B2C) + ff_refund, U3_ZENNY_MAX))
    if ff_notes:
        rep.info.append('Farm requests and Hunting Fleet carried over as they are in Tri: ' + '; '.join(ff_notes) + '.')

    # ---------------- equipment
    step('Equipment')
    eq_records, lost_eq = [], []
    deco_items = OrderedDict()
    tri_to_u3_idx = {}

    deco_back = deco_out = 0

    def u3_deco(tri_deco_id):
        """3U jewel id (row of the 3U jewel table) for a Tri jewel, None if 3U has no such jewel (reported)."""
        j = M['decos'].get(str(tri_deco_id))
        if j and M['u3_deco_table'].get(str(j)):
            if str(615 + tri_deco_id) in APPROX:
                approx_used[615 + tri_deco_id] = approx_used.get(615 + tri_deco_id, 0) + 1
            return j
        lost_items[615 + tri_deco_id] = lost_items.get(615 + tri_deco_id, 0) + 1   # sold with the other items
        return None

    def to_box(j):
        item = M['u3_deco_table'][str(j)][0]
        deco_items[item] = deco_items.get(item, 0) + 1

    def jewels_to_box(tri_decos):
        """Jewels of a Tri piece that does not become a 3U piece: to the box (3U lacks some: sold)."""
        nonlocal deco_out
        for d in tri_decos:
            if d and (j := u3_deco(d)) is not None:
                to_box(j)
                deco_out += 1

    def charm_text(c):
        sk = [f"{N['u3_skills'][c[k]]} {c[k + 1]:+d}" for k in (2, 4) if c[k]]
        return f"{u3_equip_name(6, c[0])} ({c[1]} slot{'' if c[1] == 1 else 's'}{', ' if sk else ''}{', '.join(sk)})"

    def fix_charm(c):
        """The talisman as 3U can give it to this hunter: unchanged if its charm table can produce it, else the
        closest one the table can produce (charms.Legalizer)."""
        c = tuple(c)
        f = legal.fix(c)
        if f != c:
            gone = [N['u3_skills'][c[k]] for k in (2, 4) if c[k] and c[k] not in (f[2], f[4])]
            why = f"; {', '.join(gone)} cannot be on a 3U talisman like this one" if gone else ''
            charms_fixed.append(f'{charm_text(c)} -> {charm_text(f)}{why}.')
        return f

    def socket(tri_decos, slots, piece):
        """Puts the Tri jewels back into a 3U piece with `slots` slots, as the smithy does (0x8958ec): a jewel goes
        into the first empty entry if the slots still free (sum of the sizes already in) are enough; size 0 or >3
        counts as 1. Jewels that do not fit go to the box. Returns the 3 jewel ids of the record."""
        nonlocal deco_back, deco_out
        ids, used = [], 0
        for d in tri_decos:
            if not d:
                continue
            j = u3_deco(d)
            if j is None:
                continue
            size = M['u3_deco_table'][str(j)][1]
            size = 1 if size == 0 or size > 3 else size
            if len(ids) < slots and used + size <= slots:
                ids.append(j)
                used += size
                deco_back += 1
            else:
                to_box(j)
                deco_out += 1
                rep.approx.append(f'{tri_item_name(615 + d)} does not fit in {piece} in 3U ({slots} slot'
                                  f'{"" if slots == 1 else "s"}, {slots - used} free): put in the box.')
        return (ids + [0, 0, 0])[:3]

    # bowgun sets: frame + barrel + stock of one series; the worn parts are used first
    worn = set(t['worn_box'][:3])
    parts = {}
    for idx, e in t['equip_box']:
        for ser, ids in BOWGUN_SERIES.items():
            if e['kind'] in (11, 12, 13) and e['id'] in ids[e['kind'] - 11]:
                parts.setdefault((ser, e['kind']), []).append((idx not in worn, idx, e))
    gun_sets = {}                    # frame box index -> (series, frame, barrel and stock records)
    gun_used = set()
    for ser in BOWGUN_SERIES:
        f, b, st_ = (sorted(parts.get((ser, k), []), key=lambda x: x[:2]) for k in (11, 12, 13))
        for fr, ba, sk in zip(f, b, st_):
            gun_sets[fr[1]] = (ser, fr[2], ba[2], sk[2])
            gun_used |= {fr[1], ba[1], sk[1]}
    refund_z, refund_items, gun_lost_mats = 0, OrderedDict(), OrderedDict()
    gun_parts_refunded = []

    def gun_refund(frame_id, lv, make=None):
        """Adds to the refund the levels 1..lv of frame `frame_id` and, with make=(kind, id), the making cost of a
        part. Returns False when the part has no make recipe in Tri (never paid for)."""
        nonlocal refund_z
        costs = []
        if make:
            mc = BOWGUN_MAKE.get(str(make[0]), {}).get(str(make[1]))
            if mc is None:
                return False
            costs.append(mc)
        if frame_id is not None:
            costs += [c for n in range(1, lv + 1) if (c := BOWGUN_DATA.get(str(frame_id), {}).get('levels', {})
                                                          .get(str(n)))]
        for c in costs:
            refund_z += c['zenny']
            for it, n_ in c['mats']:
                j = map_item(it)
                if j:
                    refund_items[j] = refund_items.get(j, 0) + n_
                    if str(it) in APPROX:
                        approx_used[it] = approx_used.get(it, 0) + n_
                else:
                    gun_lost_mats[it] = gun_lost_mats.get(it, 0) + n_
        return True

    eq_refunded = []

    def forge_refund(k, i):
        """Adds to the refund what Tri piece (k, i) cost at the Tri smithy / shop; False if it was never sold or made
        there (nothing was paid for it)."""
        nonlocal refund_z
        c = TRI_FORGE.get(str(k), {}).get(str(i))
        if c is None:
            return False
        refund_z += c['zenny']
        for it, n_ in c['mats']:
            j = map_item(it)
            if j:
                refund_items[j] = refund_items.get(j, 0) + n_
                if str(it) in APPROX:
                    approx_used[it] = approx_used.get(it, 0) + n_
            else:
                gun_lost_mats[it] = gun_lost_mats.get(it, 0) + n_
        return True

    def drop_piece(k, i, why=''):
        """A Tri weapon / armour piece with no 3U piece: its cost is refunded when Tri sold or made it."""
        if forge_refund(k, i):
            eq_refunded.append(tri_equip_name(k, i) + why)
        else:
            lost_eq.append(tri_equip_name(k, i) + why + ' (never sold or made at the Tri smithy: nothing to refund)')

    levels_kept, dyes_kept, dyes_lost = 0, 0, []
    equip_approx_used = {}
    no_row_why = {}
    armor_z, armor_items = 0, OrderedDict()

    for idx, e in t['equip_box']:
        k, i = e['kind'], e['id']
        hit = M['equip'].get(str(k), {}).get(str(i))
        if not hit and str(i) in EQUIP_APPROX.get(str(k), {}):        # Tri "+" piece: 3U's base piece, same name
            hit = EQUIP_APPROX[str(k)][str(i)]
            equip_approx_used[(tri_equip_name(k, i), u3_equip_name(*hit))] = \
                equip_approx_used.get((tri_equip_name(k, i), u3_equip_name(*hit)), 0) + 1
        if hit and not weapon_row(*hit):             # name only in 3U's list, no weapon data in 3U nor 3G
            no_row_why[idx] = (f' (3U lists the name {u3_equip_name(*hit)!r} but has no weapon data for it, in 3U as in '
                               '3G: the game would show an empty weapon)')
            hit = None
        if idx in gun_used and idx not in gun_sets:
            continue                                 # barrel / stock of a converted set
        if idx in gun_sets:
            ser, fr, ba_, sk_ = gun_sets[idx]
            kind3, id3 = BOWGUN_SERIES[ser][3]
            lv = fr['slots']                         # frame level (_EQUIP byte 1)
            gun_refund(fr['id'], lv)
            rep.info.append(f'Bowgun: {ser} (frame {tri_equip_name(11, fr["id"])} Lv{lv + 1}) -> '
                            f'{u3_equip_name(kind3, id3)} in 3U' + (f', {lv} frame upgrade(s) refunded' if lv else '')
                            + '.')
            # the jewels of frame, barrel and stock go into the 3U bowgun's slots; the rest to the box
            decos = socket(fr['sk'] + ba_['sk'] + sk_['sk'], weapon_slot_count(kind3, id3), u3_equip_name(kind3, id3))
            tri_to_u3_idx[idx] = len(eq_records)
            eq_records.append(U3.pack_equip(kind3, id3, decos=decos))
            continue
        if k == 6:                                   # talisman: slots in the record itself (byte 1)
            slots = min(e['slots'], 3)
            skills = []
            for n, s in enumerate(e['sk'][slots:slots + 2]):
                raw = (e['lv'] >> (8 * n)) & 0xFF
                if s and raw:
                    us = M['skills'].get(str(s))
                    if us is None:
                        rep.lost.append(f'Talisman skill with no 3U equivalent: {N["tri_skills"][s]}')
                        continue
                    skills += [us, raw - 10]
            skills = (skills + [0, 0, 0, 0])[:4]
            if not hit:
                for d in e['sk'][:slots]:
                    if d and u3_deco(d) is not None:
                        to_box(M['decos'][str(d)])
                        deco_out += 1
                lost_eq.append(tri_equip_name(k, i))
                continue
            tri_slots = slots
            tid, slots, *skills = fix_charm((hit[1], slots, *skills))
            # every jewel of the Tri talisman (its own slot count): those the legal 3U talisman has no room for go to
            # the box
            decos = socket(e['sk'][:tri_slots], slots, u3_equip_name(6, tid))
            rec = U3.pack_equip(6, tid, slots, skills, decos)
        elif 1 <= k <= 5:                            # armour: slots from the 3U armour data
            if not hit:
                jewels_to_box(e['sk'])
                drop_piece(k, i)
                continue
            sl = ARMOR_SLOTS.get(str(hit[0]), [])
            slots = sl[hit[1]] if hit[1] < len(sl) else 0
            decos = socket(e['sk'], slots, u3_equip_name(*hit))
            lv = e['slots']                          # armour level (byte 1 in both games, 0 = level 1)
            top = ARMOR_LV['u3_max'][str(hit[0])][hit[1]] - 1
            if lv > top:                             # more levels than the 3U piece has: those are refunded
                back, mats = 0, OrderedDict()
                for n in range(top + 1, lv + 1):
                    z_, ms = ARMOR_LV['refund'][str(k)][str(i)].get(str(n), (0, ()))
                    back += z_
                    for it, c in ms:
                        j = map_item(it)
                        if j:
                            armor_items[j] = armor_items.get(j, 0) + c
                            mats[it] = mats.get(it, 0) + c
                            if str(it) in APPROX:
                                approx_used[it] = approx_used.get(it, 0) + c
                        else:                        # sold with the other items
                            lost_items[it] = lost_items.get(it, 0) + c
                armor_z += back
                rep.approx.append(f'{tri_equip_name(k, i)} Lv{lv + 1}: the 3U piece stops at Lv{top + 1}. The upgrades '
                                  f'above it are refunded: {back}z, '
                                  + ', '.join(f'{tri_item_name(it)} x{c}' for it, c in mats.items()) + '.')
                lv = top
            levels_kept += lv > 0
            dye, dye_lost = armor_dye(k, i, e['lv'], *hit)
            dyes_kept += any(dye)
            if dye_lost:
                dyes_lost.append(tri_equip_name(k, i))
            rec = U3.pack_equip(hit[0], hit[1], lv, decos=decos, dye=dye)
        elif k in (11, 12, 13):                      # bowgun part not in a set: refund what it cost
            nm = tri_equip_name(k, i) + ' ' + ('frame', 'barrel', 'stock')[k - 11]
            jewels_to_box(e['sk'])
            if gun_refund(i if k == 11 else None, e['slots'] if k == 11 else 0, make=(k, i)):
                gun_parts_refunded.append(nm + (f' Lv{e["slots"] + 1}' if k == 11 and e['slots'] else ''))
            else:
                lost_eq.append(nm + ' (bowgun part not in a set of one monster, not made at the Tri smithy: '
                               'nothing to refund)')
            continue
        else:                                        # weapons
            if not hit:
                jewels_to_box(e['sk'])
                drop_piece(k, i, no_row_why.get(idx, ''))
                continue
            if COLOUR_VARIANT.search(tri_equip_name(k, i)) and not COLOUR_VARIANT.search(u3_equip_name(*hit)):
                variants[(tri_equip_name(k, i), u3_equip_name(*hit))] = \
                    variants.get((tri_equip_name(k, i), u3_equip_name(*hit)), 0) + 1
            # Tri weapons have jewel slots too: back into the 3U weapon's slots, as for armour; the rest to the box
            decos = socket(e['sk'], weapon_slot_count(*hit), u3_equip_name(*hit))
            rec = U3.pack_equip(hit[0], hit[1], decos=decos)
        tri_to_u3_idx[idx] = len(eq_records)
        eq_records.append(rec)

    if len(eq_records) > 1000:
        rep.deep.append(f'{len(eq_records)} pieces of equipment: the 3U box holds 1000, the rest is lost.')
        eq_records = eq_records[:1000]
    bad = [r for r in eq_records if not weapon_row(r[0], struct.unpack_from('<H', r, 2)[0])]
    assert not bad, 'weapon with no 3U data row: %r' % bad      # never written: such pieces are dropped above
    for n, rec in enumerate(eq_records):
        u.set_equip(n, rec)
        u.mark_seen(rec[0], struct.unpack_from('<H', rec, 2)[0])

    if equip_approx_used:
        rep.approx.append('Tri "+" pieces 3U does not have: you get 3U\'s base piece with the same name (3U has no "+" '
                          'version of them): ' + '; '.join(f'{a} -> {b}' + (f' (x{c})' if c > 1 else '')
                                                         for (a, b), c in equip_approx_used.items()) + '.')
    if variants:
        rep.approx.append('Weapons: the colour versions of Tri\'s online event weapons ((R), (Y), (B), (P), (G)) were '
                          'separate weapons with their own attack, affinity or element; 3U has one version of each, '
                          'with 3U\'s own values. Your Tri versions became that one: '
                          + '; '.join(f'{a} -> {b}' + (f' (x{c})' if c > 1 else '') for (a, b), c in variants.items())
                          + '.')
    if approx_used:
        rep.approx.append('Items 3U does not have exactly, replaced by the closest 3U item (also when socketed):')
        rep.approx.extend(f'  {APPROX[str(it)]} (x{c}).' for it, c in approx_used.items())
    if charms_fixed:
        rep.approx.append(f'Talismans: {len(charms_fixed)} Tri talismans cannot come out of 3U for this hunter (3U makes '
                          'talismans with other rules and other point limits, and each hunter has a charm table). '
                          'Each became the closest talisman 3U can make for this hunter:')
        rep.approx.extend('  ' + x for x in charms_fixed)
    rep.info.append('Charm table: a random one of the 12 full tables, as for a hunter made in the game; every '
                    'talisman carried over is one this table can produce.')

    # equipment sets are not carried over (user choice 2026-12-30): every 3U set is empty, with the default name
    # a hunter made in the game has ("Set 1".., 3G "セット1"..: region3g translates them)
    u.myset_names()
    n_sets = sum(ms[0] != 0xFFFF for ms in t['my_sets']) + sum(g[0] != 0xFFFF for g in t['gun_sets'])
    if n_sets:
        rep.lost.append(f'Equipment sets: the {n_sets} set{"s" if n_sets > 1 else ""} saved in Tri {"are" if n_sets > 1 else "is"} '
                        'not carried over (the pieces are all in the 3U box): register them again in 3U.')

    # equipment ever obtained / seen at the smithy (same bits in both games: bit0 obtained, bit1 seen in lists)
    carried = 0
    for k in range(1, 16):
        for i in range(max(TRI_EQ_BASE[k + 1] - TRI_EQ_BASE[k], 0)):
            fl = t['equip_flags'][TRI_EQ_BASE[k] + i] & 3
            hit = M['equip'].get(str(k), {}).get(str(i)) if fl else None
            if hit and 1 <= hit[0] < len(SEEN_BASE) and hit[1]:
                u.d[EQUIP_SEEN + SEEN_BASE[hit[0]] + hit[1]] |= fl
                carried += 1
    rep.info.append(f'Equipment log: {carried} pieces obtained or seen at the smithy in Tri marked in 3U.')

    # worn gear: Tri worn_box = weapon, part, part, 6 armour (kinds 1..6)
    tw = t['worn_box']
    order = [tw[0]] + tw[3:9]               # weapon, body, arms, waist, legs, head, talisman
    for s, bi in enumerate(order):
        n = tri_to_u3_idx.get(bi) if bi != 0xFFFF else None
        if n is None:
            if s == 0:
                for m_, rec in enumerate(eq_records):          # no 3U weapon: wear the first weapon in the box
                    if rec[0] >= 7:
                        n = m_
                        rep.deep.append('The weapon worn in Tri does not exist in 3U: you are wearing '
                                        f'{u3_equip_name(rec[0], struct.unpack_from("<H", rec, 2)[0])}.')
                        break
            if n is None:
                u.set_worn(s, U3.pack_equip(6 if s == 6 else (s if s else 0), 0), 0xFFFF)
                continue
        u.set_worn(s, eq_records[n], n)

    if levels_kept:
        rep.info.append(f'{levels_kept} upgraded armour pieces keep their Tri level (defence follows the 3U values).')
    if dyes_kept:
        rep.info.append(f'{dyes_kept} armour pieces that can be recoloured keep their Tri colour.')
    if dyes_lost:
        rep.lost.append('Colour of armour pieces that cannot be recoloured in 3U: ' + ', '.join(dyes_lost) + '.')
    if armor_z or armor_items:
        u.u32(0x24, min(u.u32(0x24) + armor_z, U3_ZENNY_MAX))
        for it, c in armor_items.items():
            totals[it] = totals.get(it, 0) + c
    # what both games note when a piece is filed (Tri equip_record_register, 3U 0x999a48; same flag numbers): long
    # sword, switch axe, recolourable armour (opens the recolour option), awakened dye weapon
    for fl in (14, 15, 16, 17):
        if fl in t['progress']:
            u.set_story_flag(fl)
    if any(r[0] <= 5 and r[4] for r in eq_records):
        u.set_story_flag(16)

    if refund_z or refund_items:            # frame upgrades of converted bowguns: zenny and materials back
        z = u.u32(0x24)
        u.u32(0x24, min(z + refund_z, U3_ZENNY_MAX))
        for it, c in refund_items.items():
            totals[it] = totals.get(it, 0) + c
        if gun_parts_refunded:
            rep.approx.append(f'{len(gun_parts_refunded)} bowgun parts not in a frame + barrel + stock set of one '
                              'monster do not exist in 3U: what they cost in Tri is refunded ('
                              + ', '.join(gun_parts_refunded) + ').')
        if eq_refunded:
            rep.approx.append(f'{len(eq_refunded)} pieces with no 3U equivalent: what they cost at the Tri smithy or shop '
                              '(making or the cheapest upgrade path, not armour upgrade levels) is refunded: '
                              + ', '.join(eq_refunded) + '.')
        rep.info.append(f'Refund: {refund_z}z and {sum(refund_items.values())} materials put in the box (frame upgrades '
                        'of the converted bowguns, making + upgrades of the other bowgun parts, cost of the pieces 3U '
                        'does not have).')
    for it, c in gun_lost_mats.items():      # sold with the other items
        lost_items[it] = lost_items.get(it, 0) + c

    for it, c in deco_items.items():        # jewels taken out of the armour go to the box
        totals[it] = totals.get(it, 0) + c
    if deco_back:
        rep.info.append(f'{deco_back} socketed jewels put back into the same pieces in 3U.')
    if deco_out:
        rep.approx.append(f'{deco_out} socketed jewels did not fit the 3U pieces (or were on pieces 3U does not have) '
                          'and were put in the box: socket '
                          'them again at the smithy.')

    rows = []
    for it, c in totals.items():
        while c > 0:
            rows.append((it, min(c, U3_STACK)))
            c -= U3_STACK
    if len(rows) > 1000:
        rep.deep.append(f'The items take {len(rows)} box slots: the 3U box has 1000, the last ones are lost.')
        rows = rows[:1000]
    u.set_item_table(0x18C, 1000, rows)
    # no 3U item: sold at the Tri sell price; the ones Tri gives no price (tickets, special items) are simply lost
    price = lambda it: TRI_SELL[it] if 0 <= it < len(TRI_SELL) else 0
    sellable = {it: c for it, c in lost_items.items() if price(it)}
    priceless = {it: c for it, c in lost_items.items() if not price(it)}
    sold_z = sum(TRI_SELL[it] * c for it, c in sellable.items())
    if sellable:
        u.u32(0x24, min(u.u32(0x24) + sold_z, U3_ZENNY_MAX))
        rep.approx.append(f'Items with no 3U equivalent were sold at their Tri price: +{sold_z}z ('
                          + ', '.join(f'{tri_item_name(it)} x{c} = {TRI_SELL[it] * c}z'
                                      for it, c in sellable.items()) + ').')
    if priceless:
        rep.lost.append('Items with no 3U equivalent and no sell price in Tri (they cannot be sold there either): '
                        + ', '.join(f'{tri_item_name(it)} x{c}' for it, c in priceless.items()) + '.')
    for nm in lost_eq:
        rep.lost.append(f'Equipment with no 3U equivalent: {nm}')
    rep.info.append(f'Item box: {len(rows)} slots; equipment: {len(eq_records)} pieces')

    rep.info.append('Weapon usage: the Tri save does not record it (no per-weapon counters), so it starts at zero '
                    'in 3U.')
    rep.info.append(f'Resource points copied ({max(t["res_points"], 0)}). Tri\'s Argosy barters are immediate (nothing '
                    'under way to carry over); the 3U Argosy (stopovers, Commodities) starts as for a new 3U hunter.')

    # ---------------- hunting records
    step('Hunting log')
    mon = {int(k): v for k, v in M['monsters'].items()}
    mon.update(TRI_UNNAMED_MON)
    for tid in BNAHABRA_TRI:
        mon[tid] = BNAHABRA
    kills, caps = OrderedDict(), OrderedDict()
    for tid, uid in sorted(mon.items()):
        if tid >= TRI_N_COUNT or uid >= N_MON:
            continue
        kills[uid] = kills.get(uid, 0) + t['count_a'][tid]
        caps[uid] = caps.get(uid, 0) + t['count_b'][tid]
    for uid in kills:
        u.u16(KILLS + 2 * uid, min(kills[uid], 9999))
        u.u16(CAPTURES + 2 * uid, min(caps[uid], 9999))
    bn = sum(t['count_a'][i] for i in BNAHABRA_TRI)
    if bn > 9999:
        rep.approx.append(f'Bnahabra: Tri shows {bn} kills (the sum of its four Bnahabra counters); 3U counts every '
                          'Bnahabra in one counter, which stops at 9999.')
    clamped = []
    merged = {}                       # 3U monster -> (smallest, largest) of the Tri entries that go to it (Bnahabra)
    for tid, uid in sorted(mon.items()):
        if tid >= len(t['sizes']) or uid >= N_MON:
            continue
        lo, hi = t['sizes'][tid]
        if lo or hi:
            plo, phi = merged.get(uid, (0, 0))
            merged[uid] = (min(x for x in (plo, lo) if x) if (plo or lo) else 0, max(phi, hi))
    for uid, (lo, hi) in sorted(merged.items()):
        span = U3_SIZES.get(uid)
        if span:
            # a size no 3U monster can have (no quest or Moga Woods monster reaches it) becomes the nearest one
            nlo, nhi = (min(max(v, span[0]), span[1]) if v else 0 for v in (lo, hi))
            if (nlo, nhi) != (lo, hi):
                clamped.append(f'{MONSTER_NAMES[uid]} {lo}-{hi}% -> {nlo}-{nhi}% (3U: {span[0]}-{span[1]}%)')
            lo, hi = nlo, nhi
        u.u16(SIZES + 4 * uid, lo)
        u.u16(SIZES + 4 * uid + 2, hi)
    if clamped:
        rep.approx.append('Monster sizes 3U cannot give (no 3U quest or Moga Woods monster can be that small or that '
                          'large) set to the nearest size it can: ' + '; '.join(clamped) + '.')
    rep.info.append('Monster kills, captures and smallest/largest sizes copied into the 3U hunting log (3U crown '
                    'thresholds may differ from Tri\'s).')

    # ---------------- quests
    step('Quests')
    bits = {q: i for i, q in enumerate(M['u3_quest_bits']) if q}
    set_q, unmapped, held, other_hub = [], [], [], []
    for q in t['quests_done']:
        nm = quest_name(q, tri=True)
        targets = M['quests'].get(str(q))
        village = q < 9000
        if q in range(9000, 10000):
            rep.lost.append(f'Tri arena quest cleared (no 3U equivalent): {nm}')
            continue
        same = [x for x in targets or [] if (x < 10000) == village]
        if not same:
            if q not in CANTEEN_SRC:
                if targets:               # the same quest exists in 3U, but in the other hub: a different quest there
                    other_hub.append(f'{nm} (3U: {"port" if village else "village"} quest)')
                else:
                    unmapped.append(nm)
            continue
        x = next((y for y in same if 12000 <= y < 13000), same[0])
        if port == 'manual' and x in PORT_KEYS and 12000 <= x < 13000:   # urgents: HR only rises by clearing them
            held.append(x)
            continue
        if x in bits:
            u.set_quest_clear(bits[x])
            set_q.append(x)
    if unmapped:
        rep.lost.append(f'{len(unmapped)} quests cleared in Tri do not exist in 3U (mostly Loc Lac online quests): '
                        + ', '.join(unmapped))
    if other_hub:
        rep.lost.append(f'{len(other_hub)} quests cleared in Tri exist in 3U only in the other hub (Tri village or online '
                        'quest that 3U has as a port or village quest, a separate quest with its own story place): not '
                        'marked cleared, play them there: ' + ', '.join(other_hub))
    rep.info.append(f'Quests marked as cleared in 3U: {len(set_q)}')

    # ---------------- canteen: 3U raises each ingredient category by story flags (setter 0x6013DC). One of the
    # "[Canteen]" quests is the same quest as Tri ones (same client and text, different title): mark it cleared and
    # raise the level the game gives for them. Tri's single kitchen tier (progress 0x23/0x28) has no 3U counterpart;
    # the talk-driven levels are set after the story (CANTEEN_TALK).
    step('Canteen')
    done = set(t['quests_done'])
    for x, (srcs, fl, what) in CANTEEN.items():
        hit = [s for s in srcs if s in done]
        if not hit:
            continue
        u.set_quest_clear(bits[x])
        u.set_story_flag(fl)
        rep.info.append(f'Canteen: {quest_name(x)} cleared in 3U (= {quest_name(hit[0], tri=True)} in Tri): '
                        f'{what} ingredients +1 level.')
    rep.approx.append('Tri kitchen tier (village story) has no direct 3U equivalent: 3U canteen levels come from '
                      'talks (converted below when your progress allows them), from [Canteen] quests (not marked '
                      'cleared: play them in 3U) and from three village improvements you buy from the Chief\'s Son '
                      'with resource points and materials (fish, grain and dairy: buy them in 3U).')

    # ---------------- Cha-Cha: Tri and 3U share the same experience curve (levels 1-30 identical; 3U goes on to 50)
    step('Cha-Cha, recipes and logs')
    cha = t['chacha_exp']
    u.u32(0x6F44 + 0xC, cha)
    lv = 1
    while lv < 30 and cha >= CHACHA_CURVE[lv]:
        lv += 1
    rep.info.append(f'Cha-Cha: {cha} experience points copied (level {lv}, same curve in Tri and 3U).')

    # ---------------- combination list: recipes already known (Tri slot 0x3960 bit = recipe known_bit, 3U block
    # 0x5708 bit = recipe bit; recipes matched on both ingredients + result through the item map: data/combos.json)
    combos = load_json('combos.json')
    known = [b for b in t['combos_known'] if str(b) in combos]
    for b in known:
        j = combos[str(b)]
        u.d[0x570C + j // 8] |= 1 << (j % 8)
    rep.info.append(f'Combination list: {len(known)} recipes known in Tri marked as known in 3U '
                    f'({len(t["combos_known"]) - len(known)} with no equivalent).')

    # ---------------- item log ("already seen" items): Tri bit set -> 3U bit set (file 0x60B8, 1533 items)
    seen = 0
    for it in t['items_seen']:
        j = map_item(it)
        if j and j < 0x5FD:
            u.d[ITEM_SEEN + j // 8] |= 1 << (j % 8)
            seen += 1
    for j in list(totals):
        if j < 0x5FD:
            u.d[ITEM_SEEN + j // 8] |= 1 << (j % 8)
    rep.info.append(f'Item log: {seen} items already seen in Tri marked as seen in 3U.')

    # ---------------- story (village + port chains), farm, argosy, Cha-Cha masks and skills
    if story:
        step('Village and port story')
        # farm: Tri and 3U have the same 4 areas (fields, mushrooms, honey, insects) raised by the same Chief's Son
        # requests; Tri progress flags 0x4D-0x56 = 3U unlock flags 0x7F-0x88 (offset 0x32)
        farm_unlocks = [f + 0x32 for f in range(0x4D, 0x57) if f in t['progress']]
        # farm request slots 0x5D/0x5E -> 0x8F/0x90; Cha-Cha masks 0x57-0x5C -> 0x89-0x8E; skills 0x115-0x12B -> 0x20F-0x225
        ship_unlocks = [f + 0x32 for f in (0x5D, 0x5E) if f in t['progress']]
        mask_unlocks = [f + 0x32 for f in range(0x57, 0x5D) if f in t['progress']]
        skill_unlocks = [f + 0xFA for f in range(0x115, 0x12C) if f in t['progress']]
        # Hunting Fleet boat levels: Tri progress flags 0x00-0x05 = the same 3U flags (same boats and levels)
        fleet_unlocks = [f for f in range(0x00, 0x06) if f in t['progress']]
        data, filled, forced = st.run(bytes(u.d), set(set_q), port=(port == 'auto'), intro=INTRO_FLAGS,
                                      unlocks=farm_unlocks + ship_unlocks + mask_unlocks + skill_unlocks
                                      + fleet_unlocks)
        u.d[:] = data
        if fleet_unlocks:
            rep.info.append('Hunting Fleet: boat levels as in Tri ('
                            + ', '.join(f'boat {i + 1} Lv{data[4 + 0x5B46 + 0xC * i] + 1}' for i in range(3)) + ').')
        rep.info.append(f'Farm: request slots as in Tri ({1 + len(ship_unlocks)}). Cha-Cha: {len(mask_unlocks)} masks and '
                        f'{len(skill_unlocks)} skills learned in Tri carried over. Kayamba does not exist in Tri: when '
                        'he joins in the story the game gives him Cha-Cha\'s experience.')
        lvs = list(data[0x5E28:0x5E2C])
        areas = ('fields', 'mushrooms', 'honey', 'insects')
        rep.info.append(f'Farm: {len(farm_unlocks)} Chief\'s Son requests completed in Tri redone in 3U. Levels: Tri '
                        + ', '.join(f'{a} {v}' for a, v in zip(areas, t['farm'])) + ' -> 3U '
                        + ', '.join(f'{a} {v}' for a, v in zip(areas, lvs)) + '.')
        set_q = sorted(set(set_q) | set(filled))
        if filled:
            rep.deep.append(f'Story: to bring the 3U story to the point you reached in Tri, {len(filled)} key quests '
                            'of the story chain that you had not cleared in Tri (or that only exist in 3U) were '
                            'marked as cleared, with no rewards: ' + ', '.join(quest_name(q) for q in filled)
                            + '. You can replay them whenever you like.')
        if forced:
            rep.approx.append(f'Story: {len(forced)} steps that 3U triggers with a talk or an in-quest event were '
                              'marked as already seen.')
        rep.info.append('Story advanced with the game\'s own rules.')
    else:
        for f in INTRO_FLAGS:
            u.set_story_flag(f)
        rep.deep.append('Story not converted (--no-story): the Village Chief\'s opening talks will start.')
    if port == 'manual':
        held = sorted(set(held))
        rep.info.append('Port in manual mode: every quest cleared in Tri stays cleared, including the normal port '
                        'key quests; the Tanzia story starts over and advances by itself with the key quests you '
                        'already have, stopping at the missing ones. Urgent quests must be replayed: in 3U HR only '
                        'rises by clearing them (if they were already cleared, the game would open the next rank '
                        'and leave you at the previous HR).'
                        + (f' Urgent quests cleared in Tri to replay ({len(held)}): '
                           + ', '.join(quest_name(q) for q in held) + '.' if held else ''))

    # ---------------- canteen levels given by talks, now that the story flags are final
    talk_lv = []
    for conds, talk, ing, what in CANTEEN_TALK:
        if all(u.story_flag(f) for f in conds) and not u.story_flag(talk):
            u.set_story_flag(talk)
            u.set_story_flag(ing)
            talk_lv.append(what)
    if talk_lv:
        rep.info.append('Canteen: levels 3U gives by talking, already earned with your progress: '
                        + '; '.join(talk_lv) + '.')

    # ---------------- farm already visited and Poogie already named: without them 3U replays the first farm visit
    # (cutscene) and, at the first touch, the Poogie's first-meeting naming prompt (the converted name is offered).
    # Area entry routine 0x5e6750 (3G: same checks at 0x5de3f4..0x5de4fc): area 0x24 sets 0xA6 once; the Poogie
    # routine opens the naming (0x5cce28) and sets 0x91 when 0x91 is off. Plain flags (no side effects in the unlock helper). Set when the Tri
    # hunter is past the village intro (Tri progress 0x17, which opens the farm and the Poogie in both games).
    if 0x17 in t['progress']:
        for f in (0xA6, 0x91):
            u.set_story_flag(f)
        rep.info.append('Farm and Poogie: the first visit to the farm and the Poogie\'s first meeting (naming) are '
                        'marked as already done (3U would otherwise replay the farm intro and ask for the name again).')

    # ---------------- HR (from the port urgent quests cleared, in order)
    step('Hunter Rank')
    cleared = set(set_q)
    auto_hr = 0
    if port == 'auto' and story and any(x >= 10000 for x in cleared):
        auto_hr = 1
        for q in PORT_URGENT:
            if q in cleared:
                auto_hr += 1
            else:
                break
    new_hr = auto_hr if hr is None else hr
    u.u16(0x5A24, new_hr)
    if t['hr'] > new_hr and port == 'auto':
        rep.deep.append(f'HR: you were HR {t["hr"]} in Tri, you start at HR {new_hr} in 3U. In 3U the rank rises '
                        'with the port urgent quests: an HR higher than the urgent quests cleared could unlock '
                        'quests out of order. Your Tri HR points are carried over (the 3U points of the same HR): once '
                        '3U lets HR rise past HR 8, it goes straight back to the rank they give. You can force an HR '
                        'with --hr, at your own risk.')

    # ---------------- guild card and awards: an award is carried only if 3U has it and 3U's own check confirms it
    step('Guild card and awards')
    ta = aw.tri_awards(t)
    names = aw.A['tri_names']
    cand, no_eq = {}, []
    for i in ta:
        j = aw.A['tri_to_u3'].get(str(i))
        if j is None:
            no_eq.append(names[i])
        else:
            cand[j] = i
    data, granted, failed, (card_ok, titles) = aw.run(bytes(u.d), sorted(cand))
    u.d[:] = data
    rep.info.append(f'Guild card filled in as the game does (name, HR, worn gear, looks, play time, hunting '
                    f'records); {titles} title words unlocked by the 3U rules from the progress carried over (Tri\'s '
                    f'{len(t["titles"])} titles were tied to Tri\'s HR and hunt counts and have no one-to-one 3U '
                    'equivalent).')
    for txt, js in (('Guild card awards carried over (3U has them and its own check confirms the requirements): ',
                     [j for j in granted if j in cand]),
                    ('New guild card awards, given by 3U for the progress carried over: ',
                     [j for j in granted if j not in cand])):
        if js:
            rep.info.append(txt + ', '.join(aw.u3_name(j) for j in js) + '.')
    for j in failed:
        rep.lost.append(f'Tri award "{names[cand[j]]}" not carried over: {aw.why_not(u.d, j)} '
                        f'(3U "{aw.u3_name(j)}": {aw.A["u3_eng"]["desc"][j]})')
    for nm in no_eq:
        rep.lost.append(f'Tri award "{nm}" does not exist in 3U.')
    if not ta:
        rep.info.append('No guild card awards in Tri.')
    return u, rep, t
