from pathlib import Path
from functools import partial

from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QMessageBox
)

from shellarc_msk.mskob.container_obj import MSK_Container
from shellarc_engine.transfer import workflows
from shellarc_client.ui.task_ops.workflow_status_dialog import WorkflowStatusDialog

class TaskCallDialog(QDialog):
    def __init__(self, 
                 affiliation: MSK_Container, 
                 file_path: Path,
                 parent=None):
        super().__init__(parent=parent)
        self.affiliation = affiliation
        self.file_path = file_path
        self.workflow_status_dialog: WorkflowStatusDialog | None = None
        self.dialog_lo = QVBoxLayout()

        info_label = QLabel()
        info_label.setText(self._get_entity_values())
        self.dialog_lo.addWidget(info_label)

        file_path_label = QLabel(self.tr("File : {0}").format(file_path))
        self.dialog_lo.addWidget(file_path_label)

        btn_lo = QHBoxLayout()
        for call_action in workflows.available_actions():
            btn = QPushButton(call_action)
            btn.setAutoDefault(False)
            btn.clicked.connect(partial(self._call_workflow, call_action))
            btn_lo.addWidget(btn)
        self.dialog_lo.addLayout(btn_lo)

        self.setLayout(self.dialog_lo)

    def _get_entity_values(self) -> str:
        return "\n".join([f"{e.prop.prop_name} - {e.address.value}" for e in self.affiliation])

    def _call_workflow(self, call_action: str):
        try:
            workflow_future = workflows.run_workflow(call_action, self.affiliation, self.file_path)
        except Exception as e:
            QMessageBox.warning(self, self.tr("Workflow"), self.tr("Could not start the workflow.\n{0}").format(e))
            return
        # parented to the caller of this dialog, so that it outlives this modal dialog
        self.workflow_status_dialog = WorkflowStatusDialog(
            call_action=call_action,
            workflow_future=workflow_future,
            parent=self.parentWidget()
        )
        self.accept()
        self.workflow_status_dialog.show()

