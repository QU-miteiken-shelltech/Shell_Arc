import shutil

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QScrollArea, QFrame,
    QFileDialog, QListWidget
)

from shellarc_engine.config.dcc_spec import resolve_tools
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_client.ui.launcher_ops.launch_dcc_chip import DccLaunchChip


class LauncherOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lo = QVBoxLayout(self)

        btn_lo = QHBoxLayout()
        btn_lo.addStretch()
        scan_sys_btn = QPushButton("Scan tools")
        scan_sys_btn.clicked.connect(self.scan_sys_tools)
        btn_lo.addWidget(scan_sys_btn)
        import_dcc_config_btn = QPushButton("Import DCC config")
        import_dcc_config_btn.clicked.connect(self.load_dcc_config)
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
        self.lo.addWidget(self.unfound_list_widget)
        self.scan_sys_tools()

        self.setLayout(self.lo)

    def scan_sys_tools(self):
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
        unfound_list = []
        for dcc_name, dcc_info in dcc_infos.items():
            if dcc_info.selected is None: 
                if dcc_info.target_version:
                    dcc_name_ver = f"{dcc_name} (ver. {dcc_info.target_version})"
                else:
                    dcc_name_ver = f"{dcc_name} (version not specified)"
                unfound_list.append(dcc_name_ver)
                continue
            dcc_launch_chip = DccLaunchChip(
                dcc_info=dcc_info,
                parent=self
            )
            self.cards_lo.addWidget(dcc_launch_chip)
        self.cards_lo.addStretch()
        self.unfound_list_widget.addItems(unfound_list)


    def load_dcc_config(self):
        filename, _ = QFileDialog.getOpenFileName(self, "Open", "", "JSON config (*.json)")
        if filename:
            dcc_config_path = MSKUT_PathSolver().mskfs_dcc / "dcc_config.json"
            shutil.copy2(filename, dcc_config_path)
            self.scan_sys_tools()