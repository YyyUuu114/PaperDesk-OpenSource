"""Local, page-numbered evidence for explicit document-wide reading requests."""
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import unicodedata


def _normalize(text):
    text = unicodedata.normalize('NFKC', str(text)).casefold()
    text = re.sub(r'(?<=[a-z])-[ \t]*\r?\n(?=[a-z])', '', text)
    return ' '.join(text.split())


def _query_terms(terms):
    valid = {}
    if isinstance(terms, str):
        terms = (terms,)
    for term in terms or ():
        if not isinstance(term, str) or any(
            unicodedata.category(c) in ('Cc', 'Cs') and c not in '\t\r\n' for c in term
        ):
            continue
        normalized = _normalize(term)
        if 0 < len(normalized) <= 160:
            valid[normalized] = None
            if len(valid) == 8:
                break
    return tuple(valid)


def _excerpt(passage, match, pattern):
    # Offsets coincide for ordinary text, but compatibility characters (e.g. ﬃ)
    # may expand, and combining characters may contract. Keep the original glyphs.
    start = max(0, match.start() - 135)
    candidate = passage[start:start + 490]
    if passage.isascii() or pattern.search(_normalize(candidate)):
        return candidate
    # Recover the original offset from normalized prefixes of this short passage.
    left, right = 0, len(passage)
    while left < right:
        mid = (left + right) // 2
        if len(_normalize(passage[:mid])) <= match.start():
            left = mid + 1
        else:
            right = mid
    start = max(0, left - 1 - 135)
    candidate = passage[start:start + 490]
    if pattern.search(_normalize(candidate)):
        return candidate
    # A long match may itself be contracted. Anchor at the source match boundary.
    start = max(0, left - 1)
    candidate = passage[start:start + 490]
    return candidate if pattern.search(_normalize(candidate)) else None


def build_index(db_path, pages):
    """Consume numbered text only on a cache miss. Publish a complete index atomically."""
    path = Path(db_path)
    if path.is_file():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, suffix='.building')
    os.close(fd)
    try:
        db = sqlite3.connect(name)
        try:
            db.execute('CREATE TABLE passages(page INTEGER, seq INTEGER, text TEXT, norm TEXT)')
            try:
                db.execute("CREATE VIRTUAL TABLE words USING fts5(norm, content='passages', tokenize='trigram')")
            except sqlite3.OperationalError:
                pass
            for page, value in pages:
                # Overlap covers terms that span lines or chunk boundaries.
                value = re.sub(r'(?<=[A-Za-z])-[ \t]*\r?\n(?=[a-z])', '', str(value))
                value = ' '.join(value.split())
                for start in range(0, len(value), 720):
                    piece = value[start:start + 920]
                    db.execute('INSERT INTO passages VALUES(?,?,?,?)',
                               (page, start, piece, _normalize(piece)))
                    if start + 920 >= len(value):
                        break
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='words'").fetchone():
                db.execute("INSERT INTO words(words) VALUES('rebuild')")
            db.commit()
        finally:
            db.close()
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def find_references(db_path, pages, terms, *, origin_page=None, limit=5):
    """Return bounded excerpts from distinct pages. Untagged follow-ups do no I/O."""
    terms = _query_terms(terms)
    if not terms or limit < 1:
        return []
    build_index(db_path, pages)
    db = sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        trigram = bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='words'").fetchone())
        hits = {}
        for term in terms:
            where, params = 'instr(norm,?) > 0', [term]
            if trigram and len(term) >= 3:
                where = 'rowid IN (SELECT rowid FROM words WHERE words MATCH ?)'
                params = ['"' + term.replace('"', '""') + '"']
            pattern = re.compile((r'(?<![a-z0-9_])' if term[0].isascii() and term[0].isalnum() else '')
                                 + re.escape(term)
                                 + (r'(?![a-z0-9_])' if term[-1].isascii() and term[-1].isalnum() else ''))
            for page, passage, normalized in db.execute(
                    f'SELECT page,text,norm FROM passages WHERE {where}', params):
                match = pattern.search(normalized)
                if not match:
                    continue
                score = 2 * len([t for t in terms if t in normalized])
                if re.search(r'\b(?:defined|means|refers to|denotes|is the)\b|定义|称为|是指', normalized):
                    score += 2
                if page == origin_page:
                    score -= 3
                if page not in hits or hits[page][0] < score:
                    excerpt = _excerpt(passage, match, pattern)
                    if excerpt:
                        hits[page] = score, excerpt
        return [{'page': p, 'text': hits[p][1]} for p in sorted(hits, key=lambda p: (-hits[p][0], p))[:limit]]
    finally:
        db.close()
