from typing import Optional

from shellarc_msk.mskdn.metanode import MSKDN_Metanode
from shellarc_msk.mskdn.node import MSKDN_VNode
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.entity_obj import MSK_Entity
from shellarc_engine.mskio import read_msk
from shellarc_engine.tables.table_cell import TableCell
from shellarc_engine.tables.table_grid import TableGrid

class BuildHeader:
    def __init__(self, 
                 field_name: str, 
                 table: TableGrid, 
                 header_pos: dict[str, list[int]],
                 is_vertical: bool):
        self.field_name = field_name
        self.table = table
        self.header_pos = header_pos
        self.is_vertical = is_vertical

    def solve_header(self,
                     key_property: MSK_Property,
                     max_count: Optional[int]=None,
                     do_sort_by_num: bool=True
                     ) -> list[MSK_Entity]:
        """Collect unique non-``None`` entities for a header key property.

        Args:
            key_property: Property whose entity values form the header labels.
            max_count: Optional maximum number of header entities to return.
            do_sort_by_num: Whether to sort entities numerically when a single
                number is present rather than lexicographically.

        Returns:
            List of header ``MSK_Entity`` values.
        """
        iterator = read_msk.get_entities_by_property(
            target_field_name=self.field_name,
            requested_property=key_property,
            eliminate_duplication=True,
            eliminate_none=True,
            sort_flag=2 if do_sort_by_num else 1
        )
        if max_count is not None:
            iterator = iterator[: max_count] if max_count <= len(iterator) else iterator
        return iterator

    def write_header(self, 
                     header_pos: int,
                     start_pos: int, 
                     step: int,
                     iterator: list[MSK_Entity]
                     ) -> int:
        """Write header cells into ``self.table`` along a row or column.

        Populates row ``header_pos`` when ``self.is_vertical`` is ``True``, or
        column ``header_pos`` when ``False``, expanding the grid if needed and
        recording ``header_pos`` in ``self.header_pos``.

        Args:
            header_pos: Row index (vertical) or column index (horizontal) at
                which to place the header.
            start_pos: Starting column or row index for the first header item.
            step: Stride between consecutive header cells.
            iterator: Ordered list of ``MSK_Entity`` values to write.

        Returns:
            The next available position index after the written header items
            (``writing_pos + step``).
        """
        writing_pos = start_pos
        if self.is_vertical:
            current_col_num = self.table.column_count()
            if current_col_num < start_pos + len(iterator):
                self.table.set_column_count(start_pos + len(iterator) * step)
                for col in range(0, len(iterator)):
                    writing_pos = start_pos + (col * step)
                    metanode = MSKDN_Metanode(
                        iterable=[MSKDN_VNode(entity=iterator[col])]
                    )
                    cell = TableCell(
                        field_name=self.field_name,
                        metanode=metanode
                    )
                    self.table.set_item(header_pos, writing_pos, cell)
            self.header_pos["rows"].append(header_pos)
        else:
            current_row_num = self.table.row_count()
            if current_row_num < start_pos + len(iterator):
                self.table.set_row_count(start_pos + len(iterator) * step)
                for row in range(0, len(iterator)):
                    writing_pos = start_pos + (row * step)
                    metanode = MSKDN_Metanode(
                        iterable=[MSKDN_VNode(entity=iterator[row])]
                    )
                    cell = TableCell(
                        field_name=self.field_name,
                        metanode=metanode
                    )
                    self.table.set_item(writing_pos, header_pos, cell)
            self.header_pos["cols"].append(header_pos)
        return writing_pos + step
