from functools import partial

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton,
    QComboBox
)

from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.address_obj import MSK_Address

class ContainerCreateDialog(QDialog):
    def __init__(self, creating_properties: dict[MSK_Property, str], parent=None):
        super().__init__(parent=parent)
        self.dialog_lo = QVBoxLayout()
        self.creating_properties = creating_properties

        for prop, val in self.creating_properties.items():
            prop_name = prop.prop_name
            input_lo = QHBoxLayout()
            input_lo.addWidget(QLabel(prop_name))
            input_lo.addStretch()

            prop_type_literals = prop.prop_type.type_literals
            if prop_type_literals is None or not prop_type_literals:
                val_input = QLineEdit("" if not val else val)
                val_input.textChanged.connect(
                    partial(self._update_written_val, prop, val_input)
                )
            else:
                val_input = QComboBox()
                val_input.clear()
                literal_str_list = [MSK_Address(address_index=idx).value for idx in prop_type_literals]
                val_input.addItems(literal_str_list)
                current_val = val if val in literal_str_list else literal_str_list[0]
                val_input.setCurrentText(current_val)
                self.creating_properties[prop] = current_val
                val_input.currentTextChanged.connect(
                    partial(self._update_written_val, prop, val_input)
                )
            input_lo.addWidget(val_input)
            self.dialog_lo.addLayout(input_lo)

        create_btn = QPushButton("Create")
        create_btn.clicked.connect(self.accept)
        self.dialog_lo.addWidget(create_btn)

        self.setLayout(self.dialog_lo)

    def _update_written_val(self, prop: MSK_Property, val_input: QLineEdit | QComboBox, _text: str):
        if isinstance(val_input, QLineEdit):
            val = val_input.text()
            val = val.strip()
        elif isinstance(val_input, QComboBox):
            val = val_input.currentText()
        else:
            raise AssertionError("Invalid type")
        self.creating_properties[prop] = val

    

            


    