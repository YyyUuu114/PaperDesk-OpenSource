"""AI configuration/context regression tests: no network and no real secrets."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timedelta, timezone
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, QRect, QSettings, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QPushButton

import app as application
import api_credentials
import credential_store
from tests_ai_async_ui import FakeAiProcessService
from ai_pricing import pricing_for_model
from ai_session import ReadingSession, PROVIDERS, MODEL_OPTIONS, MODEL_CAPABILITIES
from ai_client import MAX_IMAGES, MAX_MESSAGES
from ai_reading import PAGE_EXPLANATION_LIMIT, PAGE_EXPLANATION_MAX_OUTPUT_TOKENS, READING_SYSTEM, TRANSLATION_MAX_OUTPUT_TOKENS


QT = QApplication.instance() or QApplication([])


def image_count(messages):
    return sum(1 for message in messages for part in (message.get("content") if isinstance(message.get("content"), list) else [])
               if part.get("type") == "image_url")


class AIUiTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        settings = QSettings(str(Path(folder) / 'ai.ini'), QSettings.Format.IniFormat)
        settings.setValue('config', json.dumps({'provider': PROVIDERS[0][1]}))
        self.enterContext(patch.object(application.MainWindow, '_ai_preferences_store', return_value=settings))
        self.keys = {PROVIDERS[0][1]: 'fixture-key'}
        self.enterContext(patch.object(application, 'has_key', side_effect=lambda url: url in self.keys))
        self.load = self.enterContext(patch.object(api_credentials, 'load_key',
                                                   side_effect=AssertionError('parent key access')))
        self.vault = self.enterContext(patch.object(credential_store, '_get_api',
                                                  side_effect=AssertionError('parent vault access')))
        self.edit = self.enterContext(patch.object(application, 'edit_api_key', return_value=False))
        self.delete = self.enterContext(patch.object(application, 'delete_key',
                                                     side_effect=lambda url: self.keys.pop(url, None) is not None))
        self.transport = Mock(side_effect=AssertionError('unexpected worker request'))
        self.enterContext(patch.object(application, 'AiProcessService', FakeAiProcessService))
        self.window = application.MainWindow()
        self.service = self.window.ai_service
        self.service.handler = self.fake_transport
        self.errors = []
        self.window.error = self.errors.append

    def fake_transport(self, plan):
        # Simulate the child's transport result without loading any credentials.
        if not self.keys.get(plan['url']):
            raise ValueError('请先添加 API 密钥。')
        return self.transport(plan)

    def tearDown(self):
        self.wait_for(lambda: not self.window.ai_busy)
        self.window.busy = False
        self.window.engine.dirty = False
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.load.assert_not_called()
        self.vault.assert_not_called()

    def wait_for(self, predicate):
        for _ in range(250):
            if predicate():
                return
            QTest.qWait(20)
        self.fail('Timed out waiting for the Qt reading workflow')

    def test_attachment_recognition_actions_do_not_send_or_start_cloud_ocr(self):
        from dataclasses import replace
        w = self.window
        w.engine.new()
        w.refresh()
        w.ai_prompt.setPlainText('请检查图片里的公式')
        sidebar = w.agent_sidebar
        sidebar.set_attachment('pdf')
        with patch.object(w, 'check_component', return_value=False) as component:
            sidebar.local_ocr_action.trigger()
            component.assert_called_once_with('windows_ocr')
        with patch.object(w.formulas, 'activate') as activate, patch.object(application, 'notify') as feedback:
            w.ocr_config = replace(w.ocr_config, backend='cloud')
            sidebar.local_formula_action.trigger()
            activate.assert_not_called()
            feedback.assert_called_once()
            w.ocr_config = replace(w.ocr_config, backend='local')
            sidebar.local_formula_action.trigger()
            activate.assert_called_once_with(region=True)
        self.assertEqual(w.ai_prompt.toPlainText(), '请检查图片里的公式')
        self.assertEqual(sidebar.attachment, 'pdf')
        self.transport.assert_not_called()
        w.ai_prompt.clear()

    def test_provider_switch_checks_status_without_loading_either_secret(self):
        window = self.window
        window.show_panel(1)
        self.assertEqual(window.api_key_status.text(), '密钥已配置')
        window.api_provider.setCurrentIndex(1)
        self.assertEqual(window.api_key_status.text(), '尚未添加密钥')
        self.assertEqual(window.ai_request_settings(), (PROVIDERS[1][1], PROVIDERS[1][2], PROVIDERS[1][3]))
        window.api_provider.setCurrentIndex(0)
        self.assertEqual(window.api_key_status.text(), '密钥已配置')
        self.assertNotIn('fixture-key', str(window.ai_ledger))
        self.load.assert_not_called()

    def test_compact_sidebar_keeps_actions_visible_at_narrow_short_sizes(self):
        window = self.window
        self._load_layout_fonts()
        window.setStyleSheet(application.STYLE)
        window.show()
        window.show_panel(1)
        window.agent_show([], True)
        for height in (700, 930):
            window.resize(1280, height)
            for width in (290, 350, 420):
                with self.subTest(width=width, height=height):
                    window.resizeDocks([window.dock], [width], Qt.Orientation.Horizontal)
                    QT.processEvents()
                    viewport = window.ai_panel_scroll.viewport()
                    content = window.ai_panel_scroll.widget()
                    self.assertEqual(window.ai_panel_scroll.horizontalScrollBar().maximum(), 0)
                    self.assertEqual(window.ai_panel_scroll.verticalScrollBar().maximum(), 0)
                    self.assertLess(window.ai_tabs.mapTo(content, QPoint()).y(), 125)
                    for control in (window.agent_sidebar.model_button, window.agent_sidebar.api_button, window.ai_prompt,
                                    window.send_btn, window.agent_sidebar.attachment_button,
                                    window.agent_sidebar.usage_button):
                        rect = QRect(control.mapTo(viewport, QPoint()), control.size())
                        self.assertTrue(viewport.rect().contains(rect), control.objectName() or str(type(control)))
                    self.assertGreaterEqual(window.chat_view.height(), 150)
                    self.assertEqual(window.top_chrome.width(), window.width())
        self.load.assert_not_called()

    def test_compact_settings_toggle_keeps_draft_and_exposes_advanced_controls(self):
        window = self.window
        self._load_layout_fonts()
        window.setStyleSheet(application.STYLE)
        window.resize(1280, 700)
        window.show()
        window.show_panel(1)
        window.resizeDocks([window.dock], [290], Qt.Orientation.Horizontal)
        window.ai_prompt.setPlainText('保留输入草稿')
        window.chat_view.setPlainText('已有整页解释')
        QT.processEvents()
        self.assertTrue(window.connection_scroll.isHidden())
        self.assertFalse(window.api_key_button.isVisible())
        window.agent_sidebar.api_settings_action.trigger()
        QT.processEvents()
        QTest.qWait(20)
        self.assertTrue(window.ai_settings_button.isChecked())
        self.assertTrue(window.api_key_button.isVisible())
        self.assertTrue(window.connection_options.isAncestorOf(window.ai_output_limit))
        for control in (window.ai_context_limit, window.ai_output_limit, window.ai_budget,
                        window.ai_cache, window.ai_manual_rates, window.ai_rates[-1]):
            top = control.mapTo(window.connection_options, QPoint()).y()
            window.connection_scroll.verticalScrollBar().setValue(top - 3)
            QT.processEvents()
            self.assertEqual(window.connection_scroll.horizontalScrollBar().maximum(), 0)
            viewport = window.connection_scroll.viewport()
            rect = QRect(control.mapTo(viewport, QPoint()), control.size())
            self.assertTrue(viewport.rect().contains(rect),
                            f'{control.accessibleName() or type(control).__name__}: {rect}, viewport {viewport.rect()}')
        window.ai_output_limit.setValue(512)
        window.agent_sidebar.api_settings_action.trigger()
        QT.processEvents()
        self.assertTrue(window.connection_scroll.isHidden())
        self.assertFalse(window.ai_settings_button.isChecked())
        self.assertEqual(window.ai_prompt.toPlainText(), '保留输入草稿')
        self.assertEqual(window.chat_view.toPlainText(), '已有整页解释')
        self.assertEqual(window.ai_output_limit.value(), 512)
        self.assertEqual(window.ai_output_limit.maximum(), PAGE_EXPLANATION_MAX_OUTPUT_TOKENS)
        self.load.assert_not_called()

    @staticmethod
    def _load_layout_fonts():
        # The Windows offscreen plugin does not enumerate system fonts. Match
        # the application smoke-test setup before measuring real text metrics.
        if 'Microsoft YaHei' not in QFontDatabase.families():
            for filename in ('msyh.ttc', 'msyhbd.ttc', 'segoeui.ttf'):
                path = os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts', filename)
                if os.path.isfile(path):
                    QFontDatabase.addApplicationFont(path)

    def test_official_endpoint_and_model_controls_cannot_accept_arbitrary_text(self):
        window = self.window
        self.assertEqual(window.api_provider.count(), 2)
        self.assertFalse(hasattr(window, "api_protocol"))
        for control in (window.api_url, window.api_model):
            self.assertIsInstance(control, QComboBox)
            self.assertFalse(control.isEditable())
            original = control.currentData()
            control.setEditText("http://127.0.0.1:8000/injected")
            control.setCurrentText("not a listed choice")
            self.assertEqual(control.currentData(), original)

    def test_programmatic_endpoint_or_model_injection_is_rejected(self):
        window = self.window
        original = window.api_url.currentData()
        for endpoint in ("https://different.invalid/v1", "http://127.0.0.1:8000/v1"):
            with self.subTest(endpoint=endpoint):
                window.api_url.setItemData(window.api_url.currentIndex(), endpoint)
                with self.assertRaises(ValueError):
                    window.ai_request_settings()
        window.api_url.setItemData(window.api_url.currentIndex(), original)
        window.api_model.addItem("Injected", "unknown-model-injected")
        window.api_model.setCurrentIndex(window.api_model.count()-1)
        with self.assertRaises(ValueError):
            window.ai_request_settings()

    def test_provider_updates_official_model_choices_and_bound_protocol(self):
        window = self.window
        for provider, specification in enumerate(PROVIDERS):
            window.api_provider.setCurrentIndex(provider)
            self.assertEqual(window.api_url.count(), len(PROVIDERS))
            self.assertEqual(window.api_url.currentData(), specification[1])
            self.assertEqual(window.api_url.currentText(), specification[1])
            self.assertEqual([window.api_model.itemData(index) for index in range(window.api_model.count())],
                             [model for label, model in MODEL_OPTIONS[provider]])
            self.assertEqual(window.ai_request_settings(), (specification[1], specification[2], specification[3]))

    def test_url_choice_switches_provider_and_credential_status(self):
        window = self.window
        window.show_panel(1)
        window.api_url.setCurrentIndex(window.api_url.findData(PROVIDERS[1][1]))
        self.assertEqual(window.api_provider.currentIndex(), 1)
        self.assertEqual(window.api_model.currentData(), PROVIDERS[1][2])
        self.assertEqual(window.api_key_status.text(), '尚未添加密钥')
        self.keys[PROVIDERS[1][1]] = 'fixture-deepseek'
        del self.keys[PROVIDERS[0][1]]
        window.api_url.setCurrentIndex(window.api_url.findData(PROVIDERS[0][1]))
        self.assertEqual(window.api_provider.currentIndex(), 0)
        self.assertEqual(window.api_key_status.text(), '尚未添加密钥')
        window.api_url.setCurrentIndex(window.api_url.findData(PROVIDERS[1][1]))
        self.assertEqual(window.api_key_status.text(), '密钥已配置')
        self.load.assert_not_called()

    def test_each_provider_remembers_model_manual_rates_and_native_budget_without_key(self):
        window = self.window
        selected = {}
        budgets = (.35, 2.25)
        for provider in range(len(PROVIDERS)):
            window.api_provider.setCurrentIndex(provider)
            self.assertEqual(window.ai_budget.value(), .50)
            window.api_model.setCurrentIndex(window.api_model.count()-1)
            selected[provider] = window.api_model.currentData()
            window.ai_budget.setValue(budgets[provider])
            window.ai_manual_rates.setChecked(True)
            window.ai_rates[0].setValue(provider + 4)
        for provider in range(len(PROVIDERS)):
            window.api_provider.setCurrentIndex(provider)
            self.assertEqual(window.api_model.currentData(), selected[provider])
            self.assertEqual(window.ai_rates[0].value(), provider + 4)
            self.assertEqual(window.ai_budget.value(), budgets[provider])
            self.assertEqual(window.ai_budget.suffix().strip(), ('USD', 'CNY')[provider])
            self.assertTrue(window.ai_manual_rates.isChecked())
        self.load.assert_not_called()

    def test_model_presets_show_applicable_fields_and_restore_after_manual_mode(self):
        window = self.window
        for provider, options in MODEL_OPTIONS.items():
            window.api_provider.setCurrentIndex(provider)
            for _, model in options:
                with self.subTest(model=model):
                    window.api_model.setCurrentIndex(window.api_model.findData(model))
                    preset = pricing_for_model(model)
                    self.assertFalse(window.ai_manual_rates.isChecked())
                    self.assertIn(preset.checked_on, window.ai_pricing_label.text())
                    self.assertIn(preset.currency, window.ai_pricing_label.text())
                    self.assertEqual(window.ai_pricing_label.toolTip(), preset.source_url)
                    for expected, field, cell in zip(preset.rates, window.ai_rates, window.ai_rate_cells):
                        self.assertEqual(cell.isHidden(), expected is None)
                        if expected is not None:
                            self.assertEqual(field.value(), expected)
                            self.assertTrue(field.isReadOnly())
        window.ai_manual_rates.setChecked(True)
        self.assertFalse(window.ai_rates[0].isReadOnly())
        self.assertFalse(window.ai_deepseek_auto.isEnabled())
        window.ai_rates[0].setValue(77.)
        window.api_model.setCurrentIndex(0)
        self.assertFalse(window.ai_manual_rates.isChecked())
        self.assertEqual(window.ai_rates[0].value(), 2.)
        window.api_model.setCurrentIndex(window.api_model.count() - 1)
        self.assertTrue(window.ai_manual_rates.isChecked())
        self.assertEqual(window.ai_rates[0].value(), 77.)
        window.ai_manual_rates.setChecked(False)
        self.assertEqual(window.ai_rates[0].value(), 9.)
        self.assertTrue(window.ai_deepseek_auto.isEnabled())
        self.load.assert_not_called()

    def test_model_change_clears_reading_history_but_keeps_provider_key(self):
        window = self.window
        provider = next(index for index, models in MODEL_OPTIONS.items() if len(models) > 1)
        window.api_provider.setCurrentIndex(provider)
        window.api_model.setCurrentIndex(0)
        window.show_panel(1)
        _, pending, _ = window.reading_session.prepare("system", "context", "question")
        window.reading_session.commit(pending, "answer")
        window.say('本页解释', 'answer')
        window.api_model.setCurrentIndex(1)
        self.assertEqual(window.api_key_status.text(), "密钥已配置")
        self.load.assert_not_called()
        self.assertEqual(window.reading_session.turns, [])
        self.assertEqual(window.chat_view.toPlainText(), '')

    def test_every_listed_model_has_a_budget_preflight_estimate(self):
        window = self.window
        for provider, models in MODEL_OPTIONS.items():
            window.api_provider.setCurrentIndex(provider)
            window.ai_budget.setValue(100)
            for label, model in models:
                with self.subTest(model=model):
                    window.api_model.setCurrentIndex(window.api_model.findData(model))
                    result = window.preflight_ai([{"role":"user","content":"hello"}], model, 256,
                                                 window.api_url.currentData())
                    self.assertIsNotNone(result["estimate"])
                    self.assertGreaterEqual(result["estimate"], 0)
                    self.assertEqual(result['currency'], ('USD', 'CNY')[provider])
                    self.assertIsNone(result['rates'])

    def test_text_only_pro_cannot_explain_page_but_can_translate_selection(self):
        window = self.window
        provider, model = next((provider, model) for provider, options in MODEL_OPTIONS.items()
                               for label, model in options if "pro" in model.lower()
                               and not MODEL_CAPABILITIES[model]["vision"])
        window.api_provider.setCurrentIndex(provider)
        window.api_model.setCurrentIndex(window.api_model.findData(model))
        window.engine.new()
        window.refresh()
        with patch.object(window.engine, "render") as render:
            window.send_ai()
            self.assertFalse(render.called)
        self.assertIsNone(self.service.plan)
        self.assertEqual(self.service.calls, [])
        self.assertIn('仅支持文字', window.status.text())
        self.errors.clear()
        self.service.handler = lambda _: {
            "content":json.dumps({"basic":"电压","context":"此处指电势差。"}),
            "usage":{"input_tokens":1,"output_tokens":1}}
        window.translate_with_ai({"text":"voltage","paragraph":"The voltage is stable."})
        self.wait_for(lambda: not window.ai_busy)
        self.assertFalse(self.errors)
        call, = self.service.calls
        self.assertEqual(call['model'], model)
        self.assertNotIn('tools', call)
        self.assertEqual(image_count(call['messages']),0)

    def test_missing_key_worker_preserves_page_question_and_never_calls_transport(self):
        window = self.window
        self.keys.clear()
        window.engine.new()
        window.refresh()
        window.ai_prompt.setPlainText('保留这条问题')
        window.send_ai()
        self.wait_for(lambda: not window.ai_busy)
        self.transport.assert_not_called()
        self.assertEqual(len(self.service.calls), 1)
        self.load.assert_not_called()
        self.assertIn('请先添加', window.status.text())
        self.assertEqual(window.ai_prompt.toPlainText(), '保留这条问题')
        self.assertIn('请先添加', window.chat_view.toPlainText())

    def test_budget_rejection_happens_before_loading_key_for_any_entry_point(self):
        window = self.window
        window.engine.new()
        window.refresh()
        window.ai_budget.setValue(.01)
        window.ai_manual_rates.setChecked(True)
        for rate in window.ai_rates:
            rate.setValue(1000)
        window.test_ai_connection()
        self.wait_for(lambda: not window.ai_busy)
        window.translate_with_ai({'text': 'voltage', 'paragraph': 'Page text'})
        self.wait_for(lambda: not window.ai_busy)
        window.send_ai()
        self.wait_for(lambda: not window.ai_busy)
        self.assertIn('额度', window.status.text())
        self.assertIsNone(self.service.plan)
        self.assertEqual(self.service.calls, [])
        self.load.assert_not_called()
        self.transport.assert_not_called()

    def test_connection_test_never_sends_document_selection_or_history(self):
        window = self.window
        window.engine.new()
        window.refresh()
        window.engine.doc[0].insert_text((30, 60), "PRIVATE PDF SENTINEL")
        window.selection = {"text": "PRIVATE SELECTION SENTINEL"}
        window._last_selected_text = "PRIVATE SELECTION SENTINEL"
        _, pending, _ = window.reading_session.prepare('system', '', 'PRIVATE HISTORY SENTINEL')
        window.reading_session.commit(pending, 'answer')
        self.transport.return_value = {"content": "OK", "usage": {"input_tokens": 1, "output_tokens": 1}}
        self.transport.side_effect = None
        window.test_ai_connection()
        self.wait_for(lambda: not window.ai_busy)
        self.assertFalse(self.errors)
        call, = self.service.calls
        self.transport.assert_called_once()
        self.assertEqual(call['messages'], [{"role": "user", "content": "Reply with OK only."}])
        self.assertNotIn('tools', call)
        self.assertIsNone(call['source'])
        self.assertIsNone(call['image_slot'])
        self.assertEqual(call['output_limit'], 256)
        self.assertIn('本次估算 0.000006 USD', window.chat_view.toPlainText())

    def test_saved_key_actions_are_explicit_and_scoped_to_current_url(self):
        window = self.window
        window.show()
        window.show_panel(1)
        window.api_provider.setCurrentIndex(1)
        url = PROVIDERS[1][1]
        self.assertFalse(hasattr(window, 'api_key'))
        self.assertEqual(window.api_key_button.text(), '添加密钥')

        def save(_parent, endpoint, *, configured):
            self.assertFalse(configured)
            self.keys[endpoint] = 'fixture-deepseek'
            return True

        self.edit.side_effect = save
        QTest.mouseClick(window.api_key_button, Qt.MouseButton.LeftButton)
        self.edit.assert_called_once_with(window, url, configured=False)
        self.assertEqual(window.api_key_status.text(), '密钥已配置')
        self.assertEqual(window.api_key_button.text(), '更换密钥')
        QTest.mouseClick(window.api_delete_key_button, Qt.MouseButton.LeftButton)
        self.delete.assert_called_once_with(url)
        self.assertEqual(window.api_key_status.text(), '尚未添加密钥')
        self.assertIn(PROVIDERS[0][1], self.keys)
        self.load.assert_not_called()

    def test_disabling_image_context_clears_old_image_and_selection_history(self):
        window = self.window
        _, pending, _ = window.reading_session.prepare("system", "context", "question", selected="private selection",
            page_key=(1, 2, 3), image_supplier=lambda: "data:image/png;base64,PRIVATE", limit=32000)
        window.reading_session.commit(pending, "answer")
        window.say('本页解释', 'answer')
        window.include_image.setChecked(False)
        self.assertEqual(window.reading_session.turns, [])
        self.assertEqual(window.chat_view.toPlainText(), '')

    def test_unknown_usage_blocks_next_budgeted_request(self):
        window = self.window
        url, model = window.api_url.currentData(), window.api_model.currentData()
        context = window.preflight_ai([], model, 256, url)
        fee = window.record_ai_usage({'content': 'answer'}, context)
        self.assertEqual(fee, '本次费用未知（USD）')
        self.assertIn('累计费用未知（USD）', window.ai_usage_label.text())
        with self.assertRaisesRegex(ValueError, "用量"):
            window.preflight_ai([{"role": "user", "content": "hello"}], model, 256, url)

    def test_equivalent_endpoint_cannot_reset_unknown_usage_budget_guard(self):
        window = self.window
        url, model = window.api_url.currentData(), window.api_model.currentData()
        context = window.preflight_ai([], model, 256, url)
        window.record_ai_usage({'content': 'answer'}, context)
        with self.assertRaises(ValueError):
            window.preflight_ai([{"role": "user", "content": "hello"}], model, 256, url + "/")

    def test_custom_price_is_used_in_budget_preflight_for_known_model(self):
        window = self.window
        window.ai_budget.setValue(.5)
        window.ai_manual_rates.setChecked(True)
        for rate in window.ai_rates:
            rate.setValue(1000)
        with self.assertRaisesRegex(ValueError, "额度"):
            window.preflight_ai([{"role": "user", "content": "x" * 1000}], window.api_model.currentData(), 256, window.api_url.currentData())

    def test_transport_timestamps_drive_cny_fee_and_preserve_currency_isolation(self):
        window = self.window
        window.api_provider.setCurrentIndex(1)
        deepseek = PROVIDERS[1][1]
        self.keys[deepseek] = 'fixture-deepseek'
        start = datetime(2026, 11, 11, 12, tzinfo=timezone(timedelta(hours=8))).timestamp()
        self.transport.side_effect = None
        self.transport.return_value = {'content': 'OK', 'started_at': start, 'finished_at': start + 20,
                                      'usage': {'prompt_tokens': 1000, 'completion_tokens': 100,
                                                           'prompt_cache_hit_tokens': 200,
                                                           'prompt_cache_miss_tokens': 800}}
        window.test_ai_connection()
        self.wait_for(lambda: not window.ai_busy)
        self.transport.assert_called_once()
        self.assertEqual(self.transport.call_args.args[0]['protocol'], 'chat')
        self.assertIn('本次估算 0.001204 CNY（公开空闲价）', window.chat_view.toPlainText())
        self.assertIn('累计估算 0.001204 CNY', window.ai_usage_label.text())
        window.ai_deepseek_auto.setChecked(False)
        window.test_ai_connection()
        self.wait_for(lambda: not window.ai_busy)
        self.assertEqual(self.transport.call_count, 2)
        self.assertIn('本次估算 0.002408 CNY（公开高峰价）', window.chat_view.toPlainText())
        self.assertIn('累计估算 0.003612 CNY', window.ai_usage_label.text())
        self.load.assert_not_called()
        window.api_provider.setCurrentIndex(0)
        self.assertEqual(window.ai_usage_label.text(), '尚无用量 · USD')
        window.api_provider.setCurrentIndex(1)
        self.assertFalse(window.ai_deepseek_auto.isChecked())
        self.assertIn('累计估算 0.003612 CNY', window.ai_usage_label.text())

    def test_small_positive_fee_and_unknown_usage_have_distinct_labels(self):
        window = self.window
        url, model = window.api_url.currentData(), window.api_model.currentData()
        context = window.preflight_ai([], model, 256, url)
        result = {'usage': {'input_tokens': 1, 'output_tokens': 0, 'input_tokens_details': {'cached_tokens': 1}}}
        self.assertIn('低于 0.000001 USD', window.record_ai_usage(result, context))
        self.assertIn('累计估算 低于 0.000001 USD', window.ai_usage_label.text())
        invalid = {'usage': {'input_tokens': '<b>invalid</b>', 'output_tokens': 1}}
        self.assertEqual(window.record_ai_usage(invalid, context), '本次费用未知（USD）')
        self.assertIn('另有未知费用', window.ai_usage_label.text())
        self.assertNotIn('invalid', window.ai_usage_label.text())

    def test_timeout_unknown_usage_flag_blocks_next_request(self):
        window = self.window
        self.service.auto_result = False
        window.test_ai_connection()
        self.wait_for(lambda: self.service.submitted)
        self.service.finish(status='timeout', error='dummy timeout', usage_unknown=True)
        self.assertFalse(window.ai_busy)
        with self.assertRaisesRegex(ValueError, '用量'):
            window.preflight_ai([], window.api_model.currentData(), 256, window.api_url.currentData())

    def test_validation_or_unauthorized_failure_does_not_lock_budget(self):
        window = self.window
        self.service.auto_result = False
        window.test_ai_connection()
        self.wait_for(lambda: self.service.submitted)
        self.service.finish(status='error', error='dummy unauthorized', usage_unknown=False)
        self.assertFalse(window.ai_busy)
        self.assertIsNotNone(window.preflight_ai([], window.api_model.currentData(), 256, window.api_url.currentData()))

    def test_ai_translation_sends_full_paragraph_without_tools_or_document_edit(self):
        window = self.window
        window.engine.new()
        window.refresh()
        before = window.engine.doc.tobytes(no_new_id=True)
        revision = window.engine.revision
        self.transport.side_effect = None
        self.transport.return_value = {"content": json.dumps({"basic":"电压", "context":"此处指电势差。"}),
                    "usage":{"input_tokens":1,"output_tokens":1},
                    "tool_calls":[{"function":{"name":"delete_pages","arguments":"{}"}}]}
        paragraph = "The voltage remains stable. Full paragraph context."
        window.translate_with_ai({"text":"voltage","paragraph":paragraph})
        self.wait_for(lambda: not window.ai_busy)
        self.assertFalse(self.errors)
        call, = self.service.calls
        self.transport.assert_called_once()
        self.assertNotIn('tools', call)
        self.assertEqual(call['output_limit'],TRANSLATION_MAX_OUTPUT_TOKENS)
        self.assertIn(paragraph,str(call['messages']))
        self.assertEqual(window.engine.revision,revision)
        self.assertEqual(window.engine.doc.tobytes(no_new_id=True),before)

    def test_page_reading_ignores_model_tool_calls_and_caps_visible_explanation(self):
        window = self.window
        window.engine.new()
        window.refresh()
        revision = window.engine.revision
        execute = Mock()
        window.execute_tool = execute
        self.service.handler = lambda plan: {'content': '解释'*1000,
            'usage': {'input_tokens': 1, 'output_tokens': 1},
            'tool_calls': [{'function': {'name': 'delete_pages', 'arguments': '{}'}}]}
        window.send_ai()
        self.wait_for(lambda: not window.ai_busy)
        self.assertFalse(execute.called)
        self.assertEqual(window.engine.revision, revision)
        self.assertTrue(any(len(line) == PAGE_EXPLANATION_LIMIT for line in window.chat_view.toPlainText().splitlines()))

    def test_real_qt_reading_entry_points_have_separate_history_and_limits(self):
        window = self.window
        window.engine.new()
        window.refresh()
        page = window.engine.doc[0]
        page.insert_text((60, 90), 'Voltage is the electrical potential difference.', fontsize=18)
        window.show()
        window.refresh()
        window.show_panel(1)
        revision = window.engine.revision
        def mock_response(plan):
            self.assertEqual(plan['protocol'], 'responses')
            self.assertEqual(plan['url'], PROVIDERS[0][1])
            content = ('{"basic":"基本电压","context":"语境电势差"}' if plan['output_limit'] == TRANSLATION_MAX_OUTPUT_TOKENS
                       else 'PAGE ANSWER')
            return {'content': content, 'usage': {'input_tokens': 1, 'output_tokens': 1},
                    'tool_calls': [{'function': {'name': 'delete_pages', 'arguments': '{}'}}]}

        def translate():
            viewport = window.view.viewport()
            start = window.view.mapFromScene(QPointF(60, 85))
            end = window.view.mapFromScene(QPointF(126, 85))
            QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=start)
            QTest.mouseMove(viewport, end, 20)
            QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=end)
            selection = window.view._original_selection
            action = next(button for button in selection.toolbar.widget().findChildren(QPushButton)
                          if button.accessibleName() == 'AI 释义')
            position = selection.toolbar.mapToScene(QPointF(action.geometry().center()))
            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=window.view.mapFromScene(position))
            self.wait_for(lambda: not window.ai_busy)
            popup = next(popup for popup in window.findChildren(application.TranslationPopup) if popup.isVisible())
            self.assertIn('基本电压', popup.basic_view.toPlainText())
            self.assertIn('本次估算 0.000006 USD', popup.fee_label.text())
            popup.close()
            QTest.qWait(20)

        self.wait_for(lambda: window.view.render_count > 0)
        self.transport.side_effect = mock_response
        translate()
        self.assertFalse(window.reading_session.turns)
        window.ai_prompt.setPlainText('Explain the formula')
        self.assertNotIn('解释当前页', [a.text() for a in window.agent_sidebar.attachment_menu.actions()])
        window.send_ai()
        self.wait_for(lambda: not window.ai_busy)
        self.assertEqual(len(window.reading_session.turns), 1)
        translate()

        self.assertFalse(self.errors)
        self.load.assert_not_called()
        calls = self.service.calls
        self.assertEqual(self.transport.call_count, 3)
        self.assertEqual([call['output_limit'] for call in calls], [TRANSLATION_MAX_OUTPUT_TOKENS,
                         PAGE_EXPLANATION_MAX_OUTPUT_TOKENS, TRANSLATION_MAX_OUTPUT_TOKENS])
        self.assertTrue(all(call['messages'][0]['content'] == READING_SYSTEM and 'tools' not in call
                            for call in calls))
        self.assertEqual([image_count(call['messages']) for call in calls], [0, 1, 0])
        self.assertIn('Voltage is the electrical potential difference.', str(calls[0]['messages']))
        self.assertNotIn('PAGE ANSWER', str(calls[2]['messages']))
        self.assertNotIn('基本电压', str(calls[1]['messages']))
        self.assertNotIn('坐标', str(calls[1]['messages'][1]['content'][0]))
        self.assertIn('基本电压', window.translation_history.toPlainText())
        self.assertIn('PAGE ANSWER', window.chat_view.toPlainText())
        self.assertIn('本次估算 0.000006 USD', window.translation_history.toPlainText())
        self.assertIn('本次估算 0.000006 USD', window.chat_view.toPlainText())
        self.assertNotIn('本次估算', str(window.reading_session.turns))
        self.assertEqual(window.engine.revision, revision)
        window.clear_chat()
        self.assertIn('基本电压', window.translation_history.toPlainText())


class ReadingContextTests(unittest.TestCase):
    def test_same_page_history_contains_one_image_and_reuses_supplier(self):
        session = ReadingSession()
        supplier = Mock(return_value="data:image/png;base64,dummy")
        _, pending, _ = session.prepare("system", "page context", "first question", page_key=(1, 2, 3), image_supplier=supplier)
        session.commit(pending, "first answer")
        messages, pending, dropped = session.prepare("system", "page context", "second question", page_key=(1, 2, 3), image_supplier=supplier)
        self.assertEqual(supplier.call_count, 1)
        self.assertEqual(image_count(messages), 1)
        self.assertEqual(dropped, 0)
        self.assertIn("first answer", str(messages))

    def test_image_history_is_evicted_before_transport_image_limit(self):
        session = ReadingSession()
        for page in range(MAX_IMAGES + 2):
            messages, pending, _ = session.prepare("system", "context", "question", page_key=(1, 1, page),
                image_supplier=lambda: "data:image/png;base64,dummy", limit=128000)
            self.assertLessEqual(image_count(messages), MAX_IMAGES)
            session.commit(pending, "answer")

    def test_short_turn_history_is_evicted_before_transport_message_limit(self):
        session = ReadingSession()
        for _ in range(MAX_MESSAGES):
            messages, pending, _ = session.prepare("system", "context", "q", limit=128000)
            self.assertLessEqual(len(messages), MAX_MESSAGES)
            session.commit(pending, "a")


if __name__ == "__main__":
    unittest.main()
