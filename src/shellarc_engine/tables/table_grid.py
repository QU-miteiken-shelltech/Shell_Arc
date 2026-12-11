from collections import UserList
from typing import Optional

from shellarc_engine.tables.table_cell import TableCell

class TableGrid(UserList[list[Optional[TableCell]]]):
    """A table as a 2D list: grid[row][col] is a TableCell or None.

    The methods behave like their QTableWidget counterparts:
    reading outside the table gives None, writing outside it does nothing.
    """
    def __init__(self, initlist=None):
        super().__init__(initlist)
        if initlist is None:
            self.reset()

    def reset(self) -> None:
        """Back to a single empty cell."""
        self.data = [[TableCell()]]

    def row_count(self) -> int:
        return len(self.data)

    def column_count(self) -> int:
        return len(self.data[0]) if self.data else 0

    def set_row_count(self, count: int) -> None:
        cols = self.column_count()
        del self.data[count:]
        while len(self.data) < count:
            self.data.append([None] * cols)

    def set_column_count(self, count: int) -> None:
        for row in self.data:
            del row[count:]
            row.extend([None] * (count - len(row)))

    def get_item(self, row: int, col: int) -> Optional[TableCell]:
        if 0 <= row < self.row_count() and 0 <= col < self.column_count():
            return self.data[row][col]
        return None

    def set_item(self, row: int, col: int, cell: TableCell) -> None:
        if 0 <= row < self.row_count() and 0 <= col < self.column_count():
            self.data[row][col] = cell
