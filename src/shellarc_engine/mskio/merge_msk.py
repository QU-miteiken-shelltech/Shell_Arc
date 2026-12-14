from datetime import datetime, timezone

from shellarc_engine.config.read_config import ReadClientConfig
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_msk.mskdf import msk_merge

CONTAINER_CHUNK_SIZE = 48

def resolve_previous_checked(field_name: str) -> int:
    """Resolve the validated previously checked byte offset for a field.

    Reads the ``msk_merge`` record for ``field_name`` from ``client_config.json``
    and validates its timestamp and chunk-aligned ``checked_length``.

    Args:
        field_name: Name of the MSK field being merged or pulled.

    Returns:
        Validated ``checked_length`` byte offset, or ``0`` if no valid record
        exists.
    """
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
    """Merge incoming container and address binaries into a local field.

    Resolves ``previous_checked`` from ``client_config.json`` and, on success,
    records the merge timestamp and the resulting local container length in
    ``client_config.json``.

    Args:
        field_name: Name of the target MSK field.
        incoming_container_bin: Raw incoming container table bytes.
        incoming_address_bin: Raw incoming address table bytes.
        incoming_address_offset_bin: Raw incoming address offset table bytes.

    Returns:
        Result status code returned by ``msk_merge.merge_container_coll``.
    """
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
    container_path = MSKUT_PathSolver().mskfs_msk / f".msk_container_{field_name}"
    ReadClientConfig.write_config_item(
        {
            "last_merged_at": datetime.now(timezone.utc).isoformat(),
            "checked_length": container_path.stat().st_size,
        },
        "msk_merge", field_name
    )
    print(f"[merge_msk] merge record updated: field_name={field_name}")
    return result


def pull_container_coll(field_name: str,
                        incoming_container_bin: bytearray,
                        incoming_address_bin: bytearray,
                        incoming_address_offset_bin: bytearray
                        ) -> int:
    """Pull remote container and address binaries into a local field.

    Resolves ``previous_checked`` from ``client_config.json``, runs
    ``msk_merge.pull_container_coll``, and records the pull timestamp and the
    downloaded remote container length (``len(incoming_container_bin)``) in
    ``client_config.json``. Storing the remote length rather than the local
    post-pull length prevents ``previous_checked`` from running past the remote
    if uploading the extra local rows fails or does not occur.

    After this call, ``MSKUT_OnRamTmpData`` holds the address tables to upload
    (remote rows plus rows only present locally); the caller is responsible for
    uploading them and clearing ``MSKUT_OnRamTmpData.clear_all()``.

    Args:
        field_name: Name of the target MSK field.
        incoming_container_bin: Raw remote container table bytes as downloaded.
        incoming_address_bin: Raw remote address table bytes.
        incoming_address_offset_bin: Raw remote address offset table bytes.

    Returns:
        Result status code returned by ``msk_merge.pull_container_coll``.
    """
    # Decides previous_checked from client_config.json, runs msk_merge.pull_container_coll,
    # and on success records the pull datetime and the checked length there.
    # The checked length is the length of THEIRS (the remote container as downloaded): after the
    # pull, the local container is theirs + rows only ours has, and those extra rows are on the
    # remote only once they are uploaded. Recording the local length would let previous_checked
    # run past the remote when the upload does not happen or fails.
    # After the call, MSKUT_OnRamTmpData holds the address tables to upload (theirs + addresses
    # only ours has). The caller uploads them and clears them (MSKUT_OnRamTmpData.clear_all()).
    previous_checked = resolve_previous_checked(field_name)
    print(f"[merge_msk] previous_checked={previous_checked}")
    result = msk_merge.pull_container_coll(
        field_name=field_name,
        incoming_container_bin=incoming_container_bin,
        incoming_address_bin=incoming_address_bin,
        incoming_address_offset_bin=incoming_address_offset_bin,
        previous_checked=previous_checked
    )
    ReadClientConfig.write_config_item(
        {
            "last_merged_at": datetime.now(timezone.utc).isoformat(),
            "checked_length": len(incoming_container_bin),
        },
        "msk_merge", field_name
    )
    print(f"[merge_msk] pull record updated: field_name={field_name}")
    return result
