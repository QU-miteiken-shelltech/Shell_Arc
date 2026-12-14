import os
import shutil

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QScrollArea, QFrame,
    QFileDialog, QListWidget, QListWidgetItem,
    QDialog, QLabel, QLineEdit, QMessageBox
)
from PySide6.QtCore import Qt

from shellarc_engine.config.dcc_spec import resolve_tools, set_override_path, DccInfo
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_client.ui.launcher_ops.launch_dcc_chip import DccLaunchChip

class CustomExecPathDialog(QDialog):
    def __init__(self, 
                 dcc_info: DccInfo,
                 parent=None):
        super().__init__(parent=parent)
        self.dcc_info = dcc_info
        self.setWindowTitle(self.tr("Executable of {0}").format(dcc_info.name))
        self.dialog_lo = QVBoxLayout()

        self.dialog_lo.addWidget(QLabel(self.tr("Executable path : ")))

        exec_path_lo = QHBoxLayout()
        self.exec_path_input = QLineEdit("")
        self.exec_path_input.setPlaceholderText(self.tr("Custom executable path ... "))
        exec_path_lo.addWidget(self.exec_path_input)
        browse_file_btn = QPushButton(self.tr("Browse"))
        browse_file_btn.setAutoDefault(False)
        browse_file_btn.setFixedWidth(100)
        browse_file_btn.clicked.connect(self._browse_exec_file)
        exec_path_lo.addWidget(browse_file_btn)
        self.dialog_lo.addLayout(exec_path_lo)

        set_btn = QPushButton(self.tr("Set"))
        set_btn.setAutoDefault(False)
        set_btn.clicked.connect(self._set_custom_exec_path)
        self.dialog_lo.addWidget(set_btn)

        self.setLayout(self.dialog_lo)

    def _browse_exec_file(self):
        filename, _ = QFileDialog.getOpenFileName(self, self.tr("Open"), "", self.tr("Any file (*)"))
        if filename:
            self.exec_path_input.setText(filename.strip())

    def _set_custom_exec_path(self):
        """Write the path to dcc_config.json and close; Launcher Ops redraws itself."""
        dcc_dir = MSKUT_PathSolver().mskfs_dcc
        text = self.exec_path_input.text().strip()
        exec_path = os.path.expanduser(text)
        if exec_path.startswith(("./", "../", ".\\", "..\\")):     # as in dcc_config.json
            exec_path = os.path.normpath(os.path.join(str(dcc_dir), exec_path))
        if not text or not os.path.isabs(exec_path) or not os.path.exists(exec_path):
            QMessageBox.warning(self, self.windowTitle(), self.tr("No such file:\n{0}").format(text))
            return
        set_override_path(dcc_dir / "dcc_config.json", self.dcc_info.name, exec_path)
        self.accept()


class LauncherOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lo = QVBoxLayout(self)

        btn_lo = QHBoxLayout()
        btn_lo.addStretch()
        scan_sys_btn = QPushButton(self.tr("Scan tools"))
        scan_sys_btn.setAutoDefault(False)
        scan_sys_btn.clicked.connect(self._scan_sys_tools)
        btn_lo.addWidget(scan_sys_btn)
        import_dcc_config_btn = QPushButton(self.tr("Import DCC config"))
        import_dcc_config_btn.setAutoDefault(False)
        import_dcc_config_btn.clicked.connect(self._load_dcc_config)
        btn_lo.addWidget(import_dcc_config_btn)
        self.lo.addLayout(btn_lo)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        cards = QWidget()
        self.cards_lo = QVBoxLayout(cards)
        scroll_area.setWidget(cards)
        self.lo.addWidget(scroll_area)

        self.lo.addSpacing(100)
        self.unfound_list_widget = QListWidget()
        self.unfound_list_widget.setMaximumHeight(200)
        self.unfound_list_widget.itemDoubleClicked.connect(self._set_custom_exec_path)
        self.lo.addWidget(self.unfound_list_widget)
        self._scan_sys_tools()

        self.setLayout(self.lo)

    def _scan_sys_tools(self):
        while self.cards_lo.count():
            widget = self.cards_lo.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        self.unfound_list_widget.clear()

        dcc_config_path = MSKUT_PathSolver().mskfs_dcc / "dcc_config.json"
        if not dcc_config_path.exists():
            self.cards_lo.addStretch()
            return

        dcc_infos = resolve_tools(config_path=dcc_config_path)
        unfound_list: list[DccInfo] = []
        for dcc_name, dcc_info in dcc_infos.items():
            if dcc_info.selected is None: 
                unfound_list.append(dcc_info)
                continue
            dcc_launch_chip = DccLaunchChip(
                dcc_info=dcc_info,
                parent=self
            )
            self.cards_lo.addWidget(dcc_launch_chip)
        self.cards_lo.addStretch()

        for unfound_dcc_info in unfound_list:
            if unfound_dcc_info.target_version:
                dcc_name_ver = self.tr("{0} (ver. {1})").format(unfound_dcc_info.name, unfound_dcc_info.target_version)
            else:
                dcc_name_ver = self.tr("{0} (version not specified)").format(unfound_dcc_info.name)
            dcc_item = QListWidgetItem(dcc_name_ver)
            dcc_item.setData(Qt.ItemDataRole.UserRole, unfound_dcc_info)
            self.unfound_list_widget.addItem(dcc_item)

    def _load_dcc_config(self):
        filename, _ = QFileDialog.getOpenFileName(self, self.tr("Open"), "", self.tr("JSON config (*.json)"))
        if filename:
            dcc_config_path = MSKUT_PathSolver().mskfs_dcc / "dcc_config.json"
            shutil.copy2(filename, dcc_config_path)
            self._scan_sys_tools()

    def _set_custom_exec_path(self, clicked_item: QListWidgetItem):
        dcc_info = clicked_item.data(Qt.ItemDataRole.UserRole)
        dcc_name = dcc_info.name     
        custom_exec_path_dialog = CustomExecPathDialog(
            dcc_info=dcc_info,
            parent=self
        )
        result = custom_exec_path_dialog.exec()
        if result == QDialog.DialogCode.Accepted:
            self._scan_sys_tools()
            self._warn_if_still_unfound(dcc_name)

    def _warn_if_still_unfound(self, dcc_name: str):
        for row in range(self.unfound_list_widget.count()):
            info = self.unfound_list_widget.item(row).data(Qt.ItemDataRole.UserRole)
            if info.name == dcc_name:
                QMessageBox.warning(
                    self, dcc_name,
                    self.tr('The path was saved, but {0} is still not usable ({1}).\n'
                            'Change "version" or "strict" in dcc_config.json to use another version.'
                            ).format(dcc_name, info.status)
                )
