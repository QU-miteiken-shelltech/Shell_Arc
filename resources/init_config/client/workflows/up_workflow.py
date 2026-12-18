"""Upload: put the file to the storage, then record person / file name / progress in MSK.

Self-contained: this file can be carried and registered on its own.
"""
from __future__ import annotations

import base64
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from shellarc_engine.config.read_config import ReadClientConfig, ReadProfileConfig
from shellarc_engine.mskio import merge_msk
from shellarc_engine.transfer.durable_lock import LockRemote
from shellarc_engine.transfer.file_transfer import FileTransfer
from shellarc_engine.transfer.transfer_base import RemoteKeyPrefix
from shellarc_engine.transfer.transfer_utils import TransferUtils
from shellarc_msk.mskob.address_obj import MSK_Address, resolve_address_files
from shellarc_msk.mskob.container_obj import MSK_Container
from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskut.on_ram_data import MSKUT_OnRamData, MSKUT_OnRamMmap, MSKUT_OnRamTmpData
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_engine.mskio import write_msk

# read by ShellArc to make the buttons of this script (must stay a literal)
SHELLARC_WORKFLOW_CONFIG = [{"display_name": "Up", "action_func": "up_workflow", "order": 0}]

# The lock lives 65 s (DurableLock.acquire_lock). Upload only when this much of it is left.
LOCK_MARGIN_MS = 20_000


class WorkflowError(Exception):
    pass


# ----------------------------------------------------------------------------------------------
# config
# ----------------------------------------------------------------------------------------------
def user_name() -> str:
    name = ReadClientConfig.get_config_item("user_name")
    if not isinstance(name, str) or not name:
        raise WorkflowError("'user_name' is not set in client_config.json")
    return name


def indicator_property(key: str) -> MSK_Property:
    index = ReadProfileConfig.get_config_item("indicators_settings", key)
    if not isinstance(index, str) or not index:
        raise WorkflowError(f"'indicators_settings.{key}' is not set in profile_config.json")
    return MSK_Property(prop_index=MSK_HexIndex(value=index))


# ----------------------------------------------------------------------------------------------
# containers
# ----------------------------------------------------------------------------------------------
def fresh_container(container: MSK_Container) -> MSK_Container:
    """The same container read again from the current files.
    A container object made before a merge or a write still looks at the old data."""
    return MSK_Container(field_name=container.field_name, container_index=container.container_index)


def read_value(container: MSK_Container, key: str) -> Optional[str]:
    return fresh_container(container).request_entity(indicator_property(key)).address.value


# ----------------------------------------------------------------------------------------------
# storage file names: <cut>_<work>_<person>_<yymmddHHMMSS>.<ext>, non-ASCII parts as B64...
# ----------------------------------------------------------------------------------------------
def _encode(text: str) -> str:
    # "B64" text is encoded too, so that decoding gives it back unchanged
    if text.isascii() and not text.startswith("B64"):
        return text
    return "B64" + base64.b64encode(text.encode("utf-8"), altchars=b"-~").decode("ascii")


def storage_name(cut_num: str, work: str, person: str, suffix: str) -> str:
    stamp = datetime.now().strftime("%y%m%d%H%M%S")
    return f"{_encode(cut_num)}_{_encode(work)}_{_encode(person)}_{stamp}.{suffix.lstrip('.')}"


# ----------------------------------------------------------------------------------------------
# sync: lock -> download -> pull -> write -> upload (container + tmp address tables) -> unlock
# ----------------------------------------------------------------------------------------------
def data_files(field_name: str) -> list[str]:
    # upload order: the address table first, the container that refers to it last
    return [".msk_adress", ".msk_adress_offset", f".msk_container_{field_name}"]


def _local_path(name: str) -> Path:
    """Local file of a data name. R2 keeps the legacy names (`.msk_adress`), so the address
    tables map to the names this workspace uses (see resolve_address_files)."""
    msk_dir = MSKUT_PathSolver().mskfs_msk
    if name in (".msk_adress", ".msk_address"):
        return resolve_address_files(msk_dir)[0]
    if name in (".msk_adress_offset", ".msk_address_offset"):
        return resolve_address_files(msk_dir)[1]
    return msk_dir / name


def _read_local(name: str) -> bytes:
    """Current content of a local data file; empty when the workspace does not have it yet."""
    path = _local_path(name)
    return path.read_bytes() if path.exists() else b""


def _reload_msk(field_name: str) -> None:
    """Drop what MSK holds in RAM after the files were put back."""
    MSKUT_OnRamData.address_bin = None
    MSKUT_OnRamData.address_offset_bin = None
    MSKUT_OnRamData.container_index_table.clear()
    MSKUT_OnRamMmap.register(
        field_name=field_name,
        filepath=MSKUT_PathSolver().mskfs_msk / f".msk_container_{field_name}"
    )


def _addresses_in_written_rows(before: bytes, after: bytes) -> list[MSK_HexIndex]:
    """Address indexes held by the container rows that the writes added or changed
    (48-byte rows: container 16 + property 16 + address 16)."""
    null = MSK_HexIndex(value=None)
    found: list[MSK_HexIndex] = []
    for start in range(0, len(after) - len(after) % 48, 48):
        row = after[start : start + 48]
        if before[start : start + 48] == row:
            continue
        index = MSK_HexIndex.from_bytes(row[32:48])
        if index != null and index not in found:
            found.append(index)
    return found


def _add_to_upload_tables(indexes: list[MSK_HexIndex]) -> None:
    """Copy addresses from the local tables into the tables to upload (MSKUT_OnRamTmpData:
    theirs + the addresses only ours has). In memory only; addresses already there are kept."""
    for index in indexes:
        local = MSK_Address(address_index=index)
        if local.type is None or local.value is None:
            raise WorkflowError(f"Written address {index} is not in the local address table")
        MSK_Address(address_type=local.type, address_value=local.value,
                    on_ram_data_cls=MSKUT_OnRamTmpData)


def sync_data(field_name: str, writing: Callable[[], None]) -> None:
    """One transaction under the remote lock, always in this order: pull -> write -> upload.

    Uploaded: the local container (remote + rows only ours has + the writes), and as the address
    tables, MSKUT_OnRamTmpData (the remote tables + addresses only ours has, filled by the pull, plus
    the addresses the writes use). The local address tables are not uploaded: they lack addresses
    the others added for other fields.
    The upload happens even when `writing` changes nothing. If writing or uploading fails, the
    local files go back to the merged state (before the writes), and the error is raised again.
    MSKUT_OnRamTmpData is cleared here when the transaction ends, whether it succeeded or not."""
    if not TransferUtils.check_url_connection():
        raise WorkflowError("Internet not connected")

    paths = MSKUT_PathSolver()
    container_name = f".msk_container_{field_name}"
    with LockRemote() as lock:
        if lock.token is None:
            raise WorkflowError("Remote is locked by someone else. Try again later")
        transfer = FileTransfer()

        incoming: dict[str, bytearray] = {}
        for name in data_files(field_name):
            destination = paths.mskfs_tmp_ / name
            transfer.download_file(
                r2_key_prefix=RemoteKeyPrefix.DATA_BINARY,
                r2_filename=name.lstrip("."),
                local_destination_path=destination
            )
            incoming[name] = bytearray(destination.read_bytes())

        try:
            MSK_ContainerCollection(field_name=field_name)      # the pull reads the mapped container
            print(f"[workflow] pull: field_name={field_name}")
            merge_msk.pull_container_coll(           # decides and records previous_checked itself
                field_name=field_name,
                incoming_container_bin=incoming[container_name],
                incoming_address_bin=incoming[".msk_adress"],
                incoming_address_offset_bin=incoming[".msk_adress_offset"]
            )
            if MSKUT_OnRamTmpData.address_bin is None or MSKUT_OnRamTmpData.address_offset_bin is None:
                raise WorkflowError("The pull left no address tables to upload")

            before = {name: _read_local(name) for name in data_files(field_name)}
            try:
                writing()
                written = _local_path(container_name).read_bytes()
                _add_to_upload_tables(_addresses_in_written_rows(before[container_name], written))
                if not (lock.durable_locker.match_token(token=lock.token) and
                        lock.durable_locker.query_lock_info().get("remainingMs", 0.0) > LOCK_MARGIN_MS):
                    raise WorkflowError("The remote lock is about to expire; the update was not sent")

                upload_paths = {
                    ".msk_adress": paths.mskfs_tmp_ / ".msk_adress",
                    ".msk_adress_offset": paths.mskfs_tmp_ / ".msk_adress_offset",
                    container_name: _local_path(container_name),
                }
                upload_paths[".msk_adress"].write_bytes(bytes(MSKUT_OnRamTmpData.address_bin))
                upload_paths[".msk_adress_offset"].write_bytes(bytes(MSKUT_OnRamTmpData.address_offset_bin))
                for name in data_files(field_name):
                    transfer.upload_file(
                        local_file_path=upload_paths[name],
                        r2_key_prefix=RemoteKeyPrefix.DATA_BINARY,
                        r2_filename=name.lstrip(".")
                    )
                print("[workflow] uploaded")
            except BaseException as e:
                print(f"[workflow] write/upload failed, restoring local data: {e!r}")
                for name, content in before.items():
                    _local_path(name).write_bytes(content)
                _reload_msk(field_name)
                raise
        finally:
            MSKUT_OnRamTmpData.clear_all()


# ----------------------------------------------------------------------------------------------
# workflow
# ----------------------------------------------------------------------------------------------
PROGRESS_SUBMITTED = 2


def up_workflow(affiliated_container: MSK_Container, local_file_path: str | Path) -> None:
    path = Path(local_file_path)
    if not path.is_file():
        raise WorkflowError(f"File to upload ({path}) does not exist")
    field_name = affiliated_container.field_name
    me = user_name()

    cut_num = read_value(affiliated_container, "cut_num")
    work = read_value(affiliated_container, "work")
    if cut_num is None or work is None:
        raise WorkflowError("'cut_num' and 'work' must be set to name the stored file")
    stored = storage_name(cut_num=cut_num, work=work, person=me, suffix=path.suffix)

    # The file goes up first and outside the lock (a large file would outlive the 65 s lock).
    # MSK points at it only after it is there.
    print(f"[up_workflow] uploading {path} as {stored}")
    FileTransfer().upload_file(
        local_file_path=path,
        r2_key_prefix=RemoteKeyPrefix.PROJECT_FILE,
        r2_filename=stored
    )

    def write_on_pulled() -> None:
        # a fresh container for each write: the one given was read before the merge
        write_msk.update_info(
            prop=indicator_property("person"),
            new_value=me,
            container=fresh_container(affiliated_container)
        )
        write_msk.update_info(
            prop=indicator_property("file"),
            new_value=stored,
            container=fresh_container(affiliated_container)
        )
        write_msk.proceed_info(
            prop=indicator_property("progress"),
            proceed_step=PROGRESS_SUBMITTED,
            is_absolute_step=True,
            container=fresh_container(affiliated_container)
        )

    sync_data(field_name=field_name, writing=write_on_pulled)
