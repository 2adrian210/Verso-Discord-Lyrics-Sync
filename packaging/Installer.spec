# -*- mode: python ; coding: utf-8 -*-
"""One-file Qt setup sharing its extracted runtime with the installed app."""
from pathlib import Path

root = Path(SPECPATH).parent
app_binary = root / 'dist/Verso/Verso.exe'
engine_binary = root / 'build/installer-engine/VersoEngine.exe'
for required in (root / 'installer_app.py', app_binary, engine_binary):
    if not required.is_file():
        raise SystemExit(f'Installer input missing: {required}. Run packaging/build_windows.ps1.')

a = Analysis(
    [str(root / 'installer_app.py')], pathex=[str(root)], binaries=[],
    datas=[(str(root / 'ui'), 'ui'), (str(root / 'assets'), 'assets'),
           (str(root / '_i18n'), '_i18n'), (str(root / 'LICENSE'), '.'), (str(root / 'NOTICE.md'), '.'),
           (str(app_binary), '_installer'), (str(engine_binary), '_installer')],
    # The installed onedir EXE contains its own app PYZ. Its dependencies are
    # collected here too, so the bootstrap's extracted runtime can be copied
    # directly to the installed _internal directory without a second Qt payload.
    hiddenimports=['app', 'winrt.windows.media.control',
                   'winrt.windows.foundation', 'winrt.windows.storage.streams'],
    hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=['PySide6.QtTest'],
    noarchive=False, optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='Verso-Setup-1.4.3', debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False, console=False,
    disable_windowed_traceback=False, icon=str(root / 'assets/verso-app.ico'),
    version=str(root / 'packaging/installer_version_info.txt'),
)
