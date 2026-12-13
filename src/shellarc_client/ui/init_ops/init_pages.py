"""The pages of the initial settings: one QDialog each, shown in order by init_dialog.

Every page does its own work when the user confirms it: exec() returns Accepted
only after that work is done, and Rejected when the user cancelled."""
from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, 
    QFileDialog, QHBoxLayout, QLabel, 
    QLineEdit, QMessageBox, QProgressDialog, 
    QPushButton, QVBoxLayout
)

from shellarc_engine.config import msk_root
from shellarc_engine.config import root_profile
from shellarc_msk.mskut.path_solver import ROOT_ENV_VAR


class RootPage(QDialog):
    """Page 1: the MSK root. Next creates the folder, uses it and saves it as MSK_ROOT."""

    def __init__(self, initial: str):
        super().__init__()
        self.setWindowTitle(self.tr("Initial Settings"))
        self.setMinimumWidth(600)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.tr("Set a MSK root directory :")))

        path_lo = QHBoxLayout()
        self.path_edit = QLineEdit(initial)
        path_lo.addWidget(self.path_edit, 1)
        browse_btn = QPushButton(self.tr("Browse…"))
        browse_btn.setAutoDefault(False)
        browse_btn.clicked.connect(self._browse_root_folder)
        path_lo.addWidget(browse_btn)
        layout.addLayout(path_lo)

        self.save_box = QCheckBox(self.tr("Save as {0}").format(ROOT_ENV_VAR))
        self.save_box.setChecked(True)
        layout.addWidget(self.save_box)
        save_detail = QLabel(self.tr(
            "Saving writes it to your shell startup file (Windows: user environment variables).")
        )
        save_detail.setWordWrap(True)
        save_detail.setProperty("role", "muted")
        layout.addWidget(save_detail)

        btn_lo = QHBoxLayout()
        btn_lo.addStretch()
        cancel_btn = QPushButton(self.tr("Cancel"))
        cancel_btn.setAutoDefault(False)
        cancel_btn.clicked.connect(self.reject)
        btn_lo.addWidget(cancel_btn)
        next_btn = QPushButton(self.tr("Next"))
        next_btn.setDefault(True)
        next_btn.clicked.connect(self.accept)
        btn_lo.addWidget(next_btn)
        layout.addLayout(btn_lo)

    def _browse_root_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, self.tr("Choose the MSK data folder"), self.path_edit.text().strip() or str(Path.home()))
        if chosen:
            self.path_edit.setText(chosen)

    def accept(self) -> None:
        if not self.path_edit.text().strip():
            return
        path = Path(self.path_edit.text().strip()).expanduser()
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(self, self.windowTitle(), self.tr("Could not create the folder.\n{0}").format(e))
            return
        msk_root.apply_msk_root(path)
        if self.save_box.isChecked():
            try:
                saved_path = msk_root.persist_msk_root(path)
                print(f"[msk_root] {ROOT_ENV_VAR} saved to {saved_path}")
            except Exception as e:      # not saved, but usable this time: go on
                message = str(e).split("\n\n========= Remote Traceback")[0]    
                QMessageBox.warning(
                    self, self.windowTitle(),
                    self.tr("Could not save {0} (the folder is still used this time).\n{1}").format(ROOT_ENV_VAR, message))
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

        layout = QVBoxLayout(self)
        warning_label = QLabel(self.tr("There are existing files in the designated MSK root:\n{0}").format(root))
        warning_label.setWordWrap(True)
        layout.addWidget(warning_label)
        names = [str(name) for name in root_profile.existing_items(root)]
        names_label = QLabel(", ".join(names[:8]) + (", …" if len(names) > 8 else ""))
        names_label.setWordWrap(True)
        names_label.setProperty("role", "muted")
        layout.addWidget(names_label)

        btn_lo = QHBoxLayout()
        btn_lo.addStretch()
        cancel_btn = QPushButton(self.tr("Cancel"))
        cancel_btn.setAutoDefault(False)
        cancel_btn.clicked.connect(self.reject)
        btn_lo.addWidget(cancel_btn)
        other_btn = QPushButton(self.tr("Choose another folder"))
        other_btn.setAutoDefault(False)
        other_btn.clicked.connect(self._choose_another_root)
        btn_lo.addWidget(other_btn)
        clear_btn = QPushButton(self.tr("Clear"))
        clear_btn.setAutoDefault(False)
        clear_btn.setProperty("variant", "danger")
        clear_btn.clicked.connect(self._delete_shellarc_folders)
        btn_lo.addWidget(clear_btn)
        backup_btn = QPushButton(self.tr("Backup"))
        backup_btn.setAutoDefault(False)
        backup_btn.clicked.connect(self._backup_existing_files)
        btn_lo.addWidget(backup_btn)
        keep_btn = QPushButton(self.tr("Use as they are"))
        keep_btn.setDefault(True)
        keep_btn.clicked.connect(lambda: self._close_with_choice(self.KEEP))
        btn_lo.addWidget(keep_btn)
        layout.addLayout(btn_lo)

    def _close_with_choice(self, choice: str) -> None:
        self.choice = choice
        self.accept()

    def _backup_existing_files(self) -> None:
        try:
            root_profile.backup_root(self.root)
        except Exception as e:
            QMessageBox.warning(self, self.windowTitle(), str(e).split("\n\n========= Remote Traceback")[0])
            return
        self._close_with_choice(self.EMPTIED)

    def _delete_shellarc_folders(self) -> None:
        folders = [str(name) for name in root_profile.clearable_dirs(self.root)]
        if not folders:
            QMessageBox.warning(
                self, self.windowTitle(), self.tr("There is no ShellArc folder to delete in:\n{0}").format(self.root))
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
            QMessageBox.warning(self, self.windowTitle(), str(e).split("\n\n========= Remote Traceback")[0])
            return
        self._close_with_choice(self.EMPTIED)

    def _choose_another_root(self) -> None:
        try:
            msk_root.forget_msk_root()
        except Exception as e:
            QMessageBox.warning(self, self.windowTitle(), str(e).split("\n\n========= Remote Traceback")[0])
        self._close_with_choice(self.OTHER)


class ProfilePage(QDialog):
    """Page 3, for a root without data. Finish installs the profile at the URL, if one was given."""

    def __init__(self, root: str):
        super().__init__()
        self.root = root
        self.setWindowTitle(self.tr("Client profile"))
        self.setMinimumWidth(600)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.tr("Input a ShellArc Client profile URL :")))
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://")
        layout.addWidget(self.url_edit)
        trust_label = QLabel(
            self.tr("A profile can contain packages and tools that run on your computer. "
                    "Only use a URL that you trust.")
        )
        trust_label.setWordWrap(True)
        trust_label.setProperty("role", "muted")
        layout.addWidget(trust_label)
        layout.addWidget(QLabel(self.tr("Leave it empty to build your own profile")))

        btn_lo = QHBoxLayout()
        btn_lo.addStretch()
        cancel_btn = QPushButton(self.tr("Cancel"))
        cancel_btn.setAutoDefault(False)
        cancel_btn.clicked.connect(self.reject)
        btn_lo.addWidget(cancel_btn)
        finish_btn = QPushButton(self.tr("Finish"))
        finish_btn.setDefault(True)
        finish_btn.clicked.connect(self.accept)
        btn_lo.addWidget(finish_btn)
        layout.addLayout(btn_lo)

    def accept(self) -> None:
        url = self.url_edit.text().strip()
        if url and not self._install_profile(url):
            return      # stay, to correct the URL or cancel
        super().accept()

    def _install_profile(self, url: str) -> bool:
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
            QMessageBox.warning(
                self, self.windowTitle(), self.tr("The profile could not be installed.\n{0}").format(installer.error))
            return False
        return True
