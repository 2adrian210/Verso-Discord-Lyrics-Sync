from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH).parent
a = Analysis([str(root / 'app.py')], pathex=[str(root)],
    datas=[(str(root / name), name) for name in ('assets', 'ui', '_i18n')] +
          [(str(root / name), '.') for name in ('LICENSE', 'NOTICE.md')],
    hiddenimports=collect_submodules('dbus_next') + collect_submodules('secretstorage') +
                  ['keyring.backends.SecretService'],
    excludes=['PySide6.QtTest'], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='Verso', console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name='Verso', upx=False)
