"""Read-only MCP server of ShellArc (stdio).

    uv run python -m shellarc_mcp

It works through the running engine server, like the GUI and the CLI. The engine server
executes any code a client sends, so the read-only boundary is here: the AI can only call
the tools below, each of which runs one fixed query of engine_queries.py. Never add a tool
that takes code, an expression, an attribute name or a file path.
"""
import json
from pathlib import Path
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from shellarc_link.engine_hook import _connect

QUERIES_SOURCE = Path(__file__).with_name("engine_queries.py").read_text(encoding="utf-8")

mcp = FastMCP(
    "shellarc",
    instructions=(
        "Read-only access to the data of ShellArc, a production management tool. "
        "Data is organized as fields (record schemas) of typed properties; a container is one record "
        "of a field. Start with list_fields and get_field. Nothing can be created, changed or deleted here."
    ),
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)

Limit = Annotated[int, Field(ge=1, le=1000, description="Maximum number of containers to return")]
Offset = Annotated[int, Field(ge=0, description="Number of containers to skip")]
PropertySpec = Annotated[str, Field(description="Property name, or name:type if several share the name")]


def query(name: str, /, **args: Any) -> Any:
    # one connection per call, so that a restart of the engine server needs no restart of this one
    try:
        connection = _connect()
    except ConnectionError as e:
        raise ToolError(str(e)) from e
    try:
        connection.execute(QUERIES_SOURCE)
        response = json.loads(connection.namespace["run_query"](name, json.dumps(args)))
    finally:
        connection.close()
    if "error" in response:
        raise ToolError(response["error"])
    return response["result"]


@mcp.tool(annotations=READ_ONLY)
def get_status() -> dict[str, Any]:
    """Check the connection to the ShellArc engine and get the data folder it works on."""
    return query("get_status")


@mcp.tool(annotations=READ_ONLY)
def list_fields() -> list[str]:
    """List the names of all fields."""
    return query("list_fields")


@mcp.tool(annotations=READ_ONLY)
def get_field(field: str) -> list[dict[str, Any]]:
    """Get the properties (with their types) that a field defines."""
    return query("get_field", field=field)


@mcp.tool(annotations=READ_ONLY)
def list_types() -> list[dict[str, Any]]:
    """List all types. `literals` holds the allowed values in order, or null if any value is allowed."""
    return query("list_types")


@mcp.tool(annotations=READ_ONLY)
def list_properties() -> list[dict[str, Any]]:
    """List all properties of the store with their types."""
    return query("list_properties")


@mcp.tool(annotations=READ_ONLY)
def list_containers(field: str, limit: Limit = 100, offset: Offset = 0) -> dict[str, Any]:
    """List the containers (records) of a field with their values. `total` is the count before paging."""
    return query("list_containers", field=field, limit=limit, offset=offset)


@mcp.tool(annotations=READ_ONLY)
def get_container(
    field: str,
    container_id: Annotated[str, Field(description="Container id, or enough of its first characters")],
) -> dict[str, Any]:
    """Get the values of one container (record)."""
    return query("get_container", field=field, container_id=container_id)


@mcp.tool(annotations=READ_ONLY)
def find_containers(
    field: str,
    where: Annotated[dict[str, str], Field(
        min_length=1,
        description="Property (name or name:type) -> exact value. All conditions must match.",
    )],
    limit: Limit = 100,
    offset: Offset = 0,
) -> dict[str, Any]:
    """Find the containers (records) of a field whose values match every condition."""
    return query("find_containers", field=field, where=where, limit=limit, offset=offset)


@mcp.tool(annotations=READ_ONLY)
def list_property_values(field: str, prop: PropertySpec) -> list[dict[str, Any]]:
    """List the distinct values of a property in a field, with the number of containers holding each."""
    return query("list_property_values", field=field, prop=prop)


@mcp.tool(annotations=READ_ONLY)
def list_files() -> dict[str, Any]:
    """List the managed working files as last recorded: tracking (with container and tags), detected, untracked.
    Does not scan the disk for new files."""
    return query("list_files")


@mcp.tool(annotations=READ_ONLY)
def get_client_config() -> dict[str, Any]:
    """Get the contents of client_config.json of the data folder."""
    return query("get_client_config")


@mcp.tool(annotations=READ_ONLY)
def get_profile_config() -> dict[str, Any]:
    """Get the contents of profile_config.json (team-wide settings) of the data folder."""
    return query("get_profile_config")


@mcp.tool(annotations=READ_ONLY)
def list_tables() -> list[str]:
    """List the names of the saved table definitions."""
    return query("list_tables")


@mcp.tool(annotations=READ_ONLY)
def get_table_definition(name: str) -> dict[str, Any]:
    """Get the stored definition of a table. The table is not built or evaluated."""
    return query("get_table_definition", name=name)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
