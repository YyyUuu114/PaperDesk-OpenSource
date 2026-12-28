"""Fetch reviewed third-party sources without installing or executing them."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import os
import tempfile
import time
from urllib.parse import urlsplit
import urllib.request
from zipfile import ZipFile, ZIP_STORED

ROOT = Path(__file__).resolve().parent


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def load_inventory(root=ROOT):
    data = json.loads((root/'licenses/THIRD_PARTY_SOURCES.json').read_text(encoding='utf-8'))
    seen = set()
    for entry in data['archives']:
        name = entry['filename']
        if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.+-]*',name)
                or name.casefold() in seen or name.endswith('.')
                or re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',name)
                or not re.fullmatch('[0-9a-f]{64}',entry['sha256'])
                or not isinstance(entry['size'],int) or not 0 < entry['size'] <= 3 * 1024**3):
            raise ValueError('Invalid source archive inventory.')
        seen.add(name.casefold())
        address = urlsplit(entry['url'])
        if address.scheme != 'https' or not address.hostname or address.username or address.password:
            raise ValueError('Source archives require public HTTPS URLs.')
    return data['archives']


def matches(path, entry):
    return (path.is_file() and not path.is_symlink() and path.stat().st_size == entry['size']
            and digest(path) == entry['sha256'])


class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        address = urlsplit(newurl)
        if address.scheme != 'https' or address.username or address.password:
            raise ValueError('Source download redirected outside public HTTPS.')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def publish(partial, target):
    # Windows rename fails if target exists; POSIX rename would overwrite it.
    if os.name == 'nt':
        partial.rename(target)
    else:
        os.link(partial,target)


def obtain(entry, directory, verify_only=False):
    target = directory/entry['filename']
    if target.exists():
        if not matches(target,entry):
            raise ValueError('Existing archive does not match: '+target.name)
        return target
    if verify_only:
        raise FileNotFoundError(target)
    opener = urllib.request.build_opener(HTTPSRedirect())
    for attempt in range(3):
        handle, temporary = tempfile.mkstemp(prefix='.paperdesk-source-',suffix='.part',dir=directory)
        partial = Path(temporary)
        try:
            request = urllib.request.Request(entry['url'],headers={'User-Agent':'PaperDesk-source-fetch/1'})
            with os.fdopen(handle,'wb') as output, opener.open(request,timeout=60) as response:
                if urlsplit(response.url).scheme != 'https':
                    raise ValueError('Source download redirected outside HTTPS.')
                size = 0
                while block := response.read(1024 * 1024):
                    size += len(block)
                    if size > entry['size']:
                        raise ValueError('Source download exceeds reviewed size.')
                    output.write(block)
            if not matches(partial,entry):
                raise ValueError('Source archive checksum mismatch: '+target.name)
            # Publish atomically, retaining any file created by another writer.
            try:
                publish(partial,target)
            except FileExistsError:
                if not matches(target,entry):
                    raise ValueError('Another writer created a different archive: '+target.name)
            return target
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
        finally:
            partial.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,default=ROOT/'.build/third-party-sources')
    parser.add_argument('--verify-only',action='store_true',help='Do not use the network.')
    parser.add_argument('--bundle',type=Path,help='Create a new, versioned source supplement ZIP.')
    args = parser.parse_args()
    args.directory.mkdir(parents=True,exist_ok=True)
    paths = []
    for entry in load_inventory():
        path = obtain(entry,args.directory,args.verify_only)
        paths.append(path)
        print('Verified '+path.name,flush=True)
    if args.bundle:
        version = (ROOT/'VERSION').read_text(encoding='utf-8').strip()
        if not re.fullmatch(r'\d+\.\d+\.\d+',version):
            raise ValueError('Invalid VERSION.')
        prefix = f'PaperDesk-{version}-third-party-sources/'
        args.bundle.parent.mkdir(parents=True,exist_ok=True)
        # Upstream archives are already compressed; preserve their original bytes.
        with ZipFile(args.bundle,'x',ZIP_STORED) as archive:
            for path in paths:
                archive.write(path,prefix+'archives/'+path.name)
            for name in ('VERSION','licenses/THIRD_PARTY_SOURCES.json','licenses/RUNTIME_SOURCES.md',
                         'docs/THIRD_PARTY_BUILD.md','fetch_third_party_sources.py'):
                archive.write(ROOT/name,prefix+name)
            archive.writestr(prefix+'README.txt',
                'This is the third-party source supplement for PaperDesk '+version+'.\n'
                'Upstream archives retain their original bytes. Verify against licenses/THIRD_PARTY_SOURCES.json.\n'
                'Application source and original license/NOTICE files are in the matching '
                'PaperDesk-'+version+'-source.zip distributed alongside this supplement.\n'
                'Relative links in docs/THIRD_PARTY_BUILD.md refer to that application source archive.\n')
        print(digest(args.bundle)+'  '+args.bundle.name)


if __name__ == '__main__':
    main()
