from enum import StrEnum
from pathlib import Path

from shellarc_client.style.widgets import muted_label
from PySide6.QtWidgets import (
    QWidget, QFrame, QHBoxLayout,
    QVBoxLayout, QLabel, QPushButton,
    QFileDialog, QDialog
)
from PySide6.QtGui import QMouseEvent, QDesktopServices
from PySide6.QtCore import (
    Signal, Qt, QUrl
)

from shellarc_msk.mskob.container_obj import MSK_Container
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.type_obj import MSK_Type
from shellarc_engine.config.read_config import ReadProfileConfig
from shellarc_engine.mount import mount_file_manager
from shellarc_client.ui.task_ops.tag_creator import TagCreatorDialog, CustomTag

class FileHyperlink(QLabel):
    file_hyperlink_clicked = Signal(str)

    def __init__(self, text: str, file_path: str, parent=None):
        super().__init__(text=text, parent=parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.file_path = file_path

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        """Emit ``file_hyperlink_clicked`` when double-clicked with the left button.

        Args:
            event: Mouse double-click event passed by Qt.
        """
        if event.button() == Qt.MouseButton.LeftButton:
            self.file_hyperlink_clicked.emit(self.file_path)
        super().mouseDoubleClickEvent(event)

        
class TaskDisplayChip(QWidget):
    mount_status_changed_sig = Signal(str, str, object) 
    # Operation(= CALL, TRACK, UNTRACK, REMOVE), file_path, affiliation

    class TaskDisplayType(StrEnum):
        STAGED_ZONE = "staged_zone"
        DETECTED_ZONE = "detected_zone"
        UNSTAGED_ZONE = "unstaged_zone"
        UNBINDED_ZONE = "unbinded_zone"

    def __init__(self, 
                 file_path: str,
                 affiliated_container: MSK_Container | None,
                 display_type: TaskDisplayType,
                 allow_custom_tag: bool=True,
                 master_ui_widget=None,
                 parent=None):
        super().__init__(parent=parent)
        self.affiliated_container = affiliated_container
        self.file_path = file_path
        self.master_ui_widget = master_ui_widget
        if affiliated_container is None and display_type == self.TaskDisplayType.STAGED_ZONE:
            raise ValueError("An affiliated container must be designated in order to build a staged zone chip")
        
        container_frame = QFrame()
        container_frame.setObjectName("card")

        chip_lo = QVBoxLayout(container_frame)

        operation_lo = self._switch_ui(display_type=display_type)
        chip_lo.addLayout(operation_lo)

        if allow_custom_tag and self.affiliated_container is not None:
            self.custom_tag_lo = QHBoxLayout()
            add_custom_tag_btn = QPushButton(self.tr("+ Tag"))
            add_custom_tag_btn.setAutoDefault(False)
            add_custom_tag_btn.setObjectName("tagButton")
            self.custom_tag_lo.addWidget(add_custom_tag_btn)
            add_custom_tag_btn.clicked.connect(self._add_tag)
            tag_info = mount_file_manager.get_tag_info(file_path=self.file_path)
            if tag_info:
                self.custom_tag_lo.addSpacing(8)
                for tag_title, tag_config in mount_file_manager.get_tag_info(file_path=self.file_path).items():
                    new_tag = CustomTag(
                        title=tag_title,
                        affiliated_container=self.affiliated_container,
                        base_color = tag_config.get("base_color", "#16a085"),
                        expression=tag_config.get("expression", None),
                        parent=self
                    )
                    new_tag.tag_changed_sig.connect(self._refresh_master)
                    self.custom_tag_lo.addWidget(new_tag)
            self.custom_tag_lo.addStretch()
            chip_lo.addLayout(self.custom_tag_lo)

        outer_lo = QVBoxLayout(self)
        outer_lo.setContentsMargins(0, 0, 0, 0)
        outer_lo.addWidget(container_frame)

    def _switch_ui(self, display_type: TaskDisplayType) -> QHBoxLayout:
        if display_type == self.TaskDisplayType.STAGED_ZONE:
            operation_lo = self._build_tracking_ui()
        elif display_type == self.TaskDisplayType.DETECTED_ZONE:
            operation_lo = self._build_detected_ui()
        elif display_type == self.TaskDisplayType.UNSTAGED_ZONE:
            operation_lo = self._build_unstaged_ui()
        return operation_lo

    def _build_chip_title(self):
        filter_elements = ReadProfileConfig.get_config_item("file_linkage", "filter_property")
        # element = [prop, type]
        chip_title_ls = []
        for e in filter_elements:
            filter_property_name, filter_type_name = e[0], e[1]
            filter_type = MSK_Type(type_name=filter_type_name)
            filter_property = MSK_Property(prop_type=filter_type, prop_name=filter_property_name)
            entity = self.affiliated_container.request_entity(requesting_prop=filter_property)
            chip_title_ls.append(f"{filter_property_name} : {entity.address.value}")
        chip_title = " / ".join(chip_title_ls)
        return chip_title

    def _build_file_label(self, title: str, subtitle: str) -> QVBoxLayout:
        label_lo = QVBoxLayout()
        label_lo.setSpacing(2)
        file_hyperlink = FileHyperlink(text=title, file_path=self.file_path)
        file_hyperlink.setProperty("role", "heading")
        file_hyperlink.setToolTip(self.tr("{0}\nDouble-click to open").format(self.file_path))
        file_hyperlink.file_hyperlink_clicked.connect(self._file_hyperlink_clicked_callback)
        label_lo.addWidget(file_hyperlink)
        label_lo.addWidget(muted_label(subtitle))
        return label_lo

    def _build_tracking_ui(self) -> QHBoxLayout:
        operation_lo = QHBoxLayout()
        chip_title = self._build_chip_title()
        operation_lo.addLayout(self._build_file_label(chip_title, Path(self.file_path).name))
        operation_lo.addStretch()
        call_btn = QPushButton(self.tr("Call"))
        call_btn.setAutoDefault(False)
        call_btn.setProperty("variant", "primary")
        call_btn.clicked.connect(lambda: self._mount_status_changed(operation_type="CALL"))
        operation_lo.addWidget(call_btn)
        untrack_btn = QPushButton(self.tr("Untrack"))
        untrack_btn.setAutoDefault(False)
        untrack_btn.clicked.connect(lambda: self._mount_status_changed(operation_type="UNTRACK"))
        operation_lo.addWidget(untrack_btn)

        return operation_lo

    def _build_detected_ui(self) -> QHBoxLayout:
        operation_lo = QHBoxLayout()
        path = Path(self.file_path)
        operation_lo.addLayout(self._build_file_label(path.name, str(path.parent)))
        operation_lo.addStretch()
        track_btn = QPushButton(self.tr("Track"))
        track_btn.setAutoDefault(False)
        track_btn.setProperty("variant", "primary")
        track_btn.clicked.connect(lambda: self._mount_status_changed(operation_type="TRACK"))
        operation_lo.addWidget(track_btn)
        untrack_btn = QPushButton(self.tr("Untrack"))
        untrack_btn.setAutoDefault(False)
        untrack_btn.clicked.connect(lambda: self._mount_status_changed(operation_type="UNTRACK"))
        operation_lo.addWidget(untrack_btn)

        return operation_lo

    def _build_unstaged_ui(self) -> QHBoxLayout:
        operation_lo = QHBoxLayout()
        path = Path(self.file_path)
        operation_lo.addLayout(self._build_file_label(path.name, str(path.parent)))
        operation_lo.addStretch()
        track_btn = QPushButton(self.tr("Track"))
        track_btn.setAutoDefault(False)
        track_btn.setProperty("variant", "primary")
        track_btn.clicked.connect(lambda: self._mount_status_changed(operation_type="TRACK"))
        operation_lo.addWidget(track_btn)
        remove_btn = QPushButton(self.tr("Remove"))
        remove_btn.setAutoDefault(False)
        remove_btn.setProperty("variant", "danger")
        remove_btn.clicked.connect(lambda: self._mount_status_changed(operation_type="REMOVE"))
        operation_lo.addWidget(remove_btn)

        return operation_lo

    # def build_unbind_ui(self) -> QHBoxLayout:
    #     operation_lo = QHBoxLayout()
    #     chip_title = f" \
    #         {self.affiliated_container.request_entity(requesting_prop=MSK_Property(prop_name="cut_num", prop_type="CutNo"))} - \
    #         {self.affiliated_container.request_entity(requesting_prop=MSK_Property(prop_name="work", prop_type="Work"))} \
    #     "
    #     file_hyperlink = QLabel(chip_title)
    #     operation_lo.addWidget(file_hyperlink)
    #     operation_lo.addStretch()
    #     stage_btn = QPushButton("Bind")
    #     operation_lo.addWidget(stage_btn)

    #     return operation_lo

    def _mount_status_changed(self, operation_type: str):
        self.mount_status_changed_sig.emit(
            operation_type, 
            self.file_path,
            self.affiliated_container if self.affiliated_container is not None else None
        )

    def browse_file_to_bind(self):
        """Open a file dialog to select a file for binding."""
        filename, _ = QFileDialog.getOpenFileName(self, self.tr("Open"), "", self.tr("All files (*)"))
        if filename:
            pass

    def _add_tag(self):
        result = TagCreatorDialog(parent=self).exec()
        if result == QDialog.DialogCode.Accepted:
            self._refresh_master()

    def _refresh_master(self):
        if self.master_ui_widget is not None:
            self.master_ui_widget.build_ui()
    
    def _file_hyperlink_clicked_callback(self, file_path: str):
        local_url = QUrl.fromLocalFile(file_path)
        open_succed = QDesktopServices.openUrl(local_url)
        if not open_succed:
            raise f"path {file_path} not exist, or no application to open the file"

        