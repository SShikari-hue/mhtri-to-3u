#!/usr/bin/env python3
"""Builds the stand-alone app for the system and architecture it runs on (PyInstaller).

  python -m pip install pyinstaller
  python build.py      Windows ->  dist/MHTri-to-MH3U-MH3G-windows-<arch>.exe
                       Linux   ->  dist/MHTri-to-MH3U-MH3G-linux-<arch>.AppImage   (downloads appimagetool if missing)
                       macOS   ->  dist/MHTri-to-MH3U-MH3G-macos-<arch>.zip        (not tested)

PyInstaller does not cross-compile: run it on each system, or use .github/workflows/build-app.yml.
No game file is needed or bundled.
"""
import os, platform, shutil, stat, subprocess, sys, urllib.request

NAME = 'MHTri-to-MH3U-MH3G'
ENTRY = 'tri2u3_app.py'
TITLE = 'MHTri -> MH3U/MH3G save converter'
COMMENT = 'Converts, moves and merges Monster Hunter Tri (Wii), MH3 Ultimate and MH3G (3DS) hunters'
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = [(os.path.join(ROOT, 'tri2u3', 'data'), os.path.join('tri2u3', 'data')),
        (os.path.join(HERE, 'icon.png'), '.')]
# standard modules the app never uses, kept out of the package (smaller files; OpenSSL and liblzma are not bundled).
# The Japanese codec stays (_codecs_jp: Shift-JIS names of the Japanese Tri). `app --selftest` checks the result.
EXCLUDE = ['email', 'urllib', 'http', 'xml', 'xmlrpc', 'ssl', '_ssl', '_hashlib', 'bz2', '_bz2', 'lzma', '_lzma',
           'tarfile', 'unittest', 'pydoc', 'doctest', 'pdb', 'decimal', '_decimal', 'csv', '_csv',
           'sqlite3', 'multiprocessing', 'asyncio', 'socket', '_socket', 'pickle', '_pickle', 'statistics',
           '_statistics', '_codecs_cn', '_codecs_hk', '_codecs_kr', '_codecs_tw', '_codecs_iso2022', 'tracemalloc']
TOOL_URL = 'https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-%s.AppImage'


def arch():
    a = platform.machine().lower()
    return {'amd64': 'x64', 'x86_64': 'x64', 'arm64': 'arm64', 'aarch64': 'arm64'}.get(a, a)


def tag():
    osn = {'win32': 'windows', 'darwin': 'macos'}.get(sys.platform, 'linux')
    return '%s-%s-%s' % (NAME, osn, arch())


def pyinstaller(name, onefile):
    args = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--windowed', '--name', name,
            '--distpath', 'dist', '--workpath', os.path.join('build', name), '--specpath', 'build',
            '--icon', os.path.join(HERE, 'icon.ico'), '--paths', ROOT,
            '--collect-submodules', 'tri2u3']
    if onefile:
        args.append('--onefile')
    for mod in EXCLUDE:
        args += ['--exclude-module', mod]
    for src, dst in DATA:
        args += ['--add-data', '%s%s%s' % (src, os.pathsep, dst)]
    args.append(ENTRY)
    subprocess.check_call(args)


def appimagetool():
    tool = os.environ.get('APPIMAGETOOL') or shutil.which('appimagetool')
    if tool:
        return tool
    m = {'x64': 'x86_64', 'arm64': 'aarch64'}[arch()]
    tool = os.path.join(HERE, 'build', 'appimagetool-%s.AppImage' % m)
    if not os.path.exists(tool):
        os.makedirs(os.path.dirname(tool), exist_ok=True)
        print('downloading', TOOL_URL % m)
        urllib.request.urlretrieve(TOOL_URL % m, tool)
        os.chmod(tool, os.stat(tool).st_mode | stat.S_IEXEC)
    return tool


def appimage(name):
    pyinstaller(name, onefile=False)
    appdir = os.path.join('build', name + '.AppDir')
    shutil.rmtree(appdir, ignore_errors=True)
    shutil.copytree(os.path.join('dist', name), os.path.join(appdir, 'usr', 'bin', NAME))
    shutil.rmtree(os.path.join('dist', name))
    low = NAME.lower()
    shutil.copy('icon.png', os.path.join(appdir, low + '.png'))
    shutil.copy('icon.png', os.path.join(appdir, '.DirIcon'))
    with open(os.path.join(appdir, low + '.desktop'), 'w') as f:
        f.write('[Desktop Entry]\nType=Application\nName=%s\nComment=%s\nExec=%s\nIcon=%s\n'
                'Categories=Game;Utility;\nTerminal=false\n' % (TITLE, COMMENT, NAME, low))
    run = os.path.join(appdir, 'AppRun')
    with open(run, 'w') as f:
        f.write('#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\n'
                'exec "$HERE/usr/bin/%s/%s" "$@"\n' % (NAME, name))
    os.chmod(run, 0o755)
    out = os.path.join('dist', name + '.AppImage')
    env = dict(os.environ, ARCH={'x64': 'x86_64', 'arm64': 'aarch64'}[arch()], APPIMAGE_EXTRACT_AND_RUN='1')
    subprocess.check_call([appimagetool(), '--no-appstream', appdir, out], env=env)
    return out


def main():
    os.chdir(HERE)
    name = tag()
    if sys.platform == 'darwin':
        pyinstaller(name, onefile=False)
        shutil.make_archive(os.path.join('dist', name), 'zip', 'dist', name + '.app')
    elif sys.platform == 'win32':
        pyinstaller(name, onefile=True)
    else:
        appimage(name)
    print('done:', os.path.join(HERE, 'dist'))


if __name__ == '__main__':
    main()
