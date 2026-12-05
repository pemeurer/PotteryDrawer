"""Baut PotteryDrawer als eigenständiges Programm für das aktuelle Betriebssystem (PyInstaller).

  Windows:  dist/PotteryDrawer-Windows.zip   (Ordner mit PotteryDrawer.exe)
  macOS:    dist/PotteryDrawer-macOS-<arch>.zip (PotteryDrawer.app)

Aufruf:  pip install pyinstaller PySide6-Essentials numpy pillow
         python native/build_app.py
Für macOS muss auf einem Mac gebaut werden (PyInstaller baut nur für das eigene System);
die GitHub-Actions-Datei .github/workflows/release.yml erledigt beides automatisch.
© 2026 Peter Meurer – GNU GPL v3
"""
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent          # .../native
ROOT = HERE.parent
DIST = ROOT / 'dist'
NAME = 'PotteryDrawer'

EXCLUDE = ['PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuickWidgets', 'PySide6.QtNetwork', 'PySide6.QtWebEngineCore',
           'PySide6.QtWebEngineWidgets', 'PySide6.QtMultimedia', 'PySide6.QtPdf', 'PySide6.QtSql', 'PySide6.QtTest',
           'PySide6.QtDesigner', 'PySide6.QtBluetooth', 'PySide6.QtPositioning', 'PySide6.QtOpenGL',
           'tkinter', 'matplotlib', 'scipy', 'pandas', 'IPython', 'pytest']


def main() -> int:
    win, mac = sys.platform.startswith('win'), sys.platform == 'darwin'
    sep = os.pathsep
    work = Path(tempfile.mkdtemp(prefix='pd_build_'))
    icon = HERE / 'assets' / ('icon.ico' if win else 'icon.png')
    cmd = [sys.executable, '-m', 'PyInstaller', str(HERE / 'main.py'), '--name', NAME, '--windowed', '--noconfirm', '--clean',
           '--onedir', '--distpath', str(work / 'dist'), '--workpath', str(work / 'build'), '--specpath', str(work),
           '--paths', str(HERE), '--collect-submodules', 'scherben', '--icon', str(icon),
           '--add-data', f'{ROOT / "i18n"}{sep}i18n',
           '--add-data', f'{HERE / "assets"}{sep}assets',
           '--add-data', f'{ROOT / "LICENSE"}{sep}.']
    if mac:
        cmd += ['--osx-bundle-identifier', 'io.github.pemeurer.potterydrawer']
    for m in EXCLUDE:
        cmd += ['--exclude-module', m]
    print('PyInstaller …')
    if subprocess.run(cmd).returncode:
        return 1
    DIST.mkdir(exist_ok=True)
    built = work / 'dist'
    if mac:
        arch = 'AppleSilicon' if platform.machine() == 'arm64' else 'Intel'
        target = DIST / f'{NAME}-macOS-{arch}.zip'
        target.unlink(missing_ok=True)
        # ditto erhält Symlinks und Rechte des .app-Pakets
        subprocess.run(['ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', str(built / f'{NAME}.app'), str(target)], check=True)
    else:
        osname = 'Windows' if win else 'Linux'
        shutil.copy(ROOT / 'LICENSE', built / NAME / 'LICENSE.txt')
        target = DIST / f'{NAME}-{osname}'
        shutil.make_archive(str(target), 'zip', built, NAME)
        target = target.with_suffix('.zip')
    shutil.rmtree(work, ignore_errors=True)
    print('Fertig:', target, f'({target.stat().st_size / 1e6:.1f} MB)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
