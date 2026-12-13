"""The pages of the initial settings: one QDialog each, shown in order by init_dialog.

Every page does its own work when the user confirms it: exec() returns Accepted
only after that work is done, and Rejected when the user cancelled."""
from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QProgressDialog, QPushButton, QVBoxLayout, QWidget
)

from shellarc_engine.config import msk_root, root_profile
from shellarc_msk.mskut.path_solver import ROOT_ENV_VAR


def _warn(page: QWidget, message) -> None:
    # an error raised in the server carries its traceback
    message = str(message).split("\n\n========= Remote Traceback")[0]
    QMessageBox.warning(page, page.windowTitle(), message)


def _ok_cancel(page: QDialog) -> QDialogButtonBox:
    """OK calls page.accept(), Cancel (and Esc) page.reject()."""
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.button(QDialogButtonBox.StandardButton.Cancel).setAutoDefault(False)
    buttons.accepted.connect(page.accept)
    buttons.rejected.connect(page.reject)
    return buttons


class RootPage(QDialog):
    """Page 1: the MSK root. OK creates the folder, uses it and saves it as MSK_ROOT."""

    def __init__(self, initial: str):
        super().__init__()
        self.setWindowTitle(self.tr("Initial Settings"))
        self.setMinimumWidth(600)

        self.path_edit = QLineEdit(initial)
        browse_btn = QPushButton(self.tr("Browse…"))
        browse_btn.setAutoDefault(False)
        browse_btn.clicked.connect(self._browse)
        path_lo = QHBoxLayout()
        path_lo.addWidget(self.path_edit, 1)
        path_lo.addWidget(browse_btn)

        self.save_box = QCheckBox(self.tr("Save as {0}").format(ROOT_ENV_VAR))
        self.save_box.setChecked(True)
        save_detail = QLabel(self.tr(
            "Saving writes it to your shell startup file (Windows: user environment variables)."))
        save_detail.setWordWrap(True)
        save_detail.setProperty("role", "muted")

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.tr("Set a MSK root directory :")))
        layout.addLayout(path_lo)
        layout.addWidget(self.save_box)
        layout.addWidget(save_detail)
        layout.addWidget(_ok_cancel(self))

    def path_text(self) -> str:
        return self.path_edit.text().strip()

    def _browse(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, self.tr("Choose the MSK data folder"), self.path_text() or str(Path.home()))
        if chosen:
            self.path_edit.setText(chosen)

    def accept(self) -> None:
        if not self.path_text():
            return
        path = Path(self.path_text()).expanduser()
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            _warn(self, self.tr("Could not create the folder.\n{0}").format(e))
            return
        msk_root.apply_msk_root(path)
        if self.save_box.isChecked():
            try:
                print(f"[msk_root] {ROOT_ENV_VAR} saved to {msk_root.persist_msk_root(path)}")
            except Exception as e:      # not saved, but usable this time: go on
                _warn(self, self.tr("Could not save {0} (the folder is still used this time).\n{1}")
                      .format(ROOT_ENV_VAR, e))
        super().accept()


class ExistingFilesPage(QDialog):
    """Page 2, only for a root that has files. After Accepted, `choice` is one of
    KEEP (use the files), EMPTIED (ShellArc data backed up or deleted) or OTHER (choose another root)."""

    KEEP, EMPTIED, OTHER = "keep", "emptied", "other"

    def __init__(self, root: str):
        super().__init__()
        self.root = root
        self.choice = self.KEEP
        self.setWindowTitle(self.tr("Initial Settings"))
        self.setMinimumWidth(600)

        warning_label = QLabel(self.tr("There are existing files in the designated MSK root:\n{0}").format(root))
        warning_label.setWordWrap(True)
        names = [str(name) for name in root_profile.existing_items(root)]
        names_label = QLabel(", ".join(names[:8]) + (", …" if len(names) > 8 else ""))
        names_label.setWordWrap(True)
        names_label.setProperty("role", "muted")

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setAutoDefault(False)
        buttons.rejected.connect(self.reject)
        for text, role, slot in (
            (self.tr("Use as they are"), QDialogButtonBox.ButtonRole.AcceptRole, self._keep),
            (self.tr("Backup"), QDialogButtonBox.ButtonRole.ActionRole, self._backup),
            (self.tr("Clear"), QDialogButtonBox.ButtonRole.DestructiveRole, self._clear),
            (self.tr("Choose another folder"), QDialogButtonBox.ButtonRole.ActionRole, self._choose_other),
        ):
            button = buttons.addButton(text, role)
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            if role == QDialogButtonBox.ButtonRole.AcceptRole:
                button.setDefault(True)

        layout = QVBoxLayout(self)
        layout.addWidget(warning_label)
        layout.addWidget(names_label)
        layout.addWidget(buttons)

    def _finish(self, choice: str) -> None:
        self.choice = choice
        self.accept()

    def _keep(self) -> None:
        self._finish(self.KEEP)

    def _backup(self) -> None:
        try:
            root_profile.backup_root(self.root)
        except Exception as e:
            _warn(self, e)
            return
        self._finish(self.EMPTIED)

    def _clear(self) -> None:
        folders = [str(name) for name in root_profile.clearable_dirs(self.root)]
        if not folders:
            _warn(self, self.tr("There is no ShellArc folder to delete in:\n{0}").format(self.root))
            return
        answer = QMessageBox.question(
            self,
            self.tr("Confirmation"),
            self.tr("Delete these folders? Other files are kept. This cannot be undone.\n\n{0}\n\nin {1}")
                .format(", ".join(f"{name}/" for name in folders), self.root),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            root_profile.clear_msk_root(self.root)
        except Exception as e:
            _warn(self, e)
            return
        self._finish(self.EMPTIED)

    def _choose_other(self) -> None:
        try:
            msk_root.forget_msk_root()
        except Exception as e:
            _warn(self, e)
        self._finish(self.OTHER)


class ProfilePage(QDialog):
    """Page 3, for a root without data. OK installs the profile at the URL, if one was given."""

    def __init__(self, root: str):
        super().__init__()
        self.root = root
        self.setWindowTitle(self.tr("Client profile"))
        self.setMinimumWidth(600)

        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://")
        trust_label = QLabel(self.tr("A profile can contain packages and tools that run on your computer. "
                                     "Only use a URL that you trust."))
        trust_label.setWordWrap(True)
        trust_label.setProperty("role", "muted")

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.tr("Input a ShellArc Client profile URL :")))
        layout.addWidget(self.url_edit)
        layout.addWidget(trust_label)
        layout.addWidget(QLabel(self.tr("Leave it empty to build your own profile")))
        layout.addWidget(_ok_cancel(self))

    def accept(self) -> None:
        url = self.url_edit.text().strip()
        if url and not self._install(url):
            return      # stay, to correct the URL or cancel
        super().accept()

    def _install(self, url: str) -> bool:
        installer = root_profile.ProfileInstaller(url, self.root)
        progress = QProgressDialog(self.tr("Downloading the profile ..."), self.tr("Cancel"), 0, 100, self)
        progress.setWindowTitle(self.windowTitle())
        progress.setWindowModality(Qt.WindowModality.WindowModal)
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
        progress.deleteLater()

        if cancelled:
            return False
        if installer.error is not None:
            _warn(self, self.tr("The profile could not be installed.\n{0}").format(installer.error))
            return False
        return True
