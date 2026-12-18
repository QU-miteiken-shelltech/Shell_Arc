import importlib.util
import inspect
import json
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QMimeData, QPoint, Qt
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, 
    QGroupBox, QLabel, QPushButton, 
    QLineEdit, QComboBox, QApplication, 
    QFileDialog, QMessageBox, QPlainTextEdit,
    QDialog, QScrollArea
)

from shellarc_engine.config.read_config import ReadProfileConfig
from shellarc_msk.mskob.field_obj import MSK_Field
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver


class PropertyCards(QLabel):
    def __init__(self, msk_property: MSK_Property, parent=None):
        self.msk_property = msk_property
        super().__init__(text=msk_property.prop_name, parent=parent)
        self.drag_start_pos = QPoint()

    def mousePressEvent(self, event):
        """Record the drag start position on a left mouse press.

        Args:
            event: Qt mouse press event.
        """
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_start_pos = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """Initiate a copy drag carrying the property name when moved far enough.

        Args:
            event: Qt mouse move event.
        """
        if not event.buttons() & Qt.MouseButton.LeftButton:
            return
        moved_distance = (event.position().toPoint() - self.drag_start_pos).manhattanLength()
        if moved_distance < QApplication.startDragDistance():
            return
        property_mime_data = QMimeData()
        property_mime_data.setText(self.msk_property.prop_name)
        property_drag = QDrag(self)
        property_drag.setMimeData(property_mime_data)
        property_drag.setPixmap(self.grab())
        property_drag.exec(Qt.DropAction.CopyAction)    


class DroppableArea(QLineEdit):
    def __init__(self, placeholder_text: str, parent=None, holds_one: bool=False):
        super().__init__(parent=parent)
        self.holds_one = holds_one
        self.setPlaceholderText(placeholder_text)
        self.setAcceptDrops(True)
        self.setReadOnly(True)
        self.holding_prop : list[MSK_Property] = []

    def dragEnterEvent(self, event):
        """Accept drag-enter events originating from a ``PropertyCards`` widget.

        Args:
            event: Qt drag-enter event.
        """
        if isinstance(event.source(), PropertyCards):
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        """Accept drag-move events originating from a ``PropertyCards`` widget.

        Args:
            event: Qt drag-move event.
        """
        if isinstance(event.source(), PropertyCards):
            event.acceptProposedAction()

    def dropEvent(self, event):
        """Store a dropped ``PropertyCards`` property and update displayed text.

        Replaces any existing property when ``holds_one`` is True, otherwise
        appends to ``holding_prop``, and accepts the drop action.

        Args:
            event: Qt drop event.
        """
        dropped_card: PropertyCards = event.source()
        if dropped_card is not None and isinstance(dropped_card, PropertyCards):
            if self.holds_one:
                self.holding_prop.clear()
            self.holding_prop.append(dropped_card.msk_property)
            self.setText(", ".join(prop.prop_name for prop in self.holding_prop))
        super().dropEvent(event)
        if isinstance(dropped_card, PropertyCards):
            event.acceptProposedAction()    # a read-only QLineEdit ignores the drop by itself


class ConfigEditDialog(QDialog):
    def __init__(self, config_preview: str, parent=None):
        super().__init__(parent=parent)
        self.setMinimumWidth(300)
        self.dialog_lo = QVBoxLayout()

        self.editor_area = QPlainTextEdit(config_preview)
        self.dialog_lo.addWidget(self.editor_area)

        btn_lo = QHBoxLayout()
        confirm_write_btn = QPushButton(self.tr("Confirm"))
        confirm_write_btn.setAutoDefault(False)
        confirm_write_btn.clicked.connect(self.accept)
        btn_lo.addWidget(confirm_write_btn)
        dismiss_btn = QPushButton(self.tr("Dismiss"))
        dismiss_btn.setAutoDefault(False)
        dismiss_btn.clicked.connect(self.reject)
        btn_lo.addWidget(dismiss_btn)
        self.dialog_lo.addLayout(btn_lo)

        self.setLayout(self.dialog_lo)

    def read_config_plaintext(self):
        """Return the current raw text from the configuration editor.

        Returns:
            The plain-text string in ``self.editor_area``.
        """
        return self.editor_area.toPlainText()

    def accept(self):
        """Validate that the edited configuration is a JSON object before accepting.

        Displays a warning dialog and keeps the dialog open if the text is not
        valid JSON or does not decode to a JSON object (``dict``).
        """
        config_plaintext = self.read_config_plaintext()
        try:
            is_valid = isinstance(json.loads(config_plaintext), dict)
            json_error_message = self.tr("The config must be a JSON object ({...}).")
        except json.JSONDecodeError as e:
            is_valid = False
            json_error_message = str(e)
        if not is_valid:
            QMessageBox.warning(self, self.tr("Invalid JSON"), json_error_message)
            return
        super().accept()


class ConfigOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent=parent)

        if not MSK_Field.field_names():
            return

        self.lo = QVBoxLayout(self) 
        self._build_prop_configs_ui() 
        self._build_workflow_configs_ui()

        write_btn = QPushButton(self.tr("Write to Config"))
        write_btn.setAutoDefault(False)
        write_btn.clicked.connect(self._write_to_config)
        self.lo.addWidget(write_btn)

        self.setLayout(self.lo)

    def _build_prop_configs_ui(self):
        linkage_settings_gp = QGroupBox(self.tr("Linkage Settings"))
        linkage_settings_lo = QVBoxLayout(linkage_settings_gp)
        property_cards_row_lo = QHBoxLayout()
        self.field_select_combo = QComboBox()
        self.field_select_combo.setMaximumWidth(150)
        self.field_select_combo.clear()
        self.field_select_combo.addItems(MSK_Field.field_names())
        self.field_select_combo.currentTextChanged.connect(self._reset_prop_cards)
        self.selected_field_name = self.field_select_combo.currentText()
        property_cards_row_lo.addWidget(self.field_select_combo)
        self.property_cards_lo = QHBoxLayout()
        property_cards_row_lo.addLayout(self.property_cards_lo)
        linkage_settings_lo.addLayout(property_cards_row_lo)

        file_linkage_lo = QVBoxLayout()
        filter_property_lo = QHBoxLayout()
        filter_property_lo.addWidget(QLabel(self.tr("Filter property : ")))
        self.filter_property_input = DroppableArea(placeholder_text=self.tr("Drop the properties used to choose the container of a file"))
        filter_property_lo.addWidget(self.filter_property_input)
        file_linkage_lo.addLayout(filter_property_lo)

        store_property_lo = QHBoxLayout()
        store_property_lo.addWidget(QLabel(self.tr("Store property : ")))
        self.store_property_input = DroppableArea(placeholder_text=self.tr("Drop the properties to store"))
        store_property_lo.addWidget(self.store_property_input)
        file_linkage_lo.addLayout(store_property_lo)

        indicators_settings_lo = QHBoxLayout()
        indicators_settings_lo.addWidget(QLabel(self.tr("Indicators settings : ")))
        self.indicators_settings_input = DroppableArea(placeholder_text=self.tr("Drop the properties to show as indicators"))
        indicators_settings_lo.addWidget(self.indicators_settings_input)
        file_linkage_lo.addLayout(indicators_settings_lo)
        linkage_settings_lo.addLayout(file_linkage_lo)
        self.lo.addWidget(linkage_settings_gp)

        chat_settings_gp = QGroupBox(self.tr("Chat Settings"))
        chat_settings_lo = QVBoxLayout(chat_settings_gp)
        pivot_property_lo = QHBoxLayout()
        pivot_property_lo.addWidget(QLabel(self.tr("Pivot property : ")))
        self.pivot_property_input = DroppableArea(placeholder_text=self.tr("Drop the one property that separates the chat channels"), holds_one=True)
        pivot_property_lo.addWidget(self.pivot_property_input)
        chat_settings_lo.addLayout(pivot_property_lo)
        self.lo.addWidget(chat_settings_gp)

        self._reset_prop_cards()  

    def _build_workflow_configs_ui(self):
        workflow_settings_gp = QGroupBox(self.tr("Workflow Settings"))
        workflow_settings_lo = QVBoxLayout(workflow_settings_gp)

        import_workflow_btn_lo = QHBoxLayout()
        import_workflow_btn_lo.addStretch()
        import_workflow_btn = QPushButton(self.tr("Import workflow"))
        import_workflow_btn.setAutoDefault(False)
        import_workflow_btn.clicked.connect(self._import_workflow)
        import_workflow_btn_lo.addWidget(import_workflow_btn)
        workflow_settings_lo.addLayout(import_workflow_btn_lo)

        workflow_scroll_area = QScrollArea()
        workflow_scroll_area.setWidgetResizable(True)
        workflow_scroll_widget = QWidget()
        self.workflow_items_lo = QVBoxLayout(workflow_scroll_widget)
        self.workflow_items_lo.setAlignment(Qt.AlignmentFlag.AlignTop)      # rows stack from the top
        workflow_scroll_area.setWidget(workflow_scroll_widget)
        workflow_settings_lo.addWidget(workflow_scroll_area)

        self.lo.addWidget(workflow_settings_gp)

    def _reset_prop_cards(self):
        self.selected_field_name = self.field_select_combo.currentText()
        while self.property_cards_lo.count():
            widget = self.property_cards_lo.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        for droppable_area in (
                self.filter_property_input, self.store_property_input, self.indicators_settings_input,
                self.pivot_property_input):
            droppable_area.clear()
            droppable_area.holding_prop.clear()

        for prop, _ in MSK_Field(field_name=self.selected_field_name).field_ls:
            self.property_cards_lo.addWidget(PropertyCards(
                msk_property=prop,
                parent=self
            ))

    def _import_workflow(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, self.tr("Open script"), "", self.tr("Python Script (*.py)")
        )
        if not filename:
            return
        source_script_path = Path(filename)

        # list the script's own functions (loading it runs its top level code)
        module_name = f"shellarc_workflow_{source_script_path.stem}"
        try:
            script_spec = importlib.util.spec_from_file_location(module_name, source_script_path)
            script_module = importlib.util.module_from_spec(script_spec)
            sys.modules[module_name] = script_module
            script_spec.loader.exec_module(script_module)
            method_names = [
                name for name, function in inspect.getmembers(script_module, inspect.isfunction)
                if function.__module__ == module_name
            ]
        except Exception as e:
            QMessageBox.warning(self, self.tr("Import workflow"), self.tr("Could not load the script.\n{0}").format(e))
            return
        finally:
            sys.modules.pop(module_name, None)

        # copy to <root>/client/workflows
        workflows_dir = Path(str(MSKUT_PathSolver().mskfs_client)) / "workflows"
        script_path = workflows_dir / source_script_path.name
        try:
            workflows_dir.mkdir(parents=True, exist_ok=True)
            if not (script_path.exists() and script_path.samefile(source_script_path)):
                if script_path.exists() and QMessageBox.question(
                        self, self.tr("Import workflow"),
                        self.tr("{0} is already imported. Overwrite it?").format(script_path.name)
                        ) != QMessageBox.StandardButton.Yes:
                    return
                shutil.copy2(source_script_path, script_path)
        except OSError as e:
            QMessageBox.warning(self, self.tr("Import workflow"), self.tr("Could not copy the script.\n{0}").format(e))
            return

        workflow_lo = QHBoxLayout()
        script_name_label = QLabel(self.tr("Script name : "))
        workflow_lo.addWidget(script_name_label)
        script_name_input = QLineEdit(script_path.stem)
        script_name_input.script_path = script_path     # the file this row renames
        workflow_lo.addWidget(script_name_input)
        script_method_combo = QComboBox()
        script_method_combo.addItems(method_names)
        workflow_lo.addWidget(script_method_combo)
        workflow_set_btn = QPushButton(self.tr("Set"))
        workflow_set_btn.setAutoDefault(False)
        workflow_set_btn.clicked.connect(lambda: self._rename_workflow_file(script_name_input))
        workflow_lo.addWidget(workflow_set_btn)
        self.workflow_items_lo.addLayout(workflow_lo)

    def _rename_workflow_file(self, script_name_input: QLineEdit):
        script_name = script_name_input.text().strip()
        old_script_path = script_name_input.script_path
        if not script_name or Path(script_name).name != script_name or script_name.startswith("."):
            QMessageBox.warning(self, self.tr("Rename workflow"), self.tr("Enter a file name."))
            return
        new_script_path = old_script_path.with_name(f"{script_name}.py")
        if new_script_path == old_script_path:
            return
        if new_script_path.exists() and not new_script_path.samefile(old_script_path):
            QMessageBox.warning(
                self, self.tr("Rename workflow"), self.tr("{0} already exists.").format(new_script_path.name))
            return
        try:
            old_script_path.rename(new_script_path)
        except OSError as e:
            QMessageBox.warning(self, self.tr("Rename workflow"), self.tr("Could not rename the file.\n{0}").format(e))
            return
        script_name_input.script_path = new_script_path

    def _write_to_config(self):
        ReadProfileConfig.get_config_item()     # makes the file if there is none
        profile_config_path = Path(str(MSKUT_PathSolver().mskfs_client)) / "profile_config.json"
        config_preview = profile_config_path.read_text(encoding="utf-8")

        # the preview is the current config with what was dropped here; empty areas change nothing
        try:
            profile_config = json.loads(config_preview)
        except json.JSONDecodeError:
            profile_config = None        # show the file as it is, to be corrected in the editor
        if profile_config is not None:
            for config_key, droppable_area in (
                    ("filter_property", self.filter_property_input),
                    ("store_property", self.store_property_input)):
                if droppable_area.holding_prop:
                    file_linkage = profile_config.setdefault("file_linkage", {})
                    file_linkage["record_field"] = self.selected_field_name
                    file_linkage[config_key] = [
                        [str(prop.prop_name), str(prop.prop_type.type_name)]
                        for prop in droppable_area.holding_prop
                    ]
            if self.pivot_property_input.holding_prop:
                pivot_property = self.pivot_property_input.holding_prop[0]
                profile_config.setdefault("chat_ops", {})["pivot_property"] = [
                    str(pivot_property.prop_name), str(pivot_property.prop_type.type_name)
                ]
            config_preview = json.dumps(profile_config, ensure_ascii=False, indent=3)

        config_edit_dialog = ConfigEditDialog(config_preview=config_preview, parent=self)
        config_edit_dialog_result = config_edit_dialog.exec()
        if config_edit_dialog_result != QDialog.DialogCode.Accepted:
            return
        config_plain_text = config_edit_dialog.read_config_plaintext()
        try:
            with open(profile_config_path, "w", encoding="utf-8") as f:
                f.write(config_plain_text)
        except OSError as e:
            QMessageBox.warning(self, self.tr("Write to Config"), self.tr("Could not write the config.\n{0}").format(e))
