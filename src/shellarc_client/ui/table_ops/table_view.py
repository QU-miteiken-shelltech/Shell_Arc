import math

from PySide6.QtWidgets import (
    QTableWidget, QAbstractItemView, QDialog
)
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import (
    QPainter, QPen, QBrush, 
    QColor, QPolygonF)

from shellarc_client.ui.table_ops.table_cells import (
    TableCellItem, CellEditDialog,BuildAbstEdgeDialog
)
from shellarc_client.ui.table_ops.table_header import HeaderEditDialog
from shellarc_client.ui.table_ops.capture_signal import capture_signal

from shellarc_engine.tables import table_capture
from shellarc_engine.tables.set_cells import SetCells
from shellarc_engine.tables.table_grid import TableGrid


class MSK_TableView(QTableWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.itemDoubleClicked.connect(self._item_double_clicked)
        self.horizontalHeader().sectionDoubleClicked.connect(self._hor_header_double_clicked)
        self.verticalHeader().sectionDoubleClicked.connect(self._vert_header_double_clicked)

        self.cells = TableGrid()
        self.header_pos = {"rows": [], "cols": []}
        self._arrow_info = []
        self.build_from_list()

    def build_from_list(self):
        """Build the widget from the 2D list self.cells."""
        self.setRowCount(self.cells.row_count())
        self.setColumnCount(self.cells.column_count())
        for row, row_cells in enumerate(self.cells):
            for col, cell in enumerate(row_cells):
                if cell is None:
                    self.takeItem(row, col)
                else:
                    self.setItem(row, col, TableCellItem(cell))

    def _item_double_clicked(self, clicked_item):
        print(clicked_item)
        cell_edit_dialog = CellEditDialog(cell=clicked_item.cell)
        cell_edit_dialog.exec()
        cell_edit_dialog.set_nodes_display()
        clicked_item.setText(clicked_item.cell.text)

    def _vert_header_double_clicked(self, logical_index):
        HeaderEditDialog(
            logical_index=logical_index,
            is_vertical=True,
            table=self,
            parent=self
        ).exec()

    def _hor_header_double_clicked(self, logical_index):
        HeaderEditDialog(
            logical_index=logical_index,
            is_vertical=False,
            table=self,
            parent=self
        ).exec()

    def _cell_at(self, pos):
        index = self.indexAt(pos)
        if not index.isValid():
            return None
        return index.column(), index.row()

    def mousePressEvent(self, event):
        """Start tracking a cell-linking arrow on left mouse button press.

        Args:
            event: Mouse press event passed by Qt.
        """
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            cell = self._cell_at(pos)
            if cell is not None:
                self._arrow_info.append(
                    (pos, pos, cell)
                )
        super().mousePressEvent(event)  

    def _link_table_cells(self,
                         arrow_info: dict[str, list]
                         ) -> None:
        if len(arrow_info["upstreams"]) <= 0:
            return
        cells_setter = SetCells(
            table=self.cells,
            header_pos=self.header_pos,
            field_name=self.parentWidget().field_name,
            arrow_info=arrow_info
        )
        if len(arrow_info["upstreams"]) > 1:
            build_abst_edge_dialog = BuildAbstEdgeDialog(self)
            result = build_abst_edge_dialog.exec()
            if result == QDialog.DialogCode.Accepted:
                target_prop = build_abst_edge_dialog.get_derived_property()
                max_metanode_num = build_abst_edge_dialog.get_max_length()
                cells_setter.resolve_cell(
                    target_prop=target_prop,
                    max_metanode_num=max_metanode_num
                )
                col, row = arrow_info["derivative"][0][0], arrow_info["derivative"][0][1]
                derived_cell = self.cells.get_item(row, col)
                self.build_from_list()
                table_capture.set_cell_setters(
                    arrow_info=arrow_info,
                    max_metanode_num=max_metanode_num,
                    target_property=target_prop.prop_name,
                    item_display=derived_cell.item_display,
                    nodes_display=derived_cell.nodes_display
                )
                capture_signal.capture_buffer_updated_signal.emit("Cell Setter")
        elif len(arrow_info["upstreams"]) == 1:
            cells_setter.expand_cell_solution()
            self.build_from_list()
            table_capture.set_cell_expanders(arrow_info=arrow_info)
            capture_signal.capture_buffer_updated_signal.emit("Cell Expander")

    def mouseMoveEvent(self, event):
        """Update the active arrow's endpoint while dragging and repaint the viewport.

        Args:
            event: Mouse move event passed by Qt.
        """
        if self._arrow_info:
            self._arrow_info[-1] = (
                self._arrow_info[-1][0],
                event.position().toPoint(),
                self._arrow_info[-1][2]
            )
            self.viewport().update()  
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """Finalize or discard the dragged arrow when the left mouse button is released.

        Discards the arrow if the release position is outside valid cells, matches
        the start cell, disagrees with an existing multi-arrow endpoint, or
        duplicates a previous start cell.

        Args:
            event: Mouse release event passed by Qt.
        """
        if event.button() == Qt.MouseButton.LeftButton and self._arrow_info:
            start_cell = self._arrow_info[-1][2]
            end_cell = self._cell_at(event.position().toPoint())
            is_sameendpos = (
                end_cell == self._cell_at(self._arrow_info[len(self._arrow_info) - 2][1])
                if len(self._arrow_info) > 1 
                else True
            )
            is_samestartpos = (
                start_cell == self._cell_at(self._arrow_info[len(self._arrow_info) - 2][0])
                if len(self._arrow_info) > 1 
                else False
            )
            if (end_cell is None or 
                start_cell == end_cell or 
                not is_sameendpos or
                is_samestartpos):
                self._arrow_info.pop(-1)
                self.viewport().update()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        """Confirm or cancel pending cell-linking arrows via Return or Escape.

        Pressing Return links the drawn upstream cells to the target cell and
        clears pending arrows; pressing Escape cancels and clears them.

        Args:
            event: Key press event passed by Qt.
        """
        if event.key() == Qt.Key.Key_Return and self._arrow_info:
            arrow_info = {
                "upstreams" : [], # list[tuple[int, int]]
                "derivative" : [] # list[tuple[int, int]]
            } # order: (col, row)
            for arrow in self._arrow_info:
                arrow_info["upstreams"].append(arrow[2])
            arrow_info["derivative"].append(self._cell_at(self._arrow_info[-1][1]))
            try:
                self._link_table_cells(arrow_info=arrow_info)
            except Exception as e:
                print(e)
            finally:
                self._arrow_info.clear()
                self.viewport().update()
                super().keyPressEvent(event)
                return
        elif event.key() == Qt.Key.Key_Escape and self._arrow_info:
            self._arrow_info.clear()
            self.viewport().update()
        super().keyPressEvent(event)

    def paintEvent(self, event):
        """Paint the table contents and any active cell-linking arrows.

        Args:
            event: Paint event passed by Qt.
        """
        super().paintEvent(event) 
        if not self._arrow_info:
            return

        for arrow in self._arrow_info:
            p1 = QPointF(arrow[0])
            p2 = QPointF(arrow[1])
            if p1 == p2:
                return

            painter = QPainter(self.viewport())
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            color = QColor("blue")
            painter.setPen(QPen(color, 2))
            painter.setBrush(QBrush(color))

            painter.drawLine(p1, p2)
            angle = math.atan2(p2.y() - p1.y(), p2.x() - p1.x())
            size = 12
            left = QPointF(p2.x() - size * math.cos(angle - math.pi / 6),
                        p2.y() - size * math.sin(angle - math.pi / 6))
            right = QPointF(p2.x() - size * math.cos(angle + math.pi / 6),
                            p2.y() - size * math.sin(angle + math.pi / 6))
            painter.drawPolygon(QPolygonF([p2, left, right]))
            painter.end()

