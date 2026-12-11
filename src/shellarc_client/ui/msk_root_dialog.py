"""Startup check of the MSK data root: the environment variable MSK_ROOT, or a window that asks.

Call right after the QApplication is made, before anything reads the store
(the UI modules read client_config.json as soon as they are imported):

    if not ensure_msk_root():
        return          # the user cancelled: do not start
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, 
    QFileDialog, QHBoxLayout, QLabel, 
    QLineEdit, QMessageBox, QPushButton, 
    QVBoxLayout, QWidget
)

from shellarc_engine.config import msk_root
from shellarc_msk.mskut.path_solver import ROOT_ENV_VAR, MSKUT_PathSolver


def ensure_msk_root(
        parent: Optional[QWidget] = None,
        force_set: bool=False
    ) -> bool:
    """Use MSK_ROOT when it names an existing folder; otherwise ask with MskRootDialog.
    A root already set in this process (e.g. by --root or a test) is kept as is.
    Returns False when the user cancelled."""
    if not force_set:
        if MSKUT_PathSolver.root is not None:
            return True
        usable = msk_root.usable_msk_root()
        if usable is not None:
            msk_root.apply_msk_root(usable)
            return True

    root_set_dialog = MskRootDialog(
        initial=msk_root.env_msk_root() or str(msk_root.default_msk_root()),
        reason_unset=msk_root.env_msk_root() is None, 
        parent=parent
    )
    if root_set_dialog.exec() != QDialog.DialogCode.Accepted:
        return False
    msk_root.apply_msk_root(root_set_dialog.path())
    if root_set_dialog.save_box.isChecked():
        try:
            saved_to = msk_root.persist_msk_root(root_set_dialog.path())
        except Exception as e:     
            QMessageBox.warning(
                parent, 
                "MSK Data Folder",
                f"Could not save {ROOT_ENV_VAR} (the folder is still used this time).\n{e}"
            )
        else:
            print(f"[msk_root] {ROOT_ENV_VAR} saved to {saved_to}")
    return True


class MskRootDialog(QDialog):
    """Asks for the MSK data root folder, and whether to save it as MSK_ROOT."""

    def __init__(self, initial: str = "", reason_unset: bool = True,
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("MSK Data Folder")
        self.setMinimumWidth(600)

        if reason_unset:
            reason = f"The environment variable {ROOT_ENV_VAR} is not set."
        else:
            reason = f"The folder in the environment variable {ROOT_ENV_VAR} ({initial}) was not found."
        intro = QLabel(reason + "\nChoose the MSK data folder (the folder that contains msk/).")
        intro.setWordWrap(True)

        self.path_edit = QLineEdit(str(initial))
        self.path_edit.setPlaceholderText("Root Directory")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.path_edit, 1)
        row.addWidget(browse)

        self.note = QLabel()
        self.note.setWordWrap(True)

        self.save_box = QCheckBox(f"Save as {ROOT_ENV_VAR}")
        self.save_box.setChecked(True)
        self.save_detail = QLabel()
        self.save_detail.setWordWrap(True)
        self.save_detail.setStyleSheet("color: gray;")

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(row)
        layout.addWidget(self.note)
        layout.addWidget(self.save_box)
        layout.addWidget(self.save_detail)
        layout.addWidget(self.buttons)

        self.path_edit.textChanged.connect(self._update)
        self.save_box.toggled.connect(self._update)
        self._update()

    def path(self) -> Path:
        return Path(self.path_edit.text().strip()).expanduser()

    def accept(self) -> None:
        # a folder that does not exist yet (e.g. the suggested default) is created here
        try:
            self.path().mkdir(parents=True, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(self, "MSK Data Folder", f"Could not create the folder.\n{e}")
            return
        super().accept()

    def _browse(self) -> None:
        start = self.path_edit.text().strip() or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self, "Choose the MSK data folder", start)
        if chosen:
            self.path_edit.setText(chosen)

    def _update(self) -> None:
        text = self.path_edit.text().strip()
        ok_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        # OK for an existing folder, or a path that does not exist yet (created on OK)
        valid = bool(text) and (self.path().is_dir() or not self.path().exists())
        ok_button.setEnabled(valid)
        if not text:
            self.note.setText("")
        elif not valid:
            self.note.setText("This path is a file, not a folder.")
        elif not self.path().exists():
            self.note.setText("This folder does not exist yet. It is created when you press OK.")
        elif not (self.path() / MSKUT_PathSolver.space_root).is_dir():
            self.note.setText("This folder has no msk/ yet. When you start with a new folder, "
                              "the folders needed are created automatically.")
        else:
            self.note.setText("")

        if not self.save_box.isChecked():
            self.save_detail.setText("Used for this run only. This window appears again next time.")
        elif sys.platform.startswith("win"):
            self.save_detail.setText("Takes effect for programs started from now on.")
        else:
            line = msk_root.profile_line(self.path()) if valid else f"export {ROOT_ENV_VAR}=…"
            self.save_detail.setText(
                f"This line is written (an existing {ROOT_ENV_VAR} line is replaced):\n{line}\n"
                "Takes effect when the app is started from a newly opened terminal."
            )
