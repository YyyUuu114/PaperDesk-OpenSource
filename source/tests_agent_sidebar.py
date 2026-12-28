"""Qt Agent integration tests with a temporary settings store and a simulated worker."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QAbstractAnimation, QEvent, QObject, QPoint, QRect, QSettings, Qt, QTimer
from PySide6.QtGui import QColor, QFontDatabase
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QFrame, QPushButton, QStyle, QStyleOptionButton, QToolButton
import pymupdf

import app
from agent_history import DocumentHistory
from tests_ai_async_ui import FakeAiProcessService, IMAGE, QT


class AgentSidebarTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.folder = Path(folder)
        self.settings = QSettings(str(Path(folder) / 'settings.ini'), QSettings.Format.IniFormat)
        self.enterContext(patch.object(app.MainWindow, '_ai_preferences_store', return_value=self.settings))
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.enterContext(patch.object(app, 'AiProcessService', FakeAiProcessService))
        self.enterContext(patch('agent_sidebar.motion_enabled', return_value=False))
        self.window = app.MainWindow()
        self.errors = []
        self.window.error = self.errors.append
        self.window.engine.new()
        self.window.engine.doc.new_page().insert_text((72, 72), 'Synthetic PDF')
        self.window.refresh()
        self.window.show()
        self.window.show_panel(1)
        self.window.resizeDocks([self.window.dock], [310], Qt.Orientation.Horizontal)
        QT.processEvents()
        self.sidebar = self.window.agent_sidebar
        self.service = self.window.ai_service
        self.service.auto_prepare = False
        self.service.auto_result = False

    def tearDown(self):
        self.window.cancel_ai()
        self.window.engine.dirty = False
        self.window.close()
        self.window.deleteLater()

    def test_sidebar_paper_matches_editor_through_empty_chat_and_detach(self):
        w, sidebar = self.window, self.sidebar
        w.setStyleSheet(app.STYLE)
        w.resize(1180, 730)
        w.resizeDocks([w.dock], [340], Qt.Orientation.Horizontal)
        QT.processEvents()
        paper = QColor('#faf9f6')

        def sample(root, child, point):
            image = root.grab().toImage()
            p = child.mapTo(root, point)
            scale = image.devicePixelRatio()
            return image.pixelColor(round(scale * p.x()), round(scale * p.y()))

        w.show_panel(0)
        editor = w.editor_panel_scroll.widget()
        self.assertEqual(sample(w, editor, QPoint(3, 12)), paper)
        w.show_panel(1)
        root = w.ai_panel_scroll.widget()
        composer = sidebar.findChild(QFrame, 'agentComposer')
        self.assertEqual(sample(w, root, QPoint(3, 12)), paper)
        self.assertEqual(sample(w, sidebar.stack.currentWidget(), QPoint(4, 8)), paper)
        self.assertEqual(sample(w, w.ai_prompt.viewport(), QPoint(5, 30)), paper)

        sidebar.show_session(True)
        chat = w.chat_view
        for index in range(12):
            chat.append_message('', f'问题 {index}', role='user')
            chat.append_message('', f'答复 {index}', role='assistant')
        for index in range(9):
            sidebar.add_tag(f'第 {index} 页：待发送选区')
        for _ in range(20):
            if sidebar.tag_tray.horizontalScrollBar().maximum() > 0:
                break
            QTest.qWait(10)
        chat.verticalScrollBar().setValue(0)
        self.assertGreater(chat.verticalScrollBar().maximum(), 0)
        self.assertGreater(sidebar.tag_tray.horizontalScrollBar().maximum(), 0)
        for widget in (chat, composer):
            self.assertEqual(sample(w, widget, QPoint(1, 1)), paper)
            self.assertNotEqual(sample(w, widget, QPoint(widget.width() // 2, 0)), paper)
        for scrollbar in (chat.verticalScrollBar(), sidebar.tag_tray.horizontalScrollBar()):
            self.assertEqual(sample(w, scrollbar, QPoint(1, 1)), paper)
        viewport = chat.viewport().grab().toImage()
        colors = {viewport.pixelColor(x, y).name() for x in range(2, viewport.width(), 5)
                  for y in range(2, viewport.height(), 5)}
        self.assertTrue({'#faf9f6', '#e1e4e0', '#f2f0ec'}.issubset(colors))

        QTest.mouseClick(w.ai_output_panel.expand_button, Qt.MouseButton.LeftButton)
        QT.processEvents()
        floating = chat.window()
        self.assertIsNot(floating, w)
        self.assertEqual(sample(floating, chat, QPoint(1, 1)), paper)
        QTest.keyClick(chat, Qt.Key.Key_Escape)
        self.assertIs(chat.parentWidget(), w.ai_output_panel)

    def test_open_actions_and_formula_output_after_keyboard_send(self):
        self.assertTrue(self.sidebar.new_button.isVisible())
        self.assertTrue(self.sidebar.import_button.isVisible())
        for button in (self.sidebar.new_button, self.sidebar.import_button):
            self.assertLessEqual(abs(button.geometry().center().x() - self.sidebar.stack.rect().center().x()), 1)
        QTest.mouseClick(self.sidebar.new_button, Qt.MouseButton.LeftButton)
        self.assertTrue(self.sidebar.has_session)
        self.assertFalse(self.sidebar.new_button.isVisible())
        self.assertFalse(self.sidebar.import_button.isVisible())
        self.window.ai_prompt.setPlainText('解释这个问题')
        self.window.ai_prompt.setFocus()
        QTest.keyClick(self.window.ai_prompt, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(self.window.ai_busy)
        self.assertEqual(self.window.ai_prompt.toPlainText(), '')
        self.service.prepare()
        self.assertTrue(self.service.submitted)
        self.service.finish(status='ok', result={
            'content': r'公式 \(x^2\)',
            'usage': {'input_tokens': 11, 'output_tokens': 10},
        })
        self.assertIn('公式', self.window.chat_view.toPlainText())
        self.assertIn('解释这个问题', self.window.chat_view.toPlainText())
        self.assertIn('x^2', str(self.window.chat_view._tokens))
        self.assertFalse(self.errors)

    def test_budget_rejection_keeps_draft_and_attachment_for_retry(self):
        self.window.api_provider.setCurrentIndex(0)
        self.sidebar.attachment_actions['page'].trigger()
        self.window.ai_prompt.setPlainText('保留问题')
        self.window.ai_budget.setValue(.01)
        self.window.send_btn.click()
        self.assertFalse(self.window.ai_busy)
        self.assertEqual(self.window.ai_prompt.toPlainText(), '保留问题')
        self.assertEqual(self.sidebar.attachment, 'page')
        self.assertTrue(self.errors)

        self.window.ai_budget.setValue(1.)
        self.window.send_btn.click()
        self.assertTrue(self.window.ai_busy)
        agent = self.service.plan['agent']
        self.assertEqual(agent['mode'], 'page')
        request = self.service.current_request_id
        self.service.prepared.emit(request, {
            'agent_parts': [{'slot': agent['slot'], 'part': {
                'type': 'image_url', 'image_url': {'url': IMAGE},
            }}],
        })
        self.assertTrue(self.service.submitted)
        self.window.cancel_ai()
        self.assertEqual(self.window.ai_prompt.toPlainText(), '保留问题')
        self.assertEqual(self.sidebar.attachment, 'page')

    def test_text_only_model_and_manual_custom_pricing(self):
        self.window.api_provider.setCurrentIndex(1)
        self.window.api_model.setCurrentIndex(self.window.api_model.findData('deepseek-v4-pro'))
        self.assertTrue(self.window.send_btn.isEnabled())
        self.assertIn('全文文字', self.sidebar.attachment_actions['pdf'].toolTip())
        self.assertIn('本页文字', self.sidebar.attachment_actions['page'].toolTip())
        self.window._register_agent_model('custom-demo', False, False, (2., .2, 4.))
        url, model, protocol = self.window.ai_request_settings()
        self.assertEqual(model, 'custom-demo')
        self.assertEqual(protocol, 'chat')
        bill = self.window.preflight_ai([{'role': 'user', 'content': 'test'}], model, 256, url)
        self.assertGreater(bill['estimate'], 0.)
        self.assertEqual(bill['currency'], 'CNY')
        self.assertIn('手动单价', self.window.record_ai_usage(
            {'usage': {'input_tokens': 5, 'output_tokens': 5}}, bill))
        self.assertIn('custom-demo', self.settings.value('custom_models'))
        self.window.ai_prompt.setPlainText('使用新模型')
        self.window.send_btn.click()
        self.service.prepare()
        self.assertTrue(self.service.submitted)
        self.assertEqual(self.service.calls[-1]['model'], 'custom-demo')
        self.service.finish(status='ok', result={
            'content': '使用新模型的模拟回答',
            'usage': {'input_tokens': 7, 'output_tokens': 9},
        })
        self.assertIn('使用新模型的模拟回答', self.window.chat_view.toPlainText())

    def test_local_recognition_menu_respects_availability_and_preserves_attachment(self):
        sidebar = self.sidebar
        sidebar.set_attachment('markdown')
        menu = sidebar.attachment_menu
        self.addCleanup(menu.hide)
        for action, signal in ((sidebar.local_ocr_action, sidebar.localOcrRequested),
                               (sidebar.local_formula_action, sidebar.localFormulaRequested)):
            signal.disconnect()  # Isolate the component from actual recognition.
            spy = QSignalSpy(signal)
            sidebar.set_local_recognition_available(False)
            self.assertFalse(action.isEnabled())
            sidebar.set_local_recognition_available(True)
            self.assertTrue(action.isEnabled())
            menu.popup(QPoint(5, 5))
            self.assertTrue(menu.rect().contains(menu.actionGeometry(action)))
            QTest.mouseClick(menu.windowHandle(), Qt.MouseButton.LeftButton,
                             pos=menu.actionGeometry(action).center())
            self.assertEqual(spy.count(), 1)
            self.assertEqual(sidebar.attachment, 'markdown')
            self.assertFalse(menu.isVisible())

    def test_attachment_menu_and_removable_source_tag(self):
        self.assertEqual(list(self.sidebar.attachment_actions), ['page', 'pdf', 'markdown'])
        self.sidebar.set_capabilities({'vision': True, 'pdf': True})
        actions = self.sidebar.attachment_menu.actions()[:4]
        self.assertEqual(actions, [*self.sidebar.attachment_actions.values(), self.sidebar.remove_attachment])
        self.assertEqual([action.text() for action in actions], ['本页', '整个 PDF', 'MD（仅文字）', '移除附件'])
        self.assertTrue(all(not action.icon().isNull() for action in actions))
        self.assertEqual(len({action.icon().cacheKey() for action in actions}), 4)
        self.assertFalse(self.sidebar.remove_attachment.isEnabled())
        self.sidebar.set_capabilities({'vision': False, 'pdf': False})
        self.assertEqual(self.sidebar.attachment_actions['page'].toolTip(), '本页文字')
        self.assertEqual(actions[1].text(), 'PDF（仅文字）')
        self.sidebar.set_attachment('pdf')
        self.assertEqual(self.sidebar.attachment_label.text(), 'PDF（仅文字）')
        self.sidebar.set_capabilities({'vision': True, 'pdf': True})
        self.assertEqual(self.sidebar.attachment_label.text(), '整个 PDF')
        self.assertEqual([action.text() for action in actions], ['本页', '整个 PDF', 'MD（仅文字）', '移除附件'])
        self.assertIn('费用', actions[1].toolTip())
        self.assertIn('高清扫描', self.sidebar.attachment_label.toolTip())
        for key in self.sidebar.attachment_actions:
            self.sidebar.attachment_actions[key].trigger()
            self.assertEqual(self.sidebar.attachment, key)
            self.assertTrue(self.sidebar.attachment_actions[key].isChecked())
            self.assertTrue(self.sidebar.remove_attachment.isEnabled())
        self.assertEqual(self.sidebar.attachment_label.text(), 'MD（仅文字）')
        self.assertEqual(self.sidebar.attachment_button.accessibleName(), '附件 · MD（仅文字）')
        self.sidebar.remove_attachment.trigger()
        self.assertIsNone(self.sidebar.attachment)
        self.assertEqual(self.sidebar.attachment_button.accessibleName(), '附件与编辑')
        self.assertFalse(self.sidebar.remove_attachment.isEnabled())
        controller = self.window._agent_controller()
        self.assertTrue(controller.tag({'text': 'Synthetic PDF', 'page': 0}))
        self.assertTrue(controller.tag({'text': 'Second tag', 'page': 0}))
        activated = []
        removed = []
        self.sidebar.tagActivated.connect(activated.append)
        self.sidebar.tagRemoved.connect(removed.append)
        first = self.sidebar.tag_layout.itemAt(0).widget()
        second = self.sidebar.tag_layout.itemAt(1).widget()
        QTest.mouseClick(second.findChild(QPushButton, 'agentTagActivate'), Qt.MouseButton.LeftButton)
        self.assertEqual(activated, [1])
        self.assertEqual(len(controller.tags), 2)
        QTest.mouseClick(first.findChild(QToolButton, 'agentTagRemove'), Qt.MouseButton.LeftButton)
        self.assertEqual(removed, [0])
        self.assertEqual(activated, [1])
        self.assertEqual(len(controller.tags), 1)
        locate = second.findChild(QPushButton, 'agentTagActivate')
        locate.setFocus()
        QTest.keyClick(locate, Qt.Key.Key_Space)
        self.assertEqual(activated, [1, 0])
        QTest.mouseClick(second.findChild(QToolButton, 'agentTagRemove'), Qt.MouseButton.LeftButton)
        self.assertEqual(controller.tags, [])
        self.assertTrue(self.sidebar.tag_tray.isHidden())

    def test_tag_reveal_keeps_live_indices_and_horizontal_scrolling_during_removal(self):
        sidebar = self.sidebar
        QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
        self.window.resize(1120, 700)
        self.window.resizeDocks([self.window.dock], [320], Qt.Orientation.Horizontal)
        with patch('agent_sidebar.motion_enabled', return_value=True):
            sidebar.add_tag('Page 1 / Definition')
            first = sidebar.tag_layout.itemAt(0).widget()
            self.assertEqual(first.transition.state(), QAbstractAnimation.State.Running)
            first.transition.setCurrentTime(25)
            self.assertGreater(first.width(), 0)
            self.assertLess(first.width(), first.transition.endValue())
            first.transition.setCurrentTime(first.transition.duration())
        for page in range(2, 9):
            sidebar.add_tag(f'Page {page} / Selection')
        scroll = sidebar.tag_tray.horizontalScrollBar()
        for _ in range(20):
            if scroll.maximum() > 0:
                break
            QTest.qWait(10)
        self.assertGreater(scroll.maximum(), 0)
        scroll.setValue(scroll.maximum())
        removed, located = [], []
        sidebar.tagRemoved.connect(removed.append)
        sidebar.tagActivated.connect(located.append)
        previous = sidebar.tag_layout.itemAt(6).widget()
        last = sidebar.tag_layout.itemAt(7).widget()
        content_width = last.contents.width()
        with patch('agent_sidebar.motion_enabled', return_value=True):
            QTest.mouseClick(last.findChild(QToolButton, 'agentTagRemove'), Qt.MouseButton.LeftButton)
            self.assertEqual(removed, [7])
            self.assertFalse(last.isEnabled())
            self.assertEqual(last.transition.state(), QAbstractAnimation.State.Running)
            last.transition.setCurrentTime(45)
            QT.processEvents()
            self.assertLess(last.width(), content_width)
            self.assertEqual(last.contents.width(), content_width)
            self.assertGreater(scroll.maximum(), 0)
            self.assertGreater(scroll.value(), 0)
            QTest.keyClick(previous.findChild(QPushButton, 'agentTagActivate'), Qt.Key.Key_Space)
            self.assertEqual(located, [6])
            last.transition.setCurrentTime(last.transition.duration())
            self.assertEqual(sidebar.tag_layout.count(), 7)
            sidebar.add_tag('正准备发送的引用')
            sidebar.clear_tags()
        QTest.qWait(120)
        self.assertEqual(sidebar.tag_layout.count(), 0)
        self.assertTrue(sidebar.tag_tray.isHidden())

    def test_tab_from_prompt_reaches_composer_commands(self):
        sidebar = self.sidebar
        prompt = self.window.ai_prompt
        prompt.setFocus()
        data = prompt.toPlainText()
        QTest.keyClick(prompt, Qt.Key.Key_Tab)
        self.assertIs(QT.focusWidget(), sidebar.attachment_button)
        self.assertEqual(prompt.toPlainText(), data)
        QTest.keyClick(sidebar.attachment_button, Qt.Key.Key_Tab)
        self.assertIs(QT.focusWidget(), sidebar.model_button)

    def test_edit_tools_gate_and_scope_the_local_image(self):
        sidebar = self.sidebar
        path = str(self.folder / ('插图文件' * 20 + '.png'))
        toggle = QSignalSpy(sidebar.editToolsToggled)
        sidebar.set_edit_available(True)
        self.assertFalse(sidebar.edit_tools_enabled)
        self.assertFalse(sidebar.edit_image_action.isEnabled())
        self.assertIsNone(sidebar.edit_image_path)
        self.assertTrue(sidebar.edit_proposal.isHidden())
        self.assertTrue(sidebar.edit_indicator.isHidden())
        menu = sidebar.attachment_menu
        actions = menu.actions()
        self.assertTrue(actions[4].isSeparator())
        self.assertEqual(actions[5:7], [sidebar.local_ocr_action, sidebar.local_formula_action])
        self.assertTrue(actions[7].isSeparator())
        self.assertTrue(actions[11].isSeparator())
        self.assertIs(actions[12].menu(), self.window.agent_privacy.menu)
        self.assertEqual(actions[8:11], [sidebar.edit_toggle_action, sidebar.edit_image_action,
                                       sidebar.edit_image_remove_action])
        self.assertEqual(sidebar.edit_toggle_action.text(), '编辑当前 PDF')
        menus_opened = []

        def check_popup():
            menus_opened.append(menu.isVisible())
            menu.setActiveAction(sidebar.edit_toggle_action)
            QTest.keyClick(menu, Qt.Key.Key_Return)

        sidebar.attachment_button.setFocus()
        QTimer.singleShot(0, check_popup)
        QTest.keyClick(sidebar.attachment_button, Qt.Key.Key_Space)
        QT.processEvents()
        self.assertEqual(menus_opened, [True])
        self.assertTrue(sidebar.edit_tools_enabled)
        self.assertTrue(sidebar.edit_indicator.isVisible())
        self.assertIn('修改当前 PDF', sidebar.attachment_button.accessibleName())
        self.assertEqual(toggle.at(0), [True])
        self.assertTrue(sidebar.edit_image_action.isEnabled())
        with patch('agent_sidebar.QFileDialog.getOpenFileName', return_value=(path, '')) as dialog:
            sidebar.edit_image_action.trigger()
        dialog.assert_called_once()
        self.assertEqual(sidebar.edit_image_path, path)
        self.assertIn(Path(path).name, sidebar.edit_image_label.toolTip())
        self.assertNotIn(str(self.folder), sidebar.edit_image_label.toolTip())
        self.assertIsNone(sidebar.attachment)
        sidebar.attachment_actions['pdf'].trigger()
        self.assertTrue(sidebar.edit_tools_enabled)
        self.assertEqual(sidebar.edit_image_path, path)
        sidebar.remove_attachment.trigger()
        self.assertIsNone(sidebar.attachment)
        self.assertEqual(sidebar.edit_image_path, path)
        with patch('agent_sidebar.QFileDialog.getOpenFileName', return_value=('', '')):
            sidebar.edit_image_action.trigger()
        self.assertEqual(sidebar.edit_image_path, path)
        sidebar.edit_image_remove_action.trigger()
        self.assertIsNone(sidebar.edit_image_path)

        def switch_document(*_):
            sidebar.reset_edit_tools()
            sidebar.set_edit_available(True)
            sidebar.edit_toggle_action.trigger()
            return path, ''

        with patch('agent_sidebar.QFileDialog.getOpenFileName', side_effect=switch_document):
            sidebar.edit_image_action.trigger()
        self.assertIsNone(sidebar.edit_image_path)
        self.assertTrue(sidebar.edit_tools_enabled)
        sidebar.set_edit_available(False)
        self.assertFalse(sidebar.edit_toggle_action.isEnabled())
        self.assertTrue(sidebar.attachment_button.isEnabled())
        self.assertTrue(sidebar.edit_indicator.isHidden())
        self.assertTrue(sidebar.attachment_actions['page'].isEnabled())
        sidebar.set_edit_available(True)
        self.assertFalse(sidebar.edit_tools_enabled)

    def test_edit_proposal_requires_confirmation_and_clears_between_documents(self):
        sidebar = self.sidebar
        applied = QSignalSpy(sidebar.editApplyRequested)
        discarded = QSignalSpy(sidebar.editDiscardRequested)
        undo = QSignalSpy(sidebar.editUndoRequested)
        proposal = {'test': 'pending'}
        rows = [('插入图片', 2, '放置在页眉下方'), ('替换文字', 3, '修订结论' * 30)]
        sidebar.set_edit_available(True)
        sidebar.show_edit_proposal(proposal, rows)
        self.assertTrue(sidebar.edit_proposal.isHidden())
        sidebar.edit_toggle_action.trigger()
        sidebar.show_edit_proposal(proposal, rows)
        QT.processEvents()
        self.assertTrue(sidebar.edit_proposal.isVisible())
        self.assertEqual(sidebar.edit_proposal_title.text(), '当前 PDF 的修改提案')
        body = sidebar.edit_proposal_body
        self.assertIn('插入图片 · 第 2 页\n放置在页眉下方', body.toPlainText())
        self.assertIn('替换文字 · 第 3 页', body.toPlainText())
        self.assertTrue(body.isReadOnly())
        self.assertGreater(body.verticalScrollBar().maximum(), 0)
        QTest.mouseClick(sidebar.edit_apply_button, Qt.MouseButton.LeftButton)
        QTest.mouseClick(sidebar.edit_apply_button, Qt.MouseButton.LeftButton)
        self.assertEqual(applied.count(), 1)
        self.assertIs(applied.at(0)[0], proposal)
        sidebar.show_edit_proposal(proposal, rows)
        QTest.mouseClick(sidebar.edit_discard_button, Qt.MouseButton.LeftButton)
        self.assertIs(discarded.at(0)[0], proposal)
        self.assertTrue(sidebar.edit_proposal.isHidden())
        sidebar.show_edit_applied()
        self.assertTrue(sidebar.edit_undo_button.isVisible())
        self.assertFalse(body.isVisible())
        sidebar.edit_undo_button.setFocus()
        QTest.keyClick(sidebar.edit_undo_button, Qt.Key.Key_Space)
        self.assertEqual(undo.count(), 1)
        self.assertTrue(sidebar.edit_undo_button.isVisible())
        sidebar.clear_edit_proposal()
        self.assertTrue(sidebar.edit_proposal.isHidden())
        sidebar.show_edit_proposal(proposal, rows)
        sidebar.edit_toggle_action.trigger()
        self.assertIs(discarded.at(1)[0], proposal)
        self.assertFalse(sidebar.edit_tools_enabled)
        sidebar.edit_toggle_action.trigger()
        sidebar.show_edit_proposal(proposal, rows)
        sidebar.reset_edit_tools()
        self.assertEqual(discarded.count(), 2)
        self.assertTrue(sidebar.edit_proposal.isHidden())

    def test_send_icon_keeps_dark_background_while_enabled(self):
        send = self.window.send_btn
        send.setEnabled(True)
        enabled = send.grab().toImage()
        x = round(4 * enabled.devicePixelRatio())
        y = enabled.height() // 2
        self.assertLess(enabled.pixelColor(x, y).red(), 95)
        send.setEnabled(False)
        disabled = send.grab().toImage()
        self.assertEqual(disabled.pixelColor(x, y), QColor('#eeece7'))

    def test_popup_surfaces_have_transparent_corners_and_text_only_commands(self):
        sidebar = self.sidebar
        anchor = sidebar.model_button.mapToGlobal(QPoint(0, 0))
        menus = (sidebar.model_menu, *sidebar.provider_menus.values(), sidebar.usage_menu, sidebar.api_menu)
        for menu in (*menus, sidebar.attachment_menu):
            with self.subTest(menu=menu.title() or self.window.windowTitle()):
                if menu in menus:
                    self.assertTrue(all(action.icon().isNull() for action in menu.actions()))
                menu.popup(anchor)
                try:
                    QT.processEvents()
                    surface = menu.grab().toImage()
                    self.assertTrue(surface.hasAlphaChannel())
                    for x in (0, surface.width() - 1):
                        for y in (0, surface.height() - 1):
                            self.assertEqual(surface.pixelColor(x, y).alpha(), 0)
                    x = surface.width() // 2
                    for y in (3, surface.height() - 4):
                        for px in range(x - 4, x + 5):
                            self.assertEqual(surface.pixelColor(px, y), QColor('#faf9f6'))
                    QTest.keyClick(menu, Qt.Key.Key_Escape)
                    self.assertFalse(menu.isVisible())
                finally:
                    menu.hide()

    def test_menu_actions_and_escape_work_on_first_show(self):
        sidebar = self.sidebar
        anchor = sidebar.model_button.mapToGlobal(QPoint())
        menu = sidebar.attachment_menu
        menu.popup(anchor)
        self.addCleanup(menu.hide)
        action = sidebar.attachment_actions['markdown']
        QTest.mouseClick(menu.windowHandle(), Qt.MouseButton.LeftButton,
                         pos=menu.actionGeometry(action).center())
        self.assertEqual(sidebar.attachment, 'markdown')
        self.assertFalse(menu.isVisible())

        menu = sidebar.api_menu
        menu.popup(anchor)
        self.addCleanup(menu.hide)
        settings = self.window.ai_settings_button
        was_checked = settings.isChecked()
        menu.setActiveAction(sidebar.api_settings_action)
        QTest.keyClick(menu, Qt.Key.Key_Return)
        self.assertNotEqual(settings.isChecked(), was_checked)
        self.assertFalse(menu.isVisible())

        model = sidebar.model_menu
        self.addCleanup(model.hide)
        for _ in range(3):
            model.popup(anchor)
            self.assertTrue(model.isVisible())
            QTest.keyClick(model, Qt.Key.Key_Escape)
            self.assertFalse(model.isVisible())

        provider = 1 - self.window.api_provider.currentIndex()
        submenu = sidebar.provider_menus[provider]
        leaf = submenu.actions()[-1]
        selection = leaf.data()
        model.popup(anchor)
        model.setActiveAction(submenu.menuAction())
        QTest.keyClick(model, Qt.Key.Key_Right)
        for _ in range(8):
            if submenu.isVisible():
                break
            QTest.qWait(30)
        self.assertTrue(submenu.isVisible())
        QTest.mouseClick(submenu.windowHandle(), Qt.MouseButton.LeftButton,
                         pos=submenu.actionGeometry(leaf).center())
        self.assertEqual(self.window.ai_request_settings()[1], selection)
        self.assertEqual(self.window.api_provider.currentIndex(), provider)

    def test_menu_first_show_is_opaque_and_preserves_application_effects(self):
        class OpacityAtShow(QObject):
            def __init__(self):
                super().__init__()
                self.values = []

            def eventFilter(self, watched, event):
                if event.type() == QEvent.Type.Show:
                    self.values.append(watched.windowOpacity())
                return False

        sidebar = self.sidebar
        anchor = sidebar.model_button.mapToGlobal(QPoint())
        menus = (sidebar.attachment_menu, sidebar.api_menu, sidebar.usage_menu, sidebar.model_menu,
                 *sidebar.provider_menus.values())
        for effect in (Qt.UIEffect.UI_General, Qt.UIEffect.UI_AnimateMenu, Qt.UIEffect.UI_FadeMenu):
            self.addCleanup(QT.setEffectEnabled, effect, QT.isEffectEnabled(effect))
        watcher = OpacityAtShow()
        QT.setEffectEnabled(Qt.UIEffect.UI_General, True)
        for animate, fade in ((True, True), (True, False), (False, False)):
            QT.setEffectEnabled(Qt.UIEffect.UI_AnimateMenu, animate)
            QT.setEffectEnabled(Qt.UIEffect.UI_FadeMenu, fade)
            for menu in menus:
                with self.subTest(menu=menu.title() or menu.parentWidget().accessibleName(), animate=animate, fade=fade):
                    menu.installEventFilter(watcher)
                    try:
                        menu.popup(anchor)
                        self.assertTrue(menu.isVisible())
                        self.assertEqual(watcher.values, [1.0])
                        self.assertEqual(QT.isEffectEnabled(Qt.UIEffect.UI_AnimateMenu), animate)
                        self.assertEqual(QT.isEffectEnabled(Qt.UIEffect.UI_FadeMenu), fade)
                    finally:
                        menu.removeEventFilter(watcher)
                        watcher.values.clear()
                        QTest.keyClick(menu, Qt.Key.Key_Escape)

        QT.setEffectEnabled(Qt.UIEffect.UI_AnimateMenu, True)
        # Cover aboutToShow returning without a Show event.
        sidebar.api_menu.aboutToShow.emit()
        QT.processEvents()
        self.assertTrue(QT.isEffectEnabled(Qt.UIEffect.UI_AnimateMenu))

    def test_selected_item_has_four_rounded_corners(self):
        menu = self.sidebar.api_menu
        menu.popup(self.sidebar.api_button.mapToGlobal(QPoint()))
        self.addCleanup(menu.hide)
        menu.setActiveAction(self.sidebar.api_settings_action)
        row = menu.actionGeometry(menu.activeAction())
        surface = menu.grab().toImage()
        dpr = surface.devicePixelRatio()

        def sample(x, y):
            return surface.pixelColor(round(x * dpr), round(y * dpr))

        self.assertEqual(sample(row.left() + 9, row.top() + 2), QColor('#e1e4e0'))
        for x in (row.left(), row.right()):
            for y in (row.top() + 2, row.bottom() - 2):
                # Fractional DPI can sample the antialiased shoulder of the curve.
                self.assertNotEqual(sample(x, y), QColor('#e1e4e0'))
        QTest.keyClick(menu, Qt.Key.Key_Escape)

    def test_menu_keyboard_focus_draws_ink_outline_and_preserves_selection(self):
        menu = self.sidebar.attachment_menu
        menu.popup(self.sidebar.attachment_button.mapToGlobal(QPoint()))
        self.addCleanup(menu.hide)
        menu.setActiveAction(self.sidebar.attachment_actions['page'])
        QTest.keyClick(menu, Qt.Key.Key_Down)
        action = self.sidebar.attachment_actions['pdf']
        self.assertIs(menu.activeAction(), action)
        row = menu.actionGeometry(action)
        frame = menu.grab().toImage()
        scale = frame.devicePixelRatio()
        y = round(row.center().y() * scale)
        edge = [frame.pixelColor(x, y).red() for x in
                range(round(row.left() * scale), round(row.left() * scale) + 3)]
        self.assertLess(min(edge), 115)
        self.assertEqual(frame.pixelColor(round((row.left() + 7) * scale), y), QColor('#e1e4e0'))
        QTest.keyClick(menu, Qt.Key.Key_Return)
        self.assertEqual(self.sidebar.attachment, 'pdf')

    def test_two_level_model_menu_changes_model_on_leaf_only(self):
        self.window.ai_prompt.setPlainText('尚未发送的问题')
        self.sidebar.attachment_actions['pdf'].trigger()
        start_provider = self.window.api_provider.currentIndex()
        provider = 1 - start_provider
        submenu = self.sidebar.provider_menus[provider]
        self.assertTrue(submenu.menuAction() in self.sidebar.model_menu.actions())
        submenu.aboutToShow.emit()
        self.assertEqual(self.window.api_provider.currentIndex(), start_provider)
        leaf = submenu.actions()[-1]
        selected_model = leaf.data()
        leaf.trigger()
        self.assertEqual(self.window.ai_request_settings()[1], selected_model)
        self.assertEqual(self.window.api_provider.currentIndex(), provider)
        self.assertEqual(self.window.ai_prompt.toPlainText(), '尚未发送的问题')
        self.assertEqual(self.sidebar.attachment, 'pdf')
        checked = self.sidebar.provider_menus[provider].actions()[-1]
        self.assertTrue(checked.isChecked())
        checked.trigger()
        self.assertTrue(checked.isChecked())

    def test_compact_composer_shows_models_and_aligned_controls_with_many_tags(self):
        w, sidebar = self.window, self.sidebar
        for font in ('msyh.ttc', 'msyhbd.ttc', 'segoeui.ttf'):
            QFontDatabase.addApplicationFont(str(Path('C:/Windows/Fonts') / font))
        w.setStyleSheet(app.STYLE)
        w.resize(1280, 700)
        agent = w._agent_controller()
        self.assertTrue(agent.new())
        for number in range(8):
            self.assertTrue(agent.tag({'text': f'测试长标签多选区 {number + 1}', 'page': 0}))
        w.api_provider.setCurrentIndex(1)
        expected = {'deepseek-flash': 'Flash', 'deepseek-v4-flash': 'V4 Flash', 'deepseek-v4-pro': 'V4 Pro'}
        for width in (290, 350):
            w.resizeDocks([w.dock], [width], Qt.Orientation.Horizontal)
            for _ in range(50):
                if w.dock.width() == width and sidebar.tag_tray.horizontalScrollBar().maximum() > 0:
                    break
                QTest.qWait(20)
            self.assertEqual(w.dock.width(), width)
            self.assertEqual(w.ai_panel_scroll.horizontalScrollBar().maximum(), 0)
            self.assertGreater(sidebar.tag_tray.horizontalScrollBar().maximum(), 0)
            buttons = (sidebar.attachment_button, sidebar.model_button, sidebar.usage_button,
                       sidebar.api_button, w.send_btn)
            self.assertEqual(len({(item.y(), item.height()) for item in buttons}), 1)
            composer = w.send_btn.parentWidget()
            inset = sidebar.attachment_button.x()
            self.assertEqual(composer.width() - w.send_btn.x() - w.send_btn.width(), inset)
            self.assertEqual(composer.height() - w.send_btn.y() - w.send_btn.height(), inset)
            viewport = w.ai_panel_scroll.viewport()
            for button in buttons:
                self.assertTrue(viewport.rect().contains(QRect(button.mapTo(viewport, QPoint()), button.size())))
            for model, text in expected.items():
                w.api_model.setCurrentIndex(w.api_model.findData(model))
                button = sidebar.model_button
                option = QStyleOptionButton()
                button.initStyleOption(option)
                contents = button.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, button)
                indicator = button.style().pixelMetric(QStyle.PixelMetric.PM_MenuButtonIndicator, option, button)
                self.assertEqual(button.width(), 82)
                self.assertEqual(button.text(), text)
                self.assertLessEqual(button.fontMetrics().horizontalAdvance(text), contents.width() - indicator)
                self.assertIn('DeepSeek', button.toolTip())
                item = next(action for action in sidebar.provider_menus[1].actions() if action.data() == model)
                self.assertIn(text, item.text())
                self.assertIn('DeepSeek', item.toolTip())

    def test_usage_popup_refits_after_data_arrives_while_open(self):
        w, sidebar = self.window, self.sidebar
        menu = sidebar.usage_menu
        shows = QSignalSpy(menu.aboutToShow)
        w.ai_usage_label.setText('尚无用量 · CNY')
        QTest.mouseClick(sidebar.usage_button, Qt.MouseButton.LeftButton)
        QTest.qWait(30)
        self.assertTrue(menu.isVisible())
        initial_height = menu.height()
        w.ai_usage_label.setText('输入 820 · 缓存读 300（36.6%） · 输出 73\n'
                                 '本次估算 0.001432 CNY（公开高峰价）\n累计估算 124.567891 CNY')
        QTest.qWait(70)
        self.addCleanup(menu.hide)
        label = w.ai_usage_label
        self.assertIn('输出 73', label.text())
        self.assertIn('本次估算 0.001432 CNY ·', label.text().replace('（公开高峰价）', ''))
        self.assertIn('累计估算 124.567891 CNY', label.text())
        self.assertEqual(len(label.text().splitlines()), 2)
        self.assertGreater(menu.height(), initial_height)
        self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()))
        self.assertTrue(menu.rect().contains(QRect(label.mapTo(menu, QPoint()), label.size())))
        self.assertTrue(menu.screen().availableGeometry().contains(menu.geometry()))
        self.assertEqual(shows.count(), 1)
        self.assertEqual(menu.windowOpacity(), 1.0)
        w.ai_usage_label.setText('输入 821 · 输出 74')
        QTest.qWait(65)
        self.assertEqual(label.text(), '输入 821 · 输出 74')
        self.assertEqual(shows.count(), 1)
        QTest.keyClick(menu, Qt.Key.Key_Escape)
        self.assertFalse(menu.isVisible())
        w.ai_usage_label.setText('输入 120000 · 输出 9876\n'
                                 '本次估算 1.432 CNY\n累计估算 124.999891 CNY')
        QTest.mouseClick(sidebar.usage_button, Qt.MouseButton.LeftButton)
        QTest.qWait(40)
        self.assertTrue(menu.isVisible())
        self.assertIn('输出 9876', label.text())
        self.assertIn('累计估算 124.999891 CNY', label.text())
        self.assertTrue(menu.rect().contains(QRect(label.mapTo(menu, QPoint()), label.size())))
        QTest.keyClick(menu, Qt.Key.Key_Escape)

    def test_pdf_open_discovers_chat_before_sidebar_is_shown(self):
        window = app.MainWindow()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        path = self.folder / 'document.pdf'
        with pymupdf.open() as doc:
            doc.new_page().insert_text((72, 72), 'Reading fixture')
            doc.save(path)
        history = DocumentHistory(path)
        saved = history.create()
        saved.messages.append({'role': 'user', 'content': '之前的聊天'})
        history.save(saved)

        self.assertIsNone(window._agent)
        window.open_file(str(path))
        for _ in range(25):
            if window._agent is not None:
                break
            QTest.qWait(20)
        self.assertIsNotNone(window._agent)
        self.assertFalse(window.agent_sidebar.has_session)
        window.show()
        window.show_panel(1)
        self.assertTrue(window.agent_sidebar.has_session)
        self.assertIn('之前的聊天', window.chat_view.toPlainText())

    def test_older_history_pages_remain_reachable_past_browser_limit(self):
        messages = [{'role': 'user', 'content': f'History message {number:03d}'}
                    for number in range(70)]
        self.window.agent_show(messages, True)
        self.assertIn('History message 069', self.window.chat_view.toPlainText())
        self.window.ai_load_older.click()
        self.assertIn('History message 045', self.window.chat_view.toPlainText())
        self.window.ai_load_older.click()
        self.assertIn('History message 000', self.window.chat_view.toPlainText())
        self.window.ai_load_newer.click()
        self.window.ai_load_newer.click()
        self.assertIn('History message 069', self.window.chat_view.toPlainText())


if __name__ == '__main__':
    unittest.main()
