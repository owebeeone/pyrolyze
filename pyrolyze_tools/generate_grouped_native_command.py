"""Shared offline native generation; promotion requires exclusive maintenance.

Discovers the toolkit's classes, overlays the backend's learnings (for
example ``pyrolyze_qt6.learnings``) and writes a grouped catalog into a fresh
``--staging-dir``. With ``--promote-to`` the generation runs in a worker
process and the staged tree then replaces the catalog through a recoverable
promotion; nothing else may import or build that catalog meanwhile.

An accepted catalog (``--accepted-catalog``, defaulting to ``--promote-to``
when it exists, or ``--accepted-source``) fixes the public names and their
kind names. Without ``--regenerate`` its spec text is preserved verbatim;
with ``--regenerate`` specs and callables are emitted afresh from discovery.
``--recover --promote-to <catalog>`` finishes or rolls back an interrupted
promotion and exits.

The inventory records the generating Python and toolkit binding versions under
``generated_with``; they are informational and not part of the generation
identity. A learning's ``mounted_type_name`` mounts an adapter subclass (for
example ``pyrolyze_qt6.mount_adapters.QTabWidgetMount``) instead of the
discovered class, and its mount point learnings may declare parameters that
discovery cannot see.
"""

from __future__ import annotations

import argparse
import importlib
import platform
import subprocess
import sys
from pathlib import Path
from collections.abc import Sequence

from pyrolyze_tools.generate_grouped_native_library import write_grouped_library
from pyrolyze_tools.generate_semantic_library import apply_learnings, discover_widget_classes, load_learnings
from pyrolyze_tools.generated_library_publication import GenerationPublication


def generation_environment(root_module: str) -> dict[str, str]:
    """Versions of the interpreter and toolkit that produced a generation."""
    environment = {"python": platform.python_version()}
    module = importlib.import_module(root_module)
    if root_module == "tkinter":
        environment["tk"] = str(module.Tcl().eval("info patchlevel"))
    elif isinstance(getattr(module, "__version__", None), str):
        environment[root_module] = module.__version__
    return environment


def main(argv: Sequence[str] | None = None, *, root_module: str,
         command_module: str) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--maximum-kinds", type=int)
    parser.add_argument("--staging-dir", type=Path)
    parser.add_argument("--promote-to", type=Path)
    parser.add_argument(
        "--recover", action="store_true",
        help="Finish or roll back an interrupted promotion of --promote-to, then exit.",
    )
    accepted = parser.add_mutually_exclusive_group()
    accepted.add_argument("--accepted-source", type=Path)
    accepted.add_argument("--accepted-catalog", type=Path)
    parser.add_argument(
        "--regenerate", action="store_true",
        help="Keep the accepted catalog's public names but emit specs and callables afresh "
             "instead of preserving the accepted text.",
    )
    args = parser.parse_args(argv)
    if args.recover:
        if args.promote_to is None:
            parser.error("--recover requires --promote-to")
        GenerationPublication(args.promote_to).recover()
        return 0
    if args.maximum_kinds is None or args.staging_dir is None:
        parser.error("--maximum-kinds and --staging-dir are required")
    if args.promote_to is not None:
        worker = [sys.executable, "-m", command_module,
                  "--maximum-kinds", str(args.maximum_kinds), "--staging-dir", str(args.staging_dir)]
        if args.accepted_source is not None:
            worker.extend(["--accepted-source", str(args.accepted_source)])
        else:
            catalog = args.accepted_catalog or args.promote_to
            if catalog.exists():
                worker.extend(["--accepted-catalog", str(catalog)])
        if args.regenerate:
            worker.append("--regenerate")
        subprocess.run(worker, check=True)
        GenerationPublication(args.promote_to).publish(args.staging_dir)
        return 0
    widgets = apply_learnings(discover_widget_classes(root_module), load_learnings(root_module))
    accepted_source = args.accepted_source.read_text() if args.accepted_source else None
    catalog = args.accepted_catalog or args.promote_to
    if accepted_source is None and catalog is not None and catalog.exists():
        from pyrolyze_tools.preserve_native_catalog import catalog_source_from_groups

        accepted_source = catalog_source_from_groups(catalog)
    pinned_kinds = None
    if accepted_source is not None:
        from pyrolyze_tools.preserve_native_catalog import catalog_kind_names, catalog_public_names

        names = catalog_public_names(accepted_source)
        pinned_kinds = catalog_kind_names(accepted_source)
        widgets = [widget for widget in widgets if widget.public_name in names]
        if {widget.public_name for widget in widgets} != names:
            raise ValueError("discovery cannot represent the accepted catalog")
        if args.regenerate:
            accepted_source = None
    families = {
        widget.public_name: "layouts" if widget.class_name.endswith("Layout") else widget.module_name
        for widget in widgets
    }
    write_grouped_library(root_module, widgets, families=families,
                          maximum_kinds=args.maximum_kinds, output_dir=args.staging_dir,
                          accepted_source=accepted_source, pinned_kinds=pinned_kinds,
                          environment=generation_environment(root_module))
    return 0
