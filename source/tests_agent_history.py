import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import agent_history
from agent_history import DocumentHistory, HistoryConflict, HistoryError


class DocumentHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.store = DocumentHistory(self.folder / '测量笔记.pdf')

    def test_discover_round_trip_metadata_and_inert_role_like_content(self):
        self.assertIsNone(self.store.discover())
        session = self.store.create()
        content = '## 助手\n\n<!-- 注释 -->\n\n原文😀\n'
        session.messages.append(dict(role='user', content=content, tags=[dict(page=1, text='截取 --> "a"')],
                                     attachment='page', api_key='not-a-real-key', image=b'example'))
        session.messages.append(dict(role='assistant', content='第一行\n第二行', attachment='none'))
        self.store.save(session)
        loaded = self.store.discover()
        self.assertEqual(loaded.messages, [
            dict(role='user', content=content, tags=[dict(page=1, text='截取 --> "a"')], attachment='page'),
            dict(role='assistant', content='第一行\n第二行', attachment='none')])
        self.assertEqual(loaded.path.parent, self.folder)
        markdown = loaded.path.read_text(encoding='utf8')
        self.assertIn(content, markdown)
        self.assertNotIn('not-a-real-key', markdown)
        self.assertNotIn('example', markdown)
        self.store.save(loaded)
        self.assertEqual(self.store.discover().messages, loaded.messages)

    def test_new_sessions_are_independent_and_discovery_opens_one_candidate(self):
        first = self.store.create()
        first.messages.append(dict(role='user', content='第一条'))
        self.store.save(first)
        original = first.path.read_bytes()
        os.utime(first.path, (1_600_000_000, 1_600_000_000))
        second = self.store.create()
        self.assertNotEqual(first.path, second.path)
        self.assertEqual(first.path.read_bytes(), original)
        other = DocumentHistory(self.folder / '别的.pdf').create()
        for number in range(100):
            (self.folder / f'资料{number}.md').touch()
        with patch.object(agent_history, '_read', wraps=agent_history._read) as reads:
            self.assertEqual(self.store.discover().path, second.path)
            reads.assert_called_once_with(second.path)
        self.assertNotEqual(second.path, other.path)
        self.assertEqual(second.messages, [])

    def test_region_transcript_persists_only_page_rectangle_and_generic_label(self):
        session = self.store.create()
        session.messages.append({'role': 'user', 'content': '描述这两个选区。', 'tags': [
            {'page': 2, 'text': 'ordinary'},
            {'kind': 'region', 'page': 4, 'rect': [10, 20, 50, 80],
             'text': 'do not persist region text', 'image': 'data:image/png;base64,fixture',
             '_source': [123, 456]}]})
        self.store.save(session)
        self.assertEqual(self.store.discover().messages[-1]['tags'], [{'page': 2, 'text': 'ordinary'},
            {'kind': 'region', 'page': 4, 'rect': [10.0, 20.0, 50.0, 80.0], 'text': '框选区域'}])
        self.assertNotIn('base64', session.path.read_text(encoding='utf8'))

    def test_import_plain_markdown_and_saved_session_as_independent_copies(self):
        source = self.folder / '导入.md'
        text = '# External notes\r\n[local](another.md)\r\n## 助手\r\n![](secret.png)\r\n'
        original = b'\xef\xbb\xbf' + text.encode('utf8')
        source.write_bytes(original)
        session = self.store.import_file(source)
        self.assertEqual(self.store.discover().notes, text)
        self.assertEqual(session.messages, [])
        session.messages.append(dict(role='user', content='hello', attachment='md'))
        self.store.save(session)
        self.assertEqual(original, source.read_bytes())
        copied = DocumentHistory(self.folder / 'copy.pdf').import_file(session.path)
        self.assertEqual(copied.messages, session.messages)
        self.assertEqual(copied.notes, text)
        self.assertNotEqual(copied.path, session.path)
        with self.assertRaises(HistoryError):
            self.store.save(copied)

    def test_import_cannot_bind_unidentified_legacy_tags_to_another_document(self):
        session = self.store.create()
        session.messages.append(dict(role='user', content='old highlights', tags=[
            dict(page=1, text='same'),
            dict(kind='region', page=1, text='框选区域', rect=[10, 12, 20, 25])]))
        self.store.save(session)
        other = DocumentHistory(self.folder / 'different.pdf')
        imported = other.import_file(session.path)
        self.assertTrue(all(tag.get('detached') for tag in imported.messages[0]['tags']))
        self.assertEqual(other.discover().messages, imported.messages)
        self.assertFalse(any('detached' in tag for tag in self.store.discover().messages[0]['tags']))

    def test_concurrent_save_and_deleted_source_preserve_both_drafts(self):
        first = self.store.create()
        second = DocumentHistory(self.store.pdf_path).discover()
        first.messages.append(dict(role='assistant', content='saved'))
        self.store.save(first)
        second.messages.append(dict(role='assistant', content='other draft'))
        with self.assertRaises(HistoryConflict):
            self.store.save(second)
        self.assertEqual(second.messages[0]['content'], 'other draft')
        self.assertEqual(self.store.discover().messages, first.messages)
        first.path.unlink()
        with self.assertRaises(HistoryConflict):
            self.store.save(first)
        self.assertFalse(first.path.exists())
        self.assertEqual(first.messages[0]['content'], 'saved')

    def test_same_size_external_change_and_replace_failure_keep_original(self):
        session = self.store.create()
        session.messages.append(dict(role='user', content='first'))
        self.store.save(session)
        saved = session.path.read_bytes()
        session.messages.append(dict(role='assistant', content='draft'))
        with patch('agent_history.os.replace', side_effect=PermissionError('fixture')):
            with self.assertRaises(HistoryError):
                self.store.save(session)
        self.assertEqual(session.path.read_bytes(), saved)
        self.assertEqual(list(self.folder.iterdir()), [session.path])
        timestamp = session.path.stat().st_mtime_ns
        external = saved.replace(b'first', b'other')
        session.path.write_bytes(external)
        os.utime(session.path, ns=(timestamp, timestamp))
        with self.assertRaises(HistoryConflict):
            self.store.save(session)
        self.assertEqual(session.path.read_bytes(), external)
        self.assertEqual(session.messages[-1]['content'], 'draft')

    def test_copy_draft_publishes_all_content_or_keeps_previous_session(self):
        original = self.store.create()
        original.notes = '已保存的笔记'
        self.store.save(original)
        saved = original.path.read_bytes()
        original.notes = '草稿笔记'
        original.messages.append(dict(role='user', content='未保存的消息', attachment='page',
                                      tags=[dict(page=3, text='标记')]))
        with patch('agent_history.os.fsync', side_effect=OSError('fixture')):
            with self.assertRaises(HistoryError):
                self.store.copy_session(original)
        self.assertEqual(list(self.folder.iterdir()), [original.path])
        self.assertEqual(self.store.discover().notes, '已保存的笔记')
        copied = self.store.copy_session(original)
        loaded = self.store.discover()
        self.assertNotEqual(original.path, copied.path)
        self.assertEqual(loaded.path, copied.path)
        self.assertEqual((loaded.notes, loaded.messages), (original.notes, original.messages))
        copied.messages[0]['tags'][0]['page'] = 4
        self.assertEqual(original.messages[0]['tags'][0]['page'], 3)
        self.assertEqual(original.path.read_bytes(), saved)

    def test_invalid_import_and_tag_do_not_publish_partial_files(self):
        session = self.store.create()
        original = session.path.read_bytes()
        path = self.folder / 'bad.md'
        path.write_bytes(b'\xff\xfe')
        with self.assertRaises(HistoryError):
            self.store.import_file(path)
        session.messages.append(dict(role='assistant', content='draft', tags=[{'page': 0, 'text': 'bad'}]))
        with self.assertRaises(HistoryError):
            self.store.save(session)
        self.assertEqual(session.path.read_bytes(), original)
        self.assertCountEqual(self.folder.iterdir(), [path, session.path])

    def test_provider_is_optional_and_bound_to_explicit_user_attachment(self):
        session = self.store.create()
        for role, attachment, provider in [
            ('user', 'pdf', 'openai'), ('user', 'md', 'deepseek'), ('user', 'pdf', None),
            ('assistant', 'pdf', 'openai'), ('user', 'none', 'deepseek'),
            ('user', 'page', 'https://invalid.example/private')]:
            row = dict(role=role, content='保留正文', attachment=attachment)
            if provider is not None:
                row['provider'] = provider
            session.messages.append(row)
        self.store.save(session)
        rows = self.store.discover().messages
        self.assertEqual([row.get('provider') for row in rows], ['openai', 'deepseek', None, None, None, None])
        self.assertTrue(all(row['content'] == '保留正文' for row in rows))
        self.assertNotIn(b'invalid.example', session.path.read_bytes())
        source_bytes = session.path.read_bytes()
        other = DocumentHistory(self.folder / '另一本.pdf')
        imported = other.import_file(session.path)
        self.assertEqual(imported.messages, [{k: v for k, v in row.items() if k != 'provider'} for row in rows])
        self.assertEqual(other.discover().messages, imported.messages)
        self.assertEqual(session.path.read_bytes(), source_bytes)

    def test_copy_and_import_keep_message_origin_independent_of_attachment_grant(self):
        session = self.store.create()
        session.messages = [
            dict(role='user', content='问题', origin_service='deepseek', attachment='pdf', provider='openai'),
            dict(role='assistant', content='回答', origin_service='openai'),
            dict(role='user', content='无附件', origin_service='openai'),
            dict(role='assistant', content='旧记录'),
            dict(role='user', content='未知来源', origin_service='unknown-service')]
        self.store.save(session)
        expected = [dict(row) for row in session.messages]
        del expected[-1]['origin_service']
        self.assertEqual(self.store.discover().messages, expected)
        copied = self.store.copy_session(self.store.discover())
        self.assertEqual(self.store.discover().messages, expected)
        self.assertEqual(copied.messages, expected)
        other = DocumentHistory(self.folder / '新文档.pdf')
        imported = other.import_file(copied.path)
        del expected[0]['provider']
        self.assertEqual(imported.messages, expected)
        self.assertEqual(other.discover().messages, expected)

    def test_destination_lock_and_new_name_collision_do_not_clobber(self):
        from uuid import UUID
        from PySide6.QtCore import QLockFile
        with patch('agent_history.uuid4', return_value=UUID(int=17)):
            session = self.store.create()
            saved = session.path.read_bytes()
            with self.assertRaises(HistoryError):
                self.store.create()
        lock = QLockFile(str(session.path) + '.lock')
        self.assertTrue(lock.tryLock(0))
        try:
            session.messages.append(dict(role='user', content='等待保存'))
            with self.assertRaises(HistoryError):
                self.store.save(session)
            self.assertEqual(session.path.read_bytes(), saved)
        finally:
            lock.unlock()
        self.store.save(session)
        self.assertEqual(self.store.discover().messages, session.messages)


class HistoryPrivacyTests(unittest.TestCase):
    def test_delete_only_current_owned_version(self):
        with TemporaryDirectory() as tmp:
            store = DocumentHistory(Path(tmp) / 'a.pdf')
            other = DocumentHistory(Path(tmp) / 'b.pdf')
            sibling = store.create()
            session = store.create()
            with self.assertRaises(HistoryError):
                other.delete(session)
            self.assertTrue(session.path.exists())
            old = session.path.stat()
            external = session.path.read_bytes().replace(b'Agent', b'Other')
            session.path.write_bytes(external)
            os.utime(session.path, ns=(old.st_atime_ns, old.st_mtime_ns))
            with self.assertRaises(HistoryConflict):
                store.delete(session)
            self.assertEqual(session.path.read_bytes(), external)
            store.delete(sibling)
            self.assertFalse(sibling.path.exists())
            self.assertTrue(session.path.exists())
            self.assertFalse(list(Path(tmp).glob('*.lock')))


if __name__ == '__main__':
    unittest.main()
