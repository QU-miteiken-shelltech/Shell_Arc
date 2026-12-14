from typing import overload

from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
from shellarc_msk.mskob.container_obj import MSK_Container
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.address_obj import MSK_Address
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.entity_obj import MSK_Entity
from shellarc_msk.mskdn.metanode import MSKDN_Metanode
from shellarc_msk.mskdn.hypergraph import MSKDN_Hypergraph
from shellarc_msk.mskdn.abstract_edge import MSKDN_AbstEdge

@overload 
def update_info(
    prop: MSK_Property,
    new_value: str,
    container: MSK_Container
    ) -> None:
    ...

@overload 
def update_info(
    prop: MSK_Property,
    new_value: str,
    field_name: str,
    container_index: MSK_HexIndex
    ) -> None:
    ...

def update_info(
        prop: MSK_Property,
        new_value: str,
        container: MSK_Container | None=None,
        field_name: str | None=None,
        container_index: MSK_HexIndex | None=None
        ) -> None:
    """Write a new string value for a property on an MSK container.

    Args:
        prop: Target ``MSK_Property`` to update.
        new_value: New value string to store as an ``MSK_Address``.
        container: Optional ``MSK_Container`` instance to update directly.
        field_name: Field name used when ``container`` is ``None``.
        container_index: Hex index of the target container used when
            ``container`` is ``None``.
    """
    if container is None:
        coll = MSK_ContainerCollection(field_name=field_name)
        coll.write_entity(
            container_index=container_index,
            prop=prop,
            address=MSK_Address(
                address_type=prop.prop_type,
                address_value=new_value
            )
        )
    else:
        container.write_entity(
            prop=prop,
            address=MSK_Address(
                address_type=prop.prop_type,
                address_value=new_value
            )
        )

@overload 
def proceed_info(
    prop: MSK_Property,
    proceed_step: int,
    is_absolute_step: bool,
    container: MSK_Container
    ) -> None:
    ...

@overload 
def proceed_info(
    prop: MSK_Property,
    proceed_step: int,
    is_absolute_step: bool,
    field_name: str,
    container_index: MSK_HexIndex
    ) -> None:
    ...

def proceed_info(
        prop: MSK_Property,
        proceed_step: int,
        is_absolute_step: bool=False,
        container: MSK_Container | None=None,
        field_name: str | None=None,
        container_index: MSK_HexIndex | None=None
        ) -> None:
    """Advance or set an enumerated property value by step on a container.

    Args:
        prop: Target ``MSK_Property`` to update.
        proceed_step: Step delta or absolute index to apply.
        is_absolute_step: If ``True``, treat ``proceed_step`` as an absolute
            step index rather than a relative offset.
        container: Optional ``MSK_Container`` instance to update directly.
        field_name: Field name used when ``container`` is ``None``.
        container_index: Hex index of the target container used when
            ``container`` is ``None``.
    """
    if container is None:
        coll = MSK_ContainerCollection(field_name=field_name)
        coll.write_entity(
            container_index=container_index,
            prop=prop,
            proceed_step=proceed_step,
            is_absolute_step=is_absolute_step
        )
    else:
        container.write_entity(
            prop=prop,
            proceed_step=proceed_step,
            is_absolute_step=is_absolute_step,
        )
    