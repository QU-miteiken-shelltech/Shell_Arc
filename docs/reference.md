# Technical Reference

Complete reference for ShellArc 2027 executables, CLI commands, environment variables, configuration schemas, package manifests, binary formats, Python APIs, inline expressions, and Cloudflare Worker HTTP endpoints.

---

## 1. Executables & Launch Flags

### Engine Server (`bin/sser`)
```bash
./bin/sser
# Equivalent to: uv run src/shellarc_engine/shellarc_server.py
```
Starts the local RPyC `ClassicService` daemon and `pystray` system tray icon.

### Desktop Client (`bin/sarc`)
```bash
./bin/sarc [OPTIONS]
# Equivalent to: uv run src/shellarc_client/main.py [OPTIONS]
```

| Flag | Description |
|---|---|
| `-c`, `--clean` | Open Clean mode (`Data` and `Config` tabs only) |
| `-i`, `--inspect` | Open Inspector mode (`.msk_*` binary inspector only) |
| `-d`, `--root` | Force the `MSK_ROOT` initialization wizard even if a root is already configured |
| `--lang <locale>` | Override UI locale (e.g., `en`, `ja`; defaults to OS locale) |

> Pass Python's `-O` flag (`uv run python -O src/shellarc_client/main.py ...`) to disable the `__debug__` backup/restore-on-exit hook (`msk` -> `msk_1`).

### Standalone Embedded Web Window
```bash
uv run python -m shellarc_client.ui.web_ops.web_window <path/to/index.html> [--title "Window Title"]
```

### Standalone Tkinter MSK Debugger (Direct In-Process)
```bash
uv run python dev/debugger.py [--root <MSK_ROOT>] [--pkg-parent <dir>] [--field <Field>]
```
> Do not run concurrently with `shellarc_server` modifying the same `MSK_ROOT`.

---

## 2. CLI Reference (`shellarc_cli`)

Invocation:
```bash
uv run python -m shellarc_cli <command> [subcommand] [args...] [--json]
```

Every leaf subcommand accepts **`--json`** to emit machine-readable JSON (`ensure_ascii=False, indent=2`) instead of human-readable text. Requires a running `shellarc_server`.

### Status
| Command | Arguments / Flags | Description |
|---|---|---|
| `status` | `--json` | Prints server connection status and active `MSK_ROOT` path. |

### Fields
| Command | Arguments / Flags | Description |
|---|---|---|
| `field list` | `--json` | Lists all declared field names. |
| `field show` | `<field>` `--json` | Shows `(property, type)` definitions of an existing field. |
| `field create` | `<field>` `--json` | Declares a new field (rejects duplicates). |
| `field add-prop` | `<field> <prop>` `--json` | Adds an existing property (`NAME` or `NAME:TYPE`) to a field's definition. |

### Types
| Command | Arguments / Flags | Description |
|---|---|---|
| `type list` | `--json` | Lists all types and their resolved literal strings. |
| `type create` | `<name>` `[--literal VAL ...]` `--json` | Creates a new type with optional repeatable `--literal` enum values. |

### Properties
| Command | Arguments / Flags | Description |
|---|---|---|
| `prop list` | `--json` | Lists all registered properties (`NAME:TYPE`). |
| `prop create` | `<name> <type>` `--json` | Creates a property bound to an existing type. |

### Containers
| Command | Arguments / Flags | Description |
|---|---|---|
| `container list` | `<field>` `--json` | Lists all containers and their properties in `<field>`. |
| `container show` | `<field> <id>` `--json` | Shows one container matched by hex prefix (with or without `0x`). |
| `container find` | `<field> <PROP=VALUE>...` `--json` | Finds containers matching all `PROP=VALUE` predicates without creating new addresses. |
| `container set` | `<field> <PROP=VALUE>...` `[--id ID \| --where PROP=VALUE ...]` `[--override]` `--json` | Updates or creates a container. With neither `--id` nor `--where`, creates a new container. With `--where`, updates the unique match or creates a new container seeded with both conditions and values (errors if >1 match). `--override` permits properties outside the field schema. |
| `container step` | `<field> <id> <prop> <step:int>` `[--absolute]` `--json` | Moves a literal-typed property by relative offset `<step>` (or to 0-based index `<step>` with `--absolute`). |

### Managed Files (`mount`)
| Command | Arguments / Flags | Description |
|---|---|---|
| `files list` | `--json` | Lists `tracking` (with container ID), `detected`, and `untracked` files. |
| `files scan` | `--json` | Scans `mounted_dir` for `detected`, `edited`, and `missing` files, persists `detected`, and updates scan timestamps if edits exist. |
| `files track` | `<path> --container <full_id>` `--json` | Tracks an existing file and binds it 1-to-1 to `<full_id>`. |
| `files untrack` | `<path>` `--json` | Moves a `tracking` or `detected` file to `untracked`. |

---

## 3. Environment Variables & Default Paths

| Variable | Required By | Description |
|---|---|---|
| `MSK_ROOT` | `MSKUT_PathSolver`, `shellarc_server`, `engine_hook` | Path to the workspace root directory. |
| `API_ENTRY_URL` | `shellarc_engine.transfer.transfer_base.TransferBase` | Base HTTPS URL of the deployed Cloudflare Worker. |

### Default `MSK_ROOT` Locations (`msk_root.default_msk_root()`)
- **Windows**: `%APPDATA%\ShellArc2027`
- **macOS**: `~/Library/Application Support/ShellArc2027`
- **Linux**: `$XDG_DATA_HOME/ShellArc2027` (fallback `~/.local/share/ShellArc2027`)

### Server Discovery (`server.json`)
Search order used by `shellarc_link/engine_hook.py`:
1. `$MSK_ROOT/tmp/server.json` (when `MSK_ROOT` is set)
2. `<tempdir>/shellarc-<user>/server.json`

Schema:
```json
{
  "host": "127.0.0.1",
  "port": 54321,
  "token": "<64-char hex string>"
}
```

---

## 4. Configuration File Schemas

### `<MSK_ROOT>/client/client_config.json`
Managed by `shellarc_engine.config.read_config.ReadClientConfig`. If a config file is missing on read, the missing files are copied from `resources/init_config/client/` (workflows only when there is no `workflows/` folder):

```json
{
  "mounted_dir": "/path/to/workspace/mount",
  "user_name": "artist_name",
  "managed_files": {
    "tracking": {
      "/path/to/file.clip": {
        "affiliation": "0x0123456789abcdef0123456789abcdef",
        "last_scanned": "1734170000.0",
        "custom_tags": {
          "Status": {
            "expression": "set_text(status)",
            "base_color": "#ff16a085"
          }
        }
      }
    },
    "detected": [],
    "untracked": []
  },
  "msk_merge": {
    "Main": {
      "last_merged_at": "2026-12-14T11:00:00+00:00",
      "checked_length": 4800
    }
  }
}
```

### `<MSK_ROOT>/client/profile_config.json`
Managed by `shellarc_engine.config.read_config.ReadProfileConfig`. Settings shared by a team.

```json
{
  "file_linkage": {
    "filter_property": [["cut", "Str"], ["work", "Str"]],
    "store_property": [["file", "Str"]],
    "record_field": "Main"
  },
  "tables": ["schedule"],
  "indicators_settings": {},
  "chat_ops": {
    "space": "!room_or_space_id",
    "pivot_property": ["cut", "Str"]
  }
}
```

### `<MSK_ROOT>/client/workflows/*.py`
Each script declares its actions in a module level literal, read by `available_workflows()` without running the script:

```python
SHELLARC_WORKFLOW_CONFIG = [{"display_name": "Upload", "action_func": "run", "order": 0}]
```

`display_name` is the button label and `action_func` a function of the same script. `order` is an optional integer (smaller first; actions without it come last, in file name order). Files starting with `_` are skipped.

### `<MSK_ROOT>/client/table_<name>.json`
Written by `shellarc_engine.tables.table_capture.write_to_disk()` and loaded by `TableBuilder`:

```json
{
  "field_name": "Main",
  "headers": {
    "vertical": [
      {
        "header_prop": ["work", "Str"],
        "header_pos": 0,
        "start_pos": 2,
        "max_count": 20,
        "step": 1,
        "repetition": 1,
        "sort_flag": 1
      }
    ],
    "horizontal": []
  },
  "cell_setters": [
    {
      "arrow_info": {
        "upstreams": [[1, 0], [0, 1]],
        "derivative": [[1, 1]]
      },
      "target_prop": ["status", "Status"],
      "max_metanode_num": "10",
      "item_display": "VAL",
      "nodes_display": "0"
    }
  ],
  "cell_expanders": [
    {
      "arrow_info": {
        "upstreams": [[1, 1]],
        "derivative": [[5, 10]]
      }
    }
  ]
}
```
- `start_pos` is **1-based** (`int(start_pos) - 1` internally).
- `arrow_info` coordinates are **`[col, row]`** pairs (transposed to `(row, col)` when indexing `TableGrid`).
- `headers.vertical` writes across a **row** (`is_vertical=True`, column headers); `headers.horizontal` writes down a **column** (`is_vertical=False`, row headers).

### `<MSK_ROOT>/dcc/dcc_config.json`
Parsed by `shellarc_engine.config.dcc_spec.resolve_tools()`:

```json
{
  "tools": {
    "Blender": null,
    "Maya": "2025",
    "Houdini": {
      "version": "20.5",
      "strict": true,
      "paths": {
        "Darwin": ["/Applications/Houdini/Houdini20.5.*/Houdini*.app"],
        "Windows": ["C:/Program Files/Side Effects Software/Houdini 20.5.*/bin/houdini.exe"],
        "Linux": ["/opt/hfs20.5.*/bin/houdini"]
      },
      "launch": {
        "args": ["{exe}", "--flag"],
        "env": {
          "HOUDINI_PATH": "./otls{pathsep}{HOUDINI_PATH}"
        },
        "cwd": "./work"
      }
    }
  }
}
```
- **Tool spec shorthands**: `null` = latest version (non-strict); scalar (`"2025"`, `2025`, `4.2`) = strict version match; `dict` = full config (`version`, `strict`, `paths` as shared list or OS-keyed dict, `launch`).
- **Launch placeholders**: `{exe}` (resolved binary; inside macOS `.app`, `Contents/MacOS/<CFBundleExecutable>`), `{app}` (raw discovered path/bundle), `{version}`, `{pathsep}` (`os.pathsep`), `{<ENV_VAR>}` (existing environment variable value). Relative `./` and `../` entries resolve relative to `dcc_config.json`'s directory.
- **Built-in tool registry (`dcc_def.py`)**: 49 tools including Maya, 3ds Max, Blender, Houdini, ZBrush, Adobe CC apps, Substance 3D suite, Unreal Engine (reads Epic `LauncherInstalled.dat`), Unity (reads Unity Hub `secondaryInstallPath.json`), Nuke, Cinema 4D, KATANA, CLIP STUDIO PAINT, DaVinci Resolve, Toon Boom, TVPaint, OpenToonz, Live2D, Krita, GIMP, Godot, REAPER, Audacity, OBS Studio, etc.

### `<MSK_ROOT>/packages/<package_dir>/sa_package.ini`
Parsed by `shellarc_client.ui.package_ops.package_chip.PackageChip`. `<MSK_ROOT>/std_packages/<package_dir>/` has the same layout; it holds the official packages, which the button on the Package tab clones or updates with Git, so put your own packages in `packages/`:

```ini
[config]
type = qt_standalone        ; Required: cli | cli_wgui | qt_standalone | sa_override | webbased
name = My Tool              ; Display name (default: "unspecified")
description = Tool summary  ; Description (default: "unspecified")
icon = icon.png             ; Optional relative path to icon (scaled 100x100)
mount = work                ; Optional relative dir mounted to /work:rw in Podman
docker = ubuntu:latest      ; Container image when virtualized (default: ubuntu:latest)
virtualize = false          ; Set explicitly to "false" for host execution; otherwise defaults to Podman!

[entry]
common = entry.py           ; Or OS-specific keys: windows / macos / linux
```

**Package type contracts:**
1. **`cli`**: Entry file contains shell commands (blank lines and `#` comments stripped, joined with ` && `). Executed inside `podman run -it --rm` unless `virtualize = false` (which prompts and launches an OS terminal).
2. **`cli_wgui`**: Entry file is JSON defining a command template and GUI form:
   ```json
   {
     "cmd": "mytool",
     "gui": {
       "input": { "type": "file", "help": "Source file" },
       "mode":  { "type": "dropdown", "constrain": "fast/accurate", "default": "fast" },
       "count": { "type": "input", "constrain": "^[0-9]+$", "default": "1" },
       "force": { "type": "checkbox" }
     }
   }
   ```
3. **`qt_standalone`**: Entry `.py` file is dynamically loaded and must define `class ShellArcPackageEntryWin(QMainWindow)` accepting `parent=None`.
4. **`webbased`**: Entry `.html` file is served via `web_ops.web_window` (`LocalFolderServer` + `pywebview`).
5. **`sa_override`**: Reserved; currently unimplemented.

---

## 5. Binary File Format Reference (`<MSK_ROOT>/msk/`)

All integers are unsigned 64-bit little-endian (`<Q`, 8 bytes); all indices are 16-byte raw values (`MSK_HexIndex.to_bytes()`); all text is UTF-8.

| File | Layout |
|---|---|
| `.msk_type` | Repeated `[type_index: 16B][name_len: 8B <Q][type_name: name_len B][literal_0: 16B]...[literal_k: 16B]` |
| `.msk_type_offset` | Repeated `[record_offset: 8B <Q]` |
| `.msk_property` | Repeated `[prop_index: 16B][type_index: 16B][prop_name: variable UTF-8 up to next offset]` |
| `.msk_property_offset` | Repeated `[record_offset: 8B <Q]` |
| `.msk_field` | Repeated `[name_len: 8B <Q][field_name: name_len B]([prop_index: 16B][type_index: 16B]) * N` |
| `.msk_field_offset` | Repeated `[record_offset: 8B <Q]` |
| `.msk_address` | Repeated `[address_index: 16B][type_index: 16B][value_len: 8B <Q][value: value_len B]` |
| `.msk_address_offset` | Paged open-addressing hash table: `P` pages × `120,000` `<Q` slots (`960,000` bytes/page). Slot `0` = `filled_count`; Slots `1..119,999` = `record_offset + 1` (`0` = empty). Primary slot = `int(address_index, 0) % 119999`. New page appended when `min(filled_count) >= 80,000`. |
| `.msk_container_<field>` | Flat stream of 48-byte records: `[container_index: 16B][prop_index: 16B][address_index: 16B]` |

---

## 6. Core Python API Reference

### `shellarc_msk`
- `shellarc_msk.mskob.hexindex_obj.MSK_HexIndex(value=None, do_make=False)` — `.to_bytes()`, `.from_bytes(raw)`
- `shellarc_msk.mskob.type_obj.MSK_Type(type_index=None, type_name=None, type_literals=None, allow_make=False)` — `.list_types()`
- `shellarc_msk.mskob.property_obj.MSK_Property(prop_index=None, prop_type=None, prop_name=None, allow_make=False)` — `.list_properties()`
- `shellarc_msk.mskob.address_obj.MSK_Address(address_index=None, address_type=None, address_value=None, on_ram_data_cls=MSKUT_OnRamData)`
- `shellarc_msk.mskob.field_obj.MSK_Field(field_name, allow_make=False)` — `.field_names()`, `.def_field(prop, type)`
- `shellarc_msk.mskob.entity_obj.MSK_Entity(entity_chunk, on_ram_data_cls=MSKUT_OnRamData)` — `.container_index`, `.prop`, `.address`, `.general_eq(other)`
- `shellarc_msk.mskob.containercoll_obj.MSK_ContainerCollection(field_name)` — `.entities_iter()`, `.container_iter()`, `.filter_container(conditions, max_count=1, do_make=False)`, `.request_container(container_index)`, `.write_entity(container_index, prop, address=None, proceed_step=None, is_absolute_step=False, do_override=False)`
- `shellarc_msk.mskob.container_obj.MSK_Container(field_name, container_index=None, container_offset_counts=None)` — `.request_address(prop)`, `.request_entity(prop)`, `.request_entity_from_str(prop_name, type_name)`, `.get_existing_properties(get_name=False)`, `.write_entity(...)`
- `shellarc_msk.mskdn.hypergraph.MSKDN_Hypergraph(field_name)` — `.get_abstract_edge(upstream_metanodes, target_prop, max_count=1)`
- `shellarc_msk.mskut.path_solver.MSKUT_PathSolver` — `.set_root(root)`, `.mskfs_msk`, `.mskfs_client`, `.mskfs_backup`, `.mskfs_packages`, `.mskfs_stdpackages`, `.mskfs_dcc`, `.mskfs_tmp_`, `.mskfs_logs_`
- `shellarc_msk.mskdf.diff_solver.MSKDF_DiffSolver(ours, theirs, previous_checked, chunk_size=None)` — `.identity_diff()`, `.parallel_diff(ignore_exceeding=None)`, `.excessive_diff(exceeding="ours", conflict_solver=None)`
- `shellarc_msk.mskdf.msk_merge` — `pull_container_coll(...)`, `merge_container_coll(...)`
- Exceptions (`shellarc_msk.mskex`): `MSKObjectError` (`MSKObject_NoneCreationError`, `MSKObject_FormatError`, `MSKObject_ValidationError`, `MSKObject_ExistenceError`, `MSKObject_CachingError`, `MSKObject_QueryLogicError`), `MSKDiffError` (`MSKDiff_NonComparableError`, `MSKDiff_SettingsContradictionError`, `MSKDiff_InsufficientConfigError`, `MSKDiff_DataCorruptionError`), and `MSKUT_RootNotSetError`.

### `shellarc_engine`
- `mskio.create_msk`: `create_field`, `add_field_def`, `create_type`, `create_property`, `create_entity`, `create_by_filter`
- `mskio.read_msk`: `get_entities_by_property(target_field_name, requested_property, eliminate_duplication=True, eliminate_none=True, sort_flag=1)`, `filter_container_by_entity`, `solve_abst_edge`, `filter_container`
- `mskio.write_msk`: `update_info`, `proceed_info`
- `mskio.merge_msk`: `resolve_previous_checked`, `pull_container_coll`, `merge_container_coll`
- `config.msk_root`: `default_msk_root`, `env_msk_root`, `usable_msk_root`, `apply_msk_root`, `persist_msk_root`, `forget_msk_root`
- `config.read_config.ReadClientConfig`: `get_config_item(*keys)`, `write_config_item(val, *keys)`, `get_mounted_dir()`; `config.read_config.ReadProfileConfig`: `get_config_item(*keys)`, `write_config_item(val, *keys)`
- `config.root_profile`: `data_dirs`, `existing_items`, `clear_msk_root`, `backup_root`, `use_default_init_profile`, `write_mount_dir`, `ProfileInstaller`
- `config.dcc_spec`: `resolve_tools`, `build_launch_plan`, `set_override_path`, `launch_tool`
- `mount.mount_file_manager`: `get_mount_file_info`, `scan_mounted_dir`, `write_file_status`, `update_scanned_time`, `check_container_duplication`, `get_tag_info`, `write_tag_info`, `delete_tag_info`, `copy_to_mount`
- `transfer.transfer_base`: `RemoteKeyPrefix` (`PROJECT_FILE = "production/stage/"`, `DATA_BINARY = "production/data/"`, `DELIVERIES = "production/delivery/"`, `NOTIFICATIONS = "production/notice/"`), `TransferBase`
- `transfer.access_auth`: `start_login`, `get_token`, `current_user`, `logout`, `NotLoggedInError`
- `transfer.durable_lock`: `DurableLock`, `LockRemote`
- `transfer.file_transfer`: `upload_file`, `download_file`
- `transfer.workflows`: `available_workflows`, `run_workflow`

---

## 7. Cloudflare Worker HTTP API (`cloudflare/src/index.ts`)

All endpoints accept **`POST`** only (plus `OPTIONS` for CORS using `ALLOWED_ORIGIN`) and are protected by **Cloudflare Access**. The client logs in with `cloudflared access login` and sends the token as `cf-access-token`; the Worker verifies the `Cf-Access-Jwt-Assertion` header (Worker variables `ACCESS_TEAM_DOMAIN`, `ACCESS_AUD`), uses the e-mail address as the user ID, and returns `401` otherwise.

| Endpoint | Request JSON | Success Response | Error Codes |
|---|---|---|---|
| `/upload/presign` | `{ "key"?: str, "contentType"?: str, "ext"?: str }` | `{ "key", "url", "method": "PUT", "headers": {"Content-Type": ...}, "expiresIn": 300 }` | `401` |
| `/upload/complete` | `{ "key": str }` | `{ "ok": true, "key", "size", "contentType" }` | `401`, `404` |
| `/download/presign` | `{ "key": str, "filename"?: str }` | `{ "key", "url", "method": "GET", "expiresIn": 300 }` | `401`, `404` |
| `/lock/acquire` | `{ "name": str, "ttlSec"?: 1..3600, "metadata"?: obj }` (`name` matches `/^[A-Za-z0-9._:-]{1,128}$/`, metadata <= 4096 B) | `{ "ok": true, "token", "lock": { "owner", "acquiredAt", "expiresAt", "metadata" } }` | `400`, `401`, `409` (`{ "error": "locked", "holder": ... }`) |
| `/lock/status` | `{ "name": str }` | `{ "locked": bool }` | `400`, `401` |
| `/lock/info` | `{ "name": str }` | `{ "locked": false }` or `{ "locked": true, "owner", "acquiredAt", "expiresAt", "metadata", "remainingMs" }` | `400`, `401` |
| `/lock/token_match` | `{ "name": str, "token": str }` | `{ "matched": bool }` | `400`, `401` |
| `/lock/release` | `{ "name": str, "token": str }` | `{ "ok": true, "released": bool }` | `400`, `401`, `403` |

---

## 8. Inline Expression & Table Formatting Reference

### Tag & Graph Node Expressions (`InlineExpressionExecutorMixin`)
Used by `CustomTag` (TaskOps) and `MSKDN_NodeWidget` (GraphOps). Property names of the affiliated container are substituted with their string values, and helper functions below are bound to `self`:
- `set_base()` — resets styling to the base color.
- `set_color(hex_code)` — sets background color (`#AARRGGBB` / `#RRGGBB`).
- `set_fontcolor(hex_code)` — sets text color.
- `set_text(text)` — sets displayed label text.
- `set_fontsize(fontsize)` — sets font size.
- `set_padding(fontsize)` — sets padding.

### Table Cell Display Formatting (`TableCell`)
- **`item_display`**: Python expression evaluated per node with variable `VAL` bound to the node's string value (default: `"VAL"`).
- **`nodes_display`**: Template string combining formatted nodes from the cell's `MSKDN_Metanode`. Index placeholders `<n>` (e.g., `0`, `1`) expand to node `n`'s formatted output; `<n>!` outputs literal `<n>`. Default: `str(metanode.prim_node)`.
