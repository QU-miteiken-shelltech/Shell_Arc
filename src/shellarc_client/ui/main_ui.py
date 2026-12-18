from PySide6.QtWidgets import QMainWindow, QPushButton, QTabWidget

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

    def _init_tabs(self):
        if self.is_inspect_mode:
            from shellarc_client.ui.inspect_ops.inspect_ops_ui import InspectOpsUi
            print("INSPECT")
            inspect_ops_tab = InspectOpsUi()
            self.tab_widget.addTab(inspect_ops_tab, self.tr("Inspect"))
            return

        if self.is_clean_mode:
            print("DATA")
            from shellarc_client.ui.data_ops.data_ops_ui import DataOpsUi
            data_ops_tab = DataOpsUi()
            self.tab_widget.addTab(data_ops_tab, self.tr("Data"))

            print("CONFIG")
            from shellarc_client.ui.config_ops.config_ops_ui import ConfigOpsUi
            config_ops_tab = ConfigOpsUi()
            self.tab_widget.addTab(config_ops_tab, self.tr("Config"))
            return

        # print("CALL")
        # from shellarc_client.ui.call_ops.call_ops_ui import CallOpsUi
        # call_ops_tab = CallOpsUi()
        # self.tab_widget.addTab(call_ops_tab, self.tr("Call"))

        print("TASK")
        from shellarc_client.ui.task_ops.task_ops_ui import TaskOpsUi
        self.task_ops_tab = TaskOpsUi()
        self.tab_widget.addTab(self.task_ops_tab, self.tr("Task"))

        print("CHAT")
        from shellarc_client.ui.chat_ops.chat_ops_ui import ChatOpsUi
        task_ops_tab = ChatOpsUi()
        self.tab_widget.addTab(task_ops_tab, self.tr("Chat"))

        print("TABLE")
        from shellarc_client.ui.table_ops.table_ops_ui import TableOpsUi
        table_ops_tab = TableOpsUi()
        self.tab_widget.addTab(table_ops_tab, self.tr("Table"))

        print("GRAPH")
        from shellarc_client.ui.graph_ops.graph_ops_ui import GraphOpsUi
        graph_ops_tab = GraphOpsUi()
        self.tab_widget.addTab(graph_ops_tab, self.tr("Graph"))

        print("PACKAGE")
        from shellarc_client.ui.package_ops.package_ops_ui import PackageOpsUi
        package_ops_tab = PackageOpsUi()
        self.tab_widget.addTab(package_ops_tab, self.tr("Package"))

        print("LAUNCH")
        from shellarc_client.ui.launcher_ops.launcher_ops_ui import LauncherOpsUi
        launcher_ops_tab = LauncherOpsUi()
        self.tab_widget.addTab(launcher_ops_tab, self.tr("Launcher"))

        print("LOGIN")
        from shellarc_client.ui.init_ops.login_ui import LoginDialog
        from shellarc_engine.transfer import access_auth
        self.login_dialog_cls = LoginDialog
        self.access_auth = access_auth
        from shellarc_engine.config.read_config import ReadClientConfig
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
