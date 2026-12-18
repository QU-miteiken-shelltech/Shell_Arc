# Architecture

This document describes the system architecture of **ShellArc 2027**: its process model, inter-process communication, workspace layout, custom binary data store (`shellarc_msk`), backend engine (`shellarc_engine`), cloud synchronization protocol (`cloudflare/`), and PySide6 desktop client (`shellarc_client`).

---

## 1. High-Level System Overview

ShellArc 2027 separates stateful storage and pipeline logic into a long-lived local server process (`shellarc_server.py`), while thin frontends (`shellarc_client` and `shellarc_cli`) transparently proxy Python module imports over an authenticated RPyC loopback connection.

```mermaid
flowchart LR
    subgraph Frontends
        GUI["shellarc_client (PySide6 GUI)"]
        CLI["shellarc_cli (CLI)"]
        WEB["web_window (pywebview subprocess)"]
    end

    subgraph IPC["Local Loopback RPC"]
        HOOK["shellarc_link/engine_hook.py (sys.meta_path + RPyC Classic)"]
        DISC["server.json (0o600, host/port/token)"]
    end

    subgraph Daemon["shellarc_server.py (pystray + RPyC ThreadedServer)"]
        ENG["shellarc_engine (mskio, config, mount, tables, transfer)"]
        MSK["shellarc_msk (mskob, mskdn, mskcc, mskdf, mskut)"]
    end

    subgraph LocalFS["MSK_ROOT (Local Filesystem)"]
        BIN[".msk_* Binary Store (mmap)"]
        CFG["client_config.json / profile_config.json / table_*.json / dcc_config.json"]
        MNT["mount/ Working Directory"]
        PKG["packages/ (CLI / Podman / Qt / Web)"]
    end

    subgraph Cloud["Cloudflare Backend"]
        WRK["Worker (shellarc2027-communicate)"]
        R2["R2 Bucket (Presigned PUT/GET)"]
        DO["LockDO (SQLite Durable Object)"]
    end

    GUI --> HOOK
    CLI --> HOOK
    GUI -.->|"subprocess.Popen"| WEB
    HOOK -.->|"discover & auth"| DISC
    HOOK <-->|"TCP 127.0.0.1:0"| ENG
    ENG --> MSK
    MSK <--> BIN
    ENG <--> CFG
    ENG <--> MNT
    GUI --> PKG
    ENG <-->|"HTTPS + Bearer"| WRK
    WRK --> R2
    WRK --> DO
```

---

## 2. Process & Communication Model

### Local Engine Server (`src/shellarc_engine/shellarc_server.py`)
- **Transport & Service**: Runs `rpyc.utils.server.ThreadedServer` hosting `rpyc.core.service.ClassicService` bound to `127.0.0.1` on an ephemeral OS-assigned port (`port=0`). Each client connection is served on its own thread.
- **Socket Authentication**: Before RPyC framing begins, `_token_authenticator` reads exactly 64 ASCII bytes (a per-run 256-bit `secrets.token_hex(32)` token) with a 5-second timeout and verifies it in constant time (`hmac.compare_digest`).
- **Service Discovery (`_InfoPublisher`)**: Atomically writes `{"host", "port", "token"}` with mode `0o600` inside a `0o700` directory to:
  1. `<MSK_ROOT>/tmp/server.json` (primary, whenever `MSK_ROOT` points to an existing directory), and
  2. `<tempdir>/shellarc-<user>/server.json` (fallback before a root is configured).
  - `_InfoPublisher` monkey-patches `MSKUT_PathSolver.set_root` so runtime root switches immediately re-publish `server.json` under the new root and redirect stdout/stderr logs there.
  - On shutdown, `server.json` is deleted only if its stored token still matches the stopping instance.
- **Log Redirection (`capture_stdouts`)**: Duplicates (`os.dup2`) file descriptors onto `<MSK_ROOT>/logs/normal_output.log` and `<MSK_ROOT>/logs/error_output.log` (line-buffered, truncated per start), capturing output from both the server and spawned child processes.
- **Tray & Podman Lifecycle (`ShellarcEngineBoot`)**:
  - Runs `pystray.Icon` on the main thread (`resources/icon_tray_green.png` when alive, `icon_tray_red.png` when dead, or a plain circle of that color if the file is missing; menu actions for `Restart` and `Quit`), monitored every 2 seconds by a watchdog thread. On macOS, UI callbacks dispatch via `PyObjCTools.AppHelper.callAfter` and `SIGINT` is handled via `MachSignals`.
  - On non-Linux hosts where `podman` is on `PATH`, spawns a background thread to run `podman machine start` (180s timeout) and cleanly runs `podman machine stop` during shutdown (joining the start thread first to prevent races).

### Transparent Import Proxy (`src/shellarc_link/engine_hook.py`)
- Calling `install_shellarc_engine()` locates `server.json` (checking POSIX `st_uid == os.getuid()`), sends the 64-byte token, connects via `rpyc.classic.connect_stream`, and inserts `_RemotePackagesFinder` at `sys.meta_path[0]`.
- Any import rooted in `shellarc_engine` or `shellarc_msk` resolves to a synthetic module whose `__getattr__` forwards attribute lookups to `connection.modules[fullname]`.
- **Single synchronous connection**: Clients share one RPyC connection with no connection pooling; remote calls from Qt slots run synchronously on the Qt main thread. Long-running server tasks (such as `ProfileInstaller`) therefore run on server-side daemon threads and expose polling state (`done`, `percent`, `error`).
- **Shared-filesystem assumption**: Some UI modules (e.g., `init_pages.py`, `config_ops_ui.py`, `launcher_ops_ui.py`, `task_ops_ui.py`, `inspect_ops_ui.py`) perform local filesystem I/O using paths retrieved from the remote `MSKUT_PathSolver`, assuming client and server share the same host filesystem.

---

## 3. Workspace Root & Profile Lifecycle

`MSKUT_PathSolver` (`src/shellarc_msk/mskut/path_solver.py`) resolves the active workspace from `MSKUT_PathSolver.root` (if set in-process) or the `MSK_ROOT` environment variable.

### Data vs. Runtime Directory Convention
`root_profile.py` dynamically classifies directories by inspecting `mskfs_*` properties on `MSKUT_PathSolver`:
- **Data directories (no trailing `_`)**: `mskfs_msk` (`msk/`), `mskfs_client` (`client/`), `mskfs_backup` (`backup/`), `mskfs_packages` (`packages/`), `mskfs_stdpackages` (`std_packages/`), `mskfs_dcc` (`dcc/`). These are backed up or deleted during workspace reset operations.
- **Runtime directories (trailing `_`)**: `mskfs_tmp_` (`tmp/`), `mskfs_logs_` (`logs/`). These are preserved across workspace resets along with `.DS_Store` and timestamped `backup_YYYYMMDDHHMMSS/` directories.

### Root Initialization & Remote Profile Installation (`config/root_profile.py`, `ui/init_ops/`)
1. On client startup, `ensure_msk_root()` skips the wizard if a usable root is already configured (unless `-d`/`--root` is passed).
2. Otherwise a 4-stage wizard (`RootPage` -> `MountSettingPage` -> optional `ExistingFilesPage` -> `ProfilePage`) configures `MSK_ROOT` (optionally persisting it to `~/.zshenv`, `~/.bash_profile`, `~/.profile`, or Windows `setx`), validates the mount directory (rejecting `Path.home()`, `MSK_ROOT`, or their ancestors), and handles existing files (`Keep`, `Backup`, or `Clear`).
3. Workspace population either copies the bundled `resources/init_config/` tree (`use_default_init_profile`) or downloads an HTTPS `.zip` archive via `ProfileInstaller`:
   - Enforces HTTPS on both initial and post-redirect URLs.
   - Streams in 256 KiB chunks into `<MSK_ROOT>/tmp/profile_*/profile.zip`.
   - Validates every archive member against Zip-Slip (`..`, absolute paths, drive letters), rejects symlinks, verifies uncompressed size against free disk space, confirms at least one valid data directory exists, and refuses to overwrite existing top-level items.

---

## 4. `shellarc_msk` Data Model & Binary Storage

`shellarc_msk` implements a custom, schema-guided key-value/entity database optimized for fixed-width memory-mapped scans and hypergraph queries.

### Conceptual Model (`mskob/`)

```mermaid
classDiagram
    class MSK_HexIndex {
        +128-bit hex ("0x" + 32 hex)
        +to_bytes() bytes
        +from_bytes(raw) MSK_HexIndex
    }
    class MSK_Type {
        +type_index: MSK_HexIndex
        +type_name: str
        +type_literals: list[MSK_HexIndex] | None
    }
    class MSK_Property {
        +prop_index: MSK_HexIndex
        +prop_type: MSK_Type
        +prop_name: str
    }
    class MSK_Address {
        +address_index: MSK_HexIndex
        +type: MSK_Type
        +value: str
    }
    class MSK_Field {
        +field_name: str
        +field_ls: list[(MSK_Property, MSK_Type)]
    }
    class MSK_Entity {
        +container_index: MSK_HexIndex
        +prop: MSK_Property
        +address: MSK_Address
    }
    class MSK_ContainerCollection {
        +field_name: str
        +container_bin: mmap
    }
    class MSK_Container
    class MSKDN_Hypergraph

    MSK_Property --> MSK_Type
    MSK_Address --> MSK_Type
    MSK_Field --> MSK_Property
    MSK_Entity --> MSK_Property
    MSK_Entity --> MSK_Address
    MSK_ContainerCollection <|-- MSK_Container
    MSK_ContainerCollection <|-- MSKDN_Hypergraph
    MSK_Container "1" *-- "*" MSK_Entity
```

- **Deterministic IDs**:
  - `MSK_Type`: `MD5(type_name)`
  - `MSK_Property`: `MD5(f"{type_name}::{prop_name}")`
  - `MSK_Address`: `MD5(f"{type_name}::{address_value}")`
  - `MSK_Container`: Random `UUIDv4` (generated via `MSK_HexIndex(do_make=True)`)
  - Null sentinel: `"0x" + "0" * 32`
- **Address Interning**: Every string value is interned per type in `.msk_address`. Constructing `MSK_Address(address_type=..., address_value=...)` automatically persists the value if absent (there is no `allow_make` guard).
- **Containers & Fields**: A *Field* defines an expected set of `(MSK_Property, MSK_Type)` pairs. A *Container* is a logical record identified by a `container_index` and represented on disk as a set of 48-byte `MSK_Entity` rows inside `.msk_container_<field_name>`. Writing with `do_override=True` allows attaching extra properties outside `field_ls` (though the field itself must exist).

### On-Disk Binary Formats (`<MSK_ROOT>/msk/`)
All integer offsets and lengths are little-endian unsigned 64-bit (`<Q`, 8 bytes); all indices are 16 raw bytes; strings are UTF-8.

1. **Types (`.msk_type`, `.msk_type_offset`)**: Append-only variable-length records (`type_index[16] | name_len[8] | name | literal_indices[16 * k]`) indexed by an 8-byte offset table.
2. **Properties (`.msk_property`, `.msk_property_offset`)**: Append-only records (`prop_index[16] | type_index[16] | prop_name`) indexed by an 8-byte offset table.
3. **Fields (`.msk_field`, `.msk_field_offset`)**: Records (`name_len[8] | field_name | (prop_index[16] | type_index[16]) * n`). Adding a property splices 32 bytes at the end of the field's slice, shifts subsequent offsets by `+32`, and rewrites both files.
4. **Addresses (`.msk_address`, `.msk_address_offset`)**:
   - `.msk_address` is append-only: `address_index[16] | type_index[16] | value_len[8] | value`.
   - `.msk_address_offset` is a **paged open-addressing hash table**:
     - Each page has `120,000` `<Q` slots (`960,000` bytes).
     - Slot `0` stores the page's `filled_count`.
     - Slots `1..119,999` store `record_offset + 1` (`0` means empty).
     - Primary slot is `int(address_index, 0) % 119999`, probing across all pages before advancing linearly.
     - A new zeroed page is appended whenever `min(filled_counts) >= 80,000`.
5. **Containers (`.msk_container_<field_name>`)**: Headerless flat array of **48-byte** rows (`container_index[16] | prop_index[16] | address_index[16]`), memory-mapped via `MSKUT_OnRamMmap`. Existing `(container, prop)` updates overwrite in-place and flush the `mmap`; new rows append to disk and re-register a fresh `mmap`.

### RAM Tables, Caching & Hypergraph
- **Process-Global RAM State (`mskut/on_ram_data.py`)**:
  - `MSKUT_OnRamData` caches binary tables and `container_index_table` (mapping `container_index -> list[row_idx]`) across the server process.
  - `MSKUT_OnRamTmpData` (`on_memory_only=True`) provides an isolated in-memory address store used when inspecting remote ("theirs") binaries during sync/pull without touching local address files.
  - `MSKUT_OnRamMmap` holds per-field `mmap` objects (`b""` for empty files) and closes them on process exit (`atexit`).
- **Object Cache (`mskcc/`)**: `MSKCC_CACHE` caches decoded lookups keyed by `(callable, *_index)` and invalidated whenever `xxhash.xxh3_64_hexdigest(source_bin)` changes.
- **Hypergraph (`mskdn/`)**:
  - `MSKDN_VNode` wraps an `MSK_Entity`.
  - `MSKDN_Metanode` is a typed list of `MSKDN_VNode`s with a designated primary index `prim_node` (default `0`).
  - `MSKDN_Hypergraph(MSK_ContainerCollection).get_abstract_edge(upstream_metanodes, target_prop, max_count)` AND-filters containers matching each upstream metanode's primary `(prop, address)`, extracts `target_prop` from each matched container, and returns an `MSKDN_AbstEdge(upstream, derivative, deriving_property)`.

### Binary Diffing & Atomic Container Pull (`mskdf/`)
- `MSKDF_DiffSolver` performs:
  1. `identity_diff()` — full byte equality check.
  2. `parallel_diff()` — divide-and-conquer binary search on `memoryview` slices over `[0 : previous_checked]` to isolate differing 48-byte chunks in logarithmic splits for sparse diffs.
  3. `excessive_diff()` — extracts newly appended 48-byte chunks beyond `previous_checked` and passes dual-append tails to a `conflict_solver`.
- `pull_container_coll` backs up `.msk_container_<field>`, `.msk_address`, and `.msk_address_offset` to `backup/`, writes incoming container bytes to `.msk_container_<field>.merging`, atomically swaps via `os.replace()` (preventing `SIGBUS` on active `mmap`s), clears `container_index_table`, re-mmaps, resolves conflicting 32-byte `(container_index + prop_index)` prefixes **theirs-wins**, appends surviving local-only tail rows, and leaves `MSKUT_OnRamTmpData` populated with `theirs + local-only` addresses for upload.

---

## 5. `shellarc_engine` Subsystems

| Subsystem | Role & Architecture |
|---|---|
| **`mskio/`** | High-level CRUD (`create_msk`, `read_msk`, `write_msk`) and checkpointed sync (`merge_msk`). Checkpoints are stored in `client_config.json["msk_merge"][field_name]` (`last_merged_at`, `checked_length`). |
| **`config/`** | `msk_root.py` (OS root persistence), `read_config.py` (`ReadClientConfig` over `client_config.json`), `root_profile.py` (workspace init/reset/backup & `ProfileInstaller`), `dcc_def.py` (49 built-in tool patterns), `dcc_spec.py` (executable discovery, Epic/Unity launcher parsing, version resolution, launch plans, and `dcc_config.json` override persistence). |
| **`mount/`** | `mount_file_manager.py` scans the configured local `mounted_dir` (non-recursive, top-level non-hidden files) and tracks file states in `client_config.json["managed_files"]` with precedence `tracking > untracked > detected`. Enforces a 1-to-1 container-to-file affiliation invariant and detects edits via `mtime > last_scanned`. |
| **`tables/`** | Qt-free spreadsheet model (`TableGrid`, `TableCell`, `BuildHeader`, `SetCells`, `table_capture`, `TableBuilder`). Header rows/columns enumerate distinct values of a property; body cells solve `MSKDN_Hypergraph` abstract edges from upstream header cells and expand solution templates across rectangular grids. Captured definitions serialize to `<MSK_ROOT>/client/table_<name>.json`. |
| **`transfer/`** | `TransferBase` (HTTPS client authenticated by Cloudflare Access), `access_auth` (login through `cloudflared`), `DurableLock` / `LockRemote` (Cloudflare Durable Object lock `"MSK_submission"`, 65s TTL), `file_transfer` (presigned R2 PUT/GET), `transfer_utils` (connectivity probe), and `workflows.py` (dynamic `importlib` execution of `<MSK_ROOT>/client/workflows/*.py`). |

---

## 6. Cloud Sync & Distributed Lock Architecture (`cloudflare/` & `workflows/`)

The Cloudflare Worker (`cloudflare/src/index.ts`) binds an R2 bucket (`BUCKET`) and a SQLite Durable Object namespace (`LOCK` -> `LockDO`):
- **Presigned R2 Transfers**: Uses `aws4fetch` (`service: "s3"`, `region: "auto"`) to generate 300-second SigV4 `PUT` and `GET` URLs. Clients upload/download large binaries directly against R2 without streaming payloads through the Worker. `/upload/complete` verifies object presence via `BUCKET.head(key)`.
- **Distributed Locking (`LockDO`)**: Each lock name maps deterministically to one Durable Object instance (`idFromName(name)`). `acquire` stores `{token, owner, acquiredAt, expiresAt, metadata}` and schedules a Durable Object `alarm(expiresAt)` so crashed clients never hold locks past TTL (clamped to `1..3600` seconds). `release` requires a matching token.

### Synchronized Write Transaction (`workflows/{up,dl,appr}_workflow.py`)

```mermaid
sequenceDiagram
    participant W as Workflow (Engine)
    participant DO as Cloudflare LockDO
    participant R2 as Cloudflare R2
    participant L as Local MSK Store

    opt Stage asset upload (up_workflow)
        W->>R2: Presigned PUT production/stage/<encoded_name> (outside lock)
    end
    W->>DO: POST /lock/acquire ("MSK_submission", ttl=65s)
    DO-->>W: token
    W->>R2: Download .msk_container_<field>, .msk_address, .msk_address_offset
    W->>L: merge_msk.pull_container_coll() (populates MSKUT_OnRamTmpData)
    W->>L: Apply writes on fresh MSK_Container & copy new addresses to MSKUT_OnRamTmpData
    W->>DO: Verify token_match & remainingMs > 20,000ms
    W->>R2: Upload MSKUT_OnRamTmpData .msk_address & .msk_address_offset
    W->>R2: Upload local .msk_container_<field> (after addresses!)
    W->>L: MSKUT_OnRamTmpData.clear_all()
    W->>DO: POST /lock/release (token)
```

Key design invariants of this transaction:
1. **Large project files upload before locking** so the 65-second lock only covers fast metadata sync.
2. **Never upload local `.msk_address` directly**: Local address files lack addresses created by other users in unrelated fields. Instead, uploads send `MSKUT_OnRamTmpData` (remote addresses merged with newly written local addresses).
3. **Upload addresses before containers**: Prevents another user from pulling a container referencing an address index not yet present in R2.
4. **Rollback on failure**: If an exception interrupts writes or uploads, pre-write snapshots restore local files and RAM/mmap caches are reloaded.

---

## 7. Desktop Client Architecture (`shellarc_client`)

- **Startup (`main.py`)**: Immediately installs `engine_hook`, parses CLI flags, initializes `QApplication` + dark `Fusion` theme (`style/theme.py` + templated `modern.qss`) + Qt translators (`i18n/`), runs `ensure_msk_root()`, optionally activates the debug-mode `msk_1` backup hook, displays `resources/splash.png`, and constructs `MainWindow`.
- **Workspace Modes (`ui/main_ui.py`)**:
  - Default (7 tabs): `Call` (placeholder), `Task` (lazy-refreshed on tab change), `Chat` (`shellarc_chatops.ChatOpsWidget` flanked by a pivot-synchronized `ChatGraphPanel` and bottom `ChatTaskChips`), `Table` (interactive arrow-linking grid), `Graph` (`QGraphicsScene` metanode editor), `Package` (plugin cards), `Launcher` (DCC discovery & launch cards).
  - Clean (`-c`): `Data` (schema & bulk container initialization) and `Config` (drag-and-drop linkage, chat pivot, and workflow configuration).
  - Inspect (`-i`): Pure-Python binary decoder for `.msk_*` files plus an optional `"Interpret as MSK objects"` mode for containers.
- **Embedded Web Host (`ui/web_ops/`)**: Because both Qt and `pywebview` require the OS main thread, `webbased` packages spawn `python -m shellarc_client.ui.web_ops.web_window` as a separate process. Inside that process, `LocalFolderServer` runs a `ThreadingHTTPServer` on `127.0.0.1:0` gated behind a random 16-byte URL path token (`/<token>/...`) so WebViews get a valid HTTP origin for relative assets and `fetch()`.
- **Package Execution (`ui/package_ops/package_chip.py`)**: Reads `sa_package.ini` manifests and executes tools via host terminal, Podman container (`podman run -it --rm`), dynamically generated parameter dialog (`cli_wgui`), in-process `QMainWindow` (`qt_standalone`), or `web_window` subprocess (`webbased`).
- **Official Packages (`ui/package_ops/package_ops_ui.py`)**: The Package tab lists `<MSK_ROOT>/std_packages/` and then `<MSK_ROOT>/packages/`. Its button manages `std_packages/` as a Git repository with `pygit2`: it clones [the official repository](https://github.com/QU-miteiken-shelltech/ShellArc_Official_Packages.git) while `std_packages/.git` is missing, and otherwise fetches `origin` and hard-resets to its default branch (local changes to tracked files are discarded).
  - libgit2 has no timeout by default, so the method sets `pygit2.settings.server_connect_timeout` (10 s) and `server_timeout` (30 s per wait for data, not for the whole transfer). These settings are global to the process. A `pygit2.GitError` is shown in a warning dialog.
  - The clone and fetch run on the Qt main thread, so the window does not respond until they finish or time out.
