from functools import partial

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton
)

from shellarc_msk.mskob.property_obj import MSK_Property

class ContainerCreateDialog(QDialog):
    def __init__(self, creating_properties: dict[MSK_Property, str], parent=None):
        super().__init__(parent=parent)
        self.dialog_lo = QVBoxLayout()
        self.creating_properties = creating_properties

        for prop, val in self.creating_properties.items():
            if val:
                continue
            prop_name = prop.prop_name
            input_lo = QHBoxLayout()
            input_lo.addWidget(QLabel(prop_name))
            input_lo.addStretch()
            val_input = QLineEdit("")
            val_input.editingFinished.connect(
                partial(self._update_written_val, prop, val_input)
            )
            input_lo.addWidget(val_input)
            self.dialog_lo.addLayout(input_lo)

        create_btn = QPushButton("Create")
        create_btn.clicked.connect(self.accept)
        self.dialog_lo.addWidget(create_btn)

        self.setLayout(self.dialog_lo)

    def _update_written_val(self, prop: MSK_Property, val_input: QLineEdit):
        self.creating_properties[prop] = val_input.text()

    

            


    