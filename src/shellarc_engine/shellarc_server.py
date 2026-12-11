"""Runs shellarc_engine / shellarc_msk in their own process. Start it before the client:

    uv run python -m shellarc_engine.shellarc_server

Linux, macOS and Windows: it listens on 127.0.0.1 only, on a free port. The port
and a token made at each start are written to $MSK_ROOT/tmp/server.json, readable
by the current user only. Whoever has the token can run any code in this process.
While MSK_ROOT is not set, the file is put in the OS temporary folder, and copied
under the root as soon as one is set.
"""
import hmac
import json
import os
import secrets
import tempfile
from getpass import getuser
from pathlib import Path

from rpyc.core.service import ClassicService
from rpyc.utils.authenticators import AuthenticationError
from rpyc.utils.server import ThreadedServer

from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskut.path_solver import ROOT_ENV_VAR, MSKUT_PathSolver

HOST = "127.0.0.1"
# shellarc_client/engine_hook.py looks for the file in the same places
INFO_FILE = Path("tmp") / "server.json"   # under MSK_ROOT
TEMP_INFO_PATH = Path(tempfile.gettempdir()) / f"shellarc-{getuser()}" / "server.json"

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
    """Remove the file unless a newer server has overwritten it."""
    try:
        if json.loads(path.read_text(encoding="utf-8")).get("token") == token:
            path.unlink()
    except (OSError, ValueError):
        pass

def _publish_info(info: dict, written: set[Path]) -> None:
    """Write the file under MSK_ROOT, or to the temporary folder while there is no root.
    A root set later (by the client's setup window) gets a copy. The paths are added to `written`."""
    def publish(path: Path) -> None:
        _write_info(path, info)
        written.add(path)

    root = os.environ.get(ROOT_ENV_VAR, "").strip()
    if root and Path(root).expanduser().is_dir():
        publish(Path(root).expanduser().resolve() / INFO_FILE)
    else:
        publish(TEMP_INFO_PATH)

    set_root = MSKUT_PathSolver.set_root

    def set_root_and_publish(cls, new_root: str | Path) -> None:
        set_root(new_root)
        publish(cls.root / INFO_FILE)

    MSKUT_PathSolver.set_root = classmethod(set_root_and_publish)

def boot_server():
    # Only exact built-in types are copied to the client. MSK_HexIndex.__str__ returns
    # the subclass itself, so str() and f-strings of it would fail there.
    MSK_HexIndex.__str__ = str.__str__

    token = secrets.token_hex(32)
    server = ThreadedServer(
        ClassicService,
        hostname=HOST,
        port=0,
        authenticator=_token_authenticator(token)
    )
    written: set[Path] = set()
    try:
        _publish_info({"host": HOST, "port": server.port, "token": token}, written)
        print(f"shellarc_engine started on {HOST}:{server.port}", flush=True)
        server.start()
    finally:
        for path in written:
            _remove_info(path, token)

if __name__ == "__main__":
    boot_server()
