"""The application version is declared once, in the repository's VERSION file."""
from pathlib import Path
import re
import sys

VERSION_FILE = (Path(sys._MEIPASS) if getattr(sys, 'frozen', False)
                else Path(__file__).resolve().parents[1]) / 'VERSION'
VERSION = VERSION_FILE.read_text(encoding='utf-8').strip()
if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', VERSION):
    raise RuntimeError('VERSION must contain a three-part release version, for example 0.3.1.')
