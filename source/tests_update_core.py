"""Offline installer integrity, path isolation, and atomic activation tests."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import warnings
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import update_core as core


class UpdateCoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='paperdesk-update-test-')
        self.base = Path(self.temporary.name)
        self.root = self.base / 'install'
        self.counter = 0

    def tearDown(self):
        self.temporary.cleanup()

    def package(self, version='1.0.0', *, change=None, payload_change=None, extras=(), root=None):
        self.counter += 1
        path = self.base / f'package-{self.counter}.zip'
        package_root = root or f'PaperDesk-{version}-windows-x64-portable'
        files = {core.EXE_PATH: b'MZ-test-executable-' + version.encode(),
                 'VERSION': version.encode(), 'README.md': b'Original release documentation',
                 'app/PaperDesk/_internal/library.bin': b'library-fixture'}
        manifest = {'schema_version': 1, 'update_schema': 1, 'product': 'PaperDesk',
                    'version': version, 'platform': 'windows-x64', 'distribution': 'portable',
                    'portable_root': f'PaperDesk-{version}-windows-x64-portable',
                    'portable_files': [{'path': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                                       for name, data in files.items()]}
        if change:
            change(manifest)
        if payload_change:
            payload_change(files)
        with warnings.catch_warnings(), ZipFile(path, 'w', ZIP_DEFLATED) as archive:
            warnings.simplefilter('ignore', UserWarning)
            for name, data in files.items():
                archive.writestr(f'{package_root}/{name}', data)
            archive.writestr(f'{package_root}/{core.MANIFEST_NAME}', json.dumps(manifest).encode())
            for name, data in extras:
                archive.writestr(name, data)
        return path

    def install(self, version='1.0.0'):
        return core.install_update(self.package(version), self.root)

    def pointer(self):
        return (self.root / 'current.json').read_bytes()

    def assert_no_work_files(self):
        self.assertFalse(list(self.root.glob('.staging-*')))
        self.assertFalse(list(self.root.glob('.current-*')))
        self.assertFalse((self.root / '.update.lock').exists())

    def test_valid_initial_install_and_update_preserve_old_app_and_root_launcher(self):
        package = self.package()
        info = core.inspect_package(package)
        self.assertEqual(info['version'], '1.0.0')
        self.assertEqual(info['file_count'], 4)
        self.assertFalse(self.root.exists())
        first = core.install_update(package, self.root)
        old_exe = Path(first['executable'])
        old_bytes = old_exe.read_bytes()
        (self.root / 'PaperDesk.exe').write_bytes(b'stable-launcher')
        before = self.pointer()
        original_replace = os.replace

        def observe_switch(source, target):
            self.assertEqual(self.pointer(), before)
            new_version = self.root / 'versions/1.0.1'
            self.assertTrue((new_version / core.EXE_PATH).is_file())
            self.assertEqual((new_version / 'VERSION').read_text(), '1.0.1')
            self.assertEqual(old_exe.read_bytes(), old_bytes)
            return original_replace(source, target)

        with patch.object(core.os, 'replace', side_effect=observe_switch):
            second = core.install_update(self.package('1.0.1'), self.root)
        self.assertEqual(second['previous'], '1.0.0')
        self.assertEqual(second['directory'], 'versions/1.0.1')
        self.assertEqual(core.current_install(self.root)['version'], '1.0.1')
        self.assertEqual(old_exe.read_bytes(), old_bytes)
        self.assertEqual((self.root / 'PaperDesk.exe').read_bytes(), b'stable-launcher')
        self.assert_no_work_files()

    def test_pointer_write_failure_keeps_old_install_and_allows_clean_retry(self):
        self.install()
        before = self.pointer()
        candidate = self.package('1.1.0')
        with patch.object(core.os, 'replace', side_effect=OSError('simulated locked current.json')):
            with self.assertRaises(core.UpdateError):
                core.install_update(candidate, self.root)
        self.assertEqual(self.pointer(), before)
        self.assertFalse((self.root / 'versions/1.1.0').exists())
        self.assert_no_work_files()
        self.assertEqual(core.install_update(candidate, self.root)['version'], '1.1.0')

    def test_partial_extraction_hash_failure_never_activates_or_leaves_staging(self):
        self.install()
        before = self.pointer()
        candidate = self.package('1.0.1', payload_change=lambda files: files.update({'README.md': b'X' * 30}))
        with self.assertRaises(core.UpdateError):
            core.install_update(candidate, self.root)
        self.assertEqual(self.pointer(), before)
        self.assertFalse((self.root / 'versions/1.0.1').exists())
        self.assert_no_work_files()

    def test_long_member_is_rejected_before_extraction_and_preserves_install(self):
        self.install()
        before = self.pointer()
        old_exe = (self.root/'versions/1.0.0'/core.EXE_PATH).read_bytes()
        name = 'licenses/' + '/'.join(['long-folder'] * 25) + '/COPYING.txt'
        data = b'original license'
        candidate = self.package('1.0.1',
            change=lambda m:m['portable_files'].append({'path':name,'size':len(data),
                                                       'sha256':hashlib.sha256(data).hexdigest()}),
            payload_change=lambda files:files.update({name:data}))
        original_open = core.ZipFile.open
        with patch.object(core,'_legacy_windows_paths',return_value=True), \
             patch.object(core.ZipFile,'open',autospec=True,wraps=core.ZipFile.open) as opened:
            # Manifest reading uses ZipFile.open, but no payload may be opened.
            opened.side_effect = lambda archive,member,*a,**kw: original_open(archive,member,*a,**kw)
            with self.assertRaisesRegex(core.UpdateError,'安装目录路径过长'):
                core.install_update(candidate,self.root)
            self.assertTrue(all(str(getattr(call.args[1],'filename',call.args[1])).endswith(core.MANIFEST_NAME)
                                for call in opened.call_args_list))
        self.assertEqual(self.pointer(),before)
        self.assertEqual((self.root/'versions/1.0.0'/core.EXE_PATH).read_bytes(),old_exe)
        self.assertFalse((self.root/'versions/1.0.1').exists())
        self.assert_no_work_files()

    def test_windows_path_limits_count_utf16_and_protect_fresh_roots(self):
        base = PureWindowsPath('D:/r')
        core._check_install_path_lengths(base,[{'path':'a'*254}],legacy=True)
        for name in ('a'*255, 'a'*253+'\U0001f600'):
            with self.subTest(name_length=len(name)):
                with self.assertRaisesRegex(core.UpdateError,'路径过长'):
                    core._check_install_path_lengths(base,[{'path':name}],legacy=True)
        core._check_install_path_lengths(base,[{'path':'a'*242+'/x'}],legacy=True)
        with self.assertRaisesRegex(core.UpdateError,'路径过长'):
            core._check_install_path_lengths(base,[{'path':'a'*243+'/x'}],legacy=True)
        core._check_install_path_lengths(base,[{'path':'a'*255}],legacy=False)
        deep = self.base / ('folder-'+'x'*170)
        with patch.object(core,'_legacy_windows_paths',return_value=True):
            with self.assertRaisesRegex(core.UpdateError,'路径过长'):
                core.install_update(self.package(),deep)
        self.assertFalse(deep.exists())

    def test_rollback_fully_verifies_target_and_can_restore_previous_pointer(self):
        self.install()
        self.install('1.0.1')
        self.assertEqual(core.rollback(self.root)['version'], '1.0.0')
        self.assertEqual(core.rollback(self.root)['version'], '1.0.1')
        before = self.pointer()
        older = self.root / 'versions/1.0.0/README.md'
        older.write_bytes(b'changed file')
        with self.assertRaises(core.UpdateError):
            core.rollback(self.root)
        self.assertEqual(self.pointer(), before)
        self.assert_no_work_files()

    def test_fresh_nonempty_root_and_existing_version_are_never_overlaid(self):
        self.root.mkdir()
        user_file = self.root / 'my-notes.pdf'
        user_file.write_bytes(b'user data')
        with self.assertRaises(core.UpdateError):
            self.install()
        self.assertEqual(user_file.read_bytes(), b'user data')
        self.assertFalse((self.root / 'current.json').exists())
        user_file.unlink()
        self.install()
        occupied = self.root / 'versions/1.0.1'
        occupied.mkdir()
        sentinel = occupied / 'my-notes.pdf'
        sentinel.write_bytes(b'do not overwrite')
        before = self.pointer()
        with self.assertRaises(core.UpdateError):
            self.install('1.0.1')
        self.assertEqual(sentinel.read_bytes(), b'do not overwrite')
        self.assertEqual(self.pointer(), before)
        self.assert_no_work_files()

    def test_version_order_major_and_update_schema_guards(self):
        self.install()
        before = self.pointer()
        for version in ('1.0.0', '0.9.9', '2.0.0', '01.0.1', '1.2', '1.0.1-beta'):
            with self.subTest(version=version), self.assertRaises(core.UpdateError):
                self.install(version)
            self.assertEqual(self.pointer(), before)
        for update_schema in (None, 2, True, '1'):
            package = self.package('1.0.1', change=lambda manifest: manifest.update(update_schema=update_schema))
            with self.subTest(update_schema=update_schema), self.assertRaises(core.UpdateError):
                core.inspect_package(package, '1.0.0')

    def test_major_upgrade_preview_and_explicit_installer_version(self):
        self.install('1.11.1')
        before = self.pointer()
        package = self.package('2.0.0')
        self.assertEqual(core.inspect_package(package)['version'], '2.0.0')
        with self.assertRaisesRegex(core.UpdateError, '跨主版本'):
            core.inspect_package(package, '1.11.1')
        self.assertEqual(core.inspect_package(package, '1.11.1', installer_version='2.0.0')['version'], '2.0.0')
        with self.assertRaisesRegex(core.UpdateError, '需要使用对应版本'):
            core.install_update(package, self.root, upgrade_existing=True)
        with self.assertRaisesRegex(core.UpdateError, '选择升级已有安装'):
            core.install_update(package, self.root, installer_version='2.0.0')
        with self.assertRaisesRegex(core.UpdateError, '稳定启动器'):
            core.install_update(package, self.root, upgrade_existing=True, installer_version='2.0.0')
        corrupt = self.package('2.0.0', payload_change=lambda files: files.update(README=b'invalid file'))
        with self.assertRaisesRegex(core.UpdateError, '发布清单'):
            core.install_update(corrupt, self.root, upgrade_existing=True, installer_version='2.0.0')
        self.assertEqual(self.pointer(), before)
        self.assertFalse((self.root / 'versions' / '2.0.0').exists())
        self.assert_no_work_files()

    def test_same_major_v2_update_rejects_other_major_or_stale_running_app(self):
        self.install('2.0.0')
        before = self.pointer()
        package = self.package('2.0.1')
        with self.assertRaisesRegex(core.UpdateError, '重启'):
            core.install_update(package, self.root, running_version='1.11.1')
        with self.assertRaisesRegex(core.UpdateError, '跨主版本'):
            core.install_update(self.package('3.0.0'), self.root, running_version='2.0.0')
        self.assertEqual(self.pointer(), before)
        self.assertEqual(core.inspect_package(package, '2.0.0')['version'], '2.0.1')
        with self.assertRaisesRegex(core.UpdateError, 'SHA-256'):
            bad = self.package('2.0.1', payload_change=lambda files: files.update(VERSION=b'2.2.2'))
            core.install_update(bad, self.root, running_version='2.0.0')
        self.assertEqual(core.install_update(package, self.root, running_version='2.0.0')['previous'], '2.0.0')
        self.assertEqual(core.rollback(self.root)['version'], '2.0.0')
        self.assert_no_work_files()

    def test_manifest_platform_root_size_hash_and_complete_file_set_are_required(self):
        mutations = [lambda manifest: manifest.update(platform='linux-x64'),
                     lambda manifest: manifest.update(product='OtherProduct'),
                     lambda manifest: manifest.update(distribution='source'),
                     lambda manifest: manifest['portable_files'][0].update(size=True),
                     lambda manifest: manifest['portable_files'][0].update(sha256='0' * 64),
                     lambda manifest: manifest['portable_files'].pop(),
                     lambda manifest: manifest['portable_files'].append(dict(manifest['portable_files'][0])),
                     lambda manifest: manifest.update(portable_root='PaperDesk-1.0.1-windows-x64-portable')]
        for change in mutations:
            with self.subTest(change=change), self.assertRaises(core.UpdateError):
                core.inspect_package(self.package(change=change))
        with self.assertRaises(core.UpdateError):
            core.inspect_package(self.package(root='Wrong-root'))
        with self.assertRaises(core.UpdateError):
            core.inspect_package(self.package(payload_change=lambda files: files.pop('README.md')))
        with self.assertRaises(core.UpdateError):
            core.inspect_package(self.package(payload_change=lambda files: files.update({'extra.bin': b'not listed'})))

    def test_zip_slip_windows_devices_and_alternate_streams_are_rejected(self):
        for name in ('../escaped.txt', '/absolute.txt', 'C:/absolute.txt', '\\\\server\\file',
                     'PaperDesk-1.0.0-windows-x64-portable/../escaped',
                     'PaperDesk-1.0.0-windows-x64-portable/a\\b',
                     'PaperDesk-1.0.0-windows-x64-portable/a:stream',
                     'PaperDesk-1.0.0-windows-x64-portable/NUL.txt',
                     'PaperDesk-1.0.0-windows-x64-portable/a.',
                     'PaperDesk-1.0.0-windows-x64-portable/a /file',
                     'PaperDesk-1.0.0-windows-x64-portable/a\x00hidden'):
            with self.subTest(name=name), self.assertRaises(core.UpdateError):
                core.inspect_package(self.package(extras=[(name, b'invalid')]))
        self.assertFalse((self.base / 'escaped.txt').exists())

    def test_zip_duplicate_casefold_directory_aliases_symlink_and_special_files_rejected(self):
        root = 'PaperDesk-1.0.0-windows-x64-portable'
        cases = [[(f'{root}/README.md', b'duplicate')], [(f'{root}/readme.md', b'case duplicate')],
                 [(f'{root}/App/other.bin', b'conflicting directory case')],
                 [(f'{root}/README.md/child', b'file parent')]]
        for mode in (stat.S_IFLNK, stat.S_IFIFO):
            member = ZipInfo(f'{root}/link')
            member.create_system = 3
            member.external_attr = (mode | 0o777) << 16
            cases.append([(member, b'../outside')])
        for extras in cases:
            with self.subTest(extras=extras), self.assertRaises(core.UpdateError):
                core.inspect_package(self.package(extras=extras))

    def test_zip_expansion_entry_count_and_manifest_limits(self):
        package = self.package()
        for option, value in [('MAX_FILES', 3), ('MAX_TOTAL_SIZE', 100), ('MAX_MANIFEST_SIZE', 32)]:
            with self.subTest(option=option), patch.object(core, option, value), self.assertRaises(core.UpdateError):
                core.inspect_package(package)
        bomb = self.package(extras=[('PaperDesk-1.0.0-windows-x64-portable/bomb.bin', b'0' * (2 * 1024 ** 2))])
        with self.assertRaisesRegex(core.UpdateError, '压缩率'):
            core.inspect_package(bomb)

    def test_zip_directory_limits_are_checked_before_allocating_zip_members(self):
        package = self.package()
        with patch.object(core, 'MAX_FILES', 3), patch.object(core, 'ZipFile') as reader:
            with self.assertRaises(core.UpdateError):
                core.inspect_package(package)
            reader.assert_not_called()
        with patch.object(core, 'MAX_DIRECTORY_SIZE', 32), patch.object(core, 'ZipFile') as reader:
            with self.assertRaises(core.UpdateError):
                core.inspect_package(package)
            reader.assert_not_called()

    def test_current_pointer_rejects_escape_bad_schema_and_missing_executable(self):
        self.assertIsNone(core.current_install(self.root))
        self.install()
        original = self.pointer()
        for update in ({'directory': '../outside'}, {'schema': True}, {'version': '../outside'},
                       {'previous': '../../outside'}, {'previous': '1.0.0'}):
            data = json.loads(original)
            data.update(update)
            (self.root / 'current.json').write_text(json.dumps(data))
            with self.subTest(update=update), self.assertRaises(core.UpdateError):
                core.current_install(self.root)
        (self.root / 'current.json').write_bytes(original)
        Path(core.current_install(self.root)['executable']).unlink()
        with self.assertRaises(core.UpdateError):
            core.current_install(self.root)

    def test_exclusive_lock_blocks_parallel_transactions_without_removing_others_lock(self):
        self.install()
        before = self.pointer()
        lock = self.root / '.update.lock'
        lock.write_text('other active process')
        with self.assertRaisesRegex(core.UpdateError, '正在进行'):
            self.install('1.0.1')
        self.assertEqual(lock.read_text(), 'other active process')
        self.assertEqual(self.pointer(), before)

    def test_find_root_validates_environment_hint_and_accepts_running_older_version(self):
        first = self.install()
        self.install('1.0.1')
        executable = Path(first['executable'])
        stable = self.root / 'PaperDesk.exe'
        stable.write_bytes(b'stable launcher')
        with patch.dict(os.environ, {'PAPERDESK_INSTALL_ROOT': str(self.base / 'unrelated')}):
            self.assertEqual(core.find_install_root(executable), self.root)
            self.assertEqual(core.find_install_root(stable), self.root)
        unrelated = self.base / 'PaperDesk.exe'
        unrelated.write_bytes(b'not owned')
        with patch.dict(os.environ, {'PAPERDESK_INSTALL_ROOT': str(self.root)}):
            self.assertIsNone(core.find_install_root(unrelated))

    def test_release_layout_accepts_bootstrap_and_750_plus_files_with_300mb_metadata(self):
        package = self.base / 'large-layout.zip'
        names = [core.EXE_PATH, 'bootstrap/PaperDesk.exe'] + [
            f'app/PaperDesk/_internal/package/library-{number}.dll' for number in range(749)]
        content = b'MZ-layout-fixture'
        root = 'PaperDesk-1.0.0-windows-x64-portable'
        manifest = {'schema_version': 1, 'update_schema': 1, 'product': 'PaperDesk',
                    'version': '1.0.0', 'platform': 'windows-x64', 'distribution': 'portable',
                    'portable_root': root,
                    'portable_files': [{'path': name, 'size': len(content),
                                       'sha256': hashlib.sha256(content).hexdigest()} for name in names]}
        with ZipFile(package, 'w', ZIP_DEFLATED) as archive:
            for name in names:
                archive.writestr(f'{root}/{name}', content)
            archive.writestr(f'{root}/{core.MANIFEST_NAME}', json.dumps(manifest))
        installed = core.install_update(package, self.root)
        self.assertEqual(installed['file_count'], 751)
        self.assertEqual((self.root / installed['directory'] / 'bootstrap/PaperDesk.exe').read_bytes(), content)
        self.assertFalse((self.root / 'PaperDesk.exe').exists())  # Installer, not updater, creates stable launcher.
        for record in manifest['portable_files']:
            record['size'] = 420_000
        _, records, size = core._manifest(json.dumps(manifest).encode())
        self.assertEqual(len(records), 751)
        self.assertGreater(size, 300 * 1024 ** 2)
        self.assertLess(size, core.MAX_TOTAL_SIZE)

    def _directory_link(self, link, target):
        if os.name == 'nt':
            # mklink /J is a native junction operation; arguments are fixed
            # temporary paths and no delete/move is composed across shells.
            result = subprocess.run(['cmd', '/d', '/c', 'mklink', '/J', str(link), str(target)],
                                    capture_output=True, text=True, timeout=5)
            if result.returncode:
                self.skipTest('Creating a temporary Windows junction is unavailable')
        else:
            link.symlink_to(target, target_is_directory=True)

    def test_install_root_and_payload_junctions_never_escape_into_external_data(self):
        outside = self.base / 'outside'
        outside.mkdir()
        sentinel = outside / 'my.pdf'
        sentinel.write_bytes(b'user original')
        link = self.base / 'linked-install'
        self._directory_link(link, outside)
        try:
            with self.assertRaises(core.UpdateError):
                core.install_update(self.package(), link)
            self.assertEqual(sentinel.read_bytes(), b'user original')
            self.assertEqual(sorted(p.name for p in outside.iterdir()), ['my.pdf'])
        finally:
            if os.name == 'nt':
                link.rmdir()
            else:
                link.unlink()
        first = self.install()
        app = Path(first['executable']).parent
        for path in sorted(app.rglob('*'), key=lambda item: len(item.parts), reverse=True):
            path.rmdir() if path.is_dir() else path.unlink()
        app.rmdir()
        self._directory_link(app, outside)
        try:
            with self.assertRaises(core.UpdateError):
                core.current_install(self.root)
            self.assertEqual(sentinel.read_bytes(), b'user original')
        finally:
            app.rmdir() if os.name == 'nt' else app.unlink()


if __name__ == '__main__':
    unittest.main()
