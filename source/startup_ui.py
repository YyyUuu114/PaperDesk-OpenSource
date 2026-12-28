"""Early, non-interactive feedback for the normal GUI entry point."""
import sys
import time

from PySide6.QtCore import Qt, QEventLoop
from PySide6.QtGui import QCursor, QFont, QFontDatabase, QGuiApplication, QPixmap
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout

from branding import asset_path


def configure_interface_font(application):
    """Use installed UI families without a QSS font-family list."""
    font = QFont(application.font())
    installed = {family.casefold(): family for family in QFontDatabase.families()}
    families = [installed[name.casefold()] for name in ('Noto Sans SC', 'Microsoft YaHei UI', 'Segoe UI')
                if name.casefold() in installed]
    if families:
        font.setFamilies(families + [family for family in font.families() if family not in families])
    font.setPixelSize(13)
    font.setWeight(QFont.Weight.Normal)
    application.setFont(font)


class StartupUI:
    def __init__(self, started_at):
        self.started_at = started_at
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
        self.app = QApplication(sys.argv)
        self.app.setApplicationName('PaperDesk')
        configure_interface_font(self.app)
        self.panel = None

    def stage(self, message):
        if self.panel is None:
            if time.monotonic() - self.started_at < .45:
                return
            flags = (Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint
                     | Qt.WindowType.WindowDoesNotAcceptFocus)
            self.panel = QFrame(None, flags)
            self.panel.setObjectName('startupPanel')
            self.panel.setWindowTitle('PaperDesk')
            self.panel.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            self.panel.setStyleSheet("""
                QFrame#startupPanel {background:#faf9f6; border:1px solid #d5d3cb;}
                QLabel {color:#333b3c; background:transparent; border:none;}
                QLabel#startupTitle {font-size:16px; font-weight:500;}
                QLabel#startupStatus {font-size: 13px;}
            """)
            row = QHBoxLayout(self.panel)
            row.setContentsMargins(24, 20, 24, 20)
            row.setSpacing(16)
            icon = QLabel()
            icon.setFixedSize(48, 48)
            icon.setScaledContents(True)
            icon.setPixmap(QPixmap(str(asset_path('paperdesk-128.png'))))
            row.addWidget(icon)
            labels = QVBoxLayout()
            title = QLabel('PaperDesk')
            title.setObjectName('startupTitle')
            labels.addWidget(title)
            self.status = QLabel()
            self.status.setObjectName('startupStatus')
            labels.addWidget(self.status)
            row.addLayout(labels, 1)
            self.panel.resize(310, 100)
            screen = self.app.screenAt(QCursor.pos()) or self.app.primaryScreen()
            if screen is not None:
                frame = self.panel.frameGeometry()
                frame.moveCenter(screen.availableGeometry().center())
                self.panel.move(frame.topLeft())
        self.status.setText(message)
        self.panel.show()
        self.app.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    def close(self):
        if self.panel is not None:
            self.panel.close()
            self.panel = None
