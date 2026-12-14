from PySide6.QtWidgets import (
    QVBoxLayout, QLabel, QDialog, 
    QLineEdit, QPushButton, QGridLayout,
    QComboBox, QCheckBox
)
from PySide6.QtGui import QIntValidator
from PySide6.QtCore import Signal

from shellarc_client.ui.table_ops.capture_signal import capture_signal
from shellarc_engine.tables import table_capture
from shellarc_engine.tables.build_header import BuildHeader


class HeaderEditDialog(QDialog):

    def __init__(self, 
                 logical_index: int,
                 is_vertical: bool,
                 table,
                 parent=None
                 ) -> None:
        super().__init__(parent)
        self.field_name = self.parentWidget().parentWidget().field_name
        
        self.table = table
        self.logical_index = logical_index
        self.is_vertical = is_vertical
        self.dialog_lo = QVBoxLayout()

        iterator_lo = QGridLayout()
        field_label = QLabel(self.tr("Field : "))
        iterator_lo.addWidget(field_label, 0, 0)
        self.field_name_label = QLabel(self.field_name)
        iterator_lo.addWidget(self.field_name_label, 0, 1)

        property_label = QLabel(self.tr("Property :"))
        iterator_lo.addWidget(property_label, 1, 0)
        self.property_combo = QComboBox()
        self.property_combo.clear()
        self.property_combo.addItems([x[0].prop_name for x in self.parentWidget().parentWidget().field_members])
        iterator_lo.addWidget(self.property_combo, 1, 1)

        start_pos_label = QLabel(self.tr("Start at : "))
        iterator_lo.addWidget(start_pos_label, 2, 0)
        self.start_pos_input = QLineEdit("2") #1-start
        self.start_pos_input.setValidator(QIntValidator(bottom=1))
        iterator_lo.addWidget(self.start_pos_input, 2, 1)

        max_output_count_label = QLabel(self.tr("Max. count : "))
        iterator_lo.addWidget(max_output_count_label, 3, 0)
        self.max_count_input = QLineEdit("")
        self.max_count_input.setValidator(QIntValidator(bottom=1))
        iterator_lo.addWidget(self.max_count_input, 3, 1)

        step_label = QLabel(self.tr("Step : "))
        iterator_lo.addWidget(step_label, 4, 0)
        self.step_input = QLineEdit("1")
        self.step_input.setValidator(QIntValidator(bottom=1))
        iterator_lo.addWidget(self.step_input, 4, 1)

        repetition_label = QLabel(self.tr("Repetition : "))
        iterator_lo.addWidget(repetition_label, 5, 0)
        self.repetition_input = QLineEdit("1")
        self.repetition_input.setValidator(QIntValidator(bottom=1, top=600))
        iterator_lo.addWidget(self.repetition_input, 5, 1)
        self.dialog_lo.addLayout(iterator_lo)

        self.sort_by_num_checkbox = QCheckBox(self.tr("Sort by numbers if found"))
        self.sort_by_num_checkbox.setChecked(True)
        self.dialog_lo.addWidget(self.sort_by_num_checkbox)

        apply_btn = QPushButton(self.tr("Apply"))
        apply_btn.setAutoDefault(False)
        apply_btn.clicked.connect(self._apply_header)
        self.dialog_lo.addWidget(apply_btn)

        self.setLayout(self.dialog_lo)

    def _apply_header(self):
        repetition = int(self.repetition_input.text())
        start_pos = int(self.start_pos_input.text()) - 1 if self.start_pos_input.text() else 0
        max_count = int(self.max_count_input.text()) if self.max_count_input.text() else None
        key_property = self.parentWidget().parentWidget().field_members[self.property_combo.currentIndex()][0]
        step = int(self.step_input.text()) if self.step_input.text() else 1
        do_sort_by_num=self.sort_by_num_checkbox.isChecked()
        header_builder = BuildHeader(
            field_name=self.field_name,
            table=self.table.cells,
            header_pos=self.table.header_pos,
            is_vertical=self.is_vertical
        )
        iterator = header_builder.solve_header(
            key_property=key_property,
            max_count=max_count,
            do_sort_by_num=do_sort_by_num
        )
        initial_start_pos = start_pos
        for _ in range(repetition):
            next_start_pos = header_builder.write_header(
                header_pos=self.logical_index,
                start_pos=start_pos,
                step=step,
                iterator=iterator
            )
            start_pos = next_start_pos
        self.table.build_from_list()
        table_capture.set_header(
            is_vertical=self.is_vertical,
            header_pos=self.logical_index,
            repetition=repetition,
            start_pos=initial_start_pos + 1,
            max_count=max_count,
            step=step,
            key_property=self.property_combo.currentText(),
            do_sort_by_num=do_sort_by_num
        )
        capture_signal.capture_buffer_updated_signal.emit("Header")
        self.accept()