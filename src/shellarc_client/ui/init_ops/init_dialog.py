"""Startup check of the MSK data root, and the initial settings when there is none.

The steps run one after another, each in its own small dialog; read InitFlow.run first.
Call right after the QApplication is made, before anything reads the store
(the UI modules read client_config.json as soon as they are imported):

    if not ensure_msk_root():
        return          # the user cancelled: do not start
"""
from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QMessageBox, QProgressDialog, QPushButton, QVBoxLayout
)

from shellarc_engine.config import msk_root, root_profile
from shellarc_msk.mskut.path_solver import ROOT_ENV_VAR, MSKUT_PathSolver


def ensure_msk_root(force_set: bool = False) -> bool:
    """Use MSK_ROOT when it names an existing folder; otherwise run the initial settings.
    A root already set in this process (e.g. by a test) is kept as is.
    Returns False when the user cancelled."""
    if not force_set:
        if MSKUT_PathSolver.root is not None:
            return True
        usable = msk_root.usable_msk_root()
        if usable is not None:
            msk_root.apply_msk_root(usable)
            return True
    return InitFlow().run()


class InitFlow(QObject):
    """The initial settings. A QObject only for self.tr()."""

    def run(self) -> bool:
        """Returns False when the user cancelled."""
        path = msk_root.env_msk_root() or str(msk_root.default_msk_root())
        while True:
            # 1. choose the root
            answer = self.ask_root(path)
            if answer is None:
                return False
            path, save = answer

            # 2. create it and use it
            if not self.use_root(Path(path).expanduser(), save):
                continue

            # 3. files that are already there
            root = str(MSKUT_PathSolver().root_dir)
            choice = self.handle_existing_files(root)
            if choice == "cancel":
                return False
            if choice == "keep":
                return True
            if choice == "other":
                try:
                    msk_root.forget_msk_root()
                except Exception as e:
                    self.warn(e)
                continue

            # 4. the root is empty: fill it from a profile, or not
            return self.install_profile(root)

    def ask_root(self, initial: str) -> tuple[str, bool] | None:
        """(path, save it as MSK_ROOT?), or None when cancelled."""
        dialog = QDialog()
        dialog.setWindowTitle(self.tr("Initial Settings"))
        dialog.setMinimumWidth(600)

        path_edit = QLineEdit(initial)

        def browse() -> None:
            chosen = QFileDialog.getExistingDirectory(
                dialog, self.tr("Choose the MSK data folder"), path_edit.text() or str(Path.home()))
            if chosen:
                path_edit.setText(chosen)

        browse_btn = QPushButton(self.tr("Browse…"))
        browse_btn.setAutoDefault(False)
        browse_btn.clicked.connect(browse)
        path_lo = QHBoxLayout()
        path_lo.addWidget(path_edit, 1)
        path_lo.addWidget(browse_btn)

        save_box = QCheckBox(self.tr("Save as {0}").format(ROOT_ENV_VAR))
        save_box.setChecked(True)
        save_detail = QLabel(self.tr(
            "Saving writes it to your shell startup file (Windows: user environment variables)."))
        save_detail.setWordWrap(True)
        save_detail.setProperty("role", "muted")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setAutoDefault(False)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(self.tr("Set a MSK root directory :")))
        layout.addLayout(path_lo)
        layout.addWidget(save_box)
        layout.addWidget(save_detail)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return path_edit.text().strip(), save_box.isChecked()

    def use_root(self, path: Path, save: bool) -> bool:
        """Create the folder, use it from now on, and save it. False: not a usable folder."""
        if str(path) == ".":        # an empty input
            return False
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.warn(self.tr("Could not create the folder.\n{0}").format(e))
            return False
        msk_root.apply_msk_root(path)
        if save:
            try:
                print(f"[msk_root] {ROOT_ENV_VAR} saved to {msk_root.persist_msk_root(path)}")
            except Exception as e:      # not saved, but usable this time: go on
                self.warn(self.tr("Could not save {0} (the folder is still used this time).\n{1}")
                          .format(ROOT_ENV_VAR, e))
        return True

    def handle_existing_files(self, root: str) -> str:
        """Ask what to do until the root is empty or the user decides otherwise.
        Returns "empty", "keep", "other" (choose another root) or "cancel"."""
        while True:
            names = [str(name) for name in root_profile.existing_items(root)]
            if not names:
                return "empty"

            box = QMessageBox()
            box.setWindowTitle(self.tr("Initial Settings"))
            box.setText(self.tr("There are existing files in the designated MSK root:\n{0}").format(root))
            box.setInformativeText(", ".join(names[:8]) + (", …" if len(names) > 8 else ""))
            keep = box.addButton(self.tr("Use as they are"), QMessageBox.ButtonRole.AcceptRole)
            backup = box.addButton(self.tr("Backup"), QMessageBox.ButtonRole.ActionRole)
            clear = box.addButton(self.tr("Clear"), QMessageBox.ButtonRole.DestructiveRole)
            other = box.addButton(self.tr("Choose another folder"), QMessageBox.ButtonRole.ActionRole)
            box.addButton(QMessageBox.StandardButton.Cancel)
            box.setDefaultButton(keep)
            box.exec()
            clicked = box.clickedButton()

            if clicked == keep:
                return "keep"
            if clicked == other:
                return "other"
            try:
                if clicked == backup:
                    root_profile.backup_root(root)
                elif clicked == clear:
                    if self.confirm_clear(root):
                        root_profile.clear_root(root)
                else:
                    return "cancel"
            except Exception as e:
                self.warn(e)

    def confirm_clear(self, root: str) -> bool:
        answer = QMessageBox.question(
            None,
            self.tr("Confirmation"),
            self.tr("Delete all files in this folder? This cannot be undone.\n{0}").format(root),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def install_profile(self, root: str) -> bool:
        """Ask for a profile URL until it is installed or left empty. False when cancelled."""
        url = ""
        while True:
            url, ok = QInputDialog.getText(
                None,
                self.tr("Client profile"),
                self.tr("Input a ShellArc Client profile URL (https).\n"
                        "Leave it empty to build your own profile.\n\n"
                        "A profile can contain packages and tools that run on your computer.\n"
                        "Only use a URL that you trust."),
                text=url)
            if not ok:
                return False
            url = url.strip()
            if not url:
                return True

            installer = root_profile.ProfileInstaller(url, root)
            progress = QProgressDialog(
                self.tr("Downloading the profile ..."), self.tr("Cancel"), 0, 100)
            progress.setWindowTitle(self.tr("Client profile"))
            progress.setWindowModality(Qt.WindowModality.ApplicationModal)
            progress.setAutoClose(False)
            progress.setAutoReset(False)
            progress.setMinimumDuration(0)

            # the download runs in the server: show its progress until it ends
            installer.start()
            cancelled = False
            while not installer.done and not cancelled:
                progress.setValue(installer.percent)
                QApplication.processEvents()
                time.sleep(0.05)
                # cancel() is False when the files are already being moved: then wait
                cancelled = progress.wasCanceled() and installer.cancel()
            progress.close()

            if cancelled:
                continue
            if installer.error is None:
                return True
            self.warn(self.tr("The profile could not be installed.\n{0}").format(installer.error))

    def warn(self, message) -> None:
        # an error raised in the server carries its traceback
        message = str(message).split("\n\n========= Remote Traceback")[0]
        QMessageBox.warning(None, self.tr("Initial Settings"), message)
