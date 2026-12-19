import importlib

from PySide6.QtWidgets import (
    QMainWindow, QPushButton, QTabWidget,
    QDialog
)

from shellarc_engine.config.io_config import ReadProfileConfig
from shellarc_client.ui.utils_ops.close_dialog import CloseConfirmDialog

SHELLARC_UI_MODULES = {
    "INSPECT" : ("inspect_ops.inspect_ops_ui", "InspectOpsUi"),
    "DATA" : ("data_ops.data_ops_ui", "DataOpsUi"),
    "CONFIG" : ("config_ops.config_ops_ui", "ConfigOpsUi"),
    "TASK" : ("task_ops.task_ops_ui", "TaskOpsUi"),
    "CHAT" : ("chat_ops.chat_ops_ui", "ChatOpsUi"),
    "TABLE" : ("table_ops.table_ops_ui", "TableOpsUi"),
    "GRAPH" : ("graph_ops.graph_ops_ui", "GraphOpsUi"),
    "PACKAGE" : ("package_ops.package_ops_ui", "PackageOpsUi"),
    "LAUNCHER" : ("launcher_ops.launcher_ops_ui", "LauncherOpsUi")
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
        module_subpath = module_info[0]
        ui_entry_class_name = module_info[1]
        try:
            module = importlib.import_module(f"shellarc_client.ui.{module_subpath}")
            ui_entry_class = getattr(module, ui_entry_class_name)
            return ui_entry_class
        except ImportError:
            raise ImportError(f"Module {module} does not exist")

    def load_ui_module(self, module: str):
        ui_entry_class = self.import_ui_module(module=module)
        ops_tab = ui_entry_class()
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

        for module_name in custom_order:
            if module_name in loaded_ui:
                continue
            self.load_ui_module(module=module_name)
            loaded_ui.append(module_name)

        for module_name in default_order:
            if module_name in loaded_ui:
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
        if not hasattr(self, "task_ops_tab"):
            return
        if current_tab_widget == self.task_ops_tab:
            self.task_ops_tab.build_ui()

    def closeEvent(self, event):
        close_confirm_dialog = CloseConfirmDialog(parent=self)
        result = close_confirm_dialog.exec()
        if result != QDialog.DialogCode.Accepted:
            event.ignore()
            return
        super().closeEvent(event)
