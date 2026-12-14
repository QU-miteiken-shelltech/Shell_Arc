from typing import Optional

from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_engine.mskio import read_msk
from shellarc_engine.tables.table_cell import TableCell
from shellarc_engine.tables.table_grid import TableGrid

class SetCells:
    def __init__(self, 
                 arrow_info: dict[str, list],
                 table: TableGrid,
                 header_pos: dict[str, list[int]],
                 field_name: str):
        self.table = table
        self.header_pos = header_pos
        self.field_name = field_name
        self.arrow_info = arrow_info

    def _link_cell(self,
                  field_name: str,
                  target_prop: MSK_Property, 
                  upstream_cells: list[tuple[int, int]],
                  derivative_cell: tuple[int, int],
                  max_metanode_num: int,
                  item_display: Optional[str]=None,
                  nodes_display: Optional[str]=None
                  ) -> None:
        abst_edge = read_msk.solve_abst_edge(
            field_name=field_name,
            upstream_metanodes=[
                self.table.get_item(p[1], p[0]).metanode 
                for p in upstream_cells 
                if p is not None],
            target_prop=target_prop,
            max_count=10
        )
        self.table.set_item(
            derivative_cell[1],
            derivative_cell[0],
            TableCell(
                field_name=field_name, 
                metanode=abst_edge.derivative,
                upstream_cells=upstream_cells,
                derived_property=target_prop,
                max_metanode_num=max_metanode_num,
                item_display=item_display,
                nodes_display=nodes_display
            )
        )

    def resolve_cell(self,
                     target_prop: MSK_Property,
                     max_metanode_num: int=1):
        """Resolve and store a derivative cell from ``self.arrow_info``.

        Args:
            target_prop: Target ``MSK_Property`` to derive for the cell.
            max_metanode_num: Maximum number of metanodes associated with the
                resolved cell.
        """
        field_name = self.field_name
        self._link_cell(
            field_name= field_name,
            target_prop=target_prop, 
            upstream_cells=self.arrow_info["upstreams"],
            derivative_cell=self.arrow_info["derivative"][0],
            max_metanode_num=max_metanode_num
        )

    def expand_cell_solution(self):
        """Expand a template cell's derivation rule across a rectangular range.

        Copies the derivation settings from ``self.arrow_info["upstreams"][0]``
        and applies them to every cell between ``upstreams[0]`` and
        ``derivative[0]``, shifting upstream coordinates relative to row and
        column headers. Individual cell linking failures are logged and skipped.

        Raises:
            ValueError: If a referenced upstream cell lies in overlapping row
                and column headers.
        """
        field_name = self.field_name
        if self.arrow_info["upstreams"][0] is None:
            return
        original_item = self.table.get_item(
            self.arrow_info["upstreams"][0][1],
            self.arrow_info["upstreams"][0][0]
        )
        target_prop = original_item.derived_property
        upstream_cells = original_item.upstream_cells
        max_metanode_num = original_item.max_metanode_num
        nodes_display = original_item.nodes_display
        item_display = original_item.item_display
        if target_prop is None or upstream_cells is None:
            return
        c1, c2 = self.arrow_info["upstreams"][0][0], self.arrow_info["derivative"][0][0]
        r1, r2 = self.arrow_info["upstreams"][0][1], self.arrow_info["derivative"][0][1]

        for col in range(min(c1, c2), max(c1, c2) + 1):
            for row in range(min(r1, r2), max(r1, r2) + 1):
                my_upstream_cells = []
                for upstream_cell in upstream_cells:
                    if (upstream_cell[0] in self.header_pos["cols"] and
                        upstream_cell[1] in self.header_pos["rows"]):
                        raise ValueError("Upstream cell is inside overlapping headers")
                    if upstream_cell[0] in self.header_pos["cols"]:
                        my_upstream_col = upstream_cell[0]
                        row_offset = upstream_cell[1] - self.arrow_info["upstreams"][0][1]
                        my_upstream_row = row + row_offset
                    if upstream_cell[1] in self.header_pos["rows"]:
                        my_upstream_row = upstream_cell[1]
                        col_offset = upstream_cell[0] - self.arrow_info["upstreams"][0][0]
                        my_upstream_col = col + col_offset
                    my_upstream_cells.append((my_upstream_col, my_upstream_row))
                try:
                    self._link_cell(
                        field_name=field_name,
                        target_prop=target_prop, 
                        upstream_cells=my_upstream_cells,
                        derivative_cell=(col, row),
                        max_metanode_num=max_metanode_num,
                        item_display=item_display,
                        nodes_display=nodes_display
                    )
                except Exception as e:
                    print(f"Link cell failed : col{col} row{row} due to error : {e}")
                    continue
