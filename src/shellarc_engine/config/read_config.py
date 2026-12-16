from pathlib import Path
from typing import Any
from collections import defaultdict
from functools import reduce
import operator
import json

from shellarc_msk.mskut.path_solver import MSKUT_PathSolver

def _recursive_defaultdict():
    return defaultdict(_recursive_defaultdict)

class ReadClientConfig:
    CLIENT_CONFIG: dict = {}

    @classmethod
    def _load(cls) -> Path:
        # resolved on every call: the root can change while the server keeps running
        client_config_path = MSKUT_PathSolver().mskfs_client / "client_config.json"
        if not client_config_path.exists():
            with open(client_config_path, "w", encoding="utf-8") as f:
                json.dump({}, f, ensure_ascii=False, indent=3)
        with open(client_config_path, "r", encoding="utf-8") as f:
            cls.CLIENT_CONFIG = json.load(f, object_hook=lambda d: defaultdict(_recursive_defaultdict, d))
        return client_config_path

    @classmethod
    def get_config_item(cls, *args) -> Any:
        """Reload ``client_config.json`` and retrieve a nested configuration item.

        Args:
            *args: Sequence of nested dictionary keys to traverse.

        Returns:
            The value at the specified key path, or an empty dict if any key
            is absent.
        """
        cls._load()
        current_checking = cls.CLIENT_CONFIG
        for key in args:
            if not isinstance(current_checking, dict):
                break
            current_checking = current_checking.get(key, {})
        return current_checking

    @classmethod
    def write_config_item(cls, val, *args) -> None:
        """Update a nested key in ``CLIENT_CONFIG`` and persist ``client_config.json``.

        Args:
            val: Value to store at the target key path.
            *args: Sequence of nested dictionary keys identifying the target
                entry.

        Returns:
            The updated ``CLIENT_CONFIG`` mapping.
        """
        client_config_path = cls._load()
        reduce(operator.getitem, args[:-1], cls.CLIENT_CONFIG)[args[-1]] = val
        with open(client_config_path, "w", encoding="utf-8") as f:
            json.dump(cls.CLIENT_CONFIG, f, ensure_ascii=False, indent=3)
        return cls.CLIENT_CONFIG

    @classmethod
    def get_mounted_dir(cls) -> Path:
        """Return the configured mounted directory path.

        Returns:
            ``Path`` constructed from the ``"mounted_dir"`` config entry.
        """
        return Path(cls.get_config_item("mounted_dir"))