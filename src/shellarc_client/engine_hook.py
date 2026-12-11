import os
import sys
import types
import tempfile
import importlib.abc
import importlib.machinery
from multiprocessing.managers import BaseManager

_INSTALLED = False

class _UnifiedManager(BaseManager):
    pass

class _RemotePackagesFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, target_pkgs: tuple[str, ...], address: str, authkey: bytes):
        self.target_pkgs = target_pkgs
        self.address = address
        self.authkey = authkey
        self._manager: _UnifiedManager | None = None
        self._registry_map: dict[str, list[str]] = {}

    def _ensure_connected(self):
        if self._manager is not None:
            return
        _UnifiedManager.register("_get_registry_map")
        mgr = _UnifiedManager(address=self.address, authkey=self.authkey)
        mgr.connect()
        self._registry_map = mgr._get_registry_map()

        for modname, members in self._registry_map.items():
            for attr_name in members:
                _UnifiedManager.register(f"{modname}:{attr_name}")

        self._manager = mgr

    def find_spec(self, fullname: str, path, target=None):
        if any(
            fullname == pkg or fullname.startswith(pkg + ".")
            for pkg in self.target_pkgs
        ):
            return importlib.machinery.ModuleSpec(fullname, self, is_package=True)
        return None

    def create_module(self, spec):
        mod = types.ModuleType(spec.name)
        mod.__path__ = []
        return mod

    def exec_module(self, module):
        self._ensure_connected()
        modname = module.__name__
        members = self._registry_map.get(modname, [])

        for attr_name in members:
            reg_key = f"{modname}:{attr_name}"
            setattr(module, attr_name, getattr(self._manager, reg_key))

def ipc_address() -> str:
    if os.name == "nt":
        return r"\\.\pipe\shellarc_unified_service"
    else:
        return os.path.join(tempfile.gettempdir(), "shellarc_unified_service.sock")

def install_shellarc_engine():
    global _INSTALLED
    if _INSTALLED:
        return
    finder = _RemotePackagesFinder(
        target_pkgs=("shellarc_engine", "shellarc_msk"),
        address=ipc_address(),
        authkey=b"secret_key",
    )
    sys.meta_path.insert(0, finder)
    _INSTALLED = True
