# ShellArc 2027: guide for AI agents

Read this before you operate on a ShellArc data folder or change this repository.
Details are in `doc/reference.md` and `doc/architecture.md`; the formal data model is in `spec/`.

## What the app is

A desktop production-management tool for content production (cuts, assets, assignees, states),
built on **MSK**, a content-addressed store. Tables, graphs and workload views are not stored:
they are derived from the stored values when needed.

```
shellarc_client  (PySide6 GUI) ──┐
shellarc_cli     (terminal)    ──┼── RPyC ──▶ engine server: shellarc_engine ──▶ shellarc_msk ──▶ <MSK_ROOT>
```

The clients run no engine code themselves. The server must be running for both of them.

## Rules

1. **Change data only through `shellarc_cli` or the engine API.** Never edit, move or delete files in
   `<MSK_ROOT>/msk/`: they are binary tables that point at each other.
2. **One process writes to a store.** Do not run a script that writes to it while the server is running
   (the caches would not see each other's changes).
3. **There is no delete or undo** for types, properties, fields or containers. A wrong name stays.
   List what exists before you create anything, and ask the user before writing to their real data.
4. **Do not expose the server.** A client that is connected can run any Python code with the user's rights.
5. `dcc_config.json`, packages, workflow scripts and table files can run programs or code.
   Do not import ones from a source the user does not trust.
6. To experiment, use a throwaway folder: set `MSK_ROOT` to it **before** starting the server.

## The data model

| Object | What it is | Example |
| --- | --- | --- |
| Type | A named kind of value, optionally limited to *literals* (ordered) | `status` = `todo`, `wip`, `done` |
| Property | A named, typed attribute, written `name:type` | `status:status` |
| Field | A named list of properties: the shape of a record | `Main` |
| Container | One record of a field, with a random 128-bit id (`0x` + 32 hex digits) | one cut |
| Entity | One value: (container, property, value) | cut `c1` is `wip` |

- Equal values of the same type are stored once and compare by id.
- A value must match the property's type, and be one of the literals if the type has them.
- A property that was never written reads as empty.
- Create in this order: type → property → field → add the property to the field → containers.

## Command line client

> **Known bug (2026-12-14): every `container` command fails** with
> `TypeError: __str__ returned non-string` (`MSK_HexIndex.__str__` returns `self`).
> `container set` **has already written the values** when it fails: do not run it again, or you may
> create duplicate containers. Remove this note when the bug is fixed.

Run in the repository folder. It works on the data folder of the running server.

```sh
uv run python -m shellarc_cli status           # is the server there, and which data folder
uv run python -m shellarc_cli --help
```

Add `--json` to any command to get machine-readable output. Errors go to stderr with exit code 1.

| Command | Effect |
| --- | --- |
| `field list` / `field show FIELD` | Fields, and the properties of one |
| `field create FIELD` / `field add-prop FIELD PROP` | Create a field; add an existing property |
| `type list` / `type create NAME [--literal VALUE]...` | Types and their literals |
| `prop list` / `prop create NAME TYPE` | Properties |
| `container list FIELD` / `container show FIELD ID` | Containers with their values |
| `container find FIELD PROP=VALUE...` | Containers that match every condition |
| `container set FIELD PROP=VALUE... [--id ID \| --where PROP=VALUE]` | Write values |
| `container step FIELD ID PROP STEP [--absolute]` | Move a value along the literals of its type |
| `files list` / `files scan` | Working files by state; record new ones |
| `files track PATH --container ID` / `files untrack PATH` | Link a file to a container, or ignore it |

Behaviour to know:

- `container set` **without `--id` and `--where` makes a new container every time.**
  Use `--where` to update or create exactly one record; it fails if several match.
- `ID` may be shortened to its first characters, except in `files track`, which needs the full id.
- `PROP` is a name, or `name:type` when several properties share the name.
- `--override` writes a property that the field does not define. Do not use it unless asked.

Setting up a new field:

```sh
uv run python -m shellarc_cli type create cut_no
uv run python -m shellarc_cli type create status --literal todo --literal wip --literal done
uv run python -m shellarc_cli prop create cut cut_no
uv run python -m shellarc_cli prop create status status
uv run python -m shellarc_cli field create Main
uv run python -m shellarc_cli field add-prop Main cut
uv run python -m shellarc_cli field add-prop Main status
uv run python -m shellarc_cli container set Main --where cut=c1 status=wip
uv run python -m shellarc_cli container find Main status=wip --json
```

## The data folder

The folder named by the environment variable `MSK_ROOT`.

```
msk/                   the store (binary; see rule 1)
client/client_config.json    settings of this user
client/profile_config.json   settings shared by the team
client/table_<name>.json    saved table definitions
client/workflows/      workflow scripts (the buttons of the Task tab)
dcc/dcc_config.json    tools of the Launcher tab
packages/<name>/       tools of the Package tab (sa_package.ini)
mount/                 default place of the working files
tmp/server.json        address and token of the running server (secret)
logs/                  output of the engine server (normal_output.log, error_output.log)
backup/                copies made before a merge
```

### client_config.json

| Key | Meaning |
| --- | --- |
| `mounted_dir` | Folder of working files (needed by the Task tab) |
| `user_name` | Name of the user |
| `managed_files`, `msk_merge` | Written by the app. Do not edit by hand. |

### profile_config.json

| Key | Meaning |
| --- | --- |
| `file_linkage.record_field` | Field whose containers files are linked to |
| `file_linkage.filter_property` | `[[property, type], ...]` used to choose the container of a file |
| `chat_ops.pivot_property` | `[property, type]`: its value names the channel of the Chat tab |
| `tables` | Written by the app. Do not edit by hand. |
| `indicators_settings` | Read by the bundled workflow scripts |

`file_linkage.store_property` is in the default file but nothing reads it yet.

### Workflows

Each `client/workflows/*.py` declares its own buttons in a module level `SHELLARC_WORKFLOW_CONFIG`
list. Files starting with `_` are skipped. The list is read without running the script, so it must
be a literal.

| Key | Meaning |
| --- | --- |
| `display_name` | Label of the button |
| `action_func` | Name of the function in the same file |
| `order` | Optional integer: smaller first. Buttons without it come last, in file name order |

A workflow function runs in the server process:

```python
SHELLARC_WORKFLOW_CONFIG = [{"display_name": "Upload", "action_func": "run", "order": 0}]

def run(container, file_path):
    print(container.container_index, file_path)
```

## The GUI

Start: `uv run python -m shellarc_engine.shellarc_server`, then `uv run python -m shellarc_client.main`.

| Option | Tabs |
| --- | --- |
| (none) | Call, Task, Chat, Table, Graph, Package, Launcher |
| `-c` | Data (create types, properties, fields), Config (edit team settings) |
| `-i` | Inspect (decoded view of the store files) |

`-d` opens the initial settings again: data folder, mount folder, existing files, client profile.

**AI Chat** is a standard package (`resources/init_config/packages/ai_ops/`), shown in the Package tab.
It sends one message to an AI command line tool (`claude -p`, `gemini -p`, `codex -q`); each message is
a new conversation. It is copied into a new data folder that is set up without a profile URL.

## Changing the code

Layers depend downwards only. `shellarc_engine` and `shellarc_msk` run in the server and
**must not import Qt**. Logic that needs no widget belongs in the engine.

| Path | Contents |
| --- | --- |
| `src/shellarc_client/ui/<name>_ops/` | One folder per tab; `init_ops` is the initial settings |
| `src/shellarc_client/i18n/` | Translations |
| `src/shellarc_cli/main.py` | The command line client |
| `src/shellarc_engine/` | `config/`, `mskio/`, `tables/`, `mount/`, `transfer/` |
| `src/shellarc_msk/` | The store: `mskob/` (objects), `mskdn/` (graph), `mskdf/` (diff and merge) |

In the client, engine imports are RPyC proxies: every attribute access and call is a round trip,
and a single call that takes long times out (run it in a server thread and poll).
After changing engine code, restart the server.

### GUI code style

- Keep it linear and readable from top to bottom: one class per dialog, no small helper functions
  or page frameworks.
- A method that only its own class (and subclasses) calls starts with `_`. Exception: the `set_*`
  methods of `InlineExpressionExecutorMixin` are the functions users write in tag expressions.
- Declare a layout just before the first thing that goes into it. Call `addWidget` after the widget
  is fully set up, and `addLayout` right after the inner layout is filled.
- The top layout of a `QDialog` is `self.dialog_lo`.
- Use `QHBoxLayout` + `QPushButton`, not `QDialogButtonBox`. Call `setAutoDefault(False)` on buttons
  that are not the default.
- Say what a name is for: `profile_installer`, not `installer`; `_backup_existing_files`, not `_backup`.

### Texts

Write them in English inside `self.tr("...")` (use `.format()`, not f-strings), then update the
translation and fill in the new Japanese entries:

```sh
find src/shellarc_client -name '*.py' | tr '\n' '\0' | xargs -0 sh -c 'uv run pyside6-lupdate "$@" -no-obsolete -ts src/shellarc_client/i18n/shellarc_ja.ts' sh
uv run pyside6-lrelease src/shellarc_client/i18n/shellarc_ja.ts
```

### Testing

There are no automated tests. Before running code that touches a store, set `MSK_ROOT` (and, if the
code may save `MSK_ROOT` to a shell profile, `HOME`) to throwaway folders. Importing
`read_config` or `mount_file_manager` reads the config at import time. `uv run mypy src` checks
types; it already reports many errors.
