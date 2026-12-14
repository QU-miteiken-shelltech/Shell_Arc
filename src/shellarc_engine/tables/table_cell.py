from typing import Optional
import re

from shellarc_msk.mskdn.metanode import MSKDN_Metanode
from shellarc_msk.mskob.property_obj import MSK_Property

class TableCell:
    def __init__(self, 
                 field_name: Optional[str]=None,
                 metanode: Optional[MSKDN_Metanode]=None,
                 upstream_cells: Optional[list[tuple[int, int]]]=None,
                 derived_property: Optional[MSK_Property]=None,
                 max_metanode_num: int=10,
                 item_display: Optional[str]=None,
                 nodes_display: Optional[str]=None
                 ) -> None:
        self.text = ""
        self.field_name = field_name
        self.upstream_cells = upstream_cells
        self.derived_property = derived_property
        self.metanode = metanode if metanode is not None else MSKDN_Metanode(iterable=[])
        self.max_metanode_num = max_metanode_num
        self.item_display = "VAL" if item_display is None else str(item_display)
        if metanode is None:
            self.nodes_display = None
        elif nodes_display is not None:
            self.nodes_display = nodes_display 
        else:
            self.nodes_display = str(self.metanode.prim_node)
        if self.metanode and self.metanode.prim_node is not None:
            self.set_display()

    def set_display(self):
        """Format and update ``self.text`` from ``self.metanode`` and display templates.

        Evaluates ``self.item_display`` (falling back to ``"VAL"`` if invalid)
        against each node's address value and substitutes numeric placeholders
        (preserving ``<n>!`` as literal ``<n>``) in ``self.nodes_display``.
        """
        code_str = self.item_display
        VAL = "compile_test"
        try:
            compile(code_str, "<string>", "eval")
        except (SyntaxError, ValueError):
            self.item_display = "VAL"
        nodes_display_list = [
            self.metanode[idx].address.value 
            for idx in range(len(self.metanode))
        ]
        nodes_display_list = [
            eval(code_str) for VAL in nodes_display_list
        ]
        def replace_func(m):
            num_str, excl = m.groups()
            if excl == "!": return num_str 
            idx = int(num_str)
            return (
                nodes_display_list[idx] 
                if idx < len(nodes_display_list) and idx >= 0 
                else ""
            )
        display_text = re.sub(r"(\d+)(!?)", replace_func, self.nodes_display)
        self.text = display_text
