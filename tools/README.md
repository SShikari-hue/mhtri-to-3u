# Developer tools

The app (`tri2u3/`) needs nothing but the Tri save: everything it knows about the two games is in `tri2u3/data/`.
These tools rebuild that data from the games and check the app against the game's own code.

They need files extracted from your own copies of the games. None are included.

| Variable | Default | What it points to |
|---|---|---|
| `MH3U_CODE` | `rom3u/code.bin` | the decrypted, decompressed `code.bin` of MH3 Ultimate (USA, sha1 `fa3c347c61a61ed85a163d24192e822d9e73948a`) |
| `MH3U_ROMFS` | `rom3u/` | the extracted MH3U RomFS (decompressed arc files) plus `code.bin` |
| `MHTRI_DATA` | none | the DATA partition of the Tri PAL disc: the folder holding `files/` and `sys/main.dol` |

The tools that run game code also need `unicorn` (`pip install unicorn`).

## Table generators

| Tool | Writes | What it records |
|---|---|---|
| `gen_story_tables.py` | `data/story_tables.json` | the 3U story chain (village/port) for every target, and which key quests let the game advance by itself |
| `gen_award_tables.py` | `data/award_tables.json` | which quests each quest-based award check needs |
| `gen_card_tables.py` | `data/card_tables.json` | guild card monster rows, crown thresholds, title unlock rows |
| `gen_armor_slots.py` | `data/armor_slots.json` | jewel slots of every 3U armour piece |
| `gen_weapon_slots.py` | `data/weapon_slots.json` | jewel slots and number of data rows of every 3U / 3G weapon kind |
| `gen_tri_forge.py` | `data/tri_forge.json` | what each Tri weapon / armour piece cost at the smithy or shop (refund of pieces 3U lacks) |
| `gen_equip_approx.py` | `data/equip_approx.json` | Tri "+" pieces 3U lacks whose base piece (same name) exists in 3U |
| `gen_armor_levels.py` | `data/armor_levels.json` | armour level caps, default dyes, cost of the Tri levels 3U does not have |
| `gen_tri_prices.py` | `data/tri_sell.json` | Tri item sell prices (items with no 3U equivalent are sold for zenny) |
| `gen_farm_fleet.py` | `data/farm_fleet.json` | farm request and fleet tables of both games (Tri goods, harvest, destinations; 3U lists) |
| `gen_u3_items.py` | `data/u3_items.json` | 3U/3G item sell prices and Account Item flags (merge) |
| `gen_xregion.py` | `data/xregion.json` | items and equipment that exist in only one of 3U and 3G (from both games' name lists) |
| `check_xregion.py` | (check) | moves a hunter 3U ⇄ 3G and runs each game's card refresh and award checks on its own file: results must match |
| `check_canteen.py` | (check) | canteen levels of a converted file read with the game's own setter and level function |
| `compare_quest_texts.py` | (check) | full text comparison of the Tri quests with no 3U match against every 3U quest |
| `gen_combos.py` | `data/combos.json` | combination recipes that are the same in both games |
| `gen_bowgun_tables.py` | `data/bowguns.json` | Tri bowgun part make costs and frame upgrade costs |
| `build_maps.py` | `data/maps.json` | Tri → 3U item, equipment, skill, jewel, quest and monster maps |
| `gen_charms.py` | `data/charms.json` | 3U / 3G talisman generation lists and slot weights (charm tables) |
| `gen_approx.py` | `data/approx.json` | Tri items that become a different 3U item, with the report text (needs `MHTRI_DATA`) |
| `gen_sizes.py` | `data/u3_sizes.json` | smallest and largest size each 3U / 3G monster can have (quests + Moga Woods); needs both RomFS |
| `gen_hr_points.py` | `data/hr_points.json` | Hunter Rank point curves of Tri (main.dol) and 3U / 3G (code.bin, checked equal) |

`build_maps.py` uses the quest title lists of both games in `tools/data/`, and `textfmt.py` reads the two games' text
formats.

## Checks

- **`oracle/`**: the same conversion steps, done by running the game's own code in an ARM emulator (unicorn).
- **`compare_engines.py <data00> [n]`**: converts the given Tri save and `n` random variants of it with both the app
  and the oracle, and checks that the outputs are identical byte for byte.

See [GAME_DATA.md](../GAME_DATA.md) for what each table means.

- **`compare_engines_3g.py <data00> [n]`** (`MH3_REGION=jp`, needs `rom3g/code.bin`): the same comparison against
  Monster Hunter 3G's code, on the file laid out by `tri2u3/region3g.py`; it also fails if the 3G code writes outside
  the fields that module carries.