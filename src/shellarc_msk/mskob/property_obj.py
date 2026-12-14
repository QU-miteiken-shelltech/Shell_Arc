import struct
import hashlib
from typing import Optional, Self

from shellarc_msk.mskut.on_ram_data import MSKUT_OnRamData
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.type_obj import MSK_Type
from shellarc_msk.mskex.msk_objerror import MSKObject_NoneCreationError
from shellarc_msk.mskcc.msk_objcache import mskcc_object_cache

class MSK_Property:
    def __init__(self,
                 prop_index: MSK_HexIndex | None=None,
                 prop_type: MSK_Type | None=None,
                 prop_name: str | None=None,
                 allow_make: bool=False
                 ) -> None:
        if prop_index is None and (prop_type is None or prop_name is None):
            raise MSKObject_NoneCreationError(
                msg="MSK_Type cannot be made from None"
            )

        self.prop_index : Optional[MSK_HexIndex] = MSK_HexIndex(value=None)
        self.prop_type : Optional[MSK_Type] = MSK_Type(type_index=MSK_HexIndex(value=None))
        self.prop_name : Optional[str] = None

        if prop_index == MSK_HexIndex(value=None):
            return

        if prop_type is not None and prop_name is not None:
            type_name = prop_type.type_name
            self.prop_index = MSK_HexIndex(
                value=f"{type_name}::{prop_name}",
                do_make=True            
            )
            self.prop_type = prop_type
            self.prop_name = prop_name
            allow_make = allow_make
        else:
            allow_make = False

        mskfs_pathsolver = MSKUT_PathSolver()

        self.property_bin_file = mskfs_pathsolver.mskfs_msk / ".msk_property"
        if not self.property_bin_file.exists():
            with open(self.property_bin_file, "wb") as f:
                f.write(b"")
        if MSKUT_OnRamData.property_bin is None:
            with open(self.property_bin_file, "rb") as f:
                MSKUT_OnRamData.property_bin = bytearray(f.read())

        self.property_offset_file = mskfs_pathsolver.mskfs_msk / ".msk_property_offset"
        if not self.property_offset_file.exists():
            with open(self.property_offset_file, "wb") as f:
                f.write(b"")
        if MSKUT_OnRamData.property_offset_bin is None:
            with open(self.property_offset_file, "rb") as f:
                MSKUT_OnRamData.property_offset_bin = bytearray(f.read())

        my_prop = self._search_target_prop(
            # when made from (type, name) the index to look for is the computed one
            target_prop_index=self.prop_index if prop_index is None else prop_index,
            allow_make=allow_make
        )
        self.prop_index : MSK_HexIndex = my_prop[0]
        self.prop_type : MSK_Type = my_prop[1]
        self.prop_name : str = my_prop[2]

    @classmethod
    def list_properties(cls) -> list[Self]:
        """Decode and return all properties stored in the in-memory property tables.

        Returns:
            List of `MSK_Property` instances decoded from `MSKUT_OnRamData.property_bin`
            and `MSKUT_OnRamData.property_offset_bin`.
        """
        num_chunks = len(MSKUT_OnRamData.property_offset_bin) // 8
        property_list = []
        for i in range(0, num_chunks):
            offset_pos = i * 8
            chunk_offset = struct.unpack("<Q", MSKUT_OnRamData.property_offset_bin[offset_pos : offset_pos + 8])[0]
            if i == num_chunks - 1:
                chunk_next_offset = len(MSKUT_OnRamData.property_bin)
            else:
                chunk_next_offset = struct.unpack("<Q", MSKUT_OnRamData.property_offset_bin[offset_pos + 8 : offset_pos + 16])[0]
            current_prop_index = MSK_HexIndex.from_bytes(MSKUT_OnRamData.property_bin[chunk_offset : chunk_offset + 16])
            current_type_index = MSK_HexIndex.from_bytes(MSKUT_OnRamData.property_bin[chunk_offset + 16 : chunk_offset + 32])
            current_type = MSK_Type(type_index=current_type_index)
            current_prop_name = MSKUT_OnRamData.property_bin[chunk_offset + 32 : chunk_next_offset].decode("utf-8")
            property_list.append(
                MSK_Property(
                    prop_index=current_prop_index,
                    prop_type=current_type,
                    prop_name=current_prop_name
                )
            )
        return property_list

    @mskcc_object_cache(source=lambda self: MSKUT_OnRamData.property_bin)
    def _search_target_prop(self,
                            target_prop_index: MSK_HexIndex,
                            allow_make: bool=False
                            ) -> Optional[tuple[MSK_HexIndex, MSK_Type, str]]:
        num_chunks = len(MSKUT_OnRamData.property_offset_bin) // 8

        for i in range(0, num_chunks):
            offset_pos = i * 8
            chunk_offset = struct.unpack("<Q", MSKUT_OnRamData.property_offset_bin[offset_pos : offset_pos + 8])[0]
            if i == num_chunks - 1:
                chunk_next_offset = len(MSKUT_OnRamData.property_bin)
            else:
                chunk_next_offset = struct.unpack("<Q", MSKUT_OnRamData.property_offset_bin[offset_pos + 8 : offset_pos + 16])[0]

            current_prop_index = MSK_HexIndex.from_bytes(MSKUT_OnRamData.property_bin[chunk_offset : chunk_offset + 16])
            if current_prop_index == target_prop_index:
                current_type_index = MSK_HexIndex.from_bytes(MSKUT_OnRamData.property_bin[chunk_offset + 16 : chunk_offset + 32])
                current_type = MSK_Type(type_index=current_type_index)
                current_prop_name = MSKUT_OnRamData.property_bin[chunk_offset + 32 : chunk_next_offset].decode("utf-8")
                return (current_prop_index, current_type, current_prop_name)

        if (allow_make and 
            (self.prop_index is not None and self.prop_type is not None and self.prop_name is not None)):
            self._make_new_type()
            return (self.prop_index, self.prop_type, self.prop_name)
        else:
            return (MSK_HexIndex(value=None), None, None)

    def _make_new_type(self):
        new_type_bytes = self.prop_index.to_bytes() + self.prop_type.type_index.to_bytes() + self.prop_name.encode("utf-8")
        # the offset file holds the START position of each record
        new_offset_bytes = len(MSKUT_OnRamData.property_bin).to_bytes(8, byteorder="little")
        MSKUT_OnRamData.property_offset_bin += new_offset_bytes
        MSKUT_OnRamData.property_bin += new_type_bytes
        self._append_binaries(new_type_bytes, new_offset_bytes)

    def __eq__(self, other):
        if not isinstance(other, MSK_Property):
            return NotImplemented
        return self.prop_index == other.prop_index

    def __hash__(self):
        return hash(self.prop_index)

    def _append_binaries(self, record_bytes: bytes, offset_bytes: bytes):
        # append only the new record (the files are never rewritten)
        with open(self.property_bin_file, "ab") as f:
            f.write(record_bytes)
        with open(self.property_offset_file, "ab") as f:
            f.write(offset_bytes)

    def __str__(self):
        rtn_str = f" \
            property_index : {self.prop_index} \n \
            property_name : {self.prop_name} \n \
            property_type : {self.prop_type.type_name} \
        " 
        return rtn_str