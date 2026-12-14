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
        """Reset the grid to a single empty ``TableCell``."""
        self.data = [[TableCell()]]

    def row_count(self) -> int:
        """Return the number of rows in the grid.

        Returns:
            Current row count.
        """
        return len(self.data)

    def column_count(self) -> int:
        """Return the number of columns in the grid.

        Returns:
            Current column count, or ``0`` if the grid has no rows.
        """
        return len(self.data[0]) if self.data else 0

    def set_row_count(self, count: int) -> None:
        """Resize the grid to have ``count`` rows.

        Truncates excess rows or appends ``None``-filled rows of the current
        column count.

        Args:
            count: Desired number of rows.
        """
        cols = self.column_count()
        del self.data[count:]
        while len(self.data) < count:
            self.data.append([None] * cols)

    def set_column_count(self, count: int) -> None:
        """Resize every row in the grid to have ``count`` columns.

        Truncates excess columns or pads shorter rows with ``None``.

        Args:
            count: Desired number of columns.
        """
        for row in self.data:
            del row[count:]
            row.extend([None] * (count - len(row)))

    def get_item(self, row: int, col: int) -> Optional[TableCell]:
        """Return the cell at ``(row, col)`` or ``None`` if out of bounds.

        Args:
            row: Zero-based row index.
            col: Zero-based column index.

        Returns:
            The ``TableCell`` at ``(row, col)``, or ``None`` if empty or out of
            bounds.
        """
        if 0 <= row < self.row_count() and 0 <= col < self.column_count():
            return self.data[row][col]
        return None

    def set_item(self, row: int, col: int, cell: TableCell) -> None:
        """Store ``cell`` at ``(row, col)`` when coordinates are within bounds.

        Does nothing if ``row`` or ``col`` is outside the grid dimensions.

        Args:
            row: Zero-based row index.
            col: Zero-based column index.
            cell: ``TableCell`` instance to store.
        """
        if 0 <= row < self.row_count() and 0 <= col < self.column_count():
            self.data[row][col] = cell
