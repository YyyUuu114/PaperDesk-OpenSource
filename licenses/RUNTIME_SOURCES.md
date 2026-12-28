# Runtime source index

The reviewed versioned upstream archives, SHA-256 values and original URLs are
recorded in [THIRD_PARTY_SOURCES.json](THIRD_PARTY_SOURCES.json). The separate
third-party source supplement preserves those archives. Use
`python fetch_third_party_sources.py --verify-only --directory PATH` to verify it,
or omit `--verify-only` to fetch from the recorded official locations.

Original licenses, copyright notices and source attribution records are in
`third-party/`; [THIRD_PARTY_FILES.json](THIRD_PARTY_FILES.json) identifies their
origin and exact bytes. Qt's source notice collection also includes build/test
notices: their presence does not assert every source component is in the binary.

| Shipped component | Version / source |
| --- | --- |
| CPython | 3.14.7, official CPython release and its PCbuild external dependency pins |
| PyMuPDF / MuPDF | 1.26.7 / 1.26.12; the pair is explicitly selected by upstream setup.py |
| Qt / PySide6 / Shiboken | 6.12.0; qtbase, qtdeclarative, qtsvg, qtimageformats, qttranslations, pyside-setup |
| Software OpenGL | Mesa 11.2.2 / LLVM 3.6.2; official Qt prebuilt and 2016 build recipe |
| OpenSSL | 3.5.7; CPython's openssl-bin-3.5.7 and matching source dependency |
| Tcl / Tk | 9.0.4.0 / 9.0.4.1 CPython source dependency snapshots |
| Tcl bundled dependencies | LibTomMath 1.3.0, zlib 1.3.2, cookiejar 0.2.0 / IDNA 1.0.1, bundled PSL and tzdata |
| CPython external dependencies | bzip2 1.0.8, libffi 3.4.4, libmpdec 4.0.0, XZ/liblzma 5.2.5, zlib-ng 2.2.4, Zstd 1.5.7 |
| CPython internal dependencies | Expat, HACL*, pyzstd and other notices from the 3.14.7 source/license documentation |
| SQLite | 3.50.4 runtime; CPython 3.14.7 PCbuild pins [sqlite-3.50.4.0](https://github.com/python/cpython-source-deps/tree/sqlite-3.50.4.0) |
| PyInstaller bootloader | 6.22.3; bootloader exception and statically linked zlib 1.3.2 notice |
| Formula libraries | Ziamath 0.13, Ziafont 0.11, latex2mathml 3.81.1 |
| JavaScript formula conversion | UnicodeMathML 1.0.7, MathML-to-LaTeX 1.8.0, xmldom 0.9.10 |
| Formula fonts | STIX Two Math 2.11 b159 and DejaVu Sans 2.37, as distributed in the formula wheels |

The inspected Windows x64 portable application includes `_sqlite3.pyd` and
`sqlite3.dll` for local document indexing. The supplement includes the pinned SQLite Windows source snapshot. The CPython source
archive contains the PCbuild pin and SQLite build project.

The portable application includes Schannel, OpenSSL and certificate-only
Qt TLS plugins. Python's OpenSSL DLLs are 3.5.7.
Windows APIs/fonts/OCR, Microsoft's VC Runtime, and optional offline AI OCR
weights/PyTorch are external prerequisites or user-installed components, not
part of this release's runtime payload. Unrelated PATH OpenSSL 3.6.5 DLLs from
the previous private candidate are excluded from 1.7.2 onward.

See [rebuild and replacement instructions](../docs/THIRD_PARTY_BUILD.md) for
the exact source mapping, library replacement rights, Windows prerequisite,
and limits of byte-for-byte reproducibility. See [release checks](../docs/PUBLIC_RELEASE.md)
for private/public status and packaging verification.
