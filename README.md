# ShellArc 2027

**ShellArc 2027** is a creative-production pipeline, asset/task management, hypergraph spreadsheet, and DCC launcher platform built in Python 3.13+ with a Cloudflare Workers cloud sync backend.

---

## Key Features

- **Custom Binary Entity & Hypergraph Store (`shellarc_msk`)**: Stores typed properties, interned string values (paged open-addressing hash table), field schemas, and 48-byte memory-mapped container records with deterministic 128-bit IDs, in-memory caching (`xxhash`), hypergraph derivation (`MSKDN_Hypergraph`), and binary diff/merge.
- **Local Headless Engine Daemon (`shellarc_engine`)**: Runs an authenticated RPyC server (`shellarc_server.py`) with a system-tray controller (`pystray`), log capture, workspace/profile management, and Podman VM lifecycle automation.
- **PySide6 Desktop Client (`shellarc_client`)**: Connects transparently to the running engine server over RPyC (`shellarc_link/engine_hook.py`) and provides:
  - **Task**: Scans a local working ("mount") directory, tracks 1-to-1 file-to-container affiliations, detects mtime edits, manages expression-driven custom tags, and triggers workflow actions.
  - **Chat**: Embeds `shellarc-chatops` with synchronized per-channel node graphs and filtered task chips.
  - **Table**: Builds 2D spreadsheets driven by MSK property headers and hypergraph cell derivations, saved to JSON templates.
  - **Graph**: Interactive node/port/wire scene built from container metanodes.
  - **Package**: Launches local plugins (`cli`, `cli_wgui`, `qt_standalone`, `webbased`) with optional Podman container virtualization and isolated `pywebview` windows. A button on the tab downloads and updates the official packages.
  - **Launcher**: Auto-discovers and launches 49 creative/DCC applications (Blender, Maya, Houdini, CLIP STUDIO PAINT, Unreal Engine, Unity, Adobe CC, Nuke, etc.) with version matching and custom launch plans.
  - **Clean (`-c`) & Inspector (`-i`) Modes**: Dedicated tabs for schema/config initialization and raw binary `.msk_*` inspection.
- **Scriptable CLI (`shellarc_cli`)**: Full command-line interface (`python -m shellarc_cli`) with `--json` output for fields, types, properties, containers, and managed files.
- **Cloud Sync & Distributed Locking (`cloudflare/` & `transfer/`)**: Uses a Cloudflare Worker backed by R2 presigned URLs and a SQLite Durable Object (`LockDO`) for coordinated multi-user binary synchronization and stage file transfers.

---

## Requirements

- **Python**: `>= 3.13`
- **Package Manager**: [`uv`](https://docs.astral.sh/uv/)
- **Optional**:
  - **Podman** — required to run virtualized (`cli` / `cli_wgui`) packages in containers.
  - **Node.js & Wrangler** — required only if deploying or running the `cloudflare/` Worker.

---

## Quick Start

### 1. Install Dependencies

```bash
uv sync
```

Optionally enable `.envrc` (adds `bin/` to `PATH`):

```bash
direnv allow
```

### 2. Start the Engine Server

The desktop client and CLI both require `shellarc_server` to be running locally:

```bash
./bin/sser
# or
uv run src/shellarc_engine/shellarc_server.py
```

A system tray indicator appears (green when running, red if stopped) and publishes local connection details to `server.json`.

### 3. Launch the Desktop Client

```bash
./bin/sarc
# or
uv run src/shellarc_client/main.py
```

On first launch (when `MSK_ROOT` is not yet configured), a setup wizard guides you through selecting a workspace root directory, setting the local mount folder, and initializing either the default profile or a remote HTTPS `.zip` profile.

Common launch flags:

| Flag | Description |
|---|---|
| `-c`, `--clean` | Launch in Clean mode (`Data` and `Config` tabs only) |
| `-i`, `--inspect` | Launch in Inspector mode (binary `.msk_*` viewer only) |
| `-d`, `--root` | Force the `MSK_ROOT` setup wizard |
| `--lang <code>` | Override UI language (e.g., `en`, `ja`) |

> **Note:** Running Python without `-O` enables a debug-mode backup hook in `shellarc_client/main.py` that copies `<MSK_ROOT>/msk` to `<MSK_ROOT>/msk_1` and prompts on stdin at exit whether to restore it. Pass `-O` (`uv run python -O src/shellarc_client/main.py`) to skip the backup prompt.

### 4. Use the CLI

With `shellarc_server` running:

```bash
uv run python -m shellarc_cli status
uv run python -m shellarc_cli field list --json
uv run python -m shellarc_cli container list Main
uv run python -m shellarc_cli files scan
```

---

## Workspace Layout (`MSK_ROOT`)

ShellArc stores all workspace data under the directory pointed to by the `MSK_ROOT` environment variable (defaulting to OS application-data paths):

```text
<MSK_ROOT>/
├── msk/          # Binary .msk_* database files (types, properties, addresses, fields, containers)
├── client/       # client_config.json, profile_config.json, table_<name>.json, workflows/
├── dcc/          # dcc_config.json (tool specs & executable overrides)
├── packages/     # Plugin packages (each subfolder contains sa_package.ini)
├── std_packages/ # Official packages, fetched from the Package tab
├── backup/       # Automatic pre-merge binary backups
├── mount/        # Default local working directory tracked by TaskOps
├── tmp/          # Runtime server.json & temporary profile downloads
└── logs/         # Server normal_output.log & error_output.log
```

---

## Repository Layout

```text
src/
├── shellarc_msk/      # Core binary storage, object model, hypergraph, cache, diff/merge
├── shellarc_engine/   # RPyC daemon, mskio, config/DCC, mount manager, tables, cloud transfer
├── shellarc_client/   # PySide6 GUI, styling, i18n, embedded web host
├── shellarc_link/     # RPyC bridge to the engine server (engine_hook, no Qt)
├── shellarc_cli/      # Command-line interface
└── shellarc_devkit/   # Developer utilities placeholder
cloudflare/            # Cloudflare Worker (R2 presigned transfer + LockDO)
resources/init_config/ # Default workspace template & bundled packages (ai_ops, paint)
dev/debugger.py        # Standalone Tkinter in-process MSK field editor
bin/                   # Launcher scripts (sser, sarc)
```

---

## Documentation

- **[Architecture Guide](docs/architecture.md)** — Process model, RPyC bridge, MSK binary formats, hypergraph & table engine, cloud sync protocol, and UI architecture.
- **[Technical Reference](docs/reference.md)** — CLI commands, configuration file schemas, package manifest specification, Python APIs, and Cloudflare Worker endpoints.
- **[Contribution Guide](docs/contribution.md)** — Development workflow, coding & naming conventions, i18n, package/workflow authoring, and known caveats.
- **[AGENT.md](AGENT.md)** — Condensed engineering guide for AI coding agents.

---

## License

Licensed under the [Apache License 2.0](LICENSE).
