# Contributing to ShellArc 2027

Thank you for contributing to **ShellArc 2027**! This guide covers local development setup, codebase conventions, UI/i18n workflows, package and workflow authoring, and known pitfalls to avoid.

---

## 1. Development Environment Setup

### Prerequisites
- **Python 3.13+** (see `.python-version`)
- **`uv`** for dependency resolution and execution
- Optional: **`direnv`** (`.envrc` adds `bin/` to `PATH`), **Podman** (for virtualized CLI packages), **Node.js + Wrangler** (for `cloudflare/`)

### Installing & Running Locally
```bash
# Install runtime + dev dependencies (includes mypy)
uv sync

# Terminal 1: Start the RPyC engine server
./bin/sser

# Terminal 2: Start the GUI client (use -O to skip the debug backup prompt at exit)
uv run python -O src/shellarc_client/main.py

# Or run the CLI
uv run python -m shellarc_cli status
```

### Type Checking & Debugging Tools
- **Static typing**:
  ```bash
  uv run mypy src/
  ```
- **Standalone MSK debugger** (direct in-process Tkinter editor — stop `shellarc_server` before writing):
  ```bash
  uv run python dev/debugger.py --root <MSK_ROOT> --field <FieldName>
  ```
- **Binary `.msk_*` inspector**:
  ```bash
  ./bin/sarc -i
  ```
- **Automated tests**: There is currently no automated test suite in the repository. Adding `pytest` unit/integration tests (especially around `shellarc_msk` binary formats, `mskdf` diff/merge, and `tables/`) is strongly encouraged.

---

## 2. Codebase Conventions

### Package & Import Rules
1. **PEP 420 subpackages**: Subpackages under `src/shellarc_msk/` and `src/shellarc_engine/` intentionally omit `__init__.py`. Always import concrete modules by full path:
   ```python
   from shellarc_msk.mskob.address_obj import MSK_Address
   from shellarc_engine.mskio import read_msk
   ```
2. **Client/CLI RPyC hook ordering**: `shellarc_link.engine_hook.install_shellarc_engine()` **must** run before any `shellarc_engine` or `shellarc_msk` module is imported. In `shellarc_cli`, keep engine/MSK imports deferred inside functions; in `shellarc_client/main.py`, keep `install_shellarc_engine()` at the top before importing UI modules.
3. **Unwrap RPyC proxies**: Objects returned across `engine_hook` are RPyC netref proxies. Convert values explicitly (`str()`, `list()`, `dict()`, `Path(str(...))`) before passing them to `json.dumps`, Qt data storage, or local `pathlib`/`shutil` operations.
4. **Workspace root property convention**: When adding a new directory property on `MSKUT_PathSolver`:
   - Prefix with `mskfs_`.
   - Omit a trailing `_` if it holds persistent user data that should be backed up/cleared on workspace reset (e.g., `mskfs_msk`, `mskfs_dcc`).
   - Add a trailing `_` if it is an ephemeral runtime folder that must survive resets (e.g., `mskfs_tmp_`, `mskfs_logs_`).
   - `data_dirs()` in `root_profile.py` takes the folder name from the property name. If the two differ, add the mapping there (`mskfs_stdpackages` → `std_packages`).

### Preserved Spelling & API Quirks
Several historical spellings are part of the live binary schema, JSON format, or cross-package API. **Do not rename them in isolation** without a coordinated migration across all packages and existing workspaces:
- Address table filenames are `.msk_address` and `.msk_address_offset`. Workspaces written before the rename use `.msk_adress` and `.msk_adress_offset`. Read paths accept both through `resolve_address_files` in `address_obj.py`. Keep that legacy fallback. Python identifiers use `address`.
- `derivitive`: `MSKDN_AbstEdge.derivitive`, `arrow_info["derivitive"]` in `tables/` and `table_view.py`.
- `eluminate_duplication` / `eluminate_none` in `read_msk.get_entities_by_property`.
- `arror_info` in `table_capture.set_cell_setters`.
- `src/shellarc_client/ui/launcher_ops/lancher_ops_ui.py` (missing `u`).
- `MSK_Field._declear_field`, `FileHyperline`, `ConfigOpsUi._build_worlflow_configs_ui`.

### Layering: Qt-Free Engine
- `shellarc_engine` and `shellarc_msk` must not import PySide6 or any other Qt module. Keep Qt-based code (`QSettings`, dialogs, widgets) in `shellarc_client`.
- When the engine needs configuration or a helper, use plain Python (environment variables, JSON/text files) and expose it as a Qt-free function. A GUI window then calls that function.

### Naming
- Methods that are only called inside their own class (or its subclasses) start with `_`. Public methods are those called from other modules or from the RPyC bridge.
- Keep the `InlineExpressionExecutorMixin.set_*` methods unprefixed: they form the expression language used in user-written tags and graph nodes.
- Every `QDialog`'s top-level layout is named `self.dialog_lo`.
- Name variables by what they are for, and avoid bare generic names. Use `xxx_installer` and `xxx_progress_dialog`, not `installer` or `progress`.
- Name methods after what they act on. Use `_backup_existing_files`, not `_backup`.

### Qt Layout Code Structure
- Write widget setup top to bottom, in a linear order that can be read straight down:
  1. Declare a layout (`lo`) just before the first item that goes into it.
  2. Call `addWidget` after all operations on that widget are finished (`set_*`, `connect`, and so on), unless there is a specific reason to do otherwise.
  3. Call `addLayout` right after the inner layout is filled.
- Build button rows with `QHBoxLayout` and `QPushButton`, not `QDialogButtonBox`.
- Do not add small helper functions (for example `_button` or `_button_row`) or generic page base classes with shared signals. Write each dialog page inline, with one class per page.
- Do not restyle or reformat untouched GUI code as part of an unrelated change.

### Test and Debug Safety for `MSK_ROOT`
- Importing some modules reads or creates files under the workspace root. These include `shellarc_engine.config.read_config`, and anything that imports it, such as `shellarc_client.ui.main_ui` and `mount_file_manager`. MSK objects also create store files when accessed.
- Before running or testing code, set a temporary root with `MSKUT_PathSolver.set_root(<temp dir>)`, or patch the path solver as the tests do. Call this before importing `read_config`. An inherited `MSK_ROOT` otherwise points at real data.
- When testing `persist_msk_root` or the root dialog, also point `HOME` (and `SHELL`) at a temporary directory first. Those functions write to the shell startup file (`~/.zshenv`, `~/.bash_profile`, or `~/.profile`).

---

## 3. Working Safely with `shellarc_msk` & `shellarc_engine`

1. **Process-global mutable state**: `MSKUT_OnRamData`, `MSKUT_OnRamTmpData`, `MSKUT_OnRamMmap.container_bins`, and `MSKCC_CACHE` persist across calls in the server process. `MSKUT_PathSolver.set_root()` does **not** clear them. If you write tests or switch roots programmatically, reset all four explicitly.
2. **Fresh container handles after writes**: Appending a row to `.msk_container_<field>` replaces the `mmap` in `MSKUT_OnRamMmap.container_bins`, leaving existing `MSK_ContainerCollection` / `MSK_Container` instances pointing at a stale `mmap`. Always instantiate a fresh `MSK_Container` / `MSK_ContainerCollection` after writes or merges.
3. **`@mskcc_object_cache` keyword requirement**: Methods decorated with `@mskcc_object_cache` must be called with `allow_make` and a `*_index` parameter as **keyword arguments** (positional calls raise `KeyError` / `MSKObject_CachingError`).
4. **Sync safety**: Always use `merge_msk.pull_container_coll` (never the currently broken `merge_container_coll`), upload `MSKUT_OnRamTmpData` address tables **before** the container file, and clear `MSKUT_OnRamTmpData.clear_all()` in a `finally` block.
5. **`ReadClientConfig` caveat**: `ReadClientConfig.write_config_item()` writes from its cached `CLIENT_CONFIG` without re-reading disk, and missing keys return `{}` via `defaultdict`. Guard against `{}` where a `list` is expected.

---

## 4. Desktop UI, Styling & Internationalization

### Qt / PySide6 Guidelines
- **Styling (`src/shellarc_client/style/`)**: Rely on `modern.qss` tokens and dynamic properties rather than inline `setStyleSheet(...)` overrides:
  - Labels: `label.setProperty("role", "title" | "heading" | "muted")` (or `muted_label(text)`).
  - Buttons: `btn.setProperty("variant", "primary" | "danger")` and call `btn.setAutoDefault(False)`.
  - Custom container widgets styled by QSS: set `Qt.WidgetAttribute.WA_StyledBackground`.
- **Main-thread responsiveness**: Keep RPyC calls brief on the Qt main thread. For long-running server work, run a server-side daemon thread and poll progress attributes (see `ProfileInstaller` in `init_pages.py`).
- **Web views**: Never embed `pywebview` directly in the Qt process; launch HTML tools through `shellarc_client.ui.web_ops.web_window` so `pywebview` owns its own main thread and serves local assets via `LocalFolderServer`.

### Internationalization (`src/shellarc_client/i18n/`)
- Write all UI source strings in **English** using `self.tr("...")` or `QCoreApplication.translate("Context", "...")`.
- Keep internal dictionary keys and signal payloads in English, marking displayable constants with `QT_TRANSLATE_NOOP("Context", "...")`.
- After adding or editing UI strings, refresh and compile the Japanese translation file:
  ```bash
  uv run pyside6-lupdate src/shellarc_client/main.py src/shellarc_client/ui/... -ts src/shellarc_client/i18n/shellarc_ja.ts
  # Edit translations in shellarc_ja.ts, then compile:
  uv run pyside6-lrelease src/shellarc_client/i18n/shellarc_ja.ts
  ```

---

## 5. Authoring Packages & Workflows

### Adding a Package (`<MSK_ROOT>/packages/<my_package>/`)
1. Create a folder containing `sa_package.ini` and your entry file(s) (see `resources/init_config/packages/{ai_ops,paint}/` for working examples).
2. For `type = qt_standalone`, define `class ShellArcPackageEntryWin(QMainWindow)` accepting `parent=None`. Keep standalone packages self-contained (avoid importing `shellarc_client` internals).
3. For `type = cli` or `cli_wgui`, remember that `virtualize` defaults to `True` (Podman); set `virtualize = false` explicitly if the tool must run on the host OS.

### Writing a Sync Workflow (`<MSK_ROOT>/client/workflows/`)
- Register actions in `client_config.json["call_actions"]` (`{"Action Name": {"filepath": "my_workflow.py", "function": "run"}}`).
- Follow the transaction sequence documented in [Architecture](architecture.md#6-cloud-sync--distributed-lock-architecture-cloudflare--workflows): upload large stage files outside the lock, acquire `LockRemote`, pull with `merge_msk.pull_container_coll`, write on fresh container handles, stage new addresses into `MSKUT_OnRamTmpData`, verify token & remaining TTL (`> 20_000` ms), upload addresses before containers, and clear `MSKUT_OnRamTmpData` in `finally`.

---

## 6. Security & Repository Hygiene

- **Never commit secrets or local environment files**: `.env`, `.secret/`, and `cloudflare/wrangler.toml` are gitignored. Keep `R2_API_TOKEN`, `API_ENTRY_URL`, and Cloudflare credentials out of source control.
- **Dynamic code execution**: Existing code uses `eval`/`exec` (`data_ops_ui.py`, `table_cell.py`, `expr_editor.py`) and dynamic `importlib` execution (`config_ops_ui.py`, `workflows.py`). Do not introduce new `eval`/`exec` calls; prefer structured parsers or safe evaluators when refactoring these areas.
- **Archive & path safety**: Preserve the Zip-Slip, symlink, and `Path.home()` guardrails in `root_profile.py` and path-traversal checks in download workflows.

---

## 7. Pull Request Checklist

Before opening a pull request:
- [ ] Run `uv run mypy src/` and ensure no new type errors are introduced.
- [ ] Verify changes with both `shellarc_server` (`./bin/sser`) and `shellarc_client` (`./bin/sarc`) / `shellarc_cli`.
- [ ] If UI text changed, update `src/shellarc_client/i18n/shellarc_ja.ts` and recompile `shellarc_ja.qm`.
- [ ] Confirm no secrets, local workspace files, or debug artifacts (`test*.txt`, `.secret/`, `wrangler.toml`) are staged.
- [ ] Update relevant documentation (`docs/architecture.md`, `docs/reference.md`, `AGENT.md`) if schemas, commands, or protocols changed.
- [ ] Contributions are accepted under the repository's [Apache License 2.0](../LICENSE).
