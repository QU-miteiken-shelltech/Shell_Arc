[日本語版はこちら: docs_jpn/architecture.md](../docs_jpn/architecture.md)

# Architecture

This document describes how ShellArc 2027 is put together. For commands, settings, file formats and function signatures, see [reference.md](reference.md). For the formal definition of MSK, see the [specification](../spec/shellarc_msk_spec.pdf).

## Overview

```
┌──────────── client process ────────────┐        ┌──────────── engine server process ───────────┐
│ shellarc_client                        │        │ shellarc_engine                              │
│   ui/          PySide6 widgets         │  RPyC  │   mskio/ tables/ mount/ transfer/ config/    │
│   style/       theme                   │ TCP on │          │                                   │
│   engine_hook  import redirection    ──┼loopback┼─▶        ▼                                   │
│                                        │        │ shellarc_msk                                 │
└───────────────┬────────────────────────┘        │   mskob/ mskdn/ mskdf/ mskcc/ mskut/         │
                │ starts, per package             └──────────┬──────────────────────┬────────────┘
                ▼                                            ▼                      ▼ HTTPS
┌──── web window process ────┐                      <MSK_ROOT>/ (local files)   Cloudflare Worker
│ pywebview (OS web engine)  │                                                   ├─ R2 (files)
│ HTTP server on 127.0.0.1   │                                                   └─ LockDO (locks)
└────────────────────────────┘
```

## Layers

Dependencies point downwards only.

| Layer | Package | Responsibility | May use Qt |
| --- | --- | --- | --- |
| Client | `shellarc_client` | Windows, dialogs, drawing, user input | Yes |
| Client | `shellarc_cli` | The same operations from a terminal | No |
| Engine | `shellarc_engine` | Application operations: what the user can *do* | No |
| Core | `shellarc_msk` | The data model and its storage | No |

The engine and the core must not import PySide6, because they run in the server process. Logic that does not need a widget belongs in the engine.

## The client (`shellarc_client`)

`main.py` starts in this order:

1. install the engine import hook (the server must be running);
2. make the `QApplication`, apply the theme and install the translation;
3. make sure there is a data folder, asking with the "Initial Settings" dialog if not (the following pages deal with files already in the folder, and can fill an empty one from a client profile, a zip with `client/`, `packages/` and so on);
4. in debug mode, back up `msk/`;
5. build the main window, one widget per tab from `ui/<name>_ops/`.

### Look

The theme is kept out of the widgets. `style/theme.py` holds the colors (dark by default; a light set is there too) and applies the Fusion style, a palette and `style/modern.qss`, in which the colors are substituted. Widgets only say what they are, with an object name or a property such as `role` or `variant`, and the style sheet decides how that looks. A `setStyleSheet()` on a widget overrides the theme, so it is best avoided.

### Languages

The texts in the code are English, wrapped in `tr()`. `i18n/` holds one `shellarc_<language>.ts` (edited) and `.qm` (loaded) per translation. `install_translators()` runs before any widget is made, and follows the OS language or `--lang`; without a translation the English texts are shown.

## The command line client (`shellarc_cli`)

`shellarc_cli` is a second client of the same server. It uses `shellarc_client.engine_hook` but no Qt, turns the proxies it gets into plain values, and prints text or JSON. Because the server does the writing, it can be used while the desktop client is open.

## The data model (`shellarc_msk`)

### Stored objects

| Object | Meaning | Index |
| --- | --- | --- |
| **Type** | A named kind of value. It may restrict values to a list of *literals*. | MD5 of the type name |
| **Property** | A named, typed attribute | MD5 of `"<type>::<name>"` |
| **Address** | A typed value | MD5 of `"<type>::<value>"` |
| **Field** | A named list of (property, type) definitions | identified by name |
| **Container** | One record of a field: a set of entities | random 128-bit id |
| **Entity** | One row: *(container, property, address)* | none |

Because an address is derived from its content, equal values share one address, and comparing two values means comparing two 16-byte indices. An entity is 48 bytes, so most queries are byte comparisons over a flat file.

A container is not stored as an object: it is all the rows that carry the same container id. A property that has no row reads as null (the all-zero index).

A write is validated against the field: the property must be defined in the field (unless written as an *override*), the address type must match the property type, and if the type has literals, the value must be one of them.

### Derived structures (`mskdn`)

These exist only in memory.

- **VNode**: one entity seen as a graph node.
- **Metanode**: an ordered list of VNodes, one of which is the *primary* node.
- **Abstract edge**: "these upstream metanodes determine this derived metanode". The hypergraph resolves it by finding the containers that match the primary node of *every* upstream metanode, then reading the target property from them.
- **Directional edge**: an upstream metanode and a downstream metanode.

For example, with upstream nodes `cut = 12` and `process = layout`, and the target property `assignee`, the derived metanode holds the assignees of every matching container.

### Caching

Type, property and address tables are loaded into memory on first use (`mskut/on_ram_data.py`). Container files are memory-mapped. Lookups are cached by `mskcc`, keyed by a hash of the source bytes, so a cache entry is dropped when the table changes.

The caches assume that **one process** writes to a store. Changes made by another process are not reliably seen.

## The client / engine server split

The client is written as if it imported the engine directly:

```python
from shellarc_engine.mskio import read_msk
```

`shellarc_client.engine_hook` makes this call run in the server instead:

1. `main.py` calls `install_shellarc_engine()` before any other project import.
2. The hook reads the server's address and token from `server.json` and opens an [RPyC](https://rpyc.readthedocs.io/) connection.
3. It adds an import finder. Any import of `shellarc_engine.*` or `shellarc_msk.*` yields a local placeholder module that forwards attribute access to the real module in the server.

The objects that come back are RPyC proxies. Method calls on them are round trips to the server, so a loop over many MSK objects is slower than it looks.

### Finding the server

The server listens on `127.0.0.1` on a free port and writes `{host, port, token}` to `server.json`:

- under `<MSK_ROOT>/tmp/`, if the server was started with `MSK_ROOT` set to an existing folder;
- otherwise under the OS temporary folder. When a root is set later, the file is copied under it.

The client tries `<MSK_ROOT>/tmp/server.json` first, then the temporary one. The file is removed when the server stops.

### Security

The server uses RPyC's `ClassicService`: a connected client can run **any Python code** with the server's rights. Access is limited by:

- listening on the loopback interface only;
- a random token, new at every start, that a client must send before anything else;
- creating `server.json` with mode `0600`; on POSIX systems the client also ignores a file owned by another user.

Do not expose the port to a network.

### One data folder per server

The data folder is state of the **server** process. The client's setup dialog sets it there. The location of `client_config.json` is fixed the first time the server loads it, and the caches keep what they have read. After switching to another folder, restart the server.

## The engine (`shellarc_engine`)

| Module | Role |
| --- | --- |
| `config/` | Resolve, apply and persist the data folder; read and write `client_config.json`; find and start DCC tools |
| `mskio/` | Thin, UI-independent operations: create types / properties / fields / entities, query, update, merge |
| `tables/` | Build tables from MSK data and save how they were built |
| `mount/` | Watch the working-file folder and link files to containers |
| `transfer/` | Upload, download, remote locking, and user-defined workflow scripts |
| `shellarc_server.py` | The server process and its tray icon; starts and stops the Podman machine on macOS and Windows |

## Data flows

### Tables

A table is not stored as cells. What is saved is the **recipe**: which field, how the headers iterate, and which cells were derived from which.

```
TableGrid (2D list of TableCell)         ◀── BuildHeader  fills a header row / column
        ▲                                ◀── SetCells     resolves a cell through an abstract edge,
        │                                                 or copies that rule over a range
        │   user actions are recorded by table_capture
        ▼
<MSK_ROOT>/client/table_<name>.json      ──▶ TableBuilder.build_table_from_file() ──▶ TableGrid
```

The engine works on `TableGrid`, a plain 2D list. The client's `MSK_TableView` only draws it. This keeps table logic testable without a window.

In the Table tab:

- double-click a header to choose the property it iterates over;
- drag arrows between cells, then press **Enter** (Esc cancels). With several source cells, you choose the property to derive. With one source cell, its rule is expanded over the range;
- double-click a cell to change how it is displayed.

The recorded steps live in the server until they are saved or cleared. The client lists them below the table, so that unwanted steps are noticed before they are saved.

### Working files

```
mounted_dir ──Scan──▶ detected ──register──▶ tracking  (file ⇄ container)
                         │                      │
                         └──────▶ untracked ◀───┘
```

A file is in exactly one of the three lists. A container has one file: linking another one puts the previous file back into *detected*. A config that lists a file twice is read with the precedence tracking, untracked, detected.

A tracked file is linked to one container of the field `file_linkage.record_field`. A later scan reports tracked files that were edited or have disappeared. From a tracked file, **Call** runs a workflow script with that container and file path.

### Packages

A package is a small tool in its own folder under `<MSK_ROOT>/packages/`. The Package tab reads each `sa_package.ini` when the client starts and shows a card (`ui/package_ops/package_chip.py`). What **Run** does depends on the type:

```
cli            ──▶ new terminal ──▶ Podman container      (or the system, if virtualize = false)
cli_wgui       ──▶ form in the client ──▶ same as cli
qt_standalone  ──▶ QMainWindow from the package           (inside the client process)
webbased       ──▶ ui/web_ops/web_window.py               (separate process)
```

The web window has its own process because both pywebview and Qt need the main thread for their event loops. That process serves the package folder over HTTP on `127.0.0.1`, below a random path, and loads the page from there: relative files work, and no `file://` access is needed. The client watches the process, reports a failure, and ends it when the application quits.

Commands run in a container with only the folder named by `mount`, but this is for a reproducible environment, not a security boundary: the package chooses `mount` and can turn the container off (the user is then asked first). A Qt package can do anything the user can, and runs in a process that holds the engine connection.

### Launcher

```
dcc/dcc_config.json ──resolve_tools()──▶ DccInfo per tool ──▶ card ──Launch──▶ launch_tool()
  + dcc_def.py (built-in places)            │
                                            └─ not found ──▶ list ──▶ set_override_path()
```

`config/dcc_spec.py` expands the search patterns, reads the version of each installation, chooses one and prepares its command, environment and working folder. Paths in the config can be relative to the `dcc` folder, so the folder can be moved with its scripts. All this runs in the server process, so the tools are children of the server and get its environment.

### Chat

The Chat tab embeds `ChatOpsWidget` from the separate [ShellArc ChatOps](https://github.com/QU-miteiken-shelltech/ShellArc_ChatOps) library, which handles everything about Matrix. The two sides share one string, the `channel_pivot` of the open channel:

```
ChatOpsWidget ──channel_pivot_changed──▶ ChatOpsUi ──▶ graph panel   (GraphOpsUi, fixed to that cut)
                                                  └──▶ file cards    (tracking files of that cut)
```

The pivot is compared with the value of the property `chat_ops.pivot_property`, in the field `file_linkage.record_field`. Chat traffic goes from the client process straight to matrix.org, not through the engine server.

### Synchronisation

The pieces for sharing a store between machines exist as engine functions, but are not wired into the UI:

- `transfer.file_transfer` moves files to and from R2 through presigned URLs, so storage credentials stay in the Worker.
- `transfer.durable_lock.LockRemote` serialises submissions with a lock held in a Durable Object. The lock expires on its own after 65 seconds.
- `mskio.merge_msk` merges a downloaded container file with the local one. It copies the local files to `<MSK_ROOT>/backup/` first, compares the already-synchronised prefix, handles the rows appended since then, and records the progress in `client_config.json` (`msk_merge`). `merge_container_coll` and `pull_container_coll` differ in which side wins a conflict: the local rows for *merge*, the downloaded rows for *pull*.
