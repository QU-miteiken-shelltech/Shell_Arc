from __future__ import annotations
from typing import Optional

from PySide6.QtCore import (
    Qt, QLineF, QPointF, 
    QRectF
)
from PySide6.QtGui import (
    QPalette, QPen, QColor, 
    QBrush, QFont
)
from PySide6.QtWidgets import (
    QApplication, QGraphicsItem, QGraphicsScene,
    QGraphicsEllipseItem, QGraphicsRectItem, QGraphicsLineItem,
    QGraphicsSimpleTextItem, QDialog
)

from shellarc_msk.mskdn.metanode import MSKDN_Metanode
from shellarc_msk.mskdn.node import MSKDN_VNode
from shellarc_msk.mskdn.directional_edge import MSKDN_DirectionalEdge
from shellarc_client.ui.graph_ops.property_editors import NodePropertyEditor, WirePropertyEditor
from shellarc_client.ui.editor_ops.expr_editor import InlineExpressionExecutorMixin


class MSKDN_PortWidget(QGraphicsEllipseItem):
    R = 6

    def __init__(self,
                 affiliated_node: MSKDN_NodeWidget,
                 is_output: bool,
                 index: int = 0
                 ):
        QGraphicsEllipseItem.__init__(self, -self.R, -self.R, 2 * self.R, 2 * self.R, affiliated_node)
        self.affiliated_node = affiliated_node
        self.is_output = is_output
        self.index = index
        self.wires: list[MSKDN_WireWidget] = []
        self.setBrush(QApplication.palette().base())
        self.setCursor(Qt.CursorShape.CrossCursor)

    def can_connect(self, other) -> bool:
        """Check whether this port can connect to ``other``.

        Requires ``other`` to be a distinct ``MSKDN_PortWidget`` with the
        opposite direction on a different node, with no existing wire between
        them.

        Args:
            other: Candidate target object to test for compatibility.

        Returns:
            ``True`` if a new wire may connect this port to ``other``, else
            ``False``.
        """
        if not isinstance(other, MSKDN_PortWidget) or other is self:
            return False
        if other.is_output == self.is_output:
            return False
        if other.affiliated_node is self.affiliated_node:
            return False
        return not any(w.other_port(self) is other for w in self.wires)

    def refresh_wires(self):
        """Recompute line geometry for every wire attached to this port."""
        for wire in list(self.wires):
            wire.refresh()

    def mousePressEvent(self, event):
        """Begin a wire drag in the scene when pressed with the left button.

        Args:
            event: Qt graphics scene mouse press event.
        """
        if event.button() == Qt.MouseButton.LeftButton:
            self.scene().begin_wire_drag(self, event.scenePos())
            event.accept()
        else:
            super().mousePressEvent(event)


class MSKDN_NodeWidget(InlineExpressionExecutorMixin, QGraphicsRectItem):
    WIDTH = 140
    HEIGHT = 65

    def __init__(self, 
                 metanode: MSKDN_Metanode,
                 input_num: int = 1,
                 output_num: int = 1
                 ):
        super().__init__(
            affiliated_container=metanode,
            base_color=QApplication.palette().base().color().name(QColor.NameFormat.HexArgb)
        )
        self.metanode = metanode
        self.input_num = input_num
        self.output_num = output_num
        self.inputs: list[MSKDN_PortWidget] = []
        self.outputs: list[MSKDN_PortWidget] = []
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.title = QGraphicsSimpleTextItem(self)
        self.reset_title()
        self._relayout()

    def reset_title(self):
        font = QFont()
        font.setPointSize(20)
        self.title.setFont(font)
        self.title.setBrush(QApplication.palette().text())
        title = self.metanode.get_prim_node().address.value
        self.set_text("(no value)" if title is None else title)

    def _center_title(self):
        self.title.setPos(
            (self.WIDTH  - self.title.boundingRect().width()) / 2,
            (self.HEIGHT - self.title.boundingRect().height()) / 2
        )

    # ---- expression functions (the mixin's versions use style sheets, which a graphics item has not)
    def set_base(self):
        """Reset the node fill, border pen, and title styling to defaults."""
        self.setBrush(QColor(self.base_color))
        self.setPen(QPen())
        if hasattr(self, "title"):      # not yet there while the mixin initialises
            self.reset_title()

    def set_color(self, hex_code: str):
        """Set the node fill color.

        Args:
            hex_code: Color string accepted by ``QColor``.
        """
        self.setBrush(QColor(hex_code))

    def set_fontcolor(self, hex_code: str):
        """Set the node title text color.

        Args:
            hex_code: Color string accepted by ``QColor``.
        """
        self.title.setBrush(QColor(hex_code))

    def set_text(self, text: str):
        """Set the node title text and center it within the node rectangle.

        Args:
            text: Title text to display.
        """
        self.title.setText(text)
        self._center_title()

    def set_fontsize(self, fontsize: int):
        """Set the node title font size in pixels and re-center the title.

        Args:
            fontsize: Font size in pixels.
        """
        font = self.title.font()
        font.setPixelSize(fontsize)
        self.title.setFont(font)
        self._center_title()

    def set_padding(self, fontsize: int):
        """Ignore padding expressions, which are unsupported on graph nodes.

        Args:
            fontsize: Requested padding value in pixels (unused).
        """
        print("set_padding is not supported on graph nodes")

    def set_port_counts(self, input_num: int, output_num: int):
        """Update the number of input and output ports and relayout the node.

        Args:
            input_num: Desired number of input ports.
            output_num: Desired number of output ports.
        """
        self.input_num = input_num
        self.output_num = output_num
        self._on_ports_changed()

    def _on_ports_changed(self):
        self._relayout()

    def _sync_ports(self, ports: list[MSKDN_PortWidget], count: int, is_output: bool):
        while len(ports) < count:
            ports.append(MSKDN_PortWidget(self, is_output, len(ports)))
        while len(ports) > count:
            port = ports.pop()
            for wire in list(port.wires):
                wire.remove()
            if port.scene() is not None:
                port.scene().removeItem(port)
            else:
                port.setParentItem(None)

    def _relayout(self):
        self._sync_ports(self.inputs, self.input_num, is_output=False)
        self._sync_ports(self.outputs, self.output_num, is_output=True)
        self.setRect(0, 0, self.WIDTH, self.HEIGHT)
        for i, port in enumerate(self.inputs):
            port.setPos((self.WIDTH / (len(self.inputs) + 1)) * (i + 1), 0)
        for i, port in enumerate(self.outputs):
            port.setPos((self.WIDTH / (len(self.outputs) + 1)) * (i + 1), self.HEIGHT)
        self.refresh_wires()

    def refresh_wires(self):
        """Refresh all wires attached to this node's input and output ports."""
        for port in self.inputs + self.outputs:
            port.refresh_wires()

    def mouseDoubleClickEvent(self, event):
        """Open the node property editor on left double-click and apply changes.

        Updates ``expression`` and ``base_color`` when accepted, resets base
        styling, and re-evaluates the node's inline expression.

        Args:
            event: Qt graphics scene mouse double-click event.
        """
        if event.button() == Qt.MouseButton.LeftButton:
            dialog = NodePropertyEditor(node_widget=self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.expression = dialog.expr_widget.expression_editor.toPlainText()
                self.base_color = dialog.expr_widget.base_color
                self.set_base()
                self._eval_expressions()
        super().mouseDoubleClickEvent(event)

    def itemChange(self, change, value):
        """Refresh connected wires when the node's position changes.

        Args:
            change: Graphics item change type.
            value: Change-specific value passed by Qt.

        Returns:
            The value returned by ``QGraphicsRectItem.itemChange``.
        """
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.refresh_wires()
        return super().itemChange(change, value)

    def colorize_border(self, color: QColor):
        """Set the node border pen color.

        Args:
            color: Border color to apply.
        """
        self.setPen(color)

    def colorize_block(self, color: QColor):
        """Set the node fill brush color.

        Args:
            color: Fill color to apply.
        """
        self.setBrush(color)

    def set_border_thickness(self, thickness: int):
        """Set the width of the node's border pen.

        Args:
            thickness: Pen width in pixels.
        """
        pen = self.pen()
        pen.setWidth(thickness)
        self.setPen(pen)


class MSKDN_WireHandleWidget(QGraphicsEllipseItem):
    R = 5

    def __init__(self, wire):
        super().__init__(-self.R, -self.R, 2 * self.R, 2 * self.R, wire)
        self.setBrush(QApplication.palette().base())
        self.setPen(QPen(QApplication.palette().color(QPalette.ColorRole.Text), 1.5))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        """Accept mouse press events on the wire handle.

        Args:
            event: Qt graphics scene mouse press event.
        """
        event.accept()

    def mouseDoubleClickEvent(self, event):
        """Open the wire property editor on left double-click.

        Args:
            event: Qt graphics scene mouse double-click event.
        """
        if event.button() == Qt.MouseButton.LeftButton:
            WirePropertyEditor(wire_widget=self.parentItem()).exec()
        event.accept()


class MSKDN_WireWidget(QGraphicsLineItem):

    def __init__(self,
                 start_port: MSKDN_PortWidget,
                 end_port: Optional[MSKDN_PortWidget] = None,
                 edge: Optional[MSKDN_DirectionalEdge] = None
                 ):
        QGraphicsLineItem.__init__(self)
        self.start_port = start_port
        self.end_port = end_port
        self.edge = edge
        self.drag_pos: Optional[QPointF] = None
        self.setPen(QPen(QApplication.palette().color(QPalette.ColorRole.Text), 2))
        self.setZValue(-1)
        self.handle = MSKDN_WireHandleWidget(self)
        self.refresh()

    @property
    def upstream(self):
        return self.edge.upstream if self.edge is not None else None

    @property
    def downstream(self):
        return self.edge.downstream if self.edge is not None else None

    def other_port(self, port: MSKDN_PortWidget) -> Optional[MSKDN_PortWidget]:
        """Return the endpoint port opposite ``port`` on this wire.

        Args:
            port: One of the wire's endpoint ports.

        Returns:
            The opposite ``MSKDN_PortWidget``, or ``None`` if ``port`` is not
            connected to this wire.
        """
        if port is self.start_port:
            return self.end_port
        if port is self.end_port:
            return self.start_port
        return None

    def attach(self):
        """Register this wire in the ``wires`` list of its endpoint ports."""
        for port in (self.start_port, self.end_port):
            if port is not None and self not in port.wires:
                port.wires.append(self)

    def _detach(self):
        for port in (self.start_port, self.end_port):
            if port is not None and self in port.wires:
                port.wires.remove(self)

    def remove(self):
        """Detach this wire from its ports and remove it from the scene."""
        self._detach()
        if self.scene() is not None:
            self.scene().removeItem(self)

    def refresh(self):
        """Update the wire line endpoints and midpoint handle position."""
        p1 = self.start_port.scenePos()
        if self.end_port is not None:
            p2 = self.end_port.scenePos()
        else:
            p2 = self.drag_pos if self.drag_pos is not None else p1
        self.setLine(QLineF(p1, p2))
        self.handle.setVisible(self.end_port is not None)
        self.handle.setPos((p1 + p2) / 2)


class MSKDN_NodeScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_wire: Optional[MSKDN_WireWidget] = None

    def add_node(self,
                 metanode: MSKDN_Metanode,
                 input_num: int = 1,
                 output_num: int = 1,
                 pos: Optional[QPointF] = None
                 ):
        """Create a node widget for ``metanode``, add it to the scene, and return it.

        Args:
            metanode: Metanode backing the widget.
            input_num: Number of input ports to create.
            output_num: Number of output ports to create.
            pos: Initial scene position, or ``None`` for ``(0, 0)``.

        Returns:
            The newly created and added ``MSKDN_NodeWidget``.
        """
        node = MSKDN_NodeWidget(
            metanode=metanode,
            input_num=input_num,
            output_num=output_num
        )
        node.setPos(pos if pos is not None else QPointF(0, 0))
        self.addItem(node)

        return node

    def _connect_ports(self, a: MSKDN_PortWidget, b: MSKDN_PortWidget):
        if not a.can_connect(b):
            return None
        out, inp = (a, b) if a.is_output else (b, a)
        edge = MSKDN_DirectionalEdge(
            upstream=out.affiliated_node,
            downstream=inp.affiliated_node
        )
        wire = MSKDN_WireWidget(start_port=out, end_port=inp, edge=edge)
        wire.attach()
        self.addItem(wire)
        return wire

    def begin_wire_drag(self,
                        port: MSKDN_PortWidget,
                        scene_pos):
        """Start an interactive wire drag originating from ``port``.

        Args:
            port: Port where the wire drag starts.
            scene_pos: Initial cursor position in scene coordinates.
        """
        wire = MSKDN_WireWidget(start_port=port)
        wire.drag_pos = scene_pos
        wire.refresh()
        self.addItem(wire)
        self._drag_wire = wire

    def mouseMoveEvent(self, event):
        """Update the dragged wire endpoint while dragging, or forward the event.

        Args:
            event: Qt graphics scene mouse move event.
        """
        if self._drag_wire is not None:
            self._drag_wire.drag_pos = event.scenePos()
            self._drag_wire.refresh()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """Complete an active wire drag if released near a compatible port.

        Removes the temporary preview wire and connects ``start_port`` to the
        first compatible ``MSKDN_PortWidget`` within an 8-pixel hit box around
        the release position before forwarding the event.

        Args:
            event: Qt graphics scene mouse release event.
        """
        wire = self._drag_wire
        if wire is not None:
            self._drag_wire = None
            self.removeItem(wire)
            pos = event.scenePos()
            for item in self.items(QRectF(pos.x() - 8, pos.y() - 8, 16, 16)):
                if isinstance(item, MSKDN_PortWidget) and wire.start_port.can_connect(item):
                    self._connect_ports(wire.start_port, item)
                    break
        super().mouseReleaseEvent(event)