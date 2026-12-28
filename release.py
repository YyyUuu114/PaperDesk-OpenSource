"""Create one immutable portable release and its matching source archive."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
DOCS = ('VERSION','Launch.cmd','LICENSE','THIRD_PARTY_NOTICES.md','使用说明.md',
        'CHANGELOG.md','UPGRADING.md','README.md','RELIABILITY.md','docs/AI_OCR_SETUP.md',
        'docs/PUBLIC_RELEASE.md','docs/THIRD_PARTY_BUILD.md','PRIVACY.md','SECURITY.md',
        'docs/ASSETS.md','docs/SBOM.cdx.json','FOR_AI_AGENT.md','README.en.md','docs/images/workspace.png','CONTRIBUTING.md')
BUILD_FILES = ('build.ps1','PaperDesk.spec','Bootstrap.spec','Installer.spec','release.py','export_source.py',
               'fetch_third_party_sources.py','build_policy.py','generate_sbom.py')
SOURCE_DOCS = ('SOURCE_FILES.txt','.github/ISSUE_TEMPLATE/bug_report.md',
               '.github/ISSUE_TEMPLATE/feature_request.md','.github/workflows/checks.yml')
OCR_FILES = ('README.md','install.ps1','runner.py','test_install.ps1')
LICENSE_FILES = ('AGPL-3.0.txt','GPL-3.0.txt','LGPL-3.0.txt','LicenseRef-Qt-Commercial.txt',
    'PyInstaller-COPYING.txt','PyMuPDF-COPYING.txt','PyMuPDF-METADATA.txt',
    'PySide6-Essentials-METADATA.txt','Python-LICENSE.txt','SOURCES.md','RUNTIME_SOURCES.md',
    'Tcl-license.terms.txt','Tk-license.terms.txt','shiboken6-METADATA.txt',
    'THIRD_PARTY_FILES.json','THIRD_PARTY_SOURCES.json')
BRAND_FILES = ('paperdesk.svg','paperdesk.ico','paperdesk-pdf.svg','paperdesk-pdf.ico','generate_icons.py','README.md') + tuple(
    f'paperdesk-{size}.png' for size in (16,20,24,32,40,48,64,128,256,512,1024))
FORMULA_FILES = ('README.md','unicodemath.js','mathml-to-latex.js') + tuple(
    f'LICENSE-{name}.txt' for name in ('UnicodeMathML','MathMLToLaTeX','Xmldom',
        'Ziamath','Ziafont','Latex2MathML','STIX','DejaVu'))
SCROLLBAR_FILES = ('up.png', 'down.png', 'left.png', 'right.png')


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def source_revision(root: Path):
    """Read local Git metadata without connecting to a remote."""
    try:
        top = subprocess.run(['git','-C',str(root),'rev-parse','--show-toplevel'],
            capture_output=True,text=True,check=True).stdout.strip()
        if Path(top).resolve() != root.resolve():
            return None, None
        commit = subprocess.run(['git','-C',str(root),'rev-parse','HEAD'],
            capture_output=True,text=True,check=True).stdout.strip()
        status = subprocess.run(['git','-C',str(root),'status','--porcelain','--untracked-files=normal'],
            capture_output=True,text=True,check=True).stdout
        return commit, bool(status.strip())
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None, None


def tree_files(directory: Path, prefix: Path, allowed_suffixes=None):
    if not directory.is_dir():
        raise FileNotFoundError(f'Required directory missing: {directory}')
    return [(path,prefix/path.relative_to(directory)) for path in sorted(directory.rglob('*'))
            if path.is_file() and not path.is_symlink() and '__pycache__' not in path.parts
            and path.suffix.lower() not in ('.pyc','.pyo')
            and (allowed_suffixes is None or path.suffix.lower() in allowed_suffixes)]


def file_manifest(payload):
    return [{'path':relative.as_posix(),'size':path.stat().st_size,'sha256':sha256(path)}
            for path,relative in sorted(payload,key=lambda item:item[1].as_posix())]


def shared_payload(root: Path):
    shared = []
    for name in LICENSE_FILES:
        path = root/'licenses'/name
        if not path.is_file() or path.is_symlink():
            raise FileNotFoundError(f'Required license missing: {path}')
        shared.append((path,Path('licenses')/name))
    # Only the reviewed, hash-pinned original notices are exported. Never scan
    # a broad working directory for license-looking files or downloaded data.
    inventory = json.loads((root/'licenses/THIRD_PARTY_FILES.json').read_text(encoding='utf-8'))
    seen = set()
    for entry in inventory['files']:
        name = entry['path']
        relative = Path(name)
        if (relative.is_absolute() or relative.as_posix() != name or '..' in relative.parts
                or len(relative.parts) < 3 or relative.parts[:2] != ('licenses','third-party')
                or name.casefold() in seen or any(
                    re.search(r'[<>:"\\|?*\x00-\x1f]',part) or part.endswith((' ','.'))
                    or re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',part)
                    for part in relative.parts)):
            raise ValueError('Invalid or duplicate third-party notice path.')
        seen.add(name.casefold())
        path = root/relative
        if (not path.is_file() or path.is_symlink()
                or not path.resolve().is_relative_to((root/'licenses/third-party').resolve())):
            raise FileNotFoundError(f'Required third-party notice missing: {relative}')
        if path.stat().st_size != entry['size'] or sha256(path) != entry['sha256']:
            raise ValueError(f'Third-party notice integrity mismatch: {relative}')
        shared.append((path,relative))
    if (root/'ocr-runtime').is_dir():
        for name in OCR_FILES:
            path = root/'ocr-runtime'/name
            if not path.is_file() or path.is_symlink():
                raise FileNotFoundError(f'Required OCR adapter missing: {path}')
            shared.append((path,Path('ocr-runtime')/name))
    for name in DOCS:
        path = root/name
        if not path.is_file() or path.is_symlink():
            raise FileNotFoundError(f'Required release file missing: {path}')
        shared.append((path,Path(name)))
    return shared


def source_payload(root: Path):
    """Public source allowlist; never export local history or team instructions."""
    source = shared_payload(root)
    selected = set()
    for line in (root/'SOURCE_FILES.txt').read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        relative = Path(line)
        if (relative.is_absolute() or relative.as_posix() != line or '..' in relative.parts
                or len(relative.parts) < 2 or relative.parts[0] != 'source'
                or relative.suffix not in ('.py','.ps1','.txt','.json') or line in selected):
            raise ValueError('Invalid or duplicate public source inventory entry.')
        selected.add(line)
        path = root/relative
        if (not path.is_file() or path.is_symlink()
                or not path.resolve().is_relative_to(root.resolve())):
            raise FileNotFoundError(f'Required public source missing: {relative}')
        source.append((path,relative))
    if 'source/app.py' not in selected:
        raise ValueError('Public source inventory lacks the application entry point.')
    for folder, names in (('assets/formula', FORMULA_FILES), ('assets/scrollbars', SCROLLBAR_FILES), ('assets', BRAND_FILES),
                          ('', BUILD_FILES + SOURCE_DOCS)):
        for name in names:
            relative = Path(folder)/name
            path = root/relative
            if not path.is_file() or path.is_symlink():
                raise FileNotFoundError(f'Required source or branding asset missing: {path}')
            source.append((path,relative))
    for name in ('.gitignore','.gitattributes'):
        path = root/name
        if path.is_file() and not path.is_symlink():
            source.append((path,Path(name)))
    return source


def create_archive(path: Path, archive_root: str, payload, manifest_bytes: bytes):
    with ZipFile(path,'x',ZIP_DEFLATED,compresslevel=6) as stream:
        for source,relative in payload:
            stream.write(source,(Path(archive_root)/relative).as_posix())
        stream.writestr(f'{archive_root}/release-manifest.json',manifest_bytes)
    with ZipFile(path) as stream:
        if stream.testzip() is not None:
            raise ValueError(f'ZIP integrity check failed: {path.name}')


def release(app_dir: Path, output_dir: Path, root: Path = ROOT, bootstrap_exe: Path | None = None) -> Path:
    root = root.resolve()
    version = (root/'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', version):
        raise ValueError('VERSION must be a three-part release number.')
    portable_name = f'PaperDesk-{version}-windows-x64-portable'
    source_name = f'PaperDesk-{version}-source'
    output_dir = output_dir.resolve()
    final_dir = output_dir/version
    if final_dir.exists():
        raise FileExistsError(f'Release {version} already exists: {final_dir}. Use a new VERSION; never overwrite a release.')
    app_dir = app_dir.resolve()
    if not (app_dir/'PaperDesk.exe').is_file():
        raise FileNotFoundError(f'Compiled application not found: {app_dir}/PaperDesk.exe')
    built_version = (app_dir/'_internal/VERSION').read_text(encoding='utf-8').strip()
    if built_version != version:
        raise ValueError(f'Compiled application is {built_version}, but VERSION is {version}. Rebuild before packaging.')
    commit, dirty = source_revision(root)
    shared = shared_payload(root)
    # Explicit product whitelist excludes personal screenshots, local PDFs,
    # credentials, test evidence and build work directories from both archives.
    portable = tree_files(app_dir,Path('app/PaperDesk')) + shared
    if int(version.split('.')[0]) >= 1:
        bootstrap_exe = bootstrap_exe or root/'.build/bootstrap/PaperDesk.exe'
        if not bootstrap_exe.is_file():
            raise FileNotFoundError('Build the stable launcher before packaging a baseline release.')
        portable.append((bootstrap_exe,Path('bootstrap/PaperDesk.exe')))
    source = source_payload(root)
    # The README uses the same relative logo path in both distributions.
    logo = Path('assets/paperdesk-128.png')
    portable.append((root / logo, logo))
    manifest = {
        'schema_version':1, 'update_schema':1, 'product':'PaperDesk', 'version':version,
        'platform':'windows-x64', 'distribution':'portable',
        'portable_archive':portable_name+'.zip', 'portable_root':portable_name,
        'source_archive':source_name+'.zip', 'source_root':source_name,
        'source_commit':commit, 'source_dirty':dirty,
        'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'portable_files':file_manifest(portable), 'source_files':file_manifest(source),
    }
    manifest_bytes = (json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
    output_dir.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f'.{portable_name}-',dir=output_dir) as tmp:
        staging = Path(tmp)/'release'
        staging.mkdir()
        archive = staging/f'{portable_name}.zip'
        source_archive = staging/f'{source_name}.zip'
        create_archive(archive,portable_name,portable,manifest_bytes)
        create_archive(source_archive,source_name,source,manifest_bytes)
        manifest_path = staging/'release-manifest.json'
        manifest_path.write_bytes(manifest_bytes)
        sums = ''.join(f'{sha256(path)}  {path.name}\n' for path in (archive,source_archive,manifest_path))
        (staging/'SHA256SUMS.txt').write_text(sums,encoding='utf-8')
        if final_dir.exists():
            raise FileExistsError(f'Release directory appeared during packaging: {final_dir}')
        staging.rename(final_dir)
    return final_dir/f'{portable_name}.zip'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app-dir',type=Path,default=ROOT/'.build/app/PaperDesk')
    parser.add_argument('--output-dir',type=Path,default=ROOT.parent/'releases')
    parser.add_argument('--bootstrap-exe',type=Path)
    args = parser.parse_args()
    print(release(args.app_dir,args.output_dir,bootstrap_exe=args.bootstrap_exe))


if __name__ == '__main__':
    main()
