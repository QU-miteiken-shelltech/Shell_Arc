"""A table is a 2D list: table[row][col] is a TableCell or None.

These helpers behave like the QTableWidget methods of the same role:
reading outside the table gives None, writing outside it does nothing.
"""
from typing import Optional

from shellarc_engine.tables.table_cell import TableCell

Table = list[list[Optional[TableCell]]]

def new_table() -> Table:
    return [[TableCell()]]

def row_count(table: Table) -> int:
    return len(table)

def column_count(table: Table) -> int:
    return len(table[0]) if table else 0

def set_row_count(table: Table, count: int) -> None:
    cols = column_count(table)
    del table[count:]
    while len(table) < count:
        table.append([None] * cols)

def set_column_count(table: Table, count: int) -> None:
    for row in table:
        del row[count:]
        row.extend([None] * (count - len(row)))

def get_item(table: Table, row: int, col: int) -> Optional[TableCell]:
    if 0 <= row < row_count(table) and 0 <= col < column_count(table):
        return table[row][col]
    return None

def set_item(table: Table, row: int, col: int, cell: TableCell) -> None:
    if 0 <= row < row_count(table) and 0 <= col < column_count(table):
        table[row][col] = cell
