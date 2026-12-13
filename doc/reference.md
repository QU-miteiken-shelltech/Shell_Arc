# Reference

See [architecture.md](architecture.md) for how these pieces fit together.

- [Commands](#commands)
- [Environment variables](#environment-variables)
- [Data folder](#data-folder)
- [client_config.json](#client_configjson)
- [Table definition files](#table-definition-files)
- [Packages](#packages)
- [Theme](#theme)
- [Store file formats](#store-file-formats)
- [Python API](#python-api)
- [Worker API](#worker-api)

## Commands

| Command | Purpose |
| --- | --- |
| `uv run python -m shellarc_engine.shellarc_server` | Start the engine server (tray menu: status, Restart, Quit) |
| `uv run python -m shellarc_client.main [-c] [-i] [-d]` | Start the client. The server must be running. |
| `sa [-c] [-i] [-d]` | Same as above, with direnv |
| `uv run python dev/debugger.py [--root DIR] [--field NAME] [--pkg-parent DIR]` | Tk table editor; no server needed |
| `uv run python -m shellarc_client.ui.web_ops.web_window FILE [--title TEXT]` | Show one HTML file in a window of the OS web engine; no server needed |
| `uv run mypy src` | Type check |

Client options: `-c/--clean` (Data tab only), `-i/--inspect` (store inspector only), `-d/--root` (choose the data folder again). Running Python with `-O` disables the debug backup.

## Environment variables

| Variable | Used by | Meaning |
| --- | --- | --- |
| `MSK_ROOT` | server, client, debugger | The data folder (the folder that contains `msk/`) |
| `API_ENTRY_URL` | `transfer` | URL of the Worker; read from `.secret/.env` |
| `R2_API_TOKEN` | `transfer` | Bearer token for the Worker; read from `.secret/.env` |

When the client saves `MSK_ROOT`, it writes:

| System | Location |
| --- | --- |
| Windows | user environment variable (`setx`) |
| zsh | `~/.zshenv` |
| bash | `~/.bash_profile` |
| other shells | `~/.profile` |

The folder suggested by default is `ShellArc2027` inside `%APPDATA%` (Windows), `~/Library/Application Support` (macOS) or `$XDG_DATA_HOME`, falling back to `~/.local/share` (Linux).

## Data folder

```
<MSK_ROOT>/
  msk/                          the store
    .msk_type, .msk_type_offset
    .msk_property, .msk_property_offset
    .msk_field, .msk_field_offset
    .msk_adress, .msk_adress_offset
    .msk_container_<field>      one file per field
  client/
    client_config.json
    table_<name>.json
    workflows/                  scripts referenced by call_actions
  packages/<name>/              tools shown in the Package tab
  tmp/
    server.json                 present while the server runs
  backup/                       copies made before a merge
  msk_1/                        debug-mode backup of msk/
```

Missing folders and store files are created on first access.

## client_config.json

| Key | Type | Meaning |
| --- | --- | --- |
| `mounted_dir` | string | Folder of working files. **Required** by the Task tab. |
| `tables` | list of strings | Names of saved tables. Must exist before a table can be saved. |
| `managed_files.tracking` | object | `path → { affiliation, last_scanned, custom_tags }` |
| `managed_files.detected` | list | Files found but not yet registered |
| `managed_files.untracked` | list | Files the user chose to ignore |
| `file_linkage.record_field` | string | Field whose containers files are linked to |
| `file_linkage.filter_property` | list | `[[property name, type name], ...]` offered when choosing a file's container |
| `call_actions` | object | `action name → { filepath, function }` |
| `chat_ops.space` | string | Matrix Space of the Chat tab, `#alias:server` or `!id`. Without it the login screen asks for one. |
| `chat_ops.pivot_property` | list | `[property name, type name]` whose value is the `channel_pivot` of a channel, e.g. `["カット", "cut_num"]`. **Required** for the graph and files in the Chat tab. |
| `msk_merge` | object | `field → { last_merged_at, checked_length }`; written by the merge code |

`affiliation` is a container index. `custom_tags` is `title → { expression, base_color }`.

### Workflow scripts

```json
"call_actions": {
   "Submit": { "filepath": "submit.py", "function": "run" }
}
```

`filepath` is relative to `<MSK_ROOT>/client/workflows/`. The function runs in the server process and receives the file's container and its path:

```python
def run(container, file_path):
    print(container.container_index, file_path)
```

## Table definition files

`<MSK_ROOT>/client/table_<name>.json`:

```json
{
   "field": "Main",
   "headers": {
      "vertical":   { "0": { "repetition": "1", "start_pos": "2", "max_count": "", "step": "1",
                             "key_property": "cut", "do_sort_by_num": true } },
      "horizontal": {}
   },
   "cell_setters": [
      { "arrow_info": { "upstreams": [[0, 1], [1, 0]], "derivitive": [[1, 1]] },
        "max_metanode_num": "1", "target_property": "assignee",
        "item_display": "VAL", "nodes_display": "0" }
   ],
   "cell_expanders": [
      { "arrow_info": { "upstreams": [[1, 1]], "derivitive": [[3, 4]] } }
   ]
}
```

- The keys under `headers` are the row number (`vertical`) or column number (`horizontal`) of the header, counted from 0. `start_pos` is counted from 1.
- Cell positions in `arrow_info` are `[column, row]`.
- `cell_setters` derive one cell from several; `cell_expanders` copy the rule of one cell over the range up to `derivitive`.

### Cell display

- `item_display` is a Python expression applied to each value, available as `VAL`. Example: `VAL.upper()`.
- `nodes_display` is a template in which a number is replaced by the value at that position of the cell's metanode. Write `N!` for a literal number. Example: `0 / 1`.

`item_display` is evaluated with `eval`, so only open table files that you trust.

Current limitation: `item_display` and `nodes_display` are saved but not applied when a table is loaded.

## Packages

Each folder in `<MSK_ROOT>/packages/` with an `sa_package.ini` is a package.

| Section and key | Meaning |
| --- | --- |
| `[config] type` | `cli`, `cli_wgui`, `qt_standalone`, `webbased` or `sa_override` |
| `[config] name`, `description` | Shown on the card |
| `[config] icon` | Image file in the package folder |
| `[entry] common` | Entry file for every system |
| `[entry] windows`, `macos`, `linux` | Used when there is no `common` |

`[entry]` is required. An unknown type, or no entry for the current system, raises an error that stops the Package tab from being built.

### Entry files

**`cli`**: a text file. Empty lines and lines starting with `#` are skipped; the rest are joined with `&&` and run in a new terminal (`cmd` on Windows, Terminal on macOS, `gnome-terminal` on Linux). The terminal does not start in the package folder.

**`cli_wgui`**: a JSON file.

```json
{
   "cmd": "python check.py",
   "gui": {
      "--file": { "type": "file", "help": "Any file of the sequence" }
   }
}
```

| Parameter `type` | Widget | Other keys |
| --- | --- | --- |
| `input` | Text field | `default`, `constrain` (regular expression), `help` |
| `file` | Text field with a file chooser | `default`, `help` |
| `dropdown` | List | `constrain` (choices separated by `/`), `default`, `help` |
| `checkbox` | Flag, added when checked | `default` (`"true"` / `"false"`), `help` |

A parameter name without a leading `-` gets `--` in front. Empty values are left out. The command is split like a shell command line but runs without a shell, in the package folder. The client waits for it to finish, so it is meant for short commands.

**`qt_standalone`**: a Python file that defines `ShellArcPackageEntryWin`, a subclass of `QMainWindow`. It is constructed with `parent=None`.

**`webbased`**: an HTML file. Files next to it can be loaded with relative paths.

**`sa_override`**: not implemented.

## Theme

| Name | Description |
| --- | --- |
| `style.theme.apply_theme(app, dark=True)` | Apply style, palette and style sheet |
| `style.widgets.EmptyState(title, message, action=None)` | Centered placeholder |
| `style.widgets.muted_label(text)` | Label for secondary information |

Selectors understood by `style/modern.qss`:

| Set on the widget | Values |
| --- | --- |
| `setProperty("role", ...)` on a `QLabel` | `title`, `heading`, `muted` |
| `setProperty("variant", ...)` on a `QPushButton` | `primary`, `danger` |
| `setObjectName(...)` | `card` (file card), `tagButton`, `PackageChip` |

## Store file formats

All integers are unsigned 64-bit little-endian (`u64`). All indices are 16 bytes. The all-zero index means null.

| File | Record layout | Companion `_offset` file |
| --- | --- | --- |
| `.msk_type` | index · name length (u64) · name · literal address indices… | start offset (u64) of each record |
| `.msk_property` | property index · type index · name | start offset of each record |
| `.msk_field` | name length (u64) · name · (property index · type index)… | start offset of each record |
| `.msk_adress` | address index · type index · value length (u64) · value | hash table, below |
| `.msk_container_<field>` | container id · property index · address index (48 bytes) | none |

Strings are UTF-8.

`.msk_adress_offset` is a hash table made of pages of 120,000 `u64` slots. Slot 0 of a page counts its filled slots. An address is placed at slot `(index mod 119999) + 1`, probing forward on collision. A slot holds *record offset + 1*; 0 means empty. A new page is added when every page holds at least 80,000 entries.

The client's `--inspect` mode shows these files decoded.

## Python API

In the client, these imports are served by the engine server. In a standalone script they run locally; set `MSK_ROOT` **before** importing.

### Example

```python
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.adress_obj import MSK_Address
from shellarc_engine.mskio import create_msk, read_msk, write_msk

cut = create_msk.create_type("cut_no")
person = create_msk.create_type("person")
p_cut = create_msk.create_property(cut, "cut")
p_who = create_msk.create_property(person, "assignee")

create_msk.create_field("Main")
create_msk.add_field_def("Main", cut, p_cut)
create_msk.add_field_def("Main", person, p_who)

record = MSK_HexIndex(do_make=True)          # new container id
for prop, value in [(p_cut, "12"), (p_who, "Aoi")]:
    create_msk.create_entity(
        "Main", record, prop,
        MSK_Address(adress_type=prop.prop_type, adress_value=value),
        is_override=False,
    )

write_msk.update_info(p_who, "Ren", field_name="Main", container_index=record)

found = read_msk.filter_container(
    "Main", [(p_cut, MSK_Address(adress_type=cut, adress_value="12"))]
)
print(found[0].request_entity(p_who).address.value)   # Ren
```

### `shellarc_engine.mskio`

**`create_msk`**

| Function | Description |
| --- | --- |
| `create_type(type_name, type_literals=None)` | Create (or get) a type |
| `create_property(prop_type, prop_name)` | Create (or get) a property |
| `create_field(new_field_name)` | Create a field |
| `add_field_def(field_name, new_type, new_property)` | Add a property to a field |
| `create_entity(field_name, container_index, prop, adress, is_override)` | Write one value |
| `create_by_filter(field_name, conditions, is_override)` | Find the single container matching `conditions`, or make one, and write them. Raises `ValueError` if more than one matches. |

**`read_msk`**

| Function | Description |
| --- | --- |
| `get_entities_by_property(target_field_name, requested_property, eluminate_duplication=True, eluminate_none=True, sort_flag=1)` | Values of one property across a field. `sort_flag`: 0 none, 1 as text, 2 by number |
| `filter_container(field_name, conditions, max_count=1)` | Containers matching all `(property, address)` conditions |
| `filter_container_by_entity(target_field_name, filter_property, filter_entity)` | Containers whose property equals that entity's value |
| `solve_abst_edge(field_name, upstream_metanodes, target_prop, max_count=10)` | Resolve an abstract edge |

**`write_msk`**

| Function | Description |
| --- | --- |
| `update_info(prop, new_value, container=None, field_name=None, container_index=None)` | Set a value. Give either `container`, or `field_name` and `container_index`. |
| `proceed_info(prop, proceed_step, is_absolute_step=False, container=None, field_name=None, container_index=None)` | Move a value through its type's literals, by a step or to a position |

**`merge_msk`**

| Function | Description |
| --- | --- |
| `merge_container_coll(field_name, incoming_container_bin, incoming_address_bin, incoming_address_offset_bin)` | Merge; local rows win. Returns 1 if identical, else 0. |
| `pull_container_coll(...)` (same arguments) | Pull; incoming rows win. Afterwards `MSKUT_OnRamTmpData` holds the address tables to upload; call `clear_all()` when done. |

### `shellarc_engine.tables`

| Name | Description |
| --- | --- |
| `TableGrid()` | 2D list `grid[row][col]`. `get_item`, `set_item`, `row_count`, `column_count`, `set_row_count`, `set_column_count`, `reset` |
| `TableCell(field_name=None, metanode=None, upstream_cells=None, derived_property=None, max_metanode_num=10, item_display=None, nodes_display=None)` | One cell; `.text` is what is shown |
| `BuildHeader(field_name, table, header_pos, is_vertical)` | `solve_header(key_property, max_count, do_sort_by_num)`, `write_header(header_pos, start_pos, step, iterator)` |
| `SetCells(arrow_info, table, header_pos, field_name)` | `resolve_cell(target_prop, max_metanode_num)`, `expand_cell_solution()` |
| `TableBuilder(table_name, table=None, header_pos=None)` | `build_table_from_file()` returns a `TableGrid` |
| `table_capture` (module) | `set_field`, `set_header`, `set_cell_setters`, `set_cell_expanders`, `clear_captures`, `write_to_disk(table_name)` |

`header_pos` is `{"rows": [...], "cols": [...]}`, the positions of the header rows and columns.

### `shellarc_engine.mount.mount_file_manager`

Importing this module requires `mounted_dir` to be set.

| Function | Description |
| --- | --- |
| `scan_mounted_dir()` | Returns `{detected, edited, missing}` |
| `get_mount_file_info()` | `{tracking, detected, untracked}`, each file in one of them only |
| `write_file_status(info)` | Move files between states; keys `tracked`, `untracked`, `detected`, `remove` |
| `remove_missing_files()` | Forget vanished unregistered files; returns missing tracked ones |
| `copy_to_mount(src_filepath)` | Copy a file into `mounted_dir` |
| `update_scanned_time()` | Mark all tracked files as seen |
| `get_tag_info`, `write_tag_info`, `delete_tag_info` | Custom tags of a tracked file |
| `check_container_duplication(container_index, extra_source=None)` | The file already linked to a container, if any |

### `shellarc_engine.transfer`

| Name | Description |
| --- | --- |
| `file_transfer.FileTransfer()` | `upload_file(local_file_path, r2_key_prefix, r2_filename)`, `download_file(r2_key_prefix, r2_filename, local_destination_path)` |
| `transfer_base.RemoteKeyPrefix` | `PROJECT_FILE` (`production/stage/`), `DATA_BINARY` (`production/data/`), `DELIVERIES` (`production/delivery/`), `NOTIFICATIONS` (`production/notice/`) |
| `durable_lock.DurableLock()` | `acquire_lock`, `release_lock(token)`, `is_locked`, `query_lock_info`, `match_token(token)` |
| `durable_lock.LockRemote(metadata=None)` | Context manager. `.token` is `None` if the lock was not obtained. |
| `workflows` | `available_actions()`, `run_workflow(action, *args, **kwargs)` |
| `transfer_utils.TransferUtils` | `check_url_connection()`: is the network reachable |

```python
with LockRemote() as lock:
    if lock.token is not None:
        ...   # submit
```

### `shellarc_engine.config`

| Name | Description |
| --- | --- |
| `read_config.ReadClientConfig` | `get_config_item(*keys)`, `write_config_item(value, *keys)`, `get_mounted_dir()` |
| `msk_root` | `default_msk_root`, `env_msk_root`, `usable_msk_root`, `apply_msk_root(path)`, `persist_msk_root(path)` |

### `shellarc_msk`

| Class | Main members |
| --- | --- |
| `MSK_HexIndex(value=None, do_make=False)` | A `str` of `0x` + 32 hex digits. `to_bytes`, `from_bytes` |
| `MSK_Type(type_index=None, type_name=None, type_literals=None, allow_make=False)` | `list_types()` |
| `MSK_Property(prop_index=None, prop_type=None, prop_name=None, allow_make=False)` | `list_properties()` |
| `MSK_Address(adress_index=None, adress_type=None, adress_value=None)` | `.adress_index`, `.type`, `.value` |
| `MSK_Field(field_name, allow_make=False)` | `.field_ls`, `field_names()`, `def_field(prop, type)` |
| `MSK_Entity(entity_chunk)` | `.container_index`, `.prop`, `.address` |
| `MSK_Container(field_name, container_index)` | List of entities. `request_entity`, `request_adress`, `write_entity`, `get_existing_properties` |
| `MSK_ContainerCollection(field_name)` | `container_iter`, `entities_iter`, `filter_container`, `request_container`, `write_entity` |
| `MSKDN_Metanode(prim_node=0, iterable=None)` | `container_to_metanode`, `get_prim_node`, `request_entity_from_str` |
| `MSKDN_Hypergraph(field_name)` | `get_abstract_edge(upstream_metanodes, target_prop, max_count=1)` |
| `MSKUT_PathSolver()` | `set_root(path)`; `mskfs_space`, `mskfs_client`, `mskfs_tmp`, `mskfs_backup`, `mskfs_packages` |

Object errors derive from `MSKObjectError` (`mskex/msk_objerror.py`), diff errors from `MSKDiffError` (`mskex/msk_differror.py`).

## Worker API

All routes are `POST` with a JSON body and `Authorization: Bearer <API_TOKEN>`.

| Route | Body | Response |
| --- | --- | --- |
| `/upload/presign` | `key?`, `contentType?`, `ext?` | `key`, `url`, `method`, `headers`, `expiresIn` (300 s) |
| `/upload/complete` | `key` | `ok`, `key`, `size`, `contentType` |
| `/download/presign` | `key`, `filename?` | `key`, `url`, `method`, `expiresIn` (300 s) |
| `/lock/acquire` | `name`, `ttlSec?` (1–3600, default 60), `metadata?` (≤ 4096 bytes) | `ok`, `token`, `lock`; **409** if already locked |
| `/lock/status` | `name` | `locked` |
| `/lock/info` | `name` | `locked`, and if so `owner`, `acquiredAt`, `expiresAt`, `metadata`, `remainingMs` |
| `/lock/token_match` | `name`, `token` | `matched` |
| `/lock/release` | `name`, `token` | `ok`, `released`; **403** for a wrong token |

`name` must match `[A-Za-z0-9._:-]{1,128}`. The engine uses the single lock `MSK_submission`.

Other errors: **401** bad token, **404** unknown route or object, **400** invalid input.
