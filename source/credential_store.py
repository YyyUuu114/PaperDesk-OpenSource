"""Explicit API-key storage in the current user's Windows Credential Manager.

Nothing is saved or loaded at import time. Callers can query configured status
without converting a credential blob into a Python string.
No API key, endpoint, or Windows error description is logged by this module.
"""
from __future__ import annotations

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import hashlib
import os
from urllib.parse import urlsplit, urlunsplit


class CredentialStoreError(RuntimeError):
    pass


class MissingAPIKeyError(CredentialStoreError):
    """No key is configured for the requested service."""


_PREFIX = "PaperDesk/API/v1/"
_USERNAME = "PaperDesk"
_GENERIC = 1
_PERSIST_LOCAL_MACHINE = 2
_NOT_FOUND = 1168
_MAX_BLOB_BYTES = 2560
_api = None


class _CREDENTIAL_ATTRIBUTEW(ctypes.Structure):
    _fields_ = [("Keyword", wintypes.LPWSTR), ("Flags", wintypes.DWORD),
                ("ValueSize", wintypes.DWORD), ("Value", ctypes.POINTER(wintypes.BYTE))]


class _CREDENTIALW(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME), ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(wintypes.BYTE)), ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.POINTER(_CREDENTIAL_ATTRIBUTEW)),
        ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
    ]


def normalize_endpoint(base_url):
    """Canonical identity; paths and query parameters remain endpoint-specific."""
    if not isinstance(base_url, str) or not base_url.strip():
        raise CredentialStoreError("请先填写有效的 API 地址。")
    try:
        parsed = urlsplit(base_url.strip())
        scheme = parsed.scheme.lower()
        if scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError
        hostname = parsed.hostname.rstrip(".").encode("idna").decode("ascii").lower()
        if not hostname or any(char.isspace() for char in hostname):
            raise ValueError
        port = parsed.port
        host = f"[{hostname}]" if ":" in hostname else hostname
        if port is not None and not ((scheme == "https" and port == 443) or (scheme == "http" and port == 80)):
            host += f":{port}"
        return urlunsplit((scheme, host, parsed.path.rstrip("/"), parsed.query, ""))
    except (ValueError, UnicodeError):
        raise CredentialStoreError("API 地址无效，或地址中包含用户名和密码。") from None


def _target_name(base_url):
    endpoint = normalize_endpoint(base_url)
    return _PREFIX + hashlib.sha256(endpoint.encode("utf-8")).hexdigest()


def _get_api():
    global _api
    if os.name != "nt":
        raise CredentialStoreError("系统密钥保存仅支持 Windows 凭据管理器。")
    if _api is None:
        try:
            # Search System32 only; never load a same-named DLL from a PDF or
            # working directory while handling credentials.
            api = ctypes.WinDLL("Advapi32.dll", use_last_error=True, winmode=0x00000800)
            api.CredWriteW.argtypes = [ctypes.POINTER(_CREDENTIALW), wintypes.DWORD]
            api.CredWriteW.restype = wintypes.BOOL
            api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                      ctypes.POINTER(ctypes.POINTER(_CREDENTIALW))]
            api.CredReadW.restype = wintypes.BOOL
            api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
            api.CredDeleteW.restype = wintypes.BOOL
            api.CredFree.argtypes = [ctypes.c_void_p]
            api.CredFree.restype = None
            _api = api
        except (OSError, AttributeError):
            raise CredentialStoreError("无法访问 Windows 凭据管理器。") from None
    return _api


def _operation_error(operation, code):
    # Codes identify failures without echoing sensitive input or platform text.
    if code == 1312:
        return CredentialStoreError("当前 Windows 登录会话无法访问凭据管理器。")
    return CredentialStoreError(f"无法{operation}系统保存的密钥（Windows 错误 {int(code)}）。")


def save_key(base_url, key):
    """Save only on explicit user request; replaces this endpoint's own entry."""
    if not isinstance(key, str) or not key.strip():
        del key
        raise CredentialStoreError("请输入要保存的 API 密钥。")
    try:
        secret = bytearray(key, "utf-8")
    except UnicodeError:
        secret = None
    finally:
        del key
    if secret is None:
        raise CredentialStoreError("密钥包含无法保存的字符。")
    try:
        if len(secret) > _MAX_BLOB_BYTES:
            raise CredentialStoreError("密钥过长，无法保存到 Windows 凭据管理器。")
        target = _target_name(base_url)
        api = _get_api()
        buffer = (wintypes.BYTE * len(secret)).from_buffer(secret)
        credential = _CREDENTIALW()
        credential.Type = _GENERIC
        credential.TargetName = target
        credential.UserName = _USERNAME
        credential.Persist = _PERSIST_LOCAL_MACHINE
        credential.CredentialBlobSize = len(secret)
        credential.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(wintypes.BYTE))
        if not api.CredWriteW(ctypes.pointer(credential), 0):
            raise _operation_error("保存", ctypes.get_last_error())
    finally:
        secret[:] = bytes(len(secret))


@contextmanager
def _read_credential(base_url):
    target = _target_name(base_url)
    api = _get_api()
    result = ctypes.POINTER(_CREDENTIALW)()
    if not api.CredReadW(target, _GENERIC, 0, ctypes.byref(result)):
        code = ctypes.get_last_error()
        if code == _NOT_FOUND:
            yield None
            return
        raise _operation_error("读取", code)
    if not result:
        raise CredentialStoreError("系统保存的密钥格式不匹配，请重新保存。")
    credential = result.contents
    size = credential.CredentialBlobSize
    try:
        if (credential.Type != _GENERIC or credential.UserName != _USERNAME
                or credential.TargetName != target or not 0 < size <= _MAX_BLOB_BYTES
                or not credential.CredentialBlob):
            raise CredentialStoreError("系统保存的密钥格式不匹配，请重新保存。")
        yield credential
    finally:
        if credential.CredentialBlob and 0 < size <= _MAX_BLOB_BYTES:
            ctypes.memset(credential.CredentialBlob, 0, size)
        api.CredFree(result)


def has_key(base_url: str) -> bool:
    """Check a saved entry's metadata without decoding its native key blob."""
    with _read_credential(base_url) as credential:
        return credential is not None


def load_key(base_url):
    """Return the saved key for this endpoint, or an empty string if absent."""
    with _read_credential(base_url) as credential:
        if credential is None:
            return ""
        size = credential.CredentialBlobSize
        address = ctypes.addressof(credential.CredentialBlob.contents)
        buffer = (wintypes.BYTE * size).from_address(address)
        try:
            return str(buffer, "utf-8")
        except UnicodeError:
            pass
    raise CredentialStoreError("系统保存的密钥编码无效，请重新保存。")


def delete_key(base_url):
    """Delete this endpoint's entry; return False if there was no saved entry."""
    target = _target_name(base_url)
    api = _get_api()
    if api.CredDeleteW(target, _GENERIC, 0):
        return True
    code = ctypes.get_last_error()
    if code == _NOT_FOUND:
        return False
    raise _operation_error("删除", code)
