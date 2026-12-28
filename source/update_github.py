"""Anonymous, read-only release downloads from the fixed public GitHub repository."""
from __future__ import annotations

import hashlib
import http.client
import json
import math
from pathlib import Path
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

from version import VERSION

REPO = 'YyyUuu114/PaperDesk-OpenSource'
API_ROOT = 'https://api.github.com/repos/' + REPO
CDN_HOSTS = frozenset(('release-assets.githubusercontent.com',
                       'objects.githubusercontent.com', 'github-releases.githubusercontent.com'))
MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024
MAX_METADATA_BYTES = 2 * 1024 * 1024
MAX_MANIFEST_BYTES = 8 * 1024 * 1024
MAX_CHECKSUM_BYTES = 256 * 1024
MAX_DOWNLOAD_SECONDS = 1800
CHUNK_BYTES = 128 * 1024
_VERSION = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z')
_SHA256 = re.compile(r'[a-fA-F0-9]{64}\Z')
_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,180}\Z')


class UpdateError(RuntimeError):
    pass


class UpdateCancelled(UpdateError):
    pass


def _cancel(cancelled):
    if cancelled is not None and cancelled():
        raise UpdateCancelled('已取消更新下载。')


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def _timeout(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 1 <= value <= 60:
        raise UpdateError('更新网络超时必须为 1 到 60 秒。')
    return float(value)


def _valid_url(url, api_url, binary):
    if not isinstance(url,str) or len(url) > 16384 or any(ord(c) <= 32 or ord(c) == 127 for c in url):
        raise UpdateError('更新服务器返回了无效下载地址。')
    try:
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme != 'https' or parsed.username is not None or parsed.password is not None
                or parsed.fragment or parsed.port not in (None,443)):
            raise ValueError
        if parsed.hostname == 'api.github.com':
            if url != api_url:
                raise ValueError
        elif not binary or parsed.hostname not in CDN_HOSTS:
            raise ValueError
    except ValueError:
        raise UpdateError('已拒绝不受信任的更新下载地址。') from None


def _open(api_url, *, binary, timeout, cancelled):
    opener = urllib.request.build_opener(_NoRedirect())
    url = api_url
    for hop in range(5):
        _cancel(cancelled)
        _valid_url(url,api_url,binary)
        headers = {'User-Agent':'PaperDesk-Updater',
                   'Accept':'application/octet-stream' if binary else 'application/vnd.github+json'}
        if urllib.parse.urlsplit(url).hostname == 'api.github.com':
            headers['X-GitHub-Api-Version'] = '2022-11-28'
        try:
            response = opener.open(urllib.request.Request(url,headers=headers),
                                   timeout=min(timeout,5) if cancelled else timeout)
        except urllib.error.HTTPError as error:
            status = error.code
            location = error.headers.get('Location') if error.headers else None
            error.close()
            _cancel(cancelled)
            if binary and status in (301,302,303,307,308) and location:
                url = urllib.parse.urljoin(url,location)
                continue
            if status == 401:
                raise UpdateError('无法公开访问更新资源（HTTP 401）。请稍后重试或安装本地更新包。') from None
            if status == 403:
                raise UpdateError('GitHub 暂时拒绝访问或请求次数已达上限（HTTP 403）。请稍后重试。') from None
            if status == 404:
                if api_url.endswith('/releases/latest'):
                    raise UpdateError('未找到公开的正式版本（HTTP 404）。仓库可能尚未开放或尚未发布版本，可安装本地更新包。') from None
                raise UpdateError('无法读取此发布或附件（HTTP 404）。请重新检查更新。') from None
            raise UpdateError(f'更新服务请求失败（HTTP {status}）。') from None
        except (OSError, urllib.error.URLError, http.client.HTTPException, ValueError):
            _cancel(cancelled)
            raise UpdateError('无法连接更新服务，请检查网络后重试。') from None
        if response.status != 200 or response.geturl() != url:
            response.close()
            _cancel(cancelled)
            raise UpdateError('更新服务返回了意外响应。')
        return response
    raise UpdateError('更新下载重定向次数过多。')


def _stream(api_url, *, maximum, expected_size=None, output=None,
            progress=None, cancelled=None, timeout=20):
    binary = '/releases/assets/' in api_url
    started = time.monotonic()
    received = 0
    digest = hashlib.sha256()
    chunks = []
    try:
        with _open(api_url,binary=binary,timeout=timeout,cancelled=cancelled) as response:
            length = response.headers.get('Content-Length')
            if length is not None:
                if not length.isdecimal() or int(length) > maximum or (expected_size is not None and int(length) != expected_size):
                    raise UpdateError('更新文件大小与发布信息不一致。')
            while True:
                _cancel(cancelled)
                if time.monotonic()-started > (MAX_DOWNLOAD_SECONDS if binary else timeout):
                    raise UpdateError('更新下载超过允许的总时长。')
                chunk = response.read(CHUNK_BYTES)
                if not chunk:
                    break
                received += len(chunk)
                if received > maximum or (expected_size is not None and received > expected_size):
                    raise UpdateError('更新文件超出允许的大小。')
                digest.update(chunk)
                if output is None:
                    chunks.append(chunk)
                else:
                    output.write(chunk)
                if progress:
                    progress(received,expected_size or (int(length) if length else 0))
        _cancel(cancelled)
        if expected_size is not None and received != expected_size:
            raise UpdateError('更新文件下载不完整。')
        return b''.join(chunks),digest.hexdigest()
    except (OSError, urllib.error.URLError, http.client.HTTPException):
        _cancel(cancelled)
        raise UpdateError('更新文件传输失败，请稍后重试。') from None


def _json(data):
    try:
        result = json.loads(data.decode('utf-8'))
        if not isinstance(result,dict):
            raise ValueError
        return result
    except (ValueError,UnicodeError):
        raise UpdateError('更新服务返回了无效的发布信息。') from None


def _version(value):
    if not isinstance(value,str) or len(value)>60 or not _VERSION.fullmatch(value):
        raise UpdateError('更新版本号格式无效。')
    return tuple(map(int,value.split('.')))


def _asset(asset, tag):
    if not isinstance(asset,dict):
        raise UpdateError('更新附件信息无效。')
    number,name,size = asset.get('id'),asset.get('name'),asset.get('size')
    if (type(number) is not int or number<=0 or not isinstance(name,str) or not _NAME.fullmatch(name)
            or type(size) is not int or not 0<size<=MAX_ARCHIVE_BYTES or asset.get('state')!='uploaded'):
        raise UpdateError('更新附件名称、大小或状态无效。')
    url = API_ROOT+'/releases/assets/'+str(number)
    if asset.get('url')!=url or asset.get('browser_download_url')!=f'https://github.com/{REPO}/releases/download/{tag}/{name}':
        raise UpdateError('更新附件不属于指定仓库和版本。')
    digest = asset.get('digest')
    if digest is not None and (not isinstance(digest,str) or not digest.startswith('sha256:') or not _SHA256.fullmatch(digest[7:])):
        raise UpdateError('更新附件的 SHA-256 信息无效。')
    return {'id':number,'name':name,'size':size,'state':'uploaded','url':url,
            'browser_download_url':asset['browser_download_url'],'digest':digest.lower() if digest else None}


def _release(data):
    if not isinstance(data,dict) or data.get('draft') is not False or data.get('prerelease') is not False:
        raise UpdateError('只支持已发布的正式版本。')
    number,tag = data.get('id'),data.get('tag_name')
    version = tag[1:] if isinstance(tag,str) and tag.startswith('v') else tag
    _version(version)
    if type(number) is not int or number<=0 or data.get('url')!=API_ROOT+'/releases/'+str(number):
        raise UpdateError('发布信息不属于指定更新仓库。')
    if data.get('html_url')!=f'https://github.com/{REPO}/releases/tag/{tag}':
        raise UpdateError('发布页面不属于指定更新仓库。')
    raw_assets = data.get('assets')
    if not isinstance(raw_assets,list) or len(raw_assets)>100:
        raise UpdateError('更新附件列表无效。')
    assets = sorted((_asset(item,tag) for item in raw_assets),key=lambda asset:asset['id'])
    if len({a['name'].lower() for a in assets})!=len(assets) or len({a['id'] for a in assets})!=len(assets):
        raise UpdateError('更新发布包含重复附件。')
    named = {asset['name']:asset for asset in assets}
    portable = named.get(f'PaperDesk-{version}-windows-x64-portable.zip')
    checksum = named.get('SHA256SUMS.txt')
    manifest = named.get('release-manifest.json')
    if not portable or (not portable['digest'] and not checksum):
        raise UpdateError('该版本缺少 Windows 安装包或 SHA-256 校验信息。')
    if ((checksum and checksum['size']>MAX_CHECKSUM_BYTES)
            or (manifest and manifest['size']>MAX_MANIFEST_BYTES)):
        raise UpdateError('更新校验文件过大。')
    return {'repo':REPO,'id':number,'url':data['url'],'tag_name':tag,'version':version,
            'html_url':data['html_url'],'name':str(data.get('name') or tag)[:200],
            'body':str(data.get('body') or '')[:20000],
            'published_at':str(data.get('published_at') or '')[:60],
            'draft':False,'prerelease':False,'assets':assets,'portable_asset':portable,
            'checksum_asset':checksum,'manifest_asset':manifest}


def check_latest(*, current_version=VERSION, cancelled=None, timeout=20):
    current = _version(current_version)
    timeout = _timeout(timeout)
    _cancel(cancelled)
    data,_ = _stream(API_ROOT+'/releases/latest',maximum=MAX_METADATA_BYTES,
                   cancelled=cancelled,timeout=timeout)
    release = _release(_json(data))
    release['is_newer'] = _version(release['version'])>current
    return release


def _checksums(data):
    try:
        checksums = {}
        for line in data.decode('utf-8-sig').splitlines():
            if not line.strip():
                continue
            match = re.fullmatch(r'([a-fA-F0-9]{64})[ \t]+\*?([A-Za-z0-9][A-Za-z0-9._-]{0,180})',line)
            if not match or match[2].lower() in {name.lower() for name in checksums}:
                raise ValueError
            checksums[match[2]]=match[1].lower()
        return checksums
    except (UnicodeError,ValueError):
        raise UpdateError('SHA256SUMS 校验文件格式无效。') from None


def _expected(asset, checksums):
    official = asset['digest'][7:] if asset['digest'] else None
    recorded = checksums.get(asset['name'])
    if official and recorded and official!=recorded:
        raise UpdateError('更新发布的两份 SHA-256 校验信息不一致。')
    return official or recorded


def _copy_download(source, output, cancelled):
    while True:
        _cancel(cancelled)
        chunk = source.read(CHUNK_BYTES)
        _cancel(cancelled)
        if not chunk:
            return
        output.write(chunk)


def download_release(release, dest_dir, *, progress=None, cancelled=None, timeout=20):
    """Download verified ZIP and available sidecars into a caller temp directory.

    progress(received_bytes, total_bytes) reports the ZIP only. Reads have a
    bounded socket timeout; cancellation is checked between every input chunk.
    No existing destination file is replaced. Failed/cancelled staging is removed.
    """
    original = _release(release)
    timeout = _timeout(timeout)
    _cancel(cancelled)
    # Pin by release ID, not /latest: a newer release cannot replace this job.
    data,_ = _stream(original['url'],maximum=MAX_METADATA_BYTES,
                   cancelled=cancelled,timeout=timeout)
    current = _release(_json(data))
    if ((current['id'],current['tag_name'],current['assets']) !=
            (original['id'],original['tag_name'],original['assets'])):
        raise UpdateError('该发布的附件已改变，请重新检查更新。')
    destination = Path(dest_dir).resolve()
    selected = [asset for asset in (current['checksum_asset'],current['manifest_asset'],current['portable_asset']) if asset]
    installed = []
    complete = False
    try:
        destination.mkdir(parents=True,exist_ok=True)
        if any((destination/asset['name']).exists() for asset in selected):
            raise UpdateError('下载目录已有同名文件，请选择新的临时目录。')
        with tempfile.TemporaryDirectory(prefix='.paperdesk-update-',dir=destination) as directory:
            staging = Path(directory)
            checksums = {}
            for asset in selected:
                _cancel(cancelled)
                is_zip = asset is current['portable_asset']
                maximum = MAX_ARCHIVE_BYTES if is_zip else (MAX_CHECKSUM_BYTES if asset is current['checksum_asset'] else MAX_MANIFEST_BYTES)
                path = staging/asset['name']
                with path.open('xb') as output:
                    _,actual = _stream(asset['url'],maximum=maximum,
                        expected_size=asset['size'],output=output,progress=progress if is_zip else None,
                        cancelled=cancelled,timeout=timeout)
                expected = _expected(asset,checksums)
                if expected and actual!=expected:
                    raise UpdateError('更新文件 SHA-256 校验失败，已丢弃下载内容。')
                if is_zip and not expected:
                    raise UpdateError('此安装包缺少可信的 SHA-256 校验值。')
                if asset is current['checksum_asset']:
                    checksums = _checksums(path.read_bytes())
                elif asset is current['manifest_asset']:
                    manifest = _json(path.read_bytes())
                    required = {'schema_version':1,'product':'PaperDesk','version':current['version'],
                        'platform':'windows-x64','distribution':'portable',
                        'portable_archive':current['portable_asset']['name'],
                        'portable_root':current['portable_asset']['name'][:-4]}
                    if any(manifest.get(key)!=value for key,value in required.items()):
                        raise UpdateError('更新清单与安装包版本不一致。')
            _cancel(cancelled)
            for asset in selected:
                target = destination/asset['name']
                # Exclusive creation also rejects a name created after our
                # existence check. The caller cannot install until we return.
                with (staging/asset['name']).open('rb') as source, target.open('xb') as output:
                    installed.append(target)
                    _copy_download(source,output,cancelled)
            _cancel(cancelled)
        complete = True
        return destination/current['portable_asset']['name']
    except (OSError,ValueError):
        _cancel(cancelled)
        raise UpdateError('无法保存更新文件，请检查临时目录和可用空间。') from None
    finally:
        # Only remove files created by this operation, never pre-existing files.
        if not complete:
            for path in installed:
                try:
                    path.unlink()
                except OSError:
                    pass
