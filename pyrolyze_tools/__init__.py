"""Offline catalog generation and validation tools for PyRolyze.

The generator lives only in the ``pyrolyze`` repository's ``pyrolyze_tools/``.
Backend repositories (``pyrolyze-qt6``, ``pyrolyze-tk``) carry just this
package marker and ``generated_library_publication.py``, which their build
backend imports to validate the shipped ``_generated/`` catalog; keep those
copies identical to the ones here.

To regenerate a backend catalog, run the grouped command from the ``pyrolyze``
repository root in an environment where the backend package is importable
(its learnings and mount adapters are read from it), for example::

    python -m pyrolyze_tools.generate_grouped_qt_library --maximum-kinds 4 \\
        --staging-dir <scratch>/qt --promote-to ../pyrolyze-qt6/src/pyrolyze_qt6/_generated --regenerate
    python -m pyrolyze_tools.generate_grouped_tk_library --maximum-kinds 4 \\
        --staging-dir <scratch>/tk --promote-to ../pyrolyze-tk/src/pyrolyze_tk/_generated --regenerate

See ``pyrolyze_tools.generate_grouped_native_command`` for the flags.
"""
