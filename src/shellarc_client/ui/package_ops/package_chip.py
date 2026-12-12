import configparser
import platform 
import shlex
import importlib.util
import json
import inspect
import subprocess
import sys
import tempfile
from typing import Literal
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QSizePolicy, QPushButton,
    QDialog, QLineEdit, QCheckBox,
    QComboBox, QFileDialog, QMessageBox,
    QApplication
)
from PySide6.QtGui import (
    QPixmap, QRegularExpressionValidator
)
from PySide6.QtCore import Qt, QRegularExpression, QTimer

class PackageTypeTag(QLabel):
  def __init__(self,
               text: str,
               bg_color: str = "#e0f2fe",
               parent=None):
    super().__init__(text, parent)
    self.setFixedHeight(22)
    self.setAlignment(Qt.AlignmentFlag.AlignCenter)
    self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    self.setStyleSheet(f"""
        QLabel {{
            background-color: {bg_color};
            color: white;
            border-radius: 11px;
            padding: 0px 10px;
            font-size: 11px;
            font-weight: bold;
        }}
    """)

class CliGuiToolDialog(QDialog):

    def __init__(
        self,
        exposed_params: dict[
            str, dict[Literal["type", "constrain", "default", "help"], str]
        ],
        root_command: str,
        cwd: Path | None=None,
        parent=None,
    ):
        super().__init__(parent)
        self.root_command = root_command
        self.cwd = cwd      # the package folder, so that the command can name its own files
        self.param_widgets: dict[str, tuple[str, QWidget]] = {}

        self.setWindowTitle(f"CLI Tool: {root_command}")
        self.dialog_lo = QVBoxLayout()
        self.setLayout(self.dialog_lo)

        self.build_cli_gui(exposed_params=exposed_params)

        self.dialog_lo.addSpacing(10)
        execute_btn = QPushButton("Execute")
        execute_btn.clicked.connect(self.run_cmd)
        self.dialog_lo.addWidget(execute_btn)

    def build_cli_gui(self, exposed_params):
        for param_name, param_ui in exposed_params.items():
            param_lo = QHBoxLayout()
            param_lo.addWidget(QLabel(param_name))
            param_lo.addStretch()

            p_type = param_ui.get("type")

            if p_type == "input":
                default_text = param_ui.get("default", "")
                val_input = QLineEdit(default_text)
                if "constrain" in param_ui:
                    regex = QRegularExpression(param_ui["constrain"])
                    validator = QRegularExpressionValidator(regex, val_input)
                    val_input.setValidator(validator)
                if "help" in param_ui:
                    val_input.setToolTip(param_ui["help"])
                param_lo.addWidget(val_input)
                self.param_widgets[param_name] = ("input", val_input)

            elif p_type == "checkbox":
                val_checkbox = QCheckBox()
                if "help" in param_ui:
                    val_checkbox.setToolTip(param_ui["help"])
                default_status = param_ui.get("default", "false").lower() == "true"
                val_checkbox.setChecked(default_status)
                param_lo.addWidget(val_checkbox)
                self.param_widgets[param_name] = ("checkbox", val_checkbox)

            elif p_type == "dropdown":
                val_combo = QComboBox()
                selections = [
                    x.strip()
                    for x in param_ui.get("constrain", "").split("/")
                    if x.strip()
                ]
                val_combo.addItems(selections)
                if "default" in param_ui:
                    val_combo.setCurrentText(param_ui["default"])
                if "help" in param_ui:
                    val_combo.setToolTip(param_ui["help"])
                param_lo.addWidget(val_combo)
                self.param_widgets[param_name] = ("dropdown", val_combo)

            elif p_type == "file":
                default_text = param_ui.get("default", "")
                val_input = QLineEdit(default_text)
                if "help" in param_ui:
                    val_input.setToolTip(param_ui["help"])
                param_lo.addWidget(val_input)

                browse_btn = QPushButton("Browse")
                browse_btn.clicked.connect(
                    lambda checked=False, target=val_input: self._browse_file(target)
                )
                param_lo.addWidget(browse_btn)
                self.param_widgets[param_name] = ("file", val_input)

            else:
                continue

            self.dialog_lo.addLayout(param_lo)

    def _browse_file(self, target_line_edit: QLineEdit):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Select a file", "", "Any file (*)"
        )
        if filename:
            target_line_edit.setText(filename)

    def build_command_args(self) -> list[str]:
        cmd_args = shlex.split(self.root_command)

        for param_name, (p_type, widget) in self.param_widgets.items():
            flag = param_name if param_name.startswith("-") else f"--{param_name}"
            if p_type in ("input", "file"):
                val = widget.text().strip()
                if val: 
                    cmd_args.extend([flag, val])
            elif p_type == "dropdown":
                val = widget.currentText().strip()
                if val:
                    cmd_args.extend([flag, val])
            elif p_type == "checkbox":
                if widget.isChecked():
                    cmd_args.append(flag)

        return cmd_args

    def run_cmd(self):
        cmd_args = self.build_command_args()
        cmd_str = shlex.join(cmd_args)
        print(f"Executing: {cmd_str}")

        try:
            result = subprocess.run(
                cmd_args,
                capture_output=True,
                text=True,
                check=False, 
                cwd=None if self.cwd is None else str(self.cwd),
            )
            if result.returncode == 0:
                output = result.stdout or "(No output)"
                QMessageBox.information(
                    self, "Execution Succeeded", f"Command:\n{cmd_str}\n\nOutput:\n{output}"
                )
            else:
                err = result.stderr or result.stdout or "Unknown error"
                QMessageBox.warning(
                    self,
                    f"Execution Failed (Code {result.returncode})",
                    f"Command:\n{cmd_str}\n\nError:\n{err}",
                )

        except FileNotFoundError:
            QMessageBox.critical(
                self, "Error", f"Command not found: '{cmd_args[0]}'"
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Unexpected error:\n{e}")
      
          

class PackageChip(QWidget):
    def __init__(self, 
                 package_config: Path,
                 parent=None):
        super().__init__(parent=parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("PackageChip")
        self.setMaximumHeight(210)
        self.chip_lo = QHBoxLayout()

        self.cfg = configparser.ConfigParser()
        self.cfg.read(package_config, encoding="utf-8")

        self.pkg_root = package_config.resolve().parent
        pkg_type = self.cfg.get("config", "type", fallback="unspecified")
        pkg_name = self.cfg.get("config", "name", fallback="unspecified")
        self.pkg_name = pkg_name
        pkg_description = self.cfg.get("config", "description", fallback="unspecified")
        pkg_icon = self.cfg.get("config", "icon", fallback="unspecified")

        if "common" in self.cfg["entry"]:
            self.pkg_entry = self.cfg["entry"]["common"]
        else:
            system = platform.system()
            try:
                if system == "Windows":
                    self.pkg_entry = self.cfg["entry"]["windows"]
                elif system == "Darwin":
                    self.pkg_entry = self.cfg["entry"]["macos"]
                elif system == "Linux":
                    self.pkg_entry = self.cfg["entry"]["linux"]
                else:
                    raise NotImplementedError(f"Unsupported OS: {system}")
            except:
                raise NotImplementedError(f"Unsupported OS: {system}")

        if pkg_type == "cli":
           type_color = "#4169e0"
        elif pkg_type == "cli_wgui":
           type_color = "#67DD46"
        elif pkg_type == "qt_standalone":
           type_color = "#BF46DD"
           self.opened_windows = []
        elif pkg_type == "sa_override":
           type_color = "#DD8A46"
        elif pkg_type == "webbased":
           type_color = "#853131"
           self.web_process = None
        else:
           raise ValueError("Invalid tool type")

        pkg_icon_label = QLabel()
        pkg_icon_label.setFixedSize(100, 100)
        icon_pixmap = QPixmap(str(self.pkg_root / pkg_icon))
        scaled_icon_pixmap = icon_pixmap.scaled(
            100, 100,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        pkg_icon_label.setPixmap(scaled_icon_pixmap)
        self.chip_lo.addWidget(pkg_icon_label)

        pkg_info_lo = QVBoxLayout()
        pkg_name_lo = QHBoxLayout()
        pkg_name_lo.addWidget(
           PackageTypeTag(text=pkg_type, bg_color=type_color)
        )
        name_label = QLabel(pkg_name)
        name_label.setProperty("role", "heading")
        pkg_name_lo.addWidget(name_label)
        pkg_info_lo.addLayout(pkg_name_lo)
        description_label = QLabel(pkg_description)
        description_label.setProperty("role", "muted")
        pkg_info_lo.addWidget(description_label)
        self.chip_lo.addLayout(pkg_info_lo)

        self.chip_lo.addStretch()
        run_pkg_btn = QPushButton("Run")
        run_pkg_btn.clicked.connect(getattr(self, f"run_{pkg_type}"))
        self.chip_lo.addWidget(run_pkg_btn)

        self.setLayout(self.chip_lo)

    def run_cli(self):
        entry_cmd_file = self.pkg_root / self.pkg_entry
        if not entry_cmd_file.exists():
           raise ValueError(f"Entry script {str(entry_cmd_file)} not found")

        with open(entry_cmd_file, "r", encoding="utf-8") as f:
            lines = [
                line.strip()
                for line in f
                if line.strip() and not line.strip().startswith("#")
            ]
        if not lines:
            return
        joined_cmd = " && ".join(lines)

        system = platform.system()
        if system == "Windows":
            subprocess.Popen(f'start "" cmd /k "{joined_cmd}"', shell=True)
        elif system == "Darwin":
            escaped_cmd = joined_cmd.replace('"', '\\"')
            script = f'tell application "Terminal" to do script "{escaped_cmd}"'
            subprocess.Popen(["osascript", "-e", script])
        elif system == "Linux":
            subprocess.Popen(
                ["gnome-terminal", "--", "bash", "-c", f"{joined_cmd}; exec bash"]
            )
        else:
            raise NotImplementedError(f"Unsupported OS: {system}")

    def run_cli_wgui(self):
       gui_config_file = self.pkg_root / self.pkg_entry
       if not gui_config_file.exists():
           return
       with open(gui_config_file, "r", encoding="utf-8") as f:
           gui_config = json.load(f)
       cli_gui_tool = CliGuiToolDialog(
           exposed_params=gui_config.get("gui", {}),
           root_command=gui_config.get("cmd", ""),
           cwd=self.pkg_root,
           parent=self
       )
       cli_gui_tool.exec()

    def run_qt_standalone(self):
        entry_file_path = self.pkg_root / self.pkg_entry
        if not entry_file_path.exists():
            raise ValueError(f"Non existing entry file {entry_file_path}")

        module_name = f"shellarc_package_{abs(hash(entry_file_path))}"
        spec = importlib.util.spec_from_file_location(module_name, str(entry_file_path))
        if spec is None or spec.loader is None:
            raise ImportError(f"Module loading failed ({entry_file_path})")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        if not hasattr(module, "ShellArcPackageEntryWin"):
            raise AttributeError(
                f"ShellArcPackageEntryWin(QMainWindow) not found in {entry_file_path.name}"
            )
        EntryWindow = getattr(module, "ShellArcPackageEntryWin")
        if not inspect.isclass(EntryWindow):
            raise TypeError("ShellArcPackageEntryWin is not defined as a class")
        from PySide6.QtWidgets import QMainWindow
        if not issubclass(EntryWindow, QMainWindow):
            raise TypeError("ShellArcPackageEntryWin is not inheriting QMainWindow")

        entry_window = EntryWindow(parent=None)
        entry_window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        entry_window.destroyed.connect(
            lambda: self.opened_windows.remove(entry_window)
            if entry_window in self.opened_windows
            else None
        )
        self.opened_windows.append(entry_window)
        entry_window.show()

    def run_sa_override(self):
       ...

    def run_webbased(self):
        """Show the entry HTML in a window of the OS web engine (pywebview).

        The window runs in its own process (ui/web_ops/web_window.py): pywebview and Qt
        both want the main thread for their event loops."""
        entry_file_path = self.pkg_root / self.pkg_entry
        if not entry_file_path.is_file():
            QMessageBox.warning(self, self.pkg_name, f"Entry file not found:\n{entry_file_path}")
            return
        if importlib.util.find_spec("webview") is None:
            QMessageBox.warning(self, self.pkg_name, "pywebview is not installed.")
            return
        if self.web_process is not None and self.web_process.poll() is None:
            QMessageBox.information(self, self.pkg_name, "This package is already open.")
            return

        # a file, not a pipe: nobody reads while the window is open, and a full pipe would block it
        self.web_errors = tempfile.TemporaryFile(mode="w+", encoding="utf-8")
        self.web_process = subprocess.Popen(
            [sys.executable, "-m", "shellarc_client.ui.web_ops.web_window",
             str(entry_file_path), "--title", self.pkg_name],
            stderr=self.web_errors,
        )

        if not hasattr(self, "web_timer"):
            self.web_timer = QTimer(self)
            self.web_timer.setInterval(500)
            self.web_timer.timeout.connect(self._watch_web_window)
            QApplication.instance().aboutToQuit.connect(self.close_web_window)
        self.web_timer.start()

    def _watch_web_window(self):
        if self.web_process is None or self.web_process.poll() is None:
            return
        self.web_timer.stop()
        code = self.web_process.returncode
        self.web_errors.seek(0)
        errors = self.web_errors.read().strip().splitlines()
        self.web_errors.close()
        self.web_process = None
        if code != 0:
            QMessageBox.warning(
                self, self.pkg_name,
                f"The web window stopped: {errors[-1] if errors else f'exit code {code}'}"
            )

    def close_web_window(self):
        if self.web_process is None or self.web_process.poll() is not None:
            return
        self.web_process.terminate()
        try:
            self.web_process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.web_process.kill()
