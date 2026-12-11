import importlib
import inspect
import pkgutil
import tempfile
import os
from multiprocessing.managers import BaseManager

import shellarc_engine
import shellarc_msk

class UnifiedManager(BaseManager):
    pass

def register_packages(root_packages: list):
    registry_map = {}  # {"module name": ["class name", ...]}
    target_prefixes = tuple(pkg.__name__ for pkg in root_packages)

    for root_pkg in root_packages:
        module_names = [root_pkg.__name__]
        for _, modname, _ in pkgutil.walk_packages(
            root_pkg.__path__, prefix=root_pkg.__name__ + "."
        ):
            module_names.append(modname)

        for modname in module_names:
            try:
                mod = importlib.import_module(modname)
            except Exception as e:
                print(f"スキップ ({modname}): {e}")
                continue

            members = []
            for attr_name, obj in inspect.getmembers(mod):
                if attr_name.startswith("_"):
                    continue

                obj_mod = getattr(obj, "__module__", "") or ""
                if obj_mod.startswith(target_prefixes) and (
                    inspect.isclass(obj) or inspect.isfunction(obj)
                ):
                    reg_key = f"{modname}:{attr_name}"
                    UnifiedManager.register(reg_key, obj)
                    members.append(attr_name)

            registry_map[modname] = members

    UnifiedManager.register("_get_registry_map", callable=lambda: registry_map)

def ipc_address() -> str:
    if os.name == "nt":
        return r"\\.\pipe\shellarc_unified_service"
    else:
        return os.path.join(tempfile.gettempdir(), "shellarc_unified_service.sock")

def boot_server():
    register_packages([shellarc_engine, shellarc_msk])
    manager = UnifiedManager(
        address=ipc_address(),
        authkey=b"secret_key",
    )
    print("shellarc_engine started")
    manager.get_server().serve_forever()

if __name__ == "__main__":
    boot_server()