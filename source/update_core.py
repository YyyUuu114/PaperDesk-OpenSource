"""Offline, versioned PaperDesk installation transactions (stdlib only).

SHA-256 verifies package integrity, not publisher identity. The caller must
obtain the ZIP through its trusted release channel before invoking this module.
Existing versions and user data are never overlaid by an update.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import uuid
from zipfile import ZipFile, BadZipFile, ZIP_STORED, ZIP_DEFLATED


MAX_FILES = 10_000
MAX_TOTAL_SIZE = 1024 ** 3
MAX_MANIFEST_SIZE = 8 * 1024 ** 2
MAX_COMPRESSION_RATIO = 1000
MAX_DIRECTORY_SIZE = 16 * 1024 ** 2
MANIFEST_NAME = 'release-manifest.json'
EXE_PATH = 'app/PaperDesk/PaperDesk.exe'
BOOTSTRAP_PATH = 'bootstrap/PaperDesk.exe'
MAX_BOOTSTRAP_SIZE = 64 * 1024 ** 2
_VERSION = re.compile(r'(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\Z')
_SHA256 = re.compile(r'[0-9a-fA-F]{64}\Z')
_RESERVED = {'con', 'prn', 'aux', 'nul', 'conin$', 'conout$'} | {
    prefix + suffix for prefix in ('com', 'lpt') for suffix in '123456789¹²³'}


class UpdateError(RuntimeError):
    """An invalid package or an installation transaction that was not applied."""


def _version(value):
    if not isinstance(value, str) or not _VERSION.fullmatch(value):
        raise UpdateError('版本号必须是规范的三段数字，例如 1.0.0。')
    return tuple(int(part) for part in value.split('.'))


def _check_version(version, current=None, *, installer_version=None):
    candidate = _version(version)
    previous = _version(current) if current is not None else None
    if installer_version is not None and candidate != _version(installer_version):
        raise UpdateError(f'安装包版本与此安装器 {installer_version} 不一致，请使用对应版本的基线安装器。')
    if previous is not None and candidate <= previous:
        raise UpdateError('更新版本必须高于当前版本，不能覆盖同版本或降级。')
    if previous is not None and candidate[0] != previous[0] and installer_version is None:
        raise UpdateError('跨主版本更新需要使用对应版本的基线安装器。')


def _path_parts(value, *, directory=False):
    if not isinstance(value, str) or not value or '\\' in value or '\x00' in value:
        raise UpdateError('安装包包含不安全的路径。')
    if directory and value.endswith('/'):
        value = value[:-1]
    parts = value.split('/')
    for part in parts:
        if (not part or part in ('.', '..') or part.endswith((' ', '.'))
                or any(ord(char) < 32 or char in ':<>"|?*' for char in part)
                or part.split('.')[0].casefold() in _RESERVED):
            raise UpdateError('安装包包含不安全的 Windows 文件路径。')
    return tuple(parts)


def _no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise UpdateError('安装清单包含重复字段。')
        result[key] = value
    return result


def _json(data):
    try:
        value = json.loads(data, object_pairs_hook=_no_duplicate_keys)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise UpdateError('安装清单或版本指针不是有效的 JSON。') from exc
    if not isinstance(value, dict):
        raise UpdateError('安装清单或版本指针必须是对象。')
    return value


def _manifest(data, expected_version=None):
    if len(data) > MAX_MANIFEST_SIZE:
        raise UpdateError('安装清单过大。')
    manifest = _json(data)
    if (type(manifest.get('schema_version')) is not int or manifest['schema_version'] != 1
            or type(manifest.get('update_schema')) is not int or manifest['update_schema'] != 1):
        raise UpdateError('不支持此安装包的更新格式，请使用新的基线安装器。')
    if (manifest.get('product') != 'PaperDesk' or manifest.get('platform') != 'windows-x64'
            or manifest.get('distribution') != 'portable'):
        raise UpdateError('此安装包不是 PaperDesk Windows x64 便携版本。')
    version = manifest.get('version')
    _version(version)
    if expected_version is not None and version != expected_version:
        raise UpdateError('版本目录与安装清单不匹配。')
    expected_root = f'PaperDesk-{version}-windows-x64-portable'
    if manifest.get('portable_root') != expected_root:
        raise UpdateError('安装包根目录与清单版本不匹配。')
    entries = manifest.get('portable_files')
    if not isinstance(entries, list) or not entries or len(entries) >= MAX_FILES:
        raise UpdateError('安装清单文件数量不合法。')
    files, spelling, total = {}, {}, 0
    for entry in entries:
        if not isinstance(entry, dict):
            raise UpdateError('安装清单文件记录不合法。')
        path = entry.get('path')
        parts = _path_parts(path)
        key = path.casefold()
        if key in files or key == MANIFEST_NAME.casefold():
            raise UpdateError('安装清单包含重复文件或自引用。')
        _register_spelling(parts, spelling)
        size = entry.get('size')
        checksum = entry.get('sha256')
        if type(size) is not int or size < 0 or not isinstance(checksum, str) or not _SHA256.fullmatch(checksum):
            raise UpdateError('安装清单文件大小或 SHA-256 不合法。')
        total += size
        if total > MAX_TOTAL_SIZE:
            raise UpdateError('安装包展开后超过 1 GiB 限制。')
        files[key] = {'path': path, 'size': size, 'sha256': checksum.lower()}
    _no_file_parents({record['path']: False for record in files.values()})
    if EXE_PATH.casefold() not in files or files[EXE_PATH.casefold()]['path'] != EXE_PATH:
        raise UpdateError('安装包缺少 PaperDesk 主程序。')
    return manifest, files, total


def _register_spelling(parts, spelling):
    for length in range(1, len(parts) + 1):
        value = '/'.join(parts[:length])
        key = value.casefold()
        if key in spelling and spelling[key] != value:
            raise UpdateError('安装包包含大小写冲突的文件或目录。')
        spelling[key] = value


def _no_file_parents(members):
    for path in members:
        parts = path.split('/')
        for count in range(1, len(parts)):
            if members.get('/'.join(parts[:count])) is False:
                raise UpdateError('安装包中的同一路径同时被用作文件和目录。')


def _absolute(path):
    return Path(os.path.abspath(os.fspath(path)))


def _is_reparse(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def _assert_plain_path(path):
    """Do not resolve away symlinks/junctions before checking every component."""
    path = _absolute(path)
    components = [path, *path.parents]
    for component in reversed(components):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        if _is_reparse(info):
            raise UpdateError('安装路径不能包含符号链接、联接点或其他重解析点。')
        if component != path and not stat.S_ISDIR(info.st_mode):
            raise UpdateError('安装路径的父级不是目录。')
    return path


def _regular_file(path):
    path = _assert_plain_path(path)
    try:
        valid = stat.S_ISREG(path.lstat().st_mode)
    except FileNotFoundError:
        valid = False
    if not valid:
        raise UpdateError('安装文件不存在或不是普通文件。')
    return path


def _read_bounded(path, limit):
    with _regular_file(path).open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise UpdateError('安装元数据过大。')
    return data


def _zip_preflight(path):
    # Bound the central directory BEFORE ZipFile allocates its member objects.
    # Releases below 1 GiB / 10,000 entries do not require ZIP64 or multi-volume
    # extensions. Limiting metadata also covers huge names/comments on entries.
    size = path.stat().st_size
    if size > MAX_TOTAL_SIZE or size < 22:
        raise UpdateError('ZIP 文件大小超过限制或不完整。')
    with path.open('rb') as stream:
        stream.seek(max(0, size - 65557))
        tail = stream.read(65557)
    offset = tail.rfind(b'PK\x05\x06')
    if offset < 0 or offset + 22 > len(tail):
        raise UpdateError('ZIP 缺少有效的目录结束记录。')
    _, disk, directory_disk, local_count, count, directory_size, directory_offset, comment_size = struct.unpack_from('<4s4H2LH', tail, offset)
    if (disk or directory_disk or local_count != count or not 0 < count <= MAX_FILES
            or directory_size > MAX_DIRECTORY_SIZE or offset + 22 + comment_size != len(tail)
            or directory_offset + directory_size != size - len(tail) + offset):
        raise UpdateError('ZIP 目录数量、大小或格式超过安全限制。')


def _legacy_windows_paths():
    if os.name != 'nt':
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r'SYSTEM\CurrentControlSet\Control\FileSystem') as key:
            value, kind = winreg.QueryValueEx(key, 'LongPathsEnabled')
        return not (kind == winreg.REG_DWORD and value == 1)
    except (ImportError, OSError):
        return True


def _check_install_path_lengths(destination, entries, *, legacy=None):
    if destination is None or not (_legacy_windows_paths() if legacy is None else legacy):
        return
    for entry in (*entries, {'path': MANIFEST_NAME}):
        target = destination.joinpath(*_path_parts(entry['path']))
        # Windows counts UTF-16 code units, including surrogate pairs.
        if (len(str(target).encode('utf-16-le',errors='surrogatepass')) // 2 >= 260
                or len(str(target.parent).encode('utf-16-le',errors='surrogatepass')) // 2 >= 248):
            raise UpdateError('安装目录路径过长，请选择较短的目录，例如 D:\\Applications\\PaperDesk。原安装未改动。')


def _package(zip_path, *, destination=None, current_version=None, installer_version=None, legacy_paths=None):
    archive_path = _regular_file(zip_path)
    try:
        _zip_preflight(archive_path)
        with ZipFile(archive_path) as archive:
            members = archive.infolist()
            if not members or len(members) > MAX_FILES:
                raise UpdateError('ZIP 文件数量超过限制。')
            records, spelling, kinds, total = {}, {}, {}, 0
            roots = set()
            for member in members:
                original = member.orig_filename
                parts = _path_parts(original, directory=member.is_dir())
                path = '/'.join(parts)
                key = path.casefold()
                if key in records:
                    raise UpdateError('ZIP 包含重复文件或大小写冲突。')
                _register_spelling(parts, spelling)
                mode = stat.S_IFMT(member.external_attr >> 16)
                expected_mode = stat.S_IFDIR if member.is_dir() else stat.S_IFREG
                if (mode not in (0, expected_mode) or member.external_attr & 0x400
                        or member.flag_bits & 1 or member.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
                    raise UpdateError('ZIP 包含链接、特殊文件、加密或不支持的压缩格式。')
                if member.file_size < 0 or (member.is_dir() and member.file_size):
                    raise UpdateError('ZIP 文件大小不合法。')
                total += member.file_size
                if total > MAX_TOTAL_SIZE or (member.file_size > 1024 ** 2
                        and member.file_size > max(1, member.compress_size) * MAX_COMPRESSION_RATIO):
                    raise UpdateError('ZIP 展开大小或压缩率超过安全限制。')
                records[key] = member
                kinds[path] = member.is_dir()
                roots.add(parts[0])
            _no_file_parents(kinds)
            if len(roots) != 1:
                raise UpdateError('ZIP 必须只包含一个带版本号的根目录。')
            root = next(iter(roots))
            manifest_entry = records.get(f'{root}/{MANIFEST_NAME}'.casefold())
            if manifest_entry is None or manifest_entry.is_dir() or manifest_entry.file_size > MAX_MANIFEST_SIZE:
                raise UpdateError('ZIP 缺少有效的发布清单。')
            manifest_data = archive.read(manifest_entry)
            manifest, expected, payload_size = _manifest(manifest_data)
            if root != manifest['portable_root'] or manifest_entry.filename != f'{root}/{MANIFEST_NAME}':
                raise UpdateError('ZIP 根目录与发布清单不匹配。')
            _check_version(manifest['version'], current_version, installer_version=installer_version)
            payload = {}
            for member in members:
                if member.is_dir() or member is manifest_entry:
                    continue
                relative = member.filename[len(root) + 1:]
                key = relative.casefold()
                if key not in expected or expected[key]['path'] != relative or member.file_size != expected[key]['size']:
                    raise UpdateError('ZIP 文件集合或大小与发布清单不一致。')
                payload[key] = member
            if set(payload) != set(expected):
                raise UpdateError('ZIP 缺少发布清单中的文件。')
            _check_install_path_lengths(destination, expected.values(),legacy=legacy_paths)
            for key, member in payload.items():
                record = expected[key]
                output = None
                try:
                    if destination is not None:
                        target = destination.joinpath(*_path_parts(record['path']))
                        _assert_plain_path(target)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        _assert_plain_path(target)
                        output = target.open('xb')
                    digest, actual_size = hashlib.sha256(), 0
                    with archive.open(member) as stream:
                        for block in iter(lambda: stream.read(1024 * 1024), b''):
                            actual_size += len(block)
                            if actual_size > record['size']:
                                raise UpdateError('ZIP 实际解压大小超过发布清单。')
                            digest.update(block)
                            if output is not None:
                                output.write(block)
                    if actual_size != record['size'] or digest.hexdigest() != record['sha256']:
                        raise UpdateError('安装文件的 SHA-256 校验失败。')
                    if output is not None:
                        output.flush()
                        os.fsync(output.fileno())
                finally:
                    if output is not None:
                        output.close()
            if destination is not None:
                target = _assert_plain_path(destination / MANIFEST_NAME)
                with target.open('xb') as stream:
                    stream.write(manifest_data)
                    stream.flush()
                    os.fsync(stream.fileno())
            info = {'version': manifest['version'], 'platform': manifest['platform'],
                    'update_schema': 1, 'portable_root': root, 'file_count': len(expected),
                    'total_size': payload_size, 'source_commit': manifest.get('source_commit')}
            return info, expected.get(BOOTSTRAP_PATH.casefold())
    except UpdateError:
        raise
    except (BadZipFile, OSError, RuntimeError, ValueError, EOFError) as exc:
        raise UpdateError('无法读取或校验更新 ZIP；原安装未被替换。') from exc


def inspect_package(zip_path, current_version=None, *, installer_version=None):
    """Hash a portable ZIP without writing, optionally applying update policy."""
    info, _ = _package(zip_path, current_version=current_version, installer_version=installer_version)
    return info


def _installed(root, version, *, verify=False):
    _version(version)
    directory = _assert_plain_path(root / 'versions' / version)
    manifest, files, _ = _manifest(_read_bounded(directory / MANIFEST_NAME, MAX_MANIFEST_SIZE), version)
    executable = _regular_file(directory / EXE_PATH)
    if verify:
        actual = set()
        for parent, dirs, names in os.walk(directory, followlinks=False):
            for name in dirs + names:
                _assert_plain_path(Path(parent) / name)
            for name in names:
                relative = (Path(parent) / name).relative_to(directory).as_posix()
                if relative != MANIFEST_NAME:
                    actual.add(relative)
        if actual != {record['path'] for record in files.values()}:
            raise UpdateError('回滚版本的文件集合与发布清单不一致。')
        for record in files.values():
            path = _regular_file(directory / record['path'])
            if path.stat().st_size != record['size']:
                raise UpdateError('回滚版本文件大小校验失败。')
            digest = hashlib.sha256()
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
            if digest.hexdigest() != record['sha256']:
                raise UpdateError('回滚版本文件 SHA-256 校验失败。')
    return executable


def _selected_install(install_root):
    """Validate the pointer independently of the selected payload's health."""
    root = _assert_plain_path(install_root)
    pointer = _assert_plain_path(root / 'current.json')
    if not pointer.exists():
        return None
    data = _json(_read_bounded(pointer, 16 * 1024))
    if type(data.get('schema')) is not int or data['schema'] != 1:
        raise UpdateError('不支持此安装目录的版本指针格式。')
    version = data.get('version')
    _version(version)
    if data.get('directory') != f'versions/{version}':
        raise UpdateError('版本指针不能指向版本目录之外。')
    previous = data.get('previous')
    if previous is not None:
        _version(previous)
        if previous == version:
            raise UpdateError('当前版本与回滚版本不能相同。')
    executable = root / 'versions' / version / EXE_PATH
    return {'schema': 1, 'version': version, 'directory': f'versions/{version}',
            'previous': previous, 'install_root': str(root), 'executable': str(executable)}


def current_install(install_root):
    """Return the selected version with a valid manifest and executable."""
    current = _selected_install(install_root)
    if current is not None:
        _installed(Path(current['install_root']), current['version'])
    return current


@contextmanager
def _installation_lock(root):
    lock = _assert_plain_path(root / '.update.lock')
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise UpdateError('已有安装或更新正在进行；若之前异常退出，请确认无更新进程后移除 .update.lock。') from exc
    except PermissionError as exc:
        raise UpdateError('无法锁定安装目录，请检查安装目录的写入权限。') from exc
    try:
        with os.fdopen(descriptor, 'w', encoding='ascii') as stream:
            stream.write(str(os.getpid()))
        yield
    finally:
        _assert_plain_path(lock)
        lock.unlink()


def _write_pointer(root, version, previous):
    temporary = root / f'.current-{uuid.uuid4().hex}.tmp'
    pointer = {'schema': 1, 'version': version, 'directory': f'versions/{version}', 'previous': previous}
    try:
        _assert_plain_path(root / 'current.json')
        with temporary.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(pointer, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        _assert_plain_path(root / 'current.json')
        os.replace(temporary, root / 'current.json')
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


@contextmanager
def _stage_launcher(root, source):
    temporary = root / f'.PaperDesk-bootstrap-{uuid.uuid4().hex}.tmp'
    source = _regular_file(source)
    outgoing = temporary.open('xb')
    try:
        with outgoing:
            digest, size = hashlib.sha256(), 0
            with source.open('rb') as incoming:
                for block in iter(lambda: incoming.read(1024 * 1024), b''):
                    size += len(block)
                    if size > MAX_BOOTSTRAP_SIZE:
                        raise UpdateError('固定启动器文件大小超出限制。')
                    digest.update(block)
                    outgoing.write(block)
            outgoing.flush()
            os.fsync(outgoing.fileno())
        yield temporary, (size, digest.hexdigest())
    finally:
        temporary.unlink(missing_ok=True)


def _publish_new_file(source, target):
    if os.name == 'nt':
        # Windows rename fails atomically if the destination already exists.
        source.rename(target)
    else:
        os.link(source, target)


def _migrate_launcher(root, version_dir, record, current_version, *, required):
    launcher = _assert_plain_path(root / 'PaperDesk.exe')
    if record is None:
        if required:
            raise UpdateError('安装包缺少稳定启动器，未切换安装版本。')
        return None
    has_launcher = launcher.exists()
    if not has_launcher and not required:
        return None
    if record['path'] != BOOTSTRAP_PATH or not 2 <= record['size'] <= MAX_BOOTSTRAP_SIZE:
        raise UpdateError('安装包的稳定启动器记录无效，未切换安装版本。')

    try:
        with _stage_launcher(root, version_dir / BOOTSTRAP_PATH) as (candidate, checksum):
            if checksum != (record['size'], record['sha256']):
                raise UpdateError('稳定启动器 SHA-256 校验失败，未切换安装版本。')
            if not has_launcher:
                _publish_new_file(candidate, launcher)
                return None
            with _stage_launcher(root, launcher) as (old, old_checksum):
                if old_checksum == checksum:
                    return None
                backup = root / f'PaperDesk-launcher-{current_version}-{uuid.uuid4().hex}.exe.bak'
                _publish_new_file(old, backup)
                os.replace(candidate, launcher)
                return backup, old_checksum
    except OSError as exc:
        raise UpdateError('未能替换固定启动器，当前版本保持不变。请关闭 PaperDesk 后重试，并检查安装目录的写入权限。') from exc


def _activate_update(root, version, previous, saved_launcher):
    try:
        _write_pointer(root, version, previous)
    except (UpdateError, OSError):
        if saved_launcher is not None:
            backup, expected_checksum = saved_launcher
            try:
                with _stage_launcher(root, backup) as (old, checksum):
                    if checksum != expected_checksum:
                        raise UpdateError('原启动器备份校验失败。')
                    os.replace(old, _assert_plain_path(root / 'PaperDesk.exe'))
            except (UpdateError, OSError) as exc:
                raise UpdateError(f'版本指针未切换，保留新固定入口。原启动器备份：{backup.name}') from exc
        raise


def _remove_owned_tree(path):
    """Only called for this transaction's newly created directory, never old versions."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if _is_reparse(info):
        # A Windows directory junction must be removed itself, not traversed.
        (path.rmdir if stat.S_ISDIR(info.st_mode) else path.unlink)()
        return
    if stat.S_ISDIR(info.st_mode):
        for child in path.iterdir():
            _remove_owned_tree(child)
        path.rmdir()
    else:
        path.unlink()


def install_update(zip_path, install_root, *, upgrade_existing=False, installer_version=None, running_version=None):
    """Verify and install into a new version directory, then atomically activate it.

    A fresh root must be empty. Existing version folders are never overwritten.
    An existing root launcher is updated before the pointer, under the same lock.
    Setup uses its bundled release version. An existing root requires an
    explicit upgrade, a higher bundled version, and a bootstrap in the ZIP.
    """
    if upgrade_existing and installer_version is None:
        raise UpdateError('升级已有安装需要使用对应版本的基线安装器。')
    running_major = _version(running_version)[0] if running_version is not None else None
    root = _assert_plain_path(install_root)
    if root == Path(root.anchor):
        raise UpdateError('不能将磁盘根目录作为安装目录。')
    if root.exists() and not root.is_dir():
        raise UpdateError('安装路径已被普通文件占用。')
    if upgrade_existing and not root.is_dir():
        raise UpdateError('所选目录中没有可升级的 PaperDesk 安装。')
    legacy_paths = _legacy_windows_paths()
    _check_install_path_lengths(root,[{'path':'.staging-'+'0'*32+'/'+MANIFEST_NAME}],legacy=legacy_paths)
    root.mkdir(parents=True, exist_ok=True)
    _assert_plain_path(root)
    with _installation_lock(root):
        current = current_install(root)
        if upgrade_existing and current is None:
            raise UpdateError('所选目录中没有可升级的 PaperDesk 安装。')
        if installer_version is not None and not upgrade_existing and current is not None:
            raise UpdateError('所选目录已有 PaperDesk 安装，请选择升级已有安装。')
        if running_major is not None and (current is None or _version(current['version'])[0] != running_major):
            raise UpdateError('已安装版本发生变化，请重启 PaperDesk 后更新。')
        if current is None and any(path.name != '.update.lock' for path in root.iterdir()):
            raise UpdateError('首次安装需要空目录，不能覆盖已有文件或用户数据。')
        stage = root / f'.staging-{uuid.uuid4().hex}'
        stage.mkdir()
        owned = stage
        activated = False
        writing_pointer = False
        try:
            previous = current['version'] if current else None
            info, bootstrap = _package(zip_path, destination=stage,
                                       current_version=previous, installer_version=installer_version,
                                       legacy_paths=legacy_paths)
            versions = _assert_plain_path(root / 'versions')
            versions.mkdir(exist_ok=True)
            destination = _assert_plain_path(versions / info['version'])
            if destination.exists():
                raise UpdateError('目标版本目录已存在，不能覆盖已有安装。')
            _assert_plain_path(stage)
            stage.rename(destination)
            owned = destination
            saved_launcher = None
            if current:
                saved_launcher = _migrate_launcher(root, destination, bootstrap, previous, required=upgrade_existing)
            writing_pointer = True
            _activate_update(root, info['version'], previous, saved_launcher)
            activated = True
            result = {**info, **current_install(root)}
            if saved_launcher is not None:
                result['launcher_backup'] = str(saved_launcher[0])
            return result
        except UpdateError:
            raise
        except OSError as exc:
            raise UpdateError('更新未能完成，原版本指针保持不变。') from exc
        finally:
            if not activated and writing_pointer:
                # An interrupt can arrive immediately after the atomic switch.
                # Keep the candidate if activation cannot be ruled out.
                try:
                    selected = _selected_install(root)
                    activated = selected is not None and selected['version'] == info['version']
                except (UpdateError, OSError):
                    activated = True
            if not activated:
                _assert_plain_path(owned.parent)
                _remove_owned_tree(owned)
                versions = root / 'versions'
                if current is None and versions.exists() and not any(versions.iterdir()):
                    _assert_plain_path(versions)
                    versions.rmdir()


def rollback(install_root):
    """Verify the previous immutable version and atomically swap the pointer."""
    root = _assert_plain_path(install_root)
    if not root.is_dir():
        raise UpdateError('安装目录不存在。')
    with _installation_lock(root):
        current = current_install(root)
        if not current or current['previous'] is None:
            raise UpdateError('没有可回滚的上一版本。')
        _installed(root, current['previous'], verify=True)
        try:
            _write_pointer(root, current['previous'], current['version'])
        except OSError as exc:
            raise UpdateError('回滚未能完成，当前版本指针保持不变。') from exc
        return current_install(root)


def find_install_root(executable=None):
    """Find only an installation that owns this executable; ignore unrelated hints."""
    try:
        executable = _regular_file(executable or sys.executable)
    except (UpdateError, OSError):
        return None
    candidates = []
    if os.environ.get('PAPERDESK_INSTALL_ROOT'):
        candidates.append(_absolute(os.environ['PAPERDESK_INSTALL_ROOT']))
    candidates.extend(executable.parents)
    for root in candidates:
        try:
            relative = executable.relative_to(root).as_posix()
            parts = relative.split('/')
            belongs = relative == 'PaperDesk.exe' or (len(parts) == 5 and parts[0] == 'versions'
                       and _VERSION.fullmatch(parts[1]) and '/'.join(parts[2:]) == EXE_PATH)
            if belongs and current_install(root) is not None:
                if relative != 'PaperDesk.exe':
                    _installed(root, parts[1])
                return root
        except (UpdateError, OSError, ValueError):
            continue
    return None
