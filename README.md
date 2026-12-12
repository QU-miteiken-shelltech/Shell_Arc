# ShellArc 2027

ShellArc 2027 is a desktop production-management tool for content production (cuts, assets, assignees, states). It is built on **MSK (Multimedia System Kernel)**, a content-addressed graph store. In MSK every piece of information is a node. Views such as progress tables, dependency graphs and workload views are not stored: they are derived from the stored data when needed.

The project has these parts:

- **`shellarc_msk`**: the MSK store itself (objects, binary storage, caching, diff and merge, graph nodes).
- **`shellarc_engine`**: application services on top of MSK (create/read/write/merge, tables, mounted-file tracking, remote transfer, workflows). It runs as a local server process.
- **`shellarc_client`**: the PySide6 desktop client, which uses the engine through that server.
- **`cloudflare/`**: a Cloudflare Worker that hands out presigned R2 URLs and provides distributed locks.
- **`spec/`**: the formal specification of MSK (LaTeX source and PDF).

> **Status:** early development (v0.1.0). APIs, the on-disk format and the UI are still changing.

## Documentation

| Document | Contents |
| --- | --- |
| [doc/architecture.md](doc/architecture.md) | Layers, the client / engine server split, storage, data flows |
| [doc/reference.md](doc/reference.md) | Commands, settings, file formats, Python API, Worker API |
| [spec/shellarc_msk_spec.pdf](spec/shellarc_msk_spec.pdf) | Formal definition of MSK |

## Requirements

- Python **3.13+**
- [uv](https://docs.astral.sh/uv/)
- Optional: [direnv](https://direnv.net/), for the `sa` command
- For the Worker: Node.js and Wrangler

## Quick start

```sh
uv sync
```

**1. Start the engine server.** It appears as an icon in the menu bar / system tray (green: running, red: stopped).

```sh
uv run python -m shellarc_engine.shellarc_server
```

**2. Start the client** in another terminal.

```sh
uv run python -m shellarc_client.main
```

With direnv, run `direnv allow` once; then `sa` does the same as the command above.

**3. Choose the data folder.** If the environment variable `MSK_ROOT` does not name an existing folder, the client opens an "Initial Settings" dialog. It can also save `MSK_ROOT` for later sessions.

**4. Create the client settings.** The Task and Table tabs need some keys in `<MSK_ROOT>/client/client_config.json`. For a new data folder, create the file with:

```json
{
   "mounted_dir": "/path/to/your/working/files",
   "tables": [],
   "managed_files": { "tracking": {}, "detected": [], "untracked": [] },
   "file_linkage": { "record_field": "Main", "filter_property": [] },
   "call_actions": {}
}
```

Replace `Main` with the name of the field that your files belong to. See [the settings reference](doc/reference.md#client_configjson) for each key.

### Client options

| Option | Effect |
| --- | --- |
| `-c`, `--clean` | Data tab only |
| `-i`, `--inspect` | Inspector for the binary store files only |
| `-d`, `--root` | Open the data folder dialog even if a folder is already set |

The main window has these tabs: **Data**, **Call**, **Task**, **Chat**, **Table**, **Graph**, **Package** and **Web**. Call, Chat and Package are still placeholders. The Web tab opens an HTML page (default: `resources/web/index.html`; **Choose file…** picks another) in a window of the OS web engine, using [pywebview](https://pywebview.flowrl.com/), which is optional and not in `pyproject.toml`: install it with `uv pip install pywebview` (a later `uv sync` removes it again). On Linux this needs GTK and WebKit2GTK from the system.

> **Debug-mode backup:** when Python runs without `-O`, the client copies `<MSK_ROOT>/msk` to `<MSK_ROOT>/msk_1` on startup. On exit it asks in the terminal whether to restore from that copy; answering `y` discards the changes of the session. To skip this, run `uv run python -O -m shellarc_client.main`.

## Remote transfer credentials

`shellarc_engine.transfer` reads these values from a `.secret/.env` file:

```
API_ENTRY_URL=<URL of the deployed Worker>
R2_API_TOKEN=<must match the Worker's API_TOKEN>
```

The code currently looks for `.secret/` in the **parent folder of the repository**.

## Repository layout

```
src/
  shellarc_msk/            MSK core
    mskob/                 objects: Type, Property, Field, Address, Entity, Container, HexIndex
    mskdn/                 graph layer: nodes, metanodes, abstract/directional edges, hypergraph
    mskdf/                 diff solver and container-collection merge
    mskcc/                 object cache
    mskut/                 path solver and on-RAM / mmap data access
    mskex/                 exception types
  shellarc_engine/
    shellarc_server.py     engine server (tray application)
    mskio/                 create / read / write / merge helpers over MSK
    tables/                table building on a 2D list, saved table definitions
    mount/                 track files in the mounted directory and their tags
    transfer/              R2 upload/download, remote locks, workflows
    config/                data folder (MSK_ROOT) and client_config.json
  shellarc_client/
    main.py                application entry point
    engine_hook.py         redirects engine / MSK imports to the server
    ui/                    one package per tab, plus the initial settings dialog
bin/sa                     shortcut for starting the client
cloudflare/                Worker source (src/index.ts)
dev/debugger.py            standalone Tk table editor for one MSK field
doc/                       architecture and reference
spec/                      MSK specification
resources/                 splash image
```

## Debug table editor

`dev/debugger.py` is a small Tk tool. It shows one MSK field as a table, with one row per container and one column per property, and lets you edit cells through the MSK API. It does not need the engine server.

```sh
uv run python dev/debugger.py --root <dir containing msk/> --field Main
```

`--root` replaces the data root **in that process only**, so you can point it at a copy of your data. The tool caches files in RAM. Do not run it while another process (including the engine server) writes to the same store.

## Cloudflare Worker

`wrangler.toml` is git-ignored, so you must create it yourself. It needs:

- an R2 bucket binding `BUCKET`
- a Durable Object binding `LOCK` → class `LockDO` (with a `new_sqlite_classes` migration)
- vars `R2_BUCKET_NAME` and `ALLOWED_ORIGIN`
- secrets `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_ACCOUNT_ID` and `API_TOKEN` (set with `wrangler secret put`)

```sh
cd cloudflare
npm install
npx wrangler deploy
```

The routes are listed in [the reference](doc/reference.md#worker-api).

## Development

Type-check with mypy (installed in the `dev` dependency group):

```sh
uv run mypy src
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
