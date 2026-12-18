import configparser
import platform 
import shlex
import importlib.util
import json
import inspect
import subprocess
import sys
import shutil
import tempfile
from typing import Callable, Literal
from pathlib import Path
from functools import partial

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

        self.setWindowTitle(self.tr("CLI Tool: {0}").format(root_command))
        self.dialog_lo = QVBoxLayout()
        self.setLayout(self.dialog_lo)

        self._build_cli_gui(exposed_params=exposed_params)

        self.dialog_lo.addSpacing(10)
        execute_btn = QPushButton(self.tr("Execute"))
        execute_btn.setAutoDefault(False)
        execute_btn.clicked.connect(self.accept)
        self.dialog_lo.addWidget(execute_btn)

    def _build_cli_gui(self, exposed_params):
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

                browse_btn = QPushButton(self.tr("Browse"))
                browse_btn.setAutoDefault(False)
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
            self, self.tr("Select a file"), "", self.tr("Any file (*)")
        )
        if filename:
            target_line_edit.setText(filename)

    def _build_command_args(self) -> list[str]:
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

    def composed_cmd(self):
        """Build and return the CLI command arguments from the dialog inputs.

        Returns:
            List of command-line tokens starting with the root command
            followed by flags and values entered in the dialog.
        """
        cmd_args = self._build_command_args()
        return cmd_args
          

def podman_is_running() -> bool:
    """Check whether the Podman CLI is installed and its daemon/machine is running.

    Returns:
        True if ``podman`` is on PATH and ``podman ps -q`` succeeds within the
        timeout; False otherwise.
    """
    if shutil.which("podman") is None:
        return False
    try:    # "ps" fails when the Podman machine is not running
        result = subprocess.run(["podman", "ps", "-q"], capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0

class PackageChip(QWidget):
    def __init__(self, 
                 package_config: Path,
                 parent=None):
        super().__init__(parent=parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("PackageChip")
        self.setMaximumHeight(210)
        self.chip_lo = QHBoxLayout()

        self.cfg = configparser.ConfigParser(inline_comment_prefixes=(";",))
        self.cfg.read(package_config, encoding="utf-8")

        self.pkg_root = package_config.resolve().parent
        pkg_type = self.cfg.get("config", "type", fallback="unspecified")
        self.pkg_name = self.cfg.get("config", "name", fallback="unspecified")
        self.pkg_mount = self.cfg.get("config", "mount", fallback="")
        self.pkg_dockerimg = self.cfg.get("config", "docker", fallback="ubuntu:latest")
        self.pkg_usevir = False if self.cfg.get("config", "virtualize", fallback="true") == "false" else True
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
        name_label = QLabel(self.pkg_name)
        name_label.setProperty("role", "heading")
        pkg_name_lo.addWidget(name_label)
        pkg_info_lo.addLayout(pkg_name_lo)
        description_label = QLabel(pkg_description)
        description_label.setProperty("role", "muted")
        pkg_info_lo.addWidget(description_label)
        self.chip_lo.addLayout(pkg_info_lo)

        self.chip_lo.addStretch()
        run_pkg_btn = QPushButton(self.tr("Run"))
        run_pkg_btn.setAutoDefault(False)
        run_pkg_btn.clicked.connect(getattr(self, f"_run_{pkg_type}"))
        self.chip_lo.addWidget(run_pkg_btn)

        self.setLayout(self.chip_lo)

    def _run_cli(self):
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

        if self.pkg_usevir:
            self._run_cli_on_docker(joined_cmd=joined_cmd)
        else:
            self._run_cli_on_sys(joined_cmd=joined_cmd)

    def _run_cli_wgui(self):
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
        dialog_result = cli_gui_tool.exec()
        if dialog_result != QDialog.DialogCode.Accepted:
            return
        joined_cmd = cli_gui_tool.composed_cmd()

        if self.pkg_usevir:
            self._run_cli_on_docker(joined_cmd=joined_cmd)
        else:
            self._run_cli_on_sys(joined_cmd=joined_cmd)

    def _run_cli_on_sys(self, joined_cmd: str | list[str]):
        if not isinstance(joined_cmd, str):     # cli passes a string, cli_wgui a list
            join_func = subprocess.list2cmdline if platform.system() == "Windows" else shlex.join
            joined_cmd = join_func(joined_cmd)

        confirmation = QMessageBox.question(
            self,
            self.tr("Confirmation"),
            self.tr("This allows the package to execute random commands on your system.\n"
                    "Proceed only if you completely trust the author and the source of the package."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if confirmation == QMessageBox.StandardButton.No:
            return
        
        system = platform.system()
        if system != "Windows":     # a new terminal does not start in the package folder
            joined_cmd = f"cd {shlex.quote(str(self.pkg_root))} && {joined_cmd}"
        if system == "Windows":
            subprocess.Popen(f'start "" cmd /k "{joined_cmd}"', shell=True, cwd=self.pkg_root)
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

    def _run_cli_on_docker(self, joined_cmd: list[str]):
        mount_dir = (self.pkg_root / self.pkg_mount).resolve()
        if self.pkg_mount and not mount_dir.exists():
            raise ValueError(f"Mount directory {mount_dir} not exist")

        if not podman_is_running():
            self._warn_no_podman()
            return

        container_dir = "/work"
        cmd = ["podman", "run", "-it", "--rm"]
        if self.pkg_mount:
            cmd.extend([
                "-v", f"{mount_dir}:{container_dir}:rw",
                "-w", container_dir
            ])
        cmd.append(self.pkg_dockerimg)
        if isinstance(joined_cmd, str):
            cmd.extend(shlex.split(joined_cmd))
        else:
            cmd.extend(joined_cmd)

        system = platform.system()
        if system == "Windows":
            docker_cmd_str = subprocess.list2cmdline(cmd)
            subprocess.Popen(f'start cmd /c "{docker_cmd_str}"', shell=True)
        elif system == "Darwin":
            docker_cmd_str = shlex.join(cmd)
            escaped = docker_cmd_str.replace("\\", "\\\\").replace('"', '\\"')
            subprocess.Popen(["osascript", "-e", f'tell application "Terminal" to do script "{escaped}"'])
        elif system == "Linux":
            docker_cmd_str = shlex.join(cmd)
            for term in ["gnome-terminal", "konsole", "xfce4-terminal", "xterm"]:
                if shutil.which(term):
                    if term in ("gnome-terminal", "konsole"):
                        subprocess.Popen([term, "--", "bash", "-c", docker_cmd_str])
                    else:
                        subprocess.Popen([term, "-e", docker_cmd_str])
                    break
            else:
                raise RuntimeError("No usable Linux terminal found")

    def _warn_no_podman(self):
        if shutil.which("podman") is None:
            message = self.tr("This package runs in a container, but Podman was not found.\n\n"
                              "Install it from https://podman.io and press Run again.")
        elif platform.system() == "Linux":
            message = self.tr("Podman is not working.\n\n"
                              "Check that \"podman ps\" works in a terminal, then press Run again.")
        else:
            message = self.tr("The Podman machine is not running.\n\n"
                              "Run \"podman machine start\" (first time: \"podman machine init\"), "
                              "then press Run again.")
        QMessageBox.warning(self, self.pkg_name, message)

    def _run_qt_standalone(self):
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

    def _run_sa_override(self):
       ...

    def _run_webbased(self):
        """Show the entry HTML in a window of the OS web engine (pywebview).

        The window runs in its own process (ui/web_ops/web_window.py): pywebview and Qt
        both want the main thread for their event loops."""
        entry_file_path = self.pkg_root / self.pkg_entry
        if not entry_file_path.is_file():
            QMessageBox.warning(self, self.pkg_name, self.tr("Entry file not found:\n{0}").format(entry_file_path))
            return
        if importlib.util.find_spec("webview") is None:
            QMessageBox.warning(self, self.pkg_name, self.tr("pywebview is not installed."))
            return
        if self.web_process is not None and self.web_process.poll() is None:
            QMessageBox.information(self, self.pkg_name, self.tr("This package is already open."))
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
            QApplication.instance().aboutToQuit.connect(self._close_web_window)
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
                self.tr("The web window stopped: {0}").format(
                    errors[-1] if errors else self.tr("exit code {0}").format(code))
            )

    def _close_web_window(self):
        if self.web_process is None or self.web_process.poll() is not None:
            return
        self.web_process.terminate()
        try:
            self.web_process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.web_process.kill()
