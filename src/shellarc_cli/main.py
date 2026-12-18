"""Command line client of the MSK engine server.

Like the GUI it runs no engine code itself: shellarc_engine / shellarc_msk are used
through the running server (shellarc_link.engine_hook).

    uv run python -m shellarc_cli <command> ...
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from shellarc_link.engine_hook import install_shellarc_engine


class CliError(Exception):
    pass


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser for shellarc_cli.

    Returns:
        Configured top-level argument parser with all command groups and actions.
    """
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="Print the result as JSON")

    parser = argparse.ArgumentParser(prog="shellarc_cli", description="CLI client of the MSK engine")
    groups = parser.add_subparsers(dest="group", required=True, metavar="command")

    def command(parent, name, func, help):
        sub = parent.add_parser(name, help=help, description=help, parents=[common])
        sub.set_defaults(func=func)
        return sub

    def group(name, help):
        return groups.add_parser(name, help=help, description=help).add_subparsers(
            dest="action", required=True, metavar="action")

    command(groups, "status", cmd_status, "Check the connection to the engine server")

    command(groups, "login", cmd_login, "Log in to the cloud (opens the browser)")
    command(groups, "whoami", cmd_whoami, "Show the user logged in to the cloud")

    field = group("field", "Fields")
    command(field, "list", cmd_field_list, "List the fields")
    command(field, "show", cmd_field_show, "Show the properties of a field").add_argument("field")
    command(field, "create", cmd_field_create, "Create a field").add_argument("field")
    add = command(field, "add-prop", cmd_field_add_prop, "Add a property to a field")
    add.add_argument("field")
    add.add_argument("prop", help="NAME, or NAME:TYPE")

    types = group("type", "Types")
    command(types, "list", cmd_type_list, "List the types")
    add = command(types, "create", cmd_type_create, "Create a type")
    add.add_argument("name")
    add.add_argument("--literal", action="append", help="Allowed value, in order (repeatable)")

    props = group("prop", "Properties")
    command(props, "list", cmd_prop_list, "List the properties")
    add = command(props, "create", cmd_prop_create, "Create a property")
    add.add_argument("name")
    add.add_argument("type")

    container = group("container", "Containers and their values")
    command(container, "list", cmd_container_list, "List the containers of a field").add_argument("field")
    show = command(container, "show", cmd_container_show, "Show the values of a container")
    show.add_argument("field")
    show.add_argument("id", help="Container id (its first characters are enough)")
    find = command(container, "find", cmd_container_find, "Find containers by their values")
    find.add_argument("field")
    find.add_argument("where", nargs="+", metavar="PROP=VALUE")
    set_ = command(container, "set", cmd_container_set,
                   "Write values into a container (with neither --id nor --where: a new one)")
    set_.add_argument("field")
    set_.add_argument("values", nargs="+", metavar="PROP=VALUE")
    target = set_.add_mutually_exclusive_group()
    target.add_argument("--id", help="Container to write to")
    target.add_argument("--where", action="append", metavar="PROP=VALUE",
                        help="Write to the one container with these values, made if there is none (repeatable)")
    set_.add_argument("--override", action="store_true", help="Allow properties the field does not define")
    step = command(container, "step", cmd_container_step, "Move a value along the literals of its type")
    step.add_argument("field")
    step.add_argument("id")
    step.add_argument("prop")
    step.add_argument("step", type=int)
    step.add_argument("--absolute", action="store_true", help="STEP is the literal position, not a distance")

    files = group("files", "Files of the mounted directory")
    command(files, "list", cmd_files_list, "List the managed files")
    command(files, "scan", cmd_files_scan, "Look for new, edited and missing files")
    track = command(files, "track", cmd_files_track, "Track a file")
    track.add_argument("path")
    track.add_argument("--container", required=True, help="Full id of the container the file belongs to")
    command(files, "untrack", cmd_files_untrack, "Stop tracking a file").add_argument("path")
    return parser


# --- helpers ---------------------------------------------------------------
# What the server returns are proxies: they are turned into plain str / list / dict here.

def field_names() -> list[str]:
    """Return the names of all existing MSK fields.

    Returns:
        List of field names as plain strings.
    """
    from shellarc_msk.mskob.field_obj import MSK_Field
    return [str(name) for name in MSK_Field.field_names()]


def require_field(name: str) -> str:
    """Verify that a field exists and return its name.

    Args:
        name: Field name to validate before opening its container collection.

    Returns:
        The validated field name.

    Raises:
        CliError: If no field with the given name exists.
    """
    # checked first: opening the containers of an unknown field would create its file
    if name not in field_names():
        raise CliError(f"No such field: {name}")
    return name


def field_properties(field_name: str) -> list:
    """Return the property objects defined on a field.

    Args:
        field_name: Name of the field to inspect.

    Returns:
        List of property proxy objects associated with the field.

    Raises:
        CliError: If the field does not exist.
    """
    from shellarc_msk.mskob.field_obj import MSK_Field
    return [prop for prop, _ in MSK_Field(field_name=require_field(field_name)).field_ls]


def all_types() -> list:
    """Return all registered MSK types.

    Returns:
        List of MSK type proxy objects.
    """
    from shellarc_msk.mskob.type_obj import MSK_Type
    return list(MSK_Type.list_types())


def all_properties() -> list:
    """Return all registered MSK properties.

    Returns:
        List of MSK property proxy objects loaded from the server.
    """
    from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
    from shellarc_msk.mskob.property_obj import MSK_Property
    # list_properties() does not read the files itself: looking up any id makes the server read them
    MSK_Property(prop_index=MSK_HexIndex(value="", do_make=True))
    return list(MSK_Property.list_properties())


def prop_label(prop) -> str:
    """Format a property proxy as ``NAME:TYPE``.

    Args:
        prop: Property proxy object with ``prop_name`` and ``prop_type``.

    Returns:
        Formatted ``NAME:TYPE`` label string.
    """
    return f"{prop.prop_name}:{prop.prop_type.type_name}"


def pick_property(spec: str, candidates: list, override: bool = False):
    """Resolve a property specified as NAME or NAME:TYPE among candidates.

    With ``override`` enabled, falls back to searching across all registered
    properties if no candidate matches.

    Args:
        spec: Property specification as ``NAME`` or ``NAME:TYPE``.
        candidates: Candidate property proxy objects to search first.
        override: Whether to fall back to all properties when no candidate matches.

    Returns:
        The matching property proxy object.

    Raises:
        CliError: If no matching property is found or if ``spec`` is ambiguous.
    """
    def matching(props):
        return [p for p in props if spec in (str(p.prop_name), prop_label(p))]

    found = matching(candidates) or (matching(all_properties()) if override else [])
    if not found:
        raise CliError(f"No such property: {spec}")
    if len(found) > 1:
        raise CliError(f"{spec} is ambiguous: use one of {', '.join(map(prop_label, found))}")
    return found[0]


def split_pair(text: str) -> tuple[str, str]:
    """Split a ``PROP=VALUE`` string into property spec and value.

    Args:
        text: Input string expected to contain ``PROP=VALUE``.

    Returns:
        A ``(name, value)`` tuple parsed around the first ``=``.

    Raises:
        CliError: If ``=`` is missing or the property name is empty.
    """
    name, sep, value = text.partition("=")
    if not sep or not name:
        raise CliError(f"Expected PROP=VALUE: {text}")
    return name, value


def make_address(prop, value: str):
    """Build the address of a value that is to be written for a property.

    Args:
        prop: Target property proxy object.
        value: String representation of the value to encode.

    Returns:
        An ``MSK_Address`` instance for ``value`` under ``prop.prop_type``.

    Raises:
        CliError: If ``prop.prop_type`` defines literals and ``value`` is not among them.
    """
    from shellarc_msk.mskob.address_obj import MSK_Address
    literals = prop.prop_type.type_literals
    address = MSK_Address(address_type=prop.prop_type, address_value=value)
    if literals is not None and address.address_index not in literals:
        raise CliError(f"{value} is not one of the values of type {prop.prop_type.type_name}")
    return address


def container_ids(field_name: str) -> list:
    """Return all container objects in a field.

    Args:
        field_name: Name of the field whose containers to list.

    Returns:
        List of container proxy objects in the field.

    Raises:
        CliError: If the field does not exist.
    """
    from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
    collection = MSK_ContainerCollection(field_name=require_field(field_name))
    return [container for container in collection.container_iter()]


def find_container(field_name: str, id_prefix: str):
    """Locate a single container in a field by its hex id prefix.

    Args:
        field_name: Name of the field to search.
        id_prefix: Full or leading prefix of the container index (with or without ``0x``).

    Returns:
        The uniquely matching container proxy object.

    Raises:
        CliError: If no container matches or multiple containers share the prefix.
    """
    prefix = id_prefix.lower()
    prefix = prefix if prefix.startswith("0x") else "0x" + prefix
    found = [c for c in container_ids(field_name) if str(c.container_index).startswith(prefix)]
    if not found:
        raise CliError(f"No such container in {field_name}: {id_prefix}")
    if len(found) > 1:
        raise CliError(f"{id_prefix} matches {len(found)} containers: give more characters")
    return found[0]


def container_values(container) -> dict[str, str]:
    """Return the current value of every property of the container.

    Duplicate property names are disambiguated using ``NAME:TYPE`` labels.

    Args:
        container: Container proxy object to inspect.

    Returns:
        Mapping from property name (or ``NAME:TYPE`` label on collision) to string value.
    """
    values = {}
    for prop in container.get_existing_properties():
        values[str(prop.prop_name) if str(prop.prop_name) not in values else prop_label(prop)] = \
            str(container.request_entity(requesting_prop=prop).address.value)
    return values


def describe(containers) -> list[dict]:
    """Convert container proxies into plain serializable dictionaries.

    Args:
        containers: Iterable of container proxy objects.

    Returns:
        List of dictionaries each containing ``id`` and ``values``.
    """
    return [{"id": str(c.container_index), "values": container_values(c)} for c in containers]


def print_containers(result: list[dict]) -> None:
    """Print described container records in human-readable single-line format.

    Args:
        result: List of container dictionaries produced by ``describe``.
    """
    for item in result:
        values = "  ".join(f"{k}={v}" for k, v in item["values"].items())
        print(f"{item['id']}  {values}")


def emit(args, data, show) -> None:
    """Output command results either as JSON or via a human-readable formatter.

    Args:
        args: Parsed CLI namespace containing the ``json`` flag.
        data: JSON-serializable command result payload.
        show: Callable invoked with ``data`` when ``args.json`` is false.
    """
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        show(data)


def print_lines(lines) -> None:
    """Print each item from an iterable on its own line.

    Args:
        lines: Iterable of items to print sequentially.
    """
    for line in lines:
        print(line)


# --- commands ---------------------------------------------------------------

def cmd_status(args):
    """Check and report connection status and the MSK root directory.

    Args:
        args: Parsed CLI arguments for the ``status`` command.
    """
    from shellarc_msk.mskut.path_solver import MSKUT_PathSolver
    emit(args, {"server": "connected", "root": str(MSKUT_PathSolver().root_dir)},
         lambda d: print(f"Connected. MSK root: {d['root']}"))


def cmd_login(args):
    """Log in to the cloud through the browser and wait until it is done.

    Args:
        args: Parsed CLI arguments for the ``login`` command.

    Raises:
        CliError: If the login did not finish.
    """
    from shellarc_engine.transfer import access_auth
    print("Finish the login in the browser...", file=sys.stderr)
    process = access_auth.start_login()
    while process.poll() is None:   # polled: a long wait() would time out the RPC request
        time.sleep(1)
    if process.poll() != 0:
        raise CliError("Login failed (see the engine server log)")
    cmd_whoami(args)


def cmd_whoami(args):
    """Show the user logged in to the cloud.

    Args:
        args: Parsed CLI arguments for the ``whoami`` command.
    """
    from shellarc_engine.transfer import access_auth
    user = access_auth.current_user()
    emit(args, {"user": None if user is None else str(user)},
         lambda d: print(d["user"] or "Not logged in"))


def cmd_field_list(args):
    """List all existing fields.

    Args:
        args: Parsed CLI arguments for ``field list``.
    """
    emit(args, field_names(), print_lines)


def cmd_field_show(args):
    """Show the properties and types defined on a field.

    Args:
        args: Parsed CLI arguments for ``field show``.
    """
    result = [{"property": str(p.prop_name), "type": str(p.prop_type.type_name)}
              for p in field_properties(args.field)]
    emit(args, result, lambda d: print_lines(f"{i['property']}:{i['type']}" for i in d))


def cmd_field_create(args):
    """Create a new MSK field.

    Args:
        args: Parsed CLI arguments for ``field create``.

    Raises:
        CliError: If a field with the requested name already exists.
    """
    from shellarc_engine.mskio import create_msk
    if args.field in field_names():
        raise CliError(f"Field already exists: {args.field}")
    create_msk.create_field(new_field_name=args.field)
    emit(args, {"field": args.field}, lambda d: print(f"Created field {d['field']}"))


def cmd_field_add_prop(args):
    """Attach an existing property to a field.

    Args:
        args: Parsed CLI arguments for ``field add-prop``.

    Raises:
        CliError: If the field or property does not exist, or the property spec is ambiguous.
    """
    from shellarc_engine.mskio import create_msk
    require_field(args.field)
    prop = pick_property(args.prop, all_properties())
    create_msk.add_field_def(field_name=args.field, new_type=prop.prop_type, new_property=prop)
    emit(args, {"field": args.field, "property": prop_label(prop)},
         lambda d: print(f"Added {d['property']} to {d['field']}"))


def cmd_type_list(args):
    """List all registered types and their optional literal values.

    Args:
        args: Parsed CLI arguments for ``type list``.
    """
    from shellarc_msk.mskob.address_obj import MSK_Address
    result = [{
        "type": str(t.type_name),
        "literals": None if t.type_literals is None
                    else [str(MSK_Address(address_index=i).value) for i in t.type_literals],
    } for t in all_types()]
    emit(args, result, lambda d: print_lines(
        i["type"] + ("" if i["literals"] is None else f"  [{', '.join(i['literals'])}]") for i in d))


def cmd_type_create(args):
    """Create a new MSK type with optional ordered literals.

    Args:
        args: Parsed CLI arguments for ``type create``.

    Raises:
        CliError: If a type with the requested name already exists.
    """
    from shellarc_engine.mskio import create_msk
    if any(str(t.type_name) == args.name for t in all_types()):
        raise CliError(f"Type already exists: {args.name}")
    create_msk.create_type(type_name=args.name, type_literals=args.literal)
    emit(args, {"type": args.name, "literals": args.literal}, lambda d: print(f"Created type {d['type']}"))


def cmd_prop_list(args):
    """List all registered properties and their types.

    Args:
        args: Parsed CLI arguments for ``prop list``.
    """
    result = [{"property": str(p.prop_name), "type": str(p.prop_type.type_name)} for p in all_properties()]
    emit(args, result, lambda d: print_lines(f"{i['property']}:{i['type']}" for i in d))


def cmd_prop_create(args):
    """Create a new property of an existing type.

    Args:
        args: Parsed CLI arguments for ``prop create``.

    Raises:
        CliError: If the target type does not exist or the property already exists.
    """
    from shellarc_engine.mskio import create_msk
    prop_type = next((t for t in all_types() if str(t.type_name) == args.type), None)
    if prop_type is None:
        raise CliError(f"No such type: {args.type}")
    label = f"{args.name}:{args.type}"
    if any(prop_label(p) == label for p in all_properties()):
        raise CliError(f"Property already exists: {label}")
    create_msk.create_property(prop_type=prop_type, prop_name=args.name)
    emit(args, {"property": args.name, "type": args.type}, lambda d: print(f"Created property {label}"))


def cmd_container_list(args):
    """List all containers and their values in a field.

    Args:
        args: Parsed CLI arguments for ``container list``.
    """
    emit(args, describe(container_ids(args.field)), print_containers)


def cmd_container_show(args):
    """Show the id and property values of a single container.

    Args:
        args: Parsed CLI arguments for ``container show``.
    """
    result = describe([find_container(args.field, args.id)])[0]
    emit(args, result, lambda d: print_lines(
        [d["id"], *(f"  {k} = {v}" for k, v in d["values"].items())]))


def matching_containers(field_name: str, pairs: list[str]) -> list:
    """Find containers in a field matching all ``PROP=VALUE`` criteria.

    Args:
        field_name: Name of the field to search.
        pairs: List of ``PROP=VALUE`` condition strings.

    Returns:
        List of matching container proxy objects.

    Raises:
        CliError: If the field does not exist, a pair is malformed, or a property
            cannot be uniquely resolved.
    """
    wanted = []
    for text in pairs:
        name, value = split_pair(text)
        # searched by the current value: searching must not register new values in the store
        wanted.append((pick_property(name, field_properties(field_name), override=True), value))
    return [c for c in container_ids(field_name)
            if all(str(c.request_entity(requesting_prop=p).address.value) == v for p, v in wanted)]


def cmd_container_find(args):
    """Find and display containers matching ``PROP=VALUE`` filters.

    Args:
        args: Parsed CLI arguments for ``container find``.
    """
    emit(args, describe(matching_containers(args.field, args.where)), print_containers)


def cmd_container_set(args):
    """Write property values into an existing or newly created container.

    Resolves all property specifications and addresses before performing any write
    so that invalid inputs leave the store unchanged.

    Args:
        args: Parsed CLI arguments for ``container set``.

    Raises:
        CliError: If multiple containers match ``--where``, a target container or
            property cannot be resolved, or a literal value is invalid.
    """
    from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
    from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
    defined = field_properties(args.field)

    def parse(pairs):
        result = []
        for text in pairs:
            name, value = split_pair(text)
            result.append((pick_property(name, defined, override=args.override), value))
        return result

    # everything is resolved before the first write, so that a mistake writes nothing
    values = parse(args.values)
    conditions = parse(args.where or [])
    values = [(prop, make_address(prop, value)) for prop, value in values]

    if args.id:
        index = find_container(args.field, args.id).container_index
    else:
        found = matching_containers(args.field, args.where) if args.where else []
        if len(found) > 1:
            raise CliError(f"{len(found)} containers match --where: use --id")
        if found:
            index = found[0].container_index
        else:
            index = MSK_HexIndex(do_make=True)
            values = [(prop, make_address(prop, value)) for prop, value in conditions] + values

    collection = MSK_ContainerCollection(field_name=args.field)
    for prop, address in values:
        collection.write_entity(container_index=index, prop=prop, address=address, do_override=args.override)
    result = describe([find_container(args.field, str(index))])
    emit(args, result[0], lambda d: print_containers([d]))


def cmd_container_step(args):
    """Step a container's property value along the literals of its type.

    Args:
        args: Parsed CLI arguments for ``container step``.

    Raises:
        CliError: If the target container or property is not found, or the property's
            type defines no literals to step through.
    """
    from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
    container = find_container(args.field, args.id)
    prop = pick_property(args.prop, list(container.get_existing_properties()))
    if not prop.prop_type.type_literals:
        raise CliError(f"Type {prop.prop_type.type_name} has no literals to step through")
    MSK_ContainerCollection(field_name=args.field).write_entity(
        container_index=container.container_index, prop=prop,
        proceed_step=args.step, is_absolute_step=args.absolute, do_override=True)
    result = describe([find_container(args.field, str(container.container_index))])
    emit(args, result[0], lambda d: print_containers([d]))


def managed_files() -> dict:
    """Collect tracking, detected, and untracked files from the mount manager.

    Returns:
        Dictionary with ``tracking``, ``detected``, and ``untracked`` entries
        converted to plain strings.
    """
    from shellarc_engine.mount import mount_file_manager
    info = mount_file_manager.get_mount_file_info()
    return {
        "tracking": [{"path": str(path), "container": str(info["tracking"][path].get("affiliation", ""))}
                     for path in info["tracking"]],
        "detected": [str(path) for path in info["detected"]],
        "untracked": [str(path) for path in info["untracked"]],
    }


def cmd_files_list(args):
    """List managed files grouped by tracking, detected, and untracked status.

    Args:
        args: Parsed CLI arguments for ``files list``.
    """
    def show(data):
        for item in data["tracking"]:
            print(f"tracking   {item['path']}" + (f"  ({item['container']})" if item["container"] else ""))
        for key in ("detected", "untracked"):
            for path in data[key]:
                print(f"{key:<10} {path}")
    emit(args, managed_files(), show)


def cmd_files_scan(args):
    """Scan the mounted directory for new, edited, and missing files.

    Behaves like the GUI Scan button with every new file held, recording new
    files as detected and updating the scan timestamp when edited files exist.

    Args:
        args: Parsed CLI arguments for ``files scan``.
    """
    from shellarc_engine.mount import mount_file_manager
    scanned = mount_file_manager.scan_mounted_dir()
    result = {key: [str(path) for path in scanned[key]] for key in ("detected", "edited", "missing")}
    mount_file_manager.write_file_status({"detected": result["detected"]})
    if result["edited"]:
        mount_file_manager.update_scanned_time()
    emit(args, result, lambda d: print_lines(f"{key:<9} {path}" for key in d for path in d[key]))


def cmd_files_track(args):
    """Associate an existing file on disk with a container as tracked.

    Args:
        args: Parsed CLI arguments for ``files track``.

    Raises:
        CliError: If the resolved path is not an existing file or the container
            already tracks a different file.
    """
    from pathlib import Path
    from shellarc_engine.mount import mount_file_manager
    path = str(Path(args.path).expanduser().resolve())
    if not Path(path).is_file():
        raise CliError(f"No such file: {path}")
    other = mount_file_manager.check_container_duplication(args.container)
    if other is not None and str(other) != path:
        raise CliError(f"The container already has a file: {other}")
    mount_file_manager.write_file_status({"tracked": {path: {"affiliation": args.container}}})
    emit(args, {"tracking": path}, lambda d: print(f"Tracking {d['tracking']}"))


def cmd_files_untrack(args):
    """Stop tracking or holding a managed file.

    Args:
        args: Parsed CLI arguments for ``files untrack``.

    Raises:
        CliError: If the resolved path is not currently tracked or detected.
    """
    from pathlib import Path
    from shellarc_engine.mount import mount_file_manager
    path = str(Path(args.path).expanduser().resolve())
    info = managed_files()
    if path not in [item["path"] for item in info["tracking"]] + info["detected"]:
        raise CliError(f"Not a tracking or detected file: {path}")
    mount_file_manager.write_file_status({"untracked": [path]})
    emit(args, {"untracked": path}, lambda d: print(f"Untracked {d['untracked']}"))


def main(argv: list[str] | None = None) -> None:
    """Run the shellarc CLI entry point.

    Args:
        argv: Optional list of argument strings; defaults to ``sys.argv[1:]`` when ``None``.
    """
    args = build_parser().parse_args(argv)
    try:
        install_shellarc_engine()
        args.func(args)
    except (CliError, ConnectionError, EOFError) as e:
        sys.exit(f"Error: {e}")
    except Exception as e:     # raised in the server: the message without the remote traceback
        message = str(e).split("\n\n========= Remote Traceback")[0]
        sys.exit(f"Error: {type(e).__name__}: {message}")


if __name__ == "__main__":
    main()
