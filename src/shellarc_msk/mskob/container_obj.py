from collections import UserList
from typing import Optional

from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.entity_obj import MSK_Entity
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.address_obj import MSK_Address
from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
from shellarc_msk.mskex.msk_objerror import MSKObject_NoneCreationError

class MSK_Container(UserList[MSK_Entity], MSK_ContainerCollection):
    def __init__(self,
                 field_name: str,
                 container_index: Optional[MSK_HexIndex]=None,
                 container_offset_counts: Optional[list[int]]=None
                 ) -> None:
        MSK_ContainerCollection.__init__(self, field_name=field_name)
        if container_offset_counts is not None:
            member_entities = self._find_from_offset_count(
                offset_counts=container_offset_counts
            )
        elif container_index is not None:
            member_entities = self._find_from_mskindex(
                container_index=container_index
            )
        else:
            raise MSKObject_NoneCreationError(
                msg="Container cannot be built from None"
            )
        super().__init__(member_entities)
        self.container_index = container_index

    def _find_from_offset_count(self,
                                offset_counts: list[int]
                                ) -> list[MSK_Entity]:
        entities = []
        # print(f"length : {offset_counts}")
        for c in offset_counts:
            entities.append(
                MSK_Entity(
                    entity_chunk=self.container_bin[c * 48 : (c + 1) * 48]
                )
            )
        return entities

    def _find_from_mskindex(self,
                            container_index: MSK_HexIndex
                            ) -> list[MSK_Entity]:
        # cached in MSKUT_OnRamData.container_index_table; scanned (and cached) only on a miss
        return self._find_from_offset_count(
            offset_counts=self._rows_of_container(container_index)
        )

    def append(self, object):
        """Append `object` to the container if it is an `MSK_Entity`.

        Args:
            object: Candidate item to append; non-`MSK_Entity` values are ignored.
        """
        if not isinstance(object, MSK_Entity):
            return
        return super().append(object)

    def request_address(self,
                       requesting_prop: MSK_Property
                       ) -> MSK_Address:
        """Return the address bound to `requesting_prop` in this container.

        Args:
            requesting_prop: Property whose address is requested.

        Returns:
            The matching `MSK_Address`, or a null `MSK_Address` if absent.
        """
        for entity in self:
            if entity.prop == requesting_prop:
                return entity.address

        return MSK_Address(address_index=MSK_HexIndex(value=None))

    def request_entity(self,
                       requesting_prop: MSK_Property
                       ) -> MSK_Entity:
        """Return the entity for `requesting_prop` in this container.

        Args:
            requesting_prop: Property whose entity is requested.

        Returns:
            The matching `MSK_Entity`, or an `MSK_Entity` holding a null address
            when the property is absent.
        """
        for entity in self:
            if entity.prop == requesting_prop:
                return entity

        # absent property reads as null: return an Entity holding the null address
        null = MSK_HexIndex(value=None)
        container_index = self.container_index if self.container_index is not None else null
        return MSK_Entity(
            entity_chunk=(container_index.to_bytes() +
                          requesting_prop.prop_index.to_bytes() +
                          null.to_bytes())
        )

    def request_entity_from_str(self,
                                prop_name: str,
                                type_name: str
                                ) -> MSK_Entity:
        """Return an entity matching `prop_name` and `type_name`.

        Args:
            prop_name: Name of the requested property.
            type_name: Type name of the requested property.

        Returns:
            The matching `MSK_Entity`, or a null-addressed `MSK_Entity` for the
            resolved property if absent.
        """
        from shellarc_msk.mskob.type_obj import MSK_Type
        for entity in self:
            if (entity.prop.prop_name == prop_name and
                entity.prop.prop_type.type_name == type_name):
                return entity

        prop = MSK_Property(
            prop_name=prop_name,
            prop_type=MSK_Type(type_name=type_name)
        )
        null = MSK_HexIndex(value=None)
        container_index = self.container_index if self.container_index is not None else null
        return MSK_Entity(
            entity_chunk=(container_index.to_bytes() +
                          prop.prop_index.to_bytes() +
                          null.to_bytes())
        )

    def request_property_from_name(self, prop_name: str) -> list[MSK_Property]:
        """Find all properties in this container matching `prop_name`.

        Args:
            prop_name: Property name to search for.

        Returns:
            List of `MSK_Property` objects whose `prop_name` matches.
        """
        existing_properties = [
            entity.prop for entity in self 
            if entity.prop.prop_name == prop_name
        ]
        return existing_properties

    def get_existing_properties(
            self, 
            get_name: bool=False
            ) -> list[MSK_Property] | list[str]:
        """List all properties present in this container.

        Args:
            get_name: If `True`, return property name strings instead of
                `MSK_Property` objects. Defaults to `False`.

        Returns:
            List of `MSK_Property` instances or property name strings.
        """
        existing_properties = [
            entity.prop for entity in self
        ] if not get_name else [
            entity.prop.prop_name for entity in self
        ]
        return existing_properties

    def write_entity(self,
                     prop: MSK_Property,
                     address: Optional[MSK_Address]=None,
                     proceed_step: Optional[int]=None,
                     is_absolute_step: bool=False,
                     do_override: bool=False
                     ) -> MSK_Entity:
        """Write or update an entity for `prop` in this container.

        Delegates to `MSK_ContainerCollection` using `self.container_index`,
        forcing an append when the container currently has no entities.

        Args:
            prop: Target `MSK_Property` to write or step.
            address: Explicit `MSK_Address` to assign (mutually exclusive with
                `proceed_step`).
            proceed_step: Relative or absolute step in `prop`'s literal list
                (mutually exclusive with `address`).
            is_absolute_step: If `True`, treat `proceed_step` as an absolute
                index in `type_literals`. Defaults to `False`.
            do_override: If `True`, allow writing properties undefined in the
                field schema. Defaults to `False`.
        """
        if len(self) == 0:
            super()._internal_write_entity(
                container_index=self.container_index,
                prop=prop,
                address=address,
                proceed_step=proceed_step,
                is_absolute_step=is_absolute_step,
                do_override=do_override,
                force_append=True
            )
        else:
            super().write_entity(
                container_index=self.container_index,
                prop=prop,
                address=address,
                proceed_step=proceed_step,
                is_absolute_step=is_absolute_step,
                do_override=do_override
            )
