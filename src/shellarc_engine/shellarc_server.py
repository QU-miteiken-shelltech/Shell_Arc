import hmac
import io
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from getpass import getuser
from pathlib import Path

import pystray
from PIL import Image, ImageDraw
from rpyc.utils.authenticators import AuthenticationError
from rpyc.utils.server import ThreadedServer

from shellarc_engine.config.msk_root import saved_root_on_osenv
from shellarc_engine.engine_lock import LockedClassicService
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskut.path_solver import ROOT_ENV_VAR, MSKUT_PathSolver

if sys.platform == "darwin":
    import AppKit
    import Foundation

HOST = "127.0.0.1"
INFO_FILE = Path("tmp") / "server.json"   # under MSK_ROOT
TEMP_INFO_PATH = Path(tempfile.gettempdir()) / f"shellarc-{getuser()}" / "server.json"

_captured_log_dir: Path | None = None

def capture_stdouts():
    """Redirect stdout and stderr to log files under ``<root>/logs/``.

    Redirects output for both the server and any child processes it starts.
    Does nothing while no valid root directory is configured; called again
    once a root is set.
    """
    global _captured_log_dir
    root = MSKUT_PathSolver.root or os.environ.get(ROOT_ENV_VAR, "").strip()
    if not root or not Path(root).expanduser().is_dir():
        return
    try:
        log_dir = MSKUT_PathSolver().mskfs_logs_.resolve()
        if log_dir == _captured_log_dir:
            return
        error_log_file = open(log_dir / "error_output.log", "w", buffering=1, encoding="utf-8")
        normal_log_file = open(log_dir / "normal_output.log", "w", buffering=1, encoding="utf-8")
    except OSError as e:     # the engine works without logs
        print(f"Could not start the log files: {e}", flush=True)
        return

    print(f"Logs are captured under {log_dir}")
    sys.stdout.flush()
    sys.stderr.flush()
    os.dup2(normal_log_file.fileno(), sys.stdout.fileno())
    os.dup2(error_log_file.fileno(), sys.stderr.fileno())
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
    _captured_log_dir = log_dir


def _token_authenticator(token: str):
    expected = token.encode("ascii")

    def authenticate(sock):
        sock.settimeout(5)
        received = b""
        while len(received) < len(expected):
            chunk = sock.recv(len(expected) - len(received))
            if not chunk:
                break
            received += chunk
        if not hmac.compare_digest(received, expected):
            raise AuthenticationError("invalid token")
        sock.settimeout(None)
        return sock, None

    return authenticate


def _write_info(path: Path, info: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.{os.getpid()}")
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(info, f)
    os.replace(tmp_path, path)


def _remove_info(path: Path, token: str) -> None:
    try:
        if json.loads(path.read_text(encoding="utf-8")).get("token") == token:
            path.unlink()
    except (OSError, ValueError):
        pass


class _InfoPublisher:
    """Writes server.json for the running server: in the temporary folder, and under
    MSK_ROOT when there is one. A root set later gets a copy."""
    def __init__(self):
        self.info: dict | None = None
        self.written: set[Path] = set()
        self.lock = threading.RLock()

        set_root = MSKUT_PathSolver.set_root

        def set_root_and_publish(cls, new_root: str | Path) -> None:
            set_root(new_root)
            capture_stdouts()
            self._write(cls.root / INFO_FILE)

        MSKUT_PathSolver.set_root = classmethod(set_root_and_publish)

    def _write(self, path: Path) -> None:
        with self.lock:
            if self.info is None:
                return
            _write_info(path, self.info)
            self.written.add(path)

    def publish(self, info: dict) -> None:
        """Record server connection metadata and write ``server.json``.

        Always writes ``TEMP_INFO_PATH``, so that a client whose ``MSK_ROOT`` is
        outdated still finds the server, and also writes under ``MSK_ROOT`` when
        a valid root directory is configured.

        Args:
            info: Dictionary containing ``"host"``, ``"port"``, and
                ``"token"``.
        """
        with self.lock:
            self.info = info
            self._write(TEMP_INFO_PATH)
            root = os.environ.get(ROOT_ENV_VAR, "").strip()
            if root and Path(root).expanduser().is_dir():
                self._write(Path(root).expanduser().resolve() / INFO_FILE)

    def remove(self) -> None:
        """Remove published ``server.json`` files matching this server's token."""
        with self.lock:
            if self.info is not None:
                for path in self.written:
                    _remove_info(path, self.info["token"])
            self.info = None
            self.written.clear()


def _podman_machine(action: str) -> None:
    """Start or stop the Podman machine, the VM that runs containers for packages.
    Linux runs them without one. A failure is only reported: the engine works without it."""
    if sys.platform.startswith("linux") or shutil.which("podman") is None:
        return
    print(f"podman machine {action} ...", flush=True)
    try:
        result = subprocess.run(
            ["podman", "machine", action], capture_output=True, text=True, timeout=180
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"podman machine {action} failed: {e}", flush=True)
        return
    message = "done" if result.returncode == 0 else result.stderr.strip()
    print(f"podman machine {action}: {message}", flush=True)


def _on_ui_thread(func) -> None:
    """macOS allows UI calls from the main thread only."""
    if sys.platform == "darwin":
        from PyObjCTools import AppHelper
        AppHelper.callAfter(func)
    else:
        func()


class _TrayIcon(pystray.Icon):
    """pystray icon that stays sharp on Retina displays.

    On macOS, pystray shrinks the image to one pixel per point, which is then
    stretched on screen. Keep two pixels per point instead.
    """

    if sys.platform == "darwin":
        def _assert_image(self):
            if self._icon_image:
                return

            points = int(self._status_bar.thickness())
            b = io.BytesIO()
            self._icon.resize((points * 2, points * 2), Image.Resampling.LANCZOS).save(b, "png")

            self._icon_image = AppKit.NSImage.alloc().initWithData_(Foundation.NSData(b.getvalue()))
            self._icon_image.setSize_((points, points))
            self._status_item.button().setImage_(self._icon_image)


class ShellarcEngineBoot:
    def __init__(self):
        MSK_HexIndex.__str__ = str.__str__
        # the inherited MSK_ROOT is the old one in a terminal opened before the root was changed
        saved_root = saved_root_on_osenv()
        if saved_root and Path(saved_root).expanduser().is_dir():
            os.environ[ROOT_ENV_VAR] = saved_root
        capture_stdouts()     # with MSK_ROOT set, the start of the server is logged too

        self.server: ThreadedServer | None = None
        self.server_thread: threading.Thread | None = None
        self.is_alive = False
        self.status_text = "Status: Launching..."
        self.watching = True
        self.lock = threading.Lock()
        self.publisher = _InfoPublisher()

        self.icon_alive = self._make_icon(is_working=True)
        self.icon_dead = self._make_icon(is_working=False)   

        self.icon = _TrayIcon(
            name="ShellArcEngine",
            icon=self.icon_dead,
            title="ShellArc Engine: Confirming",
            menu=pystray.Menu(
                pystray.MenuItem(lambda _: self.status_text, None, enabled=False),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "Restart",
                    self._restart_server,
                    enabled=lambda _: not self.is_alive,
                ),
                pystray.MenuItem(
                    "Quit",
                    self._quit_app,
                ),
            ),
        )

    def _make_icon(self, is_working: bool) -> Image.Image:
        icon_dir = Path(__file__).resolve().parents[2] / "resources"
        icon_path = icon_dir / "icon_tray_green.png" if is_working else icon_dir / "icon_tray_red.png"
        if icon_path.exists():
            return Image.open(icon_path).convert("RGBA")

        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        color = "#2ecc71" if is_working else "#e74c3c"
        ImageDraw.Draw(img).ellipse((8, 8, 56, 56), fill=color)
        return img

    def _server_worker(self):
        server = None
        try:
            token = secrets.token_hex(32)
            server = ThreadedServer(
                LockedClassicService,
                hostname=HOST,
                port=0,
                authenticator=_token_authenticator(token),
            )
            with self.lock:
                self.server = server
            self.publisher.publish({"host": HOST, "port": server.port, "token": token})
            print(f"ShellArc Engine started on {HOST}:{server.port}", flush=True)
            self._update_ui(True, f"Working (PID: {os.getpid()} / Port: {server.port})")
            server.start()
        except Exception as e:
            print(f"ShellArc Engine stopped with error: {e}", flush=True)
        finally:
            if server is not None:
                server.close()
            self.publisher.remove()
            with self.lock:
                if self.server is server:
                    self.server = None
            self._update_ui(False, "Stopped")

    def _start_server(self):
        with self.lock:
            if self.server_thread is not None and self.server_thread.is_alive():
                return
            self.server_thread = threading.Thread(target=self._server_worker, daemon=True)
            self.server_thread.start()

    def _update_ui(self, alive: bool, text: str):
        _on_ui_thread(lambda: self._apply_ui(alive, text))

    def _apply_ui(self, alive: bool, text: str):
        full_text = f"Status: {text}"
        if alive != self.is_alive or full_text != self.status_text:
            self.is_alive = alive
            self.status_text = full_text
            self.icon.icon = self.icon_alive if alive else self.icon_dead
            self.icon.title = f"ShellArc Engine - {text}"
            self.icon.update_menu()

    def _watch_loop(self):
        while self.watching:
            with self.lock:
                thread_alive = self.server_thread is not None and self.server_thread.is_alive()
                srv = self.server
            if not thread_alive and self.is_alive:
                self._update_ui(False, "Stopped")
            elif thread_alive and srv is not None and not self.is_alive:
                self._update_ui(True, f"Working (PID: {os.getpid()} / Port: {srv.port})")
            time.sleep(2)

    def _restart_server(self, icon, item):
        self._start_server()

    def _stop_server(self):
        self.watching = False
        with self.lock:
            srv = self.server
        if srv is not None:
            srv.close()
        if self.server_thread is not None:
            self.server_thread.join(timeout=2)
        self.publisher.remove()

    def _quit_app(self, icon, item):
        self._stop_server()
        self.icon.stop()

    def _handle_ctrl_c(self):
        # pystray's own handler on macOS ends the process without any cleanup,
        # so replace it once the main loop is running
        if sys.platform == "darwin":
            from PyObjCTools import MachSignals
            MachSignals.signal(signal.SIGINT, lambda *_: self._quit_app(self.icon, None))

    def run(self):
        """Start background workers, run the tray icon loop, and clean up on exit."""
        self._start_server()
        threading.Thread(target=self._watch_loop, daemon=True).start()
        # starting the machine takes a while, so the server does not wait for it
        podman_start = threading.Thread(target=_podman_machine, args=("start",), daemon=True)
        podman_start.start()

        def setup(icon):
            icon.visible = True
            _on_ui_thread(self._handle_ctrl_c)

        def setup_on_ui_thread(icon):
            _on_ui_thread(lambda: setup(icon))

        try:
            self.icon.run(setup=setup_on_ui_thread)
        finally:
            self._stop_server()
            podman_start.join()     # "stop" must not overtake a "start" still running
            _podman_machine("stop")


if __name__ == "__main__":
    ShellarcEngineBoot().run()
