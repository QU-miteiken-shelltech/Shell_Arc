from typing import Optional
import json

from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
from shellarc_engine.config.read_config import ReadProfileConfig

cls_field_name : str | None = None
headers : dict[str, dict] = {"vertical": {}, "horizontal": {}}
cell_setters : list[dict] = []
cell_expanders : list[dict] = []

def set_field(field_name: str):
    """Set the active MSK field name for the current table capture session.

    Args:
        field_name: Name of the MSK field associated with the table.
    """
    global cls_field_name
    cls_field_name = field_name

def set_header(is_vertical: bool,
               header_pos: int,
               repetition: int,
               start_pos: int,
               max_count: Optional[int],
               step: int,
               key_property: str,
               do_sort_by_num: bool
               ):
    """Record a vertical or horizontal header definition in capture state.

    Args:
        is_vertical: ``True`` for a vertical header, ``False`` for horizontal.
        header_pos: Row or column index where the header is placed.
        repetition: Number of times to repeat the header sequence.
        start_pos: Starting 1-based position along the header axis.
        max_count: Optional maximum number of header entries, or ``None``.
        step: Step stride between consecutive header cells.
        key_property: Property name used to populate header values.
        do_sort_by_num: Whether to sort header values numerically.
    """
    orientation = "vertical" if is_vertical else "horizontal"
    headers[orientation][str(header_pos)] = {
        "repetition": str(repetition),
        "start_pos": str(start_pos),
        "max_count": str(max_count) if max_count is not None else "",
        "step": str(step),
        "key_property": key_property,
        "do_sort_by_num": do_sort_by_num
    }

def set_cell_setters(arrow_info: dict,
                     max_metanode_num: int,
                     target_property: str,
                     item_display: str,
                     nodes_display: str
                     ):
    """Append a cell-setter definition to the module capture buffer.

    Args:
        arrow_info: Arrow coordinate mapping containing ``"upstreams"`` and
            ``"derivative"`` cell coordinates.
        max_metanode_num: Maximum number of metanodes for the target cell.
        target_property: Target property name derived for the cell.
        item_display: Python expression string formatting each node value.
        nodes_display: Template string formatting metanode indices.
    """
    cell_setter = {
        "arrow_info": arrow_info,
        "max_metanode_num": str(max_metanode_num),
        "target_property": target_property,
        "item_display": item_display,
        "nodes_display": nodes_display
    }
    cell_setters.append(cell_setter)

def set_cell_expanders(arrow_info: dict):
    """Append a cell-expander definition to the module capture buffer.

    Args:
        arrow_info: Arrow coordinate mapping defining the source cell and
            expansion corner.
    """
    cell_expander = {
        "arrow_info": arrow_info
    }
    cell_expanders.append(cell_expander)

def clear_captures():
    """Reset all module-level table capture buffers to their initial state."""
    global cls_field_name, headers, cell_setters, cell_expanders
    cls_field_name = None
    headers = {"vertical": {}, "horizontal": {}}
    cell_setters = []
    cell_expanders = []

def write_to_disk(table_name: str):
    """Write captured table definitions to JSON, register the table, and clear buffers.

    Saves ``table_<table_name>.json`` under ``mskfs_client``, appends
    ``table_name`` to ``"tables"`` in ``profile_config.json``, and calls
    ``clear_captures()``.

    Args:
        table_name: Name of the table configuration file to write.
    """
    table_file_path = MSKUT_PathSolver().mskfs_client / f"table_{table_name}.json"
    table_dict = {
        "field": cls_field_name,
        "headers": headers,
        "cell_setters": cell_setters,
        "cell_expanders": cell_expanders
    }
    with open(table_file_path, "w", encoding="utf-8") as f:
        json.dump(table_dict, f, ensure_ascii=False, indent=3)
    current_table_list = ReadProfileConfig.get_config_item("tables")
    current_table_list.append(table_name)
    ReadProfileConfig.write_config_item(current_table_list, "tables")
    clear_captures()

                