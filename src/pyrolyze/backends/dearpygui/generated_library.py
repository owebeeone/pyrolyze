"""Compatibility import for the standalone backend."""

from pyrolyze.backends._compat import forward_backend_module

forward_backend_module(__name__, "pyrolyze_dearpygui.generated_library")
