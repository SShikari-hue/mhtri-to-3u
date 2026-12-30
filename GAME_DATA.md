# Game data reference

The save layouts, game tables and code addresses the converter relies on, and where each one was found.
The [README](README.md) explains what the program does with them.

Conventions:

- **Tri**: Monster Hunter Tri, Wii, European (PAL) disc. Addresses like `0x805D0C68` are PAL `main.dol` RAM addresses.
  Save offsets are relative to the start of a character slot unless written "file".
  Names in `snake_case` come from the [mhtri-decomp](https://github.com/InusualZ/mhtri-decomp) project.
- **3U**: Monster Hunter 3 Ultimate, 3DS, North American release. Addresses like `0x99ac20` are `code.bin` virtual
  addresses (sha1 `fa3c347c61a61ed85a163d24192e822d9e73948a`).
  Names like `func_0099b78c` follow the 3U decompilation by Cheeenxiii.
- **3U hunter file vs block**: the hunter file (`user1`..`user3`) starts with a 4-byte header and then holds the
  in-memory user block, so *file offset = block offset + 4*. Both are given where the code uses both.

## Contents

1. [Tri save](#1-tri-save-data00)
2. [3U hunter file](#2-3u-hunter-file-user1user3)
3. [Items and equipment](#3-items-and-equipment)
4. [Jewels and slots](#4-jewels-and-slots)
5. [Bowguns](#5-bowguns)
6. [Quests](#6-quests)
7. [Story chain and Hunter Rank](#7-story-chain-and-hunter-rank)
8. [Unlocks: farm, fleet, Cha-Cha, Poogie](#8-unlocks-farm-fleet-cha-cha-poogie)
9. [Canteen](#9-canteen)
10. [Logs and recipes](#10-logs-and-recipes)
11. [Looks](#11-looks)
12. [Guild card and awards](#12-guild-card-and-awards)
13. [Other versions: 3U Europe, Monster Hunter 3G](#13-other-versions-3u-europe-monster-hunter-3g)
14. [Files in `tri2u3/data/`](#14-files-in-tri2u3data)
15. [Talismans and charm tables](#15-talismans-and-charm-tables)

## 1. Tri save (`data00`)

- Size 0x14000, big-endian.
- Checksum: a be32 at file +4 equal to `sum(file[8:])`.
- "Slot used" flags at file 0x1A..0x1C.
- Character slot *i* starts at file `0x48 + 0x6000 * i`. The layout is `Q_UserData` (decomp `quest/quest_types.h`).
- Text: `files/00/data00_eng.bin`.
  - block 0, list 0: items (747);
  - block 1, lists 0-5: great sword, sword & shield, hammer, long sword, switch axe, lance;
  - block 2, lists 0-2: bowgun frames, barrels, stocks;
  - block 3, lists 0-5: chest, arms, waist, legs, head, talisman.

| Slot offset | Field |
|---|---|
| +3 | name |
| 0x18 | zenny |
| 0x20 | worn gear, `_EQUIP` records of 12 bytes |
| 0xA0 / 0x100 | item pouches (blademaster / gunner) |
| 0x180 | item box, 800 × (u16 item, u16 count) |
| 0xE00 | equipment box, 800 × 12-byte `_EQUIP` |
| 0x3960 | known combination recipes (64-byte bitset) |
| 0x39A0, 0x39A1 | skin slider (`face_type`, `face_eye`) |
| 0x39BC | innerwear colour, RGBA |
| 0x39C0 / 0x3AC0 | kills / captures: 41 u16 each (`Q_CountSet`), every one capped at 9999. Indexes = the monster list; 35 (Giggi Sac) and 40 (Rock, enemy em040) have no Tri name; 36-39 are four Bnahabra counters that the game shows as one sum (`quest_record_a_count_get`), so Tri can show more than 9999. A kill adds only to kills, a capture only to captures (`em_set_kill_record`). |
| 0x3BC0 | smallest / largest size per monster (u16, u16) |
| 0x3DE0 / 0x3DE4 | HR points / HR |
| 0x3DE6, 0x3DE7 | "make-up": 0x3DE6 = eye colour 0-9 (cell of `08/skin/facemake.tpl` image 0), 0x3DE7 = face paint 0-12 (0 none, else image n + 12 × sex) |
| 0x3F04 | resource points |
| 0x40F8 / 0x40FA | guild card awards (12 bits each) |
| 0x4104 | titles |
| 0x4654 | farm levels: fields, mushrooms, honey, insects. The decomp calls it `ship_0x4654`. |
| 0x47DA | progress flags: u16 BE, flag *n* = bit `n & 15` of halfword `n / 16` |
| 0x483A, 0x483B | Poogie name (index in the name list), Poogie costume (0-7) |
| 0x4AD8 | items already seen: u32[30] BE |
| 0x4B50 | equipment register, u8[1500]: bit 0 = obtained once, bit 1 = seen at the smithy |
| 0x512C | event flags (quest clears) |
| 0x51A0 | Cha-Cha experience (u16) |

- **`_EQUIP` (12 bytes)**: u8 kind, u8 `deco_count`, u16 id, 4 × u16.
  - Kinds: 1-5 armour (chest, arms, waist, legs, head), 6 talisman, 7 great sword, 8 sword & shield, 9 hammer,
    10 lance, 11 bowgun frame, 12 barrel, 13 stock, 14 long sword, 15 switch axe.
  - On a bowgun frame or an armour piece, byte 1 is the upgrade level (0 = level 1).
  - On an armour piece, the u16 at +4 is the dye colour (RGB565).
  - On a talisman, `deco_count` is the slot count. The jewels come first, followed by the two skills. The two
    skill-point values are packed in the low and high bytes of the last word, each stored as value + 10.
- **Jewels**: Tri jewel *d* is item `615 + d`.
- **Quest clears**: bit *i* of the event flags means event id `event_flag_id_table[i]` (PAL 0x80581940, 160 ids).
  - 1000-1065: village quests;
  - 2000-2006: village urgent quests;
  - 9000s: arena;
  - 10000-10116 and 15000-15108: Loc Lac online quests;
    renamed ones found by `tools/compare_quest_texts.py` (objective, client, description, failure text of every
    quest; 3U QTDS = u32 length + UTF-8 string in groups of 5 languages) and listed in `build_maps.py` QUEST_OVERRIDE;
  - 14000-14002 and 19000-19001: events.
- **Per-equipment flag table base by kind**: PAL `main.dol` (`TRI_EQ_BASE` in `convert.py`).

## 2. 3U hunter file (`user1`..`user3`)

- Size 0x8A00 bytes, little-endian, no checksum.
- File +0 is u32 0x2C; the user block follows from file +4.
- New-game state: `init_0099b128(obj, sex)`. It was run in an emulator once and stored as
  `tri2u3/data/newgame_block.bin`, so the converter starts from exactly what the game writes for a new hunter.

| File offset | Field |
|---|---|
| 4, 5, 6 | sex, face, hair |
| 7 | name |
| 0x20 | hair colour, RGBA (u32 value 0xRRGGBBAA) |
| 0x24 | zenny |
| 0x28 | play time (seconds) |
| 0x2C | worn weapon (16-byte record) |
| 0x3C..0x8C | worn armour and talisman |
| 0x9C | box index of each worn piece (7 × u16) |
| 0xAB | voice |
| 0xAC / 0x10C | item pouch (24) / second pouch (32), (u16 item, u16 count) |
| 0x18C | item box, 1000 × (u16, u16) |
| 0x112C | equipment box, 1000 × 16 bytes |
| 0x570C | known combination recipes (block 0x5708) |
| 0x5770 / 0x581C / 0x58C8 | kills / captures / (min, max) size per monster (86 monsters, `Monster_eng` order: Tri's list extended, same indexes). Capped at 9999 (0x99da64 / 0x99dbd8). A kill adds only to kills, a capture only to captures (0x191b40 / 0x191b90). Every Bnahabra counts in 36. |
| 0x5A24 | HR (u16) |
| 0x5B2C | resource points |
| 0x5E28..0x5E2B | farm area levels (block 0x5E24) |
| 0x5E4A | story flag bitfield (block 0x5E46, 0xE8 bytes) |
| 0x60B8 | items already seen: bit per item, ids < 0x5FD (block 0x60B4) |
| 0x6180 | equipment register: one byte per piece (block 0x617C) |
| 0x6E78 | quest-clear bitset (block 0x6E74) |
| 0x6F44 / 0x708C | Cha-Cha / Kayamba record, stride 0x148 |
| 0x747C | unlocked guild card title words |
| 0x7A04..0x8804 | own guild card |

- **Equipment record (16 bytes)**: u8 kind, u8 slots/upgrade, u16 id, 4 bytes of talisman skills
  (u8 skill, s8 points, × 2), then 3 × u16 jewel ids at +8.
  - On armour, bytes 4-7 are instead the dye: u32 0xRRGGBBFF, little-endian.
- **Item ids** are indices in `GUI/font/Item00_eng`.

### Tri regions

- **North America (RMHE08)**: same `com_data`, `lobby_data`, `quest_data` RSO exports and texts as Europe (the only
  differences: a network error message, one NPC talk table, a build path string); `event_flag_id_table` and the
  `main.dol` combination / armour colour tables are identical.
- **Japan (RMHJ08)**: RSOs in `files/rel/`. `Item_data` ids match (only the stack size of furnishings 513-537,
  604-605 differs: 99 instead of 1), weapon / bowgun / armour tables match, `event_flag_id_table` is the same. Texts
  and the hunter name are Shift-JIS (`trisave.tri_name` falls back to cp932). Same save layout: the Japanese game
  loads an American save unchanged (name, sex, play time, zenny, HR, worn armour), and a hunter it creates is read
  correctly (character creation eye colour TYPE 5 / face part TYPE 3 -> 0x3DE6 = 4, 0x3DE7 = 3).

## 3. Items and equipment

- **Matching**: items, equipment, skills, jewels and monsters are matched by their official English names in both
  games, with manual overrides for what 3U renamed (`tools/build_maps.py`). The overrides come from comparing the
  item descriptions and, for equipment, the 3D model ids (armour row +2/+3; weapon row Tri +1, 3U +0), the wearer, the
  rank and the place in the upgrade tree. Tri has two "Diablos Ridge": 457 is 3U's Diablos Ridge+.
- **Equipment register**: the Tri per-piece byte (bit 0 obtained once, bit 1 seen at the smithy) has the same
  meaning in 3U. Setter `func_0099b78c(kind, id, bit)`; byte index = `base[kind] + id`, with `base` the u16 table
  at 0xc43a00.

### Armour level and colour

- **Level**: byte 1 of the record in both games; copied as it is.
  - 3U level rows: 0xbc0050 (pointer per kind, 32-byte rows). Byte +2 = defence step row (0xc40748), bytes +3..+8 =
    last level of each stage. Cap 0x8954cc = byte +8 - 1. Defence 0x8943fc.
  - Tri level rows: `armor_data2` (28 bytes): +2 step row, +3..+7 stage ends, +8 price, +0xC own materials.
  - Only the Skull Mask has a higher cap in Tri (14) than in 3U (5). The levels above it are refunded with Tri's costs
    (`lb_armor_upgrade_price_get`, `lb_kakou_materials_get`).
  - The save holds only the level: the defence comes from each game's own tables.
- **Colour**: a piece can be recoloured in 3U when byte +4 of its armour row is 2. Its default colour is entry +5 of the
  palette at 0xb028a0. Tri's palette (`armor_color_table`) has other shades, so a piece still in Tri's default gets
  3U's default; a chosen colour is widened as `equip_custom_color_rgba_get` does.
- **Flags**: filing a piece sets the same flags in both games (Tri `equip_record_register`, 3U 0x999a48): 0x0E long
  sword, 0x0F switch axe, 0x10 recolourable armour, 0x11 weapon with awakened dye. A menu skips one of its entries while
  0x10 is off (0x5e8e60).
- 3G has the same tables (level rows 0xbb6038, palette 0xaf788c) and the same routines.
- Generated by `tools/gen_armor_levels.py` into `data/armor_levels.json`.

### Hunter Rank points

- **Tri**: s32 points at slot 0x3DE0, u16 HR at 0x3DE4 (0 = never online). `hunter_rank_points_get` (PAL 0x8004DDD4, as
  US): ranks 1-50 from the table at PAL 0x80581A88 (HR2 500, HR50 200,900), then steps of 50 ranks at 0x80581DA8
  ({u32 rank limit, u32 points per rank}: 7,850 up to HR100 ... 10,650 up to 999); rank 999 = 8,945,250.
- **3U / 3G**: u32 points at block 0x5A1C, u16 HR at 0x5A20 (3G +0x188). Points needed 0x998e8c (3G 0x98e878):
  ranks 1-51 from 0xc43764 (3G 0xc398cc; ranks 1-8 = 0, HR9 30,000, HR51 291,450), steps at table + 0x2C4 (9,450 per
  rank up to 101 ... 10,800 up to 1000); rank 999 = 9,922,350. Adder 0x99c888 caps at 9,999,999.
- HR 0x9995dc: from points (largest rank reached, at most 999) once story flag 731 (0x2DB) is set, else from the
  urgent quests cleared (12801 -> 8, 12701 -> 7, 12502 -> 6, 12501 -> 5, 12401 -> 4, 12202 -> 3, ... -> 1). Flag 731
  is set by a talk record (USA 0xb8f666, condition port phase flag 0x70). Points accumulate before that (a 40-hour
  HR6 hunter has 57,100).
- At the unlock: the talk side-effect handler 0x5e6750 sees flag 731 being set and calls the adder with 0
  (0x5e6d2c), so HR jumps at once to the rank the points reach; afterwards quest rewards add points (0x897484).
  Checked in the real game (sandbox, 2026-12-30): converted Marzia with flag 731 and HR 8, adder(0) run in the live
  game -> HR 77 in memory and "GC 77" on the guild card; 3U and 3G HR routines (3G 0x98efd0 / adder 0x9921e0) also
  give the converter's rank for every tested point value.
- Presents: 0x60f430 (end of both story chains) clears flags 0x37A-0x37D and sets 0x37A ("present for your HR
  points") when (points - 1) / 20000 > u16 block 0x5E20 (presents taken), via 0x6089fc(0).
- Converter: same rank, same share of the way to the next (`tri2u3/hrpoints.py`, `data/hr_points.json` from
  `tools/gen_hr_points.py`).

### Equipment sets

- **Tri**: 20 `Q_MySet` at slot 0x3380 (0x2A each): weapon, 2 bowgun parts, 6 armour box indices in the worn order
  (`box_weapon_0x008C`), 0xFFFF = none; in use when the weapon is set (`my_set_used_ck`); no name. 20 `Q_GunSet` at
  0x36C8 (frame, barrel, stock): no 3U equivalent.
- The converter does not carry sets over (only writes the default names); the layout is kept here for reference.
- **3U / 3G**: 24 sets at block 0x4FA8 (0x4C each), same offset and code in both games (register 3U 0x99a34c /
  3G 0x98fd10, load 3U 0x5ffb60, clear + default name 0x998fd4, used check 0x999a1c, piece moved 0x99be54):
  - +0x00: 7 u16 box indices copied from the worn indices (block 0x98) in their order: weapon, body, arms, waist,
    legs, head, talisman;
  - +0x0E: 7 x 3 u16, the jewels each piece had when the set was registered (box record +8), in the order weapon,
    head, body, arms, waist, legs, talisman. Loading the set moves jewels between the pieces and the box to match;
  - +0x38: name, UTF-8, at most 19 bytes. The clear routine writes message 0x76 + number ("Set 1"); 3G's
    new-character routine writes "セット1".., 3U's does not (the converter writes "Set N").

## 4. Jewels and slots

- **Jewel table**: 3U `code.bin` file 0xa920F4 (address 0xb920f4), 12-byte rows:
  - u8 size, u8 ?, u16 item, u16 price, u16 ?, then u8 skill1, s8 points1, u8 skill2, s8 points2;
  - jewel id = row index (row 0 is empty).
- **Armour data**: it lives in `code.bin`. `createInstance` 0x895a08 (global 0xc40738) points +0x84 at 0xbc0038:
  one pointer per armour kind 1-6 to 24-byte rows. Row counts per kind are at 0xb02854 (accessor 0x893008).
- **Slot count**:
  - armour: byte +0xD of the armour row;
  - talisman: byte 1 of its record (`func_00894d64`).
- **Socket rule** (smithy 0x894378 / 0x8958ec): a jewel fits if the sizes already socketed plus its own size are at
  most the slot count. Size 0 or more than 3 counts as 1. A jewel that fits goes into the first empty entry.
- Generated by `tools/gen_armor_slots.py` into `data/armor_slots.json`.
- **Weapons have slots in both games.** Tri: `equip_deco_slots_get` (0x8027F11C, `Pl/pl_act.cpp`) reads the blade row's
  `deco_slots` for kinds 7-10, 14, 15 and the bowgun part row's for 11-13; the jewels are in `skill_id[0..2]` as for
  armour. 3U: slot function 0x894d64 for kinds 7-19, table of 13 pointers at 0xba353c (3G 0xb99524), index kind - 7,
  28-byte rows with the slots at +0x14 (100-byte rows, slots at +0x11, for kinds 11, 13, 17); kind 12 has no slots.
  Rows per kind at 0xb0286c (3G 0xaf7858): 136, 141, 135, 146, 92, 0, 97, 115, 114, 115, 116, 126, 102 — the same in
  3G, byte for byte. The weapon accessor does not check the id: an id past its kind's rows reads the next kind's row 0
  (an empty weapon). Seven Tri event weapons match by name 3U ids past the rows (Lion's Bane 7/136, ML001 10/146,
  Byakko 10/147, Tenebra 14/115, Tenebra D 14/116, Rising Soul 14/117, Sinister Saints 15/114): no data in 3U nor 3G
  (checked in both real games, sandbox: the piece shows attack 0, no element, worst sharpness). Generated by
  `tools/gen_weapon_slots.py` into `data/weapon_slots.json`; the converter drops such pieces and region3g refuses them.
- **Talisman jewels**: a talisman made legal with fewer slots keeps every Tri jewel it can; the others go to the box.

## 5. Bowguns

- **Parts**: Tri builds a bowgun from a frame (kind 11), a barrel (12) and a stock (13).
  - Only frames are upgraded: their level is byte 1 of `_EQUIP`.
  - Barrels and stocks have no upgrade tree (no `kakou_tbl` for kinds 11-13).
- **Part records** (RSO exports of `files/01/com_data.rso`): `frame_data`, `stock_data` and `barrel_data`, in that
  order, with 20/20/21 rows of 0x24 bytes. Each row has the growth row at +3 and the price (s32) at +0xC.
- **Make recipes** (`files/01/lobby_data.rso`): `buki_sei_tbl04/05/06` for frames, barrels and stocks.
  - Rows are 0x24 bytes: u8 kind, pad, u16 item, 6 × (u16 item, u16 count), 6 condition bytes.
  - `lb_seisan_materials_get(kind, id, level)` keeps the first 4 materials whose condition nibble applies at that
    level. The rule is copied in `tools/gen_bowgun_tables.py`.
- **Upgrade cost to level L**: `int(f32 price × factor[L])` zenny, with factors `[0.5, 0.2, 0.3, 0.8, 1.5, 2.0, 3.0]`,
  plus `lb_seisan_materials_get(11, id, L)`. The table `gun_level_bonus_tbl` is in the decomp and is identical in the
  PAL `main.dol`.
- **3U equivalents** (the first bowgun of each series):
  - light bowguns, kind 13: Royal Launcher 22, Thundacrus 60, Rathling Gun 65;
  - heavy bowguns, kind 11: Tropeco Gun 27, Diablazooka 48, Jhen Cannon 65, Vulcannon 68, Chaos Wing 77,
    Aquamatic "Needler" 85;
  - the table is `BOWGUN_SERIES` in `convert.py`.
- Generated by `tools/gen_bowgun_tables.py` into `data/bowguns.json`.

## 6. Quests

- **Tri text**: quest titles, objectives, clients and descriptions are in `quest01_eng.bin`.
- **3U quest files**: `quest/us/q_NNNNN` in the arc files.
  - QTDS format: u32 version 5, then five (u32 length, string) titles in eng/fre/ger/ita/spa.
  - Ids: 1101-1913 village (the second digit is the star level), 2201-2906 village urgent, 11xxx port,
    12xxx port urgent.
- **Quest-clear bit**:
  - bit *i* of block 0x6E74 means quest `table[i]`, where `table` is the u16 table at 0xc43370 (504 entries, ending
    with 0xFFFF);
  - setter `func_0099bb0c` / `setFlagBit_0099b73c`, checker `isFlagSet_0099b62c`.
- **Matching**: by title, then by manual overrides for quests renamed in 3U. An override is added only when the
  objective, client and description are identical. See `QUEST_OVERRIDE` in `tools/build_maps.py`.

## 7. Story chain and Hunter Rank

- **Story flags**: bitfield at block 0x5E46. `isFlag` is 0x99889c and `setFlagBit` is 0x998e54.
- **Unlock helper**: 0x5f2cb0(self, flag) sets a flag together with its side effects: farm levels, farm request slots,
  village mode.
- **Phases**:
  - village phase = the highest *k* (0..0x30) whose flags, listed in the pointer table 0xbffdb8, are all set;
  - port phases are 0x31..0x47 (table 0xbffe7c, flags 0x60..0x75).
- **Chains**: the village chain is `updateKey` 0x60c4c4 (case = phase − 5) and the port chain is 0x606f3c
  (case = phase). Each call advances one step, when the step's key quests are cleared or its event flag is set.
- **Recorded data**: `tools/gen_story_tables.py` runs both chains in an ARM emulator for every target and records the
  result in `data/story_tables.json`:
  - the flags and bytes each target leaves set;
  - which subsets of each case's key quests let the game advance by itself.
- **Port key quests by case**: `tri2u3/keys.py`.
- **Intro steps**: village phases 1-6 use flags `[0x13, 0xad, 0x15, 0x16, 0x17, 0x18]`. Flag 0x17 also opens farm
  areas 0 and 1.
- **Kayamba**: he joins with flag 0x28. The game then merges Cha-Cha's record (+0xC..+0x3F) into Kayamba's.
- **HR**: it rises only by clearing the port urgent quests 12201, 12202, 12401, 12501 and 12502, in that order. If an
  urgent quest is already cleared, 0x606f3c opens the next phase but HR stays where it is.

## 8. Unlocks: farm, fleet, Cha-Cha, Poogie

All of these are Tri progress flags that match 3U story flags. Each is set through the unlock helper 0x5f2cb0.

| Tri progress flags | 3U flags | Meaning |
|---|---|---|
| 0x4D-0x56 | 0x7F-0x88 | farm requests from the Chief's Son: fields 0x81/0x82, mushrooms 0x7F/0x80, honey 0x86-0x88, insects 0x83-0x85 |
| 0x5D, 0x5E | 0x8F, 0x90 | farm request slots 2 and 3 (Tri slot 0x4670, 3U block 0x5E40; the Tri decomp calls them `ships_0x4670`) |
| 0x00-0x05 | 0x00-0x05 | Hunting Fleet boats 1-3: 0x00-0x02 level 1, 0x03-0x05 level 2 (Tri records 3 x 0xC at slot 0x3F38, 3U at block 0x5B44, 3G 0x5D00; level at +2) |
| 0x57-0x5C | 0x89-0x8E | Cha-Cha masks (Tri `lb_entry_unlock_flags`, 3U table 0xb049e0) |
| 0x115-0x12B | 0x20F-0x225 | Cha-Cha skills (3U triples at 0xb04926) |
| 0x46-0x4A | 0x78-0x7C | Poogie costumes 3-7 (3U menu 0x5E3614, table 0xC06CA0) |

- **Farm requests and fleet voyages** (`tri2u3/farmfleet.py`, data `tools/gen_farm_fleet.py`). The Tri decomp names
  are swapped: its `lb_ship_*` / `ship_0x4654` is the FARM, its `lb_farm_*` / `farm_plots_0x3F38` is the FLEET.
  - Farm: Tri slot 0x4654 = 3U block 0x5E24 (3G 0x6128): u8 level[4]; 3 requests of 8 B (u16 item, u16 bonus item,
    u8 cycles left, u8 cycles paid, u16 seed); u8 request slots. Per-quest tick Tri `lb_ship_voyage_tick`, 3U
    0x5d3428, 3G 0x5caa24 (cycles left - 1, emulated on converted files). Harvest of the cycles done Tri
    `lb_ship_holds_fill` (LCG `v * 0xB0 % 0xFF53`, rolls from weights {0,20,60,20} + 2 x (level - 1), chance per
    item level {95,80,70,60,60,60,60,0}, bonus items +10/+20 % and +2 rolls); price per cycle in resource points
    `lb_ship_price_get`. 3U goods / bonus lists: pointer arrays USA 0xbfffc8, 3G 0xbf6130 (identical; some Tri items
    dropped). 3U farm opening 0x5d0b20 sets levels 1/1 and slots (0x5E40) to 1.
  - Fleet: Tri slot 0x3F38 = 3U block 0x5B44 (3G 0x5D00), 3 boats of 12 B (u8 state 0 port / 1 back / 2 at sea,
    u8 sea grade, u8 level, u8 destination, s8 days, u8 bonus, u16 tackle item, u16 seed, u8 grade / bonus at
    departure). Destinations: 12 x {level, days, u16 cost} (Tri `lb_farm_seed_rows`, 3U 0xb9a944, 3G 0xb9092c),
    identical. 3U catch routine 0x60b424 reads the same fields (state 1, destination, departure grade/bonus).
- **Farm levels**: the 3U levels sit at block 0x5E24..0x5E27 (0-3 each). Award 32 needs every area at 3 or more.
- **Cha-Cha**: experience is the u32 at record +0xC. The level curve is the same in both games for levels 1-30
  (Tri 0x805D0C68, 3U 0xb00698).
- **Poogie**:
  - in both games the 8 costumes come in the same order; Tri flag 0x46 matches 3U flag 0x78, up to 0x4A → 0x7C;
  - worn costume at 3U block 0x5EC3, name at block 0x5EC2;
  - the 3U name list has three empty entries at 50-52, so a Tri name index of 50 or more moves up by 3.
  - without 3U flags 0xA6 (first visit to area 0x24, the farm: intro cutscene) and 0x91 (Poogie met: the next touch
    opens the first-meeting naming prompt) the game replays both. Area/Poogie routine 0x5e6750
    (3G: same checks at 0x5de3f4..0x5de4fc); naming screen 0x5cce28 (talk modes 0x17/0x49 also open it). Both flags
    are set when the Tri hunter is past the village intro (Tri progress 0x17). With 0x91 on the game still offers a
    rename 1 time in 32 (rand & 0x1F == 0): normal 3U behaviour.

## 9. Canteen

- **3U ingredient levels**: each category's level is the number of its three story flags that are set
  (function 0x606698). The flags are set by 0x6013DC.
  - meat 0x2E4-0x2E6, fish 0x2E7-0x2E9, grain 0x2EA-0x2EC, vegetables 0x2ED-0x2EF, dairy 0x2F0-0x2F2;
  - drinks 0x2F4-0x2F6, which need 0x2F3.
  - The flags come from "[Canteen]" quests and from talking to villagers.
- **The one Tri match**: "[Canteen] The Fisher King" (11107) is the same quest as Tri "Goldenfish Opportunity"
  (1002, 10011) and "Fine Kettle of Fish" (15012), with the same client and text. It sets fish flag 0x2E8.
- **Talks** (converted, `CANTEEN_TALK`): talk records of 16 bytes (u8 mode, 0, 0, u8 number of conditions, u16
  condition flag 1, u16 condition flag 2, u16 flag set, u8 0xFF = no other check, .., u16 first message):
  Itinerant Cook USA 0xb8b42e (3G 0xb81416): 0x1D -> 0x2FB, 0x23 -> 0x2FF; farm villager USA 0xb8cafa.. (3G
  0xb82ae2..): 0x1F -> 0x2F8, 0x28 + 0x2F8 -> 0x2F9, 0x48 + 0x2F9 -> 0x2FA; drinks USA 0xb8ec6a (3G 0xb84c52):
  0x64 -> 0x1F5. The setter (USA 0x6013DC, 3G 0x5f869c) then sets 0x2FB->0x2EA, 0x2FF->0x2EB, 0x2F8->0x2ED,
  0x2F9->0x2EE, 0x2FA->0x2EF, 0x1F5->0x2F3.
- **0x2FC (fish), 0x2FE (dairy), 0x2FD (grain)** are not talks: they are Moga village improvements bought from the
  Chief's Son (Npc 4). Offer table USA 0xb9ac68, 16-byte rows (u16 village phase, u16 flag needed, u16 flag needed,
  u16 cost row, s32 flag set, u32); list builder 0x5d6ae4 (phase check 0x5e0214 on the story phase tables 0xbffdb8 /
  0xbffe7c; an offer is hidden once its flag is set); purchase 0x5ca728 (cost rows at 0xb9aa86, 4 × (u16 item,
  s16 count), item 0xFFFF = resource points; then the flag through the unlock helper 0x5f2cb0 and the setter
  0x6013dc). The same table sells the farm expansions 0x7F-0x88, Cha-Cha's mask 0x89 and other village
  improvements. The three canteen rows: phase 0x10 + talk flag 0x32A → 0x2FC for 500 RP, Gobul Whisker, 10 Bone,
  3 Frog; phase 0x12 + 0x32B → 0x2FE for 500 RP, 10 Ivy, 10 Mega Nutrients, 2 Pale Extract; phase 0x1F + 0x32C →
  0x2FD for 800 RP, 5 Shroom Germ+, 5 Slagtoth Hide+, 2 Torrent Sac. The talk flags come from the Chief's Son's
  talk records (0xb88640: story flag 0x23 → 0x32A, 0x26 → 0x32B, 0x48 → 0x32C). Tri has no such purchase: the
  converter leaves them to the game.
  Checked with `tools/check_canteen.py` (game setter + level function USA 0x606698, 3G 0x5fd870).
- **Tri kitchen tier**: progress flags 0x23/0x28, set after the village urgent quests 2002/2004. There is no 3U
  counterpart.

## 10. Logs and recipes

- **Combination list**:
  - Tri recipes: PAL `main.dol` 0x6004d0 − 8 × 0x31 (131 × 8 bytes);
  - 3U recipes: `code.bin` file 0xa91ada − 8 × 0x6f (176 × 8 bytes, known bit at +6);
  - first ingredients: index rows (u16 item, u8 count, u8) at `main.dol` file 0x600760 and `code.bin` file 0xa91ce2;
  - matched on both ingredients and the result through the item map into `data/combos.json` (123 of 131).
- **Item log**: the 3U bitset at block 0x60B4 is checked by 0x99b5c0.

## 11. Looks

- **3U player model setup** (0x99B8B4) reads:

  | Block offset | Field |
  |---|---|
  | 0x1C | hair colour |
  | 0xA6 | clothing type |
  | 0xA7 | voice |
  | 0x5766 | facial features |
  | 0x5768 | clothing colour, RGBA |
  | 0x73E0 | skin colour, RGBA: a tint multiplied with the skin texture (a new hunter has white) |
  | 0x73E8 / 0x73EC | feature colours 1 and 2 (alpha 0 = off) |

- **Tri skin**: `tone = face_type + face_eye / 100` (0..3) blends the four textures `08/skin/?_skin.tpl`, from the
  darkest to the lightest.
- **Make-up**: Tri draws the eye colour (atlas cell) and one of 12 face paints per sex (beards, scars, war paint,
  eye masks, skull mask) from `facemake.tpl` (`face_makeup_set`, decomp fn_80047398.cpp). 3U has no eye colour (each
  face texture has its own eye) and its features are the face model's `make01`-`make03` layers (small masks in the
  64 × 64 face texture, tinted with the feature colours 1 and 2), different for every face: not converted.
- **3U skin**: a tint. The converter averages the four Tri textures (by sex) and writes the Tri tone as its ratio to the
  lightest one (`TRI_SKIN`), so the lightest Tri tone is the untinted 3U skin.
- The skin and clothing offsets agree with the MH3U Save Editor (Wii U offsets − 0x24).

## 12. Guild card and awards

- **Own card**: file 0x7A04..0x8804.
  - The card refresh `func_0099ac20` copies name, HR, gear, looks and play time, and unlocks title words.
    `tri2u3/card.py` reimplements it, with tables in `data/card_tables.json`.
  - Earned awards: 2 × u32 at card +0x7AC.
  - "Already announced" bits: block 0x7574.
  - Log entries: stride 0xA0 from card +0x168.
- **Award checks**: `func_00898d7c(this, i)`, 44 awards. Awards 2, 12, 24-28, 32-38 and 40 are granted by other
  game code, so the converter never carries them.
  - `tools/gen_award_tables.py` records the quests each check needs into `data/award_tables.json`.
  - `data/awards.json` maps Tri awards to 3U awards.

## 13. Other versions: 3U Europe, Monster Hunter 3G

- **3U Europe** (title `00040000000B1D00`): same code addresses as USA and the very same save file. Only the save folder
  differs. Tested in game.
- **3G** (Japan, Rev 1, title `0004000000048100`): same file size and guild card layout. The header word is 0x2B.
  The routines were matched function by function with the USA code (masked instructions + literal pools). The tables
  the converter relies on are byte-identical in the two games: quest order (US 0xc43370 / JP 0xc394d8), story phase
  pointers (0xbffdb8 / 0xbf5f20, 0xbffe7c / 0xbf5fe4), recipes, equipment counts (0xb02854 / 0xaf7840), card title rows
  and monster rows (0xb075f8 / 0xafc5b4, 0xb07770 / 0xafc72c), and crowns for all 86 monsters. The award check
  (0x898d7c / 0x88eebc) has the same 44 cases. Items: 3G has 1533; 3U appends its new ones after them.
- **3G block layout** (block offsets, 3U → 3G):

  | 3U | 3G | content |
  |---|---|---|
  | 0x0000-0x56C0 | same | character, pouches, boxes, equipment |
  | 0x5708-0x576C | +0x18 | recipe bits, card looks, clothing |
  | 0x576C / 0x5818 / 0x58C4 | 0x5784 / 0x5884 / 0x5984 | kills, captures, sizes: 86 entries → 128 |
  | 0x5A1C-0x5A24 | +0x188 | quest points, HR |
  | 0x5A24-0x5B2C | +0x1A0 | ..., resource points |
  | 0x5E24-0x5E42 | +0x304 | farm levels |
  | 0x5E46 (0xE8) | +0x468 | story / event flags, Poogie |
  | 0x60B4 | 0x65C4 | item log |
  | 0x617C | 0x668C | equipment register; per-kind bases 3G 0xc39b68 (smaller areas, 2000 bytes) |
  | 0x6E74 | 0x6E5C | quest-clear bits |
  | 0x6EC0-0x757C | −8 | Cha-Cha, looks, title words (0x7478 → 0x7470), announced awards |

- **Full layout for moving a played hunter (`tri2u3/xregion.py`)**. The save is the raw sUserData block: the save
  writer (USA 0x99dd54, 3G 0x99364c) stores 4 RNG words at block 0x56C8 (3G 0x56E0) and memcpys 0x7A00 bytes, so the
  layout is the struct layout. Every range below was read from code reached through the sUserData pointer (USA
  0xc43360, 3G 0xc394c8; obj + 0x18 = block) or through the same routine in both games (new-character routine
  0x99b128 / 0x990ae8, card refresh 0x9992d4 / 0x98ecc8, addGaugeValue 0x99a7f0 / 0x9901b0, 0x99da4c / 0x993344,
  0x5edb40, 0x998db4 / 0x98e7a0). Block offsets, 3U → 3G:

  | 3U | 3G | content |
  |---|---|---|
  | 0x0000-0x56C8 | same | character, pouches, boxes, equipment, 24 equipment sets (0x4FA8, 0x4C each, name at +0x38) |
  | — | 0x56C8-0x56E0 | 3G only |
  | 0x56C8-0x576C | +0x18 | RNG words, 0x0F91 words, recipe bits 0x5708, card looks |
  | 0x576C / 0x5818 / 0x58C4 | 0x5784 / 0x5884 / 0x5984 | kills, captures, sizes: 86 entries → 128 |
  | 0x5A1C-0x5A24 | +0x188 | quest points, HR |
  | 0x5A24-0x5B2C | +0x1A0 | ..., resource points 0x5B28 |
  | 0x5B2D | 0x5CCF | byte copied to the card |
  | 0x5B30 | 0x5CD4 | resource points earned in total (u32) |
  | 0x5B34-0x5B68 | +0x1BC | 4 floats, Hunting Fleet boats 0x5B44 |
  | 0x5B68-0x5B6B | 0x5D5D | three new-hunter bytes (0x2C, 9, 0x10) |
  | 0x5B6C-0x5E24 | +0x1F4 | 0x2AC-byte record table, ..., presents taken 0x5E22 |
  | 0x5E24-0x5E46 | +0x304 | farm |
  | 0x5E46-0x5F5A | +0x468 | story / event flags, Poogie, ... |
  | 0x5F5A / 0x6006 | 0x63C2 / 0x64C2 | two u16 per-monster arrays (0x5edb40): 86 entries → 128 |
  | 0x60B2-0x617C | +0x510 | item log (0xC8 bytes) |
  | 0x617C | 0x668C | equipment register (per-kind areas, see above) |
  | 0x6E74-0x6ECA | −0x18 | quest-clear bits, flags up to 0x6EC9 (0x005ddb3c) |
  | — | 0x6EB2-0x6EC2 | 3G only |
  | 0x6ECA-0x758C | −8 | Cha-Cha, looks, title words, announced awards 0x7574, 24 × 5 bits at 0x757C (0x998db4) |
  | — | 0x7584-0x75A4 | 3G only |
  | 0x758C-0x79E8 | +0x18 | the rest of the block (updateLotteryTable 0x758C, ...) |
  | 0x79E8-0x7A00 | — | 3U only (zero) |

  Unaccounted bytes (3U 0x5B2C, 0x5B2E-0x5B2F, 0x5B6B) are zero in every save seen; the move reports any changed
  byte with no place in the other game. Exclusive ids come from the name lists (`DUMMY` in the other game):
  `tools/gen_xregion.py` → `data/xregion.json`.
- **Item table** (for the merge): USA `code.bin` address 0xb92a78 (3G 0xb88a60), 20 bytes per item (ids < 1533):
  u8 type, u8 rarity, u8 flags, u8 pouch max, u8 icon, u8 colour, u16 text, ..., u32 buy price +0x0C, u32 sell
  price +0x10 (same record as Tri's `Item_data`). Flag bit 0 = Account Item: exactly the 38 items whose description
  ends with "(Account Item)". Box stacks hold 99. Zenny and resource points are capped at 9,999,999
  (addClampCounter, addGaugeValue). `tools/gen_u3_items.py` → `data/u3_items.json`.
- **Check of the full layout**: `tools/check_xregion.py <file>` moves a hunter and runs each game's own card refresh
  and all 44 award checks on its own file: same card, same awards (two 3U hunters, one played 40 h, and a 3G hunter).
  3G → 3U → 3G is byte-identical; 3U → 3G → 3U differs only by the register marks 3G has no room for. In game, the
  40-hour 3U hunter moved to 3G loads with the same file-select data and fleet goods.
- **Check**: `MH3_REGION=jp tools/compare_engines_3g.py` runs 3G's own story chain, unlock helper (0x5e9fe0), card
  refresh (0x9905e0) and award check on the 3G-laid-out file. Result: 30 variants × 2 modes, byte-identical, with no
  write outside the known fields. In game, 3G loads the converted file and saves it back unchanged.

## 14. Files in `tri2u3/data/`

| File | Content | Built by |
|---|---|---|
| `maps.json` | Tri → 3U ids: items, equipment, skills, jewels, quests, monsters, plus names | `tools/build_maps.py` |
| `story_tables.json` | story chain results and advance rules | `tools/gen_story_tables.py` |
| `card_tables.json` | guild card monster rows, crown thresholds, title rows | `tools/gen_card_tables.py` |
| `award_tables.json` | quests needed by each award check | `tools/gen_award_tables.py` |
| `awards.json` | Tri award names and their 3U equivalents | by hand, from both games' texts |
| `armor_slots.json` | jewel slots of every 3U armour piece | `tools/gen_armor_slots.py` |
| `armor_levels.json` | 3U armour level caps and default dyes, Tri default dyes, refunds | `tools/gen_armor_levels.py` |
| `tri_sell.json` | Tri sell price of every item (com_data.rso `Item_data` +0x10): items with no 3U item are sold | `tools/gen_tri_prices.py` |
| `farm_fleet.json` | farm request and fleet tables: Tri goods / harvest / destinations, 3U goods and bonus lists | `tools/gen_farm_fleet.py` |
| `bowguns.json` | Tri bowgun part make costs and frame upgrade costs | `tools/gen_bowgun_tables.py` |
| `combos.json` | Tri recipe bit → 3U recipe bit | `tools/gen_combos.py` |
| `award_items.json` | furnishings and commodities counted by two awards | `tools/gen_award_tables.py` |
| `newgame_block.bin` | 3U new-game user block | the game's new-game routine, run in an emulator |
| `u3_items.json` | sell price and Account Item flag of every item (merge: full item box) | `tools/gen_u3_items.py` |
| `xregion.json` | items and equipment present in only one of 3U and 3G (moving a hunter between them) | `tools/gen_xregion.py` |
| `newgame_block_3g.bin` | 3G new-game user block | 3G's new-game routine (0x990ae8), run in an emulator |
| `charms.json` | 3U / 3G charm generation lists and slot weights | `tools/gen_charms.py` |
| `approx.json` | Tri items that become a different 3U item (20 jewels 3U lacks, Jhen Mohran materials), with the text of the report | `tools/gen_approx.py` |
| `u3_sizes.json` | smallest and largest size of each 3U / 3G monster (quests and Moga Woods) | `tools/gen_sizes.py` |

## 15. Talismans and charm tables

- **Generation**: USA 0x897d40, 3G 0x88de80 (same code; only branch targets and data addresses differ, the tables are
  byte-identical). Charm items 37 Mystery, 38 Shining, 39 Timeworn, 40 Enduring. List pointers at 0xc41d24 (T1, T2 per
  item; 3G 0xc37e8c), slot weights at 0xc41d44 + 0x54 * k (21 rows x 4 bytes).
  - Skill 1: row `rand % n1` of T1 (n1 = 60, 62, 35, 55). Rows: u8 skill tree, u8 ?, s8 min, s8 max.
  - Skill 2: only if `rand % 100` is at least 100 / 35 / 25 / 20 (Mystery never), then row `rand % n2` of T2
    (n2 = 62, 57, 83).
  - Points: when max > 0 and min <= 0, `rand & 1` picks 1..max or min..0; otherwise min..max. 0 points drops the skill;
    the same skill twice drops skill 2; skill 2 moves up when skill 1 is gone.
  - Score = sum of points / (row max * 0.1f) (negative points count 0), clamped to 0..20. Slots = weights row
    `int(score)` against `rand % 100`. Type from `slots * 2 + score`: Mystery Pawn / Bishop (>= 8), Shining Knight /
    Rook (>= 8), Timeworn Queen / King (>= 8) / Dragon (>= 13), Enduring Hero / Legend (>= 10) / Creator (>= 16).
- **Charm table**: every number comes from channel 1 of the random ring (func 0x590c80: x -> 176 * x mod 65363, 0
  counts as 1; ring object at *0xc3b978 + 0x20, 3G *0xc31ae0). The 4 channels are saved at block 0x56C8 (3G 0x56E0)
  by `sUserData_pack` 0x99dd54 and loaded back by `sUserData_unpack` 0x99dd00 (3G 0x99364c / 0x9935f8), so a hunter
  stays on the cycle of its channel 1 forever. The ring has 17 cycles: 12 of 5400 values, 2 of 200, 3 of 54. These are
  the players' "charm tables". Each full table can produce about 12,800 different talismans, about 10 % of all those
  possible.
- **Checked**: 39 of the 40 talismans of a played 3U hunter can be produced by its own table (the other one is the
  Auto-Guard +10 event talisman). In the emulator the channels read right after the load equal the file's, in 3U and
  3G.
- **Converter**: hunter files built from the new-game block had all channels at 0, so every converted hunter was on the
  same table, and about 3 in 4 Tri talismans could not come out of 3U at all (Tri has fixed rows with fixed points).
  Now each conversion gets 4 random channels on full cycles (`charms.random_channels`) and every Tri talisman becomes
  the closest one the hunter's table can produce (`charms.Legalizer`: fewest skill points changed, a slot counting 2
  points). A merge keeps the table of the most advanced hunter and converts the Tri hunters again for it.
- **Rejected**: computing the Tri random states that produced a talisman and running the 3U routine on them. A Tri
  talisman comes from about 8 states, which give about 7 different 3U talismans; some have no Tri state at all; the
  value of the talisman is lost; and the converted hunters would all have to sit on Tri's cycle (the one holding 16),
  one table for everyone.

## 16. Monster sizes

- **Roll**: USA 0x5c0754 (the same routine as Tri's `em_size_scale_pick`): size = base + pct − 100, pct from a
  weighted row {u16 weight, u16 min, u16 max} of size table `variant` (rows end at weight 0xFFFF). Base 0 = 100 %.
  The 34 tables are reached through the pointer array at 0xc39f04 (index 0 = none; 3G 0xc3006c), stored by the enemy
  manager set-up (literal at 0x5c0028). The tables are byte-identical in 3G, and 13 of them are Tri's.
- **Base size and table**:
  - quests: `.quest` files (`rQuestData`, loader `rQuestData_vf11` 0x15bc4c; 'QTDS' version 5; text fields are 5
    languages in 3U and 1 in 3G) hold 5 monster records of 11 bytes: byte 0 = monster, byte 8 = base size, byte 9 =
    size table. The game reads them back by monster with 0x62e428 (size) and 0x635110 (table);
  - Moga Woods (`sFreeQuest`): 41 records of 16 bytes at 0xc00118 (byte 0 = monster, u16 +10 = base size, u16 +12 =
    table; 3G 0xbf6280), copied into the hunter's file at 0x5B70 by the new-hunter set-up 0x603aa4. A 40-hour 3U file
    still holds them unchanged.
- **Ranges** (`tools/gen_sizes.py` → `data/u3_sizes.json`): most large monsters 88–125 %, Gigginox and Barioth 90–118,
  Deviljho 88–130, Great Baggi 80–140, Arzuros 88–150, Nibelsnarf 88–230, story and siege monsters 100. 3U and 3G
  give the same ranges.
- **Tri**: every monster of Tri's own quests has exactly the same range in 3U, so a size earned in Tri is a size 3U
  can give. The converter still brings any size outside the 3U range back to the nearest size inside it and lists it
  in the report (a size from an online event quest could fall outside).
