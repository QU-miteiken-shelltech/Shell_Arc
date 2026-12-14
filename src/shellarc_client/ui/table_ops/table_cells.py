from typing import Optional, TYPE_CHECKING
from collections.abc import Iterable
from functools import partial

from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QLabel, 
    QTableWidgetItem, QDialog, QLineEdit,
    QPushButton, QMessageBox, QGridLayout,
    QComboBox, QSplitter, QScrollArea,
    QWidget, QCheckBox
)
from PySide6.QtGui import QIntValidator
from PySide6.QtCore import Qt

from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.address_obj import MSK_Address
from shellarc_engine.tables.table_cell import TableCell
if TYPE_CHECKING:
    from shellarc_client.ui.table_ops.table_ops_ui import MSK_TableView

class TableCellItem(QTableWidgetItem):
    """Widget item that shows one TableCell of the 2D list."""
    def __init__(self, cell: TableCell, parent=None) -> None:
        super().__init__(parent)
        self.cell = cell
        self.setText(cell.text)

class CellEditDialog(QDialog):
    def __init__(self, 
                 cell: TableCell,
                 parent=None
                 ) -> None:
        super().__init__(parent)
        self.cell = cell
        self.dialog_lo = QVBoxLayout()
        self.dialog_lo.addWidget(QLabel(self.tr("Field name : {0}").format(cell.field_name)))

        item_display_lo = QHBoxLayout()
        item_display_lo.addWidget(QLabel(self.tr("Item display : ")))
        self.item_display_input = QLineEdit(cell.item_display)
        self.item_display_input.setPlaceholderText(self.tr("Python"))
        self.item_display_input.returnPressed.connect(self.set_nodes_display)
        item_display_lo.addWidget(self.item_display_input)
        self.dialog_lo.addLayout(item_display_lo)

        if (cell.derived_property is not None and 
            cell.upstream_cells is not None and 
            cell.nodes_display is not None):
            display_node_lo = QHBoxLayout()
            display_node_lo.addWidget(QLabel(self.tr("Nodes display : ")))
            self.display_node_input = QLineEdit(cell.nodes_display)
            self.display_node_input.returnPressed.connect(self.set_nodes_display)
            display_node_lo.addWidget(self.display_node_input)
            self.dialog_lo.addLayout(display_node_lo)

            self.dialog_lo.addWidget(QSplitter(Qt.Orientation.Vertical))
            self.dialog_lo.addWidget(QLabel(self.tr("Upstreams : {0}").format(",".join([str(cell) for cell in cell.upstream_cells]))))
            self.dialog_lo.addWidget(QLabel(self.tr("Property : {0}").format(cell.derived_property.prop_name)))

        self.mutable_checkbox = QCheckBox(self.tr("Mutable"))
        self.mutable_checkbox.setChecked(False)
        self.mutable_checkbox.stateChanged.connect(self._init_items_view)
        self.dialog_lo.addWidget(self.mutable_checkbox)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_widget = QWidget()
        self.scroll_lo = QVBoxLayout(scroll_widget)
        self._init_items_view()
        scroll_area.setWidget(scroll_widget)
        self.dialog_lo.addWidget(scroll_area)

        self.setLayout(self.dialog_lo)

    def _init_items_view(self):
        while self.scroll_lo.count():
            widget = self.scroll_lo.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()

        for i, node in enumerate(self.cell.metanode):
            self.scroll_lo.setSpacing(4)
            self.scroll_lo.addWidget(QSplitter(Qt.Orientation.Vertical))
            self.scroll_lo.addWidget(QLabel(self.tr("Container : {0}").format(node.container_index)))
            self.scroll_lo.addWidget(QLabel(self.tr("Node index : {0}").format(i)))
            self.scroll_lo.addWidget(QLabel(self.tr("Property : {0}").format(node.prop.prop_name)))
            self.scroll_lo.addWidget(QLabel(self.tr("Type : {0}").format(node.address.type.type_name)))
            if not self.mutable_checkbox.isChecked():
                self.scroll_lo.addWidget(QLabel(self.tr("Value : {0}").format(node.address.value)))
            else:
                value_edit_lo = QHBoxLayout()
                value_edit_lo.addWidget(QLabel(self.tr("Value : ")))
                self.value_edit_input = QLineEdit(node.address.value)
                value_edit_lo.addWidget(self.value_edit_input)
                value_apply_btn = QPushButton(self.tr("Apply"))
                value_apply_btn.setAutoDefault(False)
                value_apply_btn.setMaximumWidth(65)
                value_apply_btn.clicked.connect(
                    partial(
                        self._edit_value,
                        container_index=node.container_index,
                        prop=node.prop,
                        cell_index_in_metanode=i
                    )
                )
                value_edit_lo.addWidget(value_apply_btn)
                self.scroll_lo.addLayout(value_edit_lo)


    def _edit_value(self,
                   container_index: MSK_HexIndex,
                   prop: MSK_Property,
                   cell_index_in_metanode: int
                   ) -> None:
        coll = MSK_ContainerCollection(field_name=self.cell.field_name)
        address = MSK_Address(
            address_type=prop.prop_type,
            address_value=self.value_edit_input.text()
        )
        print(self.value_edit_input.text() + " new")
        new_entity = coll.write_entity(
            container_index=container_index,
            prop=prop,
            address=address,
            do_override=True
        )
        self.cell.metanode[cell_index_in_metanode].entity = new_entity
        self._init_items_view()


    def set_nodes_display(self) -> None:
        """Update the cell's display expressions from the dialog inputs and refresh it.

        Does nothing if the cell has no derived property, upstream cells, or
        nodes display template.
        """
        if (self.cell.derived_property is None or
            self.cell.upstream_cells is None or 
            self.cell.nodes_display is None):
            return
        self.cell.nodes_display = self.display_node_input.text().strip()
        self.cell.item_display = self.item_display_input.text().strip()
        self.cell.set_display()

class BuildAbstEdgeDialog(QDialog):
    def __init__(self, 
                 parent=None
                 ) -> None:
        super().__init__(parent)
        self.field_name = self.parentWidget().parentWidget().field_name

        self.dialog_lo = QVBoxLayout()
        self.dialog_lo.addWidget(QLabel(self.tr("Field : {0}").format(self.field_name)))

        property_lo = QHBoxLayout()
        property_lo.addWidget(QLabel(self.tr("Target property : "))) 
        self.property_combo = QComboBox()
        self.property_combo.clear()
        self.property_combo.addItems([x[0].prop_name for x in self.parentWidget().parentWidget().field_members])
        property_lo.addWidget(self.property_combo)
        self.dialog_lo.addLayout(property_lo)

        max_length_lo = QHBoxLayout()
        max_length_lo.addWidget(QLabel(self.tr("Max length : ")))
        self.max_length_input = QLineEdit("10")
        self.max_length_input.setValidator(QIntValidator(bottom=1))
        max_length_lo.addWidget(self.max_length_input)
        self.dialog_lo.addLayout(max_length_lo)

        apply_btn = QPushButton(self.tr("Apply abstract edge"))
        apply_btn.setAutoDefault(False)
        apply_btn.clicked.connect(self.accept)
        self.dialog_lo.addWidget(apply_btn)

        self.setLayout(self.dialog_lo)

    def get_derived_property(self) -> MSK_Property:
        """Return the target property selected in the dialog combo box.

        Returns:
            The selected ``MSK_Property`` from the parent field's members.
        """
        target_property = self.parentWidget().parentWidget().field_members[self.property_combo.currentIndex()][0]
        return target_property

    def get_max_length(self) -> int:
        """Return the maximum metanode length entered in the dialog.

        Returns:
            Positive integer parsed from the max length input field.
        """
        return int(self.max_length_input.text())




