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
        dcc_name = self.tr("{0} (ver. {1})").format(self.dcc_info.name, self.dcc_info.selected.version)    # what Launch starts
        dcc_name_label = QLabel(dcc_name)
        dcc_name_label.setProperty("role", "title")    # large and bold, see style/modern.qss
        text_lo.addWidget(dcc_name_label)
        required_label = QLabel(self.tr("required version: {0}").format(self.dcc_info.target_version or self.tr("not specified")))
        text_lo.addWidget(required_label)
        dcc_path_label = QLabel(self.tr("Executable : {0}").format(self.dcc_info.selected.path))
        text_lo.addWidget(dcc_path_label)
        self.chip_lo.addLayout(text_lo)

        self.chip_lo.addStretch()
        launch_btn = QPushButton(self.tr("Launch"))
        launch_btn.setAutoDefault(False)
        launch_btn.clicked.connect(partial(launch_tool, self.dcc_info.launch))
        self.chip_lo.addWidget(launch_btn)

        self.setLayout(self.chip_lo)
