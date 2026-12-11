"""The MSK data root (the folder that contains msk/), kept in the environment variable MSK_ROOT.

No GUI here: the window that asks for the root lives in the client (shellarc_client.ui.msk_root_dialog).
"""
from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Optional

from shellarc_msk.mskut.path_solver import ROOT_ENV_VAR, MSKUT_PathSolver

PROFILE_MARK = "# ShellArc: MSK data root"
APP_DIR_NAME = "ShellArc2027"


def default_msk_root() -> Path:
    """The suggested root: the OS application data folder / ShellArc2027.
    Windows: %APPDATA%\\ShellArc2027, macOS: ~/Library/Application Support/ShellArc2027,
    Linux: $XDG_DATA_HOME/ShellArc2027 (~/.local/share/ShellArc2027)."""
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_DIR_NAME


def env_msk_root() -> Optional[str]:
    """The raw value of MSK_ROOT, or None when it is unset or empty."""
    value = os.environ.get(ROOT_ENV_VAR, "").strip()
    return value if value else None


def usable_msk_root() -> Optional[Path]:
    """MSK_ROOT when it names an existing folder, else None."""
    value = env_msk_root()
    if value is None:
        return None
    path = Path(value).expanduser()
    return path.resolve() if path.is_dir() else None


def apply_msk_root(path: str | Path) -> Path:
    """Use `path` as the root in this process (and in the processes it starts)."""
    resolved = Path(path).expanduser().resolve()
    os.environ[ROOT_ENV_VAR] = str(resolved)
    MSKUT_PathSolver.set_root(resolved)
    return resolved

def profile_line(path: str | Path) -> str:
    return f"export {ROOT_ENV_VAR}={shlex.quote(str(Path(path).expanduser().resolve()))}"


def persist_msk_root(path: str | Path) -> str:
    """Save MSK_ROOT for later sessions. Returns where it was saved (for showing to the user).

    macOS / Linux: one "export MSK_ROOT=..." line in the shell startup file ;
    an existing "export MSK_ROOT=" line there is replaced, other lines are kept.
    Windows: the user environment variable (setx).
    Takes effect for programs started from a new terminal (Windows: newly started programs)."""
    resolved = Path(path).expanduser().resolve()
    if sys.platform.startswith("win"):
        subprocess.run(["setx", ROOT_ENV_VAR, str(resolved)], check=True, capture_output=True)
        return f"user environment variable {ROOT_ENV_VAR}"

    shell = Path(os.environ.get("SHELL", "")).name
    home = Path.home()
    profile_path 
    if shell == "zsh":
        profile_path = home / ".zshenv"
    elif shell == "bash":
        profile_path = home / ".bash_profile"
    else:
        profile_path = home / ".profile"

    line = profile_line(resolved)
    lines = profile_path.read_text(encoding="utf-8").splitlines() if profile_path.exists() else []
    prefix = f"export {ROOT_ENV_VAR}="
    if any(existing.strip().startswith(prefix) for existing in lines):
        lines = [line if existing.strip().startswith(prefix) else existing for existing in lines]
    else:
        if lines and lines[-1].strip():
            lines.append("")
        lines += [PROFILE_MARK, line]
    profile_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(profile_path)
