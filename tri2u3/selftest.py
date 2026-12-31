"""Self-test of a built app: `<app> --selftest` (or python -m tri2u3.selftest).

Runs every function of the program on data made up on the spot (a Tri save with one hunter, built in memory), so
nothing on the computer is read or written: Tri -> 3U and -> 3G, 3U <-> 3G move, merge to both games, the emulator
folder search, and the window toolkit. It proves the packaged app has every module and data file it needs.
Exit code 0 = all good; the result is also printed.
"""
import os
import struct
import sys
import tempfile
import traceback


def fake_tri():
    """A Tri save (0x14000 bytes) holding one hunter, character slot 1, with a few items and a quest cleared."""
    from .trisave import SAVE_SIZE, SLOT_BASE
    d = bytearray(SAVE_SIZE)
    struct.pack_into('>i', d, 0, 1)
    d[0x1A] = 1                                       # slot 1 used
    s = SLOT_BASE
    d[s + 3:s + 7] = b'Test'
    struct.pack_into('>i', d, s + 0x18, 12345)        # zenny
    struct.pack_into('>HhHh', d, s + 0x180, 1, 10, 2, 5)   # two box items
    struct.pack_into('>I', d, s + 0x512C, 1)          # first quest of the event table cleared
    struct.pack_into('>iH', d, s + 0x3DE0, 419873, 77)    # HR points / HR (Tri HR 77)
    struct.pack_into('>BBHH', d, s + 0xE00, 7, 0, 1, 0)   # a great sword in equipment box place 0
    # Iron Impact (2 slots in 3U) with an Expert Jewel (size 1, fits) and a Flashload Jewel (size 2, does not fit)
    struct.pack_into('>BBHH3H', d, s + 0xE00 + 12, 9, 0, 7, 0, 21, 30, 0)
    struct.pack_into('>BBHH', d, s + 0xE00 + 24, 14, 0, 41, 0)  # Tenebra: no weapon data in 3U nor 3G
    struct.pack_into('>H', d, s + 0x8C, 2)                     # ... and worn
    struct.pack_into('>9H', d, s + 0x3380 + 0x2A * 2, 0, *[0xFFFF] * 8)   # equipment set 3: that sword (not carried over)
    struct.pack_into('>I', d, 4, sum(d[8:]) & 0xFFFFFFFF)
    return bytes(d)


def run(log=print):
    from . import convert, region3g, xregion, merge, emufind, dolphin_save, u3save
    ok = True

    def step(name, fn):
        nonlocal ok
        try:
            r = fn()
            log('ok    %s%s' % (name, (': ' + r) if r else ''))
        except Exception:                            # noqa: BLE001 - reported
            ok = False
            log('FAIL  %s\n%s' % (name, traceback.format_exc()))

    with tempfile.TemporaryDirectory() as tmp:       # only for the made-up Tri save; removed at the end
        tri = os.path.join(tmp, 'data00')
        with open(tri, 'wb') as f:
            f.write(fake_tri())
        files = {}

        def conv(target):
            u, rep, _ = convert.convert(tri, 0, target=target)
            files[target] = region3g.export(u, rep, target)
            assert len(files[target]) == u3save.FILE_SIZE
            f = files[target]
            recs = [f[u3save.EQBOX + 16 * n:u3save.EQBOX + 16 * n + 16] for n in range(u3save.EQBOX_N)]
            iron = [r for r in recs if r[0] == 9 and struct.unpack_from('<H', r, 2)[0] == 8]
            assert iron and struct.unpack_from('<3H', iron[0], 8) == (21, 0, 0), 'weapon jewels not socketed'
            assert not any(r[0] == 14 and struct.unpack_from('<H', r, 2)[0] == 115 for r in recs), 'Tenebra written'
            box = {}
            for n in range(u3save.BOX_N):
                it, c = struct.unpack_from('<HH', f, u3save.BOX + 4 * n)
                box[it] = box.get(it, 0) + c
            assert box.get(1141) == 1, 'jewel that does not fit not in the box'
            assert f[u3save.WORN] == 7, 'the worn weapon (Tenebra) not replaced'
            hrp = struct.unpack_from('<I', files[target], u3save.HR_POINTS if target != 'jp' else 0x5BA8)[0]
            assert hrp == 545604, 'HR points %d' % hrp        # 3U points of Tri HR 77 at the same share
            o = u3save.MYSET + 2 * u3save.MYSET_SIZE           # set 3 left empty, default name of the game
            assert struct.unpack_from('<2H', files[target], o) == (0xFFFF, 0xFFFF), 'equipment set carried over'
            assert files[target][o + 0x38:o + 0x4C].rstrip(b'\0').decode() == \
                (u3save.SET_NAME_3G if target == 'jp' else u3save.SET_NAME_U3).format(3)
            return '%d bytes, %s' % (len(files[target]), xregion.detect(files[target]))
        step('Tri -> MH3 Ultimate', lambda: conv('us'))
        step('Tri -> Monster Hunter 3G', lambda: conv('jp'))

        def move(src, want):
            data, dst, _ = xregion.translate(files[src])
            assert dst == want and xregion.detect(data) == want
            return dst
        step('move 3U -> 3G', lambda: move('us', '3g'))
        step('move 3G -> 3U', lambda: move('jp', 'u3'))

        def mrg(target):
            p3 = os.path.join(tmp, 'user1')
            with open(p3, 'wb') as f:
                f.write(files['us'])
            src = merge.load_sources([(tri, 0)], [p3], 'auto')
            data, _ = merge.merge(src, 0, target, None)
            return xregion.detect(data)
        step('merge -> 3U', lambda: mrg('us'))
        step('merge -> 3G', lambda: mrg('jp'))

        def mrg_sum():                                # the same hunter twice, HR points and companions added up
            p3 = os.path.join(tmp, 'user1')
            src = merge.load_sources([(tri, 0)], [p3], 'auto')
            data, _ = merge.merge(src, 0, 'us', None, sum_hr=True, sum_companions=True)
            pts = struct.unpack_from('<I', data, u3save.HR_POINTS)[0]
            assert pts == 2 * 545604, 'summed HR points %d' % pts
            return 'HR points %d' % pts
        step('merge, experience added up', mrg_sum)

        def taken_slot():                             # a hunter in the slot written is moved first, never lost
            from .gui import App
            sv, out = os.path.join(tmp, 'saves'), os.path.join(tmp, 'moved')
            os.makedirs(sv)
            os.makedirs(out)
            old = open(os.path.join(tmp, 'user1'), 'rb').read()
            for slot, how in (('user1', ('slot', 'user3')), ('user1', ('folder', out))):
                with open(os.path.join(sv, slot), 'wb') as f:
                    f.write(old)
                App.install(dict(out=sv, u3slot=slot, target='na', relocate=how), b'new')
                assert open(os.path.join(sv, slot), 'rb').read() == b'new'
            assert open(os.path.join(sv, 'user3'), 'rb').read() == old
            d = os.listdir(out)
            assert len(d) == 1 and open(os.path.join(out, d[0], 'user1'), 'rb').read() == old, d
            try:
                App.install(dict(out=sv, u3slot='user1', target='na', relocate=None), b'x')
                raise AssertionError('a taken slot was overwritten')
            except RuntimeError:
                pass
            return 'moved to a free slot and to a folder'
        step('taken slot', taken_slot)
        step('Tri save reader', lambda: str(dolphin_save.read_file(tri)['chars']))

    def japanese():
        from .trisave import tri_name
        name = tri_name('ハンター'.encode('cp932'))       # Japanese Tri names are Shift-JIS
        assert name == 'ハンター', name
        assert convert.name_error(name, 'jp') is None and convert.name_error(name, 'us')
        return 'Shift-JIS names read'
    step('Japanese text', japanese)
    step('emulator folders (read only)', lambda: '%d Tri, %d 3U, %d 3G folders' % (
        len(emufind.tri_folders()), len(emufind.save_folders_3ds('na')), len(emufind.save_folders_3ds('jp'))))

    def toolkit():
        import tkinter
        from . import gui                            # the app's window module must import
        assert gui.APP_TITLE
        try:
            root = tkinter.Tk()
        except tkinter.TclError as e:                # no display (e.g. a server): the toolkit itself loaded
            return 'Tk %s loaded, no display (%s)' % (tkinter.TkVersion, e)
        root.withdraw()
        root.update()
        root.destroy()
        return 'Tk %s window opened and closed' % tkinter.TkVersion
    step('window toolkit', toolkit)

    def desktop_programs():
        """Linux: the file dialogs and the file manager start the way the app starts them (gui.host_env)."""
        import shutil
        import subprocess
        from .gui import host_env, LOADER_ERROR
        res = []
        for prog in ('kdialog', 'zenity', 'xdg-open'):
            if shutil.which(prog):
                r = subprocess.run([prog, '--version'], capture_output=True, text=True, env=host_env(), timeout=20)
                err = (r.stderr or '').strip()
                assert not LOADER_ERROR.search(err), '%s cannot load its libraries: %s' % (prog, err[:300])
                res.append(prog if r.returncode == 0 else prog + ' (loads; no display to start)')
        return ', '.join(res) if res else 'none installed'
    if os.name != 'nt' and sys.platform != 'darwin':
        step('desktop programs', desktop_programs)
    log('SELFTEST %s' % ('PASSED' if ok else 'FAILED'))
    return ok


def main():
    out = []

    def log(msg):
        out.append(msg)
        try:
            print(msg, flush=True)
        except (OSError, AttributeError, ValueError):  # windowed app on Windows: no console
            pass
    ok = run(log)
    path = os.environ.get('TRI2U3_SELFTEST_LOG')
    if path:
        with open(path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(out) + '\n')
    elif sys.stdout is None:                         # started without a console (Windows app): show it in a window
        try:
            import tkinter
            from tkinter import messagebox
            root = tkinter.Tk()
            root.withdraw()
            (messagebox.showinfo if ok else messagebox.showerror)('Self-test', '\n'.join(
                line.split('\n')[0] for line in out))
            root.destroy()
        except Exception:                            # noqa: BLE001 - nothing else to show it with
            pass
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
