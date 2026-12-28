"""Read-only checks of the files recorded in a PaperDesk release manifest."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import stat
import sys

from update_core import (
    EXE_PATH, MANIFEST_NAME, MAX_MANIFEST_SIZE, UpdateError,
    _VERSION, _absolute, _assert_plain_path, _is_reparse, _manifest,
)


FEATURE_LABELS = {
    'core': '应用核心',
    'render': 'PDF 预览',
    'formula': '公式编辑',
    'ai': 'AI 阅读',
    'windows_ocr': 'Windows OCR',
    'xiaomi_ocr': 'AI OCR',
    'other': '安装资源',
}
_ISSUE_LABELS = {
    'missing': '文件缺失', 'size': '大小不符', 'hash': 'SHA-256 不符',
    'unreadable': '无法读取', 'unsafe': '文件类型或路径无效',
    'changed': '检查期间文件发生变化', 'manifest': '发布清单无效',
}
_INTERNAL = 'app/paperdesk/_internal/'
_PORTABLE = re.compile(r'PaperDesk-(\d+\.\d+\.\d+)-windows-x64-portable', re.IGNORECASE)
_EXE_PARTS = tuple(EXE_PATH.casefold().split('/'))
_PYTHON_DLL = re.compile(r'python[0-9]+\.dll')
_PYTHON_SHARED = {'base_library.zip', '_ctypes.pyd', '_uuid.pyd', 'ucrtbase.dll',
                  'vcruntime140.dll', 'vcruntime140_1.dll'}
_PYTHON_CORE = {'_socket.pyd', '_ssl.pyd', 'select.pyd', 'unicodedata.pyd'}
_PYTHON_FORMULA = {'_elementtree.pyd', 'pyexpat.pyd'}
_QT_CORE = {
    'qt6core.dll', 'qt6gui.dll', 'qt6widgets.dll', 'qtcore.pyd', 'qtgui.pyd',
    'qtwidgets.pyd', 'pyside6.abi3.dll', 'msvcp140.dll', 'msvcp140_1.dll',
    'msvcp140_2.dll', 'vcruntime140.dll', 'vcruntime140_1.dll',
    'plugins/platforms/qwindows.dll',
}
_QT_FORMULA = {
    'qt6network.dll', 'qt6qml.dll', 'qt6svg.dll', 'qtqml.pyd', 'qtsvg.pyd',
    'pyside6qml.abi3.dll',
}


def _features(relative):
    path = relative.casefold()
    if path == EXE_PATH.casefold():
        return ('core', 'render', 'formula', 'ai')
    if not path.startswith(_INTERNAL):
        return ('other',)
    path = path[len(_INTERNAL):]
    if path == 'ocr_windows.ps1':
        return ('windows_ocr',)
    if path == 'ocr_runtime/runner.py':
        return ('xiaomi_ocr',)
    if path == 'version':
        return ('core',)
    if path.startswith('pymupdf/') and path.endswith(('.dll', '.pyd')):
        return ('core', 'render', 'formula', 'ai')
    if '/' not in path:
        if (path in _PYTHON_SHARED or _PYTHON_DLL.fullmatch(path)
                or (path.startswith(('libffi-', 'api-ms-win-')) and path.endswith('.dll'))):
            return ('core', 'render', 'formula', 'ai')
        if path in _PYTHON_CORE or (path.startswith(('libcrypto-', 'libssl-')) and path.endswith('.dll')):
            return ('core', 'ai')
        if path in _PYTHON_FORMULA:
            return ('formula',)
    if path.startswith('shiboken6/') and path.endswith(('.dll', '.pyd')):
        return ('core', 'formula', 'ai')
    if path.startswith('pyside6/'):
        qt_file = path.removeprefix('pyside6/')
        if qt_file in _QT_CORE:
            return ('core', 'formula', 'ai')
        if qt_file in _QT_FORMULA:
            return ('formula',)
    if (path in ('assets/formula/mathml-to-latex.js', 'assets/formula/unicodemath.js',
                 'latex2mathml/unimathsymbols.txt')
            or path.startswith(('ziamath/fonts/', 'ziafont/fonts/'))):
        return ('formula',)
    return ('other',)


@dataclass(frozen=True)
class IntegrityIssue:
    path: str
    features: tuple[str, ...]
    kind: str
    detail: str = ''


@dataclass(frozen=True)
class IntegrityReport:
    feature: str
    version: str | None
    checked_files: int
    issues: tuple[IntegrityIssue, ...]
    full_hash: bool
    cancelled: bool = False

    @property
    def ok(self):
        return not self.issues and not self.cancelled

    def message(self, limit=6):
        if self.cancelled:
            return '已取消安装文件检查。'
        if self.ok:
            method = '通过 SHA-256 校验' if self.full_hash else '存在且大小符合清单'
            return f'已检查 {self.checked_files} 个发布文件，均{method}。'
        lines = ['PaperDesk 安装文件检查发现问题。']
        for issue in self.issues[:limit]:
            names = '、'.join(FEATURE_LABELS[name] for name in issue.features)
            detail = f' · {issue.detail}' if issue.detail else ''
            lines.append(f'{Path(issue.path).name}（{names} · {_ISSUE_LABELS[issue.kind]}{detail}）')
        if len(self.issues) > limit:
            lines.append(f'另有 {len(self.issues) - limit} 个文件存在问题。')
        lines.append('请使用可信的 PaperDesk 安装包重新安装，或回退到完整的旧版本。')
        return '\n'.join(lines)


@dataclass(frozen=True)
class _Record:
    path: str
    size: int
    sha256: str
    features: tuple[str, ...]


def _status(path, *, directory=False):
    try:
        info = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return None, 'missing'
    except OSError:
        return None, 'unreadable'
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    if _is_reparse(info) or not expected_type(info.st_mode):
        return None, 'unsafe'
    return info, None


def _identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _stamp(info):
    return (*_identity(info), info.st_ctime_ns)


class ComponentIntegrity:
    """Cache manifest metadata, and re-stat checked files on every invocation."""

    def __init__(self, version_root, expected_version=None):
        self.root = _absolute(version_root)
        self.expected_version = expected_version
        self._cached_manifest = None

    @classmethod
    def from_executable(cls, executable=None, expected_version=None):
        """Locate the running version independently of the active-version pointer."""
        if executable is None:
            if not getattr(sys, 'frozen', False):
                return None
            executable = sys.executable
        executable = _absolute(executable)
        if tuple(part.casefold() for part in executable.parts[-len(_EXE_PARTS):]) != _EXE_PARTS:
            return None
        root = executable.parents[len(_EXE_PARTS) - 1]
        if root.parent.name.casefold() == 'versions' and _VERSION.fullmatch(root.name):
            return cls(root, expected_version or root.name)
        portable = _PORTABLE.fullmatch(root.name)
        if portable:
            return cls(root, expected_version or portable[1])
        # Unpacked build trees also use app/PaperDesk. A release manifest
        # distinguishes a renamed portable folder from a development build.
        _, problem = _status(root / MANIFEST_NAME)
        return None if problem == 'missing' else cls(root, expected_version)

    def _records(self, *, use_cache):
        path = self.root / MANIFEST_NAME
        try:
            _assert_plain_path(self.root)
        except UpdateError:
            return None, IntegrityIssue(MANIFEST_NAME, ('core',), 'unsafe')
        except OSError:
            return None, IntegrityIssue(MANIFEST_NAME, ('core',), 'unreadable')
        _, problem = _status(self.root, directory=True)
        if problem:
            return None, IntegrityIssue(MANIFEST_NAME, ('core',), problem)
        info, problem = _status(path)
        if problem:
            return None, IntegrityIssue(MANIFEST_NAME, ('core',), problem)
        stamp = _stamp(info)
        cached = self._cached_manifest
        if use_cache and cached is not None and cached[0] == stamp:
            return cached[1:], None
        try:
            with path.open('rb') as stream:
                if _identity(os.fstat(stream.fileno())) != _identity(info):
                    return None, IntegrityIssue(MANIFEST_NAME, ('core',), 'changed')
                data = stream.read(MAX_MANIFEST_SIZE + 1)
            manifest, files, _ = _manifest(data, self.expected_version)
        except UpdateError as exc:
            return None, IntegrityIssue(MANIFEST_NAME, ('core',), 'manifest', str(exc))
        except RecursionError:
            return None, IntegrityIssue(MANIFEST_NAME, ('core',), 'manifest', 'JSON 嵌套过深。')
        except FileNotFoundError:
            return None, IntegrityIssue(MANIFEST_NAME, ('core',), 'missing')
        except OSError:
            return None, IntegrityIssue(MANIFEST_NAME, ('core',), 'unreadable')
        final, problem = _status(path)
        if problem or _stamp(final) != stamp:
            return None, IntegrityIssue(MANIFEST_NAME, ('core',), problem or 'changed')
        records = tuple(_Record(record['path'], record['size'], record['sha256'], _features(record['path']))
                        for record in files.values())
        result = manifest['version'], records
        self._cached_manifest = (stamp, *result)
        return result, None

    def _file_status(self, relative, directories):
        parts = relative.split('/')
        parent = self.root
        for part in parts[:-1]:
            parent /= part
            if parent not in directories:
                _, directories[parent] = _status(parent, directory=True)
            if directories[parent]:
                return None, directories[parent]
        return _status(parent / parts[-1])

    def _verify(self, record, info, cancelled):
        path = self.root / record.path
        stamp = _stamp(info)
        digest = hashlib.sha256()
        remaining = record.size
        try:
            with path.open('rb') as stream:
                # Windows fstat and lstat report different ctime semantics.
                if _identity(os.fstat(stream.fileno())) != _identity(info):
                    return 'changed'
                while remaining:
                    if cancelled and cancelled():
                        return None
                    block = stream.read(min(1024 * 1024, remaining))
                    if not block:
                        return 'changed'
                    digest.update(block)
                    remaining -= len(block)
                if _identity(os.fstat(stream.fileno())) != _identity(info):
                    return 'changed'
        except FileNotFoundError:
            return 'missing'
        except OSError:
            return 'unreadable'
        final, problem = _status(path)
        if problem or _stamp(final) != stamp:
            return problem or 'changed'
        return None if digest.hexdigest() == record.sha256 else 'hash'

    def check(self, feature='all', *, full_hash=False, cancelled=None):
        """Inspect a feature group, or all records. Run full hashes off the UI thread."""
        if feature != 'all' and feature not in FEATURE_LABELS:
            raise ValueError(f'Unknown component feature: {feature}')
        if cancelled and cancelled():
            return IntegrityReport(feature, self.expected_version, 0, (), full_hash, True)
        manifest, problem = self._records(use_cache=not full_hash)
        if problem:
            return IntegrityReport(feature, self.expected_version, 0, (problem,), full_hash)
        version, records = manifest
        issues, directories = [], {}
        checked = 0
        for record in records:
            if feature != 'all' and feature not in record.features:
                continue
            if cancelled and cancelled():
                return IntegrityReport(feature, version, checked, tuple(issues), full_hash, True)
            info, problem = self._file_status(record.path, directories)
            if not problem and info.st_size != record.size:
                problem = 'size'
            if not problem and full_hash:
                problem = self._verify(record, info, cancelled)
                if cancelled and cancelled():
                    return IntegrityReport(feature, version, checked, tuple(issues), full_hash, True)
            checked += 1
            if problem:
                issues.append(IntegrityIssue(record.path, record.features, problem))
        return IntegrityReport(feature, version, checked, tuple(issues), full_hash)
