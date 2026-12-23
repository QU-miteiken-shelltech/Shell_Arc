import shutil

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QDialog, QGroupBox, 
    QFileDialog, QMessageBox, QScrollArea, 
    QSplitter
)
from PySide6.QtCore import Slot, Qt

from shellarc_msk.mskob.container_obj import MSK_Container
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.address_obj import MSK_Address
from shellarc_msk.mskob.type_obj import MSK_Type
from shellarc_client.ui.task_ops.task_display_chip import TaskDisplayChip
from shellarc_client.ui.task_ops.task_register_dialog import RegisterTaskDialog
from shellarc_client.ui.task_ops.call_dialog import TaskCallDialog
from shellarc_engine.mount import mount_file_manager
from shellarc_engine.mskio import read_msk
from shellarc_client.style.widgets import muted_label
from shellarc_engine.config.io_config import ReadClientConfig, ReadProfileConfig


class TaskOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lo = QVBoxLayout(self)
        self.setLayout(self.lo)
        # kept across build_ui(), which runs after every file operation
        self.unfolded = {"detected": False, "untracked": False}

    def build_ui(self):
        """Rebuild the task operations UI with current tracking, detected, and untracked files."""
        self._clear_layout(self.lo)

        scan_lo = QHBoxLayout()
        scan_lo.addStretch()
        reload_btn = QPushButton(self.tr("Reload"))
        reload_btn.setAutoDefault(False)
        reload_btn.clicked.connect(self.build_ui)
        scan_lo.addWidget(reload_btn)
        scan_btn = QPushButton(self.tr("Scan"))
        scan_btn.setAutoDefault(False)
        scan_btn.setProperty("variant", "primary")
        scan_btn.clicked.connect(self._scan_mount_dir)
        scan_lo.addWidget(scan_btn)
        import_btn = QPushButton(self.tr("Import"))
        import_btn.setAutoDefault(False)
        import_btn.clicked.connect(self._import_to_mount)
        scan_lo.addWidget(import_btn)
        self.lo.addLayout(scan_lo)

        mount_file_info = mount_file_manager.get_mount_file_info()
        group_splitter = QSplitter(Qt.Orientation.Vertical)

        tracking_gp = QGroupBox(self.tr("Tracking ({0})").format(len(mount_file_info.get('tracking', {}))))
        tracking_gp_outer_lo = QVBoxLayout(tracking_gp)
        tracking_scroll_area = QScrollArea()
        tracking_scroll_area.setWidgetResizable(True)
        tracking_gp_outer_lo.addWidget(tracking_scroll_area)
        tracking_scroll_widget = QWidget()
        tracking_gp_lo = QVBoxLayout(tracking_scroll_widget)
        tracking_scroll_area.setWidget(tracking_scroll_widget)
        tracking_file_info = mount_file_info.get("tracking", {})
        field_name = ReadProfileConfig.get_config_item("file_linkage", "record_field")
        for file_path, file_info in tracking_file_info.items():
            task_display_item = TaskDisplayChip(
                file_path=file_path,
                affiliated_container=MSK_Container(
                    field_name=field_name,
                    container_index=MSK_HexIndex(file_info.get("affiliation", None))
                ),
                display_type=TaskDisplayChip.TaskDisplayType.STAGED_ZONE,
                allow_custom_tag=True,
                master_ui_widget=self
            )
            tracking_gp_lo.addWidget(task_display_item)
            task_display_item.mount_status_changed_sig.connect(self._mount_status_changed)
        artist_property_ls = ReadProfileConfig.get_config_item("file_linkage", "artist_property")
        artist_property_type = MSK_Type(type_name=artist_property_ls[1])
        artist_property = MSK_Property(
            prop_type=artist_property_type,
            prop_name=artist_property_ls[0]
        )
        user_name = ReadClientConfig.get_config_item("user_name")
        untouched_task_containers = read_msk.filter_container(
            field_name=field_name,
            conditions=[(
                artist_property, MSK_Address(address_type=artist_property_type, address_value=user_name)
            )],
            max_count=100
        )
        touched_task_containers_idx = [
            MSK_HexIndex(file_info.get("affiliation", None)) for _, file_info in tracking_file_info.items()
        ]
        for container in untouched_task_containers:
            if container.container_index in touched_task_containers_idx:
                continue
            task_display_item = TaskDisplayChip(
                file_path=None,
                affiliated_container=container,
                display_type=TaskDisplayChip.TaskDisplayType.UNBINDED_ZONE,
                allow_custom_tag=True,
                master_ui_widget=self
            )
            tracking_gp_lo.addWidget(task_display_item)
            task_display_item.mount_status_changed_sig.connect(self._mount_status_changed)

        if not mount_file_info.get("tracking", {}):
            tracking_gp_lo.addWidget(muted_label(self.tr("No files")))
        tracking_gp_lo.addStretch()
        group_splitter.addWidget(tracking_gp)

        detected_gp = QGroupBox(self.tr("Detected ({0})").format(len(mount_file_info.get('detected', []))))
        detected_gp_outer_lo = QVBoxLayout(detected_gp)
        detected_scroll_area = QScrollArea()
        detected_scroll_area.setWidgetResizable(True)
        detected_gp_outer_lo.addWidget(detected_scroll_area)
        detected_scroll_widget = QWidget()
        detected_gp_lo = QVBoxLayout(detected_scroll_widget)
        detected_scroll_area.setWidget(detected_scroll_widget)
        for file_path in mount_file_info.get("detected", []):
            task_display_item = TaskDisplayChip(
                file_path=file_path,
                affiliated_container=None,
                display_type=TaskDisplayChip.TaskDisplayType.DETECTED_ZONE,
                allow_custom_tag=True
            )
            task_display_item.mount_status_changed_sig.connect(self._mount_status_changed)
            detected_gp_lo.addWidget(task_display_item)
        if not mount_file_info.get("detected", []):
            detected_gp_lo.addWidget(muted_label(self.tr("No files")))
        detected_gp_lo.addStretch()
        detected_gp.setProperty("foldable", True)
        detected_gp.setCheckable(True)
        detected_gp.setChecked(self.unfolded["detected"])
        detected_gp.toggled.connect(lambda checked: self._set_unfolded("detected", checked))
        if not self.unfolded["detected"]:
            detected_scroll_area.hide()
            detected_gp.setFlat(True)
            detected_gp_outer_lo.setContentsMargins(0, 0, 0, 0)
            detected_gp.ensurePolished()
            detected_gp.setMaximumHeight(detected_gp.sizeHint().height())
        group_splitter.addWidget(detected_gp)

        untracked_gp = QGroupBox(self.tr("Untracked ({0})").format(len(mount_file_info.get('untracked', []))))
        untracked_gp_outer_lo = QVBoxLayout(untracked_gp)
        untracked_scroll_area = QScrollArea()
        untracked_scroll_area.setWidgetResizable(True)
        untracked_gp_outer_lo.addWidget(untracked_scroll_area)
        untracked_scroll_widget = QWidget()
        untracked_gp_lo = QVBoxLayout(untracked_scroll_widget)
        untracked_scroll_area.setWidget(untracked_scroll_widget)
        for file_path in mount_file_info.get("untracked", []):
            task_display_item = TaskDisplayChip(
                file_path=file_path,
                affiliated_container=None,
                display_type=TaskDisplayChip.TaskDisplayType.UNSTAGED_ZONE,
                allow_custom_tag=True
            )
            untracked_gp_lo.addWidget(task_display_item)
            task_display_item.mount_status_changed_sig.connect(self._mount_status_changed)
        if not mount_file_info.get("untracked", []):
            untracked_gp_lo.addWidget(muted_label(self.tr("No files")))
        untracked_gp_lo.addStretch()
        untracked_gp.setProperty("foldable", True)
        untracked_gp.setCheckable(True)
        untracked_gp.setChecked(self.unfolded["untracked"])
        untracked_gp.toggled.connect(lambda checked: self._set_unfolded("untracked", checked))
        if not self.unfolded["untracked"]:
            untracked_scroll_area.hide()
            untracked_gp.setFlat(True)
            untracked_gp_outer_lo.setContentsMargins(0, 0, 0, 0)
            untracked_gp.ensurePolished()
            untracked_gp.setMaximumHeight(untracked_gp.sizeHint().height())
        group_splitter.addWidget(untracked_gp)

        group_splitter.setSizes([1, 1, 1])
        self.lo.addWidget(group_splitter)

    def _set_unfolded(self, key: str, unfolded: bool) -> None:
        self.unfolded[key] = unfolded
        self.build_ui()

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())
                item.layout().deleteLater()

    def _scan_mount_dir(self):
        mount_info = mount_file_manager.scan_mounted_dir()
        self.build_ui()
        if mount_info["missing"]:
            QMessageBox.warning(
                self,
                self.tr("Missing files"),
                self.tr("The following tracking files no longer exist :") + "\n" + "\n".join(mount_info["missing"])
            )
        if mount_info["detected"]:
            result = RegisterTaskDialog(mount_info=mount_info, parent=self).exec()
            if result == QDialog.DialogCode.Accepted or result == QDialog.DialogCode.Rejected:
                self.build_ui()
        elif not mount_info["missing"]:
            QMessageBox.information(
                self, 
                self.tr("Up to date"), 
                self.tr("No edited or new items detected in the mount directory")
            )

    def _import_to_mount(self):
        filename, _ = QFileDialog.getOpenFileName(self, self.tr("Select a file"), "", self.tr("Any file (*)"))
        if not filename:
            return
        mount_file_manager.copy_to_mount(src_filepath=filename)
        self._scan_mount_dir()

    @Slot(str, str, object)
    def _mount_status_changed(self, 
                             operation_type: str, 
                             file_path: str, 
                             affiliation: MSK_Container | None
                             ) -> None:
        try:
            if operation_type == "TRACK":
                mount_file_manager.write_file_status(
                    info={"detected": [file_path]}
                ) 
                self._scan_mount_dir()
            elif operation_type == "UNTRACK":
                mount_file_manager.write_file_status(
                    info={"untracked": [file_path]}
                ) 
            elif operation_type == "REMOVE":
                ignored_dir = ReadClientConfig.get_mounted_dir() / "ignore"
                if not ignored_dir.exists():
                    ignored_dir.mkdir(parents=True, exist_ok=False)
                shutil.copy2(file_path, ignored_dir)
                mount_file_manager.write_file_status(
                    info={"remove": [file_path]}
                ) 
            elif operation_type == "CALL":
                if affiliation is None:
                    raise ValueError(
                        "Files without an affiliated MSK_Container is not subjected to MSK Call Operation "
                    )
                task_call_dialog = TaskCallDialog(
                    affiliation=affiliation,
                    file_path=file_path,
                    parent=self
                )
                task_call_dialog.exec()
                if task_call_dialog.workflow_status_dialog is not None:
                    task_call_dialog.workflow_status_dialog.workflow_done.connect(self.build_ui)
            elif operation_type == "IMPORT":
                self._import_to_mount()
            else:
                raise ValueError("Unknown operation type")
        except Exception as e:
            print(e)
        finally:
            if operation_type != "TRACK":
                self.build_ui()

