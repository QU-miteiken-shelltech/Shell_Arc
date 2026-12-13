from PySide6.QtCore import Signal, QObject

class CaptureSignal(QObject):
    capture_buffer_updated_signal = Signal(str)

capture_signal = CaptureSignal()