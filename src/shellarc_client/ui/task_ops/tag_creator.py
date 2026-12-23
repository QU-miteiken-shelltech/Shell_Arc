from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QVBoxLayout, QLabel, QPushButton, 
    QDialog, QHBoxLayout, QCheckBox
)

from shellarc_msk.mskob.container_obj import MSK_Container
from shellarc_client.ui.editor_ops.expr_editor import InlineExpressionEditor, InlineExpressionExecutorMixin
from shellarc_engine.mount import mount_file_manager


class CustomTag(InlineExpressionExecutorMixin, QLabel):
    tag_changed_sig = Signal()

    def __init__(self, 
                 title: str, 
                 affiliated_container: MSK_Container,
                 base_color: Optional[str]="#16a085",
                 expression: Optional[str]=None, 
                 parent=None):
        self.title = title
        super().__init__(
            title, parent, 
            affiliated_container=affiliated_container,
            base_color=base_color, 
            expression=expression
        )

    def mouseDoubleClickEvent(self, event):
        """Open the tag editor dialog on double-click and emit a change signal if accepted.

        Args:
            event: Mouse double-click event passed by Qt.
        """
        result = TagCreatorDialog(
            title=self.title, 
            expression=self.expression,
            base_color=self.base_color,
            parent=self.parentWidget().parentWidget()
        ).exec()
        super().mouseDoubleClickEvent(event)
        if result == QDialog.DialogCode.Accepted:
            self.tag_changed_sig.emit()


class TagCreatorDialog(QDialog):
    def __init__(self, 
                 title: Optional[str]=None, 
                 expression: Optional[str]=None, 
                 base_color: Optional[str]="#16a085",
                 parent=None):
        super().__init__(parent=parent)
        self.parent_obj = parent
        self.affiliated_container: MSK_Container = self.parent_obj.affiliated_container
        self.title = title
        self.expression = expression
        self.base_color = base_color

        self.dialog_lo = QVBoxLayout()
        self.expr_editor = InlineExpressionEditor(
            affiliated_container=self.affiliated_container,
            has_title=True,
            title=self.title,
            expression=self.expression,
            base_color=self.base_color,
            parent=self
        )
        self.dialog_lo.addWidget(self.expr_editor)

        self.dialog_lo.addSpacing(5)
        create_btn_lo = QHBoxLayout()
        self.create_as_common_checkbox = QCheckBox("Create as common")
        self.create_as_common_checkbox.setChecked(False)
        create_btn_lo.addWidget(self.create_as_common_checkbox)
        create_btn = QPushButton(self.tr("Create"))
        create_btn.setAutoDefault(False)
        create_btn.clicked.connect(self._create_tag)
        create_btn_lo.addWidget(create_btn)
        self.dialog_lo.addLayout(create_btn_lo)

        if self.title is not None:
            delete_btn = QPushButton(self.tr("Delete"))
            delete_btn.setAutoDefault(False)
            delete_btn.clicked.connect(self._delete_tag)
            self.dialog_lo.addWidget(delete_btn)

        self.setLayout(self.dialog_lo)

    def _create_tag(self):
        if self.title is None:
            self.title=self.expr_editor.title_input.text() if self.expr_editor.title_input.text() else "MyTag"
        self.expression = self.expr_editor.expression_editor.toPlainText()
        self.base_color = self.expr_editor.base_color
        mount_file_manager.write_tag_info(
            file_path=self.parent_obj.file_path,
            new_tag_title=self.title,
            new_tag_expression=self.expression,
            new_tag_basecolor=self.base_color,
            as_common=self.create_as_common_checkbox.isChecked()
        )
        self.accept()

    def _delete_tag(self):
        if self.title is None:
            return
        mount_file_manager.delete_tag_info(
            file_path=self.parent_obj.file_path,
            tag_title=self.title
        )
        self.accept()
