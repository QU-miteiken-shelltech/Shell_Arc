import mmap
import os
import atexit
from typing import Optional

from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex

class MSKUT_OnRamData:
    # True: the tables live only in memory. MSK objects using this class never read them from
    # the local files and never write them back (see MSK_Address).
    on_memory_only : bool = False
    # address / property / type are append-only: kept as bytearray so that += does not copy
    address_bin : Optional[bytearray] = None
    address_offset_bin : Optional[bytearray] = None
    field_bin : Optional[bytes] = None
    field_offset_bin : Optional[bytes] = None
    property_bin : Optional[bytearray] = None
    property_offset_bin : Optional[bytearray] = None
    type_bin : Optional[bytearray] = None
    type_offset_bin : Optional[bytearray] = None
    veraddress_bin: Optional[bytearray] = None
    # container index -> row numbers (48-byte rows) in that container's file
    container_index_table : dict[MSK_HexIndex, list[int]] = {}


class MSKUT_OnRamTmpData:
    # Holds the tables of the other side (theirs) during a pull. They are not the local files:
    # they are set by the caller, changed in memory only, and never written to the local files.
    on_memory_only : bool = True
    address_bin : Optional[bytearray] = None
    address_offset_bin : Optional[bytearray] = None
    field_bin : Optional[bytes] = None
    field_offset_bin : Optional[bytes] = None
    property_bin : Optional[bytearray] = None
    property_offset_bin : Optional[bytearray] = None
    type_bin : Optional[bytearray] = None
    type_offset_bin : Optional[bytearray] = None
    veraddress_bin: Optional[bytearray] = None
    container_index_table : dict[MSK_HexIndex, list[int]] = {}

    @classmethod
    def clear_all(cls) -> None:
        """Reset all temporary in-memory binary tables and index mappings."""
        cls.address_bin = None
        cls.address_offset_bin = None
        cls.field_bin = None
        cls.field_offset_bin = None
        cls.property_bin = None
        cls.property_offset_bin = None
        cls.type_bin = None
        cls.type_offset_bin = None
        cls.veraddress_bin = None
        cls.container_index_table = {}


class MSKUT_OnRamMmap:
    container_bins: Optional[dict[str, mmap.mmap]] = None

    @classmethod
    def register(cls, field_name: str, filepath: str):
        """Register a memory-mapped view of a container binary file for `field_name`.

        Stores an empty `b""` placeholder when the target file has zero length,
        and registers `cls._close_all` with `atexit` on the first registration.

        Args:
            field_name: Name of the field whose container binary is being mapped.
            filepath: Filesystem path to the container binary file.

        Raises:
            Exception: Re-raises any error encountered while inspecting, opening,
                or memory-mapping `filepath`.
        """
        if cls.container_bins is None:
            cls.container_bins = {}
            atexit.register(cls._close_all)
        try:
            # mmap cannot map an empty file: keep b"" until the first entity is appended
            if os.path.getsize(filepath) == 0:
                cls.container_bins[field_name] = b""
                return
            f = open(filepath, "r+b")
            cls.container_bins[field_name] = mmap.mmap(f.fileno(), 0)
        except Exception as e:
            print(f"'{field_name}' mmap register failed: {e}")
            raise

    @classmethod
    def _close_all(cls):
        if cls.container_bins:
            for name, mm in cls.container_bins.items():
                try:
                    if not hasattr(mm, "close"):  # b"" placeholder of an empty file
                        continue
                    mm.close()
                    print(f"'{name}' mmap closed")
                except Exception as e:
                    print(f"'{name}' gives an error upon closing: {e}")
            cls.container_bins = None