"""The pages of the initial settings: one QDialog each, shown in order by init_dialog.

Every page does its own work when the user confirms it: exec() returns Accepted
only after that work is done, and Rejected when the user cancelled."""
from __future__ import annotations

import os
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

        self.dialog_lo = QVBoxLayout(self)
        self.dialog_lo.addWidget(QLabel(self.tr("Set a MSK root directory :")))

        path_lo = QHBoxLayout()
        self.path_edit = QLineEdit(initial)
        path_lo.addWidget(self.path_edit, 1)
        browse_btn = QPushButton(self.tr("Browse…"))
        browse_btn.setAutoDefault(False)
        browse_btn.clicked.connect(self._browse_root_folder)
        path_lo.addWidget(browse_btn)
        self.dialog_lo.addLayout(path_lo)

        self.save_box = QCheckBox(self.tr("Save as {0}").format(ROOT_ENV_VAR))
        self.save_box.setChecked(True)
        self.dialog_lo.addWidget(self.save_box)
        save_detail_label = QLabel(self.tr(
            "Saving writes it to your shell startup file (Windows: user environment variables).")
        )
        save_detail_label.setWordWrap(True)
        save_detail_label.setProperty("role", "muted")
        self.dialog_lo.addWidget(save_detail_label)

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
        self.dialog_lo.addLayout(btn_lo)

    def _browse_root_folder(self) -> None:
        chosen_root_dir = QFileDialog.getExistingDirectory(
            self, self.tr("Choose the MSK data folder"), self.path_edit.text().strip() or str(Path.home()))
        if chosen_root_dir:
            self.path_edit.setText(chosen_root_dir)

    def accept(self) -> None:
        """Create, apply, and optionally persist the selected MSK root directory.

        Does nothing if the path input is blank or if creating the directory
        fails. Persistence failures show a warning but still accept the dialog
        so the folder remains usable for the current session.
        """
        if not self.path_edit.text().strip():
            return
        root_path = Path(self.path_edit.text().strip()).expanduser()
        try:
            root_path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(self, self.windowTitle(), self.tr("Could not create the folder.\n{0}").format(e))
            return
        msk_root.apply_msk_root(root_path)
        if self.save_box.isChecked():
            try:
                saved_profile_path = msk_root.persist_msk_root(root_path)
                print(f"[msk_root] {ROOT_ENV_VAR} saved to {saved_profile_path}")
            except Exception as e:      # not saved, but usable this time: go on
                save_error_message = str(e).split("\n\n========= Remote Traceback")[0]    
                QMessageBox.warning(
                    self, self.windowTitle(),
                    self.tr("Could not save {0} (the folder is still used this time).\n{1}").format(ROOT_ENV_VAR, save_error_message))
        super().accept()


class MountSettingPage(QDialog):
    """Page 2: Setting MSK mount directory."""

    def __init__(self, root: str):
        super().__init__()
        self.root = root
        self.setWindowTitle(self.tr("Initial Settings"))
        self.setMinimumWidth(600)

        self.dialog_lo = QVBoxLayout(self)
        self.dialog_lo.addWidget(QLabel(self.tr("Set a mount directory :")))

        path_lo = QHBoxLayout()
        initial_default_mount = str(Path(root) / "mount")
        self.path_edit = QLineEdit(initial_default_mount)
        self.path_edit.textChanged.connect(self._validate_mount_dir)
        self.mount_dir = initial_default_mount
        path_lo.addWidget(self.path_edit, 1)
        browse_btn = QPushButton(self.tr("Browse…"))
        browse_btn.setAutoDefault(False)
        browse_btn.clicked.connect(self._browse_mount_folder)
        path_lo.addWidget(browse_btn)
        self.dialog_lo.addLayout(path_lo)

        self.mount_dir_validation_label = QLabel()
        self.mount_dir_validation_label.setWordWrap(True)
        self.mount_dir_validation_label.setProperty("role", "muted")
        self.dialog_lo.addWidget(self.mount_dir_validation_label)

        btn_lo = QHBoxLayout()
        btn_lo.addStretch()
        cancel_btn = QPushButton(self.tr("Cancel"))
        cancel_btn.setAutoDefault(False)
        cancel_btn.clicked.connect(self.reject)
        btn_lo.addWidget(cancel_btn)
        self.next_btn = QPushButton(self.tr("Next"))
        self.next_btn.setDefault(True)
        self.next_btn.clicked.connect(self.accept)
        btn_lo.addWidget(self.next_btn)
        self.dialog_lo.addLayout(btn_lo)

        self._validate_mount_dir()

    def _browse_mount_folder(self) -> None:
        chosen_mount_dir = QFileDialog.getExistingDirectory(
            self, self.tr("Choose a mount folder"), self.path_edit.text().strip() or str(Path.home()))
        if chosen_mount_dir:
            self.path_edit.setText(chosen_mount_dir)

    def _validate_mount_dir(self) -> bool:
        """Show whether the entered folder can be used, and enable Next only if it can.
        The folder does not have to exist yet."""
        entered_text = self.path_edit.text().strip()
        mount_dir = Path(entered_text).expanduser()
        root_dir = Path(self.root).resolve()
        home_dir = Path.home().resolve()
        mount_dir_error = ""
        if not entered_text:
            mount_dir_error = self.tr("Enter a folder.")
        elif not mount_dir.is_absolute():
            mount_dir_error = self.tr("Enter a full path.")
        else:
            mount_dir = mount_dir.resolve()
            existing_parent_dir = mount_dir         # the folder, or the closest parent that exists
            while not existing_parent_dir.exists() and existing_parent_dir != existing_parent_dir.parent:
                existing_parent_dir = existing_parent_dir.parent
            if not existing_parent_dir.is_dir():
                mount_dir_error = self.tr("This is a file, or is inside a file.")
            elif mount_dir == home_dir or mount_dir in home_dir.parents:
                mount_dir_error = self.tr("Your home folder, or a folder that contains it, cannot be used.")
            elif mount_dir == root_dir or mount_dir in root_dir.parents:
                mount_dir_error = self.tr("The MSK root, or a folder that contains it, cannot be used.")
            elif any(mount_dir.is_relative_to(root_dir / name) for name in root_profile.data_dirs()):
                mount_dir_error = self.tr("A folder that ShellArc keeps its data in cannot be used.")
            elif not os.access(existing_parent_dir, os.W_OK):
                mount_dir_error = self.tr("You do not have permission to write to this folder.")

        self.mount_dir_validation_label.setText(mount_dir_error or self.tr("This folder can be used."))
        self.next_btn.setEnabled(not mount_dir_error)
        return not mount_dir_error

    def accept(self) -> None:
        """Validate the mount directory, store its resolved path, and accept the dialog."""
        if not self._validate_mount_dir():    
            return
        self.mount_dir = str(Path(self.path_edit.text().strip()).expanduser().resolve())
        super().accept()


class ExistingFilesPage(QDialog):
    """Page 3, only for a root that has files. After Accepted, `choice` is one of
    KEEP (use the files), EMPTIED (ShellArc data backed up or deleted) or OTHER (choose another root)."""

    KEEP, EMPTIED, OTHER = "keep", "emptied", "other"

    def __init__(self, root: str):
        super().__init__()
        self.root = root
        self.choice = self.KEEP
        self.setWindowTitle(self.tr("Initial Settings"))
        self.setMinimumWidth(600)

        self.dialog_lo = QVBoxLayout(self)
        warning_label = QLabel(self.tr("There are existing files in the designated MSK root:\n{0}").format(root))
        warning_label.setWordWrap(True)
        self.dialog_lo.addWidget(warning_label)
        existing_item_names = [str(name) for name in root_profile.existing_items(root)]
        names_label = QLabel(", ".join(existing_item_names[:8]) + (", ..." if len(existing_item_names) > 8 else ""))
        names_label.setWordWrap(True)
        names_label.setProperty("role", "muted")
        self.dialog_lo.addWidget(names_label)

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
        self.dialog_lo.addLayout(btn_lo)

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
        shellarc_folders = [str(name) for name in root_profile.clearable_dirs(self.root)]
        if not shellarc_folders:
            QMessageBox.warning(
                self, self.windowTitle(), self.tr("There is no ShellArc folder to delete in:\n{0}").format(self.root))
            return
        delete_confirmation = QMessageBox.question(
            self,
            self.tr("Confirmation"),
            self.tr("Delete these folders? Other files are kept. This cannot be undone.\n\n{0}\n\nin {1}")
                .format(", ".join(f"{name}/" for name in shellarc_folders), self.root),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if delete_confirmation != QMessageBox.StandardButton.Yes:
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
    """Page 4, for a root without data. Finish installs the profile at the URL, if one was given."""

    def __init__(self, root: str, mount_dir: str):
        super().__init__()
        self.root = root
        self.mount_dir = mount_dir
        self.setWindowTitle(self.tr("Client profile"))
        self.setMinimumWidth(600)

        self.dialog_lo = QVBoxLayout(self)
        self.dialog_lo.addWidget(QLabel(self.tr("Input a ShellArc Client profile URL :")))
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://")
        self.dialog_lo.addWidget(self.url_edit)
        trust_label = QLabel(
            self.tr("A profile can contain packages and tools that run on your computer. "
                    "Only use a URL that you trust.")
        )
        trust_label.setWordWrap(True)
        trust_label.setProperty("role", "muted")
        self.dialog_lo.addWidget(trust_label)
        self.dialog_lo.addWidget(QLabel(self.tr("Leave it empty to build your own profile")))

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
        self.dialog_lo.addLayout(btn_lo)

    def accept(self) -> None:
        """Install the specified profile or initialize defaults, then accept the dialog.

        If a profile URL is provided, downloads and installs it before writing
        the mount directory configuration; aborts acceptance if installation is
        cancelled or fails. When the URL is empty, initializes the default
        profile instead.
        """
        url = self.url_edit.text().strip()
        if url:
            is_profile_installed = self._install_profile(url)
            if not is_profile_installed:
                return
            root_profile.write_mount_dir(
                root=self.root,
                mount_dir=self.mount_dir
            )
        else:
            root_profile.use_default_init_profile(
                root=self.root,
                mount_dir=self.mount_dir
            )
        super().accept()

    def _install_profile(self, url: str) -> bool:
        profile_installer = root_profile.ProfileInstaller(url, self.root)
        download_progress_dialog = QProgressDialog(self.tr("Downloading the profile ..."), self.tr("Cancel"), 0, 100, self)
        download_progress_dialog.setWindowTitle(self.windowTitle())
        download_progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        download_progress_dialog.setAutoClose(False)
        download_progress_dialog.setAutoReset(False)
        download_progress_dialog.setMinimumDuration(0)

        # the download runs in the server: show its progress until it ends
        profile_installer.start()
        download_cancelled = False
        while not profile_installer.done and not download_cancelled:
            download_progress_dialog.setValue(profile_installer.percent)
            QApplication.processEvents()
            time.sleep(0.05)
            # cancel() is False when the files are already being moved: then wait
            download_cancelled = download_progress_dialog.wasCanceled() and profile_installer.cancel()
        download_progress_dialog.close()
        download_progress_dialog.deleteLater()

        if download_cancelled:
            return False
        if profile_installer.error is not None:
            QMessageBox.warning(
                self, self.windowTitle(), self.tr("The profile could not be installed.\n{0}").format(profile_installer.error))
            return False
        return True
