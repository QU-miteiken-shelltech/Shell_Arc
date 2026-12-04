from datetime import datetime, timezone

from shellarc_engine.config.read_config import ReadClientConfig
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_msk.mskdf import msk_merge

CONTAINER_CHUNK_SIZE = 48

def resolve_previous_checked(field_name: str) -> int:
    record = ReadClientConfig.get_config_item("msk_merge", field_name)
    if not isinstance(record, dict) or not record:
        return 0
    try:
        datetime.fromisoformat(record["last_merged_at"])
        checked_length = int(record["checked_length"])
    except (KeyError, TypeError, ValueError):
        return 0
    if checked_length < 0 or checked_length % CONTAINER_CHUNK_SIZE != 0:
        return 0
    return checked_length


def merge_container_coll(field_name: str,
                         incoming_container_bin: bytearray,
                         incoming_address_bin: bytearray,
                         incoming_address_offset_bin: bytearray
                         ) -> int:
    # Decides previous_checked from client_config.json, and on success records
    # the merge datetime and the merged container length there.
    previous_checked = resolve_previous_checked(field_name)
    print(f"[merge_msk] previous_checked={previous_checked}")
    result = msk_merge.merge_container_coll(
        field_name=field_name,
        incoming_container_bin=incoming_container_bin,
        incoming_address_bin=incoming_address_bin,
        incoming_address_offset_bin=incoming_address_offset_bin,
        previous_checked=previous_checked
    )
    container_path = MSKUT_PathSolver().mskfs_space / f".msk_container_{field_name}"
    ReadClientConfig.write_config_item(
        {
            "last_merged_at": datetime.now(timezone.utc).isoformat(),
            "checked_length": container_path.stat().st_size,
        },
        "msk_merge", field_name
    )
    print(f"[merge_msk] merge record updated: field_name={field_name}")
    return result
