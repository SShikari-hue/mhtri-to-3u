"""Command line: python -m tri2u3 <Tri data00> <new 3U file> [options]"""
import argparse
import json
import os
import sys

from .convert import convert, MODES


def main():
    ap = argparse.ArgumentParser(prog='tri2u3', description='Converts a Monster Hunter Tri (Wii) hunter into a new '
                                 'Monster Hunter 3 Ultimate (3DS, North America or Europe) or Monster Hunter 3G (Japan) hunter file. The Tri save is only read.')
    ap.add_argument('tri', help='the Tri save file (data00)')
    ap.add_argument('out', help='the 3U hunter file to create (name it user1, user2 or user3 for the game)')
    ap.add_argument('--slot', type=int, default=1, help='Tri character slot (1-3), default 1')
    ap.add_argument('--port', choices=MODES, default='auto',
                    help='auto (default): the port key quests needed to reach your Tri progress are marked cleared '
                         'and the Tanzia story and HR advance; manual: every quest cleared in Tri stays cleared, but '
                         'the port story starts over and the urgent quests must be replayed to raise HR')
    ap.add_argument('--name', help='hunter name in 3U (default: the Tri name, at most 10 characters)')
    ap.add_argument('--hr', type=int, help='force the 3U Hunter Rank (not recommended)')
    ap.add_argument('--no-story', action='store_true', help='do not advance the 3U story')
    ap.add_argument('--target', choices=('us', 'eu', 'jp'), default='us',
                    help='us (default): MH3 Ultimate USA; eu: MH3 Ultimate Europe (same file, game folder 000b1d00); '
                         'jp: Monster Hunter 3G (Japan)')
    ap.add_argument('--force', action='store_true', help='overwrite an existing output file')
    ap.add_argument('--report', help='also write the report as JSON to this file')
    a = ap.parse_args()
    if os.path.exists(a.out) and not a.force:
        sys.exit(f'{a.out} already exists: choose another name (existing hunters are never overwritten).')
    try:
        u, rep, t = convert(a.tri, a.slot - 1, a.hr, story=not a.no_story, port=a.port, name=a.name,
                            target=a.target)
    except ValueError as e:
        sys.exit(f'{e} Choose another one with --name.')
    from .region3g import export
    data = export(u, rep, a.target)
    with open(a.out, 'wb') as f:
        f.write(data)
    r = rep.as_dict()
    titles = dict(deep='DEEP DISCREPANCIES (may confuse the save)', lost='Not carried over',
                  approx='Carried over approximately', info='Done')
    for k in ('info', 'approx', 'deep', 'lost'):
        if r[k]:
            print(f'\n== {titles[k]} ({len(r[k])})')
            for x in r[k]:
                print(' -', x)
    if a.report:
        with open(a.report, 'w', encoding='utf-8') as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
    print(f'\nWritten {a.out}')


main()
