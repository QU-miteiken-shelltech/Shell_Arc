from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, 
    QLabel, QLineEdit, QMessageBox, 
    QPushButton, QVBoxLayout, QWidget
)

from shellarc_engine.config import msk_root
from shellarc_client.ui.init_ops.init_page_base import InitSettingPage
from shellarc_msk.mskut.path_solver import ROOT_ENV_VAR, MSKUT_PathSolver


class MskRootPage(InitSettingPage):
    """Asks for the MSK data root folder, and whether to save it as MSK_ROOT."""

    def __init__(self, initial: str = "", reason_unset: bool = True,
                 parent: Optional[QWidget] = None):
        super().__init__(parent)

        if reason_unset:
            reason = self.tr("The environment variable {0} is not set.").format(ROOT_ENV_VAR)
        else:
            reason = self.tr("The folder in the environment variable {0} ({1}) was not found.").format(ROOT_ENV_VAR, initial)
        intro = QLabel(reason + "\n" + self.tr("Set a MSK root directory :"))
        intro.setWordWrap(True)

        self.path_edit = QLineEdit(str(initial))
        self.path_edit.setPlaceholderText(self.tr("Root Directory"))
        browse = QPushButton(self.tr("Browse…"))
        browse.setAutoDefault(False)
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.path_edit, 1)
        row.addWidget(browse)

        self.note = QLabel()
        self.note.setWordWrap(True)

        self.save_box = QCheckBox(self.tr("Save as {0}").format(ROOT_ENV_VAR))
        self.save_box.setChecked(True)
        self.save_detail = QLabel()
        self.save_detail.setWordWrap(True)
        self.save_detail.setProperty("role", "muted")

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(row)
        layout.addWidget(self.note)
        layout.addWidget(self.save_box)
        layout.addWidget(self.save_detail)
        layout.addStretch()

        self.path_edit.textChanged.connect(self._update)
        self.save_box.toggled.connect(self._update)
        self._update()

    def path(self) -> Path:
        return Path(self.path_edit.text().strip()).expanduser()

    def is_complete(self) -> bool:
        # an existing folder, or a path that does not exist yet (created on commit)
        text = self.path_edit.text().strip()
        return bool(text) and (self.path().is_dir() or not self.path().exists())

    def commit(self) -> bool:
        # a folder that does not exist yet (e.g. the suggested default) is created here
        try:
            self.path().mkdir(parents=True, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(self, self.tr("MSK Data Folder"), self.tr("Could not create the folder.\n{0}").format(e))
            return False
        return True

    def _browse(self) -> None:
        start = self.path_edit.text().strip() or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self, self.tr("Choose the MSK data folder"), start)
        if chosen:
            self.path_edit.setText(chosen)

    def _update(self) -> None:
        text = self.path_edit.text().strip()
        valid = self.is_complete()
        self.complete_changed.emit()
        if not text:
            self.note.setText("")
        elif not valid:
            self.note.setText(self.tr("This path is a file, not a folder."))
        elif not self.path().exists():
            self.note.setText(self.tr("This folder does not exist yet. It is created when you press Finish."))
        elif not (self.path() / MSKUT_PathSolver.space_root).is_dir():
            self.note.setText(self.tr("This folder has no msk/ yet. When you start with a new folder, "
                                      "the folders needed are created automatically."))
        else:
            self.note.setText("")

        if not self.save_box.isChecked():
            self.save_detail.setText(self.tr("Used for this run only. This window appears again next time."))
        elif sys.platform.startswith("win"):
            self.save_detail.setText(self.tr("Takes effect for programs started from now on."))
        else:
            line = msk_root.profile_line(self.path()) if valid else f"export {ROOT_ENV_VAR}=…"
            self.save_detail.setText(self.tr(
                "This line is written (an existing {0} line is replaced):\n{1}\n"
                "Takes effect when the app is started from a newly opened terminal."
            ).format(ROOT_ENV_VAR, line))

class RemoteImagePage(InitSettingPage):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        button = QPushButton(self.tr("Hello"))
        button.setAutoDefault(False)
        button.clicked.connect(self._say_hello)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.tr("Page 2")))
        layout.addWidget(button)
        layout.addStretch()

    def _say_hello(self) -> None:
        QMessageBox.information(self, self.tr("Page 2"), self.tr("hello Qt"))


class SysAppScanPage(InitSettingPage):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        button = QPushButton(self.tr("Hello"))
        button.setAutoDefault(False)
        button.clicked.connect(self._say_hello)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.tr("Page 3")))
        layout.addWidget(button)
        layout.addStretch()

    def _say_hello(self) -> None:
        QMessageBox.information(self, self.tr("Page 3"), self.tr("hello Qt"))
