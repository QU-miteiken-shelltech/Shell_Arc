import os
import shutil
from typing import Literal
from collections import defaultdict

from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_msk.mskut.on_ram_data import MSKUT_OnRamData, MSKUT_OnRamMmap, MSKUT_OnRamTmpData
from shellarc_msk.mskdf.diff_solver import MSKDF_DiffSolver
from shellarc_msk.mskob.adress_obj import MSK_Address
from shellarc_msk.mskob.entity_obj import MSK_Entity
from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection


def pull_container_coll(field_name: str,
                        incoming_container_bin: bytearray,
                        incoming_address_bin: bytearray,
                        incoming_address_offset_bin: bytearray,
                        previous_checked: int
                        ) -> int:
    """Pull remote container and address tables into the local collection.

    Backs up the local container and address files, swaps `incoming_container_bin`
    in as the local container, registers incoming addresses, and appends local-only
    excessive entities back into the collection. `MSKUT_OnRamTmpData` is set to
    the incoming address tables plus any local-only addresses to upload, and is
    left populated for the caller to upload and clear via
    `MSKUT_OnRamTmpData.clear_all()` (including on failure).

    Args:
        field_name: Name of the container collection field to pull.
        incoming_container_bin: Remote (`theirs`) container binary payload.
        incoming_address_bin: Remote (`theirs`) address binary table.
        incoming_address_offset_bin: Remote (`theirs`) address offset table.
        previous_checked: Byte offset up to which both sides were last synced.

    Returns:
        `0` if differences were found and merged, or `1` if no differences exist.
    """
    # return 0: have diff / 1: no diff
    # MSKUT_OnRamTmpData: set here to theirs address tables, and after the pull it holds
    # theirs + the addresses only ours has (the address tables to upload). It is NOT cleared here:
    # the caller uploads it and then calls MSKUT_OnRamTmpData.clear_all() (also on failure).
    print(f"[msk_merge] start: field_name={field_name}")
    mskfs_pathsolver = MSKUT_PathSolver()
    backup_dir = mskfs_pathsolver.mskfs_backup
    print("[msk_merge] creating backups")
    container_path = mskfs_pathsolver.mskfs_msk / f".msk_container_{field_name}"
    adress_path = mskfs_pathsolver.mskfs_msk / ".msk_adress"
    adress_offset_path = mskfs_pathsolver.mskfs_msk / ".msk_adress_offset"
    for src_file in [container_path, adress_path, adress_offset_path]:
           shutil.copy2(src=src_file, dst=backup_dir)
    print("[msk_merge] backups created")

    print("[msk_merge] swapping theirs in as the local container")
    ours_container_bin = bytearray(MSKUT_OnRamMmap.container_bins[field_name])
    tmp_path = container_path.with_name(container_path.name + ".merging")
    tmp_path.write_bytes(bytes(incoming_container_bin))
    os.replace(tmp_path, container_path)
    MSKUT_OnRamData.container_index_table.clear()  # row numbers belong to the old file
    old_map = MSKUT_OnRamMmap.container_bins.pop(field_name, None)
    if hasattr(old_map, "close"):
        try:
            old_map.close()
        except BufferError as e:
            print(f"[msk_merge] old mmap left open: {e}")
    MSKUT_OnRamMmap.register(field_name=field_name, filepath=container_path)
    print("[msk_merge] swapped")

    container_bin_diff_solver = MSKDF_DiffSolver(
        ours=ours_container_bin,
        theirs=incoming_container_bin,
        previous_checked=previous_checked,
        chunk_size=48
    )
    # set before the identity check: with no difference, theirs tables are still what is uploaded
    MSKUT_OnRamTmpData.adress_bin = incoming_address_bin
    MSKUT_OnRamTmpData.adress_offset_bin = incoming_address_offset_bin

    print("[msk_merge] checking for differences")
    if container_bin_diff_solver.identity_diff():
        print("[msk_merge] no differences found")
        return 1

    print("[msk_merge] calculating parallel differences")
    parallel_diffs = container_bin_diff_solver.parallel_diff(
        ignore_exceeding="both"
    )
    print(f"[msk_merge] parallel differences found: {len(parallel_diffs)}")
    parallel_diff_entities = [
        MSK_Entity(entity_chunk=b[1], on_ram_data_cls=MSKUT_OnRamTmpData) 
        for b in parallel_diffs
    ]
    print("[msk_merge] calculating excessive differences")

    def conflict_solver(
            bytes_dict: dict[Literal["ours", "theirs"], list[bytes]]
        ) -> dict[Literal["ours", "theirs"], list[bytes]]:
        theirs_prefices = [b[: 32] for b in bytes_dict["theirs"]]
        rtn = { "theirs" : bytes_dict["theirs"], "ours" : [] }
        for b in bytes_dict["ours"]:
             if b[: 32] not in theirs_prefices:
                  rtn["ours"].append(b)
        return rtn
    excessive_diffs = container_bin_diff_solver.excessive_diff(
        exceeding="both",
        conflict_solver=conflict_solver
    )
    print(f"[msk_merge] excessive differences found: {len(excessive_diffs)}")
    excessive_diff_entities_ours = [
        MSK_Entity(entity_chunk=b) 
        for b in excessive_diffs["ours"]
    ]
    excessive_diff_entities_theirs = [
        MSK_Entity(entity_chunk=b, on_ram_data_cls=MSKUT_OnRamTmpData) 
        for b in excessive_diffs["theirs"]
    ]

    diff_entities_theirs = parallel_diff_entities + excessive_diff_entities_theirs
    coll = MSK_ContainerCollection(field_name=field_name)
    for entity in diff_entities_theirs:
        new_address = MSK_Address(
            adress_type=entity.address.type,
            adress_value=entity.address.value
        )
    for entity in excessive_diff_entities_ours:
        coll.write_entity(
            container_index=entity.container_index,
            prop=entity.prop,
            adress=entity.address,
            do_override=True
        )
        MSK_Address(
            adress_type=entity.address.type,
            adress_value=entity.address.value,
            on_ram_data_cls=MSKUT_OnRamTmpData
        )
    print("[msk_merge] merge complete (temporary data left for the caller to upload and clear)")
    return 0







def merge_container_coll(field_name: str,
                         incoming_container_bin: bytearray,
                         incoming_address_bin: bytearray,
                         incoming_address_offset_bin: bytearray,
                         previous_checked: int
                         ) -> int:
    """Merge an incoming container collection into the local field state.

    Backs up local container and address files, swaps `incoming_container_bin`
    in as the local container, diffs against the previous local binary, applies
    local parallel diffs and non-conflicting incoming excessive entities, and
    clears `MSKUT_OnRamTmpData` when finished.

    Args:
        field_name: Name of the container collection field to merge.
        incoming_container_bin: Incoming (`theirs`) container binary payload.
        incoming_address_bin: Incoming (`theirs`) address binary table.
        incoming_address_offset_bin: Incoming (`theirs`) address offset table.
        previous_checked: Byte offset up to which both sides were last synced.

    Returns:
        `0` if differences were found and merged, or `1` if no differences exist.
    """
    # return 0: have diff / 1: no diff
    print(f"[msk_merge] start: field_name={field_name}")
    mskfs_pathsolver = MSKUT_PathSolver()
    backup_dir = mskfs_pathsolver.mskfs_backup
    print("[msk_merge] creating backups")
    container_path = mskfs_pathsolver.mskfs_msk / f".msk_container_{field_name}"
    adress_path = mskfs_pathsolver.mskfs_msk / ".msk_adress"
    adress_offset_path = mskfs_pathsolver.mskfs_msk / ".msk_adress_offset"
    for src_file in [container_path, adress_path, adress_offset_path]:
           shutil.copy2(src=src_file, dst=backup_dir)
    print("[msk_merge] backups created")

    print("[msk_merge] swapping theirs in as the local container")
    ours_container_bin = bytearray(MSKUT_OnRamMmap.container_bins[field_name])
    # write aside then rename: the old mmap keeps seeing the old file (no SIGBUS)
    tmp_path = container_path.with_name(container_path.name + ".merging")
    tmp_path.write_bytes(bytes(incoming_container_bin))
    os.replace(tmp_path, container_path)
    MSKUT_OnRamData.container_index_table.clear()  # row numbers belong to the old file
    old_map = MSKUT_OnRamMmap.container_bins.pop(field_name, None)
    if hasattr(old_map, "close"):
        try:
            old_map.close()
        except BufferError as e:
            print(f"[msk_merge] old mmap left open: {e}")
    MSKUT_OnRamMmap.register(field_name=field_name, filepath=container_path)
    print("[msk_merge] swapped")

    container_bin_diff_solver = MSKDF_DiffSolver(
        ours=ours_container_bin,
        theirs=incoming_container_bin,
        previous_checked=previous_checked,
        chunk_size=48
    )
    print("[msk_merge] checking for differences")
    if container_bin_diff_solver.identity_diff():
        print("[msk_merge] no differences found")
        return 1
    
    MSKUT_OnRamTmpData.adress_bin = incoming_address_bin
    MSKUT_OnRamTmpData.adress_offset_bin = incoming_address_offset_bin
    print("[msk_merge] calculating parallel differences")
    parallel_diffs = container_bin_diff_solver.parallel_diff(
        ignore_exceeding="both"
    )
    print(f"[msk_merge] parallel differences found: {len(parallel_diffs)}")
    parallel_diff_entities = [
        MSK_Entity(entity_chunk=b[0], on_ram_data_cls=MSKUT_OnRamTmpData) 
        for b in parallel_diffs
    ]
    print("[msk_merge] calculating excessive differences")

    def conflict_solver(bytes_dict: dict[Literal["ours", "theirs"], list[bytes]]):
        ours_prefices = [b[: 32] for b in bytes_dict["ours"]]
        rtn = bytes_dict["ours"]
        for b in bytes_dict["theirs"]:
             if b[: 32] not in ours_prefices:
                  rtn.append(b)
        return rtn
    excessive_diffs = container_bin_diff_solver.excessive_diff(
        exceeding="both",
        conflict_solver=conflict_solver
    )
    print(f"[msk_merge] excessive differences found: {len(excessive_diffs)}")
    excessive_diff_entities = [
        MSK_Entity(entity_chunk=b, on_ram_data_cls=MSKUT_OnRamTmpData) 
        for b in excessive_diffs
    ]
    diff_entities = parallel_diff_entities + excessive_diff_entities
    print(f"[msk_merge] applying entity differences: {len(diff_entities)}")
    coll = MSK_ContainerCollection(field_name=field_name)
    for entity in diff_entities:
        entity_container_index = entity.container_index
        entity_value = entity.address.value
        entity_type = entity.address.type
        entity_prop = entity.prop
        new_address = MSK_Address(
            adress_type=entity_type,
            adress_value=entity_value
        )
        coll.write_entity(
            container_index=entity_container_index,
            prop=entity_prop,
            adress=new_address,
            do_override=True
        )
    print("[msk_merge] clearing temporary data")
    MSKUT_OnRamTmpData.clear_all()
    print("[msk_merge] merge complete")
    return 0
