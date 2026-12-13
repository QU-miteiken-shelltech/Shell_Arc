from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel
)

from shellarc_client.style.widgets import EmptyState

class ChatOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lo = QVBoxLayout(self)
        self.lo.addWidget(EmptyState(self.tr("Chat"), self.tr("Coming soon")))
        self.setLayout(self.lo)