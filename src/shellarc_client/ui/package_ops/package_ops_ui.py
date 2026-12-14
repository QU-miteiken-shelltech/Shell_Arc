import pygit2

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea,
    QFrame, QHBoxLayout, QPushButton, QMessageBox
)

from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_client.ui.package_ops.package_chip import PackageChip

# milliseconds; the second one limits each wait for data, not the whole transfer
GIT_CONNECT_TIMEOUT_MS = 10_000
GIT_SERVER_TIMEOUT_MS = 30_000


class PackageOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.lo = QVBoxLayout(self)

        btn_lo = QHBoxLayout()
        btn_lo.addStretch()
        self.connect_git_btn = QPushButton("")
        self._update_connect_btn()
        self.connect_git_btn.clicked.connect(self.connect_package_git)
        btn_lo.addWidget(self.connect_git_btn)
        self.lo.addLayout(btn_lo)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        cards = QWidget()
        self.cards_lo = QVBoxLayout(cards)
        scroll_area.setWidget(cards)
        self._build_packages_view()
        self.lo.addWidget(scroll_area)

        self.setLayout(self.lo)

    def _build_packages_view(self):
        path_solver = MSKUT_PathSolver()
        for base_path in (path_solver.mskfs_stdpackages, path_solver.mskfs_packages):
            for item in base_path.iterdir():
                if not item.is_dir() or not (item / "sa_package.ini").is_file():
                    continue
                package_config = item / "sa_package.ini"
                package_chip = PackageChip(
                    package_config=package_config,
                    parent=self
                )
                self.cards_lo.addWidget(package_chip)
        self.cards_lo.addStretch()

    def _update_connect_btn(self):
        std_package_dir = MSKUT_PathSolver().mskfs_stdpackages
        git_file = std_package_dir / ".git"
        if git_file.exists():
            self.connect_git_btn.setText(self.tr("Update official packages"))
            self.connect_git_btn.setToolTip(
                self.tr("Update official packages provided or verified by the ShellArc dev team")
            )
        else:
            self.connect_git_btn.setText(self.tr("Introduce official packages"))
            self.connect_git_btn.setToolTip(
                self.tr("Introduce official packages provided or verified by the ShellArc dev team")
            )


    def _redraw_package_chips(self):
        while self.cards_lo.count():
            widget = self.cards_lo.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        self._build_packages_view()

    def connect_package_git(self):
        std_package_dir = MSKUT_PathSolver().mskfs_stdpackages
        git_file = std_package_dir / ".git"
        pygit2.settings.server_connect_timeout = GIT_CONNECT_TIMEOUT_MS
        pygit2.settings.server_timeout = GIT_SERVER_TIMEOUT_MS
        try:
            if git_file.exists():
                repo = pygit2.Repository(str(std_package_dir))
                remote = repo.remotes["origin"]
                remote.fetch()

                remote_head = repo.lookup_reference("refs/remotes/origin/HEAD")
                target_ref_name = remote_head.target  
                target_oid = repo.lookup_reference(target_ref_name).target
                branch_name = target_ref_name.split("/")[-1]

                local_branch_ref = f"refs/heads/{branch_name}"
                if local_branch_ref in repo.references:
                    repo.references[local_branch_ref].set_target(target_oid)
                else:
                    repo.create_branch(branch_name, repo[target_oid])

                repo.set_head(local_branch_ref)
                repo.reset(target_oid, pygit2.GIT_RESET_HARD)
            else:
                git_url = "https://github.com/QU-miteiken-shelltech/ShellArc_Official_Packages.git"
                repo = pygit2.clone_repository(git_url, str(std_package_dir))
        except pygit2.GitError as e:
            QMessageBox.warning(
                self,
                self.tr("Official packages"),
                self.tr("Could not get the official packages. Check your network connection.\n{0}").format(e)
            )
            return

        self._update_connect_btn()
        self._redraw_package_chips()

