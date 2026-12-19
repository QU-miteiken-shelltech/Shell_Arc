import importlib

from PySide6.QtWidgets import (
    QMainWindow, QPushButton, QTabWidget,
    QDialog
)

from shellarc_engine.config.io_config import ReadProfileConfig
from shellarc_client.ui.utils_ops.close_dialog import CloseConfirmDialog

SHELLARC_UI_MODULES = {
    "INSPECT" : ("inspect_ops", "InspectOpsUi"),
    "DATA" : ("data_ops", "DataOpsUi"),
    "CONFIG" : ("config_ops", "ConfigOpsUi"),
    "TASK" : ("task_ops", "TaskOpsUi"),
    "CHAT" : ("chat_ops", "ChatOpsUi"),
    "TABLE" : ("table_ops", "TableOpsUi"),
    "GRAPH" : ("graph_ops", "GraphOpsUi"),
    "PACKAGE" : ("package_ops", "PackageOpsUi"),
    "LAUNCHER" : ("launcher_ops", "LauncherOpsUi")
}

class MainWindow(QMainWindow):
    def __init__(self, 
                 is_clean_mode: bool=False,
                 is_inspect_mode: bool=False):
        super().__init__()
        self.is_clean_mode = is_clean_mode
        self.is_inspect_mode = is_inspect_mode

        self.setWindowTitle("ShellArc 2027")
        self.setMinimumSize(950,650)
        self.resize(1100, 720)
        # self.showMaximized()

        self.tab_widget = QTabWidget()
        self.tab_widget.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self.tab_widget)

        self._init_tabs()

    def import_ui_module(self, module: str):
        module_info = SHELLARC_UI_MODULES.get(module, None)
        if module_info is None:
            return
        module_opsname = module_info[0]
        ui_entry_class_name = module_info[1]
        try:
            module = importlib.import_module(f"shellarc_client.ui.{module_opsname}.{module_opsname}_ui")
            ui_entry_class = getattr(module, ui_entry_class_name)
            return ui_entry_class
        except ImportError:
            raise ImportError(f"Module {module} does not exist")

    def load_ui_module(self, module: str):
        ui_entry_class = self.import_ui_module(module=module)
        ops_tab = ui_entry_class()
        setattr(self, module, ops_tab)
        self.tab_widget.addTab(ops_tab, module.capitalize())
        print(module)


    def _init_tabs(self):
        if self.is_inspect_mode:
            self.load_ui_module(module="INSPECT")
            return

        if self.is_clean_mode:
            self.load_ui_module(module="DATA")
            self.load_ui_module(module="CONFIG")
            return

        default_order = [
            "TASK", "CHAT", "TABLE", "GRAPH", "PACKAGE", "LAUNCHER"
        ]
        loaded_ui = []

        custom_order = ReadProfileConfig.get_config_item("tab_order")
        excluded_ops = ReadProfileConfig.get_config_item("excluded_ops")
        excluded_ops = excluded_ops if excluded_ops else []

        for module_name in custom_order:
            if module_name in loaded_ui:
                continue
            self.load_ui_module(module=module_name)
            loaded_ui.append(module_name)

        if "EXCEPT_INCLUDED" not in excluded_ops:
            for module_name in default_order:
                if module_name in loaded_ui or module_name in excluded_ops:
                    continue
                self.load_ui_module(module=module_name)

        print("LOGIN")
        from shellarc_client.ui.init_ops.login_ui import LoginDialog
        from shellarc_engine.transfer import access_auth
        self.login_dialog_cls = LoginDialog
        self.access_auth = access_auth
        from shellarc_engine.config.io_config import ReadClientConfig
        self.client_config = ReadClientConfig
        self.login_button = QPushButton()
        self.login_button.clicked.connect(self._open_login)
        self._show_user()
        self.tab_widget.setCornerWidget(self.login_button)

        print("START")

    def _open_login(self):
        self.login_dialog_cls(self).exec()
        self._show_user()

    def _show_user(self):
        user = self.access_auth.current_user()
        if not user:
            self.login_button.setText(self.tr("Log in"))
            return
        user_name = self.client_config.get_config_item("user_name")
        self.login_button.setText(user_name if isinstance(user_name, str) and user_name else str(user))
        self.login_button.adjustSize()

    def _on_tab_changed(self, index: int):
        current_tab_widget = self.tab_widget.widget(index)
        if hasattr(self, "TASK"):
            task_ops = getattr(self, "TASK")
            if current_tab_widget == task_ops:
                task_ops.build_ui()
        if hasattr(self, "CHAT"):
            chat_ops = getattr(self, "CHAT")
            if current_tab_widget == chat_ops and not chat_ops.is_initialized:
                chat_ops.build_ui()

    def closeEvent(self, event):
        close_confirm_dialog = CloseConfirmDialog(parent=self)
        result = close_confirm_dialog.exec()
        if result != QDialog.DialogCode.Accepted:
            event.ignore()
            return
        super().closeEvent(event)
