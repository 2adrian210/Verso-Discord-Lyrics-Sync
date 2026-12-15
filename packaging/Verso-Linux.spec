from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH).parent
a = Analysis([str(root / 'app.py')], pathex=[str(root)],
    datas=[(str(root / name), name) for name in ('assets', 'ui', '_i18n')] +
          [(str(root / name), '.') for name in ('LICENSE', 'NOTICE.md')] +
          [(str(root / 'packaging/linux/uruntime-LICENSE.txt'), 'licenses/uruntime')],
    hiddenimports=collect_submodules('dbus_next') + collect_submodules('secretstorage') +
                  ['keyring.backends.SecretService'],
    excludes=['PySide6.QtTest'], noarchive=False)
# Mesa/NVIDIA and Wayland must use the current host's graphics ABI. Shipping
# Ubuntu's libstdc++/libgcc alongside a rolling-release driver breaks startup.
host_libraries = ('libstdc++.so', 'libgcc_s.so', 'libdrm.so', 'libgbm.so',
                  'libGL.so', 'libEGL.so', 'libGLX.so', 'libGLdispatch.so',
                  'libwayland-client.so', 'libwayland-cursor.so', 'libwayland-egl.so')
a.binaries = [entry for entry in a.binaries
              if not Path(entry[0]).name.startswith(host_libraries)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='Verso', console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name='Verso', upx=False)
