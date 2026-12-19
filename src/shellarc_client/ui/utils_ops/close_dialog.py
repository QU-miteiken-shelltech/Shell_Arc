from PySide6.QtWidgets import (
    QDialog, QLabel, QPushButton,
    QSlider, QVBoxLayout,
)
from PySide6.QtCore import Qt


class CloseConfirmDialog(QDialog):

  def __init__(self, parent=None):
    super().__init__(parent=parent)
    self.setWindowTitle("Confirm Quit")

    self.dialog_lo = QVBoxLayout()

    confirm_label = QLabel("Are you sure you want to quit ShellArc 2027?")
    self.dialog_lo.addWidget(confirm_label)
    self.dialog_lo.addSpacing(20)

    instruction_label = QLabel("Slide right to quit")
    self.dialog_lo.addWidget(instruction_label)

    self.confirm_slider = QSlider(Qt.Orientation.Horizontal)
    self.confirm_slider.setRange(0, 100)
    self.confirm_slider.setValue(0)
    self.confirm_slider.sliderReleased.connect(self.check_close)
    self.dialog_lo.addWidget(self.confirm_slider)

    self.dialog_lo.addSpacing(10)
    cancel_btn = QPushButton("Cancel")
    cancel_btn.clicked.connect(self.reject)
    self.dialog_lo.addWidget(cancel_btn)

    self.setLayout(self.dialog_lo)

  def check_close(self):
    if self.confirm_slider.value() >= 95:
      self.accept()
    else:
      self.confirm_slider.setValue(0)