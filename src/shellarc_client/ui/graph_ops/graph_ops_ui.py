from __future__ import annotations
from typing import Optional, overload

from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QPainter, QAction
from PySide6.QtWidgets import (
    QGraphicsView, QMenu, QVBoxLayout, 
    QWidget, QComboBox, QGridLayout,
    QLabel, QHBoxLayout, QLineEdit,
    QWidgetAction, QDialog
)

from shellarc_client.ui.graph_ops.node_editor import MSKDN_NodeScene, MSKDN_NodeWidget
from shellarc_client.ui.graph_ops.create_container import ContainerCreateDialog
from shellarc_engine.mskio import read_msk, create_msk
from shellarc_msk.mskob.field_obj import MSK_Field
from shellarc_msk.mskob.address_obj import MSK_Address
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
from shellarc_msk.mskdn.metanode import MSKDN_Metanode

from shellarc_client.style.widgets import muted_label

class GraphOpsUi(QWidget):
 
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("MSKDN Node Editor"))
        self.scene = MSKDN_NodeScene(self)
 
        lo = QVBoxLayout(self)
        lo.setContentsMargins(12, 12, 12, 12)

        settings_lo = QGridLayout()
        settings_lo.addWidget(QLabel(self.tr("Field : ")), 0, 0)
        self.field_combo = QComboBox()
        self.field_combo.clear()
        self.field_combo.addItems(MSK_Field.field_names())
        settings_lo.addWidget(self.field_combo, 0, 1)

        settings_lo.addWidget(QLabel(self.tr("Pivot property : ")), 1, 0)
        self.pivot_property_combo = QComboBox()
        self.pivot_property_combo.clear()
        settings_lo.addWidget(self.pivot_property_combo, 1, 1)
        self.pivot_property = None

        settings_lo.addWidget(QLabel(self.tr("Pivot value : ")), 2, 0)
        self.pivot_value_combo = QComboBox()
        self.pivot_value_combo.clear()
        settings_lo.addWidget(self.pivot_value_combo, 2, 1)
        self.pivot_value = None

        settings_lo.addWidget(QLabel(self.tr("Display property : ")), 3, 0)
        self.display_property_combo = QComboBox()
        self.display_property_combo.clear()
        settings_lo.addWidget(self.display_property_combo, 3, 1)
        self.display_property = None
        for combo in (self.field_combo, self.pivot_property_combo,
                      self.pivot_value_combo, self.display_property_combo):
            combo.setMinimumWidth(240)
        settings_lo.setColumnStretch(2, 1)     # the empty column takes the spare width
        lo.addLayout(settings_lo)
        lo.addWidget(muted_label(self.tr("Right-click the canvas to add a node.")))

        self.field_combo.currentIndexChanged.connect(self._switch_field)
        self.pivot_property_combo.currentIndexChanged.connect(self.switch_pivot_property)
        self.pivot_value_combo.currentIndexChanged.connect(self.switch_pivot_value)
        self.display_property_combo.currentIndexChanged.connect(self.switch_display_property)

        self._switch_field()
        self.switch_display_property()

        self.view = QGraphicsView(self.scene, self)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        lo.addWidget(self.view)

        self.setLayout(lo)

        self.resize(800, 500)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._build_context_menu)

    def _switch_field(self):
        new_field_name = self.field_combo.currentText()
        current_field = MSK_Field(field_name=new_field_name)
        self.field_members = [p for p in current_field.field_ls]
        self.field_name = new_field_name
        self.pivot_property_combo.clear()
        self.display_property_combo.clear()
        for field_item in current_field.field_ls:
            field_item_first = field_item[0]
            self.pivot_property_combo.addItem(
                field_item_first.prop_name,  field_item_first
            )
            self.display_property_combo.addItem(
                field_item_first.prop_name,  field_item_first
            )

    def switch_pivot_property(self):
        """Reload pivot value choices for the currently selected pivot property."""
        pivot_property : MSK_Property = self.pivot_property_combo.currentData()
        self.pivot_property = pivot_property
        entities = read_msk.get_entities_by_property(
            target_field_name=self.field_name,
            requested_property=pivot_property,
            eliminate_duplication=True
        )
        entities.sort(
            key=lambda x : x.address.value
        )
        self.pivot_value_combo.clear()
        for e in entities:
            self.pivot_value_combo.addItem(
                e.address.value, e
            )
        self.scene.clear()

    def switch_pivot_value(self):
        """Rebuild ``available_metanodes`` matching the selected pivot property and value."""
        pivot_property : MSK_Property = self.pivot_property_combo.currentData()
        pivot_value_entity = self.pivot_value_combo.currentData() 
        self.pivot_value = pivot_value_entity
        self.available_metanodes: list[MSKDN_Metanode] = [
            MSKDN_Metanode.container_to_metanode(
                container=container
            ) for container in read_msk.filter_container_by_entity(
                target_field_name=self.field_name,
                filter_property=pivot_property,
                filter_entity=pivot_value_entity
            )
        ]
        self.scene.clear()

    def switch_display_property(self):
        """Set each available metanode's primary node to the selected display property."""
        if not hasattr(self, "available_metanodes") or not self.available_metanodes:
            print("available_metanodes not created")
            return
        self.display_property = self.display_property_combo.currentData()
        for metanode in self.available_metanodes:
            for i, entity in enumerate(metanode):
                if entity.prop == self.display_property:
                    metanode.prim_node = i
                    break
        for node_item in self.scene.items():
            if not isinstance(node_item, MSKDN_NodeWidget):
                continue
            node_item.reset_title()

    def _build_context_menu(self, position: QPoint):
        menu = QMenu(self)
        menu.clear()

        glob_pos = self.mapToGlobal(position)
        view_pos = self.view.mapFromGlobal(glob_pos)
        scene_pos = self.view.mapToScene(view_pos)

        for available_metanode in self.available_metanodes:
            action = menu.addAction(available_metanode.get_prim_node().address.value)
            action.setData(available_metanode)
            action.triggered.connect(
                lambda 
                checked=False, a=action, p=scene_pos: 
                self._spawn_node(p, a)
            )

        create_container_widget = QWidget()
        create_container_lo = QHBoxLayout(create_container_widget)
        create_container_lo.setContentsMargins(6, 4, 6, 4)
        new_container_input = QLineEdit("")
        new_container_input.setPlaceholderText("Create new ...")
        new_container_input.editingFinished.connect(
            lambda: self._create_container_from_node(new_container_input)
        )
        create_container_lo.addWidget(new_container_input)
        new_container_input.editingFinished.connect(
            lambda: self._create_container_from_node(
                spawn_pos=scene_pos,
                new_input=new_container_input
            )
        )

        create_container_action = QWidgetAction(menu)
        create_container_action.setDefaultWidget(create_container_widget)
        menu.addAction(create_container_action)

        menu.exec(glob_pos)

    def _create_container_from_node(self, spawn_pos: QPointF, new_input: QLineEdit):
        requied_properties_dict = { x[0] : "" for x in self.field_members }
        requied_properties_dict[self.pivot_property] = self.pivot_value.address.value
        requied_properties_dict[self.display_property] = new_input.text()

        container_create_dialog = ContainerCreateDialog(
            creating_properties=requied_properties_dict,
            parent=self
        )
        result = container_create_dialog.exec()
        if result != QDialog.DialogCode.Accepted:
            return
        creating_containers = container_create_dialog.creating_properties

    @overload
    def _spawn_node(self, 
                    spawn_pos: QPointF,
                    action: QAction):
        ...

    @overload
    def _spawn_node(self, 
                    spawn_pos: QPointF,
                    creating_containers: Optional[dict[MSK_Property, str]]=None):
        ...

    def _spawn_node(self, 
                    spawn_pos: QPointF, 
                    action: QAction, 
                    creating_containers: Optional[dict[MSK_Property, str]]=None):
        if creating_containers is None:
            if isinstance(action, QAction):
                metanode : MSKDN_Metanode = action.data()
                self.scene.add_node(
                    metanode=metanode,
                    input_num=1,
                    output_num=1,
                    pos=spawn_pos
                )
        else:
            new : list[tuple[MSK_Property, MSK_Address]] = []
            for prop, val in creating_containers.items():
                address = MSK_Address(
                    address_type=prop.prop_type,
                    address_value=val
                )
                new.append((prop, address))
            created_container = create_msk.create_by_filter(
                field_name=self.field_name,
                conditions=new,
                is_override=True
            )
            metanode = MSKDN_Metanode.container_to_metanode(
                container=created_container
            )
            self.scene.add_node(
                metanode=metanode,
                input_num=1,
                output_num=1,
                pos=spawn_pos
            )
