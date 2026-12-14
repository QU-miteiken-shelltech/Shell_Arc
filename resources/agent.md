# How to write a ShellArc package (for AI agents)

You are asked to make a tool that runs from the **Package** tab of ShellArc 2027. This file is the
whole contract: follow it and the package runs.

## 1. Before you write

Find out from the request (ask only if you cannot tell):

- What the tool does, and on which OS it has to run.
- Whether it needs ShellArc data (fields, containers, values). If so, only `qt_standalone` can
  reach it.
- The language of the texts in the UI. Use the language of the user.

## 2. Where it goes

One folder per package, directly under the `packages/` folder of the ShellArc data folder
(`MSK_ROOT`; `uv run python -m shellarc_cli status` in the ShellArc repository prints it while the
server is running):

```
<MSK_ROOT>/packages/<package_name>/
    sa_package.ini      required
    <entry file>        required
    icon.png            optional, square (shown at 100x100)
```

The client also lists the packages in `<MSK_ROOT>/std_packages/`, which holds the standard
packages: do not put yours there.

Use `snake_case` for the folder name. Do not overwrite an existing package unless the user asks.
If you do not know the data folder, create the package folder where you are working and tell the
user to copy it into `<MSK_ROOT>/packages/`. The client reads packages **at startup**: tell the
user to restart it.

## 3. Choose a type

| `type` | Use it for | Entry file |
| --- | --- | --- |
| `qt_standalone` | A tool with its own window, or one that uses ShellArc data. **Default choice.** | `.py` |
| `cli_wgui` | An existing command line tool, with a small form for its options | `.json` |
| `cli` | A fixed command, no input | text, one command per line |
| `webbased` | A self-contained page (viewer, calculator, chart) | `.html` |

Do not use `sa_override`: it is not implemented and **Run** does nothing.

## 4. sa_package.ini

```ini
[config]
type = qt_standalone
name = Shot Counter
description = Counts the containers of each status
icon = icon.png

[entry]
common = main.py
```

| Key in `[config]` | Meaning |
| --- | --- |
| `type` | Required. One of the types above |
| `name`, `description` | Shown in the list |
| `icon` | Image path relative to the package folder. Omit the line if there is no file |
| `virtualize` | `cli` / `cli_wgui` only. See section 7 |
| `docker` | Container image (default `ubuntu:latest`) |
| `mount` | Folder relative to the package, mounted at `/work` in the container |

`[entry]` takes either `common = file`, or the keys `windows`, `macos`, `linux` with a file each.

**A wrong ini does not just hide the package: it raises while the client builds its window.**

- Both sections must exist, `type` must be spelled exactly, and `[entry]` needs a key for this OS.
- No comments after a value (`type = cli ; note` is read as the type `cli ; note`).
- Write a literal `%` as `%%`.
- Save as UTF-8.

## 5. qt_standalone

The entry file is loaded **into the client process**. It must define a subclass of `QMainWindow`
named `ShellArcPackageEntryWin` that can be created with `parent=None`.

```python
from PySide6.QtWidgets import QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget


class ShellArcPackageEntryWin(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("My Tool")
        self.resize(480, 320)

        central = QWidget()
        self.setCentralWidget(central)
        self.lo = QVBoxLayout(central)

        self.result_label = QLabel()
        self.lo.addWidget(self.result_label)

        run_btn = QPushButton("Run")
        run_btn.clicked.connect(self._run)
        self.lo.addWidget(run_btn)

    def _run(self):
        self.result_label.setText("done")
```

Rules:

- **No `QApplication`, `app.exec()` or `sys.exit()`** outside `if __name__ == "__main__":`. The
  client already runs Qt; `sys.exit` would close it.
- The file is executed again on every **Run**: no work at module level except imports, constants
  and definitions.
- Put everything in this one file. The package folder is not on `sys.path`, so `import helper`
  fails, and the module is not in `sys.modules` (do not combine `@dataclass` with
  `from __future__ import annotations`).
- Find your own files with `Path(__file__).resolve().parent`. The current directory is not the
  package folder.
- Use only the standard library and what ShellArc already installs (see `pyproject.toml`: PySide6,
  Pillow, requests, ...). Do not run `pip install`. Use PySide6, never PyQt.
- The UI thread is the client's: a long loop freezes all of ShellArc. Run external programs with
  `QProcess`, and other slow work in a `QThread`. Stop them in `closeEvent`.
- Catch expected errors and show them with `QMessageBox`; an uncaught one only reaches the console.
- The client's style sheet applies to your window. Set your own colors only when they carry meaning.

## 6. Using ShellArc data (qt_standalone only)

Inside the client, `shellarc_engine` and `shellarc_msk` can be imported: they are proxies of the
objects in the engine server. The model is Type → Property → Field → Container: a container is one
record of a field, and each of its properties has at most one value (a string).

Do not guess field or property names. List them (`shellarc_cli field list`, `field show FIELD`),
or let the user choose from a list in your window.

```python
from shellarc_msk.mskob.field_obj import MSK_Field
from shellarc_msk.mskob.containercoll_obj import MSK_ContainerCollection
from shellarc_msk.mskob.address_obj import MSK_Address


def field_names():
    return [str(name) for name in MSK_Field.field_names()]


def read_records(field_name):
    """[(container, {property name: value})]. field_name must come from field_names()."""
    records = []
    for container in MSK_ContainerCollection(field_name=field_name).container_iter():
        values = {}
        for prop in container.get_existing_properties():
            values[str(prop.prop_name)] = str(container.request_entity(requesting_prop=prop).address.value)
        records.append((container, values))
    return records


def write_value(field_name, container, prop_name, value):
    """Write a value of a property that the field defines. Raises if the value is not allowed."""
    for prop, _ in MSK_Field(field_name=field_name).field_ls:
        if prop.prop_name == prop_name:
            break
    else:
        raise ValueError(f"No property {prop_name} in {field_name}")
    literals = prop.prop_type.type_literals
    address = MSK_Address(address_type=prop.prop_type, address_value=value)
    if literals is not None and address.address_index not in literals:
        raise ValueError(f"{value} is not allowed for {prop_name}")
    MSK_ContainerCollection(field_name=field_name).write_entity(
        container_index=container.container_index, prop=prop, address=address)
```

- The id of a record is `str(container.container_index)`.
- Only pass a field name that exists: opening the containers of an unknown one creates a file.
- **Nothing can be deleted or undone.** Read-only unless the user asked for writing. Before
  writing, show what will change and let the user confirm.
- Never read or write the files in `<MSK_ROOT>/msk/` yourself.
- Every attribute access is a round trip to the server, and one call that takes too long times
  out. Read once, keep plain `str` / `list` / `dict` copies, and call the engine from the UI
  thread only.
- The other tabs of the client do not refresh by themselves after your write.

## 7. cli and cli_wgui

These run a command in a new terminal. **They run in a Podman container unless the ini has exactly
`virtualize = false`** (lower case).

| | `virtualize = false` (host) | Container (default) |
| --- | --- | --- |
| Needs | The command installed on the user's computer | Podman, and the command in the image |
| Current directory | The package folder | `/work`, only if `mount` is set |
| Package files | Visible | Only with `mount = .` |
| Several lines of a `cli` file | Joined with `&&` | **Do not work** (no shell): use one line, or `sh -c 'a && b'` |
| User is asked to confirm | Yes, every run | No |

On the host, the Python of the terminal is the user's own, not ShellArc's: use only the standard
library, `python3` in the `macos` / `linux` entry and `python` in the `windows` one. Avoid double
quotes and backslashes in commands: each OS terminal quotes them differently.

On Windows the terminal of a container run closes when the command ends.

### cli

The entry file has one command per line; blank lines and lines starting with `#` are ignored.

```ini
[config]
type = cli
name = FFmpeg version
description = Shows the installed FFmpeg
virtualize = false

[entry]
common = run.txt
```

```
# run.txt
ffmpeg -version
```

### cli_wgui

The entry file is JSON:

```json
{
  "cmd": "python3 convert.py",
  "gui": {
    "input":   { "type": "file",     "help": "Source file" },
    "quality": { "type": "dropdown", "constrain": "low/mid/high", "default": "mid" },
    "frames":  { "type": "input",    "constrain": "^[0-9]+$", "default": "24" },
    "force":   { "type": "checkbox", "default": "false" }
  }
}
```

The command is `cmd` followed by one option per entry, in this order:
`python3 convert.py --input /path/a.mov --quality mid --frames 24 --force`

- The option name is the key with `--` in front; a key starting with `-` is used as it is (`-i`).
- There are no positional arguments. If the tool needs them, write a wrapper script with options.
- An empty `input` / `file` is left out. A checkbox adds only its name, when checked.
- `type` is `input`, `checkbox`, `dropdown` or `file`; anything else is silently ignored.
- `default` is always a string (`"true"`, not `true`). `constrain` is a regular expression for
  `input`, and choices separated by `/` for `dropdown`.
- A `file` option gives a path of the host: in a container it does not exist. Use
  `virtualize = false` for tools that take files.

## 8. webbased

The entry HTML opens in a window of the OS web engine. Its folder is served on `127.0.0.1`, so
relative scripts, styles, images and `fetch` work; nothing above that folder is reachable.

- There is **no bridge to ShellArc or to the computer**: the page cannot read ShellArc data or run
  programs.
- Put the scripts and libraries in the package; do not rely on a CDN.
- It runs on WKWebView, WebView2 or WebKitGTK: do not use features of one browser only.

## 9. Safety

A package runs with all the rights of the user.

- Do only what was asked. No deleting or overwriting of the user's files without a confirmation in
  the UI, no network access that the task does not need, no changes to system settings.
- Never put tokens, passwords or personal data in the package: packages get copied and shared.
- Do not build commands by joining user input into a shell string; pass an argument list to
  `subprocess` / `QProcess`.

## 10. Check before you hand it over

Check the ini and that the entry files exist (from any directory; give the package folder):

```sh
python3 -c '
import configparser, pathlib, sys
root = pathlib.Path(sys.argv[1])
cfg = configparser.ConfigParser()
assert cfg.read(root / "sa_package.ini", encoding="utf-8"), "no sa_package.ini"
kind = cfg["config"]["type"]
assert kind in ("cli", "cli_wgui", "qt_standalone", "webbased"), "bad type: " + kind
dict(cfg["config"])     # raises on a lone %
for key, value in cfg["entry"].items(): assert (root / value).is_file(), "missing entry: " + value
print("ok:", kind)
' path/to/package
```

Also compile Python files (`python3 -m py_compile main.py`) and parse JSON ones
(`python3 -m json.tool form.json`). If the tool writes ShellArc data, test it only on a throwaway
data folder (`MSK_ROOT` set before starting the server), never on the user's.

Then tell the user: the folder you made, what it needs (OS, programs, Podman), that the client
must be restarted, and what you could not test.
