# ShellArc 2027

ShellArc 2027 is a desktop production-management tool for content production (cuts, assets, assignees, states). It is built on **MSK (Multimedia System Kernel)**, a content-addressed graph store. In MSK every piece of information is a node. Views such as progress tables, dependency graphs and workload views are not stored: they are derived from the stored data when needed.

The project has these parts:

- **`shellarc_msk`**: the MSK store itself (objects, binary storage, caching, diff and merge, graph nodes).
- **`shellarc_engine`**: application services on top of MSK (create/read/write/merge, table capture, mounted-file tracking, remote transfer, workflows).
- **`shellarc_client`**: the PySide6 desktop client.
- **`cloudflare/`**: a Cloudflare Worker that hands out presigned R2 URLs and provides distributed locks.
- **`spec/`**: the formal specification of MSK (LaTeX source and PDF).

> **Status:** early development (v0.1.0). APIs, the on-disk format and the UI are still changing.

## The MSK model in brief

The full definition is in [`spec/shellarc_msk_spec.pdf`](spec/shellarc_msk_spec.pdf). In short:

- **Absolute existence** is what is stored: **Types**, **Properties**, **Fields**, **Addresses** and **Containers**.
  - An **Address** is a typed value. Its index is content-addressed: `0x` + MD5 of `"<type>::<value>"`, so equal values always share one address.
  - A **Field** defines a set of properties. A **Container** is one record in a field: it maps properties to addresses.
- **Contextual existence** is what is derived: **Abstract Edges**, **Tables** and **Graphs** (nodes, metanodes, directional edges). They are computed from the stored data.

The spec defines the state space, six operations (`defField`, `addDef`, `dropDef`, `write`, `update`, `retarget`) and their well-formedness proofs. Open design decisions are tagged in the text and listed in its decision register.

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
    mskio/                 create / read / write / merge helpers over MSK
    tables/                table building on a 2D list (headers, abstract edges, table_<name>.json)
    mount/                 track files in the mounted directory and their tags
    transfer/              R2 upload/download and remote locks via the Worker
    config/                client_config.json reader/writer
  shellarc_client/
    main.py                application entry point
    ui/                    one package per tab (data, task, table, graph, inspect, ...)
cloudflare/                Worker source (src/index.ts)
dev/debugger.py            standalone Tk table editor for one MSK field
spec/                      MSK specification
resources/                 splash image
```

## Requirements

- Python **3.13+**
- [uv](https://docs.astral.sh/uv/)
- For the Worker: Node.js and Wrangler

Python dependencies are listed in `pyproject.toml`. They include PySide6, requests/aiohttp, xxhash, cachetools, python-dotenv and matrix-nio.

## Setup

```sh
uv sync
```

### Data root

> **Important:** the data root is currently **hard-coded** in `MSKUT_PathSolver.__init__` (`src/shellarc_msk/mskut/path_solver.py`). Change it to your own directory before you run anything.

Importing the engine reads files under this root and may create them. MSK objects can also create store files when they are accessed. The root contains:

```
<root>/
  msk/                     the store: .msk_type, .msk_property, .msk_field,
                           .msk_adress, .msk_container_<field> (+ *_offset index files)
  client/
    client_config.json     client settings (created empty if missing)
    workflows/             workflow scripts referenced by call_actions
    table_<name>.json      saved table definitions
  tmp/
  backup/
```

### `client_config.json`

These keys are used:

| Key | Purpose |
| --- | --- |
| `mounted_dir` | Directory that the mount manager scans and copies files into |
| `call_actions` | `{ "<action>": { "filepath": "<file in client/workflows/>", "function": "<name>" } }` |
| `msk_merge` | Per-field merge bookkeeping (`last_merged_at`, `checked_length`); written by the merge code |

### Remote transfer credentials

`shellarc_engine.transfer` loads these values from a `.secret/.env` file:

```
API_ENTRY_URL=<URL of the deployed Worker>
R2_API_TOKEN=<must match the Worker's API_TOKEN>
```

`.secret/` and `.env` files are git-ignored.

## Running the client

```sh
uv run python -m shellarc_client.main          # full client
uv run python -m shellarc_client.main --clean  # Data tab only
uv run python -m shellarc_client.main --inspect  # binary store inspector only
```

The main window has these tabs: **Data**, **Call**, **Task**, **Chat**, **Table**, **Graph** and **Package**. Call, Chat and Package are still placeholders.

> **Debug-mode backup:** when Python runs without `-O`, `main()` copies `<root>/msk` to `<root>/msk_1` on startup. On exit it asks whether to restore from that copy. To skip this, run with `uv run python -O -m shellarc_client.main`. Note that the backup paths are also hard-coded in `main.py`.

## Debug table editor

`dev/debugger.py` is a small Tk tool. It shows one MSK field as a table, with one row per container and one column per property, and lets you edit cells through the MSK API.

```sh
uv run python dev/debugger.py --root <dir containing msk/> --field Main
```

`--root` replaces the data root **in that process only**, so you can point it at a copy of your data. The tool caches files in RAM. Do not run it while another process writes to the same store.

## Cloudflare Worker

`cloudflare/src/index.ts` exposes these `POST` routes. All of them require `Authorization: Bearer <API_TOKEN>`.

| Route | Purpose |
| --- | --- |
| `/upload/presign` | Presigned R2 `PUT` URL |
| `/upload/complete` | Confirm an upload |
| `/download/presign` | Presigned R2 `GET` URL |
| `/lock/<name>` | Lock operations backed by the `LockDO` Durable Object |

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

## Development

Type-check with mypy (installed in the `dev` dependency group):

```sh
uv run mypy src
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
