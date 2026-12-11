from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

class InitSettingPage(QWidget):
    """One page of InitSettingDialog."""

    complete_changed = Signal()     # emit when the result of is_complete() may have changed

    def is_complete(self) -> bool:
        """Whether the user may leave this page with "Next" / "Finish"."""
        return True

    def commit(self) -> bool:
        """Called on "Finish". Returns False to keep the dialog open on this page."""
        return True
