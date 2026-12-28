"""No network, credentials or real release publishing is used by these tests."""
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

import update_github as updates


class Response(io.BytesIO):
    def __init__(self, data, url, headers=None):
        super().__init__(data)
        self.status=200
        self.url=url
        self.headers=headers or {'Content-Length':str(len(data))}
    def geturl(self):
        return self.url


class FakeOpener:
    def __init__(self, routes):
        self.routes={url:list(values) for url,values in routes.items()}
        self.calls=[]
    def open(self, request, timeout):
        self.calls.append((request,timeout))
        queue=self.routes.get(request.full_url,[])
        if not queue:
            raise AssertionError('Unexpected test request: '+request.full_url)
        value=queue.pop(0)
        if isinstance(value,Exception):
            raise value
        if isinstance(value,Response):
            return value
        return Response(value,request.full_url)


class GitHubUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='paperdesk-update-test-')
        self.addCleanup(self.temp.cleanup)
        self.destination=Path(self.temp.name)/'download'
        self.zip_name='PaperDesk-1.2.3-windows-x64-portable.zip'
        self.zip_data=b'PK\x03\x04'+b'fixture '*40000
        self.manifest={'schema_version':1,'product':'PaperDesk','version':'1.2.3',
            'platform':'windows-x64','distribution':'portable',
            'portable_archive':self.zip_name,'portable_root':self.zip_name[:-4]}
        self.manifest_data=json.dumps(self.manifest).encode()
        self.payloads={'release-manifest.json':self.manifest_data,self.zip_name:self.zip_data}
        self.payloads['SHA256SUMS.txt']=''.join(hashlib.sha256(data).hexdigest()+'  '+name+'\n'
            for name,data in self.payloads.items()).encode()
        self.release={'id':17,'tag_name':'v1.2.3','draft':False,'prerelease':False,
            'url':updates.API_ROOT+'/releases/17',
            'html_url':f'https://github.com/{updates.REPO}/releases/tag/v1.2.3',
            'name':'PaperDesk 1.2.3','body':'A local test release.','assets':[]}
        for number,(name,data) in enumerate(self.payloads.items(),100):
            self.release['assets'].append({'id':number,'name':name,'size':len(data),
                'state':'uploaded','url':updates.API_ROOT+'/releases/assets/'+str(number),
                'browser_download_url':f'https://github.com/{updates.REPO}/releases/download/v1.2.3/{name}',
                'digest':'sha256:'+hashlib.sha256(data).hexdigest()})

    def setup_opener(self, release=None, routes=None):
        raw=release or self.release
        standard={updates.API_ROOT+'/releases/latest':[json.dumps(raw).encode()],
                  raw['url']:[json.dumps(raw).encode()]}
        for asset in raw['assets']:
            standard[asset['url']]=[self.payloads[asset['name']]]
        standard.update(routes or {})
        fake=FakeOpener(standard)
        patcher=patch('update_github.urllib.request.build_opener',return_value=fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        return fake

    def download(self, release=None, **kwargs):
        return updates.download_release(updates._release(release or self.release),self.destination,
                                        **kwargs)

    def test_latest_uses_fixed_repo_and_compares_numeric_versions(self):
        fake=self.setup_opener()
        result=updates.check_latest(current_version='1.2.2')
        self.assertTrue(result['is_newer'])
        self.assertEqual(result['repo'],updates.REPO)
        self.assertEqual(result['version'],'1.2.3')
        self.assertEqual(result['portable_asset']['name'],self.zip_name)
        request,_=fake.calls[0]
        self.assertEqual(request.full_url,updates.API_ROOT+'/releases/latest')
        self.assertIsNone(request.get_header('Authorization'))
        self.setup_opener()
        self.assertFalse(updates.check_latest(current_version='2.0.0')['is_newer'])

    def test_public_release_check_and_verified_download_without_credentials(self):
        asset=next(a for a in self.release['assets'] if a['name']==self.zip_name)
        target='https://release-assets.githubusercontent.com/public-test.zip'
        fake=self.setup_opener(routes={asset['url']:[urllib.error.HTTPError(
            asset['url'],302,'Found',{'Location':target},None)],target:[self.zip_data]})
        with patch('credential_store.load_key',side_effect=AssertionError('credential access')), \
             patch('subprocess.run',side_effect=AssertionError('Git access')):
            release=updates.check_latest(current_version='1.2.2')
            archive=updates.download_release(release,self.destination)
        self.assertTrue(release['is_newer'])
        self.assertEqual(archive.read_bytes(),self.zip_data)
        self.assertEqual({p.name for p in self.destination.iterdir()},set(self.payloads))
        self.assertTrue(any(request.full_url==target for request,_ in fake.calls))
        for request,_ in fake.calls:
            self.assertIsNone(request.get_header('Authorization'))

    def test_explicit_credentials_rejected_before_network(self):
        fake=self.setup_opener()
        with self.assertRaises(TypeError):
            updates.check_latest(token='not-accepted')
        with self.assertRaises(TypeError):
            updates.download_release(self.release,self.destination,token='not-accepted')
        self.assertEqual(fake.calls,[])

    def test_previous_repository_release_and_assets_are_rejected(self):
        raw=copy.deepcopy(self.release)
        old_api='https://api.github.com/repos/fixture-owner/legacy-private'
        raw['url']=old_api+'/releases/17'
        with self.assertRaises(updates.UpdateError):
            updates._release(raw)
        raw=copy.deepcopy(self.release)
        raw['assets'][0]['url']=old_api+'/releases/assets/100'
        with self.assertRaises(updates.UpdateError):
            updates._release(raw)

    def test_download_verifies_archive_and_both_sidecars(self):
        self.setup_opener()
        progress=[]
        archive=self.download(progress=lambda done,total:progress.append((done,total)))
        self.assertEqual(archive.read_bytes(),self.zip_data)
        self.assertEqual({p.name for p in self.destination.iterdir()},set(self.payloads))
        self.assertEqual(progress[-1],(len(self.zip_data),len(self.zip_data)))
        self.assertGreater(len(progress),1)

    def test_asset_redirect_remains_anonymous(self):
        asset=next(a for a in self.release['assets'] if a['name']==self.zip_name)
        target='https://release-assets.githubusercontent.com/github-production-release-asset/test?sig=private-signed-value'
        redirect=urllib.error.HTTPError(asset['url'],302,'Found',{'Location':target},None)
        fake=self.setup_opener(routes={asset['url']:[redirect],target:[self.zip_data]})
        self.download()
        for request,_ in fake.calls:
            self.assertIsNone(request.get_header('Authorization'))

    def test_download_without_api_digest_uses_pinned_release_checksums(self):
        for asset in self.release['assets']:
            asset['digest']=None
        fake=self.setup_opener()
        self.assertEqual(self.download().read_bytes(),self.zip_data)
        self.assertEqual(fake.calls[0][0].full_url,updates.API_ROOT+'/releases/17')

    def test_metadata_rejects_other_repo_drafts_prereleases_and_unsafe_names(self):
        mutations=[lambda r:r.update(draft=True),lambda r:r.update(prerelease=True),
            lambda r:r.update(tag_name='v1.2.3/../../bad'),
            lambda r:r.update(url='https://api.github.com/repos/evil/repo/releases/17'),
            lambda r:r['assets'][0].update(name='../bad.zip'),
            lambda r:r['assets'][0].update(url='https://api.github.com/repos/evil/repo/releases/assets/100'),
            lambda r:r['assets'][0].update(size=updates.MAX_ARCHIVE_BYTES+1),
            lambda r:r['assets'][0].update(digest='sha256:bad'),
            lambda r:r['assets'].append(copy.deepcopy(r['assets'][0]))]
        for mutation in mutations:
            raw=copy.deepcopy(self.release)
            mutation(raw)
            with self.subTest(raw=raw['tag_name']),self.assertRaises(updates.UpdateError):
                updates._release(raw)

    def test_redirect_allowlist_rejects_http_credentials_and_subdomain_tricks(self):
        asset=next(a for a in self.release['assets'] if a['name']==self.zip_name)
        for target in ('http://release-assets.githubusercontent.com/test',
                       'https://release-assets.githubusercontent.com.evil.example/test',
                       'https://user:secret@objects.githubusercontent.com/test',
                       'https://objects.githubusercontent.com:444/test',
                       'https://api.github.com/repos/another/repo/releases/assets/1',
                       'https://objects.githubusercontent.com/test#fragment'):
            self.setup_opener(routes={asset['url']:[urllib.error.HTTPError(asset['url'],302,'Found',{'Location':target},None)]})
            with self.subTest(target=target),self.assertRaises(updates.UpdateError) as error:
                self.download()
            self.assertNotIn(target,str(error.exception))
            self.assertEqual(list(self.destination.iterdir()),[])

    def test_metadata_redirect_is_never_followed(self):
        url=updates.API_ROOT+'/releases/latest'
        fake=self.setup_opener(routes={url:[urllib.error.HTTPError(url,302,'private body',
            {'Location':'https://objects.githubusercontent.com/metadata'},None)]})
        with self.assertRaises(updates.UpdateError):
            updates.check_latest()
        self.assertEqual(len(fake.calls),1)

    def test_redirect_loop_is_bounded(self):
        asset=next(a for a in self.release['assets'] if a['name']==self.zip_name)
        redirect=lambda:urllib.error.HTTPError(asset['url'],302,'Found',{'Location':asset['url']},None)
        fake=self.setup_opener(routes={asset['url']:[redirect() for _ in range(5)]})
        with self.assertRaisesRegex(updates.UpdateError,'重定向'):
            self.download()
        self.assertEqual(sum(r.full_url==asset['url'] for r,_ in fake.calls),5)

    def test_hash_mismatch_removes_all_staging(self):
        asset=next(a for a in self.release['assets'] if a['name']==self.zip_name)
        self.setup_opener(routes={asset['url']:[b'X'*len(self.zip_data)]})
        with self.assertRaisesRegex(updates.UpdateError,'SHA-256'):
            self.download()
        self.assertEqual(list(self.destination.iterdir()),[])

    def test_size_mismatch_and_truncated_stream_are_rejected(self):
        asset=next(a for a in self.release['assets'] if a['name']==self.zip_name)
        for response in (Response(self.zip_data,asset['url'],{'Content-Length':str(len(self.zip_data)+1)}),
                         Response(self.zip_data[:-5],asset['url'],{'Content-Length':str(len(self.zip_data))})):
            self.setup_opener(routes={asset['url']:[response]})
            with self.assertRaises(updates.UpdateError):
                self.download()
            self.assertEqual(list(self.destination.iterdir()),[])

    def test_cancel_during_stream_deletes_partial_files(self):
        self.setup_opener()
        state={'cancelled':False}
        with self.assertRaises(updates.UpdateCancelled):
            self.download(cancelled=lambda:state['cancelled'],
                          progress=lambda *_:state.update(cancelled=True))
        self.assertEqual(list(self.destination.iterdir()),[])

    def test_cancel_before_network(self):
        fake=self.setup_opener()
        with self.assertRaises(updates.UpdateCancelled):
            updates.check_latest(cancelled=lambda:True)
        self.assertEqual(fake.calls,[])

    def test_pinned_release_mutation_requires_new_check(self):
        changed=copy.deepcopy(self.release)
        changed['assets'][0]['digest']='sha256:'+'0'*64
        self.setup_opener(routes={self.release['url']:[json.dumps(changed).encode()]})
        with self.assertRaisesRegex(updates.UpdateError,'已改变'):
            self.download()

    def test_checksums_reject_duplicate_traversal_and_conflicting_digests(self):
        for value in (('a'*64+'  ../file.zip\n').encode(),
                      ('a'*64+'  file.zip\n'+'b'*64+'  file.zip\n').encode()):
            with self.assertRaises(updates.UpdateError):
                updates._checksums(value)
        with self.assertRaisesRegex(updates.UpdateError,'不一致'):
            updates._expected(updates._asset(self.release['assets'][0],'v1.2.3'),
                              {self.release['assets'][0]['name']:'0'*64})

    def test_wrong_version_manifest_is_rejected_even_with_valid_digest(self):
        self.manifest['version']='9.9.9'
        payload=json.dumps(self.manifest).encode()
        for asset in self.release['assets']:
            if asset['name']=='release-manifest.json':
                asset['size']=len(payload)
                asset['digest']='sha256:'+hashlib.sha256(payload).hexdigest()
        self.payloads['release-manifest.json']=payload
        # No sums asset: API digests still authenticate the mismatched manifest.
        self.release['assets']=[a for a in self.release['assets'] if a['name']!='SHA256SUMS.txt']
        self.setup_opener()
        with self.assertRaisesRegex(updates.UpdateError,'清单'):
            self.download()

    def test_existing_destination_is_never_replaced(self):
        self.setup_opener()
        self.destination.mkdir()
        path=self.destination/self.zip_name
        path.write_bytes(b'user-owned-file')
        with self.assertRaisesRegex(updates.UpdateError,'同名'):
            self.download()
        self.assertEqual(path.read_bytes(),b'user-owned-file')

    def test_failed_final_publication_removes_only_our_new_files(self):
        self.setup_opener()
        self.destination.mkdir()
        (self.destination/'keep.txt').write_text('keep')
        real_copy=updates._copy_download
        calls=[]
        def failing_copy(source,target,length):
            calls.append(target)
            if len(calls)==3:
                raise OSError('disk full')
            return real_copy(source,target,length)
        with patch('update_github._copy_download',side_effect=failing_copy),self.assertRaises(updates.UpdateError):
            self.download()
        self.assertEqual([p.name for p in self.destination.iterdir()],['keep.txt'])

    def test_cancel_during_final_copy_removes_new_files_and_keeps_existing_files(self):
        self.setup_opener()
        self.destination.mkdir()
        (self.destination/'keep.txt').write_bytes(b'keep')
        state={'cancelled':False}
        original_copy=updates._copy_download
        def cancel_copy(source,output,cancelled):
            output.write(b'partial publication')
            state['cancelled']=True
            return original_copy(source,output,cancelled)
        with patch('update_github._copy_download',side_effect=cancel_copy),self.assertRaises(updates.UpdateCancelled):
            self.download(cancelled=lambda:state['cancelled'])
        self.assertEqual([p.name for p in self.destination.iterdir()],['keep.txt'])
        self.assertEqual((self.destination/'keep.txt').read_bytes(),b'keep')

    def test_cancel_during_socket_failure_is_reported_as_cancel_not_network_error(self):
        state={'cancelled':False}
        def fail_open(*args,**kwargs):
            state['cancelled']=True
            raise urllib.error.URLError('private socket details')
        fake=self.setup_opener()
        with patch.object(fake,'open',side_effect=fail_open),self.assertRaises(updates.UpdateCancelled):
            updates.check_latest(cancelled=lambda:state['cancelled'])

    def test_cancel_during_read_timeout_is_reported_as_cancel(self):
        state={'cancelled':False}
        url=updates.API_ROOT+'/releases/latest'
        class TimedOut(Response):
            def read(self,*args):
                state['cancelled']=True
                raise TimeoutError('private socket details')
        self.setup_opener(routes={url:[TimedOut(b'',url)]})
        with self.assertRaises(updates.UpdateCancelled):
            updates.check_latest(cancelled=lambda:state['cancelled'])

    def test_http_and_network_errors_never_echo_credentials_body_or_signed_url(self):
        url=updates.API_ROOT+'/releases/latest'
        for failure in (urllib.error.HTTPError(url,403,'explicit-secret signed-query',{},io.BytesIO(b'private body')),
                        urllib.error.URLError('explicit-secret signed-query')):
            self.setup_opener(routes={url:[failure]})
            with self.assertRaises(updates.UpdateError) as error:
                updates.check_latest()
            for secret in ('explicit-secret','signed-query','private body'):
                self.assertNotIn(secret,str(error.exception))

    def test_access_errors_are_actionable_and_never_report_no_update(self):
        url=updates.API_ROOT+'/releases/latest'
        for code,action in [(401,'本地更新包'),(403,'稍后重试'),(404,'尚未发布')]:
            with self.subTest(status=code):
                fake=self.setup_opener(routes={url:[urllib.error.HTTPError(
                    url,code,'private body',{},io.BytesIO(b'private body'))]})
                with self.assertRaises(updates.UpdateError) as error:
                    updates.check_latest(current_version='1.2.2')
                self.assertIn(str(code),str(error.exception))
                self.assertIn(action,str(error.exception))
                self.assertNotRegex(str(error.exception),'最新版本|登录|令牌|凭据|private body')
                self.assertEqual(len(fake.calls),1)

    def test_missing_asset_requires_recheck_and_cleans_staging(self):
        asset=next(a for a in self.release['assets'] if a['name']==self.zip_name)
        self.setup_opener(routes={asset['url']:[urllib.error.HTTPError(
            asset['url'],404,'Not Found',{},None)]})
        with self.assertRaisesRegex(updates.UpdateError,'重新检查更新'):
            self.download()
        self.assertEqual(list(self.destination.iterdir()),[])

if __name__=='__main__':
    unittest.main()
