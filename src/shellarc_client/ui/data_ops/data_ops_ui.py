import builtins
import os
import itertools

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, 
    QGroupBox, QLabel, QPushButton, 
    QLineEdit, QSpacerItem, QSizePolicy, 
    QComboBox, QTableWidget, QTableWidgetItem, 
    QHeaderView, QAbstractItemView,
)

from shellarc_msk.mskob.field_obj import MSK_Field
from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.address_obj import MSK_Address
from shellarc_msk.mskob.type_obj import MSK_Type
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver


from shellarc_engine.mskio import create_msk
from shellarc_client.style.widgets import EmptyState

_INIT_LIST_BUILTINS = {
    name: getattr(builtins, name)
    for name in (
        "range", "len", "list", "tuple", "set", "dict", "int", "float", "str", "bool",
        "abs", "min", "max", "sum", "sorted", "reversed", "zip", "enumerate", "map", "filter",
        "round",
    )
}


class DataOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_built = False
        self.context_field_name = None

        self.lo = QVBoxLayout(self)

        # --- where the new data set lives: folder path + Browse + Initialize
        init_btn = QPushButton(self.tr("Initialize"))
        init_btn.setAutoDefault(False)
        init_btn.clicked.connect(self._check_folder)
        init_btn.setProperty("variant", "primary")
        self.empty_state = EmptyState(self.tr("New data set"), self.tr("Set up fields, types and properties."), init_btn)
        self.lo.addWidget(self.empty_state)

        self.setLayout(self.lo)

    # ------------------------------------------------------------------ build
    def _build_ui(self):
        if self._is_built:          # "Initialize" pressed twice must not duplicate the sections
            return
        self._is_built = True
        self.empty_state.hide()
        self._build_field_section()
        self._build_element_section()
        self._build_table_section()

    def _build_field_section(self):
        create_field_lo = QHBoxLayout()
        create_field_label = QLabel(self.tr("Field : "))
        create_field_lo.addWidget(create_field_label)
        self.create_field_input = QLineEdit("")
        self.create_field_input.setPlaceholderText(self.tr("New field name"))
        create_field_lo.addWidget(self.create_field_input)
        create_field_btn = QPushButton(self.tr("Create"))
        create_field_btn.setAutoDefault(False)
        create_field_btn.clicked.connect(self._create_field)
        create_field_lo.addWidget(create_field_btn)
        self.lo.addLayout(create_field_lo)
        self.lo.addItem(
            QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        )

    def _build_element_section(self):
        element_editing_lo = QHBoxLayout()

        # Type
        type_box = QGroupBox(self.tr("Type"))
        type_creator_lo = QVBoxLayout(type_box)
        self.type_input = QLineEdit("")
        self.type_input.setPlaceholderText(self.tr("New Type"))
        type_creator_lo.addWidget(self.type_input)
        self.type_literal_input = QLineEdit("")
        self.type_literal_input.setPlaceholderText(self.tr("Type literals"))
        type_creator_lo.addWidget(self.type_literal_input)
        type_creator_btn = QPushButton(self.tr("Create"))
        type_creator_btn.setAutoDefault(False)
        type_creator_btn.clicked.connect(self._create_type)
        type_creator_lo.addWidget(type_creator_btn)
        type_creator_lo.addStretch(1)
        element_editing_lo.addWidget(type_box)

        # Property
        property_box = QGroupBox(self.tr("Property"))
        property_creator_lo = QVBoxLayout(property_box)
        self.property_input = QLineEdit("")
        self.property_input.setPlaceholderText(self.tr("New Property"))
        property_creator_lo.addWidget(self.property_input)
        self.property_type_combo = QComboBox()
        property_creator_lo.addWidget(self.property_type_combo)
        property_creator_btn = QPushButton(self.tr("Create"))
        property_creator_btn.setAutoDefault(False)
        property_creator_btn.clicked.connect(self._create_property)
        property_creator_lo.addWidget(property_creator_btn)
        add_prop_to_field_btn = QPushButton(self.tr("Add to Field"))
        add_prop_to_field_btn.setAutoDefault(False)
        add_prop_to_field_btn.clicked.connect(self._add_prop_to_field)
        property_creator_lo.addWidget(add_prop_to_field_btn)
        property_creator_lo.addStretch(1)
        element_editing_lo.addWidget(property_box)

        # Definition of the field that is currently selected
        # (Property / Type are read-only, "Initialization list" is editable)
        def_box = QGroupBox(self.tr("Field definition"))
        def_lo = QVBoxLayout(def_box)
        self.field_def_table = QTableWidget(0, 3)
        self.field_def_table.setHorizontalHeaderLabels([self.tr("Property"), self.tr("Type"), self.tr("Initialization list")])
        self.field_def_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.field_def_table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.field_def_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        def_lo.addWidget(self.field_def_table)
        apply_init_btn = QPushButton(self.tr("Apply Initialization"))
        apply_init_btn.setAutoDefault(False)
        apply_init_btn.clicked.connect(self._apply_init)
        def_lo.addWidget(apply_init_btn)
        element_editing_lo.addWidget(def_box, 1)

        self.lo.addLayout(element_editing_lo)

    def _build_table_section(self):
        table_box = QGroupBox(self.tr("Containers"))
        table_lo = QVBoxLayout(table_box)

        bar_lo = QHBoxLayout()
        bar_lo.addWidget(QLabel(self.tr("Field : ")))
        self.field_combo = QComboBox()
        self.field_combo.setMinimumWidth(160)
        self.field_combo.currentTextChanged.connect(self._on_field_changed)
        bar_lo.addWidget(self.field_combo)
        reload_btn = QPushButton(self.tr("Reload"))
        reload_btn.setAutoDefault(False)
        reload_btn.clicked.connect(self._reload_table)
        bar_lo.addWidget(reload_btn)
        bar_lo.addStretch(1)
        add_container_btn = QPushButton(self.tr("Add Container"))
        add_container_btn.setAutoDefault(False)
        add_container_btn.clicked.connect(self._add_container)
        bar_lo.addWidget(add_container_btn)
        table_lo.addLayout(bar_lo)

        # one row per container; column 0 = container id (read-only), then one column per property
        self.container_table = QTableWidget(0, 1)
        self.container_table.setHorizontalHeaderLabels([self.tr("container id")])
        self.container_table.setAlternatingRowColors(True)
        self.container_table.horizontalHeader().setStretchLastSection(True)
        self.container_table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.container_table.cellChanged.connect(self._on_cell_changed)
        table_lo.addWidget(self.container_table, 1)

        self.lo.addWidget(table_box, 1)

    # ------------------------------------------------------------------ view helpers (no store access)
    def set_field_choices(self, names):
        """Replace the items in the field selector combo box.

        Signals are blocked during the update so changing items does not emit
        selection-change callbacks.

        Args:
            names: Sequence of field names to display in ``field_combo``.
        """
        self.field_combo.blockSignals(True)
        self.field_combo.clear()
        self.field_combo.addItems(names)
        self.field_combo.blockSignals(False)

    def set_type_choices(self, names):
        """Replace the items in the property type selector combo box.

        Args:
            names: Sequence of type names to display in ``property_type_combo``.
        """
        self.property_type_combo.clear()
        self.property_type_combo.addItems(names)

    def set_field_definition(self, defs):
        """Populate the field definition table with property and type pairs.

        Args:
            defs: Sequence of ``(property_name, type_name)`` tuples to display.
        """
        self.field_def_table.setRowCount(len(defs))
        for r, (prop, typ) in enumerate(defs):
            self._set_field_def_row(r, prop, typ)

    def _set_field_def_row(self, row, prop, typ, init_text=""):
        """Fill one row of field_def_table. Property / Type are read-only, Initialization list is editable."""
        for col, text in ((0, prop), (1, typ)):
            item = QTableWidgetItem(text)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.field_def_table.setItem(row, col, item)
        self.field_def_table.setItem(row, 2, QTableWidgetItem(init_text))

    def set_table(self, columns, rows):
        """Populate the container table with property columns and container rows.

        Blocks table signals while populating so ``_on_cell_changed`` is not
        triggered, makes the container ID column read-only, and resizes columns
        to fit their contents.

        Args:
            columns: Sequence of property column header labels.
            rows: Sequence of ``(container_id, cell_texts)`` tuples where
                ``cell_texts`` aligns with ``columns``.
        """
        t = self.container_table
        t.blockSignals(True)       # filling the table must not fire on_cell_changed
        t.clear()
        t.setColumnCount(1 + len(columns))
        t.setHorizontalHeaderLabels([self.tr("container id")] + list(columns))
        t.setRowCount(len(rows))
        for r, (cid, cells) in enumerate(rows):
            id_item = QTableWidgetItem(cid)
            id_item.setFlags(id_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            t.setItem(r, 0, id_item)
            for c, text in enumerate(cells):
                t.setItem(r, 1 + c, QTableWidgetItem(text))
        t.resizeColumnsToContents()
        t.blockSignals(False)

    # ------------------------------------------------------------------ callbacks (print only)
    def browse_folder(self):
        """Handle folder-browsing requests (currently logs a placeholder message)."""
        print("browse_folder")

    def _check_folder(self):
        # if not os.listdir('/your/path'):
        #     print("Not empty")
        #     return
        msk_root = MSKUT_PathSolver().mskfs_msk
        existing_files = os.listdir(str(msk_root))
        has_msk = any(x.startswith(".msk") for x in existing_files)
        if has_msk:
            print("Not empty" + str(msk_root))
            return
        self._build_ui()

    def _create_field(self):
        new_field_name = self.create_field_input.text()
        if not new_field_name:
            return
        new_field = create_msk.create_field(
            new_field_name=new_field_name
        )
        self.context_field_name = new_field_name
        self.field_combo.clear()
        self.field_combo.addItems(MSK_Field.field_names())
        self.field_combo.setCurrentText(new_field_name)

    def _create_type(self) -> MSK_Type:
        new_type_name = self.type_input.text()
        if not new_type_name:
            return
        new_type_literals_str = self.type_literal_input.text()
        if new_type_literals_str:
            try:
                new_type_literals = eval(new_type_literals_str, {"__builtins__": _INIT_LIST_BUILTINS})
            except Exception:
                raise ValueError("Invalid initialization list")
            if not isinstance(new_type_literals, list):
                raise ValueError("Invalid initialization list")
        else:
            new_type_literals = None

        new_type = create_msk.create_type(
            type_name=new_type_name,
            type_literals=new_type_literals
        )
        self.property_type_combo.clear()
        self.property_type_combo.addItems([t.type_name for t in MSK_Type.list_types()])
        return new_type

    def _create_property(self) -> MSK_Property:
        new_property_name = self.property_input.text()
        new_property_type_name = self.property_type_combo.currentText()
        if not new_property_name or not new_property_type_name:
            return
        new_property = create_msk.create_property(
            prop_type=MSK_Type(type_name=new_property_type_name),
            prop_name=new_property_name
        )
        return new_property

    def _add_prop_to_field(self):
        new_property = self._create_property()
        create_msk.add_field_def(
            field_name=self.context_field_name,
            new_type=new_property.prop_type,
            new_property=new_property
        )
        row_count = self.field_def_table.rowCount() + 1
        self.field_def_table.setRowCount(row_count)
        self._set_field_def_row(row_count - 1, new_property.prop_name, new_property.prop_type.type_name)

    def _apply_init(self):
        # {(prop_name, type_name): python list compiled from the "Initialization list" cell}
        init_lists = {}
        for r in range(self.field_def_table.rowCount()):
            prop_item = self.field_def_table.item(r, 0)
            type_item = self.field_def_table.item(r, 1)
            init_item = self.field_def_table.item(r, 2)
            text = init_item.text().strip() if init_item is not None else ""
            if not text:                # nothing entered for this property -> skip
                continue
            try:
                # builtins are restricted; comprehensions work because only the globals dict is passed
                init_list = eval(text, {"__builtins__": _INIT_LIST_BUILTINS})
            except Exception:
                raise ValueError("Invalid initialization list")
            if not isinstance(init_list, list):
                raise ValueError("Invalid initialization list")
            prop_type = MSK_Type(type_name=type_item.text())
            prop = MSK_Property(
                prop_type=prop_type,
                prop_name=prop_item.text()
            )
            init_lists[prop] = [MSK_Address(address_type=prop_type, address_value=v) for v in init_list]
        new_field_name = self.create_field_input.text()
        if not new_field_name:
            return
        condition_items = [
            list(zip(init_lists.keys(), values))
            for values in itertools.product(*init_lists.values())
        ]
        for conditions in condition_items:
            create_msk.create_by_filter(
                field_name=new_field_name,
                conditions=conditions,
                is_override=False
            )

    def _on_field_changed(self, text=None):
        if text is None:
            return
        self.context_field_name = text

    def _reload_table(self):
        context_field = MSK_Field(field_name=self.context_field_name)
        self.container_table.clear()
        self.container_table.setRowCount(0)
        self.container_table.setColumnCount(len(context_field.field_ls) + 1)
        header_labels = [self.tr("container id")] + [e[0].prop_name for e in context_field.field_ls]
        self.container_table.setHorizontalHeaderLabels(header_labels)
        prop_col_num = {
            header_item : i for i, header_item in enumerate(header_labels)
        }
        coll = MSK_ContainerCollection(field_name=self.context_field_name)
        k = 0
        for container in coll.container_iter():
            self.container_table.setItem(k, 0, QTableWidgetItem(str(container.container_index)))
            for entity in container:
                self.container_table.setItem(k, prop_col_num[entity.prop.prop_name], QTableWidgetItem(str(container.container_index)))
            k += 1

    def _add_container(self):
        print("add_container")

    def _on_cell_changed(self, row=None, column=None):
        print("on_cell_changed")