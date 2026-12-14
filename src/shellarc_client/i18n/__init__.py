"""Translations of the client. The code is written in English; other languages are
shellarc_<language>.ts (edited) and .qm (loaded) files in this folder.

After changing a text in the code (see README.md):
    uv run pyside6-lupdate <sources> -ts src/shellarc_client/i18n/shellarc_ja.ts
    uv run pyside6-lrelease src/shellarc_client/i18n/shellarc_ja.ts
"""
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

I18N_DIR = Path(__file__).resolve().parent


def install_translators(app: QApplication, language: str | None = None) -> QLocale:
    """Install Qt and application translators onto the application.

    Translates into ``language`` (e.g., "ja"), or into the language of the OS
    when omitted. Must be called before any widget is made; without a matching
    translation, the English texts are shown.

    Args:
        app: Qt application instance to install the translators on.
        language: Target language code (e.g., "ja"), or None to use the system
            locale.

    Returns:
        The resolved QLocale set as the default locale.
    """
    locale = QLocale(language) if language else QLocale.system()
    QLocale.setDefault(locale)
    qt_dir = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    # "qtbase" has the texts of Qt's own dialogs and buttons (Yes, No, ...)
    for name, folder in (("qtbase", qt_dir), ("shellarc", str(I18N_DIR))):
        translator = QTranslator(app)
        if translator.load(locale, name, "_", folder):
            app.installTranslator(translator)
    return locale
