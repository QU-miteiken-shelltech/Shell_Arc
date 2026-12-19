import sys
import argparse
import time
from pathlib import Path

from shellarc_link.engine_hook import install_shellarc_engine
install_shellarc_engine()

from PySide6.QtWidgets import QApplication, QSplashScreen
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtCore import Qt, QCoreApplication

from shellarc_client.ui.init_ops.init_dialog import ensure_msk_root
from shellarc_client.style.theme import apply_theme
from shellarc_client.i18n import install_translators
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver


def main():
    """Launch the ShellArc client application.

    Parses CLI options, initializes Qt theming and translations, ensures the
    MSK root directory is configured, registers a debug-mode backup recovery
    hook if applicable, displays the splash screen, and enters the Qt event
    loop.
    """
    print("FIRST")
    parser = argparse.ArgumentParser()
    parser.add_argument("-c", "--clean", action="store_true", help="Clean start")
    parser.add_argument("-i", "--inspect", action="store_true", help="Inspector mode")
    parser.add_argument("-d", "--root", action="store_true", help="Force set root directory")
    parser.add_argument("--lang", help="UI language, e.g. ja or en (default: the OS setting)")
    args = parser.parse_args()

    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parents[2] / "resources/icon.png")))

    splash_img_path = Path(__file__).resolve().parents[2] / "resources/splash.png"
    splash_pixmap = QPixmap(splash_img_path)
    splash_pixmap = splash_pixmap.scaled(
        950, 950,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation
    )
    splash = QSplashScreen(splash_pixmap)
    splash.show()
    splash.showMessage(
        QCoreApplication.translate("Splash", "Resolving initial data ..."), 
        Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignCenter, 
        Qt.GlobalColor.white
    )
    splash.raise_()
    deadline = time.monotonic() + 0.08
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)

    apply_theme(app)
    install_translators(app, args.lang)

    if not ensure_msk_root(force_set=args.root):
        sys.exit(0)
    root = MSKUT_PathSolver().root_dir

    if __debug__ and (root / "msk").is_dir():
        import shutil
        import atexit
        shutil.copytree(src=root / "msk", dst=root / "msk_1", dirs_exist_ok=True)
        atexit.register(recover_space, root)

    if not (args.clean or args.inspect):
        from shellarc_engine.transfer import access_auth
        if access_auth.is_configured() and access_auth.current_user() is None:
            from shellarc_client.ui.init_ops.login_ui import LoginDialog
            splash.hide()
            LoginDialog().exec()    # "Later" starts without the login
            splash.show()
            app.processEvents()

    from shellarc_client.ui.main_ui import MainWindow
    window = MainWindow(is_clean_mode=args.clean, is_inspect_mode=args.inspect)
    window.show()
    splash.finish(window)

    sys.exit(app.exec())

def recover_space(root: Path):
    """Interactively restore the ``msk`` directory from its backup copy.

    Prompts on standard input to confirm restoring ``root / "msk_1"`` back to
    ``root / "msk"`` and removes the backup directory if confirmed.

    Args:
        root: Root workspace directory containing the ``msk`` and ``msk_1``
            directories.
    """
    backup = root / "msk_1"
    confirmation = str(input(f"Recover from backup dir ({backup})?"))
    if confirmation in ["Y", "y"]:
        import shutil
        shutil.copytree(src=backup, dst=root / "msk", dirs_exist_ok=True)
        shutil.rmtree(backup)
    print("Bye")

if __name__ == "__main__":
    main()