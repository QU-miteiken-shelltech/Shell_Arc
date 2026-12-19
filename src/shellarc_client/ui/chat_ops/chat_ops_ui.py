from collections.abc import Callable
from datetime import datetime

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QScrollArea, QLabel
)
from shellarc_chatops import ChatOpsWidget

from shellarc_msk.mskob.container_obj import MSK_Container
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.property_obj import MSK_Property
from shellarc_msk.mskob.type_obj import MSK_Type
from shellarc_engine.config.io_config import ReadProfileConfig
from shellarc_engine.mount import mount_file_manager
from shellarc_client.ui.graph_ops.graph_ops_ui import GraphOpsUi
from shellarc_client.ui.graph_ops.node_editor import MSKDN_NodeScene
from shellarc_client.ui.task_ops.task_display_chip import TaskDisplayChip
from shellarc_client.ui.task_ops.task_ops_ui import TaskOpsUi
from shellarc_client.style.widgets import muted_label

def pivot_property_names() -> tuple[str, str]:
    """Return the configured pivot property name and type name for chat channels.

    Reads ``chat_ops.pivot_property`` from ``profile_config.json``, which
    identifies the property whose value serves as a channel's ``channel_pivot``.

    Returns:
        A ``(property_name, type_name)`` tuple, or ``("", "")`` when not set.
    """
    prop = ReadProfileConfig.get_config_item("chat_ops", "pivot_property")
    return (str(prop[0]), str(prop[1])) if prop else ("", "")


class ChatGraphPanel(QWidget):
    """The graph of the cut of the open channel: GraphOpsUi with its field and pivot set from outside."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(380)
        self.prop_name, self.type_name = pivot_property_names()
        self.scenes: dict[str, MSKDN_NodeScene] = {}    # one canvas for each cut

        lo = QVBoxLayout()
        lo.setContentsMargins(0, 12, 0, 0)
        lo.setSpacing(0)
        self.title = QLabel()
        self.title.setProperty("role", "heading")
        self.title.setContentsMargins(12, 0, 12, 0)
        self.title.setWordWrap(True)
        lo.addWidget(self.title)
        self.graph = GraphOpsUi()
        lo.addWidget(self.graph)
        self.setLayout(lo)

        # these follow the channel
        for combo in (self.graph.field_combo, self.graph.pivot_property_combo, self.graph.pivot_value_combo):
            combo.setEnabled(False)
        with QSignalBlocker(self.graph.pivot_property_combo), QSignalBlocker(self.graph.pivot_value_combo):
            self.graph.field_combo.setCurrentText(
                str(ReadProfileConfig.get_config_item("file_linkage", "record_field"))
            )
            self.graph.pivot_property_combo.setCurrentIndex(self._find_pivot_property())

    def _find_pivot_property(self) -> int:
        combo = self.graph.pivot_property_combo
        for i in range(combo.count()):
            prop = combo.itemData(i)
            if (prop.prop_name, prop.prop_type.type_name) == (self.prop_name, self.type_name):
                return i
        return -1

    def set_pivot(self, pivot: str):
        """Update the graph panel for the given channel pivot value.

        Refreshes available pivot values and metanodes, updates the panel title,
        switches to or creates the ``MSKDN_NodeScene`` for ``pivot``, and
        enables the graph view only when the pivot exists in the data.

        Args:
            pivot: Pivot value identifying the active channel cut.
        """
        graph = self.graph
        index = -1
        with QSignalBlocker(graph.pivot_value_combo):
            if pivot and graph.pivot_property_combo.currentIndex() >= 0:
                graph.switch_pivot_property()   # reads the values again: cuts may have been added
                index = graph.pivot_value_combo.findText(pivot)
            graph.pivot_value_combo.setCurrentIndex(index)
        if index >= 0:
            graph.switch_pivot_value()
            graph.switch_display_property()
            self.title.setText(f"{self.prop_name} : {pivot}")
        else:
            graph.available_metanodes = []
            self.title.setText(
                self.tr("Set chat_ops.pivot_property in profile_config.json") if not self.prop_name else
                self.tr("{0} : {1} (not found in the data)").format(self.prop_name, pivot) if pivot
                else self.tr("{0} : not set for this channel").format(self.prop_name)
            )
        if pivot not in self.scenes:
            self.scenes[pivot] = MSKDN_NodeScene(graph)
        graph.scene = self.scenes[pivot]
        graph.view.setScene(graph.scene)
        graph.setEnabled(index >= 0)


class ChatTaskChips(TaskOpsUi):
    """The tracking files of the cut of the open channel. What the chips do is in TaskOpsUi."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(150)
        self.pivot = ""

    def set_pivot(self, pivot: str):
        """Set the active channel pivot and rebuild chips if visible.

        Args:
            pivot: Pivot value identifying the active channel cut.
        """
        self.pivot = pivot
        if self.isVisible():
            self.build_ui()

    def showEvent(self, event):
        """Rebuild the chip list when the widget becomes visible.

        Ensures tracking file changes made in the Task tab are reflected.

        Args:
            event: Qt show event.
        """
        super().showEvent(event)
        self.build_ui()     # the files may have been changed in the Task tab

    def build_ui(self):
        """Rebuild the scrollable list of task chips for the current pivot."""
        self._clear_layout(self.lo)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_widget = QWidget()
        chips_lo = QVBoxLayout(scroll_widget)
        scroll_area.setWidget(scroll_widget)
        files = self._files_of_pivot()
        for file_path, container in files:
            chip = TaskDisplayChip(
                file_path=file_path,
                affiliated_container=container,
                display_type=TaskDisplayChip.TaskDisplayType.STAGED_ZONE,
                allow_custom_tag=True,
                master_ui_widget=self
            )
            chip.mount_status_changed_sig.connect(self._mount_status_changed)
            chips_lo.addWidget(chip)
        if not files:
            chips_lo.addWidget(muted_label(self.tr("No files")))
        chips_lo.addStretch()
        self.lo.addWidget(scroll_area)

    def _files_of_pivot(self) -> list[tuple[str, MSK_Container]]:
        if not self.pivot:
            return []
        prop_name, type_name = pivot_property_names()
        if not prop_name:
            return []
        pivot_property = MSK_Property(prop_type=MSK_Type(type_name=type_name), prop_name=prop_name)
        field_name = ReadProfileConfig.get_config_item("file_linkage", "record_field")
        files = []
        for file_path, file_info in mount_file_manager.get_mount_file_info()["tracking"].items():
            affiliation = file_info.get("affiliation", None)
            if not affiliation:
                continue
            container = MSK_Container(field_name=field_name, container_index=MSK_HexIndex(affiliation))
            if container.request_entity(requesting_prop=pivot_property).address.value == self.pivot:
                files.append((file_path, container))
        return files


class ChatOpsUi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.is_initialized = False

    def build_ui(self):
        self.lo = QVBoxLayout(self)
        self.lo.setContentsMargins(0, 0, 0, 0)
        self.graph_panel = ChatGraphPanel()
        self.task_chips = ChatTaskChips()
        self.chat = ChatOpsWidget(
            space=str(ReadProfileConfig.get_config_item("chat_ops", "space") or ""),
            bottom_widget=self.task_chips,
            side_widget=self.graph_panel
        )
        self.lo.addWidget(self.chat)
        self.chat.channel_pivot_changed.connect(self._on_pivot_changed)
        self._on_pivot_changed(self.chat.channel_pivot)
        self.is_initialized = True

    def chat_history(self) -> dict[str, dict]:
        """Return the chat history already loaded on this machine.

        Passes through to ``ChatOpsWidget.chat_history``. Message contents are
        written by other users, so treat them as untrusted input.

        Returns:
            ``{room_id: {"name", "category", "channel_pivot", "messages"}}``,
            or ``{}`` before login and loading are complete.
        """
        return self.chat.chat_history()

    def load_chat_history(self, channel: str, since: datetime | None = None,
                          until: datetime | None = None, *,
                          callback: Callable[[dict | None, str], None]) -> bool:
        """Load the history of one channel from the server asynchronously.

        Passes through to ``ChatOpsWidget.load_chat_history``.

        Args:
            channel: Room ID (``!...``) or ``channel_pivot`` value.
            since: Oldest timestamp to include, or None for the beginning.
            until: Newest timestamp to include, or None for the latest.
            callback: Called once as ``callback(result, error)``.

        Returns:
            False when not logged in or the channel is not found, in which case
            ``callback`` is not called.
        """
        return self.chat.load_chat_history(channel, since, until, callback=callback)

    def _on_pivot_changed(self, pivot: str):
        self.graph_panel.set_pivot(pivot)
        self.task_chips.set_pivot(pivot)
