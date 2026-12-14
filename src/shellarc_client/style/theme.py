"""The look of the client: colors here, shapes in modern.qss.

    apply_theme(app)                # dark; once, right after the QApplication is made
    apply_theme(app, dark=False)    # light
"""
from pathlib import Path
from string import Template

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

QSS_PATH = Path(__file__).with_name("modern.qss")

LIGHT = {
    "window": "#f5f6f8",
    "base": "#ffffff",
    "surface": "#ffffff",
    "hover": "#eef0f4",
    "pressed": "#e2e5eb",
    "border": "#dde0e6",
    "border_strong": "#c3c8d2",
    "text": "#1d2129",
    "text_muted": "#656d7a",
    "text_disabled": "#a6acb8",
    "accent": "#4c6ef5",
    "accent_hover": "#3b5bdb",
    "accent_text": "#ffffff",
    "selection": "#dbe4ff",
    "danger": "#e03131",
}

DARK = {
    "window": "#1b1d22",
    "base": "#22252b",
    "surface": "#2a2e36",
    "hover": "#333843",
    "pressed": "#3c424e",
    "border": "#373c46",
    "border_strong": "#4b5260",
    "text": "#e6e8ec",
    "text_muted": "#9aa2b1",
    "text_disabled": "#636b79",
    "accent": "#5c7cfa",
    "accent_hover": "#748ffc",
    "accent_text": "#ffffff",
    "selection": "#33407a",
    "danger": "#e8590c",
}


def _palette(c: dict[str, str]) -> QPalette:
    """The same colors for what the style sheet does not cover (and for custom painting)."""
    palette = QPalette()
    Role = QPalette.ColorRole
    for role, name in [
        (Role.Window, "window"), (Role.WindowText, "text"),
        (Role.Base, "base"), (Role.AlternateBase, "window"),
        (Role.Text, "text"), (Role.PlaceholderText, "text_muted"),
        (Role.Button, "surface"), (Role.ButtonText, "text"),
        (Role.ToolTipBase, "surface"), (Role.ToolTipText, "text"),
        (Role.Highlight, "accent"), (Role.HighlightedText, "accent_text"),
        (Role.Link, "accent"),
    ]:
        palette.setColor(role, QColor(c[name]))
    for role in (Role.WindowText, Role.Text, Role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(c["text_disabled"]))
    return palette


def apply_theme(app: QApplication, dark: bool=True) -> None:
    """Apply the Fusion style, palette, and QSS stylesheet to the application.

    Args:
        app: Qt application instance to style.
        dark: Whether to apply the dark theme; uses the light theme if False.
    """
    app.setStyle("Fusion")      # looks the same on macOS, Windows and Linux
    # also for what the OS draws, e.g. the title bar
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light)
    colors = DARK if dark else LIGHT
    app.setPalette(_palette(colors))
    qss = Template(QSS_PATH.read_text(encoding="utf-8"))
    app.setStyleSheet(qss.substitute(colors, style_dir=QSS_PATH.parent.as_posix()))
