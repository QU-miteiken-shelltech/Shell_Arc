from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel
)

from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_client.ui.package_ops.package_chip import PackageChip


class PackageOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lo = QVBoxLayout(self)

        base_path = MSKUT_PathSolver().mskfs_packages
        for item in base_path.iterdir():
            if not item.is_dir() or not (item / "sa_package.ini").is_file():
                continue
            package_config = item / "sa_package.ini"
            package_chip = PackageChip(
                package_config=package_config,
                parent=self
            )
            self.lo.addWidget(package_chip)

        self.setLayout(self.lo)

