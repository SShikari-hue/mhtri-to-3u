# MHTri -> MH3U/MH3G save converter

This program converts a **Monster Hunter Tri** (Wii) hunter into a **brand-new Monster Hunter 3 Ultimate** (3DS)
hunter file. The 3U game has no way to import a Tri save, and this program fills that gap. It does three things:

- **Convert** a Tri hunter into a new MH3 Ultimate (North America / Europe) or Monster Hunter 3G (Japan) hunter;
- **Move** a hunter you play on 3DS between MH3 Ultimate and Monster Hunter 3G, both ways;
- **Merge** any number of Tri hunters and MH3 Ultimate / 3G hunters into one new hunter that adds them all up.

It only reads your saves: no game files are needed. It writes a separate hunter file (`user1`, `user2` or `user3`)
that you put into an empty save slot, and a report of what was carried over exactly, what was approximated and
what could not be carried over.

> **Status** (v1.7.1): complete. Everything a Tri save holds that has a counterpart in 3U is carried over, including
> farm requests and fleet voyages still under way; what 3U has no equivalent for is listed in the report (see
> [Limits](#limits)). Works with **every version of Tri** (Europe, North America and Japan) and every 3DS target (MH3
> Ultimate North America / Europe and the Japanese Monster Hunter 3G). Moving between 3U and 3G and merging hunters
> work for played hunters too. All of it is tested in the real games and checked against the games' own code. The
> [roadmap](#roadmap) is closed. By design it never marks as cleared a quest you did not play (except the port key
> quests the automatic mode needs, listed in the report) and never gives what the game makes you buy or earn in 3U
> (canteen levels from quests or from the Chief's Son's village improvements). Always back up your saves first.

### Supported versions

| Tri save (Wii) | → MH3 Ultimate, North America / Europe | → Monster Hunter 3G (Japan) |
|---|---|---|
| Europe (`524d4850`) | yes | yes |
| North America (`524d4845`) | yes | yes |
| Japan (`524d484a`) | yes (the hunter name must use Latin letters) | yes (Japanese names kept, up to 6 characters) |

The three Tri versions share the same save layout, item, equipment and quest ids: the program reads any of them
without being told which one it is. Japanese hunter names are read from Shift-JIS. Checked with a European save, an
American save and a hunter created and saved by the Japanese game.

### Merging hunters into a new one

*Merge hunters into a new one* (first screen of the app) builds a **new** hunter that is the sum of any number of
Tri hunters and MH3 Ultimate / 3G hunters, for the game you choose (3U North America / Europe or 3G). Every source
is only read. You pick which hunter's name, looks and worn gear to keep.

| What | How it is combined |
|---|---|
| Zenny, play time, resource points | summed (zenny and resource points capped at 9,999,999, like the games) |
| Item box (and the other hunters' pouches) | same items summed, stacks of 99; if the 1000 slots are not enough the Account Items (the items that only exist to be sold) are sold, then every item is cut to at most 6 stacks |
| Equipment box | every piece of every hunter (1000 places); the kept hunter's worn gear and equipment sets stay as they are |
| Monster kills and captures, weapon use on the guild card | summed |
| Smallest / largest monster sizes | the smallest and the largest of all |
| Quests cleared, recipes, item log, equipment register, titles, awards | union |
| Story and Hunter Rank | from the most advanced hunter; the unlocks of all of them are added (farm, fleet, Cha-Cha masks and skills, Poogie costumes, canteen) |
| Farm and fleet levels | the highest |
| HR points, Cha-Cha / Kayamba experience | the highest; with the option "Add up" (GUI) or `--sum-hr-points` / `--sum-companion-exp` (command line) the hunters' values are added up instead (HR points capped at 9,999,999, companion experience at 999,999, like the games) |
| Name, looks, voice, worn gear, equipment sets, pouches | from the hunter you keep |

Each Tri hunter goes through the normal conversion first (same rules and report); gear the chosen game does not
have is taken out and listed, as in the move below.

```
python -m tri2u3.merge <new file> --tri data00[:character] [--tri ...] --u3 user1 [--u3 ...] --target us|eu|jp \
                       [--identity N] [--name NAME] [--port auto|manual] [--sum-hr-points] [--sum-companion-exp]
```

### Moving a hunter between MH3 Ultimate and Monster Hunter 3G

The program can also move a hunter you already play on 3DS from one game to the other, both ways (app: *Move a
hunter between MH3 Ultimate and Monster Hunter 3G* on the first screen; command line below). No Tri save is involved.

| Hunter file (3DS) | → MH3 Ultimate, North America / Europe | → Monster Hunter 3G (Japan) |
|---|---|---|
| MH3 Ultimate, North America / Europe | same file, nothing to do | yes |
| Monster Hunter 3G (Japan) | yes (the hunter name must use Latin letters) | — |

North American and European 3U already share the very same hunter file: copy `user1`-`user3` from one save
folder to the other. 3G keeps the same data at other places in the file, so it needs the move. Everything is
carried over, except:

- **equipment and items that exist in only one game**: 3G's collaboration gear (26 weapons, 67 armour pieces, about
  27 tickets and items) is not in 3U, and 3U's DLC gear (19 weapons, 18 items such as the coins and Medal Vouchers)
  is not in 3G. They are taken out and listed in the report; a piece you were wearing leaves its slot empty;
- **equipment register marks**: 3G keeps "obtained" marks for fewer pieces of each kind than 3U, so some marks are
  left out going to 3G (the pieces themselves all stay).

```
python -m tri2u3.xregion <user1|user2|user3 of either game> <new file> [--name NAME]
```

Checked by running each game's own guild card refresh and award checks on the file before and after the move
(identical results), and in the real 3G game: a 40-hour 3U hunter loads in 3G with the same name, looks, gear,
HR, play time, money and fleet goods.

## Contents

- [Supported versions](#supported-versions)
- [Merging hunters into a new one](#merging-hunters-into-a-new-one)
- [Moving a hunter between MH3 Ultimate and Monster Hunter 3G](#moving-a-hunter-between-mh3-ultimate-and-monster-hunter-3g)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [What is carried over](#what-is-carried-over)
- [Design choices](#design-choices)
- [Limits](#limits)
- [Roadmap](#roadmap)
- [For developers](#for-developers)
- [Credits](#credits)
- [License](#license)

## Quick start

### Get the Tri save

The Tri save is one of the files `data00`-`data05` in the game's Wii save folder (one per game FILE in the Tri
menu: FILE1 = `data00`, FILE2 = `data01`...).

- **Dolphin**: `<Dolphin user folder>/Wii/title/00010000/<title>/data/nocopy/data00`. The title folder is `524d4850` for
  the European game, `524d4845` for the American one and `524d484a` for the Japanese one.
- **Real Wii**: you need a NAND dump made with homebrew. The SD-card export from the Wii menu is encrypted.

### Run the converter

**App.** Download it from the [Releases page](https://github.com/SShikari-hue/mhtri-to-3u/releases/latest):

| System | File |
|---|---|
| Windows (most PCs) | `MHTri-to-MH3U-MH3G-windows-x64.exe` |
| Windows on ARM | `MHTri-to-MH3U-MH3G-windows-arm64.exe` |
| Linux (most PCs) | `MHTri-to-MH3U-MH3G-linux-x64.AppImage` |
| Linux on ARM | `MHTri-to-MH3U-MH3G-linux-arm64.AppImage` |

On Linux, make the file executable first (`chmod +x MHTri-to-MH3U-MH3G-linux-x64.AppImage`, or Properties →
Permissions). The Windows executables are not signed yet (see the [code signing policy](CODE_SIGNING_POLICY.md)),
so Windows SmartScreen may warn about them. You can also run it from source with Python 3.10+ and Tk:

```
python -m tri2u3.gui
```

The first screen offers the three functions:

- **Convert a Tri hunter**: pick your game, **MH3 Ultimate (North America / Europe)** or **Monster Hunter 3G
  (Japan)**; then **Automatic** or **Manual** conversion (see [Port story](#port-story-automatic-or-manual)); then the
  Tri `data00` file, the character, the hunter name, the save slot and an output folder.
- **Move a hunter between MH3 Ultimate and Monster Hunter 3G**: pick the hunter file (`user1`-`user3`) of either
  game, the name, the save slot and an output folder (see [Moving a hunter](#moving-a-hunter-between-mh3-ultimate-and-monster-hunter-3g)).
- **Merge hunters into a new one**: add Tri saves and 3U / 3G hunter files, pick the hunter whose name and looks you
  keep, the game of the new hunter, the name, the save slot and an output folder (see [Merging](#merging-hunters-into-a-new-one)).

**Find in Dolphin** finds the Tri save folder by itself. If Dolphin has saves of more than one Tri version (Europe,
North America, Japan), the app asks which one to use, then which `data0X` file if there are several.

**Find in Azahar**, under the output folder, finds the save folder of the game you are writing for in Azahar (also
Lime3DS and Citra). If there are several (for example 3U North America and Europe), the app asks which one. The game
must have saved at least once. The hunter file then goes **straight into the game's saves**, without a subfolder.
The app picks a free slot. If you choose a slot that is taken, the hunter there is never overwritten: you choose
whether it moves to a free slot of the same game or out of the game, into a new folder inside a folder you pick
(from there you can put it back later). It is copied and checked before the slot is freed. The report says where it
went. Close the game in the emulator first.

In the merge, **+ 3U / 3G hunter from Azahar** lists the hunters in Azahar's MH3 Ultimate and 3G save folders: tick
the ones to add.

With a folder you choose yourself, the app creates a new folder inside it containing:
- the hunter file;
- `report.txt`;
- `README.txt`, with the install steps for a 3DS (Checkpoint) or a 3DS emulator.

**Command line** (conversion; the move and the merge are `python -m tri2u3.xregion` and `python -m tri2u3.merge`,
see their sections above):

```
python -m tri2u3 data00 user2 --port auto --report report.json
```

| Option | Meaning |
|---|---|
| `--target us\|eu\|jp` | game version: `us` 3U North America (default), `eu` 3U Europe, `jp` Monster Hunter 3G |
| `--slot N` | Tri character slot, 1-3 |
| `--port auto\|manual` | how the port story is converted |
| `--name NAME` | hunter name in 3U (at most 10 characters) |
| `--no-story` | do not advance the 3U story (not recommended) |
| `--hr N` | force the Hunter Rank (not recommended, see below) |
| `--force` | overwrite an existing output file |

### Install the hunter file

The same steps hold for every file the program writes (conversion, move, merge), for MH3 Ultimate and for 3G. The
slot you write into **must be empty** in the game. The program never touches existing hunters; slot 1 (`user1`)
is usually your main hunter.

- **3DS with Checkpoint**:
  1. Make a backup of the game.
  2. Copy the file into that backup's folder.
  3. Restore the backup.
- **Azahar, Lime3DS, Citra**:
  1. Close the game.
  2. Right-click the game and choose *Open Save Data Location*.
  3. Copy the file there.

The North American and European 3U use the very same file, so `--target eu` gives the same output as `us`; only
the save folder differs (title `00040000000AE400` USA, `00040000000B1D00` Europe). Monster Hunter 3G
(`0004000000048100`) needs `--target jp`: 3G stores some fields at other offsets, so the file is laid out for it.
In 3G the name entry is Japanese: a name with letters outside plain Latin may not display correctly.

### If the app does not work

Start it with `--selftest`: on Linux `./MHTri-to-MH3U-MH3G-linux-x64.AppImage --selftest` in a terminal; on
Windows `MHTri-to-MH3U-MH3G-windows-x64.exe --selftest` (from the Run box or a shortcut), which shows the result in a
window. It runs every function on made-up data and reads or writes
nothing of yours: conversion to both games, move both ways, merge, Japanese names, emulator folder search, the
window toolkit and, on Linux, the desktop's file dialogs. Each line says `ok` or `FAIL` with the reason: include
it in a bug report. The same test runs on every release build before it is published.

## How it works

The converter **builds the 3U file from scratch** and never patches an existing one.

1. **Start from a new 3U hunter.** It starts from the exact state the 3U new-game routine writes, recorded once from
   the game's own code.
2. **Copy what both games store the same way.** Name, looks, zenny, play time, resource points, hunting log, Cha-Cha
   experience, the equipment register, farm requests and fleet voyages can be copied directly, because both games
   record them the same way.
3. **Translate ids.** Tri and 3U number items, equipment, jewels, skills, monsters and quests differently. Every id
   goes through a map built from the official English names of both games. Where 3U renamed something, a manual
   override is used, added only after comparing the full game texts.
4. **Replay progress with 3U's own rules.** Story progress, farm levels and request slots, fleet boat levels, Cha-Cha
   masks and skills, and Poogie costumes are not copied as raw bits:
   - They are reproduced the way 3U itself would unlock them.
   - The 3U story chain, for example, advances one step at a time and only when its key quests are cleared. The
     converter replays it with tables recorded from the game's own code.
   - So the result is a state the game can actually reach, not an arbitrary one.
5. **Verify instead of assuming.** The guild card is filled in by a reimplementation of the game's own card
   routine. A Tri award is carried over only if 3U has the same award *and* 3U's own requirement check accepts the
   converted hunter.
6. **Report everything.** Each item in the report falls into one of four groups:
   - *Done*;
   - *Carried over approximately*;
   - *Not carried over*;
   - *Deep discrepancies*: things that differ in a way you should know about before playing.

The 3U-side logic was rebuilt from 3U's `code.bin` and checked against an ARM emulator running the original game code
(`tools/oracle/`). On hundreds of randomised conversions both produce byte-identical files. The app itself ships only
the resulting tables, so it needs neither the game nor an emulator.

All offsets, tables and code addresses are listed in **[GAME_DATA.md](GAME_DATA.md)**.

## What is carried over

| Area | What happens |
|---|---|
| Character | Name, sex, face, hair and hair colour, voice and clothing colour are copied. The skin colour is approximated. |
| Zenny, play time, resource points | Copied (zenny is capped at 9,999,999). |
| Items | The pouches and the box all go into the 3U item box, merged in stacks of 99. Items that don't exist in 3U (e.g. Cricket, Waterblock Seed, Giggi Stinger) are sold at their Tri price and the zenny is added. |
| Equipment | Weapons and armour are converted, and the worn set stays worn. Tri's online event weapons came in colour versions ((R), (Y)...) that were separate weapons; 3U has one of each, so they become that one (listed in the report). Tri's "+" monster armour becomes 3U's "S" piece (Rathian Coat+ -> Rathian Coat S). Tri's online "+" pieces 3U has no "+" or "S" version of (Helios+, Selene+, Yamato+, Mutsu+, Hinata+, Amagi+ armour, Barbarian Blade+, Inceadeus+...) become the 3U piece their base piece becomes (Yamato Muneate+ -> Yamato Doate, Hinata Kote+ -> Hyuga Kote). Only Steel+ has no 3U piece at all. Pieces 3U does not have at all are refunded with what they cost at the Tri smithy or shop (pieces Tri never sold or made, like event earrings, have nothing to refund). Seven Tri event weapons (Tenebra, Tenebra D, Rising Soul, Sinister Saints, Lion's Bane, ML001: Baltzenger, Banderlance "Byakko") count as missing: 3U lists their names but has no weapon data for them, in 3U as in 3G. |
| Equipment sets | Not carried over: register them again in 3U (all the pieces are in the box). The 3U sets get the game's default names ("Set 1"... in 3U, "セット1"... in 3G), as for a hunter made in the game. |
| Talismans | Every converted hunter gets a random charm table (one of the 12 full ones), as a hunter made in 3U does. 3U makes talismans with other rules and point limits than Tri, so a Tri talisman that 3U could never give this hunter becomes the closest one its table can make (same skills and slots where possible, points cut to the 3U limit). The report lists every change. |
| Armour level | Every piece keeps its upgrade level. If the 3U piece stops earlier (only the Skull Mask: level 5), the levels above are refunded in zenny and materials. The defence is 3U's own value for that level. |
| Armour colour | Pieces you recoloured keep the colour, if 3U lets you recolour that piece; the others get 3U's default colour. |
| Jewels | Socketed jewels go back into the same pieces, following 3U's slot rules; jewels that no longer fit go to the box. A Tri jewel 3U does not have (20 of them, e.g. Leaping Jewel) becomes the 3U jewel of the same skill closest in size and points; the report lists each one with both values. |
| Bowguns | A frame, barrel and stock from the same series become that series' first 3U bowgun. The cost of the frame upgrades is refunded. Other parts are refunded (see below). |
| Quests | Every Tri quest that exists in 3U is marked as cleared, including the Loc Lac online quests that 3U kept under a new name (same objective, client and description: full text comparison of all quests). A Loc Lac quest whose 3U twin is a port urgent quest is not marked, so the story and HR only advance with what you played. |
| Story | The village and port stories are advanced to where you were in Tri, using 3U's own rules. |
| Hunter Rank | Comes from the port urgent quests, as in 3U (see below). |
| Farm, fleet | Farm levels and request slots and the Hunting Fleet boat levels are unlocked as in Tri. Farm requests and fleet voyages still under way carry on in 3U where they were: both games keep the same records, destinations and farm goods. A request for an item 3U does not grow (e.g. Waterblock Seed) gets the harvests already done (computed the way Tri does) and a refund of the cycles left in resource points. |
| Argosy | Tri's Argosy barters are immediate, so nothing is under way; the 3U Argosy (stopovers, Commodities) starts as for a new 3U hunter. |
| Cha-Cha | Experience, masks and skills are carried over. Kayamba gets Cha-Cha's experience when he joins, as the game does. |
| Poogie | Name, worn costume and unlocked costumes are carried over. The first farm visit and the Poogie's first meeting are marked as done, so 3U does not ask for its name again. |
| Canteen | Levels that 3U gives by talking (Itinerant Cook: grain; farm villager: vegetables; drinks) are set when your converted progress already allows those talks. The one 3U "[Canteen]" quest that exists in Tri ("The Fisher King") is marked cleared if you cleared it in Tri, with its level. The other "[Canteen]" quests are never marked cleared: play them in 3U. The three levels sold by the Chief's Son as village improvements are left to buy in 3U. |
| HR points | Tri's HR points become the 3U points of the same HR, with the same share towards the next rank (3U needs more points per rank: Tri HR 77 = 3U HR 77). Up to HR 8, 3U raises HR only with the port urgent quests; the points count from then on. The Felyne in Port Tanzia gives a present every 20000 points, as in 3U. |
| Logs | The hunting log (kills, captures, sizes), item log, equipment register and known combination recipes are carried over. Tri's four Bnahabra counters go into 3U's single one (capped at 9999, as in 3U). |
| Guild card | Filled in as the game does. Awards are carried over when 3U confirms them. |

## Design choices

### Never overwrite

- The Tri save is only read.
- The output is a new file. On the command line it refuses to replace an existing file unless you pass `--force`.
- The app always creates a new folder.

Write into an empty 3U slot only. Your other hunters and the 3U `system` file are never touched. The only exception
is a taken slot you choose in the app with **Find in Azahar**: the hunter in it is moved (to a free slot or to a
folder you pick), never deleted or overwritten.

### Port story: automatic or manual

In 3U, Hunter Rank rises **only** by clearing the port urgent quests, one rank at a time. Tri's online HR has no
direct equivalent, so the converter offers two modes:

- **Automatic** (`--port auto`): your hunter arrives where you were in Tri.
  - The port key quests you are missing are marked as cleared, with no rewards, and listed in the report.
  - The Tanzia story and HR advance up to that point.
- **Manual** (`--port manual`): every quest you cleared in Tri stays cleared, but the port story starts over.
  - The story advances by itself through the key quests you already have and stops at the first missing one.
  - The urgent quests must be replayed to raise HR.
  - The urgents are held back on purpose. If an urgent quest were already cleared, 3U would open the next rank but
    leave you at the lower HR.

`--hr` can force a rank, but a rank above the urgent quests you have cleared can unlock quests out of order.

### Only exact matches

Something is carried over only when the two games really have the same thing:

- **Quests**: a quest is mapped when 3U has the same title. A renamed quest is mapped only if its objective, client
  and description are identical; partial matches are left out.
- **Awards**: an award needs the same award in 3U plus 3U's own check.
- **Canteen**: 3U's canteen levels come from "[Canteen]" quests and from talking to villagers. The talks whose
  conditions your progress already meets are converted (the same flags the game sets after the talk). Quest levels
  are not: only "The Fisher King", the one such quest that also exists in Tri, counts if you cleared it there.
  Three more levels (fish, grain, dairy) are village improvements you buy from the Chief's Son with resource points
  and materials: Tri has no such purchase, so they are left for you to buy.

Everything else is listed in the report instead of guessed.

### Bowguns become complete bowguns

Tri assembles a bowgun from three parts and only the frame levels up. 3U has finished bowguns on an upgrade tree.

- **Complete sets**: a frame, barrel and stock of the same series become the **first** 3U bowgun of that series, at
  its base level. The worn parts are used first.
- **Frame upgrades**: the zenny and materials Tri spent on them are refunded, so you can upgrade the bowgun again in
  3U as you like.
- **Other parts**: parts that are not part of such a set have no 3U equivalent. What they cost in Tri (making them,
  plus any frame upgrades) is refunded.
- **Never made**: parts that can't be made at the Tri smithy, such as some event rewards, were never paid for, so
  nothing is refunded for them.
- **Missing materials**: refunded materials that don't exist in 3U are sold at their Tri price (zenny).

### Jewels

Socketed jewels are put back in their original order, following 3U's socket rule. A jewel fits if the jewels already
socketed plus the new one take no more slots than the piece has. This holds for armour, talismans **and weapons**
(Tri weapons and bowgun parts have jewel slots too; a converted bowgun gets the jewels of its frame, barrel and
stock). Jewels that don't fit, or that were on a piece 3U doesn't have, go to the item box; jewels 3U doesn't have are
sold at their Tri price.

### Things under way

Tri and 3U keep the farm and the Hunting Fleet in the same records, so what is running when you convert keeps
running in 3U:

- **Farm requests**: the item, the bonus item, the cycles left and the harvests waiting to be collected stay as they
  are. If 3U doesn't grow that item, the request is closed: the harvests already done go to the box, computed the way
  Tri does it with the request's own random seed, and the cycles left are refunded in resource points.
- **Fleet voyages**: each boat keeps its destination, days left, Tackle and level (the 12 destinations are the same
  in both games).

### Approximations

- **Skin colour**: Tri uses a slider across four skin textures, while 3U stores a free colour that tints its skin
  texture. The converter averages the Tri textures and turns your slider position into that tint.
- **Hunting log**: sizes are copied as they are: every size Tri's quests can give, 3U can give too. A size outside
  what 3U can give (for example from an online event quest) becomes the nearest one 3U can give, and the report lists
  it. 3U's crown thresholds can differ from Tri's.

## Limits

- **Regions**: Tri saves from **Europe**, **North America** and **Japan**. Targets: **3U North America and Europe**
  (same file) and **Monster Hunter 3G** (Japan; the output is laid out for 3G and checked against 3G's own code).
  - The American game has the same data as the European one (item, equipment and quest tables, texts): an
    American save was converted and checked like the European ones.
  - The Japanese game uses the same ids, the same quest table and the same save layout: it loads an American save
    as it is, and a hunter created and saved by the Japanese game converts cleanly (checked in the real 3G game).
    Japanese hunter names (Shift-JIS in Tri) are read correctly; they can be kept for 3G (at most 6 Japanese
    characters; checked in the real 3G game), while 3U North America / Europe cannot show them and asks for a name
    in Latin letters.
- **3G equipment register**: 3G keeps "obtained" marks for fewer pieces per kind than 3U; marks beyond that limit
  are left out (the report says how many). The equipment itself is carried over.
- **One character per conversion**: run it again for another Tri character, with another empty 3U slot, or put
  several characters into one hunter with the merge.
- **Moving between 3U and 3G**: gear that exists in only one of the two games (3G collaboration weapons, armour and
  tickets; 3U DLC weapons, coins and Medal Vouchers) cannot cross and is taken out, with the list in the report; a
  worn piece leaves its slot empty. Names with Japanese characters cannot go to 3U. On a real 3DS Capcom offers no
  transfer between the two games: the file goes through Checkpoint or an emulator.
- **Merge**: story and Hunter Rank come from the most advanced hunter (two stories cannot be added up), with the
  unlocks of all of them added. Name, looks, worn gear, equipment sets and pouches come from the hunter you keep. If
  even after selling the Account Items and cutting every item to 6 stacks the 1000 box slots are not enough, the
  rest is left out and listed (with real saves the box stays well below the limit).
- **Not carried over**, because 3U has no equivalent:
  - Loc Lac online quests that don't exist in 3U, and arena quests;
  - Tri's kitchen tier;
  - Tri titles, which were tied to Tri's HR and hunt counts (3U unlocks its own title words from the converted
    progress);
  - weapon usage counts (Tri doesn't record them);
  - equipment missing from 3U (items and jewels missing from 3U are sold at their Tri price instead);
  - awards that 3U grants elsewhere or whose 3U requirements aren't met. For each one the report says what 3U asks
    for and how far the hunter is: the quests still to clear, the monsters still to capture, and so on. Some can
    never come from Tri: the Argosy License, for example, needs the 21 Argosy Commodities, which exist only in 3U.
- **No 3U equivalent**: Tri eye colour and face paint (beards, scars, war paint, masks). 3U eyes come with the face
  and 3U features are light make-up drawn on each face, so you choose them again in 3U.
- **Story fill-in**: to bring the village story (and, in automatic mode, the port story) to where you were in Tri,
  key quests you had not cleared, or that only exist in 3U, may be marked as cleared without rewards. The report
  lists them and you can replay them at any time.

## Roadmap

Nothing left open. The last item, the canteen levels 3U gives in other ways (fish, grain and dairy), turned out to
be Moga village improvements bought from the Chief's Son with resource points and materials; Tri has nothing like
them, so they are left for you to buy in 3U (see [GAME_DATA.md](GAME_DATA.md), canteen).

## For developers

```
tri2u3/            the converter (standard library only; Tk for the GUI)
  convert.py       conversion steps and report
  xregion.py       moving a hunter between MH3 Ultimate and Monster Hunter 3G (full layout map of both games)
  merge.py         merging several Tri and 3U / 3G hunters into a new one
  hrpoints.py      HR points: Tri curve -> 3U / 3G curve
  region3g.py      3G layout of a converted hunter
  farmfleet.py     farm requests and fleet voyages under way
  trisave.py       Tri save reader
  u3save.py        3U hunter file writer
  story.py         3U story chain, replayed from data/story_tables.json
  card.py          3U guild card refresh
  awards.py        3U award checks
  gui.py           the app
  emufind.py       finds the Dolphin (Tri) and Azahar / Lime3DS / Citra (3U, 3G) save folders
  selftest.py      `--selftest`: every function on made-up data (also run by CI on each build)
  datafiles.py     reads the data files (UTF-8 on every system)
  data/            tables generated from the games (see GAME_DATA.md)
tools/             developer tools: rebuild the tables and check the converter against the game's own code
app/               packaging (PyInstaller); .github/workflows builds Windows and Linux releases
```

- **Rebuilding the tables**: see [tools/README.md](tools/README.md). This needs game files extracted from your own
  copies of both games, which are not included.
- **Offsets and tables**: every save offset, game table and code address used is documented in
  [GAME_DATA.md](GAME_DATA.md).

## Credits

- [mhtri-decomp](https://github.com/InusualZ/mhtri-decomp) by InusualZ: the Tri save layout and game logic.
- The MH3U decompilation by Cheeenxiii: names and structure of the 3U code.
- The MH3U save editors by Annihyls and alecddss: the first map of the 3U hunter file.

Monster Hunter is a trademark of Capcom. This is an unofficial fan project, not affiliated with or endorsed by Capcom.
No game files are distributed: the tables in `tri2u3/data/` hold ids, offsets and names needed for the conversion.

## License

Copyright (C) 2026 SShikari-hue

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public
License as published by the Free Software Foundation, version 3 of the License or (at your option) any later version.
It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; see [LICENSE](LICENSE) for details.

The license covers the code and documentation of this project. Monster Hunter names and game data referenced in
`tri2u3/data/` belong to Capcom.

Code signing policy: [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md).
