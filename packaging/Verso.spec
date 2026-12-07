# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

root = Path(SPECPATH).parent
a = Analysis(
    [str(root / 'app.py')], pathex=[str(root)], binaries=[],
    datas=[(str(root / 'ui'), 'ui'), (str(root / 'assets'), 'assets'),
           (str(root / '_i18n'), '_i18n'), (str(root / 'LICENSE'), '.'), (str(root / 'NOTICE.md'), '.')],
    hiddenimports=['winrt.windows.media.control', 'winrt.windows.foundation',
                   'winrt.windows.storage.streams'],
    hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=['PySide6.QtTest'],
    noarchive=False, optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name='Verso', debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False, console=False,
    disable_windowed_traceback=False, icon=str(root / 'assets/verso-app.ico'),
    version=str(root / 'packaging/version_info.txt'),
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='Verso')
