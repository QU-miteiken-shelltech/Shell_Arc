from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QComboBox, QPushButton, 
    QMessageBox
)
from PySide6.QtCore import QT_TRANSLATE_NOOP

from shellarc_client.ui.table_ops.table_view import MSK_TableView
from shellarc_engine.config.read_config import ReadProfileConfig
from shellarc_engine.tables import table_capture
from shellarc_engine.tables.build_table_from_file import TableBuilder
from shellarc_client.ui.table_ops.capture_signal import capture_signal
from shellarc_msk.mskob.field_obj import MSK_Field

# what capture_buffer_updated_signal sends: English in the code, translated when shown
CAPTURE_STATUSES = (
    QT_TRANSLATE_NOOP("TableOpsUi", "Header"),
    QT_TRANSLATE_NOOP("TableOpsUi", "Cell Setter"),
    QT_TRANSLATE_NOOP("TableOpsUi", "Cell Expander"),
)


class TableOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lo = QVBoxLayout(self)
        field_lo = QHBoxLayout()
        field_lo.addWidget(QLabel(self.tr("Field : ")))
        self.field_combo = QComboBox()
        self.field_combo.clear()
        self.field_combo.addItems(MSK_Field.field_names())
        self.field_combo.currentIndexChanged.connect(self._switch_field)
        self.field_combo.setFixedWidth(150)
        field_lo.addWidget(self.field_combo)
        field_lo.addSpacing(16)

        build_table_lo = field_lo      # one toolbar row
        build_table_label = QLabel(self.tr("Table : "))
        build_table_label.setMaximumWidth(90)
        build_table_lo.addWidget(build_table_label)
        self.build_table_combo = QComboBox()
        self.build_table_combo.setEditable(True)
        self.build_table_combo.setMinimumWidth(180)
        if self.build_table_combo.lineEdit():
            self.build_table_combo.lineEdit().setPlaceholderText(self.tr("Input or Select"))
        self.build_table_combo.clear()
        table_list = ReadProfileConfig.get_config_item("tables")
        self.build_table_combo.addItems(table_list)
        build_table_lo.addWidget(self.build_table_combo)
        if table_list:
            build_table_btn = QPushButton(self.tr("Build table from file"))
            build_table_btn.setAutoDefault(False)
            build_table_btn.clicked.connect(self._build_table_from_file)
            build_table_lo.addWidget(build_table_btn)
        capture_table_btn = QPushButton(self.tr("Capture table to disk"))
        capture_table_btn.setAutoDefault(False)
        capture_table_btn.clicked.connect(self._capture_table_to_disk)
        build_table_lo.addWidget(capture_table_btn)
        build_table_lo.addStretch()
        self.lo.addLayout(build_table_lo)

        self.msk_table_view = MSK_TableView()
        self.lo.addWidget(self.msk_table_view)

        btn_lo = QHBoxLayout()
        fit_vert_btn = QPushButton(self.tr("Fit Vertical"))
        fit_vert_btn.setAutoDefault(False)
        fit_vert_btn.clicked.connect(self._fit_table_vert)
        btn_lo.addWidget(fit_vert_btn)
        fit_hor_btn = QPushButton(self.tr("Fit Horizontal"))
        fit_hor_btn.setAutoDefault(False)
        fit_hor_btn.clicked.connect(self._fit_table_hor)
        btn_lo.addWidget(fit_hor_btn)
        fix_width_btn = QPushButton(self.tr("Fix Width"))
        fix_width_btn.setAutoDefault(False)
        fix_width_btn.clicked.connect(self._fix_cell_width)
        btn_lo.addWidget(fix_width_btn)
        fix_height_btn = QPushButton(self.tr("Fix Height"))
        fix_height_btn.setAutoDefault(False)
        fix_height_btn.clicked.connect(self._fix_cell_height)
        btn_lo.addWidget(fix_height_btn)
        btn_lo.addStretch()
        clear_all_btn = QPushButton(self.tr("Clear All"))
        clear_all_btn.setAutoDefault(False)
        clear_all_btn.setProperty("variant", "danger")
        clear_all_btn.clicked.connect(self._clear_all_cells)
        btn_lo.addWidget(clear_all_btn)
        self.lo.addLayout(btn_lo)

        self.table_capture_status_label = QLabel(self.tr("Captured: None"))
        capture_signal.capture_buffer_updated_signal.connect(self._update_capture_status)
        self.lo.addWidget(self.table_capture_status_label)

        self._switch_field()

        self.setLayout(self.lo)

    def _switch_field(self):
        if hasattr(self, "msk_table_view"):
            do_clear = self._clear_all_cells()
            if not do_clear:
                raise ValueError("Switch rejected")
        new_field_name = self.field_combo.currentText()
        current_field = MSK_Field(field_name=new_field_name)
        self.field_members = [p for p in current_field.field_ls]
        self.field_name = new_field_name

    def _build_table_from_file(self):
        table_builder = TableBuilder(
            table_name=self.build_table_combo.currentText(),
            table=self.msk_table_view.cells,
            header_pos=self.msk_table_view.header_pos
        )
        self.field_combo.setCurrentText(table_builder.field_name)
        try:
            table_builder.build_table_from_file()
        finally:
            self.msk_table_view.build_from_list()

    def _capture_table_to_disk(self):
        table_name=self.build_table_combo.currentText()
        if table_name in ReadProfileConfig.get_config_item("tables"):
            reply = QMessageBox.question(
                self,
                self.tr("Existing"),
                self.tr("Are you sure that you want to overwrite table {0} ?").format(table_name),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                return
        table_capture.set_field(field_name=self.field_combo.currentText())
        table_capture.write_to_disk(table_name=table_name)
        capture_signal.capture_buffer_updated_signal.emit("Clear")
        self.build_table_combo.clear()
        self.build_table_combo.addItems(
            ReadProfileConfig.get_config_item("tables")
        )
        QMessageBox.information(
            self, self.tr("Success"), self.tr("Table file saved.")
        )

    def _fit_table_vert(self):
        for row in range(self.msk_table_view.rowCount()):
            fitted_row_height = self.msk_table_view.sizeHintForRow(row)
            self.msk_table_view.setRowHeight(row, fitted_row_height)

    def _fit_table_hor(self):
        for col in range(self.msk_table_view.columnCount()):
            fitted_col_width = self.msk_table_view.sizeHintForColumn(col)
            self.msk_table_view.setColumnWidth(col, fitted_col_width)

    def _fix_cell_width(self):
        standard_width = self.msk_table_view.columnWidth(0)
        for col in range(1, self.msk_table_view.columnCount()):
            self.msk_table_view.setColumnWidth(col, standard_width)

    def _fix_cell_height(self):
        standard_height = self.msk_table_view.rowHeight(0)
        for row in range(1, self.msk_table_view.rowCount()):
            self.msk_table_view.setRowHeight(row, standard_height)

    def _clear_all_cells(self) -> bool:
        cells = self.msk_table_view.cells
        if cells.row_count() > 1 or cells.column_count() > 1:
            confirmation = QMessageBox.question(
                self, 
                self.tr("Confirmation"), 
                self.tr("Are you sure that you want to clear this table?"), 
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if confirmation == QMessageBox.StandardButton.No:
                return False
        cells.reset()  # same object: a TableBuilder may hold it
        self.msk_table_view.clear()
        self.msk_table_view.build_from_list()
        table_capture.clear_captures()
        capture_signal.capture_buffer_updated_signal.emit("Clear")
        return True

    def _update_capture_status(self, added_status: str):
        if added_status == "Clear":
            self.table_capture_status_label.setText(self.tr("Captured: None"))
        else:
            current_status_text = self.table_capture_status_label.text()
            if current_status_text == self.tr("Captured: None"):
                current_status_text = self.tr("Captured: {0}").format(self.tr(added_status))
            else:
                current_status_text += f" → {self.tr(added_status)}"
            self.table_capture_status_label.setText(current_status_text)

    def change_row_num(self, new_val):
        """Update the number of rows in the underlying table view.

        Args:
            new_val: New row count to apply to the table view.
        """
        self.msk_table_view.change_row_num(new_num=new_val)

    def change_col_num(self, new_val):
        """Update the number of columns in the underlying table view.

        Args:
            new_val: New column count to apply to the table view.
        """
        self.msk_table_view.change_col_num(new_num=new_val)