import os
from pathlib import Path
from typing import Optional

ROOT_ENV_VAR = "MSK_ROOT"


class MSKUT_RootNotSetError(RuntimeError):
    pass


class MSKUT_PathSolver:
    space_root = "msk"
    root: Optional[Path] = None

    @classmethod
    def set_root(cls, root: str | Path) -> None:
        cls.root = Path(root).expanduser().resolve()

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
        return self.root_dir / "/".join(list(args))

    @property
    def mskfs_space(self) -> Path:
        space_root_dir = self.root_dir / MSKUT_PathSolver.space_root
        if not space_root_dir.exists():
            space_root_dir.mkdir(parents=True, exist_ok=False)
        return self.root_dir / MSKUT_PathSolver.space_root

    @property
    def mskfs_client(self) -> Path:
        client_root_dir = self.root_dir / "client"
        if not client_root_dir.exists():
            client_root_dir.mkdir(parents=True, exist_ok=False)
        return client_root_dir

    @property
    def mskfs_tmp(self) -> Path:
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
    def mskfs_dcc(self) -> Path:
        dcc_root_dir = self.root_dir / "dcc"
        if not dcc_root_dir.exists():
            dcc_root_dir.mkdir(parents=True, exist_ok=False)
        return dcc_root_dir

    def mskfs_ref(self, ref: str) -> Path:
        return
