"""Small widgets shared by the screens. Their look is in modern.qss."""
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


def muted_label(text: str) -> QLabel:
    """Create a label styled for secondary information.

    Args:
        text: Text to display in the label.

    Returns:
        A QLabel with its ``role`` property set to ``"muted"``.
    """
    label = QLabel(text)
    label.setProperty("role", "muted")
    return label


class EmptyState(QWidget):
    """A centered title and message, optionally with a button below."""

    def __init__(self, title: str, message: str, action: Optional[QWidget] = None,
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        title_label = QLabel(title)
        title_label.setProperty("role", "title")

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addStretch()
        layout.addWidget(title_label, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(muted_label(message), 0, Qt.AlignmentFlag.AlignHCenter)
        if action is not None:
            layout.addSpacing(6)
            layout.addWidget(action, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
