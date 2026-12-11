from typing import Optional

from shellarc_msk.mskdn.metanode import MSKDN_Metanode
from shellarc_msk.mskdn.node import MSKDN_VNode
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.entity_obj import MSK_Entity
from shellarc_engine.mskio import read_msk
from shellarc_engine.tables.table_cell import TableCell
from shellarc_engine.tables.table_grid import (
    Table, row_count, column_count, set_row_count, set_column_count, set_item
)

class BuildHeader:
    def __init__(self, 
                 field_name: str, 
                 table: Table, 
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
        iterator = read_msk.get_entities_by_property(
            target_field_name=self.field_name,
            requested_property=key_property,
            eluminate_duplication=True,
            eluminate_none=True,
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
        writing_pos = start_pos
        if self.is_vertical:
            current_col_num = column_count(self.table)
            if current_col_num < start_pos + len(iterator):
                set_column_count(self.table, start_pos + len(iterator) * step)
                for col in range(0, len(iterator)):
                    writing_pos = start_pos + (col * step)
                    metanode = MSKDN_Metanode(
                        iterable=[MSKDN_VNode(entity=iterator[col])]
                    )
                    cell = TableCell(
                        field_name=self.field_name,
                        metanode=metanode
                    )
                    set_item(self.table, header_pos, writing_pos, cell)
            self.header_pos["rows"].append(header_pos)
        else:
            current_row_num = row_count(self.table)
            if current_row_num < start_pos + len(iterator):
                set_row_count(self.table, start_pos + len(iterator) * step)
                for row in range(0, len(iterator)):
                    writing_pos = start_pos + (row * step)
                    metanode = MSKDN_Metanode(
                        iterable=[MSKDN_VNode(entity=iterator[row])]
                    )
                    cell = TableCell(
                        field_name=self.field_name,
                        metanode=metanode
                    )
                    set_item(self.table, writing_pos, header_pos, cell)
            self.header_pos["cols"].append(header_pos)
        return writing_pos + step
