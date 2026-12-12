"""Web tab: opens an HTML page (index.html) in a window of the OS web engine.

The window is made by web_window.py with pywebview, in its own process: both pywebview and
Qt want the main thread for their event loops. This tab starts, watches and stops that process.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
)

from shellarc_client.style.widgets import EmptyState, muted_label

DEFAULT_HTML = Path(__file__).resolve().parents[4] / "resources" / "web" / "index.html"


class WebOpsUi(QWidget):
    def __init__(self, 
                 html_path: Optional[Path | str] = None, 
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.html_path = Path(html_path) if html_path is not None else DEFAULT_HTML
        self.process: Optional[subprocess.Popen] = None

        lo = QVBoxLayout(self)
        if importlib.util.find_spec("webview") is None:
            lo.addWidget(EmptyState("pywebview is not installed", "Install it with: uv pip install pywebview"))
            return

        title = QLabel("Web window")
        title.setProperty("role", "title")
        self.path_label = muted_label("")
        self.path_label.setWordWrap(True)
        self.status_label = muted_label("")

        self.open_btn = QPushButton("Open window")
        self.open_btn.setProperty("variant", "primary")
        self.open_btn.clicked.connect(self.open_window)
        self.close_btn = QPushButton("Close window")
        self.close_btn.clicked.connect(self.close_window)
        choose_btn = QPushButton("Choose file…")
        choose_btn.clicked.connect(self.choose_file)

        buttons = QHBoxLayout()
        buttons.addWidget(self.open_btn)
        buttons.addWidget(self.close_btn)
        buttons.addWidget(choose_btn)
        buttons.addStretch()

        lo.addStretch()
        lo.addWidget(title)
        lo.addWidget(self.path_label)
        lo.addLayout(buttons)
        lo.addWidget(self.status_label)
        lo.addStretch()

        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self._poll)
        QApplication.instance().aboutToQuit.connect(self.close_window)
        self.set_file(self.html_path)

    def set_file(self, html_path: Path | str) -> None:
        self.html_path = Path(html_path)
        self.path_label.setText(str(self.html_path))
        self._refresh()

    def choose_file(self) -> None:
        start = str(self.html_path.parent) if self.html_path.parent.is_dir() else ""
        filename, _ = QFileDialog.getOpenFileName(
            self, "Open an HTML file", start, "HTML (*.html *.htm);;Any file (*)"
        )
        if filename:
            self.set_file(filename)
            self.open_window()

    def is_open(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def open_window(self) -> None:
        if not self.html_path.is_file():
            self.status_label.setText(f"File not found: {self.html_path}")
            return
        self.close_window()
        self.process = subprocess.Popen(
            [sys.executable, "-m", "shellarc_client.ui.web_ops.web_window", str(self.html_path)],
            stderr=subprocess.PIPE, text=True,
        )
        self.timer.start()
        self._refresh()

    def close_window(self) -> None:
        if self.is_open():
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = None
        self.timer.stop()
        self._refresh()

    def _poll(self) -> None:
        if self.process is not None and self.process.poll() is not None:
            _, errors = self.process.communicate()
            code = self.process.returncode
            self.process = None
            self.timer.stop()
            self._refresh()
            if code != 0:
                last_line = (errors or "").strip().splitlines()[-1:] or [f"exit code {code}"]
                self.status_label.setText(f"The web window stopped: {last_line[0]}")

    def _refresh(self) -> None:
        opened = self.is_open()
        self.open_btn.setEnabled(not opened)
        self.close_btn.setEnabled(opened)
        self.status_label.setText("The window is open." if opened else "")
