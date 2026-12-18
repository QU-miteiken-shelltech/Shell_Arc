# AGENT.md

Guide for AI coding agents working on **ShellArc 2027** (`shellarc2027`), derived directly from the repository source code.

---

## 1. Project Overview

ShellArc 2027 is a creative-production pipeline, asset/task tracking, and DCC launcher platform written primarily in Python 3.13+ with a Cloudflare Workers backend for cloud file transfer and distributed locking.

It consists of six Python packages under `src/` plus a TypeScript Cloudflare Worker under `cloudflare/`:

- **`shellarc_msk`**: Custom binary entity/container database, 128-bit ID system, hypergraph derivation model, RAM/mmap storage, in-memory cache, and binary diff/merge routines.
- **`shellarc_engine`**: Headless backend engine and system-tray RPyC daemon (`shellarc_server.py`) providing high-level MSK CRUD/merge (`mskio`), workspace/profile/DCC configuration (`config`), local working-directory file tracking (`mount`), 2D hypergraph-derived spreadsheets (`tables`), and Cloudflare R2/Durable Object sync & workflow execution (`transfer`).
- **`shellarc_client`**: PySide6 desktop GUI that transparently proxies all `shellarc_engine` and `shellarc_msk` imports over RPyC to a running `shellarc_server`. Includes task tracking, embedded chat (`shellarc-chatops`), table builder, node graph editor, plugin/package launcher, DCC launcher, clean-mode schema/config editors, binary `.msk_*` inspector, and an isolated `pywebview` host.
- **`shellarc_link`**: Neutral RPyC bridge shared by the client and CLI. Depends only on `rpyc` (no Qt, no `shellarc_engine` / `shellarc_msk` imports). Its `engine_hook` module installs the import proxy.
- **`shellarc_cli`**: Command-line interface (`python -m shellarc_cli`) reusing `shellarc_link.engine_hook` to talk to the running `shellarc_server`.
- **`shellarc_devkit`**: Currently an empty placeholder package (`__init__.py` and empty `msk_debugger/tests/`).
- **`cloudflare/`**: Cloudflare Worker (`shellarc2027-communicate`) providing SigV4 presigned R2 upload/download URLs and a SQLite-backed Durable Object (`LockDO`) for distributed locking.

---

## 2. Repository Structure

```text
.
├── pyproject.toml                  # Python >=3.13, uv_build backend, deps, mypy dev group
├── .envrc                          # PATH_add bin
├── bin/
│   ├── sser                        # Launches shellarc_server via `uv run`
│   └── sarc                        # Launches shellarc_client via `uv run`
├── src/
│   ├── shellarc_msk/               # PEP 420 subpackages (no subpackage __init__.py)
│   │   ├── mskob/                  # Core objects & binary persistence
│   │   ├── mskdn/                  # Hypergraph / metanode / edge abstractions
│   │   ├── mskcc/                  # Global xxhash-validated object cache
│   │   ├── mskdf/                  # Binary diff solver & container pull/merge
│   │   ├── mskex/                  # MSKObjectError & MSKDiffError hierarchies
│   │   └── mskut/                  # Global RAM tables, mmap registry, MSKUT_PathSolver
│   ├── shellarc_engine/            # PEP 420 subpackages (no subpackage __init__.py)
│   │   ├── shellarc_server.py      # RPyC ClassicService + pystray tray daemon
│   │   ├── config/                 # MSK_ROOT, client/profile configs, profiles, DCC discovery
│   │   ├── expression/             # Empty directory
│   │   ├── mount/                  # Local mount folder scanner & file affiliation state
│   │   ├── mskio/                  # High-level create/read/write/merge wrappers
│   │   ├── tables/                 # Qt-independent TableGrid, TableCell, headers, capture
│   │   └── transfer/               # Cloudflare R2/DO HTTP client & dynamic workflow runner
│   ├── shellarc_client/            # PySide6 GUI
│   │   ├── main.py                 # Entry point, flags (-c, -i, -d, --lang), debug backup hook
│   │   ├── master_timer.py         # Unused wall-clock timer helper
│   │   ├── i18n/                   # Qt Linguist translations (shellarc_ja.ts / .qm)
│   │   ├── style/                  # Dark/light QPalette + templated modern.qss + widgets
│   │   └── ui/                     # main_ui.py + *_ops/ tabs & dialogs + web_ops/
│   ├── shellarc_link/              # RPyC bridge (no Qt): engine_hook.py
│   │   └── engine_hook.py          # sys.meta_path RPyC proxy hook for engine & msk
│   ├── shellarc_cli/               # CLI entry point (__main__.py, main.py)
│   └── shellarc_devkit/            # Empty placeholder
├── resources/
│   ├── splash.png
│   └── init_config/                # Template copied into new MSK_ROOT workspaces
│       ├── client/client_config.json
│       ├── client/profile_config.json
│       ├── dcc/dcc_config.json
│       └── packages/{ai_ops,paint}/ # Bundled qt_standalone example packages
├── cloudflare/
│   ├── package.json                # aws4fetch, wrangler, @cloudflare/workers-types
│   ├── wrangler.toml               # Gitignored! Worker/R2/DO bindings
│   └── src/index.ts                # Presigned R2 endpoints + LockDO Durable Object
├── dev/
│   └── debugger.py                 # Standalone Tkinter in-process MSK field table editor
├── workflows/                      # Gitignored; current workflow scripts (up/dl/appr)
└── workflows_o/                    # Gitignored; obsolete legacy workflow scripts
```

**Important packaging detail:** Subpackages inside `shellarc_msk` and `shellarc_engine` have **no `__init__.py`** (PEP 420 namespace packages). Always import via full module paths (e.g., `from shellarc_msk.mskob.address_obj import MSK_Address`).

**Gitignored local files:** `.env`, `.secret/`, `cloudflare/wrangler.toml`, `workflows/`, `workflows_o/`, `test.py`, `test1.py`, `mypy_audit.txt`, `*.diff`, and root HTML files are gitignored. Never commit credentials or tokens.

---

## 3. Development Setup & Commands

### Python Environment
- Requires **Python 3.13+** managed with **`uv`** (`uv_build` backend).
- Note that `shellarc-chatops` is pulled directly from Git (`https://github.com/QU-miteiken-shelltech/ShellArc_ChatOps.git`).
- Static typing dev dependency: `mypy` (`uv run mypy ...`).
- **No automated test suite** currently exists in the repository (`test.py` and `test1.py` are gitignored standalone GUI prototypes for the bundled `paint` and `ai_ops` packages).

### Running Components
1. **Start the engine server first** (required by both GUI client and CLI):
   ```bash
   ./bin/sser
   # or: uv run src/shellarc_engine/shellarc_server.py
   ```
2. **Start the desktop client:**
   ```bash
   ./bin/sarc                    # Default 7-tab workspace UI
   ./bin/sarc -c                 # Clean mode (Data + Config tabs only)
   ./bin/sarc -i                 # Inspector mode (binary .msk_* viewer only)
   ./bin/sarc -d                 # Force MSK_ROOT setup wizard
   ./bin/sarc --lang ja          # Override UI locale (e.g. ja, en)
   ```
   > **Debug-mode backup trap:** Unless Python is launched with `-O` (`uv run python -O src/shellarc_client/main.py`), `shellarc_client/main.py` copies `<MSK_ROOT>/msk` to `<MSK_ROOT>/msk_1` on startup and registers an `atexit` hook that **blocks on `input(...)`** asking whether to restore `msk_1` on exit.
3. **Run the CLI:**
   ```bash
   uv run python -m shellarc_cli <command> [--json]
   ```
   Commands: `status`, `field {list,show,create,add-prop}`, `type {list,create}`, `prop {list,create}`, `container {list,show,find,set,step}`, `files {list,scan,track,untrack}`.
4. **Run the standalone Tkinter MSK debugger** (direct in-process access; do **not** run concurrently with `shellarc_server` writing to the same root):
   ```bash
   uv run python dev/debugger.py --root <MSK_ROOT> [--field <Field>]
   ```
5. **Update/compile Qt translations (`src/shellarc_client/i18n/`):**
   ```bash
   uv run pyside6-lupdate <source_files> -ts src/shellarc_client/i18n/shellarc_ja.ts
   uv run pyside6-lrelease src/shellarc_client/i18n/shellarc_ja.ts
   ```
6. **Cloudflare Worker (`cloudflare/`):** Standard `npx wrangler dev` / `npx wrangler deploy` inside `cloudflare/` (requires `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, secrets, `ACCESS_TEAM_DOMAIN` / `ACCESS_AUD` variables and `wrangler.toml`).

---

## 4. Architecture & Process Model

### Two-Process Local RPyC Architecture
- **`shellarc_server.py`** hosts an `rpyc.utils.server.ThreadedServer` using `rpyc.core.service.ClassicService` bound to `127.0.0.1:0` (ephemeral port).
  - Generates a 256-bit hex token (`64` ASCII bytes) per run and verifies it in constant time (`hmac.compare_digest`) on the raw TCP socket before starting RPyC framing.
  - Publishes `{"host", "port", "token"}` atomically (`0o600` inside `0o700` dir) to:
    1. `<MSK_ROOT>/tmp/server.json` (when `MSK_ROOT` is set to an existing directory), and/or
    2. `<tempdir>/shellarc-<user>/server.json` (fallback before root is chosen).
  - Monkey-patches `MSKUT_PathSolver.set_root` so runtime root changes automatically publish `server.json` under the new root and redirect stdout/stderr (`os.dup2`) to `<MSK_ROOT>/logs/{normal_output,error_output}.log`.
  - Runs a `pystray.Icon` loop on the main thread (using `PyObjCTools.AppHelper.callAfter` and `MachSignals` on macOS) and manages `podman machine start/stop` on non-Linux hosts.
- **Engine-wide lock (`engine_lock.py`)**: the `EngineExclusiveLock` class (a `with` block); the server uses `LockedClassicService`, which runs every remote call (`HANDLE_CALL` / `HANDLE_CALLATTR`) under one `RLock`, so only one caller uses the engine at a time. A caller that cannot get it within 5 s gets `EngineBusyError`. Calls on `concurrent.futures.Future` are exempt (clients poll a running workflow's future). Workflows wait for the lock without a timeout and hold it until they end, so other clients get `EngineBusyError` meanwhile.
- **`shellarc_link/engine_hook.py`** intercepts imports of `shellarc_engine` and `shellarc_msk` at `sys.meta_path[0]`.
  - Discovers `server.json` (verifying POSIX `st_uid == os.getuid()`), sends the raw 64-byte token, connects via `rpyc.classic.connect_stream`, and exposes remote modules through a module-level `__getattr__` proxy.
  - **Ordering rule:** `install_shellarc_engine()` **must** execute before any `shellarc_engine` or `shellarc_msk` import. Both `shellarc_client/main.py` (at import time) and `shellarc_cli/main.py` (before deferred imports) rely on this.
  - **Proxy conversion rule:** Values returned from `shellarc_engine` / `shellarc_msk` in client/CLI code are RPyC netref proxies. Convert them with `str()`, `list()`, `dict()`, `Path(str(...))` before JSON serialization, Qt widget storage, or local filesystem operations.
  - **Shared-filesystem assumption:** Several client UI modules (`init_pages.py`, `config_ops_ui.py`, `launcher_ops_ui.py`, `task_ops_ui.py`, `inspect_ops_ui.py`) read/write files locally using paths returned from the remote `MSKUT_PathSolver`. Client and server are assumed to run on the same machine.

### Workspace Root (`MSK_ROOT`) & Directory Convention
Resolved by `MSKUT_PathSolver` (`src/shellarc_msk/mskut/path_solver.py`): uses class attribute `MSKUT_PathSolver.root` if set, else `os.environ["MSK_ROOT"]`, else raises `MSKUT_RootNotSetError`.

| Property on `MSKUT_PathSolver` | Subdir | Classification |
|---|---|---|
| `mskfs_msk` | `msk/` | Data dir (binary `.msk_*` store) |
| `mskfs_client` | `client/` | Data dir (`client_config.json`, `profile_config.json`, `table_*.json`, `workflows/`) |
| `mskfs_backup` | `backup/` | Data dir (pre-merge binary backups) |
| `mskfs_packages` | `packages/` | Data dir (plugin subdirectories with `sa_package.ini`) |
| `mskfs_stdpackages` | `std_packages/` | Data dir (standard packages, listed together with `packages/`) |
| `mskfs_dcc` | `dcc/` | Data dir (`dcc_config.json`) |
| `mskfs_tmp_` | `tmp/` | Runtime non-data dir (`server.json`, profile downloads) |
| `mskfs_logs_` | `logs/` | Runtime non-data dir (`normal_output.log`, `error_output.log`) |

**Semantic trailing-underscore convention:** `root_profile.py` introspects `vars(MSKUT_PathSolver)` properties starting with `mskfs_`. Properties **without** a trailing `_` are treated as user data directories (`data_dirs()`) that get cleared/backed up during root reset; properties **ending in `_`** (`mskfs_tmp_`, `mskfs_logs_`) are preserved. Accessing any `mskfs_*` property auto-creates the directory if missing. `data_dirs()` derives folder names from property names, with one explicit mapping (`stdpackages` → `std_packages`).

---

## 5. Core Data Model & Binary Format (`shellarc_msk`)

### Object Model & Deterministic IDs (`mskob/`)
- **`MSK_HexIndex(str)`**: 128-bit hex string `"0x" + 32 hex chars` (16 raw bytes). Null sentinel: `"0x" + "0"*32`.
  - `MSK_Type`: `MD5(type_name)`
  - `MSK_Property`: `MD5(f"{type_name}::{prop_name}")`
  - `MSK_Address`: `MD5(f"{type_name}::{address_value}")`
  - `MSK_Container` (new via `do_make=True`): random `UUIDv4`
- **`MSK_Type`**: Named type with optional enum-like `type_literals: list[MSK_HexIndex]`.
- **`MSK_Property`**: Named property bound to an `MSK_Type`.
- **`MSK_Address`** (`address_obj.py`): Interned `(MSK_Type, str)` value. **Has no `allow_make` flag** — constructing with `(address_type, address_value)` always creates and persists on miss. Supports `on_ram_data_cls=MSKUT_OnRamTmpData` for in-memory-only tables without touching local disk.
- **`MSK_Field`**: Schema mapping `field_name -> list[(MSK_Property, MSK_Type)]`. Raises `MSKObject_ExistenceError` on miss when `allow_make=False` (unlike Type/Property/Address, which return null-index instances).
- **`MSK_Entity`**: Fixed 48-byte record `(container_index, prop_index, address_index)` with `@cached_property` resolution of `prop` (always local `MSKUT_OnRamData`) and `address` (uses `self.on_ram_data_cls`).
- **`MSK_ContainerCollection`**: Field-scoped collection over `.msk_container_<field_name>` backed by `mmap`. Supports `entities_iter()`, `container_iter()`, AND-intersection `filter_container(conditions, max_count, do_make)`, `request_container()`, and `write_entity(container_index, prop, address=..., proceed_step=..., is_absolute_step=..., do_override=...)`.
  - Note: `write_entity(..., do_override=True)` still requires `MSK_Field(field_name)` to exist; it only bypasses the `(prop, prop_type) in field_ls` schema check.
- **`MSK_Container(UserList[MSK_Entity], MSK_ContainerCollection)`**: Single container's entities with `request_address`, `request_entity`, `request_entity_from_str`, `get_existing_properties`, and `write_entity`.

### On-Disk Binary Layout (`<MSK_ROOT>/msk/`)
All integers are **little-endian unsigned 64-bit (`<Q`, 8 bytes)**; all indices are **16 raw bytes**; strings are **UTF-8**.

| File(s) | Format |
|---|---|
| `.msk_type`, `.msk_type_offset` | Append-only records: `type_idx(16B) \| name_len(8B) \| name \| literal_idx(16B)*`; offset table stores 8B record start offsets. |
| `.msk_property`, `.msk_property_offset` | Append-only records: `prop_idx(16B) \| type_idx(16B) \| name(to next offset)`; offset table stores 8B start offsets. |
| `.msk_field`, `.msk_field_offset` | Records: `name_len(8B) \| name \| (prop_idx(16B) \| type_idx(16B))*`; `def_field()` splices 32B in-place, shifts subsequent offsets by +32, and rewrites both files. |
| `.msk_address`, `.msk_address_offset` | `.msk_address` is append-only: `addr_idx(16B) \| type_idx(16B) \| val_len(8B) \| value`. `.msk_address_offset` is a **paged open-addressing hash table**: each page is `120,000 * 8 = 960,000` bytes (`slot 0` = filled count; `slots 1..119,999` = `record_offset + 1`, `0` = empty; primary slot = `int(idx, 0) % 119999`; adds new page when `min(filled_counts) >= 80,000`). |
| `.msk_container_<field>` | Headerless flat stream of **48-byte** `MSK_Entity` chunks: `container_idx(16B) \| prop_idx(16B) \| addr_idx(16B)`. Memory-mapped via `MSKUT_OnRamMmap`; existing entity updates overwrite in-place, new entities append and re-mmap. |

### Hypergraph (`mskdn/`), Caching (`mskcc/`), RAM State (`mskut/`), and Diff/Merge (`mskdf/`)
- **`mskdn`**: `MSKDN_VNode` wraps an `MSK_Entity`; `MSKDN_Metanode(UserList[MSKDN_VNode])` tracks a primary node index `prim_node = 0`; `MSKDN_Hypergraph(MSK_ContainerCollection).get_abstract_edge(upstream_metanodes, target_prop, max_count)` filters containers matching every upstream metanode's primary `(prop, address)` and returns an `MSKDN_AbstEdge(upstream, derivative, deriving_property)`.
- **`mskcc`**: `MSKCC_CACHE` caches decorated lookup methods keyed by `(func, *_index)` and invalidated by `xxhash.xxh3_64_hexdigest(source_bin)`. Decorated methods **must** receive `allow_make` and a `*_index` parameter as **keyword arguments**.
- **`mskut`**:
  - `MSKUT_OnRamData` holds process-global binary tables and `container_index_table: dict[MSK_HexIndex, list[int]]`.
  - `MSKUT_OnRamTmpData` (`on_memory_only = True`) stages remote ("theirs") address tables during pull/merge without touching disk; provides `clear_all()`.
  - `MSKUT_OnRamMmap` manages per-field `mmap` objects (empty files store `b""`) and closes them via `atexit`.
- **`mskdf`**:
  - `MSKDF_DiffSolver` provides `identity_diff()`, divide-and-conquer `parallel_diff()` over `[0:previous_checked]`, and tail `excessive_diff()` beyond `previous_checked`.
  - `pull_container_coll` backs up the 3 files to `mskfs_backup`, atomically swaps incoming container via `.merging` + `os.replace()` (preventing `SIGBUS`), resolves conflicts **theirs-wins** on 32-byte `(container + prop)` prefixes, preserves local-only tail rows, and **intentionally leaves `MSKUT_OnRamTmpData` populated** with remote + local-only addresses for the caller to upload and clear.

---

## 6. Engine Subsystems (`shellarc_engine`) & Cloud Sync

### `mskio/`
- High-level wrappers over `shellarc_msk`: `create_msk.py` (`create_field`, `add_field_def`, `create_type`, `create_property`, `create_entity`, `create_by_filter`), `read_msk.py` (`get_entities_by_property`, `filter_container_by_entity`, `solve_abst_edge`, `filter_container`), `write_msk.py` (`update_info`, `proceed_info`), and `merge_msk.py`.
- `merge_msk.py` persists per-field sync checkpoints in `client_config.json["msk_merge"][field_name] = {"last_merged_at": <UTC ISO>, "checked_length": <int>}` (validated as non-negative multiple of 48). `pull_container_coll` stores `len(incoming_container_bin)` (remote length before local append) so failed uploads safely re-check the tail.

### `config/`
- `msk_root.py`: OS-specific default root (`%APPDATA%\ShellArc2027`, `~/Library/Application Support/ShellArc2027`, `$XDG_DATA_HOME/ShellArc2027`), shell-profile persistence (`~/.zshenv` / `~/.bash_profile` / `~/.profile` / `setx`), and `forget_msk_root()`.
- `read_config.py`: `ReadClientConfig` wraps `<MSK_ROOT>/client/client_config.json` (per-user keys) and `ReadProfileConfig` wraps `client/profile_config.json` (team-shared keys), both using recursive `defaultdict` deserialization.
- `root_profile.py`: Workspace inspection, safe clear/backup (blocks operating on `Path.home()` or its ancestors), copying `resources/init_config/`, and `ProfileInstaller` (threaded HTTPS `.zip` downloader with Zip-Slip, symlink, and free-space checks; polled by client over RPyC).
- `dcc_def.py` & `dcc_spec.py`: Built-in discovery registry for 49 DCC/creative applications across Windows/macOS/Linux, plus Epic Games Launcher & Unity Hub detection, version extraction (path regex, macOS `Info.plist`, Windows PowerShell `ProductVersion`), override persistence in `<MSK_ROOT>/dcc/dcc_config.json`, template expansion (`{exe}`, `{app}`, `{version}`, `{pathsep}`, `{<ENV>}`), and `subprocess.Popen` launching.

### `mount/mount_file_manager.py`
- Manages a plain local directory (`client_config.json["mounted_dir"]`), **not** an OS/FUSE mount. No content hashing, deduplication, or file locks.
- Tracks top-level non-hidden files in `client_config.json["managed_files"]` across three mutually exclusive states with precedence `tracking > untracked > detected`.
- **1-to-1 container affiliation invariant:** A container hex index can belong to at most one tracked file; binding another file to the same container displaces the previous file back into `detected`.
- Edit detection uses `path.stat().st_mtime > float(last_scanned)`. Custom per-file tags are also stored under each tracked file entry.

### `tables/`
- Qt-free 2D table builder backed by `TableGrid` (`grid[row][col]`), `TableCell` (holding an `MSKDN_Metanode`, `item_display` expression with `VAL`, and `nodes_display` `<n>` template), `BuildHeader`, `SetCells`, `table_capture` (global capture buffers serialized to `<MSK_ROOT>/client/table_<name>.json`), and `TableBuilder`.
- **Coordinate convention:** `arrow_info` dictionaries (`upstreams`, `derivative`) use **`(col, row)`** tuples, while `TableGrid` indexes **`(row, col)`**; `SetCells` transposes `(p[1], p[0])`. `start_pos` in JSON/UI is 1-based.
- **Header orientation convention:** `is_vertical=True` writes across a **row** (`header_pos["rows"]`, column headers); `is_vertical=False` writes down a **column** (`header_pos["cols"]`, row headers).

### `transfer/`, `cloudflare/src/index.ts`, & `workflows/`
- **`TransferBase`** calls the Cloudflare Worker against `API_ENTRY_URL` with a Cloudflare Access token (`cf-access-token`), obtained through `cloudflared` (`transfer/access_auth.py`); the Worker verifies the Access JWT (`ACCESS_TEAM_DOMAIN`, `ACCESS_AUD`). Remote key prefixes (`RemoteKeyPrefix`): `production/stage/`, `production/data/`, `production/delivery/`, `production/notice/`.
- **Worker endpoints** (`POST` only + `OPTIONS` CORS):
  - `/upload/presign` (300s R2 PUT URL), `/upload/complete` (verifies `BUCKET.head(key)`), `/download/presign` (300s R2 GET URL with sanitized `Content-Disposition`).
  - `/lock/{acquire,status,info,release,token_match}` routed to `LockDO` (`env.LOCK.idFromName(name)`), storing a single `LockRecord` with alarm-based TTL expiration (1–3600s; client uses lock `"MSK_submission"`, `ttlSec=65`).
- **`workflows.py`** `available_workflows()` collects the actions from the literal `SHELLARC_WORKFLOW_CONFIG` list (`display_name`, `action_func`, optional `order`) of each `<MSK_ROOT>/client/workflows/*.py`, parsed with `ast` without running it. `run_workflow` takes one of these entries and validates it synchronously, then loads and runs the script on a single background worker thread (actions are serialized) and returns a `concurrent.futures.Future`; failures are printed to stderr. The worker holds the engine-wide lock (`shellarc_engine/engine_lock.py`) for the whole run. Arguments must not be client-side netrefs, since the client is no longer serving the connection while the workflow runs.
- **Distributed sync protocol (`workflows/{up,dl,appr}_workflow.py`):**
  1. Upload large production stage files **before** acquiring the 65s lock (ASCII-safe segment encoding with `"B64" + base64(..., altchars=b"-~")`).
  2. Acquire `LockRemote`, download `.msk_container_<field>`, `.msk_address`, `.msk_address_offset`, run `merge_msk.pull_container_coll`, perform writes on fresh `MSK_Container` handles, copy newly written addresses into `MSKUT_OnRamTmpData`, verify `match_token()` and `remainingMs > 20_000`.
  3. Upload **addresses before container**: `MSKUT_OnRamTmpData.address_bin` (`.msk_address`), `MSKUT_OnRamTmpData.address_offset_bin` (`.msk_address_offset`), then local `.msk_container_<field>`. Never upload local address tables directly (they lack addresses added by other users in other fields).
  4. Always call `MSKUT_OnRamTmpData.clear_all()` in `finally`; on exception during write/upload, restore pre-write bytes and reload RAM/mmap.

---

## 7. Desktop Client (`shellarc_client`), CLI (`shellarc_cli`), & Packages

### Client UI Conventions (`src/shellarc_client/`)
- **Main window (`ui/main_ui.py`)**: 7 default tabs (`Call`, `Task`, `Chat`, `Table`, `Graph`, `Package`, `Launcher`); `-c` clean mode (`Data`, `Config`); `-i` inspect mode (`Inspect`).
  - `TaskOpsUi` populates lazily on tab switch (`_on_tab_changed`), not in `__init__`.
  - `TaskCallDialog` starts workflows on the engine and hands the returned remote `Future` to `WorkflowStatusDialog`, which polls it with a `QTimer` and shows running / completed / failed.
  - No `QThread` workers exist; RPyC calls run synchronously on the Qt main thread. `web_ops` spawns a separate Python process (`python -m shellarc_client.ui.web_ops.web_window`) serving a local folder on `127.0.0.1:0` behind a random 16-byte URL path token because `pywebview` and Qt both require the OS main thread.
- **Styling (`style/`)**: `apply_theme(app, dark=True)` applies Fusion + `QPalette` + templated `modern.qss`. Use dynamic Qt properties (`role="title"|"heading"|"muted"`, `variant="primary"|"danger"`, `WA_StyledBackground`) instead of hardcoding colors or overriding widget stylesheets. Buttons in dialogs/panels explicitly set `setAutoDefault(False)`.
- **i18n (`i18n/`)**: Keep source text in English via `self.tr(...)` / `QCoreApplication.translate(...)`. Keep internal dict keys/signal payloads in English and mark them with `QT_TRANSLATE_NOOP`.
- **Chat integration (`ui/chat_ops/chat_ops_ui.py`)**: Wraps `shellarc_chatops.ChatOpsWidget`, synchronizing a side `GraphOpsUi` (`ChatGraphPanel`, per-pivot `MSKDN_NodeScene`) and bottom `ChatTaskChips` (`TaskOpsUi` subclass) when `channel_pivot_changed` fires.

### Package / Plugin System (`ui/package_ops/`, `resources/init_config/packages/`)
Subdirectories of `<MSK_ROOT>/std_packages/` and `<MSK_ROOT>/packages/` containing `sa_package.ini` are loaded as `PackageChip` cards:
- `[config]`: `type` (`cli`, `cli_wgui`, `qt_standalone`, `sa_override`, `webbased`), `name`, `description`, `icon`, `mount` (mounted at `/work:rw` in Podman), `docker` (default `"ubuntu:latest"`), `virtualize` (**defaults to `True` / Podman unless explicitly set to `"false"`**).
- `[entry]`: either `common = <relpath>` or OS-specific keys `windows` / `macos` / `linux`.
- **`qt_standalone` contract**: Dynamically loads `entry.py` and expects a class named `ShellArcPackageEntryWin` inheriting `QMainWindow` with `parent=None`. Bundled packages (`ai_ops`, `paint`) are self-contained (no ShellArc imports).
- **`sa_override`**: Currently an unimplemented stub (`...`).
- **Official packages (`package_ops_ui.py`)**: The tab button clones (or fetches and hard-resets) `std_packages/` from the `ShellArc_Official_Packages` repository with `pygit2`, on the Qt main thread. It sets the process-wide `pygit2.settings` connect (10 s) and server (30 s) timeouts, and shows `pygit2.GitError` in a warning dialog.

---

## 8. Preserved Naming Quirks & Intentional Conventions

Do **not** rename these identifiers/filenames casually without updating every cross-package caller and on-disk schema:

- **Address table filenames**: the current names are `.msk_address` / `.msk_address_offset`. Workspaces written before the rename still use `.msk_adress` / `.msk_adress_offset`. Read paths accept both through `resolve_address_files` in `address_obj.py`, which keeps the legacy fallback for backward compatibility. Do **not** remove that fallback. All Python identifiers use the standard `address` spelling.
- **`derivative` key**: table files written before the rename use `arrow_info["derivitive"]`, which `TableBuilder._set_cell` still accepts. Do **not** remove that fallback.
- **Internal MSK methods**: `MSK_Field._declare_field`, `MSK_Property._make_new_type`.

---

## 9. Critical Invariants, Hazards & Known Bugs in Current Code

Keep these active hazards in mind when modifying or debugging the codebase:

### State, Caching & Proxy Traps
1. **Process-global mutable state in `shellarc_msk`**: `MSKUT_OnRamData`, `MSKUT_OnRamTmpData`, `MSKUT_OnRamMmap.container_bins`, and `MSKCC_CACHE` are process-wide globals. Calling `MSKUT_PathSolver.set_root()` does **not** clear them. `container_index_table` is keyed only by `MSK_HexIndex` across all fields.
2. **Stale `container_bin` mmap references**: `MSK_ContainerCollection.__init__` caches `self.container_bin`. Appending an entity re-registers a new `mmap` without updating other live `MSK_ContainerCollection` / `MSK_Container` instances; always instantiate fresh handles after writes/pulls.
3. **`MSKCC_CACHE` behavior**: Re-hashes the entire `source_bin` with `xxh3_64` on every call; keys by function object (not `on_ram_data_cls`), so alternating lookups between `MSKUT_OnRamData` and `MSKUT_OnRamTmpData` thrashes the cache.
4. **Address table performance**: `MSK_Address._search_target_address` does not stop linear probing on empty slots (a miss scans all `119,999 * num_pages` slots), and every new address insertion rewrites the entire `.msk_address_offset` file (`>= 960 KB`).
5. **`ReadClientConfig` & `mount_file_manager` import-time side effects**: Importing `read_config.py` immediately resolves `MSKUT_PathSolver().mskfs_client` (fails if `MSK_ROOT` is unset and freezes the path). Importing `mount_file_manager.py` freezes `mounted_dir` at import time. `ReadClientConfig.write_config_item()` mutates cached `cls.CLIENT_CONFIG` without reloading from disk first, and missing keys return `{}` (causing `TypeError` when callers expect `list`).

### Active Bugs Worth Knowing Before Touching Related Code
- **`shellarc_msk`**:
  - `mskdf/msk_merge.py` (`merge_container_coll`): Broken — looks up `ours` chunks in `MSKUT_OnRamTmpData` (theirs), and crashes with `MSKObject_FormatError` when only one side exceeds `previous_checked` because `excessive_diff` returns a `dict` instead of calling `conflict_solver`. Use `pull_container_coll` for sync.
  - `mskob/container_obj.py` (`MSK_Container.write_entity`): Missing `return` statements (returns `None`) and never appends to `self.data`, so repeated writes on an initially empty `MSK_Container` pass `force_append=True` repeatedly and create duplicate rows.
  - `mskob/property_obj.py` (`MSK_Property.list_properties()`): Does not load disk tables if `MSKUT_OnRamData.property_bin is None` (which is why `shellarc_cli` instantiates a dummy `MSK_Property` first).
  - `mskob/type_obj.py` (`MSK_Type.__init__`): Passing `type_literals=[...]` eagerly creates/persists `MSK_Address` entries even when `allow_make=False`.
  - `mskob/hexindex_obj.py`: Catches `MSKObject_FormatError` instead of `ValueError` around `int(value, 16)`, and does not normalize hex case to lowercase.
  - `mskob/containercoll_obj.py`: `is_absolute_step=True` does not reject negative `proceed_step` values.
  - `mskdf/diff_solver.py`: `mmap.mmap == bytearray` is always `False` in `identity_diff()` (convert `ours` to `bytearray` first); `parallel_diff()` does not validate `previous_checked % chunk_size == 0`.
- **`shellarc_engine` & `workflows/`**:
  - `transfer/transfer_base.py:18`: Uses `Path(__file__).resolve().parents[4] / ".secret/.env"` (one directory **above** repo root instead of `parents[3]`).
  - `workflows/*.py`: Fixed to use `mskfs_tmp_` and `mskfs_msk`, and to map local address files through `resolve_address_files`. R2 object names stay `msk_adress` / `msk_adress_offset` (shared protocol). `workflows_o/*.py` still references the stale `mskfs_tmp` / `mskfs_space` attributes and the old `adress` names.
  - `tables/build_header.py`: Header-writing loops are nested inside `if current_{col,row}_num < start_pos + len(iterator):`, so headers are skipped whenever the grid already has enough columns/rows.
  - `tables/table_cell.py`: On `item_display` compile error, resets `self.item_display = "VAL"` without updating local `code_str` before `eval()`.
  - `tables/build_table_from_file.py:92`: Invalid `raise("Target property not exist")` (`TypeError`); drops `item_display`/`nodes_display` from `cell_setters` and passes `max_metanode_num` as `str`.
  - `transfer/workflows.py`: `transfer/file_transfer.py` has fallback MIME typo `"appliction/octet-stream"`.
- **`shellarc_client` & `dev/`**:
  - `ui/data_ops/data_ops_ui.py`: `_reload_table` sets row count to `0` without adding rows and writes `container_index` into every cell; `_apply_init` reads `create_field_input` instead of `context_field_name`; `_add_container` / `_on_cell_changed` are print stubs.
  - `ui/table_ops/table_cells.py`: `self.value_edit_input` is overwritten per loop iteration in `_init_items_view`, so `Apply` always reads the last node's input.
  - `ui/table_ops/table_ops_ui.py`: Calls nonexistent `change_row_num` / `change_col_num` on `MSK_TableView`.
  - `ui/graph_ops/property_editors.py`: `WirePropertyEditor` reads uninitialized `wire_widget.wire_expression` (`AttributeError`).
  - `ui/task_ops/task_display_chip.py:225`: `raise f"..."` (raises `str` -> `TypeError`); `UNBINDED_ZONE` is unhandled in `_switch_ui`.
  - `ui/config_ops/config_ops_ui.py`: `_import_workflow()` executes the selected `.py` file in-process via `importlib` just to inspect its functions; workflow actions and `indicators_settings_input` are not persisted in `_write_to_config()`.
  - `ui/editor_ops/expr_editor.py`: Runs unsandboxed `exec()` after naive substring replacement; each `set_*` overwrites the full widget stylesheet.
  - `ui/table_ops/` & `ui/task_ops/`: `HeaderEditDialog`, `BuildAbstEdgeDialog`, and `TagCreatorDialog` rely on fragile `parentWidget()` chain lookups.
  - `dev/debugger.py`: References removed `MSK_VersionedAddress` for `"Ref"`-typed cells.

### Security Notes
- `data_ops_ui.py` (restricted `eval`), `table_cell.py` (`eval` on JSON `item_display`), `expr_editor.py` (`exec` on tag/node expressions), `config_ops_ui.py` (executes imported workflow `.py` on import), and `transfer/workflows.py` execute dynamic Python code—treat workspace configs/workflows as trusted or harden before exposing to untrusted inputs.
- `shellarc_server` exposes `rpyc.core.service.ClassicService` (arbitrary Python execution to any local process able to read the `0o600` `server.json` token).
