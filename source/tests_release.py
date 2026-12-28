"""Release layout, version consistency, payload hashes and overwrite guards."""
import hashlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('paperdesk_release', ROOT/'release.py')
packaging = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packaging)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.root = self.base/'source-tree'
        self.app = self.base/'built-app'
        self.output = self.base/'releases'
        self.root.mkdir()
        (self.root/'source').mkdir()
        (self.root/'licenses').mkdir()
        (self.root/'assets').mkdir()
        for name in packaging.BRAND_FILES:
            (self.root/'assets'/name).write_bytes(b'branding fixture')
        (self.root/'assets/formula').mkdir()
        for name in packaging.FORMULA_FILES:
            (self.root/'assets/formula'/name).write_bytes(b'formula fixture')
        (self.root/'assets/scrollbars').mkdir()
        for name in packaging.SCROLLBAR_FILES:
            (self.root/'assets/scrollbars'/name).write_bytes(b'arrow fixture')
        for name in packaging.LICENSE_FILES:
            (self.root/'licenses'/name).write_text('test license',encoding='utf-8')
        (self.root/'licenses/THIRD_PARTY_FILES.json').write_text('{"files": []}',encoding='utf-8')
        (self.root/'source/app.py').write_text('print("example")\n',encoding='utf-8')
        for filename in packaging.DOCS+packaging.BUILD_FILES+packaging.SOURCE_DOCS:
            (self.root/filename).parent.mkdir(parents=True, exist_ok=True)
            (self.root/filename).write_text('0.3.1\n' if filename=='VERSION' else filename,encoding='utf-8')
        (self.root/'SOURCE_FILES.txt').write_text('source/app.py\n',encoding='utf-8')
        (self.app/'_internal').mkdir(parents=True)
        (self.app/'PaperDesk.exe').write_bytes(b'test executable fixture')
        (self.app/'_internal/VERSION').write_text('0.3.1\n',encoding='utf-8')

    def tearDown(self):
        self.temp.cleanup()

    def create(self, revision=('a'*40,False)):
        with patch.object(packaging,'source_revision',return_value=revision):
            return packaging.release(self.app,self.output,self.root)

    def test_versioned_roots_manifests_and_checksums(self):
        archive = self.create()
        # release() resolves the output root, including short Windows TEMP paths.
        release_dir = self.output.resolve()/'0.3.1'
        self.assertEqual(archive,release_dir/'PaperDesk-0.3.1-windows-x64-portable.zip')
        manifest = json.loads((release_dir/'release-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['source_commit'],'a'*40)
        self.assertIs(manifest['source_dirty'],False)
        for distribution in ('portable','source'):
            with ZipFile(release_dir/manifest[distribution+'_archive']) as z:
                root = manifest[distribution+'_root']+'/'
                self.assertTrue(all(name.startswith(root) for name in z.namelist()))
                self.assertEqual(z.read(root+'VERSION').decode('utf-8').strip(),'0.3.1')
                for entry in manifest[distribution+'_files']:
                    content=z.read(root+entry['path'])
                    self.assertEqual(len(content),entry['size'])
                    self.assertEqual(hashlib.sha256(content).hexdigest(),entry['sha256'])
        for line in (release_dir/'SHA256SUMS.txt').read_text().splitlines():
            checksum,name=line.split('  ',1)
            self.assertEqual(packaging.sha256(release_dir/name),checksum)

    def test_existing_release_never_overwritten(self):
        archive=self.create()
        before=archive.read_bytes()
        (self.app/'PaperDesk.exe').write_bytes(b'changed fixture')
        with self.assertRaises(FileExistsError):
            self.create()
        self.assertEqual(archive.read_bytes(),before)

    def test_original_notices_must_match_reviewed_hash(self):
        path = self.root/'licenses/third-party/example.txt'
        path.parent.mkdir()
        path.write_bytes(b'original notice')
        record = {'path':'licenses/third-party/example.txt','size':path.stat().st_size,
                  'sha256':packaging.sha256(path)}
        (self.root/'licenses/THIRD_PARTY_FILES.json').write_text(json.dumps({'files':[record]}))
        self.assertIn((path,Path(record['path'])),packaging.shared_payload(self.root))
        path.write_bytes(b'changed notice!')
        with self.assertRaisesRegex(ValueError,'integrity mismatch'):
            packaging.shared_payload(self.root)

    def test_notice_inventory_cannot_export_private_files(self):
        for name in ('../private.txt','licenses/third-party/../../private.txt','source/app.py'):
            with self.subTest(name=name):
                (self.root/'licenses/THIRD_PARTY_FILES.json').write_text(json.dumps({'files':[
                    {'path':name,'size':0,'sha256':'0'*64}]}))
                with self.assertRaisesRegex(ValueError,'notice path'):
                    packaging.shared_payload(self.root)

    def test_notice_inventory_rejects_windows_case_aliases(self):
        path = self.root/'licenses/third-party/Example.txt'
        path.parent.mkdir()
        path.write_bytes(b'notice')
        records = [{'path':'licenses/third-party/'+name,'size':6,'sha256':packaging.sha256(path)}
                   for name in ('Example.txt','example.txt')]
        (self.root/'licenses/THIRD_PARTY_FILES.json').write_text(json.dumps({'files':records}))
        with self.assertRaisesRegex(ValueError,'notice path'):
            packaging.shared_payload(self.root)

    def test_source_contains_rebuildable_branding_only(self):
        (self.root/'assets/personal.png').write_bytes(b'private image')
        archive = self.create()
        with ZipFile(archive) as z:
            prefix = 'PaperDesk-0.3.1-windows-x64-portable/assets/'
            self.assertEqual([n for n in z.namelist() if n.startswith(prefix)],
                             [prefix+'paperdesk-128.png'])
            self.assertEqual(z.read(prefix+'paperdesk-128.png'), b'branding fixture')
        with ZipFile(archive.parent/'PaperDesk-0.3.1-source.zip') as z:
            prefix = 'PaperDesk-0.3.1-source/assets/'
            actual = {name[len(prefix):] for name in z.namelist() if name.startswith(prefix)}
            self.assertEqual(actual, set(packaging.BRAND_FILES) | {'formula/'+n for n in packaging.FORMULA_FILES}
                             | {'scrollbars/'+n for n in packaging.SCROLLBAR_FILES})
        (self.root/'assets/paperdesk.ico').unlink()
        self.output = self.base/'another-release'
        with self.assertRaisesRegex(FileNotFoundError, 'branding asset'):
            self.create()

    def test_existing_directory_even_empty_is_rejected(self):
        (self.output/'0.3.1').mkdir(parents=True)
        with self.assertRaises(FileExistsError):
            self.create()

    def test_built_version_mismatch_rejected(self):
        (self.app/'_internal/VERSION').write_text('0.3.0',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'Rebuild'):
            self.create()
        self.assertFalse((self.output/'0.3.1').exists())

    def test_personal_files_are_not_release_payloads(self):
        for name in ('private.pdf','personal.png','credentials.json','.env','AGENTS.md','NEXT_UPDATE.md'):
            (self.root/name).write_text('private',encoding='utf-8')
        (self.root/'source/.env').write_text('secret',encoding='utf-8')
        (self.root/'source/private.json').write_text('secret',encoding='utf-8')
        (self.root/'source/private.pdf').write_bytes(b'private PDF')
        (self.root/'source/private.py').write_text('private script',encoding='utf-8')
        (self.root/'licenses/private.txt').write_text('private notes',encoding='utf-8')
        (self.root/'ocr-runtime/models').mkdir(parents=True)
        (self.root/'ocr-runtime/models/model.safetensors').write_bytes(b'weights')
        (self.root/'ocr-runtime/env').mkdir()
        (self.root/'ocr-runtime/env/python.exe').write_bytes(b'runtime')
        (self.root/'ocr-runtime/env/private.py').write_text('not source', encoding='utf-8')
        for name in packaging.OCR_FILES:
            (self.root/'ocr-runtime'/name).write_text('adapter fixture', encoding='utf-8')
        archive=self.create()
        with ZipFile(archive) as z:
            names=z.namelist()
            self.assertFalse(any('private' in name or 'personal' in name or '.env' in name for name in names))
        with ZipFile(archive.parent/'PaperDesk-0.3.1-source.zip') as z:
            names=z.namelist()
            self.assertFalse(any('private' in name or 'personal' in name or '.env' in name for name in names))
            self.assertFalse(any(name.endswith(('AGENTS.md','NEXT_UPDATE.md','.safetensors','python.exe')) for name in names))
            self.assertTrue(any(name.endswith('docs/AI_OCR_SETUP.md') for name in names))

    def test_public_export_uses_same_allowlist_and_refuses_overlay(self):
        with patch.dict(sys.modules, {'release': packaging}):
            export_source = runpy.run_path(str(ROOT/'export_source.py'))['export_source']
        (self.root/'AGENTS.md').write_text('private coordination', encoding='utf-8')
        (self.root/'.git').mkdir()
        (self.root/'.git/config').write_text('private remote', encoding='utf-8')
        target = self.base/'public'
        export_source(target, self.root)
        expected = {relative.as_posix() for _,relative in packaging.source_payload(self.root)}
        actual = {path.relative_to(target).as_posix() for path in target.rglob('*') if path.is_file()}
        self.assertEqual(actual, expected)
        self.assertFalse((target/'AGENTS.md').exists())
        self.assertFalse((target/'.git').exists())
        with self.assertRaises(FileExistsError):
            export_source(target, self.root)

    def test_dirty_source_is_not_claimed_clean(self):
        archive=self.create(('b'*40,True))
        manifest=json.loads((archive.parent/'release-manifest.json').read_text(encoding='utf-8'))
        self.assertTrue(manifest['source_dirty'])

    def test_version_module_development_and_frozen(self):
        module=ROOT/'source/version.py'
        dev=runpy.run_path(str(module))
        self.assertEqual(dev['VERSION'],(ROOT/'VERSION').read_text().strip())
        runtime=self.base/'runtime'
        runtime.mkdir()
        (runtime/'VERSION').write_text('1.2.3',encoding='utf-8')
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'_MEIPASS',str(runtime),create=True):
            self.assertEqual(runpy.run_path(str(module))['VERSION'],'1.2.3')

    def test_baseline_requires_and_hashes_stable_launcher(self):
        (self.root/'VERSION').write_text('1.0.0', encoding='utf-8')
        (self.app/'_internal/VERSION').write_text('1.0.0', encoding='utf-8')
        with self.assertRaisesRegex(FileNotFoundError, 'stable launcher'):
            self.create()
        launcher = self.root/'.build/bootstrap/PaperDesk.exe'
        launcher.parent.mkdir(parents=True)
        launcher.write_bytes(b'baseline launcher fixture')
        archive = self.create()
        manifest = json.loads((archive.parent/'release-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['update_schema'], 1)
        entry = next(item for item in manifest['portable_files'] if item['path']=='bootstrap/PaperDesk.exe')
        self.assertEqual(entry['sha256'], packaging.sha256(launcher))
        with ZipFile(archive) as z:
            self.assertEqual(z.read(manifest['portable_root']+'/bootstrap/PaperDesk.exe'), launcher.read_bytes())


if __name__=='__main__':
    unittest.main()
