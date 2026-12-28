"""GUI recovery coordination. Checkpoints never commit an editing draft."""
from __future__ import annotations

from concurrent.futures import Future
from datetime import datetime
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import threading
import time

from PySide6.QtCore import QObject, QTimer, Qt
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QPlainTextEdit,
    QPushButton, QVBoxLayout, QTabWidget)

from feedback_ui import choose_modal, notify
from recovery_store import RecoveryError, RecoveryStore
from ribbon_icons import ribbon_icon


def background(fn):
    future = Future()
    def run():
        try:
            future.set_result(fn())
        except BaseException as error:
            future.set_exception(error)
    threading.Thread(target=run, daemon=True, name='PaperDesk local check').start()
    return future


def default_recovery_root():
    from update_core import find_install_root
    root = find_install_root()
    if root is None:
        root = Path(__file__).resolve().parents[1] if not getattr(__import__('sys'), 'frozen', False) else Path(__import__('sys').executable).parent
    # DPAPI provides user isolation even when an installation is shared.
    return Path(root) / 'recovery'


class RecoveryController(QObject):
    INTERVAL_MS = 1000

    def __init__(self, host, root):
        super().__init__(host)
        self.host = host
        self.store = None
        self.session = None
        self.source = None
        self.source_revision = None
        self.checkpoint_revision = None
        self.fingerprint = None
        self.pending = []
        self.latest_future = None
        self.tasks = []
        self.ending = False
        self.closed = False
        self.recovered_draft = None
        self.additional_drafts = []
        self.draft_dialog = None
        self.restore_pending = False
        self.records_dialog = None
        self.label = QPushButton('自动恢复')
        self.label.setFlat(True)
        self.label.setIcon(ribbon_icon('recovery'))
        self.label.setToolTip('查看恢复记录；恢复副本需另存为，不会自动覆盖原文件。')
        self.label.clicked.connect(self.show_records)
        host.statusBar().addPermanentWidget(self.label)
        try:
            self.store = RecoveryStore(root)
        except Exception as error:
            self.failure(error)
        self.timer = QTimer(self)
        self.timer.setInterval(self.INTERVAL_MS)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        app = QApplication.instance()
        app.commitDataRequest.connect(self.commit_session, Qt.ConnectionType.DirectConnection)
        app.aboutToQuit.connect(self.about_to_quit)

    def failure(self, error):
        self.label.setText('恢复保护异常')
        self.label.setToolTip('自动恢复未完成，请及时手动保存。')
        self.host.status.setText('自动恢复未完成，请及时手动保存。')

    def metadata(self):
        e = self.host.engine
        return dict(source_path=e.path or '', display_name=Path(e.path).name if e.path else '未命名文档',
                    dirty=bool(e.dirty), revision=e.revision, page_count=e.page_count,
                    page_index=self.host.index, encrypted=bool(e._encrypted(e.doc)))

    def active_draft(self):
        h = self.host
        if h.view.has_inline and h.inline_context:
            s = h.inline_context
            cursor = h.view.inline_editor.textCursor()
            text, runs = h.view.inline_text(), h.view.inline_runs()
            style = h._inline_document_style(runs, s['style'])
            if (text == s['initial_text'] and runs == s['initial_runs']
                    and max(abs(a-b) for a,b in zip(h.view.inline_rect(), s['initial_rect'])) < .05):
                return None
            value = dict(kind='inline', selection_kind=s['kind'], page=s['page'],
                rect=list(h.view.inline_rect()), source_rect=list(s['rect']),
                initial_rect=list(s['initial_rect']), initial_text=s.get('initial_text', ''),
                text=text, size=style['size'], color=list(style['color']), style=style, runs=runs,
                initial_style=s['initial_style'], initial_runs=s['initial_runs'],
                rotate=s.get('rotate', 0), original_size=s['original_size'],
                original_color=list(s['original_color']), fontname=s.get('font', ''),
                cursor_position=cursor.position(), cursor_anchor=cursor.anchor())
            if s.get('owned_text') is not None:
                value['owned_id'] = s['owned_text']['id']
            return value
        if h.formulas.dialog is not None and h.formulas.target:
            value = h.formulas.dialog.draft()
            return dict(kind='formula', page=h.formulas.target['page'],
                rect=list(h.formulas.target['rect']), text=value.get('text', ''),
                format=value.get('format', 'latex'), size=value.get('size', 24),
                color=value.get('color', '#000000'))
        s = h.selection
        if s and s.get('kind') in {'text', 'newtext', 'annotation', 'ocr'}:
            value = h.text_edit.toPlainText()
            if value != s.get('text', '') or h._sidebar_style_delta:
                style = h._selection_text_style(s)
                return dict(kind='sidebar', selection_kind=s['kind'], page=h.index,
                            rect=list(s['rect']), text=value, size=style['size'], color=list(style['color']),
                            style=style, runs=h._sidebar_text_runs(s, value))
        return None

    def draft(self):
        drafts = []
        for item in [self.active_draft(), self.host.formulas.quick_recovery_draft(),
                     self.recovered_draft, *self.additional_drafts]:
            if item is not None and item not in drafts:
                drafts.append(dict(item))
        if not drafts:
            return None
        primary = drafts.pop(0)
        if drafts:
            primary['extras_json'] = json.dumps(drafts, ensure_ascii=False)
        return primary

    def keep_drafts(self, draft):
        if draft is None:
            self.recovered_draft, self.additional_drafts = None, []
            return
        value = dict(draft)
        extras = json.loads(value.pop('extras_json', '[]'))
        if not isinstance(extras, list) or any(not isinstance(d, dict) for d in extras):
            raise ValueError('恢复草稿列表无效。')
        previous = [d for d in [self.recovered_draft, *self.additional_drafts] if d is not None]
        # Keep model identity when an open text editor already refers to it.
        values = [next((old for old in previous if old == item), item) for item in [value, *extras]]
        self.recovered_draft, self.additional_drafts = values[0], values[1:]
        if self.draft_dialog and [id(d) for d in previous] != [id(d) for d in values]:
            self.draft_dialog.close()
            self.show_draft()

    def snapshot(self, path, revision):
        self.source, self.source_revision = str(path), revision
        self.capture()

    def capture(self):
        if not self.store or self.closed or not self.host.engine.page_count:
            return
        try:
            draft = self.draft()
            if not self.host.engine.dirty and draft is None:
                if self.session:
                    self.saved()
                return
            revision = self.host.engine.revision
            fingerprint = json.dumps([self.metadata(), draft], sort_keys=True, ensure_ascii=False)
            if fingerprint == self.fingerprint:
                return self.latest_future
            if revision != self.source_revision or not self.source:
                self.label.setText('正在准备恢复记录…')
                return
            if self.checkpoint_revision != revision and self.source == self.host.engine.source_path:
                # The external file may have changed since Open. A draft must
                # be paired with the in-memory document, never that new file.
                import pymupdf as fitz
                path = Path(self.host._render_files.name)/f'recovery-{revision}-{time.monotonic_ns()}.pdf'
                self.host.engine.doc.save(str(path), encryption=fitz.PDF_ENCRYPT_KEEP)
                self.source = str(path)
            if self.session is None:
                self.session = self.store.begin_session()
            if self.checkpoint_revision != revision:
                future = self.store.checkpoint_file(self.session, revision, self.source, self.metadata(), draft)
                self.checkpoint_revision = revision
            else:
                future = self.store.update_draft(self.session, revision, self.metadata(), draft)
            self.fingerprint = fingerprint
            self.pending.append((self.session, future))
            self.latest_future = future
            self.label.setText('正在保护修改…')
            return future
        except Exception as error:
            self.failure(error)

    def tick(self):
        for sid, future in self.pending[:]:
            if not future.done():
                continue
            self.pending.remove((sid, future))
            if future.cancelled() or sid != self.session:
                continue
            try:
                result = future.result()
                stamp = datetime.fromtimestamp(result['created_ns']/1e9).strftime('%H:%M:%S')
                self.label.setText('恢复记录 ' + stamp)
                self.label.setToolTip('最近完成的恢复记录：' + stamp + '\n正在写入或尚未记录的最后几秒修改仍可能丢失。')
            except Exception as error:
                self.checkpoint_revision = self.fingerprint = None
                self.failure(error)
        for future, done, failed in self.tasks[:]:
            if future.done():
                self.tasks.remove((future, done, failed))
                try:
                    result = future.result()
                    if done is not None:
                        done(result)
                except Exception as error:
                    failed(error)
        self.capture()

    def reset(self, *, discard=True):
        if self.session and discard and self.store:
            try:
                self.store.discard(self.session)
            except Exception as error:
                self.failure(error)
        self.session = self.source = self.source_revision = self.checkpoint_revision = self.fingerprint = None
        self.latest_future = None
        self.recovered_draft = None
        self.additional_drafts = []
        if self.draft_dialog:
            self.draft_dialog.close()
        self.label.setText('自动恢复')

    def saved(self):
        draft = self.draft()
        if draft is None:
            path, revision = self.source, self.source_revision
            self.reset()
            self.source, self.source_revision = path, revision
        else:
            # Saving the PDF does not apply a sidebar/formula draft. Keep it
            # separately even when refreshing the page clears that editor.
            self.keep_drafts(draft)
            self.capture()

    def before_document_change(self):
        has_draft = self.draft() is not None
        if has_draft:
            future = self.capture()
            try:
                if future is None:
                    raise RuntimeError('没有可用的恢复快照')
                future.result(timeout=2.0)
            except Exception as error:
                raise RuntimeError('草稿的恢复记录尚未保存，暂不能切换或关闭文档。请稍后重试，或先复制草稿。') from error
        return has_draft

    def checkpoint_now(self, timeout=1.0):
        self.capture()
        return self.store.flush(timeout) if self.store else False

    def commit_session(self, _manager=None):
        self.checkpoint_now(1.0)

    def native_event(self, event_type, message):
        if os.name != 'nt' or bytes(event_type) not in (b'windows_generic_MSG', b'windows_dispatcher_MSG'):
            return False, 0
        msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
        if msg.message == 0x11:  # WM_QUERYENDSESSION: never show a modal save prompt.
            self.checkpoint_now(1.0)
            return True, 1
        if msg.message == 0x16:  # WM_ENDSESSION
            if msg.wParam:
                self.ending = True
                self.checkpoint_now(1.0)
                QTimer.singleShot(0, QApplication.instance().quit)
            return True, 0
        if msg.message == 0x218:  # WM_POWERBROADCAST
            if msg.wParam == 4:
                self.checkpoint_now(1.0)
            elif msg.wParam in (7, 18):
                QTimer.singleShot(0, self.tick)
        return False, 0

    def normal_close(self):
        if not self.ending:
            if self.draft() is None:
                self.reset()
            else:
                self.checkpoint_now(1.0)
        self.about_to_quit()

    def about_to_quit(self):
        if self.closed:
            return
        self.capture()
        self.closed = True
        self.timer.stop()
        if self.store:
            self.store.close(1.0)

    def show_records(self, automatic=False):
        if self.restore_pending:
            return
        if self.records_dialog:
            self.records_dialog.raise_()
            return
        if self.recovered_draft is not None and not automatic:
            self.show_draft()
            return
        if not self.store:
            actions = (('保存 PDF', self.host.save_file),) if self.host.engine.doc is not None else ()
            notify(self.host, '自动恢复不可用', self.label.toolTip(), level='alert', actions=actions)
            return

        def list_failed(error):
            notify(self.host, '无法读取恢复记录', str(error), level='alert',
                   actions=(('重试', self.show_records),))

        def loaded(records):
            if not records:
                if not automatic:
                    notify(self.host, '没有可恢复的记录')
                return
            dialog = QDialog(self.host)
            self.records_dialog = dialog
            dialog.finished.connect(lambda: setattr(self, 'records_dialog', None))
            dialog.setWindowTitle('恢复未保存的工作')
            dialog.resize(560, 330)
            layout = QVBoxLayout(dialog)
            layout.addWidget(QLabel('恢复为新副本；原文件保持原样。'))
            listing = QListWidget()
            for record in records:
                name = record['metadata'].get('display_name', '未命名文档')
                stamp = datetime.fromtimestamp(record['created_ns']/1e9).strftime('%m-%d %H:%M:%S')
                listing.addItem(name + '  ·  ' + stamp)
            layout.addWidget(listing)
            listing.setCurrentRow(0)
            row = QHBoxLayout()
            for title, action in [('恢复', 'restore'), ('删除记录', 'discard'), ('稍后', 'later')]:
                button = QPushButton(title)
                if action == 'restore':
                    button.setObjectName('primary')
                row.addWidget(button)
                def clicked(_checked=False, action=action):
                    index = listing.currentRow()
                    if action == 'later' or index < 0:
                        dialog.close()
                        return
                    sid = records[index]['session_id']
                    if action == 'discard':
                        choice = choose_modal(dialog, '删除恢复记录', '这份未保存工作的恢复记录将被永久删除。',
                                              (('discard', '删除记录'), ('cancel', '取消')),
                                              default='cancel', cancel='cancel')
                        if choice != 'discard':
                            return
                        self._discard_record(sid)
                        dialog.close()
                    elif self.host.unsaved():
                        dialog.close()
                        self.restore_pending = True
                        def finish_load(result):
                            try:
                                self.restore(result)
                            finally:
                                self.restore_pending = False
                        def load_failed(error):
                            self.restore_pending = False
                            notify(self.host, '未能恢复记录', str(error), level='alert',
                                   actions=(('查看恢复记录', self.show_records),))
                        self.tasks.append((background(lambda: self.store.load(sid)), finish_load, load_failed))
                button.clicked.connect(clicked)
            layout.addLayout(row)
            dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            dialog.open()
        self.tasks.append((background(self.store.list_recoverable), loaded, list_failed))

    def _discard_record(self, session_id):
        def failed(error):
            notify(self.host, '未能删除恢复记录', str(error), level='alert',
                   actions=(('重试', lambda: self._discard_record(session_id)),))

        try:
            future = self.store.discard(session_id)
        except (OSError, RecoveryError) as error:
            failed(error)
        else:
            self.tasks.append((future, None, failed))

    def restore(self, record):
        import pymupdf as fitz
        if not self.host.unsaved():
            return
        data = record['pdf_bytes']
        with fitz.open(stream=data, filetype='pdf') as probe:
            encrypted = bool(probe.needs_pass or (probe.metadata.get('encryption')
                             and not (probe.permissions & fitz.PDF_PERM_MODIFY)))
        password = ''
        if encrypted:
            password, ok = QInputDialog.getText(self.host, '恢复加密 PDF', '输入文档密码', QLineEdit.EchoMode.Password)
            if not ok:
                return
            if not self.host.unsaved():
                return
        preserve = self.before_document_change()
        self.host.engine.restore_recovery(data, password)
        self.host._reset_formula_sidebar()
        self.reset(discard=not preserve)
        h = self.host
        h.index = min(max(0, int(record['metadata'].get('page_index', 0))), h.engine.page_count-1)
        h.selection = h.inline_context = None
        h.ocr_lines.clear()
        self.keep_drafts(record.get('draft'))
        h.refresh()
        h.status.setText('已恢复未保存的副本，请核对后另存为。')
        # Keep the original recovery until the new checkpoint is durable. The
        # user may explicitly delete it later; a failed restore never removes it.
        if self.recovered_draft:
            self.show_draft()

    def show_draft(self):
        if self.draft_dialog:
            self.draft_dialog.show()
            self.draft_dialog.raise_()
            return
        draft = self.recovered_draft
        if not draft:
            return
        dialog = QDialog(self.host)
        self.draft_dialog = dialog
        dialog.setWindowTitle('恢复的编辑草稿')
        dialog.resize(520, 320)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(f'第 {int(draft.get("page", 0))+1} 页 · 草稿尚未写入 PDF，可复制后继续编辑。'))
        tabs = QTabWidget()
        for index, item in enumerate([draft, *self.additional_drafts]):
            editor = QPlainTextEdit(str(item.get('text', '')))
            if 'runs' in item:
                editor.setReadOnly(True)
            else:
                editor.textChanged.connect(lambda item=item, editor=editor: item.update(text=editor.toPlainText()))
            tabs.addTab(editor, f'草稿 {index+1} · 第 {int(item.get("page", 0))+1} 页')
        layout.addWidget(tabs)
        row = QHBoxLayout()
        resume = QPushButton('继续编辑')
        resume.setObjectName('primary')
        items = [draft, *self.additional_drafts]
        def can_resume(item):
            return item.get('kind') == 'inline' and 'runs' in item and 'initial_runs' in item
        def update_resume(index):
            resume.setEnabled(can_resume(items[index]))
        def resume_editor():
            item = items[tabs.currentIndex()]
            try:
                resumed = self.host.resume_inline_draft(item)
            except ValueError as error:
                notify(dialog, '未能继续编辑', str(error), level='alert',
                       actions=(('复制草稿', copy_text), ('保存草稿…', save_text)))
                return
            if resumed:
                remaining = [value for value in items if value is not item]
                self.recovered_draft = remaining[0] if remaining else None
                self.additional_drafts = remaining[1:]
                dialog.close()
                self.capture()
        tabs.currentChanged.connect(update_resume)
        update_resume(tabs.currentIndex())
        resume.clicked.connect(resume_editor)
        row.addWidget(resume)
        copy = QPushButton('复制草稿')
        copy.setIcon(ribbon_icon('copy'))
        def copy_text():
            QApplication.clipboard().setText(tabs.currentWidget().toPlainText())
        copy.clicked.connect(copy_text)
        row.addWidget(copy)
        save = QPushButton('保存草稿…')
        save.setIcon(ribbon_icon('save'))
        def save_text():
            path, _ = QFileDialog.getSaveFileName(dialog, '保存恢复草稿', '恢复草稿.txt', '文本文件 (*.txt)')
            if path:
                try:
                    Path(path).write_text(tabs.currentWidget().toPlainText(), encoding='utf-8')
                except OSError as error:
                    notify(dialog, '未能保存恢复草稿', str(error), level='alert',
                           actions=(('另选保存位置…', save_text),))
        save.clicked.connect(save_text)
        row.addWidget(save)
        discard = QPushButton('丢弃全部草稿')
        discard.setIcon(ribbon_icon('delete'))
        def discard_text():
            choice = choose_modal(dialog, '丢弃草稿', '这些草稿尚未写入 PDF。',
                                  (('discard', '丢弃全部草稿'), ('cancel', '取消')),
                                  default='cancel', cancel='cancel')
            if choice == 'discard':
                self.recovered_draft = None
                self.additional_drafts = []
                dialog.close()
                self.capture()
        discard.clicked.connect(discard_text)
        row.addWidget(discard)
        layout.addLayout(row)
        dialog.finished.connect(lambda: setattr(self, 'draft_dialog', None))
        dialog.show()
