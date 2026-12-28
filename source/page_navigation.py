"""Route canvas wheel gestures through the document's existing page selection."""
from PySide6.QtCore import QObject, Slot


class PageWheelNavigator(QObject):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        host.view.pageStepRequested.connect(self.step)

    def _has_sidebar_draft(self):
        h = self.host
        selection = h.selection
        return bool(selection and selection.get('kind') in {'text', 'newtext', 'annotation', 'ocr'}
                    and (h.text_edit.toPlainText() != selection.get('text', '') or h._sidebar_style_delta))

    @Slot(int)
    def step(self, direction):
        h = self.host
        if (direction not in (-1, 1) or not h.engine.page_count or h.busy
                or h._document_locked() or h.view.has_inline or self._has_sidebar_draft()
                or h.formulas.dialog is not None):
            return False
        target = h.index + direction
        if not 0 <= target < h.engine.page_count:
            return False
        document, revision = h.engine.doc, h.engine.revision
        h.pages.setCurrentRow(target)
        if h.index != target or h.engine.doc is not document or h.engine.revision != revision:
            return False
        h.view.scroll_to_page_edge(direction)
        return True
