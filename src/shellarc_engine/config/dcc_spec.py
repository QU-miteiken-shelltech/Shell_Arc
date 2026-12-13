import os
import re
import json
import glob
import shlex
import shutil
import plistlib
import platform
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from shellarc_engine.config.dcc_def import BUILTIN_TOOL_DEFINITIONS

@dataclass
class DetectedBinary:
    path: str
    version: str

@dataclass
class LaunchPlan:
    args: list[str]
    command_line: str
    env: dict[str, str]
    cwd: str | None

@dataclass
class DccInfo:
    name: str
    status: str
    source: Literal["config_override", "builtin"]
    target_version: str | None
    selected: DetectedBinary | None
    launch: LaunchPlan | None
    all_detected: list[DetectedBinary]


def extract_version_from_path(path_str: str) -> str:
    matches = re.findall(r"(?:UE_|v)?(\d+(?:\.\d+)+(?:[a-zA-Z]\d+)?|\d{4}(?:\.\d+)?)", path_str)
    return matches[-1] if matches else ""


def get_binary_version(exe_path: str, current_os: str) -> str:
    p = Path(exe_path)
    try:
        if current_os == "Darwin" and p.suffix == ".app":
            plist_path = p / "Contents/Info.plist"
            if plist_path.exists():
                with open(plist_path, "rb") as f:
                    info = plistlib.load(f)
                return str(info.get("CFBundleShortVersionString") or info.get("CFBundleVersion") or "")
        elif current_os == "Windows" and p.exists():
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                f"(Get-Item '{exe_path}').VersionInfo.ProductVersion",
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
    except Exception:
        pass
    return ""


def resolve_macos_app_executable(app_path: str) -> str:
    p = Path(app_path)
    if p.suffix != ".app":
        return app_path
    plist_path = p / "Contents/Info.plist"
    if plist_path.exists():
        try:
            with open(plist_path, "rb") as f:
                info = plistlib.load(f)
            exe_name = info.get("CFBundleExecutable")
            if exe_name:
                bin_path = p / "Contents/MacOS" / exe_name
                if bin_path.exists():
                    return str(bin_path)
        except Exception:
            pass
    return app_path


def get_custom_epic_unreal_paths() -> list[str]:
    paths = []
    system = platform.system()
    if system == "Windows":
        dat_path = Path(os.environ.get("ALLUSERSPROFILE", r"C:\ProgramData")) / "Epic/UnrealEngineLauncher/LauncherInstalled.dat"
    elif system == "Darwin":
        dat_path = Path("/Users/Shared/Epic Games/Launcher/LauncherInstalled.dat")
    else:
        return paths

    if dat_path.exists():
        try:
            data = json.loads(dat_path.read_text(encoding="utf-8"))
            for item in data.get("InstallationList", []):
                if item.get("AppName", "").startswith("UE_"):
                    loc = Path(item["InstallLocation"])
                    if system == "Windows":
                        exe = loc / "Engine/Binaries/Win64/UnrealEditor.exe"
                        if not exe.exists():
                            exe = loc / "Engine/Binaries/Win64/UE4Editor.exe"
                    else:
                        exe = loc / "Engine/Binaries/Mac/UnrealEditor.app"
                    if exe.exists():
                        paths.append(str(exe))
        except Exception:
            pass
    return paths


def get_custom_unity_paths() -> list[str]:
    paths = []
    system = platform.system()
    if system == "Windows":
        hub_json = Path(os.environ.get("APPDATA", "")) / "UnityHub/secondaryInstallPath.json"
    elif system == "Darwin":
        hub_json = Path.home() / "Library/Application Support/UnityHub/secondaryInstallPath.json"
    else:
        hub_json = Path.home() / ".config/UnityHub/secondaryInstallPath.json"

    if hub_json.exists():
        try:
            custom_dir = json.loads(hub_json.read_text(encoding="utf-8"))
            if isinstance(custom_dir, str) and os.path.isdir(custom_dir):
                pattern = (
                    "*/Editor/Unity.exe"
                    if system == "Windows"
                    else ("*/Unity.app" if system == "Darwin" else "*/Editor/Unity")
                )
                paths.extend(glob.glob(os.path.join(custom_dir, pattern)))
        except Exception:
            pass
    return paths


def normalize_tool_spec(raw_spec) -> dict:
    if raw_spec is None:
        return {"version": None, "strict": False, "override_paths": None, "launch": {}}
    if isinstance(raw_spec, (str, int, float)):
        return {"version": str(raw_spec), "strict": True, "override_paths": None, "launch": {}}
    if isinstance(raw_spec, dict):
        ver = raw_spec.get("version")
        has_override = "paths" in raw_spec
        return {
            "version": str(ver) if ver is not None else None,
            "strict": raw_spec.get("strict", ver is not None),
            "override_paths": raw_spec["paths"] if has_override else None,
            "launch": raw_spec.get("launch") or {},
        }
    raise ValueError(f"Invalid tool spec in config: {raw_spec}")


def extract_override_patterns(override_paths, current_os: str) -> list[str]:
    if isinstance(override_paths, list):
        return override_paths
    if isinstance(override_paths, dict):
        return override_paths.get(current_os, [])
    return []


def version_matches(detected_ver: str, target_ver: str) -> bool:
    if not detected_ver or not target_ver:
        return False
    return (
        detected_ver == target_ver
        or detected_ver.startswith(target_ver + ".")
        or detected_ver.startswith(target_ver)
    )


def resolve_config_path(value: str, base_dir: Path) -> str:
    """A value starting with "./" or "../" is a path relative to the folder of dcc_config.json."""
    if value.startswith(("./", "../", ".\\", "..\\")):
        return os.path.normpath(os.path.join(base_dir, value))
    return value


def build_launch_plan(
    selected: DetectedBinary | None, launch_cfg: dict, current_os: str, base_dir: Path
) -> LaunchPlan | None:
    if not selected:
        return None

    raw_exe = selected.path
    bin_exe = resolve_macos_app_executable(raw_exe) if current_os == "Darwin" else raw_exe
    ver = selected.version

    # args 
    raw_args = launch_cfg.get("args")
    if not raw_args:
        cmd_args = [bin_exe]
    elif isinstance(raw_args, str):
        formatted = (
            raw_args.replace("{exe}", f'"{bin_exe}"')
            .replace("{app}", f'"{raw_exe}"')
            .replace("{version}", ver)
        )
        cmd_args = [
            resolve_config_path(arg, base_dir)
            for arg in shlex.split(formatted, posix=(current_os != "Windows"))
        ]
    else:
        cmd_args = [
            resolve_config_path(str(arg), base_dir)
            .replace("{exe}", bin_exe)
            .replace("{app}", raw_exe)
            .replace("{version}", ver)
            for arg in raw_args
        ]

    # env 
    custom_env = {}
    for k, v in launch_cfg.get("env", {}).items():
        # "{pathsep}" separates the entries of a path list; each entry may be relative
        val_str = os.pathsep.join(
            resolve_config_path(entry, base_dir) for entry in str(v).split("{pathsep}")
        )
        val_str = (
            val_str
            .replace("{exe}", bin_exe)
            .replace("{app}", raw_exe)
            .replace("{version}", ver)
        )
        existing_val = os.environ.get(k, "")
        val_str = val_str.replace(f"{{{k}}}", existing_val).strip(os.pathsep)
        custom_env[k] = val_str

    return LaunchPlan(
        args=cmd_args,
        command_line=subprocess.list2cmdline(cmd_args) if current_os == "Windows" else shlex.join(cmd_args),
        env=custom_env,
        cwd=_resolve_cwd(launch_cfg.get("cwd"), base_dir),
    )


def _resolve_cwd(cwd: str | None, base_dir: Path) -> str | None:
    """cwd is always a path, so any relative one starts at the config folder."""
    if not cwd:
        return None
    return os.path.normpath(os.path.join(base_dir, os.path.expanduser(cwd)))


def resolve_tools(config_path: str | Path) -> dict[str, DccInfo]:
    current_os = platform.system()
    base_dir = Path(config_path).absolute().parent
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    builtin_lookup = {k.lower(): (k, v) for k, v in BUILTIN_TOOL_DEFINITIONS.items()}
    resolved = {}

    for req_name, raw_spec in config.get("tools", {}).items():
        spec = normalize_tool_spec(raw_spec)
        canonical_name, builtin = builtin_lookup.get(req_name.lower(), (req_name, {}))

        candidate_paths = set()
        override_paths = spec["override_paths"]
        is_overridden = override_paths is not None and not (
            isinstance(override_paths, dict) and current_os not in override_paths
        )

        if is_overridden:
            # override
            patterns = extract_override_patterns(spec["override_paths"], current_os)
            for raw_pattern in patterns:
                expanded = os.path.expanduser(os.path.expandvars(raw_pattern))
                if not os.path.isabs(expanded):     # relative to the config folder
                    expanded = os.path.join(glob.escape(str(base_dir)), expanded)
                for matched in glob.glob(expanded):
                    if os.path.exists(matched):
                        candidate_paths.add(os.path.normpath(matched))
        else:
            # usual
            for raw_pattern in builtin.get(current_os, []):
                expanded = os.path.expanduser(os.path.expandvars(raw_pattern))
                for matched in glob.glob(expanded):
                    if os.path.exists(matched):
                        candidate_paths.add(os.path.normpath(matched))

            # PATH search
            for cmd in builtin.get("which", []):
                w = shutil.which(cmd)
                if w:
                    candidate_paths.add(os.path.normpath(w))

            # launcher search
            if canonical_name == "Unreal Engine":
                candidate_paths.update(os.path.normpath(p) for p in get_custom_epic_unreal_paths())
            elif canonical_name == "Unity":
                candidate_paths.update(os.path.normpath(p) for p in get_custom_unity_paths())

        # Nuke
        if canonical_name == "Nuke" and current_os == "Windows":
            candidate_paths = {p for p in candidate_paths if "python" not in os.path.basename(p).lower()}

        # extract version
        candidates_info = []
        for p in sorted(candidate_paths):
            ver = extract_version_from_path(p) or get_binary_version(p, current_os)
            candidates_info.append(DetectedBinary(path=p, version=ver or "unknown"))

        # match spec
        target_ver = spec["version"]
        strict = spec["strict"]
        selected = None
        status = "not_found"

        if candidates_info:
            if not target_ver:
                selected = candidates_info[-1]
                status = "ok (latest)"
            else:
                matched_list = [c for c in candidates_info if version_matches(c.version, target_ver)]
                if matched_list:
                    selected = matched_list[-1]
                    status = "ok (matched)"
                elif not strict:
                    selected = candidates_info[-1]
                    status = f"fallback (wanted {target_ver}, got {selected.version})"
                else:
                    status = f"version_mismatch (wanted {target_ver})"

        launch_plan = build_launch_plan(selected, spec["launch"], current_os, base_dir)

        resolved[canonical_name] = DccInfo(
            name=canonical_name,
            status=status,
            source="config_override" if is_overridden else "builtin",
            target_version=target_ver,
            selected=selected,
            launch=launch_plan,
            all_detected=candidates_info,
        )

    return resolved


def set_override_path(config_path: str | Path, tool_name: str, exec_path: str) -> None:
    """Write the executable of one tool, for the current OS, to dcc_config.json.
    A file inside the config folder is written as a "./" path, any other as it is."""
    config_path = Path(config_path).absolute()
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)
    tools = config["tools"]
    key = next((k for k in tools if k.lower() == tool_name.lower()), tool_name)

    spec = tools.get(key)
    if not isinstance(spec, dict):     # null, or only a version
        spec = {} if spec is None else {"version": str(spec)}
    paths = spec.get("paths")
    if isinstance(paths, list):        # it applied to every OS: keep it for the others
        paths = {name: list(paths) for name in ("Windows", "Darwin", "Linux")}
    elif paths is None:
        paths = {}

    path = Path(exec_path).absolute()
    if path.is_relative_to(config_path.parent):
        stored = "./" + glob.escape(path.relative_to(config_path.parent).as_posix())
    else:
        stored = glob.escape(str(path))     # "paths" are glob patterns
    paths[platform.system()] = [stored]
    spec["paths"] = paths
    tools[key] = spec

    temp_path = config_path.with_name(config_path.name + ".tmp")
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(temp_path, config_path)


def launch_tool(launch_plan: LaunchPlan) -> subprocess.Popen:
    merged_env = os.environ.copy()
    merged_env.update(launch_plan.env)

    return subprocess.Popen(
        launch_plan.args,
        env=merged_env,
        cwd=launch_plan.cwd or None,
    )