import importlib.util
import sys
import ast
import traceback
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from shellarc_engine.engine_lock import EngineExclusiveLock
from shellarc_msk.mskut.path_solver import MSKUT_PathSolver

# One worker: MSK keeps process-global state, so workflows must not run at the same time.
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="shellarc-workflow")


def _get_workflow_config(file_path: str):
  var_name = "SHELLARC_WORKFLOW_CONFIG"
  with open(file_path, "r", encoding="utf-8") as f:
    tree = ast.parse(f.read(), filename=file_path)

  for node in tree.body:
    if isinstance(node, ast.Assign):
      for target in node.targets:
        if isinstance(target, ast.Name) and target.id == var_name:
          return ast.literal_eval(node.value)
    elif isinstance(node, ast.AnnAssign):
      if isinstance(node.target, ast.Name) and node.target.id == var_name:
        if node.value is not None:
          return ast.literal_eval(node.value)

  return None

def available_workflows() -> list[dict[Literal["display_name", "action_func", "self_filepath", "order"], str | None]]:
    """List the workflow actions declared by the scripts in ``client/workflows``.

    Each script declares its actions in a literal ``SHELLARC_WORKFLOW_CONFIG`` list; it is
    read without running the script. Files starting with ``_`` are skipped.

    Returns:
        List of ``{"display_name", "action_func", "self_filepath", "order"}`` dicts, in file name order.
    """
    workflow_configs = []
    workflows_dir = MSKUT_PathSolver().mskfs_client / "workflows"
    for py_file in sorted(workflows_dir.glob("*.py")):
        if py_file.name.startswith("_"):
            continue
        try:
            configs = _get_workflow_config(str(py_file))
        except (OSError, SyntaxError, ValueError):
            print(f"[workflow] could not read {py_file}", file=sys.stderr)
            traceback.print_exc()
            continue
        if configs is None:
            continue
        for config in configs:
            config["self_filepath"] = str(py_file)
            if "order" not in config or not isinstance(config["order"], int):
               config["order"] = None
        workflow_configs.extend(configs)

    return workflow_configs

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

def _run_workflow_job(action: str, file_path: Path, func_name: str, *args, **kwargs):
    # Nobody has to wait on the future, so a failure is logged here or it would be silent.
    try:
        with EngineExclusiveLock(timeout=None):     # the engine is ours until the workflow ends
            return _run_workflow_func(file_path, func_name, *args, **kwargs)
    except BaseException:
        print(f"[workflow] action {action} failed", file=sys.stderr)
        traceback.print_exc()
        raise

def run_workflow(
      action_config: dict[Literal["display_name", "action_func", "self_filepath", "order"], str | None]
      , *args, **kwargs
      ) -> Future:
    """Start a workflow action on the workflow worker thread.

    Loads the script of ``action_config`` and invokes its function with ``*args`` and
    ``**kwargs``. Loading and running happen on a background thread, holding the engine
    lock; actions are queued and run one at a time.

    Args:
        action_config: One entry returned by ``available_workflows()``.
        *args: Positional arguments forwarded to the workflow function.
        **kwargs: Keyword arguments forwarded to the workflow function.

    Returns:
        Future resolving to the workflow function's return value. Errors from
        loading or running the script are logged and set on the future.

    Raises:
        ValueError: If ``"self_filepath"`` or ``"action_func"`` is missing, or the
            workflow file does not exist.
    """
    workflow_file_path = action_config.get("self_filepath")
    workflow_func_name = action_config.get("action_func")
    if workflow_file_path is None or workflow_func_name is None:
        raise ValueError(f"'action_func' of workflow action {action_config.get('display_name')} is not defined properly")
    workflow_file_path = MSKUT_PathSolver().mskfs_client / "workflows" / str(workflow_file_path)
    if not workflow_file_path.exists():
        raise ValueError(f"Designated workflow file ({workflow_file_path}) not found")
    return _executor.submit(
        _run_workflow_job,
        action_config["display_name"],
        workflow_file_path,
        workflow_func_name,
        *args, **kwargs
    )
