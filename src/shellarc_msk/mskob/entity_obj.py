from functools import cached_property

from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.address_obj import MSK_Address
from shellarc_msk.mskut.on_ram_data import MSKUT_OnRamData
from shellarc_msk.mskex.msk_objerror import MSKObject_FormatError

class MSK_Entity:
    container_index : MSK_HexIndex

    def __init__(self,
                 entity_chunk: bytes | None,
                 on_ram_data_cls=MSKUT_OnRamData
                 ) -> None:
        self.entity_chunk = entity_chunk
        self.on_ram_data_cls = on_ram_data_cls

        if entity_chunk is None:
            self.container_index = MSK_HexIndex(value=None)
            return
        if len(entity_chunk) != 48:
            raise MSKObject_FormatError(
                msg="Requested entity fail to satisfy the required size of 48 bytes"
            )

        self.container_index = MSK_HexIndex.from_bytes(entity_chunk[: 16])

    @cached_property
    def prop(self) -> MSK_Property:
        if self.entity_chunk is None:
            return MSK_Property(prop_index=MSK_HexIndex(value=None))
        else:
            prop_index = MSK_HexIndex.from_bytes(self.entity_chunk[16 : 32])
            return MSK_Property(prop_index=prop_index)

    @cached_property
    def address(self) -> MSK_Address:
        if self.entity_chunk is None:
            return MSK_Address(
                address_index=MSK_HexIndex(value=None),
                on_ram_data_cls=self.on_ram_data_cls
            )
        else:
            address_index = MSK_HexIndex.from_bytes(self.entity_chunk[32 :])
            return MSK_Address(
                address_index=address_index,
                on_ram_data_cls=self.on_ram_data_cls
            )


    def __eq__(self, other):
        if not isinstance(other, MSK_Entity):
            return NotImplemented
        return (
            self.container_index == other.container_index and
            self.prop == other.prop and
            self.address == other.address
        )

    def __str__(self):
        rtn_str = f" \
            container_index : {self.container_index} \n \
            property_name : {self.prop.prop_name} \n \
            address_value : {self.address.value} \
        " 
        return rtn_str

    def general_eq(self, other):
        """Compare two entities by property and address, ignoring container index.

        Args:
            other: Object to compare against.

        Returns:
            `True` if `other` is an `MSK_Entity` with matching `(prop, address)`,
            `False` if unequal, or `NotImplemented` if `other` is not an `MSK_Entity`.
        """
        if not isinstance(other, MSK_Entity):
            return NotImplemented
        return (self.prop, self.address) == (other.prop, other.address)