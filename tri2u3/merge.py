"""Merge: one NEW hunter that is the sum of several Tri hunters and several MH3 Ultimate / Monster Hunter 3G hunters.

    python -m tri2u3.merge --tri data00[:slot] [--tri ...] --u3 user1 [--u3 ...] --target us|eu|jp
                           --identity N out [--name NAME] [--port auto|manual] [--sum-hr-points] [--sum-companion-exp] [--force]
                           [--report FILE]

Every source file is only read. Each Tri hunter is first converted with the normal converter, each 3G hunter is
brought to the 3U layout (tri2u3.xregion, keeping its own gear); then the hunters are combined field by field:

- identity (name, looks, voice, worn gear, equipment sets, pouches, guild card greeting and log): from the hunter
  chosen with --identity (sources numbered in the order given, Tri first);
- story, Hunter Rank and everything that is a "state" (what the villagers say, voyages under way...): from the most
  advanced hunter (highest HR, then most cleared quests); the unlocks of all of them are added (farm, fleet, Cha-Cha
  masks and skills, Poogie costumes, canteen ingredients, Poogie met / farm visited);
- summed: zenny, play time, resource points (capped at 9,999,999 like the games), monster kills and captures (9,999),
  the two other per-monster counters, weapon use on the guild card;
- smallest / largest size of every monster: the smallest and the largest of all;
- union: quests cleared, combination recipes, item log, equipment register, guild card title words and awards;
- highest: HR points, farm area levels and request slots, fleet boat levels, Cha-Cha and Kayamba experience
  (--sum-hr-points / --sum-companion-exp: the HR points / the companions' experience of all hunters added up instead);
- items: all boxes and the pouches of the other hunters go into one box, same items summed (stacks of 99).
  If the 1000 box slots are not enough, the Account Items (the items that exist only to be sold) are sold, for
  their sell price; if still not enough, every item is cut to at most 6 stacks (594) and the rest is dropped;
- equipment: every piece of every hunter (the chosen hunter's pieces keep their places, so its worn gear and
  equipment sets stay as they are), up to the 1000 places of the equipment box.
Finally the file is made for the chosen game (3G: tri2u3.xregion); gear the target game does not have is taken out.
"""
import argparse
import json
import os
import struct
import sys

from . import charms, hrpoints, story, xregion
from .card import refresh as card_refresh
from .convert import convert, Report, name_error, MODES
from .u3save import (FILE_SIZE, POUCH, POUCH_N, POUCH2, POUCH2_N, BOX, BOX_N, EQBOX, EQBOX_N, NAME, NAME_LEN,
                     CARD, CARD_USAGE_VILLAGE, CARD_USAGE_PORT)
from .datafiles import load_json

B = 4
ITEMS = load_json('u3_items.json')
ACCOUNT = set(ITEMS['account'])
NAMES = load_json('maps.json')['names']
CAP_MONEY = 9_999_999          # zenny and resource points (addClampCounter / addGaugeValue)
CAP_COUNT = 9999               # kills, captures, counters
PLAYTIME_MAX = 0x22550FF
STACK, MAX_STACKS = 99, 6

# file offsets (3U layout)
ZENNY, PLAYTIME = 0x24, 0x28
IDENTITY = [(0x04, 0x20),       # sex, face, hair, name, hair colour, skin (block 0x1C)
            (0x2C, 0xAC - 0x2C),          # worn gear, worn box indices, chosen set, voice, card bytes 0xA6/0xA7
            (POUCH, BOX - POUCH),         # both pouches
            (B + 0x4FA8, 0x56C8 - 0x4FA8),   # 24 equipment sets
            (B + 0x5748, 0x576C - 0x5748),   # guild card looks, features, clothing colour
            (B + 0x5EC2, 2)]              # Poogie name and worn costume
STORY = B + 0x5E46
UNLOCK_FLAGS = (list(range(0x00, 0x06)) + list(range(0x78, 0x7D)) + list(range(0x7F, 0x89)) +
                list(range(0x89, 0x8F)) + [0x8F, 0x90, 0x91, 0xA6, 0x1F5] + list(range(0x20F, 0x226)) +
                list(range(0x2E4, 0x2F7)) + list(range(0x2F8, 0x300)))
UNION = [(B + 0x6E74, 63),          # quest-clear bits (504)
         (B + 0x5708, 0x40),        # combination recipes
         (B + 0x60B4, 0xC8),        # item log
         (B + 0x617C, 0x6E74 - 0x617C),   # equipment register (bytes of flags)
         (B + 0x7478, 0x48),        # guild card title words
         (B + 0x7574, 8),           # awards already announced
         (CARD + 0x7AC, 8)]         # awards earned (guild card)
KILLS, CAPS, SIZES, N_MON = B + 0x576C, B + 0x5818, B + 0x58C4, 86
COUNTERS = [B + 0x5F5A, B + 0x6006]           # two more u16 per-monster arrays (read by 0x5edb40)
RP, RP_TOTAL = B + 0x5B28, B + 0x5B30
FARM, FARM_REQ, FARM_SLOTS = B + 0x5E24, B + 0x5E28, B + 0x5E40
FLEET = B + 0x5B44
COMPANIONS = [(B + 0x6F40, 'Cha-Cha'), (B + 0x7088, 'Kayamba')]   # records of 0x148 bytes, experience u32 at +0xC
COMP_LEN = 0x148
COMP_EXP_MAX = 999999          # cap of the companions' experience adder (3U 0x5ad764, 3G 0x5a508c)
PRESENTS = B + 0x5E22          # presents taken from the Tanzia Felyne (story.companion_exp_flag)
HR = B + 0x5A20
HR_POINTS = B + 0x5A1C       # u32
HR_PRESENTS = B + 0x5E20     # u16: presents for HR points taken


def u16(d, o):
    return struct.unpack_from('<H', d, o)[0]


def u32(d, o):
    return struct.unpack_from('<I', d, o)[0]


def item_name(i):
    L = NAMES['u3_items']
    if i < len(L) and L[i] and 'DUMMY' not in L[i]:
        return L[i]
    return xregion.X['g3_only']['item'].get(str(i), f'item #{i}')


def story_flag(d, i):
    return d[STORY + (i >> 4) * 2 + ((i & 15) >> 3)] >> (i & 7) & 1


def set_story_flag(d, i):
    d[STORY + (i >> 4) * 2 + ((i & 15) >> 3)] |= 1 << (i & 7)


RNG_CHANNELS = 0x56CC          # 4 u16 random channels; channel 1 = the charm table (charms.py)


def channels_of(d):
    return list(struct.unpack_from('<4H', d, RNG_CHANNELS))


def load_sources(tris, u3s, port, progress=None, channels=None):
    """tris = [(path, slot)], u3s = [path]. Returns [dict(label, data (3U layout bytes), game, report)].
    All the Tri hunters are converted with the same random channels (charm table), `channels` if given."""
    out = []
    channels = list(channels) if channels else charms.random_channels()
    for path, slot in tris:
        if progress:
            progress(f'Converting the Tri hunter {os.path.basename(path)} #{slot + 1}')
        u, rep, _ = convert(path, slot, port=port, name='Hunter', target='jp', channels=channels)
        from .trisave import read as tri_read, slot as tri_slot
        t = tri_slot(tri_read(path), slot)
        out.append(dict(label=f'Tri "{t["name"]}" ({os.path.basename(path)}, character {slot + 1})', data=bytes(u.d),
                        game='tri', report=rep, name=t['name'], tri=(path, slot, port)))
    for path in u3s:
        raw = open(path, 'rb').read()
        side = xregion.detect(raw)
        if side == '3g':
            d, _, _ = xregion.translate(raw, name='Hunter', keep_exclusives=True)
            d = bytearray(d)
            d[NAME:NAME + NAME_LEN] = raw[NAME:NAME + NAME_LEN]
            d = bytes(d)
        else:
            d = raw
        nm = raw[NAME:NAME + NAME_LEN].split(b'\0')[0].decode('utf-8', 'replace')
        game = '3U' if side == 'u3' else '3G'
        out.append(dict(label=f'{game} "{nm}" ({os.path.basename(path)})', data=d, game=game.lower(), report=None,
                        name=nm))
    return out


def _progress_key(d):
    return (u16(d, HR), bin(int.from_bytes(d[B + 0x6E74:B + 0x6E74 + 63], 'little')).count('1'),
            bin(int.from_bytes(d[STORY:STORY + 0xE8], 'little')).count('1'))


def merge(sources, identity, target, name, progress=None, sum_hr=False, sum_companions=False):
    """sources from load_sources; identity = index of the hunter whose looks / name / worn gear are kept;
    target = 'us' / 'eu' / 'jp'. sum_hr / sum_companions: add up the HR points / Cha-Cha's and Kayamba's experience
    of all hunters instead of keeping the highest. Returns (file bytes for the target game, Report)."""
    rep = Report()
    if name is None:
        name = sources[identity]['name']
    err = name_error(name, target)
    if err:
        raise ValueError(err)
    datas = [bytearray(s['data']) for s in sources]
    base_i = max(range(len(sources)), key=lambda i: _progress_key(datas[i]))
    reports = [s['report'] for s in sources]
    tri_i = [k for k, s in enumerate(sources) if s['game'] == 'tri']
    # charm table of the new hunter: the most advanced hunter's; a Tri conversion's talismans must be legal for it
    chan = channels_of(datas[base_i])
    if not any(chan):                    # a hunter converted by an older version (all channels 0): a random table
        chan = channels_of(datas[tri_i[0]]) if tri_i else charms.random_channels()
    for k in tri_i:
        if charms.cycle_of(channels_of(datas[k])[1]) is not charms.cycle_of(chan[1]):
            if progress:
                progress(f'Converting {sources[k]["label"]} again for the charm table of the new hunter')
            path, slot, port = sources[k]['tri']
            u, reports[k], _ = convert(path, slot, port=port, name='Hunter', target='jp', channels=chan)
            datas[k] = bytearray(u.d)
    out = bytearray(datas[base_i])
    struct.pack_into('<4H', out, RNG_CHANNELS, *chan)
    ident = datas[identity]
    rep.info.append('Sources: ' + '; '.join(f'{k + 1}. {s["label"]}' for k, s in enumerate(sources)) + '.')
    rep.info.append(f'Looks, name, worn gear, equipment sets and pouches: from {sources[identity]["label"]}.')
    rep.info.append('Charm table: ' + (f'the one of {sources[base_i]["label"]}' if any(channels_of(datas[base_i]))
                                       else 'a random one of the 12 full tables') + '; the talismans of the Tri hunters '
                    'are made legal for it, the ones of 3U / 3G hunters stay as they are.')
    for s, r in zip(sources, reports):                   # what each Tri conversion could not carry over
        if r:
            rep.deep.extend(f'{s["label"]}: {x}' for x in r.deep)
            rep.lost.extend(f'{s["label"]}: {x}' for x in r.lost)
            rep.approx.extend(f'{s["label"]}: {x}' for x in r.approx)
    rep.info.append(f'Story, Hunter Rank (HR {u16(out, HR)}) and the state of the villages: from '
                    f'{sources[base_i]["label"]}, the most advanced; the unlocks of all hunters are added.')

    # identity
    for o, n in IDENTITY:
        out[o:o + n] = ident[o:o + n]
    out[CARD:CARD + 0x7AC] = ident[CARD:CARD + 0x7AC]               # card: greeting, log... (awards below)
    out[CARD + 0x7B4:FILE_SIZE] = ident[CARD + 0x7B4:FILE_SIZE]
    b = name.encode('utf-8')
    out[NAME:NAME + NAME_LEN] = b + bytes(NAME_LEN - len(b))

    # unlocks
    added = 0
    for d in datas:
        for f in UNLOCK_FLAGS:
            if story_flag(d, f) and not story_flag(out, f):
                set_story_flag(out, f)
                added += 1
    if added:
        rep.info.append(f'{added} unlock(s) of the other hunters added (farm, fleet, Cha-Cha, Poogie, canteen).')

    # unions
    for o, n in UNION:
        acc = bytearray(n)
        for d in datas:
            for i in range(n):
                acc[i] |= d[o + i]
        out[o:o + n] = acc

    # sums
    def total(off, fmt, cap):
        return min(sum(struct.unpack_from(fmt, d, off)[0] for d in datas), cap)
    struct.pack_into('<I', out, ZENNY, total(ZENNY, '<I', CAP_MONEY))
    struct.pack_into('<I', out, PLAYTIME, total(PLAYTIME, '<I', PLAYTIME_MAX))
    struct.pack_into('<I', out, RP, total(RP, '<I', CAP_MONEY))
    struct.pack_into('<I', out, RP_TOTAL, total(RP_TOTAL, '<I', CAP_MONEY))
    for arr in [KILLS, CAPS] + COUNTERS:
        for m in range(N_MON):
            struct.pack_into('<H', out, arr + 2 * m, total(arr + 2 * m, '<H', CAP_COUNT))
    for usage in (CARD_USAGE_VILLAGE, CARD_USAGE_PORT):
        for w in range(12):
            struct.pack_into('<H', out, usage + 2 * w, total(usage + 2 * w, '<H', CAP_COUNT))
    for m in range(N_MON):
        smalls = [u16(d, SIZES + 4 * m) for d in datas if u16(d, SIZES + 4 * m)]
        larges = [u16(d, SIZES + 4 * m + 2) for d in datas]
        struct.pack_into('<HH', out, SIZES + 4 * m, min(smalls) if smalls else 0, max(larges))

    # highest
    for a in range(4):
        out[FARM + a] = max(d[FARM + a] for d in datas)
    out[FARM_SLOTS] = max(d[FARM_SLOTS] for d in datas)
    for boat in range(3):
        o = FLEET + 12 * boat + 2
        out[o] = max(d[o] for d in datas)
    # HR points: the highest, or with sum_hr the sum (capped as the game's adder 0x99c888 caps). With HR from points
    # (story flag 731) the HR follows them as in the game's 0x9995dc.
    pts = [u32(d, HR_POINTS) for d in datas]
    struct.pack_into('<I', out, HR_POINTS, min(sum(pts), hrpoints.U3_POINTS_MAX) if sum_hr else max(pts))
    if sum_hr and sum(pts) > max(pts):
        rep.info.append(f'HR points: the {len(datas)} hunters\' points added up: {u32(out, HR_POINTS)}.')
    if story_flag(out, 731):
        struct.pack_into('<H', out, HR, max(u16(out, HR), hrpoints.rank(load_json('hr_points.json')['u3'],
                                                                         u32(out, HR_POINTS))))
    for o, who in COMPANIONS:
        best = max(datas, key=lambda d: u32(d, o + 0xC))
        if best is not out and u32(best, o + 0xC) > u32(out, o + 0xC):
            out[o:o + COMP_LEN] = best[o:o + COMP_LEN]
        if sum_companions:            # experience of all hunters added up, capped as the game's adder (0x5ad764)
            total_exp = sum(u32(d, o + 0xC) for d in datas)
            struct.pack_into('<I', out, o + 0xC, min(total_exp, COMP_EXP_MAX))
            if total_exp > max(u32(d, o + 0xC) for d in datas):
                rep.info.append(f'{who}: the experience of the {len(datas)} hunters added up: {u32(out, o + 0xC)}'
                                + (f' (the game stops at {COMP_EXP_MAX})' if total_exp > COMP_EXP_MAX else '') + '.')
    # Felyne in Tanzia: one present per 20000 points of the two companions' experience, PRESENTS counts those taken.
    # With the experience taken from the best hunter, the most presents any hunter took is kept (no present twice),
    # then the "present waiting" flag is recomputed as the game does at the end of its story update.
    out[PRESENTS] = max(d[PRESENTS] for d in datas)
    story.companion_exp_flag(out)
    # the same Felyne's presents for HR points (one every 20000): the most any hunter took, flag recomputed
    struct.pack_into('<H', out, HR_PRESENTS, max(u16(d, HR_PRESENTS) for d in datas))
    story.hr_points_present_flag(out)
    # farm requests: the base hunter's, empty request slots filled from the others
    free = [r for r in range(min(3, max(out[FARM_SLOTS], 1))) if not u16(out, FARM_REQ + 8 * r)]
    for d in datas:
        for r in range(3):
            if free and u16(d, FARM_REQ + 8 * r) and d is not datas[base_i]:
                k = free.pop(0)
                out[FARM_REQ + 8 * k:FARM_REQ + 8 * k + 8] = d[FARM_REQ + 8 * r:FARM_REQ + 8 * r + 8]

    # items
    merge_items(out, datas, identity, rep)
    # equipment
    merge_equipment(out, datas, identity, rep)

    card_refresh(out)
    # the game we write for
    if target == 'jp':
        xregion.remove_exclusives(out, 'u3', rep, layout='u3')
        struct.pack_into('<I', out, 0, xregion.VER_U3)
        g, _, rep2 = xregion.translate(bytes(out), keep_exclusives=True)
        rep.info.extend(x for x in rep2.info if x.startswith('Equipment register'))
        rep.lost.extend(rep2.lost)
        g = bytearray(g)
        return bytes(g), rep
    xregion.remove_exclusives(out, '3g', rep, layout='u3')
    struct.pack_into('<I', out, 0, xregion.VER_U3)
    return bytes(out), rep


def merge_items(out, datas, identity, rep):
    totals, order = {}, []

    def add(it, c):
        if not it or not c:
            return
        if it not in totals:
            totals[it] = 0
            order.append(it)
        totals[it] += c
    for k in [identity] + [i for i in range(len(datas)) if i != identity]:
        d = datas[k]
        tables = [(BOX, BOX_N)] + ([] if k == identity else [(POUCH, POUCH_N), (POUCH2, POUCH2_N)])
        for off, n in tables:
            for i in range(n):
                add(*struct.unpack_from('<HH', d, off + 4 * i))

    def slots():
        return sum(-(-c // STACK) for c in totals.values())
    if slots() > BOX_N:
        money = 0
        for it in [i for i in order if i in ACCOUNT]:
            c = totals.pop(it)
            price = ITEMS['sell'][it] if it < len(ITEMS['sell']) else 0
            money += price * c
            rep.approx.append(f'{item_name(it)} x{c}: Account Item sold to make room in the box ({price * c}z).')
        order[:] = [i for i in order if i in totals]
        z = min(u32(out, ZENNY) + money, CAP_MONEY)
        struct.pack_into('<I', out, ZENNY, z)
    if slots() > BOX_N:
        for it in order:
            if totals[it] > STACK * MAX_STACKS:
                rep.lost.append(f'{item_name(it)}: {totals[it] - STACK * MAX_STACKS} dropped to keep it to '
                                f'{MAX_STACKS} stacks ({STACK * MAX_STACKS}).')
                totals[it] = STACK * MAX_STACKS
    rows = []
    for it in order:
        c = totals[it]
        while c > 0:
            rows.append((it, min(c, STACK)))
            c -= STACK
    if len(rows) > BOX_N:
        left = {}
        for it, c in rows[BOX_N:]:
            left[it] = left.get(it, 0) + c
        for it, c in left.items():
            rep.lost.append(f'{item_name(it)} x{c}: no room left in the item box even after the 6-stack limit.')
        rows = rows[:BOX_N]
    for i in range(BOX_N):
        struct.pack_into('<HH', out, BOX + 4 * i, *(rows[i] if i < len(rows) else (0, 0)))
    rep.info.append(f'Item box: {len(rows)} of {BOX_N} slots used, {len(totals)} different items.')


def merge_equipment(out, datas, identity, rep):
    box = bytearray(datas[identity][EQBOX:EQBOX + 16 * EQBOX_N])
    free = [i for i in range(EQBOX_N) if not box[16 * i]]
    extra = 0
    dropped = []
    for k, d in enumerate(datas):
        if k == identity:
            continue
        for i in range(EQBOX_N):
            r = d[EQBOX + 16 * i:EQBOX + 16 * i + 16]
            if not r[0]:
                continue
            if free:
                j = free.pop(0)
                box[16 * j:16 * j + 16] = r
                extra += 1
            else:
                dropped.append(r)
    out[EQBOX:EQBOX + 16 * EQBOX_N] = box
    used = sum(1 for i in range(EQBOX_N) if box[16 * i])
    rep.info.append(f'Equipment box: {used} of {EQBOX_N} places used ({extra} pieces from the other hunters).')
    if dropped:
        rep.lost.append(f'{len(dropped)} pieces of equipment did not fit in the equipment box (1000 places).')


def main():
    ap = argparse.ArgumentParser(prog='tri2u3.merge', description='Creates a NEW hunter that is the sum of several '
                                 'Tri hunters and MH3 Ultimate / Monster Hunter 3G hunters. Every source is only read.')
    ap.add_argument('out', help='the hunter file to create (user1, user2 or user3 for the game)')
    ap.add_argument('--tri', action='append', default=[], metavar='DATA00[:SLOT]',
                    help='a Tri save and character (1-3, default 1); repeat for more')
    ap.add_argument('--u3', action='append', default=[], metavar='USERFILE',
                    help='a 3U or 3G hunter file; repeat for more')
    ap.add_argument('--target', choices=('us', 'eu', 'jp'), required=True)
    ap.add_argument('--identity', type=int, default=1,
                    help='number of the source whose name, looks and worn gear are kept (Tri sources first, in the '
                         'order given), default 1')
    ap.add_argument('--name', help='hunter name (default: the one of the identity source)')
    ap.add_argument('--port', choices=MODES, default='auto', help='port mode of the Tri conversions')
    ap.add_argument('--sum-hr-points', action='store_true',
                    help='add up the HR points of all hunters (default: keep the highest)')
    ap.add_argument('--sum-companion-exp', action='store_true',
                    help="add up Cha-Cha's and Kayamba's experience of all hunters (default: keep the highest)")
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--report')
    a = ap.parse_args()
    if os.path.exists(a.out) and not a.force:
        sys.exit(f'{a.out} already exists: choose another name (existing hunters are never overwritten).')
    tris = []
    for t in a.tri:
        p, _, s = t.rpartition(':') if t.rpartition(':')[2].isdigit() else (t, '', '1')
        tris.append((p, int(s) - 1))
    if len(tris) + len(a.u3) < 2:
        sys.exit('Give at least two hunters to merge.')
    src = load_sources(tris, a.u3, a.port, progress=print)
    if not 1 <= a.identity <= len(src):
        sys.exit(f'--identity must be between 1 and {len(src)}.')
    name = a.name or src[a.identity - 1]['name']
    try:
        data, rep = merge(src, a.identity - 1, a.target, name, sum_hr=a.sum_hr_points,
                          sum_companions=a.sum_companion_exp)
    except ValueError as e:
        sys.exit(f'{e} Choose another one with --name.')
    with open(a.out, 'wb') as f:
        f.write(data)
    r = rep.as_dict()
    titles = dict(deep='DEEP DISCREPANCIES', lost='Not carried over', approx='Carried over approximately',
                  info='Done')
    for k in ('info', 'approx', 'deep', 'lost'):
        if r[k]:
            print(f'\n== {titles[k]} ({len(r[k])})')
            for x in r[k]:
                print(' -', x)
    if a.report:
        with open(a.report, 'w', encoding='utf-8') as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
    print(f'\nWritten {a.out}')


if __name__ == '__main__':
    main()
