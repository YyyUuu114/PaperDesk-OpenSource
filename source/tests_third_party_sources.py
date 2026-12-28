"""Source retrieval never replaces existing files or follows HTTP downgrades."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('source_fetch',ROOT/'fetch_third_party_sources.py')
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)


class SourceFetchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.content = b'upstream archive fixture'
        self.entry = dict(filename='upstream.tar.gz',url='https://example.test/source',
                          size=len(self.content),sha256=hashlib.sha256(self.content).hexdigest())

    def tearDown(self):
        self.temp.cleanup()

    def response(self,*args,**kwargs):
        data = io.BytesIO(self.content)
        data.url = self.entry['url']
        return data

    def test_existing_partial_and_archive_are_preserved(self):
        old = self.root/'upstream.tar.gz.part'
        old.write_bytes(b'unrelated partial file')
        with patch.object(fetch.urllib.request.OpenerDirector,'open',side_effect=self.response):
            path = fetch.obtain(self.entry,self.root)
        self.assertEqual(path.read_bytes(),self.content)
        self.assertEqual(old.read_bytes(),b'unrelated partial file')
        path.write_bytes(b'existing modified archive')
        with patch.object(fetch.urllib.request.OpenerDirector,'open') as network:
            with self.assertRaises(ValueError):
                fetch.obtain(self.entry,self.root)
            network.assert_not_called()
        self.assertEqual(path.read_bytes(),b'existing modified archive')

    def test_concurrent_destination_is_never_replaced(self):
        target = self.root/self.entry['filename']
        def concurrent_link(*args):
            if not target.exists(): target.write_bytes(b'other writer')
            raise FileExistsError(target)
        with patch.object(fetch.urllib.request.OpenerDirector,'open',side_effect=self.response), \
             patch.object(fetch,'publish',side_effect=concurrent_link),patch.object(fetch.time,'sleep'):
            with self.assertRaises(ValueError): fetch.obtain(self.entry,self.root)
        self.assertEqual(target.read_bytes(),b'other writer')
        self.assertEqual(list(self.root.glob('.paperdesk-source-*')),[])

    def test_downgrade_is_rejected_before_redirect_request(self):
        handler = fetch.HTTPSRedirect()
        request = urllib.request.Request('https://example.test/source')
        with self.assertRaises(ValueError):
            handler.redirect_request(request,None,302,'Found',{},'http://example.test/source')

    def test_windows_aliases_and_devices_are_not_valid_archive_names(self):
        (self.root/'licenses').mkdir()
        for names in (('Archive.tar.gz','archive.tar.gz'),('NUL.txt',),('trailing.',)):
            with self.subTest(names=names):
                records=[dict(self.entry,filename=name) for name in names]
                (self.root/'licenses/THIRD_PARTY_SOURCES.json').write_text(json.dumps({'archives':records}))
                with self.assertRaises(ValueError): fetch.load_inventory(self.root)
