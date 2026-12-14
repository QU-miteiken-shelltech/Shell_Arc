from __future__ import annotations

from typing import Any

from PySide6.QtCore import QT_TRANSLATE_NOOP, QByteArray, QCoreApplication, QMimeData, QPoint, Qt
from PySide6.QtGui import QDrag, QMouseEvent
from PySide6.QtWidgets import QApplication, QLabel


# the keys of "info" stay in English (the code reads them); these are only for lupdate
INFO_KEYS = (
    QT_TRANSLATE_NOOP("BlockLabel", "Property"),
    QT_TRANSLATE_NOOP("BlockLabel", "Type"),
    QT_TRANSLATE_NOOP("BlockLabel", "Value"),
)


class BlockLabel(QLabel):

    def __init__(self,
                 info: dict,
                 data: Any,
                 parent=None,
                 *,
                 name: str | None = None
                 ):
        super().__init__(text="\n".join([f"{QCoreApplication.translate('BlockLabel', k)}: {v}" for k, v in info.items()]), parent=parent)
        self.setStyleSheet(
            "QLabel {"
            "   background-color: white;"
            "   color: black;"
            "   border-radius: 6px;"
            "   padding: 10px;"
            "   font-size: 14px;"
            "}"
        )
        self.info = info
        self.data = data
        self.block_name = name if name else "obj"
        self.adjustSize()
        self._drag_start: QPoint | None = None

    def mousePressEvent(self, event: QMouseEvent):
        """Record the drag start position on a left mouse press.

        Args:
            event: Qt mouse press event.
        """
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        """Start a drag operation once movement exceeds the drag threshold.

        Args:
            event: Qt mouse move event.
        """
        if event.buttons() & Qt.MouseButton.LeftButton and self._drag_start is not None:
            moved = (event.position().toPoint() - self._drag_start).manhattanLength()
            if moved >= QApplication.startDragDistance():
                hot_spot = self._drag_start
                self._drag_start = None
                self._start_drag(hot_spot)
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        """Clear any stored drag start position and forward the release event.

        Args:
            event: Qt mouse release event.
        """
        self._drag_start = None
        super().mouseReleaseEvent(event)

    def _start_drag(self, hot_spot: QPoint) -> None:
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(
            "application/x-expression-block-label", 
            QByteArray(self.block_name.encode("utf-8"))
        )
        drag.setMimeData(mime)
        drag.setPixmap(self.grab())
        drag.setHotSpot(hot_spot)
        drag.exec(Qt.DropAction.CopyAction)

