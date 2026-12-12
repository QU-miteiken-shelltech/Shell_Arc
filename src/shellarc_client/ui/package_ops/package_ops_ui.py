from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QScrollArea, QFrame
)

from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_client.ui.package_ops.package_chip import PackageChip


class PackageOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lo = QVBoxLayout(self)

        # the cards scroll, so that many packages do not stretch the window
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        cards = QWidget()
        cards_lo = QVBoxLayout(cards)
        scroll_area.setWidget(cards)
        self.lo.addWidget(scroll_area)

        base_path = MSKUT_PathSolver().mskfs_packages
        for item in base_path.iterdir():
            if not item.is_dir() or not (item / "sa_package.ini").is_file():
                continue
            package_config = item / "sa_package.ini"
            package_chip = PackageChip(
                package_config=package_config,
                parent=self
            )
            cards_lo.addWidget(package_chip)
        cards_lo.addStretch()

        self.setLayout(self.lo)

