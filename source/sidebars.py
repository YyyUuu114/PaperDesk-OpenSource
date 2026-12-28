"""Reversible sidebar widths. No document, editing or request state lives here."""
from PySide6.QtCore import QEvent, QObject, QEasingCurve, QSignalBlocker, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtWidgets import QApplication, QDockWidget, QFrame, QToolButton, QWidget
from ribbon_controls import motion_enabled
from ribbon_icons import ribbon_icon


RAIL_WIDTH = 24
COMPACT_WIDTH = 920
_ANIMATION_MS = 150
_MIN_ANIMATION_MS = 55


class SidebarPane(QWidget):
    toggleRequested = Signal()

    def __init__(self, content, side, parent=None):
        super().__init__(parent)
        self.side = side
        self.content = content
        self._content_width = 200
        self._clipping = False
        self.clip = QWidget(self)
        content.setParent(self.clip)
        self.rail = QFrame(self)
        self.rail.setStyleSheet('background:#f0eee9; border:0;')
        self.toggle_button = QToolButton(self.rail)
        self.toggle_button.setGeometry(2, 4, RAIL_WIDTH - 4, 30)
        self.toggle_button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.toggle_button.setIconSize(QSize(16, 16))
        self.toggle_button.setStyleSheet(
            'QToolButton {border:1px solid transparent; border-radius:4px; padding:0; background:transparent;}'
            'QToolButton:hover {background:#e1e4e0;}'
            'QToolButton:pressed {background:#d1d7d0;}'
            'QToolButton:focus {border-color:#53625c;}')
        self.toggle_button.clicked.connect(self.toggleRequested)
        self.set_expanded_target(True)

    def minimumSizeHint(self):
        return QSize(RAIL_WIDTH, 0)

    def sizeHint(self):
        return QSize(self._content_width + RAIL_WIDTH, 300)

    def set_expanded_target(self, expanded):
        name = '页面侧栏' if self.side == 'left' else '内容与阅读侧栏'
        action = '收起' if expanded else '展开'
        left = (self.side == 'left') == expanded
        self.toggle_button.setIcon(ribbon_icon('chevron_left' if left else 'chevron_right'))
        self.toggle_button.setToolTip(action + name)
        self.toggle_button.setAccessibleName(action + name)

    def begin_clip(self, expanded_width):
        self._clipping = True
        self._content_width = max(1, expanded_width - RAIL_WIDTH)
        self.content.show()
        self._position()

    def finish_clip(self, expanded):
        self._clipping = not expanded
        if not expanded:
            focus = QApplication.focusWidget()
            if focus is self.content or (focus is not None and self.content.isAncestorOf(focus)):
                self.toggle_button.setFocus(Qt.FocusReason.OtherFocusReason)
        self.content.setVisible(expanded)
        self._position()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position()

    def _position(self):
        available = max(0, self.width() - RAIL_WIDTH)
        if not self._clipping:
            self._content_width = available
        # Clip complete controls at the outside edge instead of compressing
        # their layouts/scrollbars on every animation frame.
        if self.side == 'left':
            self.clip.setGeometry(0, 0, available, self.height())
            self.rail.setGeometry(available, 0, RAIL_WIDTH, self.height())
            offset = available - self._content_width
        else:
            self.rail.setGeometry(0, 0, RAIL_WIDTH, self.height())
            self.clip.setGeometry(RAIL_WIDTH, 0, available, self.height())
            offset = 0
        self.content.setGeometry(offset, 0, self._content_width, self.height())


class SidebarDock(QDockWidget):
    """Keep QMainWindow/resizeDocks compatibility without float/close chrome."""
    def __init__(self, title, parent):
        super().__init__(title, parent)
        self.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea)
        self.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        title_bar = QWidget(self)
        title_bar.setFixedHeight(0)
        self.setTitleBarWidget(title_bar)
        self.toggleViewAction().setEnabled(False)


class SidebarController(QObject):
    animationActiveChanged = Signal(bool)
    expandedChanged = Signal(bool)
    opening = Signal()

    def __init__(self, pane, *, splitter=None, dock=None, window=None,
                 minimum=194, maximum=294, default=224, parent=None):
        super().__init__(parent or pane)
        self.pane, self.splitter, self.dock, self.window = pane, splitter, dock, window
        self.minimum, self.maximum = minimum, maximum
        self.expanded_width = default
        self.expanded = True
        self.animating = False
        self._wide_state = None
        pane.installEventFilter(self)
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(_ANIMATION_MS)
        self.animation.setEasingCurve(QEasingCurve.Type.OutSine)
        self.animation.valueChanged.connect(lambda value: self._set_width(round(value)))
        self.animation.finished.connect(self._finished)
        pane.toggleRequested.connect(self.toggle)
        self._constraints(minimum, maximum)

    def _width(self):
        return self.dock.width() if self.dock is not None else self.pane.width()

    def eventFilter(self, watched, event):
        # QMainWindow may squeeze both panes before delivering its resizeEvent.
        # Keep only actual wide-window widths, never the squeezed intermediate.
        if (event.type() == QEvent.Type.Resize and self._wide_state is None
                and not self.animating and self.expanded and self.pane.window().width() >= COMPACT_WIDTH):
            self.expanded_width = max(self.minimum, min(self.maximum, event.size().width()))
        return False

    def _constraints(self, minimum, maximum):
        target = self.dock if self.dock is not None else self.pane
        # Set maximum first on shrinking, minimum first on growing.
        if minimum < target.minimumWidth():
            target.setMinimumWidth(minimum)
        if maximum != target.maximumWidth():
            target.setMaximumWidth(maximum)
        if minimum != target.minimumWidth():
            target.setMinimumWidth(minimum)

    def _set_width(self, width, *, force=False):
        if not force and width == self._width():
            return
        if self.splitter is not None:
            sizes = self.splitter.sizes()
            total = sum(sizes)
            self.splitter.setSizes([width, max(1, total - width)])
        elif self.window is not None:
            self.window.resizeDocks([self.dock], [width], Qt.Orientation.Horizontal)

    def toggle(self):
        self.set_expanded(not self.expanded)

    def set_compact(self, compact):
        if compact == (self._wide_state is not None):
            return
        if compact:
            self._wide_state = (self.expanded, self.expanded_width)
            self.expanded_width = self.minimum
            self.settle(False)
        else:
            expanded, self.expanded_width = self._wide_state
            self._wide_state = None
            self.settle(expanded)

    def settle(self, expanded):
        self.animation.stop()
        self.expanded = expanded
        self.pane.set_expanded_target(expanded)
        self._finished()

    def set_expanded(self, expanded):
        expanded = bool(expanded)
        if expanded and not self.expanded:
            self.opening.emit()
        if expanded == self.expanded:
            if self.animating and not motion_enabled(self.pane):
                self.animation.stop()
                self._finished()
            return
        current = self._width()
        if self.expanded and not self.animating and self._wide_state is None:
            self.expanded_width = max(self.minimum, min(self.maximum, current))
        self.animation.stop()
        self.expanded = expanded
        target = self.expanded_width if expanded else RAIL_WIDTH
        self.pane.set_expanded_target(expanded)
        distance = abs(target - current)
        if not self.animating:
            self.pane.begin_clip(self.expanded_width)
        if distance <= 1 or not motion_enabled(self.pane):
            self._finished()
            return
        if not self.animating:
            self.animating = True
            self.animationActiveChanged.emit(True)
            if self.splitter is not None:
                self.splitter.handle(1).setEnabled(False)
            # The splitter/dock can size directly between these endpoints.
            # Changing both width constraints per tick caused extra layouts.
            self._constraints(RAIL_WIDTH, self.maximum)
        full_distance = max(1, self.expanded_width - RAIL_WIDTH)
        with QSignalBlocker(self.animation):
            self.animation.setDuration(max(_MIN_ANIMATION_MS, round(_ANIMATION_MS * min(1., distance / full_distance))))
            self.animation.setStartValue(float(current))
            self.animation.setEndValue(float(target))
            self.animation.setCurrentTime(0)
        # Overwrite any pending dock layout from the previous direction.
        self._set_width(current, force=True)
        self.animation.start()

    def _finished(self):
        was_animating = self.animating
        target = self.expanded_width if self.expanded else RAIL_WIDTH
        # Dock resize requests are deferred. Pin the endpoint once so reduced
        # motion and the final animation frame both settle synchronously.
        self._constraints(target, target)
        self._set_width(target, force=True)
        if self.expanded and self._wide_state is None:
            self._constraints(self.minimum, self.maximum)
        self.pane.finish_clip(self.expanded)
        if self.splitter is not None:
            self.splitter.handle(1).setEnabled(self.expanded)
        self.animating = False
        if was_animating:
            self.animationActiveChanged.emit(False)
        self.expandedChanged.emit(self.expanded)
