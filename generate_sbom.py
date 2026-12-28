"""Generate PaperDesk's Windows x64 CycloneDX inventory from local release inputs."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent
QT_LICENSE = "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only"
LICENSES = {
    "CPython": "Python-2.0",
    "OpenSSL (CPython source dependency)": "Apache-2.0",
    "latex2mathml": "MIT",
    "MathML-to-LaTeX": "MIT",
    "UnicodeMathML": "MIT",
    "@xmldom/xmldom": "MIT",
    "ziafont": "MIT",
    "ziamath": "MIT",
    "PyMuPDF": "AGPL-3.0-only",
    "MuPDF": "AGPL-3.0-only",
    "STIX Two Math": "OFL-1.1",
    "PySide6 Essentials": QT_LICENSE,
    "Shiboken6": QT_LICENSE,
}


def read_manifest(filename, key):
    return json.loads((ROOT / "licenses" / filename).read_text(encoding="utf-8"))[key]


def verify(path, entry):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if path.stat().st_size != entry["size"] or digest != entry["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch: {path}")


def inventory(archives, version):
    root_ref = "paperdesk"
    components = []
    dependencies = []

    def add(name, component_version, *, sources=(), parent=root_ref, license_name=None, scope="runtime"):
        ref = f"paperdesk:{name.lower().replace(' ', '-')}"
        component = {
            "type": "library", "bom-ref": ref, "name": name, "version": component_version,
            "properties": [{"name": "paperdesk:distribution-role", "value": scope}],
        }
        if expression := LICENSES.get(name):
            component["licenses"] = [{"expression": expression}]
        elif license_name:
            component["licenses"] = [{"license": {"name": license_name}}]
        if sources:
            component["externalReferences"] = [
                {"type": "distribution", "url": item["url"], "comment": f'Upstream source: {item["filename"]}',
                 "hashes": [{"alg": "SHA-256", "content": item["sha256"]}]}
                for item in sources
            ]
        components.append(component)
        dependencies.append((parent, ref))
        return ref

    by_name = {item["component"]: item for item in archives}
    alternates = {"MathML-to-LaTeX source", "pyside-setup"}
    py_ref = "paperdesk:cpython"
    qt_ref = "paperdesk:pyside6-essentials"
    for item in archives:
        name = item["component"]
        if name in alternates:
            continue
        parent, sources = root_ref, [item]
        license_name = None
        if name.startswith("CPython external: ") or name.startswith("OpenSSL"):
            parent = py_ref
        elif name == "SQLite":
            parent = py_ref
            license_name = "SQLite public domain dedication"
        elif name == "MuPDF":
            parent = "paperdesk:pymupdf"
        elif name.startswith("qt"):
            parent = qt_ref
            license_name = "Module-specific terms in Qt LICENSES and qt_attribution.json"
        elif name == "LLVM":
            parent = "paperdesk:mesa"
            license_name = "University of Illinois/NCSA Open Source License"
        elif name == "xmldom":
            name = "@xmldom/xmldom"
            parent = "paperdesk:mathml-to-latex"
        elif name == "MathML-to-LaTeX":
            sources.append(by_name["MathML-to-LaTeX source"])
        elif name == "pyinstaller":
            license_name = "GPL-2.0-or-later with PyInstaller bootloader exception"
        add(name, item["version"], sources=sources, parent=parent, license_name=license_name,
            scope="bundled bootloader" if name == "pyinstaller" else "runtime")

    pyside = by_name["pyside-setup"]
    add("PySide6 Essentials", pyside["version"], sources=[pyside])
    add("Shiboken6", pyside["version"], sources=[pyside], parent=qt_ref)
    add("STIX Two Math", "2.11 b159", parent="paperdesk:ziamath", scope="font")
    add("DejaVu Sans", "2.37", parent="paperdesk:ziafont", scope="font",
        license_name="Bitstream Vera and DejaVu font terms")
    component_ref = {"type": "application", "bom-ref": root_ref, "name": "PaperDesk", "version": version,
                     "licenses": [{"expression": "AGPL-3.0-only"}]}
    refs = [root_ref, *(component["bom-ref"] for component in components)]
    return {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "metadata": {"component": component_ref, "properties": [
            {"name": "paperdesk:target", "value": "Windows x64"},
            {"name": "paperdesk:inventory-evidence", "value": "licenses/THIRD_PARTY_FILES.json"},
            {"name": "paperdesk:source-index", "value": "licenses/THIRD_PARTY_SOURCES.json"},
        ]},
        "components": sorted(components, key=lambda component: component["bom-ref"]),
        "dependencies": [
            {"ref": ref, "dependsOn": sorted(child for parent, child in dependencies if parent == ref)}
            for ref in sorted(refs)
        ],
        "compositions": [{"aggregate": "incomplete", "assemblies": [root_ref]}],
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="docs/SBOM.cdx.json", type=Path)
    parser.add_argument("--verify-archives", type=Path, help="Verify the local upstream archive directory")
    args = parser.parse_args()
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        parser.error("VERSION must contain a three-part release number")
    archives = read_manifest("THIRD_PARTY_SOURCES.json", "archives")
    notices = read_manifest("THIRD_PARTY_FILES.json", "files")
    for entry in notices:
        verify(ROOT / entry["path"], entry)
    if args.verify_archives:
        for entry in archives:
            verify(args.verify_archives / entry["filename"], entry)
    output = json.dumps(inventory(archives, version), ensure_ascii=False, indent=2) + "\n"
    args.output.write_text(output, encoding="utf-8", newline="\n")
    print(f"{version}: {len(notices)} notice files verified; "
          f"{len(archives) if args.verify_archives else 0} source archives verified; {args.output}")


if __name__ == "__main__":
    main()
