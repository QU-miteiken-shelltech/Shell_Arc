"""Prepare the MSK data root: what is already in it, and installing a client profile.

A client profile is a zip of the contents of a root (client/, packages/, dcc/, msk/ ...).
No GUI here: the pages are in shellarc_client.ui.init_ops.init_pages."""
from __future__ import annotations

import datetime
import re
import shutil
import stat
import tempfile
import threading
import zipfile
import json
from typing import Optional
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import requests

from shellarc_msk.mskut.path_solver import MSKUT_PathSolver

BACKUP_NAME = re.compile(r"backup_\d{14}")     # made by backup_root
CHUNK_SIZE = 1024 * 256


class ProfileError(Exception):
    pass


class _Cancelled(Exception):
    pass


def data_dirs() -> list[str]:
    """Return folder names for data-bearing ``mskfs_xxx`` properties of ``MSKUT_PathSolver``.

    Properties ending with ``"_"`` (such as ``mskfs_tmp_``) mark non-data
    folders and are excluded. Only property names are inspected because
    accessing a property would create its folder; ``mskfs_`` methods such as
    ``path`` and ``ref`` are also excluded.

    Returns:
        List of data folder names derived by stripping the ``"mskfs_"`` prefix
        (``mskfs_stdpackages`` is the folder ``std_packages``).
    """
    return [
        name.removeprefix("mskfs_").replace("stdpackages", "std_packages") for name, member in vars(MSKUT_PathSolver).items()
        if name.startswith("mskfs_") and isinstance(member, property) and not name.endswith("_")
    ]


def _items(root: Path) -> list[Path]:
    # the folders of the mskfs_xxx_ properties (tmp/ with server.json of the running server,
    # logs/ with its open log files) are never counted, moved or replaced
    kept_names = [
        name.removeprefix("mskfs_").removesuffix("_") for name, member in vars(MSKUT_PathSolver).items()
        if name.startswith("mskfs_") and isinstance(member, property) and name.endswith("_")
    ]
    kept_names.append(".DS_Store")      
    return sorted(
        item for item in root.iterdir()
        if item.name not in kept_names and not BACKUP_NAME.fullmatch(item.name)
    )


def existing_items(root: str) -> list[str]:
    """List non-kept files and folders currently present in the root directory.

    Excludes non-data kept folders (such as ``tmp/``, ``logs/``, ``.DS_Store``)
    and earlier ``backup_<timestamp>`` directories.

    Args:
        root: Path to the MSK data root directory.

    Returns:
        Sorted list of item names found in ``root``.
    """
    return [item.name for item in _items(Path(root))]


def _check_own_folder(root: Path) -> None:
    """Refuse to empty a folder that cannot be meant as a data root only."""
    resolved, home = root.resolve(), Path.home().resolve()
    if resolved == home or resolved in home.parents:
        raise ProfileError(f"{resolved} contains your home folder")


def clearable_dirs(root: str) -> list[str]:
    """List existing data folders in ``root`` that ``clear_msk_root()`` deletes.

    Args:
        root: Path to the MSK data root directory.

    Returns:
        List of existing directory names matching ``data_dirs()``.
    """
    return [name for name in data_dirs() if (Path(root) / name).is_dir()]


def clear_msk_root(root: str) -> None:
    """Delete the folders listed by ``clearable_dirs()``, keeping everything else.

    Symlinks are unlinked without deleting their targets.

    Args:
        root: Path to the MSK data root directory.

    Raises:
        ProfileError: If ``root`` is or contains the user's home directory.
    """
    _check_own_folder(Path(root))
    for name in clearable_dirs(root):
        folder = Path(root) / name
        if folder.is_symlink():     # remove the link only, not what it points to
            folder.unlink()
        else:
            shutil.rmtree(folder)


def backup_root(root: str) -> str:
    """Move items listed by ``existing_items()`` into a timestamped backup folder.

    Args:
        root: Path to the MSK data root directory.

    Returns:
        Path string of the newly created ``backup_<timestamp>`` directory.

    Raises:
        ProfileError: If ``root`` is or contains the user's home directory.
    """
    _check_own_folder(Path(root))
    items = _items(Path(root))
    dest = Path(root) / f"backup_{datetime.datetime.now():%Y%m%d%H%M%S}"
    dest.mkdir()
    for item in items:
        shutil.move(str(item), str(dest / item.name))
    return str(dest)


def is_profile_url(url: str) -> bool:
    """Validate that a profile URL uses HTTPS and specifies a hostname.

    Restricted to HTTPS because profiles can deliver packages and tools that
    are executed later.

    Args:
        url: URL string to validate.

    Returns:
        ``True`` if ``url`` is an HTTPS URL with a hostname, ``False``
        otherwise.
    """
    try:
        parts = urlsplit(url)
        return parts.scheme == "https" and bool(parts.hostname)
    except ValueError:
        return False

def write_mount_dir(root: str | Path, 
                    mount_dir: str | Path):
    """Persist ``mounted_dir`` in ``<root>/client/client_config.json``.

    Args:
        root: Path to the MSK data root directory.
        mount_dir: Path to store as ``"mounted_dir"``.
    """
    root = Path(root)
    mount_dir = Path(mount_dir)
    with open(root / "client/client_config.json", "r", encoding="utf-8") as f:
        current_config = json.load(f)
    current_config["mounted_dir"] = str(mount_dir)
    with open(root / "client/client_config.json", "w", encoding="utf-8") as f:
        json.dump(current_config, f, ensure_ascii=False, indent=3)

def use_default_init_profile(root: str | Path, 
                             mount_dir: str | Path):
    """Initialize an MSK data root from the bundled default profile template.

    Args:
        root: Destination MSK data root directory.
        mount_dir: Mounted workspace directory to record in ``client_config.json``.
    """
    root = Path(root)
    mount_dir = Path(mount_dir)
    moved_dir = shutil.copytree(
        Path(__file__).resolve().parents[3] / "resources/init_config",
        root,
        dirs_exist_ok=True
    )
    write_mount_dir(root=moved_dir, mount_dir=mount_dir)


class ProfileInstaller:
    """Downloads a profile and puts it into the root, in a thread of its own, so that a
    client can poll `done` (one long call would exceed the time limit of RPyC).
    The root is changed only after everything was downloaded and checked."""

    def __init__(self, url: str, root: str):
        self.url = str(url)
        self.root = Path(str(root))
        self.percent = 0
        self.done = False
        self.error: str | None = None      # None when done: installed
        self._cancelled = False
        self._moving = False
        self._lock = threading.Lock()

    def start(self) -> None:
        """Start downloading and installing the profile in a daemon thread."""
        threading.Thread(target=self._run, daemon=True).start()

    def cancel(self) -> bool:
        """Request cancellation of the in-progress profile installation.

        Returns:
            ``True`` if cancellation was recorded, or ``False`` if it is too
            late because files are already being moved into the root.
        """
        with self._lock:
            if self._moving:
                return False
            self._cancelled = True
            return True

    def _run(self) -> None:
        try:
            tmp_dir = self.root / "tmp"
            tmp_dir.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="profile_", dir=tmp_dir) as work:
                zip_path, extracted = Path(work) / "profile.zip", Path(work) / "extracted"
                self._download(zip_path)
                self._extract(zip_path, extracted)
                self._move(self._profile_top(extracted))
        except _Cancelled:
            self.error = "Cancelled"
        except zipfile.BadZipFile:
            self.error = "The downloaded file is not a valid zip file"
        except Exception as e:
            self.error = str(e) or type(e).__name__
        finally:
            self.done = True

    def _check_cancelled(self) -> None:
        if self._cancelled:
            raise _Cancelled

    def _download(self, dest: Path) -> None:
        if not is_profile_url(self.url):
            raise ProfileError("The URL must start with https://")
        with requests.get(self.url, stream=True, timeout=(10, 60)) as resp:
            resp.raise_for_status()
            if not is_profile_url(resp.url):
                raise ProfileError("The URL was redirected to an address without https")
            total = int(resp.headers.get("Content-Length") or 0)
            received = 0
            with dest.open("wb") as f:
                for chunk in resp.iter_content(chunk_size=CHUNK_SIZE):
                    self._check_cancelled()
                    f.write(chunk)
                    received += len(chunk)
                    if total:
                        self.percent = min(99, received * 100 // total)

    def _extract(self, zip_path: Path, dest: Path) -> None:
        dest.mkdir()
        with zipfile.ZipFile(zip_path) as archive:
            infos = archive.infolist()
            for info in infos:
                path = PurePosixPath(info.filename.replace("\\", "/"))
                if path.is_absolute() or ".." in path.parts or ":" in info.filename:
                    raise ProfileError(f"Unsafe path in the zip file: {info.filename}")
                if stat.S_ISLNK(info.external_attr >> 16):
                    raise ProfileError(f"The zip file contains a link: {info.filename}")
            if sum(info.file_size for info in infos) > shutil.disk_usage(dest).free:
                raise ProfileError("Not enough free disk space")
            for info in infos:
                self._check_cancelled()
                archive.extract(info, dest)

    @staticmethod
    def _profile_top(extracted: Path) -> Path:
        """The folder that has client/ etc.: the top of the zip, or its only folder."""
        def is_top(folder: Path) -> bool:
            return any((folder / name).is_dir() for name in data_dirs())

        if is_top(extracted):
            return extracted
        folders = [f for f in extracted.iterdir() if f.is_dir() and f.name != "__MACOSX"]
        if len(folders) == 1 and is_top(folders[0]):
            return folders[0]
        raise ProfileError(f"Not a ShellArc profile: none of {', '.join(data_dirs())} was found in it")

    def _move(self, top: Path) -> None:
        items = [i for i in _items(top) if i.name != "__MACOSX"]
        for item in items:
            if (self.root / item.name).exists():
                raise ProfileError(f"{item.name} already exists in {self.root}")
        with self._lock:
            self._check_cancelled()
            self._moving = True
        for item in items:
            shutil.move(str(item), str(self.root / item.name))
        self.percent = 100
