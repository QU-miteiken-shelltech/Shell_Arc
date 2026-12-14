"""AI Chat package: a chat with the AI command line tools found on this computer.

A package is copied into the data folder, so this file imports nothing from ShellArc
and its texts are not part of the client translations."""
import html
import shutil

from PySide6.QtCore import QProcess
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel,
    QLineEdit, QMainWindow, QPushButton,
    QTextEdit, QVBoxLayout, QWidget
)


class AiOpsWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent=parent)

        self.cli_process = QProcess(self)
        self.cli_process.readyReadStandardOutput.connect(self._append_cli_output)
        self.cli_process.readyReadStandardError.connect(self._append_cli_error_output)
        self.cli_process.finished.connect(self._finish_cli_response)
        self.cli_process.errorOccurred.connect(self._report_cli_start_failure)

        self.lo = QVBoxLayout(self)

        # backend selection
        backend_lo = QHBoxLayout()
        backend_lo.addWidget(QLabel("接続先:"))
        self.backend_combo = QComboBox()
        for cli_name, command_name in (
                ("Claude Code (CLI)", "claude"),
                ("Gemini CLI (CLI)", "gemini"),
                ("Codex CLI (CLI)", "codex")):
            cli_path = shutil.which(command_name)
            if not cli_path:
                continue
            self.backend_combo.addItem(cli_name, userData=("cli", cli_name, cli_path))
        self.backend_combo.addItem("Anthropic API (Direct)", userData=("api", "anthropic", None))
        self.backend_combo.addItem("Gemini API (Direct)", userData=("api", "gemini", None))
        self.backend_combo.addItem("OpenAI API (Direct)", userData=("api", "openai", None))
        self.backend_combo.currentIndexChanged.connect(self._toggle_api_key_bar)
        backend_lo.addWidget(self.backend_combo, 1)
        self.lo.addLayout(backend_lo)

        # API key, shown for the direct APIs and for a CLI that was not found
        self.api_key_bar = QWidget()
        api_key_lo = QHBoxLayout(self.api_key_bar)
        api_key_lo.setContentsMargins(0, 0, 0, 0)
        api_key_lo.addWidget(QLabel("API Key:"))
        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText("APIキーを入力してください...")
        api_key_lo.addWidget(self.api_key_input)
        self.lo.addWidget(self.api_key_bar)

        # chat history
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.lo.addWidget(self.chat_display)

        # message input
        prompt_lo = QHBoxLayout()
        self.prompt_input = QLineEdit()
        self.prompt_input.setPlaceholderText("メッセージを入力...")
        self.prompt_input.returnPressed.connect(self._send_message)
        prompt_lo.addWidget(self.prompt_input)
        self.send_btn = QPushButton("送信")
        self.send_btn.setAutoDefault(False)
        self.send_btn.clicked.connect(self._send_message)
        prompt_lo.addWidget(self.send_btn)
        self.lo.addLayout(prompt_lo)

        # start with the first CLI that was found
        for i in range(self.backend_combo.count()):
            mode, _, cli_path = self.backend_combo.itemData(i)
            if mode == "cli" and cli_path:
                self.backend_combo.setCurrentIndex(i)
                break
        self._toggle_api_key_bar()

    def _toggle_api_key_bar(self):
        mode, _, cli_path = self.backend_combo.currentData()
        self.api_key_bar.setVisible(mode == "api" or cli_path is None)

    def _send_message(self):
        prompt = self.prompt_input.text().strip()
        if not prompt or not self.send_btn.isEnabled():     # disabled while a reply is coming
            return

        self.prompt_input.clear()
        self.chat_display.append(f"<b>You:</b> {html.escape(prompt)}")
        self.send_btn.setEnabled(False)

        mode, backend_name, cli_path = self.backend_combo.currentData()
        if mode == "cli" and cli_path:
            self._run_cli(backend_name, cli_path, prompt)
            return
        api_key = self.api_key_input.text().strip()
        if not api_key:
            self.chat_display.append("<i>[エラー] APIキーを入力してください。</i><br>")
            self.send_btn.setEnabled(True)
            return
        # TODO: call the anthropic / google-genai / openai SDK in a QThread
        self.chat_display.append(
            f"<i>[{backend_name} へAPIキー経由で送信する処理は未実装です]</i><br>")
        self.send_btn.setEnabled(True)

    def _run_cli(self, cli_name: str, cli_path: str, prompt: str):
        self.chat_display.append(f"<b>{cli_name}:</b> ")
        # the non-interactive (print / quiet) option of each CLI
        if "Codex" in cli_name:
            cli_args = ["-q", prompt]
        else:
            cli_args = ["-p", prompt]
        self.cli_process.start(cli_path, cli_args)
        self.cli_process.closeWriteChannel()    # no stdin: otherwise the CLI waits for it

    def _append_cli_output(self):
        output = self.cli_process.readAllStandardOutput().data().decode("utf-8", errors="replace")
        self.chat_display.moveCursor(QTextCursor.MoveOperation.End)
        self.chat_display.insertPlainText(output)

    def _append_cli_error_output(self):
        error_output = self.cli_process.readAllStandardError().data().decode("utf-8", errors="replace")
        if error_output.strip():
            self.chat_display.moveCursor(QTextCursor.MoveOperation.End)
            self.chat_display.insertPlainText(f"\n[stderr] {error_output}")

    def _finish_cli_response(self):
        self.chat_display.append("\n")
        self.send_btn.setEnabled(True)

    def _report_cli_start_failure(self, process_error: QProcess.ProcessError):
        if process_error != QProcess.ProcessError.FailedToStart:     # otherwise `finished` follows
            return
        self.chat_display.append(
            f"<i>[エラー] コマンドを起動できませんでした: {html.escape(self.cli_process.errorString())}</i><br>")
        self.send_btn.setEnabled(True)


class ShellArcPackageEntryWin(QMainWindow):
    """The window ShellArc opens."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AI Chat")
        self.resize(700, 500)
        self.ai_ops_widget = AiOpsWidget()
        self.setCentralWidget(self.ai_ops_widget)

    def closeEvent(self, event):
        # end a running CLI while the widgets it writes to still exist
        cli_process = self.ai_ops_widget.cli_process
        if cli_process.state() != QProcess.ProcessState.NotRunning:
            cli_process.kill()
            cli_process.waitForFinished(3000)
        super().closeEvent(event)
