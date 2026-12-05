import struct
import hashlib
from typing import Optional

from shellarc_msk.mskut.on_ram_data import MSKUT_OnRamData
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.type_obj import MSK_Type 
from shellarc_msk.mskcc.msk_objcache import mskcc_object_cache
from shellarc_msk.mskex.msk_objerror import (
    MSKObject_FormatError, MSKObject_NoneCreationError, MSKObject_ExistenceError
)

class MSK_Address:
    def __init__(self,
                 adress_index: MSK_HexIndex | None=None,
                 adress_type: MSK_Type | None=None,
                 adress_value: str | None=None,
                 on_ram_data_cls=MSKUT_OnRamData
                 ) -> None:
        self.on_ram_data_cls = on_ram_data_cls
        if adress_index is None and (adress_type is None or adress_value is None):
            raise MSKObject_NoneCreationError(
                msg="MSK_Address cannot be made from None"
            )

        self.adress_index : Optional[MSK_HexIndex] = MSK_HexIndex(value=None)
        self.type : Optional[MSK_Type] = MSK_Type(type_index=MSK_HexIndex(value=None))
        self.value : Optional[str] = None

        if adress_index == MSK_HexIndex(value=None):
            return

        if adress_type is not None and adress_value is not None:
            self.adress_index = MSK_HexIndex(
                value=f"{adress_type.type_name}::{adress_value}",
                do_make=True
            )
            self.type : MSK_Type = adress_type
            self.value : str = adress_value
            allow_make = True
        else:
            allow_make = False
        
        if getattr(self.on_ram_data_cls, "on_memory_only", False):
            self._prepare_on_memory_tables()
        else:
            self._prepare_file_tables()


        my_adress = self._search_target_adress(
            target_adress_index=self.adress_index if adress_index is None else adress_index,
            allow_make=allow_make
        )
        self.adress_index = my_adress[0]
        self.type = my_adress[1]
        self.value = my_adress[2]


    def _prepare_file_tables(self) -> None:
        # the local tables: read from the local files once, written back on every new address
        mskfs_pathsolver = MSKUT_PathSolver()

        self.adress_bin_file = mskfs_pathsolver.mskfs_space / ".msk_adress"
        if not self.adress_bin_file.exists():
            with open(self.adress_bin_file, "wb") as f:
                f.write(b"")
        if self.on_ram_data_cls.adress_bin is None:
            with open(self.adress_bin_file, "rb") as f:
                self.on_ram_data_cls.adress_bin = bytearray(f.read())

        self.adress_offset_file = mskfs_pathsolver.mskfs_space / ".msk_adress_offset"
        if not self.adress_offset_file.exists() or self.adress_offset_file.stat().st_size == 0:
            with open(self.adress_offset_file, "wb") as f:
                init_zeros = b'\x00' * (120000 * 8)
                f.write(init_zeros)
        if self.on_ram_data_cls.adress_offset_bin is None:
            with open(self.adress_offset_file, "rb") as f:
                offset_bin = bytearray(f.read())
            if len(offset_bin) % (120000 * 8) != 0:
                raise MSKObject_FormatError(
                    msg="'.msk_adress_offset' is not a whole number of pages "
                    "(made by an older format?)"
                )
            self.on_ram_data_cls.adress_offset_bin = offset_bin

    def _prepare_on_memory_tables(self) -> None:
        # tables that live only in memory (e.g. theirs during a pull): they must have been set by
        # the caller. Never fall back to the local files: that would mix our tables into theirs.
        # no adress_bin_file / adress_offset_file: _append_binaries writes nothing for these tables
        if self.on_ram_data_cls.adress_bin is None or self.on_ram_data_cls.adress_offset_bin is None:
            raise MSKObject_ExistenceError(
                msg=f"Address tables of {self.on_ram_data_cls.__name__} are not set"
            )
        # appended in place (+=, slice assignment): a bytes object given by the caller is copied once
        if not isinstance(self.on_ram_data_cls.adress_bin, bytearray):
            self.on_ram_data_cls.adress_bin = bytearray(self.on_ram_data_cls.adress_bin)
        if not isinstance(self.on_ram_data_cls.adress_offset_bin, bytearray):
            self.on_ram_data_cls.adress_offset_bin = bytearray(self.on_ram_data_cls.adress_offset_bin)
        if len(self.on_ram_data_cls.adress_offset_bin) == 0:
            # an empty table (as the local file gets on creation): one page of empty slots
            self.on_ram_data_cls.adress_offset_bin += b'\x00' * (120000 * 8)
        if len(self.on_ram_data_cls.adress_offset_bin) % (120000 * 8) != 0:
            raise MSKObject_FormatError(
                msg=f"Address offset table of {self.on_ram_data_cls.__name__} "
                "is not a whole number of pages"
            )

    @mskcc_object_cache(source=lambda self: self.on_ram_data_cls.adress_bin)
    def _search_target_adress(self,
                              target_adress_index: MSK_HexIndex,
                              allow_make: bool=False
                              ) -> Optional[tuple[MSK_HexIndex, MSK_Type, str]]:
        num_pages = len(self.on_ram_data_cls.adress_offset_bin) // (120000 * 8)

        adress_index_int = int(target_adress_index, 0)
        prim_offset_pos = adress_index_int % (120000 - 1)
        do_hit = False
        page_found = 0
        # The probe does not stop at an empty slot (original method): for every position, every page
        # is looked at. The positions wrap around the page end; one full cycle at most.
        for _ in range(0, 120000 - 1):
            for page in range(0, num_pages):
                offset_start = page * (120000 * 8) + 8
                offset_pos = offset_start + prim_offset_pos * 8
                slot = struct.unpack("<Q", self.on_ram_data_cls.adress_offset_bin[offset_pos : offset_pos + 8])[0]
                if slot == 0:
                    continue  # empty slot: not the target, and there is no record to read
                chunk_offset = slot - 1  # a slot holds (record offset + 1)
                current_adress_index = MSK_HexIndex.from_bytes(self.on_ram_data_cls.adress_bin[chunk_offset : chunk_offset + 16])
                if current_adress_index == target_adress_index:
                    do_hit = True
                    page_found = page
                    break
            if do_hit:
                break
            prim_offset_pos = (prim_offset_pos + 1) % (120000 - 1)

        if do_hit:
            # record = index(16) + type(16) + value length(8, "<Q") + value
            current_type_index = MSK_HexIndex.from_bytes(self.on_ram_data_cls.adress_bin[chunk_offset + 16 : chunk_offset + 32])
            current_type = MSK_Type(type_index=current_type_index)
            value_len = struct.unpack("<Q", self.on_ram_data_cls.adress_bin[chunk_offset + 32 : chunk_offset + 40])[0]
            current_value = self.on_ram_data_cls.adress_bin[chunk_offset + 40 : chunk_offset + 40 + value_len].decode("utf-8")
            self._set_slot_pos(slot_pos=120000 * page_found + prim_offset_pos)
            return (current_adress_index, current_type, current_value)

        if (allow_make and 
            self.adress_index is not None and self.type is not None and self.value is not None):
            self._make_new_adress()
            return (self.adress_index, self.type, self.value)
        else:
            return (MSK_HexIndex(value=None), None, None)

    def _make_new_adress(self):
        # record = index(16) + type(16) + value length(8, "<Q") + value
        value_bin = self.value.encode("utf-8")
        new_adress_bytes = (self.adress_index.to_bytes() + self.type.type_index.to_bytes() +
                            struct.pack("<Q", len(value_bin)) + value_bin)
        new_offset_bytes = (len(self.on_ram_data_cls.adress_bin) + 1).to_bytes(8, byteorder="little")

        num_pages = len(self.on_ram_data_cls.adress_offset_bin) // (120000 * 8)
        filled_nums = [
            struct.unpack("<Q", self.on_ram_data_cls.adress_offset_bin[page * (120000 * 8) : page * (120000 * 8) + 8])[0]
            for page in range(0, num_pages)
        ]
        if min(filled_nums) >= 80000:
            self.on_ram_data_cls.adress_offset_bin += b'\x00' * (120000 * 8)
            num_pages += 1
            filled_nums.append(0)

        adress_index_int = int(self.adress_index, 0)
        prim_offset_pos = adress_index_int % (120000 - 1)
        is_empty = False
        page_found = 0
        for _ in range(0, 120000 - 1):  # positions wrap around the page end; one full cycle at most
            for page in range(0, num_pages):
                offset_start = page * (120000 * 8) + 8
                offset_pos = offset_start + prim_offset_pos * 8
                chunk_offset_bytes = self.on_ram_data_cls.adress_offset_bin[offset_pos : offset_pos + 8]
                if chunk_offset_bytes == b'\x00' * 8:
                    is_empty = True
                    page_found = page
                    break
            if is_empty:
                break
            prim_offset_pos = (prim_offset_pos + 1) % (120000 - 1)
        if not is_empty:
            raise RuntimeError("adress table is full")

        self.on_ram_data_cls.adress_bin += new_adress_bytes
        self.on_ram_data_cls.adress_offset_bin = (self.on_ram_data_cls.adress_offset_bin[: offset_pos] +
                                             new_offset_bytes +
                                             self.on_ram_data_cls.adress_offset_bin[offset_pos + 8 :])
        page_start = page * (120000 * 8)
        self.on_ram_data_cls.adress_offset_bin[page_start : page_start + 8] = struct.pack("<Q", filled_nums[page] + 1)

        self._append_binaries(
            appended_adress_bytes=new_adress_bytes,
            offset_bin=self.on_ram_data_cls.adress_offset_bin
        )
        self._set_slot_pos(slot_pos=120000 * page_found + prim_offset_pos)

    def _set_slot_pos(self, slot_pos: int):
        ...

    def __eq__(self, other):
        if not isinstance(other, MSK_Address):
            return NotImplemented
        return self.adress_index == other.adress_index

    def __hash__(self):
        return hash(self.adress_index)

    def _append_binaries(self, 
                         appended_adress_bytes: bytes, 
                         offset_bin: bytes
                         ) -> None:
        if getattr(self.on_ram_data_cls, "on_memory_only", False):
            return  # the in-memory tables were already updated by _make_new_adress
        with open(self.adress_bin_file, "ab") as f:
            f.write(appended_adress_bytes)
        with open(self.adress_offset_file, "wb") as f:
            f.write(offset_bin)

    def __str__(self):
        rtn_str = f" \
            address_index : {self.adress_index} \n \
            address_type : {self.type.type_name} \n \
            address_value : {self.value} \
        " 
        return rtn_str