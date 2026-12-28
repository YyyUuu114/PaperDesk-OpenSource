"""Local privacy commands for the conversation in the current window."""
from PySide6.QtWidgets import QLabel

from agent_history import HistoryError
from agent_sidebar import _AgentMenu
from feedback_ui import choose_modal, notify


class _PrivacyMenu:
    def __init__(self, host):
        self.host = host
        sidebar = host.agent_sidebar
        self.indicator = QLabel(sidebar)
        self.indicator.setObjectName('agentAttachmentLabel')
        self.indicator.hide()
        sidebar.layout().insertWidget(0, self.indicator)
        self.menu = _AgentMenu(sidebar.attachment_menu)
        self.menu.setTitle('聊天隐私')
        sidebar.attachment_menu.addSeparator()
        sidebar.attachment_menu.addMenu(self.menu)
        self.temporary = self.menu.addAction('临时聊天')
        self.auto_save = self.menu.addAction('自动保存聊天记录')
        self.temporary.setCheckable(True)
        self.auto_save.setCheckable(True)
        self.clear = self.menu.addAction('清除当前聊天索引')
        self.delete = self.menu.addAction('删除当前聊天记录…')
        self.menu.aboutToShow.connect(self.refresh)
        for action in (self.temporary, self.auto_save, self.clear, self.delete):
            action.triggered.connect(lambda checked, item=action: self._apply(item, checked))

    def refresh(self):
        chat = self.host._agent_controller()
        self.temporary.setChecked(chat.temporary)
        self.auto_save.setChecked(chat.auto_save and not chat.temporary)
        self.auto_save.setEnabled(not chat.temporary)
        self.clear.setEnabled(chat.index_dir is not None)
        self.delete.setEnabled(chat.session is not None)
        self.indicator.setText('临时聊天 · 仅本次使用' if chat.temporary else '聊天自动保存已关闭')
        self.indicator.setVisible(chat.temporary or not chat.auto_save)

    def _apply(self, item, checked):
        host = self.host
        chat = host._agent_controller()
        try:
            if host.ai_busy:
                raise HistoryError('请等待当前请求结束后再操作。')
            if item is self.clear:
                chat.clear_index()
                notify(host, '已清除当前聊天索引')
                return
            title = detail = accept = ''
            if item is self.delete:
                title, accept = '删除当前聊天记录？', '删除'
                detail = '将删除本次聊天和索引，无法撤销。'
                if chat.session and chat.session._version:
                    detail = f'将永久删除 {chat.session.path.name} 和本次聊天索引。'
            elif item is self.temporary and not checked:
                title, accept = '退出临时聊天？', '退出'
                detail = '临时聊天内容将被清除。'
            elif item is self.auto_save and checked and chat.session and chat.store:
                title, accept = '恢复自动保存？', '保存新副本'
                detail = '将当前聊天保存为 PDF 同目录中的新 Markdown 文件。'
            if title:
                generation, session = chat.generation, chat.session
                choice = choose_modal(host, title, detail, [('cancel', '取消'), ('accept', accept)],
                                      default='cancel', cancel='cancel')
                if (choice != 'accept' or host._agent_controller() is not chat or generation != chat.generation
                        or session is not chat.session or host.ai_busy):
                    return
            if item is self.auto_save:
                chat.set_auto_save(checked)
            elif item is self.temporary:
                chat.set_temporary(checked)
            else:
                chat.delete_current()
            if item is self.delete or (item is self.temporary and not checked):
                host.ai_prompt.clear()
            if item in (self.delete, self.temporary):
                host.agent_sidebar.set_attachment(None)
                host.agent_sidebar.clear_edit_image()
        except (HistoryError, OSError) as error:
            host.error(error)
        finally:
            self.refresh()


def install_privacy_menu(host):
    return _PrivacyMenu(host)
