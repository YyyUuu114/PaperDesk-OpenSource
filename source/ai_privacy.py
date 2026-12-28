"""Consent boundaries run on the UI thread before starting network workers."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

from PySide6.QtCore import QSettings, QSignalBlocker

from feedback_ui import choose_modal, notify
from ocr import OCRError


# Change the policy revision only if what the user agreed to changes.
# A release number, a localized caption or a document name must not be a key.
_CONSENT = 'privacy/consent-v1'
_REVIEW = 'privacy/reviewEverySend'


def show_notices(parent):
    from PySide6.QtWidgets import QDialog, QVBoxLayout, QTabWidget, QPlainTextEdit
    base = Path(sys.executable).resolve().parents[2] if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1]
    dialog = QDialog(parent)
    dialog.setWindowTitle('隐私与开源许可')
    dialog.resize(660, 470)
    tabs = QTabWidget(dialog)
    QVBoxLayout(dialog).addWidget(tabs)
    for name, path in [('隐私', 'PRIVACY.md'), ('AGPLv3', 'LICENSE'),
                       ('第三方', 'THIRD_PARTY_NOTICES.md'), ('字体与图标', 'docs/ASSETS.md')]:
        view = QPlainTextEdit()
        view.setReadOnly(True)
        try:
            view.setPlainText((base / path).read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError):
            view.setPlainText(f'请查看发行包中的 {path}')
        tabs.addTab(view, name)
    dialog.exec()


def install_send_guard(window):
    guard = SendGuard(window)
    window.confirm_chat_storage = guard.storage
    window.send_guard = window.ai_ocr.send_guard = guard
    menu = window.agent_privacy.menu
    clear = menu.addAction('清除本地译文缓存')
    def clear_translations():
        if window.parallel.document is not None and not guard.ask(
                '清除本地译文缓存？', '将退出同屏翻译并清除本地译文。再次翻译可能重新计费。', '清除'):
            return
        window.parallel.translation.clear_cached_translations()
        notify(window, '已清除本地译文缓存', '已有聊天记录不受影响。')
    clear.triggered.connect(clear_translations)
    review = menu.addAction('每次发送前核对范围')
    review.setCheckable(True)
    def refresh_review():
        with QSignalBlocker(review):
            review.setChecked(guard.always)
    refresh_review()
    menu.aboutToShow.connect(refresh_review)
    review.toggled.connect(guard.review)
    menu.addAction('重置首次确认').triggered.connect(guard.reset)


class SendGuard:
    def __init__(self, window):
        self.window = window
        self.settings = window._ai_preferences_store()
        # Never inherit consent from another account or an organization default.
        self.settings.setFallbacksEnabled(False)
        self.translation = None

    def _read(self, key):
        self.settings.sync()
        value = self.settings.value(key, '')
        if self.settings.status() != QSettings.Status.NoError:
            return None
        return value

    def _write(self, key, value):
        if value is None:
            self.settings.remove(key)
        else:
            self.settings.setValue(key, value)
        self.settings.sync()
        if self.settings.status() != QSettings.Status.NoError:
            notify(self.window, '无法保存隐私设置', '请检查当前用户的设置写入权限。', level='alert')
            return False
        return True

    @property
    def always(self):
        return self._read(_REVIEW) not in ('', 'off')

    def review(self, enabled):
        self._write(_REVIEW, 'on' if enabled else 'off')

    def reset(self):
        if self._write(_CONSENT, None):
            self.translation = None
            if self.window.parallel.document is not None:
                self.window.parallel.close()
            notify(self.window, '已重置首次确认', '下次发送和保存聊天时将重新询问。')

    def ask(self, title, text, label='同意发送'):
        from PySide6.QtWidgets import QApplication
        parent = QApplication.activeModalWidget() or self.window
        return choose_modal(parent, title, text, [('ok', label), ('cancel', '取消')],
                            default='cancel', cancel='cancel') == 'ok'

    def storage(self):
        key = _CONSENT + '/storage'
        if self._read(key) == 'accepted':
            return True
        if not self.ask('保存聊天记录？',
                '问答、选区和编辑记录将以明文 Markdown 保存在 PDF 旁，网盘可能同步这些文件。\n'
                '此选择也适用于以后的文档。可在「＋ → 聊天隐私」重置，或取消后选择临时聊天。', '允许保存'):
            return False
        self._write(key, 'accepted')
        return True

    def protected(self):
        engine = self.window.engine
        return engine.doc is not None and engine._encrypted(engine.doc)

    def authorize(self, url, model, scope, *, category=None, protocol='', document=True, whole=False):
        origin = urlsplit(url).hostname
        if not origin:
            raise ValueError('请检查 AI 服务地址。')
        protected = document and self.protected()
        attributes = (url, model, protocol, document, whole, category or scope)
        key = _CONSENT + '/send/' + sha256(json.dumps(attributes).encode()).hexdigest()
        remember = not protected and not self.always
        if remember and self._read(key) == 'accepted':
            return
        tip = ('记住此范围，其他文档也适用。可在「聊天隐私」重置。'
               if remember else '仅确认本次发送。')
        engine = self.window.engine
        def context():
            return (engine.doc, engine.revision, self.window.index, self.window._ai_epoch)
        original = context()
        if not self.ask('确认发送范围', f'{origin}  ·  {model}\n{scope}\n'
                        f'服务商可能留存内容并计费，本地预估不代表上限。\n{tip}'):
            raise ValueError('已取消发送。')
        if protected:
            detail = ('整份 PDF 可能以解除加密后的形式发送。' if whole else '提取的文字或图像将脱离原文件的密码保护。')
            if not self.ask('发送受保护文档的内容？', detail + '不会发送密码。请确认你有权分享这些内容。', '授权本次发送'):
                raise ValueError('已取消受保护文档的发送。')
        if original != context():
            raise ValueError('文档或设置已变化，请重新发送。')
        if remember:
            self._write(key, 'accepted')

    def parallel(self, settings, mode):
        url, model, _ = settings
        engine = self.window.engine
        doc = engine.doc
        source = (engine.revision, engine.page_count, self.window.index)
        scope = '整本 PDF' if mode == 'full' else '本次同屏翻译期间翻到的页面'
        self.authorize(url, model, scope + '的正文将分批发送，直到退出同屏翻译。',
                       category=('parallel', mode), protocol=settings[2])
        if (doc is not engine.doc or source != (engine.revision, engine.page_count, self.window.index)
                or tuple(self.window.ai_request_settings()) != tuple(settings)):
            raise ValueError('文档或模型已切换，请重新开始同屏翻译。')
        self.translation = (doc, engine.revision, url, model)

    def ocr(self, url, model, task):
        probe = task == 'validation'
        try:
            self.authorize(url, model, '合成测试图片' if probe else '所选区域或粘贴的图片',
                           document=not probe, category=('ocr', task))
        except ValueError as error:
            raise OCRError(str(error)) from error

    def check(self, active):
        plan = active['plan']
        url, model = plan['url'], plan['model']
        kind = active['kind']
        if kind == 'parallel_translation':
            if self.translation != (self.window.engine.doc, self.window.engine.revision, url, model):
                raise ValueError('文档或模型已变更，请重新开启同屏翻译。')
            return
        protocol = plan.get('protocol', '')
        if kind == 'connection':
            return self.authorize(url, model, '连接测试消息，不含 PDF。', document=False,
                                  category=kind, protocol=protocol)
        if kind == 'agent_chat':
            agent = plan.get('agent') or {}
            mode = agent.get('mode')
            tags = active['details'].get('tags', ())
            parts = ['问题及相关上下文，可能含历史问答、原文、译文和笔记。']
            categories = ['chat']
            if mode == 'pdf':
                categories.append(mode)
                parts.append('整个 PDF，含未保存的修改、批注、元数据和隐藏内容。\n文件超限时可能改用摘录。')
            elif mode == 'markdown':
                categories.append(mode)
                parts.append('整本提取文字或索引摘录，不发送 PDF 文件。')
            elif mode in ('page', 'page_text'):
                categories.append(mode)
                parts.append(f"第 {plan['page'] + 1} 页" + ('图像。' if mode == 'page' else '文字。'))
            elif mode not in (None, 'regions', 'references'):
                raise ValueError('无法识别发送范围，请重新选择附件。')
            if any(t.get('kind') != 'region' for t in tags):
                categories.append('text-selection')
                parts.append('选中的文字和相关段落。')
            if mode == 'regions' or agent.get('regions') or any(t.get('kind') == 'region' for t in tags):
                images = agent.get('vision', False)
                categories.append('crop' if images else 'region-text')
                parts.append('所选区域的裁图和相关文字。' if images else '所选区域的文字。')
            if mode not in ('pdf', 'markdown') and (mode == 'references' or 'reference_slot' in agent):
                categories.append('book-excerpts')
                parts.append('从整本 PDF 中检索到的相关页面摘录。')
            if plan.get('pdf_tools'):
                categories.append('tools')
                parts.append('编辑工具、页面尺寸及授权选区或图片编号。修改需另行确认。')
            return self.authorize(url, model, '\n'.join(parts), category=categories,
                                  protocol=protocol, whole=mode == 'pdf')
        scope = {'translation': '选中文字和所在段落', 'page': '问题、阅读历史和选定的页面文字或图像'}
        self.authorize(url, model, scope[kind], category=kind, protocol=protocol)
