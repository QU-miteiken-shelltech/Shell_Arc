from pathlib import Path
from typing import Optional
import time
import shutil

from shellarc_engine.config.io_config import ReadClientConfig, ReadProfileConfig

def remove_missing_files() -> list[str]:
    """Drop non-existent detected and untracked files from the client config.

    Missing tracked files are retained in the configuration and returned so the
    caller can warn about them.

    Returns:
        List of missing file paths that remain under ``"tracking"``.
    """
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
    """Scan the mounted directory for new, modified, and missing managed files.

    Lists the mounted directory before mutating config so an unreachable directory
    raises before entries are removed.

    Returns:
        Dictionary with ``"detected"``, ``"edited"``, and ``"missing"`` lists
        of file path strings.
    """
    # list the directory first: if it is unreachable, this raises before anything is removed from the config
    mounted_files = list(ReadClientConfig.get_mounted_dir().iterdir())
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
    """Return managed files partitioned into tracking, detected, and untracked.

    Each file appears in at most one category with precedence ``tracking`` >
    ``untracked`` > ``detected``, deduplicating older configs that may list a
    file in multiple places.

    Returns:
        Dictionary with ``"tracking"`` (dict), ``"detected"`` (list), and
        ``"untracked"`` (list) entries.
    """
    info = ReadClientConfig.get_config_item("managed_files")
    tracking = info.get("tracking", {})
    untracked = [f for f in dict.fromkeys(info.get("untracked", [])) if f not in tracking]
    detected = [f for f in dict.fromkeys(info.get("detected", []))
                if f not in tracking and f not in untracked]
    return {"tracking": tracking, "detected": detected, "untracked": untracked}

def update_scanned_time():
    """Update the ``last_scanned`` timestamp for every tracked file to now."""
    managed_files_info = ReadClientConfig.get_config_item("managed_files")
    for tracking_file in managed_files_info["tracking"]:
        ReadClientConfig.write_config_item(str(time.time()), "managed_files", "tracking", tracking_file, "last_scanned")

def get_tag_info(file_path: Optional[str | Path]=None) -> Optional[dict[str, str]]:
    """Retrieve custom tag definitions configured for a tracked file.

    Args:
        file_path: Path string identifying the tracked file.

    Returns:
        Dictionary mapping tag titles to their metadata, or an empty dict if
        unset.
    """
    tag_info = ReadProfileConfig.get_config_item("custom_tags")
    if file_path is not None:
        if not isinstance(file_path, str):
            file_path = str(file_path)
        specific_tag_info = ReadClientConfig.get_config_item("managed_files", "tracking", file_path, "custom_tags")
        for tag_name, tag in specific_tag_info.items():
            tag_info[tag_name] = tag
    return tag_info

def write_tag_info(
        file_path: Optional[str], 
        new_tag_title: str, 
        new_tag_expression: str,
        new_tag_basecolor: str,
        as_common: bool=False):
    """Save or update a custom tag definition for a tracked file.

    Args:
        file_path: Path string identifying the tracked file.
        new_tag_title: Name of the custom tag.
        new_tag_expression: Expression string associated with the tag.
        new_tag_basecolor: Base color string associated with the tag.
    """
    new_tag_info = {
        "expression" : new_tag_expression,
        "base_color" : new_tag_basecolor
    }
    if as_common:
        ReadProfileConfig.write_config_item(
            new_tag_info,
            "custom_tags", new_tag_title
        )
    else:
        ReadClientConfig.write_config_item(
            new_tag_info,
            "managed_files", "tracking", file_path, "custom_tags", new_tag_title
        )

def delete_tag_info(file_path: Optional[str], tag_title: str):
    """Delete a custom tag definition from a tracked file if present.

    Args:
        file_path: Path string identifying the tracked file.
        tag_title: Name of the custom tag to remove.
    """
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
    """Find whether a container index is already affiliated with a tracked file.

    Args:
        container_index: Container identifier to search for.
        extra_source: Optional additional mapping of file paths to metadata
            dicts containing ``"affiliation"`` keys to check after config.

    Returns:
        The matching file path string if found, or ``None`` otherwise.
    """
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
    """Move files across ``tracking``, ``detected``, ``untracked``, or remove them.

    Each file is kept in only one category. When a file is tracked with a
    non-empty affiliation, any file previously bound to that container
    affiliation is moved back to ``detected``.

    Args:
        info: Status update dict with optional keys ``"tracked"``
            (``{filepath: {"affiliation": str}}``), ``"untracked"`` (list of
            paths), ``"detected"`` (list of paths), and ``"remove"`` (list of
            paths).
    """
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
    """Copy a file into the configured mounted directory preserving metadata.

    Args:
        src_filepath: Path to the source file to copy.
    """
    shutil.copy2(src=src_filepath, dst=ReadClientConfig.get_mounted_dir())


    