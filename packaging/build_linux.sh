#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(uname -s)" = Linux
python -m PyInstaller --noconfirm --clean packaging/Verso-Linux.spec
appdir="$PWD/build/Verso.AppDir"
mkdir -p "$appdir/usr"
cp -a dist/Verso "$appdir/usr/verso"
cp packaging/linux/AppRun "$appdir/AppRun"
cp packaging/linux/verso.desktop "$appdir/verso.desktop"
cp assets/verso-app.svg "$appdir/verso.svg"
python -c 'from PIL import Image; Image.open("assets/verso-app.ico").convert("RGBA").resize((256,256)).save("build/Verso.AppDir/.DirIcon", format="PNG")'
chmod +x "$appdir/AppRun" "$appdir/usr/verso/Verso"
desktop-file-validate "$appdir/verso.desktop"
mkdir -p build/tools
curl --fail --location --retry 3 'https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage' -o build/tools/appimagetool
chmod +x build/tools/appimagetool
version="$(python -c 'from app_version import VERSION; print(VERSION)')"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 build/tools/appimagetool "$appdir" "dist/Verso-${version}-x86_64.AppImage"
chmod +x "dist/Verso-${version}-x86_64.AppImage"
sha256sum "dist/Verso-${version}-x86_64.AppImage" > "dist/Verso-${version}-x86_64.AppImage.sha256"
