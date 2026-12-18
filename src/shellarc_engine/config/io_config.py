from pathlib import Path
from typing import Any
from collections import defaultdict
from functools import reduce
import operator
import json
import shutil

from shellarc_msk.mskut.path_solver import MSKUT_PathSolver

def _recursive_defaultdict():
    return defaultdict(_recursive_defaultdict)

DEFAULT_CLIENT_DIR = Path(__file__).resolve().parents[3] / "resources/init_config/client"


def _copy_default_client(client_dir: Path) -> None:
    """Copy the initial settings that ``client_dir`` lacks. Nothing there is overwritten.

    The workflows are copied only when there is no ``workflows`` folder, so that
    scripts removed or replaced by a team do not come back.
    """
    for source in DEFAULT_CLIENT_DIR.glob("*.json"):
        if not (client_dir / source.name).exists():
            shutil.copyfile(source, client_dir / source.name)
    if not (client_dir / "workflows").exists():
        shutil.copytree(DEFAULT_CLIENT_DIR / "workflows", client_dir / "workflows",
                        ignore=shutil.ignore_patterns("__pycache__", ".*"))


class _ConfigFile:
    FILE_NAME: str
    CONFIG: dict = {}

    @classmethod
    def _load(cls) -> Path:
        # resolved on every call: the root can change while the server keeps running
        config_path = MSKUT_PathSolver().mskfs_client / cls.FILE_NAME
        if not config_path.exists():
            _copy_default_client(config_path.parent)
        with open(config_path, "r", encoding="utf-8") as f:
            cls.CONFIG = json.load(f, object_hook=lambda d: defaultdict(_recursive_defaultdict, d))
        return config_path

    @classmethod
    def get_config_item(cls, *args) -> Any:
        """Reload the config file and retrieve a nested configuration item.

        Args:
            *args: Sequence of nested dictionary keys to traverse.

        Returns:
            The value at the specified key path, or an empty dict if any key
            is absent.
        """
        cls._load()
        current_checking = cls.CONFIG
        for key in args:
            if not isinstance(current_checking, dict):
                break
            current_checking = current_checking.get(key, {})
        return current_checking

    @classmethod
    def write_config_item(cls, val, *args) -> None:
        """Update a nested key in ``CONFIG`` and persist the config file.

        Args:
            val: Value to store at the target key path.
            *args: Sequence of nested dictionary keys identifying the target
                entry.

        Returns:
            The updated ``CONFIG`` mapping.
        """
        config_path = cls._load()
        reduce(operator.getitem, args[:-1], cls.CONFIG)[args[-1]] = val
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(cls.CONFIG, f, ensure_ascii=False, indent=3)
        return cls.CONFIG


class ReadClientConfig(_ConfigFile):
    """``client_config.json``: the settings of this user (name, mounted folder, files)."""
    FILE_NAME = "client_config.json"

    @classmethod
    def get_mounted_dir(cls) -> Path:
        """Return the configured mounted directory path.

        Returns:
            ``Path`` constructed from the ``"mounted_dir"`` config entry.

        Raises:
            ValueError: If ``"mounted_dir"`` is not set.
        """
        mounted_dir = cls.get_config_item("mounted_dir")
        if not mounted_dir:     # Path("") would be the current folder of the server
            raise ValueError("'mounted_dir' is not set in client_config.json")
        return Path(mounted_dir)


class ReadProfileConfig(_ConfigFile):
    """``profile_config.json``: the settings a team shares (linkage, tables, chat)."""
    FILE_NAME = "profile_config.json"
