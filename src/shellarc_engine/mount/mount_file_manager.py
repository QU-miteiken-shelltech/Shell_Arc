from pathlib import Path
from typing import Optional
import time
import shutil

from shellarc_engine.config.read_config import ReadClientConfig

mounted_dir = ReadClientConfig.get_mounted_dir()

def remove_missing_files() -> list[str]:
    """Drop detected / untracked files which no longer exist from the config.
    Missing tracking files are kept in the config and returned so the caller can warn about them."""
    managed_files_info = ReadClientConfig.get_config_item("managed_files")
    unrecorded_files = [
        f
        for key in ("detected", "untracked")
        for f in managed_files_info.get(key, [])
        if not Path(f).exists()
    ]
    missing_tracking_files = [f for f in managed_files_info.get("tracking", {}) if not Path(f).exists()]
    if unrecorded_files:
        write_file_status(info={"remove": unrecorded_files})
    return missing_tracking_files

def scan_mounted_dir() -> dict:
    # list the directory first: if it is unreachable, this raises before anything is removed from the config
    mounted_files = list(mounted_dir.iterdir())
    missing_files = remove_missing_files()
    rtn = {
        "detected" : get_mount_file_info()["detected"],
        "edited" : [],
        "missing" : missing_files
    }
    tracking_files = [f for f in ReadClientConfig.get_config_item("managed_files", "tracking")]
    recorded_files = (tracking_files + ReadClientConfig.get_config_item("managed_files", "untracked"))
    for f in mounted_files:
        path_f = Path(f)
        if str(path_f) in rtn["detected"]:
            continue
        if path_f.is_dir() or path_f.name.startswith("."):
            continue
        if str(path_f) not in recorded_files:
            rtn["detected"].append(str(path_f))
        elif (str(path_f) in tracking_files and 
              path_f.stat().st_mtime > float(ReadClientConfig.get_config_item("managed_files", "tracking", str(path_f), "last_scanned"))):
            rtn["edited"].append(str(path_f))
    return rtn

def get_mount_file_info() -> dict:
    """The managed files. A file is listed in one place only: tracking, then untracked,
    then detected (a config saved by an older version may hold it in more than one)."""
    info = ReadClientConfig.get_config_item("managed_files")
    tracking = info.get("tracking", {})
    untracked = [f for f in dict.fromkeys(info.get("untracked", [])) if f not in tracking]
    detected = [f for f in dict.fromkeys(info.get("detected", []))
                if f not in tracking and f not in untracked]
    return {"tracking": tracking, "detected": detected, "untracked": untracked}

def update_scanned_time():
    managed_files_info = ReadClientConfig.get_config_item("managed_files")
    for tracking_file in managed_files_info["tracking"]:
        ReadClientConfig.write_config_item(str(time.time()), "managed_files", "tracking", tracking_file, "last_scanned")

def get_tag_info(file_path) -> Optional[dict[str, str]]:
    tag_info = ReadClientConfig.get_config_item("managed_files", "tracking", file_path, "custom_tags")
    return tag_info

def write_tag_info(
        file_path: str, 
        new_tag_title: str, 
        new_tag_expression: str,
        new_tag_basecolor: str):
    ReadClientConfig.write_config_item(
        {
            "expression" : new_tag_expression,
            "base_color" : new_tag_basecolor
        },
        "managed_files", "tracking", file_path, "custom_tags", new_tag_title
    )

def delete_tag_info(file_path: str, tag_title: str):
    current_tag_info = get_tag_info(file_path=file_path)
    if tag_title in current_tag_info:
        del current_tag_info[tag_title]
    ReadClientConfig.write_config_item(
        current_tag_info,
        "managed_files", "tracking", file_path, "custom_tags"
    )

def check_container_duplication(
        container_index: str,
        extra_source: Optional[dict]=None
        ) -> str | None:
    managed_files_info = ReadClientConfig.get_config_item("managed_files")
    current_tracking_files = managed_files_info["tracking"]
    for file_path, file_info in current_tracking_files.items():
        if file_info.get("affiliation") == container_index:
            return file_path
    if extra_source is not None:
        for file_path, file_info in extra_source.items():
            if file_info.get("affiliation") == container_index:
                return file_path
    return None

def write_file_status(info: dict):
    """Move files between tracking / detected / untracked (a file is in one of them only).
    info: {"tracked": {filepath : {"affiliation": ""}}, "untracked": [], "detected": [], "remove": []}"""
    managed_files_info = get_mount_file_info()
    tracking = managed_files_info["tracking"] # dict[filepath : {affiliation: "", last_scanned: ""}]
    detected = managed_files_info["detected"]
    untracked = managed_files_info["untracked"]

    def take_out(file_path: str) -> dict:
        """Remove the file from wherever it is. Returns its tracking record, if it had one."""
        for file_list in (detected, untracked):
            if file_path in file_list:
                file_list.remove(file_path)
        return tracking.pop(file_path, {})

    for tracked_file, tracked_file_info in info.get("tracked", {}).items():
        record = take_out(tracked_file)
        affiliation = str(tracked_file_info.get("affiliation", ""))
        # a container has one file: the one it had before goes back to detected
        if affiliation:
            previous_files = [f for f, v in tracking.items() if v.get("affiliation") == affiliation]
            for previous_file in previous_files:
                take_out(previous_file)
                detected.append(previous_file)
        record["affiliation"] = affiliation
        record["last_scanned"] = str(time.time())
        tracking[tracked_file] = record

    for untracked_file in info.get("untracked", []):
        take_out(untracked_file)
        untracked.append(untracked_file)

    for detected_file in info.get("detected", []):
        take_out(detected_file)
        detected.append(detected_file)

    for remove_file in info.get("remove", []):
        take_out(remove_file)

    ReadClientConfig.write_config_item(managed_files_info, "managed_files")

def copy_to_mount(src_filepath: str):
    shutil.copy2(src=src_filepath, dst=mounted_dir)


    