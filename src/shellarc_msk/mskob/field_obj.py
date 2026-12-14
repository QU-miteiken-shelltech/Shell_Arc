import struct
from typing import Optional

from shellarc_msk.mskut.on_ram_data import MSKUT_OnRamData
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.type_obj import MSK_Type
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskex.msk_objerror import MSKObject_ExistenceError

class MSK_Field:
    field_bin = None
    field_offset_bin = None

    def __init__(self,
                 field_name: str,
                 allow_make: bool=False
                 ) -> None:
        mskfs_pathsolver = MSKUT_PathSolver()

        self.allow_make = allow_make
        self.field_offset_file = mskfs_pathsolver.mskfs_msk / ".msk_field_offset"
        if not self.field_offset_file.exists():
            with open(self.field_offset_file, "wb") as f:
                f.write(b"")
        if MSKUT_OnRamData.field_offset_bin is None:
            with open(self.field_offset_file, "rb") as f:
                MSKUT_OnRamData.field_offset_bin = f.read()

        self.field_file = mskfs_pathsolver.mskfs_msk / ".msk_field"
        if not self.field_file.exists():
            with open(self.field_file, "wb") as f:
                f.write(b"")
        if MSKUT_OnRamData.field_bin is None:
            with open(self.field_file, "rb") as f:
                MSKUT_OnRamData.field_bin = f.read()

        self.pos_index = -1
        self.field_ls = self._get_field_bin(
            target_field_name=field_name
        )
        self.field_name = field_name

    @classmethod
    def field_names(cls) -> list[str]:
        """Return all field names registered in the local MSK field tables.

        Returns:
            List of declared field name strings, or an empty list if the field
            binary files do not exist.
        """
        mskfs_pathsolver = MSKUT_PathSolver()

        if MSKUT_OnRamData.field_offset_bin is None:
            offset_file = mskfs_pathsolver.mskfs_msk / ".msk_field_offset"
            if not offset_file.exists():
                return []
            MSKUT_OnRamData.field_offset_bin = offset_file.read_bytes()
        if MSKUT_OnRamData.field_bin is None:
            field_file = mskfs_pathsolver.mskfs_msk / ".msk_field"
            if not field_file.exists():
                return []
            MSKUT_OnRamData.field_bin = field_file.read_bytes()

        names = []
        for i in range(len(MSKUT_OnRamData.field_offset_bin) // 8):
            chunk_offset = struct.unpack("<Q", MSKUT_OnRamData.field_offset_bin[i * 8 : i * 8 + 8])[0]
            name_len = struct.unpack("<Q", MSKUT_OnRamData.field_bin[chunk_offset : chunk_offset + 8])[0]
            names.append(
                MSKUT_OnRamData.field_bin[chunk_offset + 8 : chunk_offset + 8 + name_len].decode("utf-8")
            )
        return names


    def _get_field_bin(self, 
                      target_field_name: str
                      ) -> Optional[list[tuple[MSK_Property, MSK_Type]]]:
        num_chunks = len(MSKUT_OnRamData.field_offset_bin) // 8

        for i in range(0, num_chunks):
            offset_pos = i * 8
            chunk_offset = struct.unpack("<Q", MSKUT_OnRamData.field_offset_bin[offset_pos : offset_pos + 8])[0]
            if i == num_chunks - 1:
                chunk_next_offset = len(MSKUT_OnRamData.field_bin)
            else:
                chunk_next_offset = struct.unpack("<Q", MSKUT_OnRamData.field_offset_bin[offset_pos + 8 : offset_pos + 16])[0]

            field_name_len = struct.unpack("<Q", MSKUT_OnRamData.field_bin[chunk_offset : chunk_offset + 8])[0]
            current_field_name = MSKUT_OnRamData.field_bin[chunk_offset + 8 : chunk_offset + 8 + field_name_len].decode("utf-8")
            if current_field_name == target_field_name:
                self.pos_index = i
                field_len = chunk_next_offset - chunk_offset - 8 - field_name_len
                field_prop_count = field_len // 32
                field_prop_offset_start = chunk_offset + 8 + field_name_len
                rtn = []
                for j in range(0, field_prop_count):
                    current_start = field_prop_offset_start + j * 32
                    current_prop_index = MSK_HexIndex.from_bytes(MSKUT_OnRamData.field_bin[current_start : current_start + 16])
                    current_prop = MSK_Property(prop_index=current_prop_index)
                    current_type_index = MSK_HexIndex.from_bytes(MSKUT_OnRamData.field_bin[current_start + 16 : current_start + 32])
                    current_type = MSK_Type(type_index=current_type_index)
                    rtn.append((current_prop, current_type))
                return rtn

        self.pos_index = num_chunks
        if self.allow_make:
            self._declear_field(field_name=target_field_name)
        else:
            raise MSKObject_ExistenceError(
                f"Requested MSK_Field with name {target_field_name} not exist"
            )
        return []

    def _declear_field(self, 
                  field_name: str
                  ) -> None:
        field_name_bin = field_name.encode("utf-8")
        field_name_len_int = len(field_name_bin)
        field_name_len_bin = struct.pack("<Q", field_name_len_int)
        empty_field = field_name_len_bin + field_name_bin
        # the offset file holds the START position of each record
        MSKUT_OnRamData.field_offset_bin += struct.pack("<Q", len(MSKUT_OnRamData.field_bin))
        MSKUT_OnRamData.field_bin += empty_field
        self._write_binaries()

    def def_field(self, prop: MSK_Property, type: MSK_Type) -> None:
        """Register a `(prop, type)` pair in this field and persist the tables.

        No action is taken if `(prop, type)` is already present in `self.field_ls`.

        Args:
            prop: `MSK_Property` to register under this field.
            type: `MSK_Type` bound to `prop` in this field.
        """
        if (prop, type) in self.field_ls:
            return

        new_bin = prop.prop_index.to_bytes() + type.type_index.to_bytes()
        shift = len(new_bin)

        num_chunks = len(MSKUT_OnRamData.field_offset_bin) // 8
        offsets = list(struct.unpack(f"<{num_chunks}Q", MSKUT_OnRamData.field_offset_bin))

        if self.pos_index == num_chunks - 1:
            insert_at = len(MSKUT_OnRamData.field_bin)
        else:
            insert_at = offsets[self.pos_index + 1]

        for i in range(self.pos_index + 1, num_chunks):
            offsets[i] += shift
        MSKUT_OnRamData.field_offset_bin = struct.pack(f"<{num_chunks}Q", *offsets)

        MSKUT_OnRamData.field_bin = MSKUT_OnRamData.field_bin[:insert_at] + new_bin + MSKUT_OnRamData.field_bin[insert_at:]

        self.field_ls.append((prop, type))
        self._write_binaries()

    def _write_binaries(self):
        with open(self.field_file, "wb") as f:
            f.write(MSKUT_OnRamData.field_bin)
        with open(self.field_offset_file, "wb") as f:
            f.write(MSKUT_OnRamData.field_offset_bin)

