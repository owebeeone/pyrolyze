# Swapping Data Sources

This example shows one of GRIP's strengths: the same view, fed by different
data sources. It assumes the [Quick Start](../Quick_Start.md) and
[State with GRIP](State_With_Grip.md).

[GRIP–PyRolyze](https://github.com/owebeeone/grip-pyrolyze) connects
components to application data. A **grip** names a value the view needs. A **tap**
provides that value. `use_grip` subscribes the component to the value so it
can re-render when the tap publishes a change.

Keeping data acquisition in taps makes the view independent of the data source.
You can test it with a predictable value and use the same component with a
file, a database, or a service in the application.

## Run a service status view

Install the Qt backend and GRIP integration in a Python 3.12–3.15 virtual
environment.

```sh
python -m pip install pyrolyze pyrolyze-qt6 grip-pyrolyze
```

Save this as `status_view.py`. The `#@pyrolyze` marker enables compilation
when the launcher imports the module.

```python
#@pyrolyze
from grip_core import Grip, GripContext
from grip_pyrolyze import define_grip, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

SERVICE_STATUS: Grip[str] = define_grip("Quickstart.ServiceStatus", "Unknown")


@pyrolyze
def status_view(context: GripContext) -> None:
    status = use_grip(SERVICE_STATUS, context)
    Qt.CQLabel(f"Service status: {status}", minimumWidth=280)
```

Save this beside it as `app.py`. The launcher registers either a tap holding
a fixed test value or a tap that reads a local file. Both provide
`SERVICE_STATUS` to the same component.

```python
import argparse
from pathlib import Path

import pyrolyze  # Enable the import hook before importing status_view.
from grip_core import Grok, create_atom_value_tap, create_function_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY
from pyrolyze_qt6.native_host import mount_root

from status_view import SERVICE_STATUS, status_view


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("status_file", nargs="?", type=Path)
    status_file: Path | None = parser.parse_args().status_file

    if status_file is None:
        tap = create_atom_value_tap(SERVICE_STATUS, initial="All systems operational")
    else:
        tap = create_function_tap(
            provides=[SERVICE_STATUS],
            compute=lambda _: {
                SERVICE_STATUS: status_file.read_text(encoding="utf-8").strip(),
            },
        )

    grok = Grok(GRIP_DEFAULT_REGISTRY)
    try:
        grok.main_home_context.register_tap(tap)
        root = mount_root(status_view, grok.main_presentation_context)
        try:
            return root.host.exec()
        finally:
            root.close()
    finally:
        grok.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Run `python app.py` to see **Service status: All systems operational**.
Save `Maintenance scheduled` in a UTF-8 file named `status.txt` and run
`python app.py status.txt` to see **Service status: Maintenance scheduled**.
The file is read when the view first asks for the value. Restart the app to
pick up edits to the file.

For more on contexts, derived values, and asynchronous providers, see the
[GRIP–PyRolyze user guide](https://github.com/owebeeone/grip-pyrolyze/blob/main/docs/UserGuide.md).
