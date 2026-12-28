"""Export a fresh public source tree without private Git history or OCR weights."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

from release import ROOT, source_payload


def export_source(destination: Path, root: Path = ROOT) -> Path:
    root = root.resolve()
    destination = destination.resolve()
    payload = source_payload(root)
    # Never overlay another repository, delete files or copy a .git directory.
    destination.mkdir(parents=True, exist_ok=False)
    for path, relative in payload:
        target = destination/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='A new, nonexistent directory')
    print(export_source(parser.parse_args().destination))
