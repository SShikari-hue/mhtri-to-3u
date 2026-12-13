"""Builds tri2u3/data/maps.json: Tri (Wii PAL) ids -> MH3U (3DS USA) ids, matched by official names.

Needs the game files extracted from your own discs/cartridges (not shipped):
  MHTRI_DATA  = the DATA partition of the Tri disc (folder holding files/ and sys/main.dol);
  MH3U_ROMFS  = the extracted MH3U (USA) RomFS with the decompressed arc files and code.bin (default: rom3u/).
Quest title lists of both games: tools/data/tri_quests.json, tools/data/u3_quests.json.
Run:  MHTRI_DATA=... python3 tools/build_maps.py
Writes tri2u3/data/maps.json and prints what could not be matched (-> manual overrides below).
"""
import json, os, re, struct, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.textfmt import load, read_gmd   # noqa: E402

TRI = os.environ['MHTRI_DATA']
U3R = os.environ.get('MH3U_ROMFS') or os.path.join(ROOT, 'rom3u')
U3F = os.path.join(U3R, 'arcx/GUI/font/%s_%s.242bb29a')
CODE = open(os.path.join(U3R, 'code.bin'), 'rb').read()


def code_at(addr, n):
    if addr >= 0xB84000:
        o = addr - 0xB84000 + 0xA84000
    elif addr >= 0xB00000:
        o = addr - 0xB00000 + 0xA00000
    else:
        o = addr - 0x100000
    return CODE[o:o + n]


def norm(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = s.replace('&', 'and')
    return re.sub(r'[^a-z0-9+]', '', s)


T = {l: load(f'{TRI}/files/00/data00_{l}.bin') for l in ('eng', 'ita')}
U = {}
for l in ('eng', 'ita'):
    for f in ('Item00', 'Monster', 'Skill_Type'):
        try:
            U[(f, l)] = read_gmd(U3F % (f, l))
        except FileNotFoundError:
            pass

# ---- equipment kinds: Tri kind -> (Tri name list), 3U kind -> 3U name file
TRI_KIND = {1: T['eng'][3][0], 2: T['eng'][3][1], 3: T['eng'][3][2], 4: T['eng'][3][3], 5: T['eng'][3][4],
            6: T['eng'][3][5], 7: T['eng'][1][0], 8: T['eng'][1][1], 9: T['eng'][1][2], 10: T['eng'][1][5],
            14: T['eng'][1][3], 15: T['eng'][1][4], 11: T['eng'][2][0], 12: T['eng'][2][2], 13: T['eng'][2][1]}
U3_KIND_FILE = {1: 'Body', 2: 'Arm', 3: 'Waist', 4: 'Leg', 5: 'Helm', 6: 'Acce', 7: 'Lsword', 8: 'Sword',
                9: 'Hammer', 10: 'Lance', 11: 'Hbg', 13: 'Lbg', 14: 'Lsword2', 15: 'Axe', 16: 'Gunlance',
                17: 'Bow', 18: 'WSword', 19: 'Pipe'}
U3_KIND = {k: read_gmd(U3F % (v, 'eng')) for k, v in U3_KIND_FILE.items()}

# equipment renamed in 3U: {tri kind: {tri english name: 3U english name}}. Found by comparing the two games' tables:
# same 3D model ids (armour row +2/+3, equal in 551 of the 555 pieces matched by name; weapon row Tri +1 / 3U +0), same
# wearer, same low/high rank and, for weapons, same place in the upgrade tree.
EQUIP_OVERRIDE = {
    1: {'Yamato Muneate': 'Yamato Doate', 'Mutsu Muneate': 'Mutsu Doate', 'Hinata Muneate': 'Hyuga Muneate',
        'Bnahabra Mail+': 'Bnahabra Suit S'},
    2: {'Lagiacrus Vambraces': 'Lagiacrus Braces', 'Lagiacrus Vambraces+': 'Lagiacrus Braces S',
        'Chainmail Vambraces+': 'Chainmail Braces S', 'Rhenoplos Vambraces+': 'Rhenoplos Braces S',
        'Hinata Kote': 'Hyuga Kote'},
    3: {"Ranger's Faulds": "Ranger's Sash", "Archer's Bandolier": "Archer's Belt", 'Hinata Koshiate': 'Hyuga Koshiate',
        'Alloy Faulds+': 'Alloy Coil S', 'Bnahabra Faulds+': 'Bnahabra Coil S'},
    4: {'Piscine Leggings': 'Piscine Breeches', 'Piscine Leggings+': 'Piscine Breeches S',
        'Piscine Pants+': 'Piscine Leggings S', 'Hinata Hakama': 'Hyuga Hakama',
        'Bnahabra Greaves+': 'Bnahabra Boots S', 'Bnahabra Leggings+': 'Bnahabra Pants S'},
    5: {'Hinata Hachigane': 'Hyuga Hachigane'},
    7: {'Weathered Grt Sword': 'Weathered Great Swd'},
    10: {'Elder Babel Spr (R)': 'Elder Babel Spear'},
    14: {'Barbrian "Sharq" (P)': 'Barbarian "Sharq"'},
    15: {'Great Demonbind (P)': 'Grand Demonbind', 'Great Demonbind (G)': 'Grand Demonbind'},
}
# Tri item -> 3U item renamed by the localisation (same material / same use); '' = no equivalent
ITEM_OVERRIDE = {
    'RathalosCarapace': 'Rathlos Carapace', 'AgnaktorCarapace': 'Agnak Carapace',
    'BnahabraCarapace': 'Bnaha Carapace', 'Demon S I': 'Demon S', 'Demon S II': 'Demon S',
    'Armor S I': 'Armor S', 'Armor S II': 'Armor S', 'Exhaust S': 'Exhaust S Lv1',
    'WyvernFire Lv1': 'WyvernFire', 'WyvernFire Lv2': 'WyvernFire', 'WyvernFire Lv3': 'WyvernFire',
    'Flabby Hide': 'Gigginox Hide', 'Flabby Hide+': 'Gigginox Hide+',
    'Unnerving Talon': 'Gigginox Claw', 'Unnerving Talon+': 'Gigginox Claw+',
    # same item under a new name: the descriptions are the same in both games
    'Hunting Horn': 'Field Horn', "Leader's Crest": "King's Crest", 'Bird Wyvern Bone': 'Avian Finebone',
    'Piggie': 'Poogie', 'Eggie Piggie': 'Eggie Poogie', 'Rath Piggie': 'Rath Poogie',
    'Model Piggieship': 'Model Poogieship', 'Great Piggie': 'Great Poogi',
}
# Tri has two items called "Diablos Ridge": 457 is the rare one ("The hardest part of a Diablos's backplate")
ITEM_ID_OVERRIDE = {457: 'Diablos Ridge+'}
# approximate: Tri's only (online) Jhen Mohran materials -> the 3U high-rank ones the same recipes use
ITEM_APPROX = {'Mohran Scale': 'Mohran Scale+', 'Mohran Brace': 'Mohran Brace+', 'Sturdy Fang': 'Sturdy Fang+',
               'Mohran Shell': 'Mohran Carapace'}
ITEM_OVERRIDE.update(ITEM_APPROX)


def variants(n):
    """Tri spellings that 3U renamed in a regular way."""
    out = []
    if n.startswith('Great '):
        out.append('G.' + n[6:])                                   # 'Great Jaggi Hide' -> 'G.Jaggi Hide'
    if n.endswith('+'):
        out += [n[:-1] + ' S', n[:-1].rstrip() + ' S']           # Tri high-rank '+' armour = 3U 'S'
    m = re.match(r'(.+?) \((?:R|Y|B|P|G)\)$', n)                   # online-event colour variants
    if m:
        out.append(m.group(1))
    return out


def build_index(names, start=1):
    idx = {}
    for i, n in enumerate(names):
        if i >= start and n and n not in ('(None)', 'DUMMY') and not n.startswith('DUMMY'):
            idx.setdefault(norm(n), i)
    return idx


def match_list(src, dst, start=1, overrides=None, src_it=None, dst_it=None):
    di = build_index(dst, start)
    dit = build_index(dst_it, start) if dst_it else {}
    out, miss = {}, []
    for i, n in enumerate(src):
        if i < start or not n or n.startswith('ERR') or n in ('No Equipment', 'ダミー'):
            continue
        if overrides and n in overrides:
            o = overrides[n]
            if o:
                out[i] = di[norm(o)]
            else:
                miss.append((i, n, 'no-equivalent'))
            continue
        j = di.get(norm(n))
        if j is None:
            for alt in variants(n):
                j = di.get(norm(alt))
                if j is not None:
                    break
        if j is None and src_it and dit:
            j = dit.get(norm(src_it[i]))
        if j is None:
            miss.append((i, n, ''))
        else:
            out[i] = j
    return out, miss


maps = {'items': {}, 'equip': {}, 'skills': {}, 'decos': {}, 'quests': {}, 'monsters': {}}
report = {}

# ---- items
it_map, it_miss = match_list(T['eng'][0][0], U[('Item00', 'eng')], 1, ITEM_OVERRIDE,
                             T['ita'][0][0], U[('Item00', 'ita')])
it_map.update({i: U[('Item00', 'eng')].index(n) for i, n in ITEM_ID_OVERRIDE.items()})
maps['items'] = {str(k): v for k, v in it_map.items()}
report['items'] = it_miss

# ---- equipment
for k, names in TRI_KIND.items():
    uk = {12: None}.get(k, k)
    if k in (11, 12, 13):       # bowgun parts: no part system in 3U
        report[f'equip{k}'] = [(i, n, 'bowgun-part') for i, n in enumerate(names) if i and n]
        continue
    m, miss = match_list(names, U3_KIND[uk], 1, EQUIP_OVERRIDE.get(k))
    maps['equip'][str(k)] = {str(i): [uk, j] for i, j in m.items()}
    report[f'equip{k}'] = miss

# ---- skill trees (talismans)
tri_sk = T['eng'][4][3]
u3_sk = U[('Skill_Type', 'eng')]
sk_map, sk_miss = match_list(tri_sk, u3_sk[:127], 1, {'NormalS Up': 'Normal Up', 'PierceS Up': 'Pierce Up', 'PelletS Up': 'Pellet Up'})
maps['skills'] = {str(k): v for k, v in sk_map.items()}
report['skills'] = sk_miss

# ---- decorations: Tri deco id d -> item 615+d -> 3U jewel item by (skill-root name, size)
dol = open(f'{TRI}/sys/main.dol', 'rb').read()
SPEC = dol.find(b'\x02\x68', 0x5d0000) - 2 - 12
assert struct.unpack('>H', dol[SPEC + 14:SPEC + 16])[0] == 616
tri_items = T['eng'][0][0]
u3_items = U[('Item00', 'eng')]
U3DECO = 0xa920F4 - 0xA00000 + 0xB00000          # rows of 12 B: size, ?, item, price, ?, sk1, p1, sk2, p2
u3_decos = []
for d in range(1, 202):
    r = code_at(U3DECO + 12 * d, 12)
    sz, it = r[0], struct.unpack('<H', r[2:4])[0]
    s1, p1, s2, p2 = struct.unpack('<BbBb', r[8:12])
    if u3_items[it].startswith('DUMMY'):               # jewels left unfinished in 3U: not usable as a match
        continue
    u3_decos.append(dict(id=d, size=sz, item=it, tree=s1 if p1 > 0 else s2, pts=max(p1, p2), name=u3_items[it]))
maps['u3_deco_table'] = {str(v['id']): [v['item'], v['size']] for v in u3_decos}
decos = {}
for d in range(1, 132):
    r = dol[SPEC + 12 * d: SPEC + 12 * d + 12]
    size, item = r[0], struct.unpack('>H', r[2:4])[0]
    p1 = struct.unpack('b', r[9:10])[0]
    tree, pts = (r[8], p1) if p1 > 0 else (r[10], struct.unpack('b', r[11:12])[0])
    decos[d] = dict(item=item, size=size, tree=tree, pts=pts, name=tri_items[item])
deco_map, deco_miss = {}, []
for d, v in decos.items():
    ut = sk_map.get(v['tree'])
    cand = [x for x in u3_decos if ut is not None and x['tree'] == ut]
    same = [x for x in cand if x['size'] == v['size']]
    pick = min(same, key=lambda x: abs(x['pts'] - v['pts'])) if same else None
    if pick is None and cand:
        pick = min(cand, key=lambda x: (abs(x['size'] - v['size']), abs(x['pts'] - v['pts'])))
        deco_miss.append((d, v['name'], f"size {v['size']} -> {pick['name']} (size {pick['size']})"))
    if pick is None:
        deco_miss.append((d, v['name'], 'no-equivalent'))
        continue
    if pick['pts'] != v['pts']:
        deco_miss.append((d, v['name'], f"points {v['pts']} -> {pick['name']} {pick['pts']}"))
    deco_map[d] = pick['id']
maps['decos'] = {str(d): j for d, j in deco_map.items()}       # Tri deco id -> 3U deco id
u3_deco_item = {x['id']: x['item'] for x in u3_decos}
maps['deco_items'] = {str(v['item']): u3_deco_item[deco_map[d]] for d, v in decos.items() if d in deco_map}
report['decos'] = deco_miss
for k, v in maps['deco_items'].items():           # jewels as box items
    maps['items'][k] = v
report['items'] = [x for x in report['items'] if str(x[0]) not in maps['deco_items']]

# ---- monsters (names)
tri_mon = T['eng'][4][64]
u3_mon = U[('Monster', 'eng')]
mon_map, mon_miss = match_list(tri_mon, u3_mon, 1)
maps['monsters'] = {str(k): v for k, v in mon_map.items()}
report['monsters'] = mon_miss

# ---- quests: Tri key-quest ids -> 3U quest ids (by eng then ita title)
tq = json.load(open(os.path.join(ROOT, 'tools/data/tri_quests.json')))
uq = json.load(open(os.path.join(ROOT, 'tools/data/u3_quests.json')))
fix = lambda s: s.encode('latin1').decode('utf8', 'replace')
by_e, by_i = {}, {}
for q, v in uq.items():
    by_e.setdefault(norm(v['eng']), []).append(int(q))
    by_i.setdefault(norm(v['ita']), []).append(int(q))
QUEST_OVERRIDE = {1046: [1510],     # The Horned Dragon -> The Horned Wyvern (Diablos)
                  # Loc Lac quests renamed in 3U: same objective, client and description (checked on the game texts)
                  15016: [11621],   # [Advanced] Barroth Buster -> Avenge the Fallen Hunter
                  15017: [11625],   # [Advanced] Grab a Gobul -> Accident Investigation
                  15065: [11408],   # [Advanced] Lick a Lagiacrus -> The Fisherman's Fiend (4*, not the urgent 12201)
                  15066: [11624],   # [Advanced] Bump Off Barioth -> Bump Off Barioth
                  15105: [11409],   # The Princess's Pride -> Four Horns
                  10100: [11203]}   # We Need a Hero -> The Wrath of Rathalos (Tri adds two subquests)
# Same texts but NOT mapped: 10113 [Advanced] Double Trouble = 3U 12202 Double Trouble, a port urgent quest: marking it
# cleared would advance the port story / HR past what the hunter played (tools/compare_quest_texts.py).
qmap, qmiss = {}, []
for q, v in tq.items():
    e, i = fix(v['eng']), fix(v.get('ita', ''))
    hit = sorted(set(by_e.get(norm(e), []) + by_i.get(norm(i), []) + QUEST_OVERRIDE.get(int(q), [])))
    if hit:
        qmap[q] = sorted(hit)
    else:
        qmiss.append((int(q), e, i))
maps['quests'] = qmap
maps['item_approx'] = {str(i): n for i, n in enumerate(T['eng'][0][0]) if n in ITEM_APPROX}
maps['tri_quest_names'] = {q: {'eng': fix(v['eng']), 'ita': fix(v.get('ita', ''))} for q, v in tq.items()}
maps['u3_quest_names'] = uq
report['quests'] = sorted(qmiss)

# ---- 3U quest-clear bit order (code.bin 0xc43370)
qt = []
while True:
    v = struct.unpack('<H', code_at(0xc43370 + 2 * len(qt), 2))[0]
    if v == 0xFFFF:
        break
    qt.append(v)
maps['u3_quest_bits'] = qt

# names for the report
maps['names'] = {
    'tri_items': tri_items, 'u3_items': u3_items,
    'tri_items_it': T['ita'][0][0], 'u3_items_it': U[('Item00', 'ita')],
    'tri_equip': {str(k): v for k, v in TRI_KIND.items()},
    'u3_equip': {str(k): v for k, v in U3_KIND.items()},
    'tri_skills': tri_sk, 'u3_skills': u3_sk,
}
out = os.path.join(ROOT, 'tri2u3/data/maps.json')
# the app is English only: drop the other languages used for matching
for k in ('tri_items_it', 'u3_items_it'):
    maps['names'].pop(k, None)
for k in ('tri_quest_names', 'u3_quest_names'):
    maps[k] = {q: {'eng': v.get('eng')} for q, v in maps[k].items()}
json.dump(maps, open(out, 'w'), ensure_ascii=False)
json.dump(report, open(os.path.join(ROOT, 'tools/data/unmatched.json'), 'w'), ensure_ascii=False, indent=1)
for k, v in report.items():
    print(f'{k}: {len(v)} unmatched')
print('wrote', out)
