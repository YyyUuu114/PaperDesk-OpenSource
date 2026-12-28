"""Exercise the production consent hooks without network access."""
import unittest
from unittest.mock import patch

import pymupdf
import tests_agent_sidebar as fixture
from PySide6.QtCore import QSettings
from ai_privacy import SendGuard, install_send_guard
from ocr import OCRError


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        trial = fixture.AgentSidebarTests()
        self.addCleanup(trial.doCleanups)
        trial.setUp()
        self.addCleanup(trial.tearDown)
        self.trial = trial
        self.window = trial.window
        install_send_guard(self.window)
        self.guard = self.window.send_guard
        self.modal = self.enterContext(patch('ai_privacy.choose_modal', return_value='cancel'))
        self.url = 'https://example.org/v1'

    def reopen(self):
        settings = QSettings(self.trial.settings.fileName(), QSettings.Format.IniFormat)
        with patch.object(self.window, '_ai_preferences_store', return_value=settings):
            return SendGuard(self.window)

    def test_remembers_only_confirmed_scope_and_storage_across_reopen(self):
        plan = dict(url=self.url, model='test-model', protocol='responses',
                    agent=dict(mode='page'), page=0)
        active = dict(kind='agent_chat', plan=plan, details={})
        with self.assertRaises(ValueError):
            self.guard.check(active)
        self.modal.return_value = 'ok'
        guard = self.reopen()
        guard.check(active)
        self.assertTrue(guard.storage())
        self.assertEqual(self.modal.call_count, 3)
        self.modal.reset_mock()
        guard = self.reopen()
        plan['page'] = 1
        guard.check(active)
        self.assertTrue(guard.storage())
        self.modal.assert_not_called()
        # All of these widen the scope, change its form or change the recipient.
        variants = [dict(url=self.url+'/alternative'), dict(model='another'),
                    dict(protocol='chat'), dict(agent=dict(mode='page_text')),
                    dict(agent=dict(mode='pdf')), dict(agent=dict(mode='markdown')),
                    dict(pdf_tools=dict(enabled=True))]
        for index, change in enumerate(variants, 1):
            guard.check(dict(active, plan={**plan, **change}))
            self.assertEqual(self.modal.call_count, index)
        data = self.trial.settings.fileName()
        with open(data, 'rb') as stream:
            recorded = stream.read()
        self.assertNotIn(b'test-model', recorded)
        self.assertNotIn(b'example.org', recorded)
        self.assertNotIn(b'Synthetic PDF', recorded)

    def test_book_excerpts_and_crop_are_distinct_from_text_tags(self):
        self.modal.return_value = 'ok'
        plan = dict(url=self.url, model='test', agent={})
        tags = [dict(kind='text', text='selected')]
        active = dict(kind='agent_chat', plan=plan, details=dict(tags=tags))
        self.guard.check(active)
        tags.append(dict(kind='text', text='more'))
        self.guard.check(active)
        self.modal.assert_called_once()
        plan['agent'] = dict(mode='regions', vision=True, reference_slot=0)
        self.guard.check(active)
        self.assertIn('裁图', self.modal.call_args.args[2])
        self.assertIn('整本 PDF', self.modal.call_args.args[2])
        del plan['agent']['reference_slot']
        self.guard.check(active)
        self.assertEqual(self.modal.call_count, 3)

    def test_review_and_reset_are_independent_of_stored_scopes(self):
        self.modal.return_value = 'ok'
        self.guard.authorize(self.url, 'test', 'selection')
        self.assertTrue(self.guard.storage())
        self.guard.review(True)
        guard = self.reopen()
        self.assertTrue(guard.always)
        guard.authorize(self.url, 'test', 'selection')
        self.assertEqual(self.modal.call_count, 3)
        guard.translation = (self.window.engine.doc, self.window.engine.revision, self.url, 'test')
        with patch('ai_privacy.notify'):
            guard.reset()
        self.assertIsNone(guard.translation)
        guard = self.reopen()
        self.assertTrue(guard.always)
        guard.review(False)
        guard.authorize(self.url, 'test', 'selection')
        self.assertTrue(guard.storage())
        self.assertEqual(self.modal.call_count, 5)

    def test_invalid_settings_and_changed_context_do_not_silently_authorize(self):
        self.modal.return_value = 'ok'
        self.guard.authorize(self.url, 'test', 'first')
        self.modal.return_value = 'cancel'
        with patch.object(self.guard.settings, 'status', return_value=QSettings.Status.FormatError):
            with self.assertRaises(ValueError):
                self.guard.authorize(self.url, 'test', 'first')
        def invalidate(*args, **kwargs):
            self.window._ai_epoch += 1
            return 'ok'
        self.modal.side_effect = invalidate
        with self.assertRaises(ValueError):
            self.guard.authorize(self.url, 'test', 'second')
        self.modal.side_effect = None
        with self.assertRaises(ValueError):
            self.reopen().authorize(self.url, 'test', 'second')
        self.assertEqual(self.modal.call_count, 4)

    def test_cancel_encrypted_attachment_before_worker(self):
        path = self.trial.folder/'protected.pdf'
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((32, 44), 'Synthetic')
            pdf.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw='owner', user_pw='reader')
        w = self.window
        w.engine.open(path, 'owner')
        w.refresh()
        chat = w._agent_controller()
        chat.bind(path)
        chat.set_temporary(True)
        w.ai_prompt.setPlainText('Review')
        w.agent_sidebar.set_attachment('pdf')
        self.modal.side_effect = ['ok', 'cancel']
        settings = ('https://api.openai.com/v1', 'gpt-6.1-terra', 'responses')
        with patch.object(w, 'ai_request_settings', return_value=settings), patch.object(
                w, 'agent_capabilities', return_value=dict(pdf=True, vision=True)), patch.object(
                w.ai_service, 'start') as start:
            w.send_btn.click()
            start.assert_not_called()
        self.assertEqual(self.modal.call_count, 2, self.trial.errors)
        self.assertIn('隐藏内容', self.modal.call_args_list[0].args[2])
        self.assertIn('解除加密', self.modal.call_args.args[2])
        self.assertEqual(w.ai_prompt.toPlainText(), 'Review')
        self.assertEqual(w.agent_sidebar.attachment, 'pdf')
        self.assertFalse(list(path.parent.glob('*.md')))
        self.assertEqual(chat.session.messages, [])

    def test_scope_recheck_and_no_ocr_on_denial(self):
        self.modal.side_effect = ['ok', 'cancel', 'cancel']
        for _ in range(2):
            self.guard.authorize(self.url, 'test', 'selection')
        self.guard.review(True)
        with self.assertRaises(ValueError):
            self.guard.authorize(self.url, 'test', 'selection')
        with self.assertRaises(OCRError):
            self.guard.ocr(self.url, 'test', 'formula')
        self.assertEqual(self.modal.call_count, 3)

    def test_parallel_scope_cannot_transfer(self):
        self.modal.return_value = 'ok'
        settings = (self.url, 'test', 'responses')
        with patch.object(self.window, 'ai_request_settings', return_value=settings):
            self.guard.parallel(settings, 'page')
        plan = dict(url=self.url, model='test')
        self.guard.check(dict(kind='parallel_translation', plan=plan))
        plan['model'] = 'other'
        with self.assertRaises(ValueError):
            self.guard.check(dict(kind='parallel_translation', plan=plan))

    def test_translation_confirmation_cannot_expand_to_a_new_page(self):
        w = self.window
        def append_page(*args, **kwargs):
            w.engine.mutate(lambda: w.engine.doc.new_page())
            return 'ok'
        self.modal.side_effect = append_page
        with patch('app.choose_modal', return_value='full'), patch.object(w.parallel, 'start') as start:
            w.toggle_parallel_reader()
            start.assert_not_called()
        self.modal.assert_called_once()
        self.assertIsNone(self.guard.translation)
        self.assertFalse(self.trial.service.calls)

    def test_storage_and_cache(self):
        self.assertFalse(self.window.confirm_chat_storage())
        self.modal.return_value = 'ok'
        self.assertTrue(self.window.confirm_chat_storage())
        self.assertTrue(self.window.confirm_chat_storage())
        self.assertEqual(self.modal.call_count, 2)
        tr = self.window.parallel.translation
        tr._scope = (self.window.engine.doc, 0, 'zh')
        tr.clear_cached_translations()
        self.assertIsNone(tr._scope)
