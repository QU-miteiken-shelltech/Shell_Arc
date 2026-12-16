import os
from pathlib import Path
from typing import Optional

ROOT_ENV_VAR = "MSK_ROOT"


class MSKUT_RootNotSetError(RuntimeError):
    pass


class MSKUT_PathSolver:
    root: Optional[Path] = None

    @classmethod
    def set_root(cls, root: str | Path) -> None:
        """Set the class-level MSK data root directory.

        Args:
            root: Directory path to expand, resolve, and store as `cls.root`.
        """
        cls.root = Path(root).expanduser().resolve()

        # what was read from the previous root must not be used for this one
        from shellarc_msk.mskcc.cache_data import MSKCC_CACHE
        from shellarc_msk.mskut.on_ram_data import (
            MSKUT_OnRamData, MSKUT_OnRamMmap, MSKUT_OnRamTmpData
        )
        for data_cls in (MSKUT_OnRamData, MSKUT_OnRamTmpData):
            for name in vars(data_cls):
                if name.endswith("_bin"):
                    setattr(data_cls, name, None)
            data_cls.container_index_table = {}
        if MSKUT_OnRamMmap.container_bins is not None:
            MSKUT_OnRamMmap.container_bins = {}
        MSKCC_CACHE.clear()

    def __init__(self):
        if MSKUT_PathSolver.root is not None:
            self.root_dir = MSKUT_PathSolver.root
            return
        env_root = os.environ.get(ROOT_ENV_VAR, "").strip()
        if not env_root:
            raise MSKUT_RootNotSetError(
                f"The MSK data root is not set (environment variable {ROOT_ENV_VAR})"
            )
        self.root_dir = Path(env_root).expanduser().resolve()

    def mskfs_path(self, *args) -> Path:
        """Build a path relative to `self.root_dir`.

        Args:
            *args: Path segments joined beneath `self.root_dir`.

        Returns:
            Resolved `Path` under `self.root_dir`.
        """
        return self.root_dir / "/".join(list(args))

    @property
    def mskfs_msk(self) -> Path:
        msk_root_dir = self.root_dir / "msk"
        if not msk_root_dir.exists():
            msk_root_dir.mkdir(parents=True, exist_ok=False)
        return msk_root_dir

    @property
    def mskfs_client(self) -> Path:
        client_root_dir = self.root_dir / "client"
        if not client_root_dir.exists():
            client_root_dir.mkdir(parents=True, exist_ok=False)
        return client_root_dir

    # a trailing "_": not a data folder, so clearing the root keeps it (root_profile)
    @property
    def mskfs_tmp_(self) -> Path:
        tmp_root_dir = self.root_dir / "tmp"
        if not tmp_root_dir.exists():
            tmp_root_dir.mkdir(parents=True, exist_ok=False)
        return tmp_root_dir

    @property
    def mskfs_backup(self) -> Path:
        backup_root_dir = self.root_dir / "backup"
        if not backup_root_dir.exists():
            backup_root_dir.mkdir(parents=True, exist_ok=False)
        return backup_root_dir

    @property
    def mskfs_packages(self) -> Path:
        packages_root_dir = self.root_dir / "packages"
        if not packages_root_dir.exists():
            packages_root_dir.mkdir(parents=True, exist_ok=False)
        return packages_root_dir

    @property
    def mskfs_stdpackages(self) -> Path:
        std_packages_root_dir = self.root_dir / "std_packages"
        if not std_packages_root_dir.exists():
            std_packages_root_dir.mkdir(parents=True, exist_ok=False)
        return std_packages_root_dir

    @property
    def mskfs_logs_(self) -> Path:
        logs_root_dir = self.root_dir / "logs"
        if not logs_root_dir.exists():
            logs_root_dir.mkdir(parents=True, exist_ok=False)
        return logs_root_dir

    @property
    def mskfs_dcc(self) -> Path:
        dcc_root_dir = self.root_dir / "dcc"
        if not dcc_root_dir.exists():
            dcc_root_dir.mkdir(parents=True, exist_ok=False)
        return dcc_root_dir

    def mskfs_ref(self, ref: str) -> Path:
        """Placeholder stub for resolving an MSK reference path.

        Args:
            ref: Reference identifier to resolve.

        Returns:
            Currently `None` (unimplemented stub).
        """
        return
