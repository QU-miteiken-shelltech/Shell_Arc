from __future__ import annotations
from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QPushButton, QTextEdit, QWidget,
)
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtCore import Signal

if TYPE_CHECKING:
    from shellarc_client.ui.graph_ops.node_editor import MSKDN_NodeWidget
from shellarc_client.ui.graph_ops.block_label import BlockLabel
from shellarc_client.ui.editor_ops.expr_editor import InlineExpressionEditor


class BlockLabelDropArea(QWidget):
    label_dropped_signal = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event: QDragEnterEvent):
        """Accept drag-enter events originating from a ``BlockLabel`` widget.

        Args:
            event: Qt drag-enter event.
        """
        if isinstance(event.source(), BlockLabel):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        """Emit ``label_dropped_signal`` with the dropped ``BlockLabel`` metadata.

        Args:
            event: Qt drop event.
        """
        block_label = event.source()
        if isinstance(block_label, BlockLabel):
            self.label_dropped_signal.emit(block_label.info)
            event.acceptProposedAction()


class NodePropertyEditor(QDialog):
    def __init__(self, 
                 node_widget: MSKDN_NodeWidget, 
                 parent=None
                 ):
        super().__init__(parent)
        self.setFixedWidth(700)
        self.metanode = node_widget.metanode

        self.dialog_lo = QHBoxLayout()

        metanode_view_lo = QVBoxLayout()
        metanode_view_lo.setContentsMargins(0, 0, 0, 0)
        for vnode in node_widget.metanode:
            property_label = BlockLabel(
                info={
                    "Property": vnode.prop.prop_name,
                    "Type": vnode.address.type.type_name,
                    "Value": vnode.address.value
                },
                data=vnode.prop,
                name=vnode.prop.prop_name
            )
            metanode_view_lo.addWidget(property_label)
            metanode_view_lo.addStretch()

        self.dialog_lo.addLayout(metanode_view_lo)

        metanode_view = BlockLabelDropArea()
        metanode_view.label_dropped_signal.connect(self._label_dropped_to_editor)
        expr_lo = QVBoxLayout(metanode_view)
        self.expr_widget = InlineExpressionEditor(
            affiliated_container=self.metanode,
            has_title=False,
            expression=node_widget.expression,
            base_color=node_widget.base_color,
            parent=self
        )
        expr_lo.addWidget(self.expr_widget)
        confirm_btn = QPushButton(self.tr("Confirm"))
        confirm_btn.setAutoDefault(False)
        confirm_btn.clicked.connect(self.accept)
        expr_lo.addWidget(confirm_btn)
        self.dialog_lo.addWidget(metanode_view)
        
        self.setLayout(self.dialog_lo)

    def _label_dropped_to_editor(self, label_info: dict):
        current_cursor = self.expr_widget.expression_editor.textCursor()
        current_cursor.insertText(label_info.get("Property"))
        self.expr_widget.expression_editor.setTextCursor(current_cursor)

class WirePropertyEditor(QDialog):
    def __init__(self, wire_widget, parent=None):
        super().__init__(parent)
        self.setFixedSize(500, 300)
        self.wire_widget = wire_widget

        self.dialog_lo = QVBoxLayout()
        self.expression_editor = QTextEdit("")
        self.expression_editor.setPlainText(
            "" if self.wire_widget.wire_expression is None else self.wire_widget.wire_expression
        )
        self.dialog_lo.addWidget(self.expression_editor)
        set_expression_btn = QPushButton(self.tr("Set"))
        set_expression_btn.setAutoDefault(False)
        set_expression_btn.clicked.connect(self._set_wire_expression)
        self.dialog_lo.addWidget(set_expression_btn)
        self.setLayout(self.dialog_lo)

    def _set_wire_expression(self):
        self.wire_widget.wire_expression = self.expression_editor.toPlainText()
