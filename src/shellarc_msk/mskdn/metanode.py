from __future__ import annotations
from typing import Optional
from collections import UserList

from shellarc_msk.mskdn.node import MSKDN_VNode
from shellarc_msk.mskob.entity_obj import MSK_Entity
from shellarc_msk.mskob.container_obj import MSK_Container
from shellarc_msk.mskob.property_obj import MSK_Property


class MSKDN_Metanode(UserList[MSKDN_VNode]):
    def __init__(self, 
                 prim_node: Optional[int]=0,
                 iterable=None):
        super().__init__()
        self.prim_node = prim_node
        if iterable:
            for item in iterable:
                self.append(item)

    @classmethod
    def container_to_metanode(cls,
                              container: MSK_Container
                              ) -> MSKDN_Metanode:
        """Build a metanode from all entities in a container.

        Args:
            container: Container whose `MSK_Entity` elements are wrapped as
                `MSKDN_VNode` instances.

        Returns:
            A new `MSKDN_Metanode` populated from `container`.
        """
        vnodes_from_container = [
            MSKDN_VNode(entity=entity) 
            for entity in container 
            if isinstance(entity, MSK_Entity)
        ]
        return cls(iterable=vnodes_from_container)

    def get_existing_properties(
            self,
            get_name: bool=False
            ) -> list[MSK_Property] | list[str]:
        """List properties held by the nodes in this metanode.

        Args:
            get_name: If `True`, return property names instead of `MSK_Property`
                objects. Defaults to `False`.

        Returns:
            List of `MSK_Property` instances or property name strings.
        """
        if get_name:
            return [vnode.prop.prop_name for vnode in self]
        return [vnode.prop for vnode in self]

    def request_entity_from_str(self,
                                prop_name: str,
                                type_name: str
                                ) -> MSK_Entity:
        """Find an entity in the metanode by property name and type name.

        Args:
            prop_name: Name of the requested property.
            type_name: Type name of the requested property.

        Returns:
            The matching `MSK_Entity`, or an empty `MSK_Entity(entity_chunk=None)`
            if no matching node exists.
        """
        for vnode in self:
            if (vnode.prop.prop_name == prop_name and
                vnode.prop.prop_type.type_name == type_name):
                return vnode.entity
        # absent property reads as null
        return MSK_Entity(entity_chunk=None)

    def _validate(self, object):
        if not isinstance(object, MSKDN_VNode):
            raise TypeError(f"MSKDN_VNode accepts only MSK_VNode")

    def get_prim_node(self) -> Optional[MSKDN_VNode]:
        """Return the primary virtual node at index `self.prim_node`.

        Returns:
            The `MSKDN_VNode` at `self.prim_node`, or `None` if `self.prim_node`
            is out of range.
        """
        if len(self) > self.prim_node:
            return self[self.prim_node]
        return None

    def append(self, object):
        """Append a validated `MSKDN_VNode` to the metanode.

        Args:
            object: `MSKDN_VNode` instance to append.

        Raises:
            TypeError: If `object` is not an `MSKDN_VNode`.
        """
        self._validate(object)
        super().append(object)

    def extend(self, iterable):
        """Extend the metanode with validated `MSKDN_VNode` items.

        Args:
            iterable: Iterable of `MSKDN_VNode` instances to append.

        Raises:
            TypeError: If any item in `iterable` is not an `MSKDN_VNode`.
        """
        validated_items = []
        for item in iterable:
            self._validate(item)
            validated_items.append(item)
        super().extend(validated_items)

    def insert(self, index, object):
        """Insert a validated `MSKDN_VNode` at the given index.

        Args:
            index: Insertion index in the metanode.
            object: `MSKDN_VNode` instance to insert.

        Raises:
            TypeError: If `object` is not an `MSKDN_VNode`.
        """
        self._validate(object)
        super().insert(index, object)

    def __setitem__(self, index, object):
        if isinstance(index, slice):
            for item in object:
                self._validate(item)
        else:
            self._validate(object)
        super().__setitem__(index, object)

    def __iadd__(self, iterable):
        self.extend(iterable)
        return self