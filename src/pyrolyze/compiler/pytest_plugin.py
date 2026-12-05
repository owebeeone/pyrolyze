"""Pytest plugin: enable ``#@pyrolyze`` on-disk modules during collection and tests.

Runs in ``pytest_configure`` (after pytest installs its assertion rewrite hook) and
calls :func:`pyrolyze.import_hook.install_startup_import_hook`, which moves the PyRolyze finder
to ``sys.meta_path[0]`` so compilation wins over assert rewriting.

The plugin is registered through the ``pytest11`` entry point, so it loads in
every pytest run of an environment where pyrolyze is installed. The finder it
installs reads only the first lines of each imported module, as bytes, and
leaves unmarked modules alone. A project that wants pytest without it can run
``pytest -p no:pyrolyze`` (or add ``-p no:pyrolyze`` to its ``addopts``).
"""

from __future__ import annotations


def pytest_configure() -> None:
    from pyrolyze.import_hook import install_startup_import_hook

    install_startup_import_hook()
