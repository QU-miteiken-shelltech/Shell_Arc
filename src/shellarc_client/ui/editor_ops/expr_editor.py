from typing import Optional, Any, overload, TYPE_CHECKING
import inspect

from PySide6.QtWidgets import (
    QHBoxLayout, QVBoxLayout, QLabel, 
    QPushButton, QColorDialog, QPlainTextEdit, 
    QCompleter, QLineEdit, QWidget
)
from PySide6.QtGui import QColor, QTextCursor, QKeyEvent
from PySide6.QtCore import Qt, QStringListModel

from shellarc_msk.mskob.container_obj import MSK_Container
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskdn.metanode import MSKDN_Metanode

if TYPE_CHECKING:
    _MixinBase = QWidget
else:
    _MixinBase = object

    
class InlineExpressionExecutorMixin(_MixinBase):
    def __init__(self, 
                 *args,
                 affiliated_container: MSK_Container | MSKDN_Metanode,
                 base_color: Optional[str]="#16a085",
                 expression: Optional[str]=None,
                 **kwargs
                 ):
        super().__init__(*args, **kwargs)
        self.affiliated_container = affiliated_container
        self.expression = expression
        self.base_color = base_color
        self.set_base()
        if self.expression is not None:
            self._eval_expressions()

    def _eval_expressions(self):
        working_expression = self.expression
        try:
            existing_properties = self.affiliated_container.get_existing_properties()
            existing_properties_dict: dict[str, MSK_Property] = { prop.prop_name : prop for prop in existing_properties }
            for prop_name in sorted([pname for pname in existing_properties_dict], key=len, reverse=True):
                if working_expression:  
                    working_expression = working_expression.replace(
                        prop_name, 
                        (f"self.affiliated_container.request_entity_from_str(prop_name=\"{prop_name}\", "
                         f"type_name=\"{existing_properties_dict[prop_name].prop_type.type_name}\")"
                         ".address.value")
                    )
            internal_funcs = [
                name
                for name, obj in InlineExpressionExecutorMixin.__dict__.items()
                if ((inspect.isfunction(obj) or isinstance(obj, (classmethod, staticmethod))) and
                    name.startswith("set"))
            ]
            for func_name in sorted(internal_funcs, key=len, reverse=True):
                if working_expression:  
                    working_expression = working_expression.replace(func_name, f"self.{func_name}")
            exec(working_expression)
        except Exception as e:
            self.set_base()
            print(f"Expression error {e}")
            # QMessageBox.warning(
            #     self,
            #     "Expression invalid", 
            #     f"The tag expression of tag {self.title} is invalid\nError : {e}"
            # )
        finally:
            print(working_expression)

    def set_base(self):
        """Apply the default QLabel stylesheet using ``self.base_color``."""
        self.setStyleSheet(
            "QLabel {"
            f"   background-color: {self.base_color};"
            "   color: white;"
            "   padding: 2px;"
            "   font-size: 14px;"
            "}"
        )

    def set_color(self, hex_code: str):
        """Set the background color via stylesheet.

        Args:
            hex_code: CSS color string (for example, a hex color code).
        """
        self.setStyleSheet(
            f"background-color: {hex_code};"
        )

    def set_fontcolor(self, hex_code: str):
        """Set the foreground text color via stylesheet.

        Args:
            hex_code: CSS color string (for example, a hex color code).
        """
        self.setStyleSheet(
            f"color: {hex_code};"
        )

    def set_text(self, text: str):
        """Set the displayed text on the widget.

        Args:
            text: Text string to display.
        """
        self.setText(text)

    def set_fontsize(self, fontsize: int):
        """Set the font size in pixels via stylesheet.

        Args:
            fontsize: Font size in pixels.
        """
        self.setStyleSheet(f"font-size: {fontsize}px;")

    def set_padding(self, fontsize: int):
        """Set the widget padding in pixels via stylesheet.

        Args:
            fontsize: Padding size in pixels.
        """
        self.setStyleSheet(f"padding: {fontsize}px;")


class CompletionPlainTextEdit(QPlainTextEdit):
    _POPUP_KEYS = (
        Qt.Key.Key_Return,
        Qt.Key.Key_Enter,
        Qt.Key.Key_Tab,
        Qt.Key.Key_Backtab,
        Qt.Key.Key_Escape,
    )

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._completer: Optional[QCompleter] = None

    def set_completer(self, completer: QCompleter) -> None:
        """Attach a completer whose popup keys should be intercepted.

        Args:
            completer: Completer instance associated with this editor.
        """
        self._completer = completer

    def keyPressEvent(self, event: QKeyEvent):
        """Defer navigation/confirmation keys to an active completer popup.

        Ignores Return, Enter, Tab, Backtab, and Escape when the completer popup
        is visible; otherwise forwards the event to ``QPlainTextEdit``.

        Args:
            event: Qt key press event.
        """
        completer = self._completer
        if (
            completer is not None
            and completer.popup().isVisible()
            and event.key() in self._POPUP_KEYS
        ):
            event.ignore()
            return
        super().keyPressEvent(event)


class InlineExpressionEditor(QWidget):
    def __init__(self, 
                 affiliated_container: MSK_Container | MSKDN_Metanode,
                 has_title: bool=True,
                 title: Optional[str]=None, 
                 expression: Optional[str]=None, 
                 base_color: Optional[str]=None, 
                 target_parent=None, 
                 parent=None):
        super().__init__(parent=parent)
        print(self.parentWidget());print("***")
        self.affiliated_container = affiliated_container
        self.title = title
        self.expression = expression
        self.target_parent = target_parent
        editor_lo = QVBoxLayout()

        base_color_lo = QHBoxLayout()
        base_color_label = QLabel(self.tr("Base color : "))
        base_color_lo.addWidget(base_color_label)
        self.base_color = base_color if base_color is not None else "#16a085"
        self.base_color_btn = QPushButton(self.tr("Select"))
        self.base_color_btn.setAutoDefault(False)
        if base_color is not None:
            self._show_color_on(self.base_color_btn, QColor(base_color))
        self.base_color_btn.clicked.connect(
            lambda: self._open_color_dialog(target_object=self.base_color_btn)
        )
        base_color_lo.addWidget(self.base_color_btn)
        editor_lo.addLayout(base_color_lo)
        editor_lo.addSpacing(5)

        self.usable_properties = {prop.prop_name : prop for prop in self.affiliated_container.get_existing_properties()}
        usable_properties_label = QLabel(self.tr("Usable properties : ") + "\n" + " / ".join([p for p in self.usable_properties]))
        editor_lo.addWidget(usable_properties_label)

        if has_title:
            title_lo = QHBoxLayout()
            if self.title is None:
                tag_title_label = QLabel(self.tr("Tag title : "))
                title_lo.addWidget(tag_title_label)
                self.title_input = QLineEdit("")
                self.title_input.setPlaceholderText(self.tr("Tag title ..."))
                title_lo.addWidget(self.title_input)
            else:
                tag_title_label = QLabel(self.tr("Tag title : {0}").format(self.title))
                title_lo.addWidget(tag_title_label)
            editor_lo.addLayout(title_lo)

        self.expression_editor = CompletionPlainTextEdit("")
        self.expression_editor.setPlaceholderText(self.tr("Tag expression ..."))
        if self.expression is not None:
            self.expression_editor.setPlainText(self.expression)
        preset_func_list = [
            name
            for name, obj in InlineExpressionExecutorMixin.__dict__.items()
            if ((inspect.isfunction(obj) or isinstance(obj, (classmethod, staticmethod))) and 
                name.startswith("set"))
        ]
        completer_model = QStringListModel([p for p in self.usable_properties] + preset_func_list, self)

        self._completer = QCompleter(completer_model, self)
        self._completer.setWidget(self.expression_editor)
        self.expression_editor.set_completer(self._completer)  
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._inserting_completion = False
        self._completer.activated.connect(self._insert_completion)
        self.expression_editor.textChanged.connect(self._update_completer)

        editor_lo.addWidget(self.expression_editor)

        color_pick_lo = QHBoxLayout()
        color_pick_lo.addStretch()
        color_pick_btn = QPushButton(self.tr("Color"))
        color_pick_btn.setAutoDefault(False)
        color_pick_btn.clicked.connect(self._color_code_input)
        color_pick_lo.addWidget(color_pick_btn)
        editor_lo.addLayout(color_pick_lo)

        self.setLayout(editor_lo)

    @overload
    def _open_color_dialog(self, target_object: Any) -> None:
        ...

    @overload
    def _open_color_dialog(self) -> str:
        ...

    def _open_color_dialog(self, target_object: Optional[Any] = None):
        color: QColor = QColorDialog.getColor(
            QColor("#16a085"),
            self,
            self.tr("Color picker")
        )
        if color.isValid():
            hex_code = color.name(QColor.NameFormat.HexArgb)
            if target_object is not None:
                self.base_color = hex_code 
                self._show_color_on(target_object, color)
                return None
            else:
                return hex_code
        return None

    def _show_color_on(self, target_object: Any, color: QColor) -> None:
        rgba = f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()})"
        target_object.setText(color.name(QColor.NameFormat.HexArgb))
        target_object.setStyleSheet(
            f"background-color: {rgba}; color: white;"
        )

    def _color_code_input(self) -> None:
        color = self._open_color_dialog()
        if color is None:
            return
        cursor = self.expression_editor.textCursor()
        cursor.insertText(f"\"{color}\"")

    def _current_token(self) -> str:
        cursor = self.expression_editor.textCursor()
        block_text = cursor.block().text()
        pos_in_block = cursor.positionInBlock()

        start = pos_in_block
        while start > 0 and (block_text[start - 1].isalnum() or block_text[start - 1] in "_.-"):
            start -= 1

        return block_text[start:pos_in_block]

    def _update_completer(self):
        if self._inserting_completion:
            return

        prefix = self._current_token()
        if not prefix:
            self._completer.popup().hide()
            return

        if prefix != self._completer.completionPrefix():
            self._completer.setCompletionPrefix(prefix)

        rect = self.expression_editor.cursorRect()
        popup = self._completer.popup()
        rect.setWidth(
            popup.sizeHintForColumn(0) + popup.verticalScrollBar().sizeHint().width()
        )
        self._completer.complete(rect)

        first_index = self._completer.completionModel().index(0, 0)
        if first_index.isValid():
            popup.setCurrentIndex(first_index)

    def _insert_completion(self, completion: str):
        self._inserting_completion = True
        try:
            cursor = self.expression_editor.textCursor()
            prefix_len = len(self._completer.completionPrefix())
            if prefix_len > 0:
                cursor.movePosition(
                    QTextCursor.MoveOperation.Left,
                    QTextCursor.MoveMode.KeepAnchor,
                    prefix_len,
                )
            cursor.insertText(completion)
            self.expression_editor.setTextCursor(cursor)
        finally:
            self._inserting_completion = False