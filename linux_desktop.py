"""XDG desktop integration for Linux and AppImage launches."""
import os
from pathlib import Path
import sys


def startup_path():
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'autostart/verso.desktop'


def quote(argument):
    if '\n' in argument or '\r' in argument:
        raise OSError('Caminho inválido para inicialização automática.')
    return '"' + argument.replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%') + '"'


def set_autostart(enabled):
    path = startup_path()
    if not enabled:
        path.unlink(missing_ok=True)
        return
    target = os.environ.get('APPIMAGE')
    args = [target] if target else [sys.executable]
    if not target and not getattr(sys, 'frozen', False):
        args.append(str(Path(__file__).with_name('app.py')))
    args.append('--background')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('[Desktop Entry]\nType=Application\nName=Verso\nExec=' +
        ' '.join(quote(a) for a in args) + '\nTerminal=false\n', encoding='utf-8')
