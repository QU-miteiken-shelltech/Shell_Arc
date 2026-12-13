"""Startup check of the MSK data root: the environment variable MSK_ROOT, or a window that asks.

Call right after the QApplication is made, before anything reads the store
(the UI modules read client_config.json as soon as they are imported):

    if not ensure_msk_root():
        return          # the user cancelled: do not start
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QMessageBox, 
    QPushButton, QStackedWidget, QVBoxLayout,
    QWidget
)

from shellarc_engine.config import msk_root
from shellarc_client.ui.init_ops.init_pages import MskRootPage, RemoteImagePage, SysAppScanPage
from shellarc_client.ui.init_ops.init_page_base import InitSettingPage
from shellarc_msk.mskut.path_solver import ROOT_ENV_VAR, MSKUT_PathSolver


def ensure_msk_root(
        parent: Optional[QWidget] = None,
        force_set: bool=False
    ) -> bool:
    """Use MSK_ROOT when it names an existing folder; otherwise ask with InitSettingDialog.
    A root already set in this process (e.g. by --root or a test) is kept as is.
    Returns False when the user cancelled."""
    if not force_set:
        if MSKUT_PathSolver.root is not None:
            return True
        usable = msk_root.usable_msk_root()
        if usable is not None:
            msk_root.apply_msk_root(usable)
            return True

    init_dialog = InitSettingDialog(
        initial=msk_root.env_msk_root() or str(msk_root.default_msk_root()),
        reason_unset=msk_root.env_msk_root() is None, 
        parent=parent
    )
    if init_dialog.exec() != QDialog.DialogCode.Accepted:
        return False
    root_page = init_dialog.root_page
    msk_root.apply_msk_root(root_page.path())
    if root_page.save_box.isChecked():
        try:
            saved_to = msk_root.persist_msk_root(root_page.path())
        except Exception as e:     
            QMessageBox.warning(
                parent, 
                QCoreApplication.translate("InitSettingDialog", "MSK Data Folder"),
                QCoreApplication.translate(
                    "InitSettingDialog", "Could not save {0} (the folder is still used this time).\n{1}"
                ).format(ROOT_ENV_VAR, e)
            )
        else:
            print(f"[msk_root] {ROOT_ENV_VAR} saved to {saved_to}")
    return True


class InitSettingDialog(QDialog):
    """The initial settings, one page at a time. "Next" moves to the following page;
    on the last page the button reads "Finish" and every page is committed."""

    def __init__(self, initial: str = "", reason_unset: bool = True,
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Initial Settings"))
        self.setMinimumWidth(600)

        self.stack = QStackedWidget()

        cancel_button = QPushButton(self.tr("Cancel"))
        cancel_button.setAutoDefault(False)
        cancel_button.clicked.connect(self.reject)
        self.back_button = QPushButton(self.tr("Back"))
        self.back_button.setAutoDefault(False)
        self.back_button.clicked.connect(self._go_back)
        self.next_button = QPushButton()
        self.next_button.setDefault(True)
        self.next_button.clicked.connect(self._go_next)
        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(cancel_button)
        button_row.addWidget(self.back_button)
        button_row.addWidget(self.next_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.stack)
        layout.addLayout(button_row)

        self.stack.currentChanged.connect(self._update_buttons)
        self.root_page = MskRootPage(initial=initial, reason_unset=reason_unset)
        self.add_page(self.root_page)
        self.add_page(RemoteImagePage())
        self.add_page(SysAppScanPage())

    def add_page(self, page: InitSettingPage) -> None:
        page.complete_changed.connect(self._update_buttons)
        self.stack.addWidget(page)
        self._update_buttons()

    def accept(self) -> None:
        for i in range(self.stack.count()):
            if not self.stack.widget(i).commit():
                self.stack.setCurrentIndex(i)
                return
        super().accept()

    def _is_last_page(self) -> bool:
        return self.stack.currentIndex() == self.stack.count() - 1

    def _go_next(self) -> None:
        if not self.stack.currentWidget().is_complete():
            return
        if self._is_last_page():
            self.accept()
        else:
            self.stack.setCurrentIndex(self.stack.currentIndex() + 1)

    def _go_back(self) -> None:
        self.stack.setCurrentIndex(self.stack.currentIndex() - 1)

    def _update_buttons(self) -> None:
        page = self.stack.currentWidget()
        if page is None:
            return
        self.back_button.setEnabled(self.stack.currentIndex() > 0)
        self.next_button.setText(self.tr("Finish") if self._is_last_page() else self.tr("Next"))
        self.next_button.setEnabled(page.is_complete())
