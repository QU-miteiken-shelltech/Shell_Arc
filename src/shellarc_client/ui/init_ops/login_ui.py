"""Login to the cloud (Cloudflare Access).

The login itself is in shellarc_engine.transfer.access_auth: the browser is opened
there, and this dialog waits for it without blocking the UI."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QVBoxLayout
)

from shellarc_engine.config.read_config import ReadClientConfig
from shellarc_engine.transfer import access_auth


class LoginDialog(QDialog):
    """Shows who is logged in, and logs in through the browser.

    While client_config.json has no "user_name", it can be entered here.

    exec() returns Accepted when a user is logged in as the dialog closes, and
    Rejected when the user put the login off."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Login"))
        self.setMinimumWidth(450)
        self.process = None
        user = access_auth.current_user()
        self.user = str(user) if user else None

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._poll_login)

        dialog_lo = QVBoxLayout(self)
        user_name = ReadClientConfig.get_config_item("user_name")
        user_name = user_name.strip() if isinstance(user_name, str) else ""
        self.status_label = QLabel(
            self.tr("Logged in as {0}").format(user_name or self.user) if self.user
            else self.tr("Log in to sync with the cloud.")
        )
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.status_label.setWordWrap(True)
        dialog_lo.addWidget(self.status_label)

        detail_label = QLabel(self.tr("The login page opens in your web browser."))
        detail_label.setWordWrap(True)
        detail_label.setProperty("role", "muted")
        dialog_lo.addWidget(detail_label)

        self.name_edit = None
        if not user_name:
            self.name_edit = QLineEdit()
            self.name_edit.setPlaceholderText(self.tr("User name"))
            dialog_lo.addWidget(self.name_edit)

        btn_lo = QHBoxLayout()
        self.logout_btn = QPushButton(self.tr("Log out"))
        self.logout_btn.setAutoDefault(False)
        self.logout_btn.clicked.connect(self._logout)
        btn_lo.addWidget(self.logout_btn)
        self.logout_btn.setVisible(self.user is not None)
        btn_lo.addStretch()
        self.close_btn = QPushButton(self.tr("Close") if self.user else self.tr("Later"))
        self.close_btn.setAutoDefault(False)
        self.close_btn.clicked.connect(self.reject)
        btn_lo.addWidget(self.close_btn)
        self.login_btn = QPushButton(self.tr("Log in again") if self.user else self.tr("Log in"))
        self.login_btn.setDefault(True)
        self.login_btn.clicked.connect(self._start_login)
        btn_lo.addWidget(self.login_btn)
        dialog_lo.addLayout(btn_lo)

        # already logged in and only the name is missing: Enter saves it, not logs in again
        if self.user and self.name_edit is not None:
            self.close_btn.setText(self.tr("Save"))
            self.login_btn.setDefault(False)
            self.login_btn.setAutoDefault(False)
            self.close_btn.setDefault(True)

    def _save_user_name(self) -> None:
        if self.name_edit is None:
            return
        user_name = self.name_edit.text().strip()
        if user_name:
            ReadClientConfig.write_config_item(user_name, "user_name")

    def _start_login(self) -> None:
        self._save_user_name()
        try:
            self.process = access_auth.start_login()
        except Exception as e:     # raised in the server: the message without the remote traceback
            self.status_label.setText(str(e).split("\n\n========= Remote Traceback")[0])
            return
        self.login_btn.setEnabled(False)
        self.logout_btn.setEnabled(False)
        self.status_label.setText(self.tr("Waiting for the browser..."))
        self.timer.start()

    def _poll_login(self) -> None:
        exit_code = self.process.poll()
        if exit_code is None:
            return
        self.timer.stop()
        self.process = None
        user = access_auth.current_user()
        if exit_code == 0 and user:
            self.user = str(user)
            self.accept()
            return
        self.login_btn.setEnabled(True)
        self.logout_btn.setEnabled(True)
        self.status_label.setText(self.tr("Login failed"))

    def _logout(self) -> None:
        try:
            access_auth.logout()
        except Exception as e:     # raised in the server: the message without the remote traceback
            self.status_label.setText(str(e).split("\n\n========= Remote Traceback")[0])
            return
        self.user = None
        self.status_label.setText(self.tr("Logged out."))
        self.login_btn.setText(self.tr("Log in"))
        self.logout_btn.hide()

    def done(self, result: int) -> None:
        """Close the dialog, stopping a login that is still waiting.

        Args:
            result: Dialog result code. Closing while already logged in counts
                as Accepted.
        """
        self._save_user_name()
        self.timer.stop()
        if self.process is not None:
            self.process.terminate()
            self.process = None
        super().done(QDialog.DialogCode.Accepted if self.user else result)
