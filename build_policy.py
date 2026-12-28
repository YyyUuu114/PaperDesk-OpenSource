"""Explicit runtime collection policy shared by all Windows executables."""
from pathlib import PureWindowsPath
import re


def excluded_binary(name):
    name = PureWindowsPath(name).name.lower()
    # ICU comes from Windows. Qt uses Schannel; Python retains its own
    # libssl-3.dll/libcrypto-3.dll. Never collect unrelated PATH copies.
    if name in {'icuuc.dll','icudt78.dll','libssl-3-x64.dll','libcrypto-3-x64.dll'}:
        return True
    # Windows 10/11 provide the Universal CRT and its API-set forwarding DLLs.
    if name == 'ucrtbase.dll' or re.fullmatch(r'api-ms-win-[a-z0-9-]+\.dll',name):
        return True
    # Microsoft VC Runtime is an external prerequisite, downloaded from
    # Microsoft by the recipient under Microsoft's own terms.
    return bool(re.fullmatch(r'(?:vcruntime140(?:_\w+)?|msvcp140(?:_\w+)?|concrt140|vcomp140)\.dll',name))


def filter_binaries(entries):
    return [entry for entry in entries if not excluded_binary(entry[0])]
