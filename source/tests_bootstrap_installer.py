"""Baseline and stable-launcher contracts with temporary roots and fake EXEs."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

import bootstrap
import setup_installer as setup
import update_core


QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'bootstrap_installer'


class BootstrapInstallerTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(setup, 'VERSION', '1.0.0'))
        QA.mkdir(parents=True, exist_ok=True)
        self.files=tempfile.TemporaryDirectory(prefix='paperdesk-bootstrap-test-', dir=QA)
        self.addCleanup(self.files.cleanup)
        self.base=Path(self.files.name)
        self.root=self.base/'installed'
        self.package=self.make_package()

    def make_package(self,version='1.0.0',include_bootstrap=True,extra_files=None):
        files={update_core.EXE_PATH:b'MZ-fake-app-'+version.encode(),
               'VERSION':version.encode(),'README.md':b'Fixture'}
        if include_bootstrap:
            files[setup.BOOTSTRAP_PATH]=b'MZ-stable-launcher-'+version.encode()
        if extra_files:
            files.update(extra_files)
        root=f'PaperDesk-{version}-windows-x64-portable'
        manifest={'schema_version':1,'update_schema':1,'product':'PaperDesk','version':version,
            'platform':'windows-x64','distribution':'portable','portable_root':root,
            'portable_files':[{'path':name,'size':len(data),'sha256':hashlib.sha256(data).hexdigest()}
                              for name,data in files.items()]}
        path=self.base/f'{version}-{include_bootstrap}.zip'
        with ZipFile(path,'w',ZIP_DEFLATED) as archive:
            for name,data in files.items():
                archive.writestr(root+'/'+name,data)
            archive.writestr(root+'/release-manifest.json',json.dumps(manifest).encode())
        return path

    def upgrade(self, package, version='1.4.0'):
        with patch.object(setup, 'VERSION', version):
            return setup.upgrade_installation(package, self.root)

    def test_initial_install_creates_fixed_entry_after_verified_version(self):
        progress=[]
        result=setup.install_baseline(self.package,self.root,progress=lambda *value:progress.append(value))
        self.assertTrue(result['installed'])
        self.assertFalse(result['launched'])
        self.assertEqual((self.root/'PaperDesk.exe').read_bytes(),b'MZ-stable-launcher-1.0.0')
        self.assertEqual(update_core.current_install(self.root)['version'],'1.0.0')
        self.assertEqual(progress[-1][0],100)
        self.assertFalse(list(self.root.glob('.PaperDesk-bootstrap-*.tmp')))

    def test_existing_baseline_and_unrelated_directory_are_not_overwritten(self):
        setup.install_baseline(self.package,self.root)
        pointer=(self.root/'current.json').read_bytes()
        launcher=(self.root/'PaperDesk.exe').read_bytes()
        with self.assertRaises(setup.AlreadyInstalled):
            setup.install_baseline(self.make_package('1.0.1'),self.root)
        self.assertEqual((self.root/'current.json').read_bytes(),pointer)
        self.assertEqual((self.root/'PaperDesk.exe').read_bytes(),launcher)
        other=self.base/'personal-files'
        other.mkdir()
        (other/'keep.txt').write_text('user document')
        with self.assertRaises(update_core.UpdateError):
            setup.install_baseline(self.package,other)
        self.assertEqual([p.name for p in other.iterdir()],['keep.txt'])

    def test_package_without_bootstrap_fails_before_creating_installation(self):
        with self.assertRaisesRegex(update_core.UpdateError,'稳定启动器'):
            setup.install_baseline(self.make_package(include_bootstrap=False),self.root)
        self.assertFalse(self.root.exists())

    def test_failed_fixed_entry_copy_leaves_valid_version_without_partial_entry(self):
        original=Path.rename
        def fail_bootstrap(path,target):
            if path.name.startswith('.PaperDesk-bootstrap-'):
                raise OSError('simulated file lock')
            return original(path,target)
        with patch.object(Path,'rename',fail_bootstrap),self.assertRaisesRegex(update_core.UpdateError,'固定入口未完成'):
            setup.install_baseline(self.package,self.root)
        self.assertFalse((self.root/'PaperDesk.exe').exists())
        self.assertFalse(list(self.root.glob('.PaperDesk-bootstrap-*.tmp')))
        self.assertEqual(update_core.current_install(self.root)['version'],'1.0.0')

    def test_setup_cli_migrates_launcher_and_keeps_rollback_compatible(self):
        old_version, new_version = '1.11.1', '2.0.0'
        with patch.object(setup, 'VERSION', old_version):
            setup.install_baseline(self.make_package(old_version), self.root)
        launcher=self.root/'PaperDesk.exe'
        old=launcher.read_bytes()
        old_dir=self.root/'versions'/old_version
        before={p.relative_to(old_dir):p.read_bytes() for p in old_dir.rglob('*') if p.is_file()}
        existing=self.root/f'PaperDesk-launcher-{old_version}-existing.exe.bak'
        existing.write_bytes(b'previous backup')
        candidate=self.make_package(new_version)
        report=self.base/'upgrade.json'
        with patch.object(setup, 'VERSION', new_version), patch.object(setup,'bundled_package',return_value=candidate):
            self.assertEqual(setup.main(['--install-dir',str(self.root),'--upgrade-existing',
                '--no-launch','--no-shortcut','--report',str(report)]),0)
        result=json.loads(report.read_text(encoding='utf-8'))
        backup=Path(result['launcher_backup'])
        self.assertEqual(result['version'], new_version)
        self.assertEqual(backup.parent,self.root)
        self.assertEqual(backup.read_bytes(),old)
        self.assertEqual(existing.read_bytes(),b'previous backup')
        self.assertEqual(launcher.read_bytes(),b'MZ-stable-launcher-2.0.0')
        self.assertEqual(update_core.current_install(self.root)['previous'],old_version)
        self.assertEqual({p.relative_to(old_dir):p.read_bytes() for p in old_dir.rglob('*') if p.is_file()},before)
        self.assertEqual(update_core.rollback(self.root)['version'],old_version)
        self.assertEqual(launcher.read_bytes(),b'MZ-stable-launcher-2.0.0')
        diagnosis=self.base/'diagnose.json'
        self.assertEqual(bootstrap.main(['--diagnose',str(diagnosis)],self.root),0)
        self.assertEqual(json.loads(diagnosis.read_text(encoding='utf-8'))['version'],old_version)

    def test_setup_rejects_payload_mismatched_to_its_bundled_version(self):
        wrong_package = self.make_package('2.0.1')
        with patch.object(setup, 'VERSION', '2.0.0'), self.assertRaisesRegex(update_core.UpdateError, '安装器 2.0.0'):
            setup.install_baseline(wrong_package, self.root)
        self.assertFalse(self.root.exists())
        setup.install_baseline(self.package, self.root)
        before = (self.root / 'current.json').read_bytes()
        with self.assertRaisesRegex(update_core.UpdateError, '安装器 2.0.0'):
            self.upgrade(wrong_package, '2.0.0')
        self.assertEqual((self.root / 'current.json').read_bytes(), before)
        self.assertFalse((self.root / 'versions' / '2.0.1').exists())

    def test_explicit_upgrade_requires_current_install_newer_release_and_bootstrap(self):
        candidate=self.make_package('1.4.0')
        with self.assertRaisesRegex(update_core.UpdateError,'没有可升级'):
            self.upgrade(candidate)
        self.assertFalse(self.root.exists())
        setup.install_baseline(self.package,self.root)
        pointer=(self.root/'current.json').read_bytes()
        with self.assertRaisesRegex(update_core.UpdateError,'高于当前版本'):
            setup.upgrade_installation(self.package,self.root)
        with self.assertRaisesRegex(update_core.UpdateError,'缺少稳定启动器'):
            self.upgrade(self.make_package('1.4.1',include_bootstrap=False), '1.4.1')
        self.assertEqual((self.root/'current.json').read_bytes(),pointer)
        self.assertEqual((self.root/'PaperDesk.exe').read_bytes(),b'MZ-stable-launcher-1.0.0')
        self.assertEqual([p.name for p in (self.root/'versions').iterdir()],['1.0.0'])
        self.assertFalse(list(self.root.glob('*.exe.bak')))

    @unittest.skipUnless(os.name=='nt','Windows file sharing semantics')
    def test_windows_locked_launcher_keeps_previous_pointer_and_allows_retry(self):
        setup.install_baseline(self.package,self.root)
        launcher=self.root/'PaperDesk.exe'
        old=launcher.read_bytes()
        pointer=(self.root/'current.json').read_bytes()
        candidate=self.make_package('1.4.0')
        with launcher.open('rb') as running:
            with self.assertRaisesRegex(update_core.UpdateError,'未能替换固定启动器') as error:
                self.upgrade(candidate)
            self.assertIsInstance(error.exception.__cause__,PermissionError)
            self.assertEqual(running.read(),old)
        self.assertEqual(launcher.read_bytes(),old)
        self.assertEqual((self.root/'current.json').read_bytes(),pointer)
        self.assertFalse((self.root/'versions/1.4.0').exists())
        self.assertFalse(list(self.root.glob('.*.tmp')))
        self.assertFalse((self.root/'.update.lock').exists())
        backup,=self.root.glob('*.exe.bak')
        self.assertEqual(backup.read_bytes(),old)
        result=self.upgrade(candidate)
        self.assertNotEqual(result['launcher_backup'],str(backup))
        self.assertEqual(backup.read_bytes(),old)
        self.assertEqual(launcher.read_bytes(),b'MZ-stable-launcher-1.4.0')

    def test_pointer_failure_restores_old_launcher_and_keeps_backup(self):
        setup.install_baseline(self.package,self.root)
        launcher=self.root/'PaperDesk.exe'
        pointer=self.root/'current.json'
        before=pointer.read_bytes()
        replace=os.replace

        def locked_pointer(source,target):
            if Path(target)==pointer:
                self.assertEqual(launcher.read_bytes(),b'MZ-stable-launcher-1.4.0')
                raise PermissionError('current.json is locked')
            return replace(source,target)

        with patch.object(update_core.os,'replace',side_effect=locked_pointer):
            with self.assertRaisesRegex(update_core.UpdateError,'原版本指针保持不变'):
                self.upgrade(self.make_package('1.4.0'))
        self.assertEqual(pointer.read_bytes(),before)
        self.assertEqual(launcher.read_bytes(),b'MZ-stable-launcher-1.0.0')
        backup,=self.root.glob('*.exe.bak')
        self.assertEqual(backup.read_bytes(),launcher.read_bytes())
        self.assertFalse((self.root/'versions/1.4.0').exists())
        self.assertFalse(list(self.root.glob('.*.tmp')))

    def test_upgrade_validates_staged_launcher_against_verified_zip_record(self):
        setup.install_baseline(self.package,self.root)
        pointer=(self.root/'current.json').read_bytes()
        migrate=update_core._migrate_launcher

        def corrupt_launcher(root,version_dir,record,current_version,*,required):
            payload=version_dir/update_core.BOOTSTRAP_PATH
            payload.write_bytes(b'X'*payload.stat().st_size)
            return migrate(root,version_dir,record,current_version,required=required)

        with patch.object(update_core,'_migrate_launcher',side_effect=corrupt_launcher):
            with self.assertRaisesRegex(update_core.UpdateError,'稳定启动器 SHA-256 校验失败'):
                self.upgrade(self.make_package('1.4.0'))
        self.assertEqual((self.root/'current.json').read_bytes(),pointer)
        self.assertEqual((self.root/'PaperDesk.exe').read_bytes(),b'MZ-stable-launcher-1.0.0')
        self.assertFalse(list(self.root.glob('*.exe.bak')))
        self.assertFalse((self.root/'versions/1.4.0').exists())

    def test_failed_launcher_restoration_keeps_complete_new_entry_and_old_pointer(self):
        setup.install_baseline(self.package,self.root)
        launcher=self.root/'PaperDesk.exe'
        pointer=self.root/'current.json'
        before=pointer.read_bytes()
        replace=os.replace

        def lock_after_migration(source,target):
            if Path(target)==pointer or launcher.read_bytes()==b'MZ-stable-launcher-1.4.0':
                raise PermissionError('file locked after migration')
            return replace(source,target)

        with patch.object(update_core.os,'replace',side_effect=lock_after_migration):
            with self.assertRaisesRegex(update_core.UpdateError,'版本指针未切换，保留新固定入口'):
                self.upgrade(self.make_package('1.4.0'))
        self.assertEqual(pointer.read_bytes(),before)
        self.assertEqual(launcher.read_bytes(),b'MZ-stable-launcher-1.4.0')
        backup,=self.root.glob('*.exe.bak')
        self.assertEqual(backup.read_bytes(),b'MZ-stable-launcher-1.0.0')
        self.assertFalse((self.root/'versions/1.4.0').exists())

    def test_interrupt_before_or_after_pointer_replace_keeps_complete_bootable_version(self):
        setup.install_baseline(self.package,self.root)
        launcher=self.root/'PaperDesk.exe'
        pointer=self.root/'current.json'
        replace=os.replace

        for committed, expected in ((False,'1.0.0'),(True,'1.4.0')):
            with self.subTest(committed=committed):
                def interrupted(source,target):
                    if Path(target)==pointer:
                        self.assertEqual(launcher.read_bytes(),b'MZ-stable-launcher-1.4.0')
                        if committed:
                            replace(source,target)
                        raise KeyboardInterrupt
                    return replace(source,target)

                with patch.object(update_core.os,'replace',side_effect=interrupted):
                    with self.assertRaises(KeyboardInterrupt):
                        self.upgrade(self.make_package('1.4.0'))
                current=update_core.current_install(self.root)
                self.assertEqual(current['version'],expected)
                self.assertEqual(Path(current['executable']).read_bytes(),b'MZ-fake-app-'+expected.encode())
                self.assertEqual(launcher.read_bytes(),b'MZ-stable-launcher-1.4.0')
                self.assertEqual((self.root/'versions/1.4.0').exists(),committed)
                self.assertFalse((self.root/'.update.lock').exists())
                self.assertFalse(list(self.root.glob('.*.tmp')))
        backup,=self.root.glob('*.exe.bak')
        self.assertEqual(backup.read_bytes(),b'MZ-stable-launcher-1.0.0')

    def test_stable_launcher_forwards_arguments_and_sets_install_root(self):
        setup.install_baseline(self.package,self.root)
        with patch('bootstrap.subprocess.Popen') as start:
            current=bootstrap.launch(self.root,['D:/a folder/数学.pdf','--flag'])
        command=start.call_args.args[0]
        self.assertEqual(command,[current['executable'],'D:/a folder/数学.pdf','--flag'])
        self.assertEqual(start.call_args.kwargs['env']['PAPERDESK_INSTALL_ROOT'],str(self.root))
        self.assertEqual(start.call_args.kwargs['env']['PYINSTALLER_RESET_ENVIRONMENT'],'1')

    def test_stable_launcher_reports_quarantined_qt_file_without_starting_application(self):
        dll = 'app/PaperDesk/_internal/PySide6/Qt6Gui.dll'
        setup.install_baseline(self.make_package(extra_files={dll: b'core library'}), self.root)
        path = self.root / 'versions' / '1.0.0' / dll
        path.rename(path.with_suffix('.isolated'))
        report = self.base / 'quarantine.json'
        with patch('bootstrap.subprocess.Popen') as start:
            self.assertEqual(bootstrap.main(['--diagnose', str(report)], install_root=self.root), 1)
            with self.assertRaisesRegex(update_core.UpdateError, r'Qt6Gui\.dll'):
                bootstrap.launch(self.root)
            start.assert_not_called()
        result = json.loads(report.read_text(encoding='utf-8'))
        self.assertFalse(result['ok'])
        self.assertIn('Qt6Gui.dll', result['error'])
        self.assertIn('回退', result['error'])

    def test_stable_launcher_names_missing_python_executable_and_manifest(self):
        python_dll = 'app/PaperDesk/_internal/python314.dll'
        setup.install_baseline(self.make_package(extra_files={python_dll: b'Python runtime'}), self.root)
        version = self.root / 'versions' / '1.0.0'
        report = self.base / 'missing.json'
        for relative in (python_dll, update_core.EXE_PATH, update_core.MANIFEST_NAME):
            with self.subTest(relative=relative), patch('bootstrap.subprocess.Popen') as start:
                path = version / relative
                isolated = path.with_suffix('.isolated')
                path.rename(isolated)
                try:
                    self.assertEqual(bootstrap.main(['--diagnose', str(report)], self.root), 1)
                    result = json.loads(report.read_text(encoding='utf-8'))
                    self.assertFalse(result['ok'])
                    self.assertIn(f'{path.name}（', result['error'])
                    self.assertIn('文件缺失', result['error'])
                    start.assert_not_called()
                finally:
                    isolated.rename(path)

    def test_optional_quarantine_keeps_startup_and_truncated_core_blocks_it(self):
        core = 'app/PaperDesk/_internal/pymupdf/_mupdf.pyd'
        optional = 'app/PaperDesk/_internal/assets/formula/unicodemath.js'
        setup.install_baseline(self.make_package(extra_files={core: b'PDF library', optional: b'converter'}), self.root)
        version = self.root / 'versions' / '1.0.0'
        (version / optional).rename((version / optional).with_suffix('.isolated'))
        with patch('bootstrap.subprocess.Popen') as start:
            bootstrap.launch(self.root)
            start.assert_called_once()
        (version / core).write_bytes(b'PDF')
        with patch('bootstrap.subprocess.Popen') as start:
            with self.assertRaisesRegex(update_core.UpdateError, r'_mupdf\.pyd.*大小不符'):
                bootstrap.launch(self.root)
            start.assert_not_called()

    def test_diagnose_reads_active_version_without_starting_any_process(self):
        setup.install_baseline(self.package,self.root)
        report=self.base/'diagnose.json'
        with patch('bootstrap.subprocess.Popen') as start:
            self.assertEqual(bootstrap.main(['--diagnose',str(report)],install_root=self.root),0)
            start.assert_not_called()
        data=json.loads(report.read_text(encoding='utf-8'))
        self.assertTrue(data['ok'])
        self.assertFalse(data['launched'])
        self.assertEqual(data['version'],'1.0.0')
        update_core.install_update(self.make_package('1.0.1'),self.root)
        with patch('bootstrap.subprocess.Popen') as start:
            bootstrap.launch(self.root)
        self.assertIn(str(Path('versions/1.0.1')),start.call_args.args[0][0])
        self.assertEqual((self.root/'PaperDesk.exe').read_bytes(),b'MZ-stable-launcher-1.0.1')
        backup,=self.root.glob('*.exe.bak')
        self.assertEqual(backup.read_bytes(),b'MZ-stable-launcher-1.0.0')

    def test_corrupt_pointer_diagnose_reports_error_without_launch(self):
        setup.install_baseline(self.package,self.root)
        (self.root/'current.json').write_text('{"schema":1,"version":"1.0.0","directory":"../escape"}')
        report=self.base/'bad.json'
        with patch('bootstrap.subprocess.Popen') as start:
            self.assertEqual(bootstrap.main(['--diagnose',str(report)],install_root=self.root),1)
            start.assert_not_called()
        self.assertFalse(json.loads(report.read_text(encoding='utf-8'))['ok'])

    def test_cli_no_launch_no_shortcut_writes_machine_readable_report(self):
        report=self.base/'setup-report.json'
        with patch('setup_installer.bundled_package',return_value=self.package),\
             patch('setup_installer.create_desktop_shortcut') as shortcut,\
             patch('setup_installer._start_stable') as launch:
            code=setup.main(['--install-dir',str(self.root),'--no-launch','--no-shortcut','--report',str(report)])
        self.assertEqual(code,0)
        shortcut.assert_not_called()
        launch.assert_not_called()
        self.assertTrue(json.loads(report.read_text(encoding='utf-8'))['ok'])
        with patch('setup_installer.bundled_package',return_value=self.package):
            self.assertEqual(setup.main(['--install-dir',str(self.root),'--no-launch','--no-shortcut','--report',str(report)]),2)
        self.assertTrue(json.loads(report.read_text(encoding='utf-8'))['already_installed'])

    def test_unwritable_diagnostic_report_does_not_raise_after_successful_install(self):
        with patch('setup_installer.bundled_package',return_value=self.package),\
             patch('setup_installer._write_report',side_effect=OSError('report is unwritable')),\
             patch('setup_installer.sys.stderr',new=io.StringIO()):
            code=setup.main(['--install-dir',str(self.root),'--no-launch','--no-shortcut','--report','unused.json'])
        self.assertEqual(code,1)
        self.assertEqual(update_core.current_install(self.root)['version'],'1.0.0')

    def test_optional_shortcut_preserves_existing_link_and_launches_stable_entry(self):
        with patch('setup_installer.create_desktop_shortcut',return_value={'created':False,'reason':'exists'}) as shortcut,\
             patch('setup_installer._start_stable') as launch:
            result=setup.install_baseline(self.package,self.root,shortcut=True,launch=True)
        shortcut.assert_called_once_with(self.root/'PaperDesk.exe')
        launch.assert_called_once_with(self.root/'PaperDesk.exe',self.root)
        self.assertTrue(result['launched'])
        self.assertTrue(result['warnings'])

    @unittest.skipUnless(os.name=='nt','Windows shortcut command')
    def test_repairs_only_legacy_icon_on_matching_launcher(self):
        launcher = self.base/'PaperDesk.exe'
        link = self.base/'PaperDesk.lnk'
        legacy = self.base/'versions/1.1.0/app/PaperDesk/_internal/assets/paperdesk.ico'
        script = setup._SHORTCUT_SCRIPT.replace("[Environment]::GetFolderPath('Desktop')",
                                                '$env:PAPERDESK_SHORTCUT_DIRECTORY')
        environment = dict(os.environ, PAPERDESK_SHORTCUT_DIRECTORY=str(self.base),
                           PAPERDESK_SHORTCUT_TARGET=str(launcher))
        def powershell(command):
            return subprocess.check_output(['pwsh', '-NoProfile', '-NonInteractive', '-Command', command],
                                           env=environment, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        fixture = "$l=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $env:PAPERDESK_SHORTCUT_DIRECTORY 'PaperDesk.lnk'))"
        for target, icon, repaired in ((launcher, legacy, True), (launcher, self.base/'custom.ico', False),
                                       (self.base/'Other.exe', legacy, False)):
            environment.update(TEST_TARGET=str(target), TEST_ICON=str(icon))
            powershell(fixture + "; $l.TargetPath=$env:TEST_TARGET; $l.IconLocation=$env:TEST_ICON+',0'; "
                       "$l.Arguments='--custom'; $l.Save()")
            original = link.read_bytes()
            result = json.loads(powershell(script))
            self.assertEqual(result['reason'], 'icon_updated' if repaired else 'exists')
            if repaired:
                self.assertEqual(powershell(fixture + '; $l.IconLocation; $l.Arguments').splitlines(),
                                 [str(launcher)+',0', '--custom'])
            else:
                self.assertEqual(link.read_bytes(), original)

    @unittest.skipUnless(os.name=='nt','Windows shortcut command')
    def test_shortcut_uses_hidden_powershell7_and_arguments_are_not_shell_code(self):
        target=self.base/'literal $name with quote\' and spaces'/'PaperDesk.exe'
        response=subprocess.CompletedProcess([],0,'{"created":false,"reason":"exists"}','')
        with patch('setup_installer.shutil.which',return_value='C:/PowerShell7/pwsh.exe'),\
             patch('setup_installer.subprocess.run',return_value=response) as run:
            result=setup.create_desktop_shortcut(target)
        self.assertFalse(result['created'])
        command=run.call_args.args[0]
        self.assertEqual(command[:3],['C:/PowerShell7/pwsh.exe','-NoProfile','-NonInteractive'])
        self.assertNotIn(str(target),command[-1])
        self.assertEqual(run.call_args.kwargs['env']['PAPERDESK_SHORTCUT_TARGET'],str(target))
        self.assertEqual(run.call_args.kwargs['creationflags'],subprocess.CREATE_NO_WINDOW)

    @unittest.skipUnless(os.name=='nt','Windows DPI layout regression')
    def test_installer_buttons_remain_visible_at_100_150_and_200_percent_dpi(self):
        import tkinter as tk
        original=tk.Tk
        for scale in (96/72,144/72,192/72):
            def hidden_root(*args,**kwargs):
                root=original(*args,**kwargs)
                root.withdraw()
                root.attributes('-alpha',0.0)
                root.attributes('-toolwindow',True)
                root.tk.call('tk','scaling',scale)
                return root
            def inspect(root,*_args,**_kwargs):
                try:
                    root.deiconify()
                    root.update_idletasks()
                    root.update()
                    pending=[root]
                    buttons={}
                    while pending:
                        widget=pending.pop()
                        pending.extend(widget.winfo_children())
                        if widget.winfo_class()=='TButton':
                            buttons[str(widget.cget('text'))]=widget
                    self.assertEqual(set(buttons),{'安装','浏览…'})
                    for button in buttons.values():
                        self.assertTrue(button.winfo_ismapped())
                        self.assertGreater(button.winfo_width(),40)
                        self.assertGreater(button.winfo_height(),18)
                        x=button.winfo_rootx()-root.winfo_rootx()
                        y=button.winfo_rooty()-root.winfo_rooty()
                        self.assertLessEqual(x+button.winfo_width(),root.winfo_width())
                        self.assertLessEqual(y+button.winfo_height(),root.winfo_height())
                finally:
                    root.destroy()
            with self.subTest(scale=scale),patch('tkinter.Tk',side_effect=hidden_root),\
                 patch.object(original,'mainloop',inspect):
                self.assertEqual(setup.gui(self.package),0)

    @unittest.skipUnless(os.name=='nt','Windows installer UI')
    def test_inline_error_allows_retry_and_completion(self):
        import tkinter as tk
        import time
        real_tk = tk.Tk
        def hidden():
            root = real_tk()
            root.withdraw()
            return root
        def interact(root):
            pending, widgets = [root], []
            while pending:
                widget = pending.pop()
                widgets.append(widget)
                pending.extend(widget.winfo_children())
            button = next(w for w in widgets if w.winfo_class() == 'TButton' and w.cget('text') == '安装')
            labels = [w for w in widgets if w.winfo_class() == 'Label']
            def wait_for_notice(title):
                deadline = time.monotonic() + 4
                while time.monotonic() < deadline:
                    root.update()
                    if any(w.cget('text') == title for w in labels):
                        return
                    time.sleep(.01)
                self.fail(title)
            try:
                button.invoke()
                wait_for_notice('安装未完成')
                self.assertTrue(any(w.cget('text') == '目录不可写' for w in labels))
                button.invoke()
                wait_for_notice('安装完成')
                self.assertEqual(button.cget('text'),'完成')
            finally:
                root.destroy()
        completed = {'install_root':str(self.root),'warnings':[]}
        with patch('tkinter.Tk',side_effect=hidden), patch.object(real_tk,'mainloop',interact), \
             patch.object(setup,'install_baseline',side_effect=[OSError('目录不可写'),completed]) as installer:
            self.assertEqual(setup.gui(self.package),0)
            self.assertEqual(installer.call_count,2)

    @unittest.skipUnless(os.name=='nt','Windows Tk runtime probe')
    def test_smoke_mode_initializes_real_hidden_tk_without_payload_or_install(self):
        report=self.base/'tk-smoke.json'
        with patch('setup_installer.bundled_package') as payload,\
             patch('setup_installer.install_baseline') as install:
            self.assertEqual(setup.main(['--smoke-test',str(report)]),0)
            payload.assert_not_called()
            install.assert_not_called()
        result=json.loads(report.read_text(encoding='utf-8'))
        self.assertTrue(result['ok'])
        self.assertFalse(result['installed'])
        self.assertFalse(result['visible'])
        self.assertTrue(result['tk_patchlevel'])
        self.assertGreater(result['requested_size'][0],100)
        self.assertGreaterEqual(result['minimum_size'][1],result['requested_size'][1])


if __name__=='__main__':
    unittest.main()
