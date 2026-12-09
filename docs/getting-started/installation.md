# Installation

This page gets PyRolyze onto your machine and shows a first window, so you know
everything works.

You need **Python 3.12 or newer** (3.12, 3.13, 3.14 and 3.15 are supported).

!!! note "Versions"
    These docs describe `pyrolyze` 0.1.2, `pyrolyze-qt6` 0.1.2 and
    `pyrolyze-tk` 0.1.1. Earlier releases are missing things these pages use
    (for example `mount_root` in the Tk backend), so the install commands below
    ask for at least those versions.

## 1. Make a virtual environment

We recommend a virtual environment. The import-hook command in step 3 requires
one.

```sh
python -m venv .venv
```

Then activate it:

```sh
# macOS / Linux
source .venv/bin/activate

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Windows (Command Prompt)
.venv\Scripts\activate.bat
```

!!! tip "PowerShell says running scripts is disabled"
    Windows blocks `Activate.ps1` by default. Allow local scripts for your user
    once with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or use the
    Command Prompt line instead.

## 2. Install PyRolyze and a backend

PyRolyze itself does not draw anything. You pick a **backend** that turns your
components into real native widgets:

- **Qt 6** draws through PySide6. It is the richer toolkit and the one most of
  these docs use. PySide6 is a large download (a few hundred megabytes), so
  the first install can take a while.
- **Tk** draws through Python's built-in tkinter. It has no extra dependencies,
  but your Python must have been built with Tcl/Tk (most are).

You also want **GRIP** (`grip-pyrolyze`), which is how PyRolyze apps hold and
share their state. The check in step 4 does not use it, but
[your first app](first-app.md) and the [state guide](../guide/state.md) do.

For Qt:

```sh
pip install "pyrolyze>=0.1.2" "pyrolyze-qt6>=0.1.2" grip-pyrolyze
```

For Tk:

```sh
pip install "pyrolyze>=0.1.2" "pyrolyze-tk>=0.1.1" grip-pyrolyze
```

You can install both backends side by side if you want to try each.

If you use [uv](https://docs.astral.sh/uv/), make the environment with
`uv venv`, activate it as above, and replace `pip install` with
`uv pip install`.

| You install | You import |
| --- | --- |
| `pyrolyze` | `pyrolyze` |
| `pyrolyze-qt6` | `pyrolyze_qt6` |
| `pyrolyze-tk` | `pyrolyze_tk` |
| `grip-pyrolyze` | `grip_pyrolyze` |
| `grip-core-py` (installed for you by `grip-pyrolyze`) | `grip_core` |

## 3. Turn on the import hook

PyRolyze prepares your component code as Python imports it. That needs an
*import hook*. Run this once in your virtual environment:

```sh
pyrolyze-import-hook-pth install
```

This adds a small startup file to the environment so the hook is ready every
time Python starts. You do not have to repeat it. To undo it, run
`pyrolyze-import-hook-pth remove`.

!!! note
    The command refuses to run outside a virtual environment. Activate your
    venv first.

## 4. Check that it works

Save this as `hello_qt.py`:

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def hello() -> None:
    Qt.CQLabel("PyRolyze is working!", margin=20)


if __name__ == "__main__":
    root = mount_root(hello)
    try:
        raise SystemExit(root.host.exec())
    finally:
        root.close()
```

Run it from the folder that holds the file:

```sh
python -m hello_qt
```

A small window appears:

![A window showing the text "PyRolyze is working!"](../assets/images/installation-hello-qt.png)

Close it and you are done.

If you chose Tk, save this as `hello_tk.py` and run `python -m hello_tk`:

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root


@pyrolyze
def hello() -> None:
    Tk.CTtkLabel(text="PyRolyze is working!", padding=20)


if __name__ == "__main__":
    root = mount_root(hello)
    try:
        raise SystemExit(root.host.run())
    finally:
        root.close()
```

### What the code does

- **`hello` describes the window.** A `@pyrolyze` function says which widgets
  to show. Here it is a single label.
- **The label arguments follow the toolkit.** Each backend mirrors its
  toolkit's own constructor, so Qt's `QLabel` takes its text first, and Tk's
  `ttk.Label` takes `text=`. `margin` and `padding` are the Qt and Tk names for
  the space around the text.
- **`mount_root(hello)` opens a window showing the component** and keeps it up
  to date when your data changes.
- **`root.host.exec()` (Qt) or `root.host.run()` (Tk) runs the event loop**
  until you close the window.
- **`root.close()` cleans up** the component and the window, even if
  something went wrong.

The [Backends guide](../guide/backends.md) covers hosting your app in more
detail.

!!! tip "Two rules for every PyRolyze program"
    1. **Put `#@pyrolyze` on line 1** of every file that defines components.
       It tells PyRolyze which files to prepare.
    2. **Run with `python -m`**, as in `python -m hello_qt`, not
       `python hello_qt.py`. Running a file by name skips the import step that
       prepares it, and you get a `PyrolyzeNotCompiledError`.

If you hit an error, see [Troubleshooting](../guide/troubleshooting.md). To
check your components in pytest, see [Testing](../guide/testing.md).

## Next

[Your first app](first-app.md): build a real window with a button, a counter
and some state.
