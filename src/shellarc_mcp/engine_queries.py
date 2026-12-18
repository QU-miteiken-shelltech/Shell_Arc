"""The read-only queries of the MCP server.

This file is not imported by the MCP server: its source is executed inside the running
engine server (see shellarc_mcp.main), and ``run_query`` is called there.

Everything here must leave the store unchanged. Several engine APIs write while reading,
so when adding a query:

- ``MSK_ContainerCollection(field_name)`` creates the file of the field if there is none
- ``MSK_Address(address_type=..., address_value=...)`` registers the value: compare by
  ``address.value`` instead
- ``MSK_Type`` / ``MSK_Property`` / ``MSK_Field`` / ``MSK_Address`` create their table files
  if they are missing
- ``ReadClientConfig`` / ``ReadProfileConfig`` create their json files, and ``scan_mounted_dir`` rewrites it
- building a table evaluates the expressions written in the table file
"""
import json
from pathlib import Path


class QueryError(Exception):
    pass


def root_dir() -> Path:
    from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
    return MSKUT_PathSolver().root_dir


def has_tables(*names: str) -> bool:
    msk_dir = root_dir() / "msk"
    for name in names:
        if name == ".msk_address":
            from shellarc_msk.mskob.address_obj import resolve_address_files
            paths = resolve_address_files(msk_dir)
        else:
            paths = (msk_dir / name, msk_dir / f"{name}_offset")
        if not all(path.is_file() and path.stat().st_size > 0 for path in paths):
            return False
    return True


def read_client_json(filename: str):
    path = root_dir() / "client" / filename
    if not path.is_file():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def field_names() -> list[str]:
    if not has_tables(".msk_field"):
        return []
    from shellarc_msk.mskob.field_obj import MSK_Field
    return MSK_Field.field_names()


def field_properties(field: str) -> list:
    # checked first: nothing may be opened under the name of a field that does not exist
    if field not in field_names():
        raise QueryError(f"No such field: {field}")
    from shellarc_msk.mskob.field_obj import MSK_Field
    return [prop for prop, _ in MSK_Field(field_name=field).field_ls or []]


def all_properties() -> list:
    if not has_tables(".msk_property", ".msk_type"):
        return []
    from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
    from shellarc_msk.mskob.property_obj import MSK_Property
    # list_properties() does not read the files itself: looking up any id does
    MSK_Property(prop_index=MSK_HexIndex(value="", do_make=True))
    return MSK_Property.list_properties()


def prop_label(prop) -> str:
    return f"{prop.prop_name}:{prop.prop_type.type_name}"


def pick_property(spec: str, field: str):
    def matching(props):
        return [p for p in props if spec in (p.prop_name, prop_label(p))]

    # a container can hold properties that its field does not define (overrides)
    found = matching(field_properties(field)) or matching(all_properties())
    if not found:
        raise QueryError(f"No such property: {spec}")
    if len(found) > 1:
        raise QueryError(f"{spec} is ambiguous: use one of {', '.join(map(prop_label, found))}")
    return found[0]


def containers_of(field: str) -> list:
    field_properties(field)
    container_file = root_dir() / "msk" / f".msk_container_{field}"
    if not container_file.is_file() or container_file.stat().st_size == 0:
        return []
    if not (has_tables(".msk_property", ".msk_type", ".msk_address")):
        raise QueryError("The store is incomplete: some of its table files are missing")
    from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
    return list(MSK_ContainerCollection(field_name=field).container_iter())


def describe(container) -> dict:
    values = {}
    for entity in container:
        prop = entity.prop
        key = prop.prop_name if prop.prop_name not in values else prop_label(prop)
        values[key] = entity.address.value
    return {"id": str.__str__(container.container_index), "values": values}


def page(containers: list, limit: int, offset: int) -> dict:
    return {
        "total": len(containers),
        "offset": offset,
        "containers": [describe(c) for c in containers[offset : offset + limit]],
    }


def get_status():
    return {"server": "connected", "root": str(root_dir())}


def list_fields():
    return field_names()


def get_field(field: str):
    return [{"property": p.prop_name, "type": p.prop_type.type_name} for p in field_properties(field)]


def list_types():
    if not has_tables(".msk_type"):
        return []
    from shellarc_msk.mskob.address_obj import MSK_Address
    from shellarc_msk.mskob.type_obj import MSK_Type
    result = []
    for t in MSK_Type.list_types():
        literals = t.type_literals
        if literals is not None:
            if not has_tables(".msk_address"):
                raise QueryError("The store is incomplete: the address tables are missing")
            literals = [MSK_Address(address_index=i).value for i in literals]
        result.append({"type": t.type_name, "literals": literals})
    return result


def list_properties():
    return [{"property": p.prop_name, "type": p.prop_type.type_name} for p in all_properties()]


def list_containers(field: str, limit: int, offset: int):
    return page(containers_of(field), limit, offset)


def get_container(field: str, container_id: str):
    prefix = container_id.lower()
    prefix = prefix if prefix.startswith("0x") else "0x" + prefix
    found = [c for c in containers_of(field) if c.container_index.startswith(prefix)]
    if not found:
        raise QueryError(f"No such container in {field}: {container_id}")
    if len(found) > 1:
        raise QueryError(f"{container_id} matches {len(found)} containers: give more characters")
    return describe(found[0])


def find_containers(field: str, where: dict, limit: int, offset: int):
    wanted = [(pick_property(spec, field), value) for spec, value in where.items()]
    matched = [
        c for c in containers_of(field)
        if all(c.request_entity(requesting_prop=p).address.value == v for p, v in wanted)
    ]
    return page(matched, limit, offset)


def list_property_values(field: str, prop: str):
    target = pick_property(prop, field)
    counts: dict = {}
    for container in containers_of(field):
        value = container.request_entity(requesting_prop=target).address.value
        if value is not None:
            counts[value] = counts.get(value, 0) + 1
    return [{"value": value, "containers": count} for value, count in sorted(counts.items())]


def list_files():
    managed = (read_client_json("client_config.json") or {}).get("managed_files", {})
    tracking = managed.get("tracking", {})
    untracked = [f for f in dict.fromkeys(managed.get("untracked", [])) if f not in tracking]
    detected = [f for f in dict.fromkeys(managed.get("detected", []))
                if f not in tracking and f not in untracked]
    return {
        "tracking": [{
            "path": path,
            "exists": Path(path).exists(),
            "container": info.get("affiliation", ""),
            "tags": info.get("custom_tags", {}),
        } for path, info in tracking.items()],
        "detected": detected,
        "untracked": untracked,
    }


def get_client_config():
    return read_client_json("client_config.json") or {}


def get_profile_config():
    return read_client_json("profile_config.json") or {}


def list_tables():
    client_dir = root_dir() / "client"
    return sorted(p.stem.removeprefix("table_") for p in client_dir.glob("table_*.json"))


def get_table_definition(name: str):
    # only a name from the listing is opened, so the name cannot point to another file
    if name not in list_tables():
        raise QueryError(f"No such table: {name}")
    return read_client_json(f"table_{name}.json")


QUERIES = {
    func.__name__: func for func in (
        get_status, list_fields, get_field, list_types, list_properties,
        list_containers, get_container, find_containers, list_property_values,
        list_files, get_client_config, get_profile_config, list_tables, get_table_definition,
    )
}


def run_query(name: str, args_json: str) -> str:
    # JSON in and out: only strings cross the connection, never proxies
    try:
        return json.dumps({"result": QUERIES[name](**json.loads(args_json))}, ensure_ascii=False)
    except QueryError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False)
