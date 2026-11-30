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
        if get_name:
            return [vnode.prop.prop_name for vnode in self]
        return [vnode.prop for vnode in self]

    def request_entity_from_str(self,
                                prop_name: str,
                                type_name: str
                                ) -> MSK_Entity:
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
        if len(self) > self.prim_node:
            return self[self.prim_node]
        return None

    def append(self, object):
        self._validate(object)
        super().append(object)

    def extend(self, iterable):
        validated_items = []
        for item in iterable:
            self._validate(item)
            validated_items.append(item)
        super().extend(validated_items)

    def insert(self, index, object):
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