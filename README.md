[日本語版はこちら: README_JPN.md](README_JPN.md)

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
- On Linux, for `webbased` packages: GTK and WebKit2GTK from the system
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
| `--lang <code>` | UI language, e.g. `ja` or `en` (default: the OS setting) |

### Tabs

| Tab | What it does |
| --- | --- |
| **Data** | Create fields, types and properties, and fill a new data set |
| **Task** | Track the files in `mounted_dir` and link them to containers. A file is in one of *Tracking*, *Detected* or *Untracked*. |
| **Table** | Build tables from MSK data and save how they were built |
| **Graph** | Place nodes of a field on a canvas (right-click to add) |
| **Package** | Run small tools kept in the data folder ([see below](#packages)) |
| **Call**, **Chat** | Placeholders |

The client is dark by default. Colors are in `src/shellarc_client/style/theme.py` and shapes in `style/modern.qss`.

> **Debug-mode backup:** when Python runs without `-O`, the client copies `<MSK_ROOT>/msk` to `<MSK_ROOT>/msk_1` on startup. On exit it asks in the terminal whether to restore from that copy; answering `y` discards the changes of the session. To skip this, run `uv run python -O -m shellarc_client.main`.

## Packages

A package is a folder in `<MSK_ROOT>/packages/` with an `sa_package.ini`. The Package tab shows one card for each; restart the client to see a new one.

```
<MSK_ROOT>/packages/frame_calc/
  sa_package.ini
  icon.png
  index.html
```

```ini
[config]
type = webbased
name = Frame Calculator
description = Converts seconds + frames
icon = icon.png

[entry]
common = index.html
```

Instead of `common`, `[entry]` can name a file for each system with the keys `windows`, `macos` and `linux`.

| `type` | Entry file | **Run** does |
| --- | --- | --- |
| `cli` | Text file, one command per line (`#` starts a comment) | Joins the lines with `&&` and runs them in a new terminal (Linux: `gnome-terminal`) |
| `cli_wgui` | JSON file, below | Shows a form, runs the command and shows its output |
| `qt_standalone` | Python file that defines `ShellArcPackageEntryWin(QMainWindow)` | Opens that window inside the client |
| `webbased` | HTML file | Opens it in a window of the OS web engine ([pywebview](https://pywebview.flowrl.com/)) |
| `sa_override` | | Not implemented yet |

A `cli_wgui` entry gives the command and its options:

```json
{
   "cmd": "python check.py",
   "gui": {
      "--file":  { "type": "file", "help": "Any file of the sequence" },
      "--start": { "type": "input", "default": "1", "constrain": "[0-9]*" },
      "--show":  { "type": "dropdown", "constrain": "missing / all", "default": "missing" },
      "--count": { "type": "checkbox", "default": "true" }
   }
}
```

The command runs in the package folder, without a shell. A name without a leading `-` gets `--` in front, empty values are left out, and `constrain` is a regular expression for `input` and the choices for `dropdown`.

A `webbased` page is served from its folder on `127.0.0.1`, under a random address, while its window is open.

> **Only install packages that you trust.** They run with your user rights, and a `qt_standalone` package runs inside the client. An unknown `type` or a missing `[entry]` stops the Package tab from being built.

## Chat

The Chat tab is [ShellArc ChatOps](https://github.com/QU-miteiken-shelltech/ShellArc_ChatOps), a Matrix client (matrix.org). Each channel belongs to a cut: its `channel_pivot` is the cut's value, e.g. `c1`. The panel on the right is the graph of that cut, and below the input are its tracking files. The Space and the property used are set with `chat_ops` in `client_config.json` (see [doc/reference.md](doc/reference.md)).

The login is saved as plain text in `~/.config/chatops/session.json`.

## Command line client

`shellarc_cli` does from a terminal what the GUI does with fields, types, properties, containers and mounted files. It needs the engine server running and no Qt window.

```sh
uv run python -m shellarc_cli status
uv run python -m shellarc_cli field list
uv run python -m shellarc_cli container set Main --where name=cut01 status=wip
uv run python -m shellarc_cli container find Main status=wip --json
uv run python -m shellarc_cli files scan
uv run python -m shellarc_cli --help
```

| Command | Actions |
| --- | --- |
| `field` | `list`, `show`, `create`, `add-prop` |
| `type`, `prop` | `list`, `create` |
| `container` | `list`, `show`, `find`, `set`, `step` |
| `files` | `list`, `scan`, `track`, `untrack` |

A container id can be shortened to its first characters. Add `--json` to get the result as JSON.

## Languages

The client is written in English and has a Japanese translation. It follows the language of the OS; `--lang` overrides it. The tray menu of the engine server stays in English.

In code, wrap each text in `self.tr("...")` (use `.format()` for values, not f-strings), then update the translation:

```sh
find src/shellarc_client -name '*.py' | tr '\n' '\0' | xargs -0 sh -c 'uv run pyside6-lupdate "$@" -ts src/shellarc_client/i18n/shellarc_ja.ts' sh
uv run pyside6-lrelease src/shellarc_client/i18n/shellarc_ja.ts
```

Fill in the new entries of `shellarc_ja.ts` (by hand or with Qt Linguist) between the two commands. For another language, make `shellarc_<code>.ts` in the same way.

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
    style/                 theme colors, style sheet and shared widgets
    ui/                    one folder per tab, the initial settings dialog, and web_ops
                           (the web window used by packages)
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
