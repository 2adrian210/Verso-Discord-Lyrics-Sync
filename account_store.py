"""Account metadata with Windows DPAPI or Linux desktop keyring protection."""
from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def _crypt(data: bytes, decrypt: bool = False) -> bytes:
    if os.name != "nt":
        from linux_secrets import protect
        return protect(data, decrypt=decrypt)

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    memory = ctypes.create_string_buffer(data)
    incoming = _Blob(len(data), ctypes.cast(memory, ctypes.POINTER(ctypes.c_ubyte)))
    outgoing = _Blob()
    if decrypt:
        function = crypt32.CryptUnprotectData
        function.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p,
                             ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Blob)]
        function.restype = wintypes.BOOL
        ok = function(ctypes.byref(incoming), None, None, None, None, 1, ctypes.byref(outgoing))
    else:
        function = crypt32.CryptProtectData
        function.argtypes = [ctypes.POINTER(_Blob), wintypes.LPCWSTR, ctypes.c_void_p,
                             ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Blob)]
        function.restype = wintypes.BOOL
        ok = function(ctypes.byref(incoming), "Verso Discord account", None, None, None, 1, ctypes.byref(outgoing))
    if not ok:
        raise OSError("Não foi possível acessar a proteção de contas do Windows.")
    try:
        return ctypes.string_at(outgoing.data, outgoing.size)
    finally:
        kernel32.LocalFree(ctypes.cast(outgoing.data, ctypes.c_void_p))


class AccountStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            rows = data.get("accounts", [])
            self.records = {str(row["id"]): dict(row) for row in rows
                            if isinstance(row, dict) and str(row.get("id", "")).isdigit()
                            and isinstance(row.get("secret"), str)}
            self.active = str(data.get("active", ""))
            if self.active not in self.records:
                self.active = ""
        except (OSError, ValueError, TypeError, AttributeError):
            self.records = {}
            self.active = ""

    def _write(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "active": self.active, "accounts": list(self.records.values())}
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, self.path)

    def token(self, account_id: str) -> str:
        encrypted = self.records[str(account_id)]["secret"]
        return _crypt(base64.b64decode(encrypted, validate=True), decrypt=True).decode("utf-8")

    def _commit(self, records, active):
        previous_records, previous_active = self.records, self.active
        self.records, self.active = records, active
        try:
            self._write()
        except OSError:
            self.records, self.active = previous_records, previous_active
            raise

    def upsert(self, profile: dict, token: str):
        account_id = str(profile["id"])
        previous = self.records.get(account_id, {})
        records = self.records.copy()
        records[account_id] = {
            "id": account_id, "name": profile.get("name", "Conta"), "avatar": profile.get("avatar", ""),
            "secret": base64.b64encode(_crypt(token.encode("utf-8"))).decode("ascii"),
            "avatarOverride": previous.get("avatarOverride", ""),
            "avatarDecoration": profile.get("avatarDecoration", previous.get("avatarDecoration", "")),
            "avatarDecorationRemote": profile.get("avatarDecorationRemote", previous.get("avatarDecorationRemote", "")),
            "avatarDecorationAsset": profile.get("avatarDecorationAsset", previous.get("avatarDecorationAsset", "")),
            "emojis": previous.get("emojis", []),
        }
        self._commit(records, account_id)

    def set_active(self, account_id: str):
        self._commit(self.records, account_id if account_id in self.records else "")

    def update(self, account_id: str, **values):
        if account_id in self.records:
            allowed = {key: value for key, value in values.items() if key in {
                "avatarOverride", "emojis", "name", "avatar", "avatarDecoration",
                "avatarDecorationRemote", "avatarDecorationAsset",
            }}
            records = self.records.copy()
            records[account_id] = dict(records[account_id], **allowed)
            self._commit(records, self.active)

    def remove(self, account_id: str):
        records = self.records.copy()
        records.pop(account_id, None)
        self._commit(records, "" if self.active == account_id else self.active)

    def public_accounts(self, active_id: str):
        return [{"id": row["id"], "name": row.get("name", "Conta"),
                 "avatar": row.get("avatarOverride") or row.get("avatar", ""),
                 "avatarDecoration": row.get("avatarDecoration", ""),
                 "active": row["id"] == active_id}
                for row in self.records.values()]
