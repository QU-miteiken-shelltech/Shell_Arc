from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
from shellarc_msk.mskdn.abstract_edge import MSKDN_AbstEdge
from shellarc_msk.mskdn.metanode import MSKDN_Metanode
from shellarc_msk.mskdn.node import MSKDN_VNode
from shellarc_msk.mskob.property_obj import MSK_Property

class MSKDN_Hypergraph(MSK_ContainerCollection):
    def __init__(self, field_name):
        super().__init__(field_name)

    def get_abstract_edge(self,
                          upstream_metanodes: list[MSKDN_Metanode],
                          target_prop: MSK_Property,
                          max_count: int=1
                          ) -> MSKDN_AbstEdge:
        """Derive an abstract hyperedge from upstream metanodes to a target property.

        Filters containers matching the `(prop, address)` pair of each upstream
        metanode's primary node and extracts `target_prop` into a derived metanode.

        Args:
            upstream_metanodes: Upstream metanodes whose primary nodes form filter
                conditions.
            target_prop: Property requested from each matching container.
            max_count: Maximum number of matching containers to include. Defaults to `1`.

        Returns:
            An `MSKDN_AbstEdge` connecting `upstream_metanodes` to the derived metanode.
        """
        target_containers = self.filter_container(
            conditions=[
                (metanode.get_prim_node().prop, metanode.get_prim_node().address) 
                for metanode in upstream_metanodes
            ],
            max_count=max_count
        )
        derived_metanode = MSKDN_Metanode(
            iterable=[
                MSKDN_VNode(entity=c.request_entity(requesting_prop=target_prop))
                for c in target_containers
            ]
        )
        abst_edge = MSKDN_AbstEdge(
            upstream=upstream_metanodes,
            derivitive=derived_metanode,
            deriving_property=target_prop
        )
        return abst_edge