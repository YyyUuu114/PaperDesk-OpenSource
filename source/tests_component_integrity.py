"""Fault injection on disposable release trees, without Qt or external services."""
from __future__ import annotations

import builtins
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import component_integrity
from component_integrity import ComponentIntegrity
from update_core import EXE_PATH, MANIFEST_NAME


QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'component_integrity'
INTERNAL = 'app/PaperDesk/_internal/'
QT_CORE = INTERNAL + 'PySide6/Qt6Core.dll'
PDF_LIBRARY = INTERNAL + 'pymupdf/mupdfcpp64.dll'
FORMULA = INTERNAL + 'assets/formula/unicodemath.js'
FORMULA_QT = INTERNAL + 'PySide6/Qt6Svg.dll'
WINDOWS_OCR = INTERNAL + 'ocr_windows.ps1'
XIAOMI_OCR = INTERNAL + 'ocr_runtime/runner.py'
LAUNCHER = Path(__file__).with_name('launcher.py')


class ComponentIntegrityTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        directory = self.enterContext(TemporaryDirectory(prefix='integrity-', dir=QA))
        self.base = Path(directory)
        self.root = self.base / 'versions' / '1.4.0'
        self.payload = {
            EXE_PATH: b'MZ-synthetic', QT_CORE: b'Qt core binary', PDF_LIBRARY: b'PDF engine binary',
            FORMULA: b'formula converter', FORMULA_QT: b'optional Qt SVG binary',
            WINDOWS_OCR: b'Windows OCR script', XIAOMI_OCR: b'Xiaomi OCR adapter',
            'README.md': b'release notes',
        }
        for name, data in self.payload.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.manifest = {
            'schema_version': 1, 'update_schema': 1, 'product': 'PaperDesk',
            'platform': 'windows-x64', 'distribution': 'portable', 'version': '1.4.0',
            'portable_root': 'PaperDesk-1.4.0-windows-x64-portable',
            'portable_files': [{'path': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                               for name, data in self.payload.items()],
        }
        self.write_manifest()
        self.checker = ComponentIntegrity.from_executable(self.root / EXE_PATH)

    def write_manifest(self):
        (self.root / MANIFEST_NAME).write_text(json.dumps(self.manifest), encoding='utf-8')

    def isolate(self, name):
        path = self.root / name
        return path.rename(path.with_suffix(path.suffix + '.isolated'))

    def test_quarantine_is_visible_to_live_checker_and_restoration_clears_issue(self):
        self.assertTrue(self.checker.check('core').ok)
        quarantined = self.isolate(PDF_LIBRARY)
        for feature in ('core', 'render', 'formula'):
            with self.subTest(feature=feature):
                report = self.checker.check(feature)
                self.assertFalse(report.ok)
                issue, = report.issues
                self.assertEqual((issue.path, issue.kind), (PDF_LIBRARY, 'missing'))
                self.assertIn(feature, issue.features)
                self.assertIn('mupdfcpp64.dll', report.message())
                self.assertIn('回退', report.message())
        quarantined.rename(self.root / PDF_LIBRARY)
        self.assertTrue(self.checker.check('render').ok)

    def test_optional_resources_are_isolated_from_core_and_pdf_preview(self):
        for name in (FORMULA, FORMULA_QT, WINDOWS_OCR, XIAOMI_OCR):
            self.isolate(name)
        self.assertTrue(self.checker.check('core').ok)
        self.assertTrue(self.checker.check('render').ok)
        self.assertEqual({issue.path for issue in self.checker.check('formula').issues}, {FORMULA, FORMULA_QT})
        self.assertEqual(self.checker.check('windows_ocr').issues[0].path, WINDOWS_OCR)
        self.assertEqual(self.checker.check('xiaomi_ocr').issues[0].path, XIAOMI_OCR)
        self.assertEqual(len(self.checker.check('all', full_hash=True).issues), 4)

    def test_size_check_and_full_hash_detect_actual_payload_changes(self):
        verified = self.checker.check(full_hash=True)
        self.assertTrue(verified.ok, verified.message())
        self.assertEqual(verified.checked_files, len(self.payload))
        path = self.root / QT_CORE
        path.write_bytes(self.payload[QT_CORE][:-1])
        issue, = self.checker.check('core').issues
        self.assertEqual((issue.path, issue.kind), (QT_CORE, 'size'))
        path.write_bytes(b'X' * len(self.payload[QT_CORE]))
        with patch('component_integrity.hashlib.sha256', side_effect=AssertionError('Fast check read payload')):
            self.assertTrue(self.checker.check('core').ok)
        issue, = self.checker.check(full_hash=True).issues
        self.assertEqual((issue.path, issue.kind), (QT_CORE, 'hash'))

    def test_caches_only_manifest_metadata_and_detects_manifest_replacement(self):
        path = self.root / MANIFEST_NAME
        with patch.object(component_integrity, '_manifest', wraps=component_integrity._manifest) as parse:
            self.assertTrue(self.checker.check('core').ok)
            self.assertTrue(self.checker.check('formula').ok)
            parse.assert_called_once()
            path.write_bytes(b'{"truncated":')
            issue, = self.checker.check('core').issues
            self.assertEqual((issue.path, issue.kind), (MANIFEST_NAME, 'manifest'))
            self.assertEqual(parse.call_count, 2)
        self.write_manifest()
        self.assertTrue(self.checker.check('core').ok)
        self.isolate(MANIFEST_NAME)
        self.assertEqual(self.checker.check().issues[0].kind, 'missing')

    def test_malformed_and_escaping_manifest_paths_are_rejected(self):
        entry = dict(self.manifest['portable_files'][0])
        for relative in ('../outside.pdf', 'app/PaperDesk/Qt6Core.dll:stream', 'app/PaperDesk/NUL'):
            with self.subTest(relative=relative):
                self.manifest['portable_files'].append(dict(entry, path=relative))
                self.write_manifest()
                report = self.checker.check(full_hash=True)
                self.assertEqual(report.checked_files, 0)
                self.assertEqual(report.issues[0].kind, 'manifest')
                self.manifest['portable_files'].pop()
        (self.root / MANIFEST_NAME).write_bytes(b'{"value":' + b'[' * 3000 + b'0' + b']' * 3000 + b'}')
        self.assertEqual(self.checker.check().issues[0].kind, 'manifest')

    def test_directory_replacing_a_file_is_rejected(self):
        self.isolate(QT_CORE)
        (self.root / QT_CORE).mkdir()
        issue, = self.checker.check('core', full_hash=True).issues
        self.assertEqual((issue.path, issue.kind), (QT_CORE, 'unsafe'))

    def test_reparse_resource_directory_is_rejected_without_following_it(self):
        directory = (self.root / FORMULA).parent
        outside = self.base / 'isolated'
        directory.rename(outside)
        if sys.platform == 'win32':
            result = subprocess.run(['cmd', '/d', '/c', 'mklink', '/J', str(directory), str(outside)],
                                    capture_output=True, timeout=5)
            if result.returncode:
                self.skipTest('Creating a temporary Windows junction is unavailable')
        else:
            directory.symlink_to(outside, target_is_directory=True)
        try:
            issue, = self.checker.check('formula', full_hash=True).issues
            self.assertEqual((issue.path, issue.kind), (FORMULA, 'unsafe'))
            self.assertTrue(self.checker.check('core').ok)
        finally:
            if sys.platform == 'win32':
                directory.rmdir()
            else:
                directory.unlink()

    def test_locator_uses_running_executable_and_recognizes_portable_root(self):
        pointer = self.base / 'current.json'
        pointer.write_text('{"directory":"versions/1.4.9"}', encoding='utf-8')
        self.assertEqual(self.checker.root, self.root)
        self.assertEqual(self.checker.check().version, '1.4.0')
        portable = self.base / 'PaperDesk-1.4.0-windows-x64-portable'
        self.root.rename(portable)
        self.assertTrue(ComponentIntegrity.from_executable(portable / EXE_PATH).check('core').ok)
        renamed = self.base / 'renamed-portable'
        portable.rename(renamed)
        self.assertTrue(ComponentIntegrity.from_executable(renamed / EXE_PATH).check('core').ok)
        (renamed / MANIFEST_NAME).rename(renamed / 'manifest.isolated')
        renamed.rename(portable)
        self.assertEqual(ComponentIntegrity.from_executable(portable / EXE_PATH).check().issues[0].kind, 'missing')
        self.assertIsNone(ComponentIntegrity.from_executable(self.base / 'build' / EXE_PATH))

    def test_cancels_full_hash_between_file_chunks(self):
        payload = b'a' * (3 * 1024 * 1024)
        (self.root / XIAOMI_OCR).write_bytes(payload)
        record = next(record for record in self.manifest['portable_files'] if record['path'] == XIAOMI_OCR)
        record.update(size=len(payload), sha256=hashlib.sha256(payload).hexdigest())
        self.write_manifest()
        polls = 0

        def cancelled():
            nonlocal polls
            polls += 1
            return polls >= 4

        report = self.checker.check('xiaomi_ocr', full_hash=True, cancelled=cancelled)
        self.assertTrue(report.cancelled)
        self.assertFalse(report.ok)
        self.assertEqual(report.checked_files, 0)
        self.assertTrue(self.checker.check('xiaomi_ocr', full_hash=True).ok)

    def test_versioned_gui_launcher_reports_core_problem_before_importing_app(self):
        self.isolate(QT_CORE)
        report = self.base / 'smoke' / 'blocked.log'
        original_import = builtins.__import__
        imported_app = []

        def track_import(name, *args, **kwargs):
            if name == 'app':
                imported_app.append(name)
                raise AssertionError('GUI was imported before the component check')
            return original_import(name, *args, **kwargs)

        with patch.object(sys, 'frozen', True, create=True), \
                patch.object(sys, 'executable', str(self.root / EXE_PATH)), \
                patch.object(sys, 'argv', [str(LAUNCHER), '--smoke-test', str(report)]), \
                patch.object(builtins, '__import__', side_effect=track_import):
            with self.assertRaises(SystemExit) as exited:
                runpy.run_path(str(LAUNCHER), run_name='__main__')
        self.assertEqual(exited.exception.code, 1)
        self.assertFalse(imported_app)
        self.assertIn('Qt6Core.dll', report.read_text(encoding='utf-8'))

    def test_worker_dispatch_does_not_write_to_its_protocol_stream(self):
        for worker in ('formula', 'render'):
            with self.subTest(worker=worker):
                main = Mock(return_value=0)
                fake = SimpleNamespace(main=main)
                with patch.dict(sys.modules, {f'{worker}_worker': fake}), \
                        patch.object(sys, 'argv', [str(LAUNCHER), f'--{worker}-worker']), \
                        patch.object(ComponentIntegrity, 'from_executable', side_effect=AssertionError('Worker preflight')):
                    with self.assertRaises(SystemExit) as exited:
                        runpy.run_path(str(LAUNCHER), run_name='__main__')
                self.assertEqual(exited.exception.code, 0)
                main.assert_called_once_with()
