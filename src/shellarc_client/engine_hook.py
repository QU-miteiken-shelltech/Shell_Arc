import importlib.abc
import importlib.machinery
import json
import os
import sys
import tempfile
from getpass import getuser
from pathlib import Path

from rpyc.core.stream import SocketStream
from rpyc.utils import classic

TARGET_PACKAGES = ("shellarc_engine", "shellarc_msk")
# written by the server (shellarc_engine/shellarc_server.py)
INFO_FILE = Path("tmp") / "server.json"   # under MSK_ROOT
TEMP_INFO_PATH = Path(tempfile.gettempdir()) / f"shellarc-{getuser()}" / "server.json"

_INSTALLED = False

class _RemotePackagesFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, connection):
        self.connection = connection
        self._remote_modules = {}

    def find_spec(self, fullname: str, path=None, target=None):
        """Find a module spec for remote engine packages.

        Args:
            fullname: Fully qualified module name being imported.
            path: Parent package search path, if any.
            target: Target module object when reloading, if any.

        Returns:
            A package ModuleSpec backed by this loader if ``fullname`` belongs
            to ``TARGET_PACKAGES`` and exists on the remote connection, or
            ``None`` otherwise.
        """
        if fullname.split(".")[0] not in TARGET_PACKAGES:
            return None
        try:
            self._remote_modules[fullname] = self.connection.modules[fullname]
        except ImportError:
            return None
        return importlib.machinery.ModuleSpec(fullname, self, is_package=True)

    def create_module(self, spec):
        """Use Python's default module creation for the given spec.

        Args:
            spec: Module specification to create a module for.

        Returns:
            ``None`` to delegate module object creation to the import system.
        """
        return None

    def exec_module(self, module):
        """Bind dynamic attribute forwarding onto the imported module.

        Installs a module-level ``__getattr__`` that delegates attribute lookups
        to the corresponding remote module while guarding against re-entrant
        lookups.

        Args:
            module: Newly created module object to populate.
        """
        remote = self._remote_modules[module.__name__]
        busy = set()

        def __getattr__(name):
            if name in busy:
                raise AttributeError(name)
            busy.add(name)
            try:
                return getattr(remote, name)
            finally:
                busy.discard(name)

        module.__getattr__ = __getattr__

def _info_paths() -> list[Path]:
    """Under MSK_ROOT first, then the file of a server that was started without a root."""
    root = os.environ.get("MSK_ROOT", "").strip()
    paths = [Path(root).expanduser() / INFO_FILE] if root else []
    return paths + [TEMP_INFO_PATH]

def _connect():
    error = None
    for path in _info_paths():
        try:
            # the temporary folder is shared on Linux: never trust another user's file
            if hasattr(os, "getuid") and path.stat().st_uid != os.getuid():
                continue
            info = json.loads(path.read_text(encoding="utf-8"))
            stream = SocketStream.connect(info["host"], info["port"], nodelay=True)
            stream.sock.sendall(info["token"].encode("ascii"))
            connection = classic.connect_stream(stream)
            connection.ping()
            return connection
        except (OSError, EOFError, ValueError, KeyError) as e:
            error = e   # no file, or one left by a server that is gone
    raise ConnectionError(
        "The ShellArc engine server is not running. Start it with: "
        "uv run python -m shellarc_engine.shellarc_server\n"
        "(If the server has MSK_ROOT set, set the same MSK_ROOT for the client.)"
    ) from error

def install_shellarc_engine():
    """Install the remote package meta-path finder if not already installed.

    Connects to the running ShellArc engine server and inserts
    ``_RemotePackagesFinder`` at the front of ``sys.meta_path`` on first call.

    Raises:
        ConnectionError: If no reachable ShellArc engine server is found.
    """
    global _INSTALLED
    if _INSTALLED:
        return
    sys.meta_path.insert(0, _RemotePackagesFinder(_connect()))
    _INSTALLED = True
