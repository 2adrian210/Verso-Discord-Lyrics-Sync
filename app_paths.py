"""Writable per-user data, independent from the installed app and its assets."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys


# Only user data belongs here. Never copy the installation or bundled resources.
LEGACY_DATA_FILES = ("accounts.json", "ui-settings.json", "token.txt", "interval.txt", "lang.txt")
_prepared: set[Path] = set()


def legacy_directories() -> tuple[Path, ...]:
    if getattr(sys, "frozen", False):
        return (Path(sys.executable).resolve().parent,)
    return (Path(__file__).resolve().parent,)


def migrate_legacy_data(destination: Path, sources=None) -> None:
    """Copy known legacy data once, preserving both originals and existing data.

    Exclusive creation also prevents a second process from replacing newer data.
    File contents and credential values are never logged.
    """
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for source_dir in legacy_directories() if sources is None else sources:
        source_dir = Path(source_dir)
        if source_dir.resolve() == destination.resolve():
            continue
        for name in LEGACY_DATA_FILES:
            source, target = source_dir / name, destination / name
            if not source.is_file() or target.exists():
                continue
            created = False
            try:
                with source.open("rb") as incoming, target.open("xb") as outgoing:
                    created = True
                    shutil.copyfileobj(incoming, outgoing)
            except FileExistsError:
                pass
            except OSError:
                # An unreadable legacy file must not prevent starting the app.
                # Remove our own incomplete copy so a later launch can retry.
                if created:
                    try:
                        target.unlink()
                    except OSError:
                        pass


def data_dir_path() -> Path:
    """Locate the profile without creating it or accessing any stored data."""
    override = os.environ.get("VERSO_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    if sys.platform == "linux":
        return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "verso"
    local = os.environ.get("LOCALAPPDATA")
    return (Path(local) if local else Path.home() / "AppData" / "Local") / "Verso"


def data_dir() -> Path:
    path = data_dir_path()
    path.mkdir(parents=True, exist_ok=True)
    if path not in _prepared:
        # An explicit override is an isolated profile (also useful in tests).
        # Do not pull real accounts or tokens into that profile implicitly.
        if not os.environ.get("VERSO_DATA_DIR", "").strip():
            migrate_legacy_data(path)
        _prepared.add(path)
    return path


def runtime_path(*parts: str) -> Path:
    """Return a writable data path; resource paths remain separate in app.py."""
    return data_dir().joinpath(*parts)
