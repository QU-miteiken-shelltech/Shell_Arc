from concurrent.futures import Future

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QProgressBar
)


class WorkflowStatusDialog(QDialog):
    """Shows the state of a workflow running on the engine, by polling its remote Future."""
    workflow_done = Signal()

    def __init__(self, call_action: str, workflow_future: Future, parent=None):
        super().__init__(parent=parent)
        self.workflow_future = workflow_future
        self.setWindowTitle(self.tr("Workflow : {0}").format(call_action))
        self.setMinimumWidth(360)

        self.dialog_lo = QVBoxLayout()

        self.status_label = QLabel(self.tr("Waiting to start..."))
        self.status_label.setProperty("role", "heading")
        self.dialog_lo.addWidget(self.status_label)

        self.workflow_progress_bar = QProgressBar()
        self.workflow_progress_bar.setRange(0, 0)
        self.workflow_progress_bar.setTextVisible(False)
        self.dialog_lo.addWidget(self.workflow_progress_bar)

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        self.dialog_lo.addWidget(self.error_label)

        btn_lo = QHBoxLayout()
        btn_lo.addStretch()
        close_btn = QPushButton(self.tr("Close"))
        close_btn.setAutoDefault(False)
        close_btn.clicked.connect(self.close)
        btn_lo.addWidget(close_btn)
        self.dialog_lo.addLayout(btn_lo)

        self.setLayout(self.dialog_lo)

        # the timer keeps running while the dialog is closed, so the result is still shown
        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(500)
        self.poll_timer.timeout.connect(self._poll_workflow_future)
        self.poll_timer.start()

    def _poll_workflow_future(self):
        try:
            if not self.workflow_future.done():
                if self.workflow_future.running():
                    self.status_label.setText(self.tr("Running..."))
                return
            workflow_error = self.workflow_future.exception()
            if workflow_error is None:
                self.status_label.setText(self.tr("Completed"))
            else:
                self.status_label.setText(self.tr("Failed"))
                self.error_label.setText(f"{workflow_error.__class__.__name__}: {workflow_error}")
                self.error_label.show()
        except Exception as e:
            self.status_label.setText(self.tr("Could not get the workflow status"))
            self.error_label.setText(f"{type(e).__name__}: {e}")
            self.error_label.show()

        self.poll_timer.stop()
        self.workflow_progress_bar.hide()
        self.show()
        self.raise_()
        self.workflow_done.emit()
