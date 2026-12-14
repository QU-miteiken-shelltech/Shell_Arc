import importlib
import sys
from pathlib import Path

from shellarc_engine.config.read_config import ReadClientConfig
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver

def available_actions() -> list[str]:
    """List registered workflow action names from client configuration.

    Returns:
        List of action keys configured under ``"call_actions"``.
    """
    call_actions = ReadClientConfig.get_config_item("call_actions")
    return [x for x in call_actions]

def _run_workflow_func(
        file_path: str, 
        func_name: str,
        *args, **kwargs):
    path = Path(file_path).resolve()
    module_name = path.stem
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Read file failed : {file_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)

    func = getattr(module, func_name)
    if not func:
        raise ValueError(f"Designated workflow function ({func_name}) not found")
    return func(*args, **kwargs)

def run_workflow(action: str, *args, **kwargs):
    """Execute a registered workflow action by dynamically loading its script.

    Looks up ``action`` under ``"call_actions"`` in client config, loads the
    module from ``mskfs_client / "workflows"``, and invokes its configured
    function with ``*args`` and ``**kwargs``.

    Args:
        action: Registered workflow action name.
        *args: Positional arguments forwarded to the workflow function.
        **kwargs: Keyword arguments forwarded to the workflow function.

    Raises:
        ValueError: If ``action`` is unregistered, its ``"filepath"`` or
            ``"function"`` config entry is missing, the workflow file does not
            exist, or the module/function cannot be loaded.
    """
    call_actions = ReadClientConfig.get_config_item("call_actions")
    call_action = call_actions.get(action, None)
    if call_action is None:
        raise ValueError("Unregistered action is not callable")
    workflow_file_path = call_action.get("filepath", None)
    workflow_func_name = call_action.get("function", None)
    if workflow_file_path is None or workflow_func_name is None:
        raise ValueError(f"'filepath' and/or 'function' of workflow action {action} is not defined properly")
    workflow_file_path = MSKUT_PathSolver().mskfs_client / "workflows" / str(workflow_file_path)
    if not workflow_file_path.exists():
        raise ValueError(f"Designated workflow file ({workflow_file_path}) not found")
    _run_workflow_func(
        workflow_file_path,
        workflow_func_name,
        *args, **kwargs
    )
    