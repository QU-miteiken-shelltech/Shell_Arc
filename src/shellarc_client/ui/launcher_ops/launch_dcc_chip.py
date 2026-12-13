from functools import partial

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton
)
from PySide6.QtCore import Qt

from shellarc_engine.config.dcc_spec import DccInfo, launch_tool


class DccLaunchChip(QWidget):
    def __init__(self, 
                 dcc_info: DccInfo, 
                 parent=None):
        super().__init__(parent=parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("DccLaunchChip")
        self.setMaximumHeight(210)
        self.dcc_info = dcc_info
        if self.dcc_info.selected is None:
            return
        self.chip_lo = QHBoxLayout()

        text_lo = QVBoxLayout()
        dcc_name = f"{self.dcc_info.name} (ver. {self.dcc_info.target_version})"
        dcc_name_label = QLabel(dcc_name)
        text_lo.addWidget(dcc_name_label)
        dcc_path_label = QLabel(f"Executable : {self.dcc_info.selected.path}")
        text_lo.addWidget(dcc_path_label)
        self.chip_lo.addLayout(text_lo)

        self.chip_lo.addStretch()
        launch_btn = QPushButton("Launch")
        launch_btn.clicked.connect(partial(launch_tool, self.dcc_info.launch))
        self.chip_lo.addWidget(launch_btn)

        self.setLayout(self.chip_lo)
