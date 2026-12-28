"""Prepare CPython's zipped Tcl/Tk data for PyInstaller without system changes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import sys
from zipfile import ZipFile


def prepare_tk(base: Path, destination: Path, tcl_version: str, tk_version: str):
    result = {}
    for name, version, marker in (('tcl', tcl_version, 'init.tcl'), ('tk', tk_version, 'tk.tcl')):
        native = base/'tcl'/f'{name}{version}'
        if (native/marker).is_file():
            result[name.upper()+'_LIBRARY'] = str(native.resolve())
            continue
        archives = sorted((base/'tcl').glob(f'lib{name}{version}*.zip'))
        if len(archives) != 1:
            raise RuntimeError(f'Cannot locate the matching {name} runtime in this Python installation.')
        target = (destination/f'{name}{version}').resolve()
        with ZipFile(archives[0]) as archive:
            entries = []
            for info in archive.infolist():
                if info.is_dir():
                    continue
                path = PurePosixPath(info.filename)
                if (path.is_absolute() or '..' in path.parts or '\\' in info.filename
                        or not path.parts or path.parts[0] != name+'_library'
                        or any(':' in part for part in path.parts)):
                    raise ValueError('Unexpected path in Tcl/Tk archive.')
                relative = Path(*path.parts[1:])
                entries.append((info, relative))
            if not any(relative == Path(marker) for _,relative in entries):
                raise RuntimeError(f'Missing {name} initialization script.')
            for info, relative in entries:
                output = target/relative
                if not output.resolve().is_relative_to(target):
                    raise ValueError('Unsafe Tcl/Tk output path.')
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(archive.read(info))
        result[name.upper()+'_LIBRARY'] = str(target)
    return result


if __name__ == '__main__':
    import _tkinter
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', type=Path, default=Path('.build/tcl-runtime'))
    args = parser.parse_args()
    print(json.dumps(prepare_tk(Path(sys.base_prefix), args.destination,
                               _tkinter.TCL_VERSION, _tkinter.TK_VERSION)))
