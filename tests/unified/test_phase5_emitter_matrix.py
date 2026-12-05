"""Phase 5.1: every unified emitter returns a kind the backend ``MountableEngine`` accepts.

Complements explicit equality tests in ``test_unified_native_library.py`` by mounting
each surface once per backend (structural acceptance).
"""

from __future__ import annotations

from typing import Any

from pyrolyze_dearpygui.generated_library import DearPyGuiUiLibrary
from pyrolyze.backends.mountable_engine import MountableEngine
from pyrolyze_qt6.generated_library import PySide6UiLibrary
from pyrolyze_tk.generated_library import TkinterUiLibrary
from pyrolyze_dearpygui.unified import DpgUnifiedNativeLibrary
from pyrolyze_qt6.unified import QtUnifiedNativeLibrary
from pyrolyze_tk.unified import TkUnifiedNativeLibrary

# (method, kwargs) — minimal valid calls for ``UnifiedNativeLibrary`` surface.
_EMITTER_CALLS: tuple[tuple[str, dict[str, Any]], ...] = (
    ("push_button", {"text": "m"}),
    ("toggle", {"checked": False, "text": ""}),
    ("text_field", {"text": ""}),
    ("int_field", {"value": 0}),
    ("float_field", {"value": 0.0}),
    ("combo_box", {}),
    ("slider", {}),
    ("progress", {"value": 0.0}),
    ("tab_stack", {}),
    ("radio_button", {"text": "r", "checked": False}),
    ("text_area", {"text": "", "read_only": False}),
    ("static_text", {"text": "s"}),
    ("menu_bar", {}),
    ("tool_bar", {"title": ""}),
    ("separator", {"horizontal": True}),
    ("scroll_panel", {}),
    ("spacer", {"width": 0, "height": 0}),
    ("label", {"text": "L"}),
)

# pyrolyze-tk 0.1.0 drops these controls (TK-2): they raise NotImplementedError.
_UNSUPPORTED: frozenset[tuple[str, str]] = frozenset({("tk", "menu_bar"), ("tk", "scroll_panel")})


def _emit(sid: str, lib: Any, method: str, kw: dict[str, Any]) -> Any:
    if (sid, method) in _UNSUPPORTED:
        try:
            getattr(lib, method)(**kw)
        except NotImplementedError:
            return None
        raise AssertionError(f"{sid}.{method} should raise NotImplementedError")
    return getattr(lib, method)(**kw)


def test_emitter_kinds_and_props_are_defined_by_backend_specs() -> None:
    """Every emitted kind and prop must exist in the backend spec; report all mismatches at once."""
    backends: tuple[tuple[str, type, type], ...] = (
        ("qt", PySide6UiLibrary, QtUnifiedNativeLibrary),
        ("tk", TkinterUiLibrary, TkUnifiedNativeLibrary),
        ("dpg", DearPyGuiUiLibrary, DpgUnifiedNativeLibrary),
    )
    mismatches: list[str] = []
    for sid, spec_t, lib_t in backends:
        lib = lib_t()
        for method, kw in _EMITTER_CALLS:
            el = _emit(sid, lib, method, kw)
            if el is None:
                continue
            spec = spec_t.WIDGET_SPECS.get(el.kind)
            if spec is None:
                mismatches.append(f"{sid}.{method}: unknown kind {el.kind!r}")
                continue
            known = set(spec.props) | set(spec.constructor_params) | set(spec.events)
            unknown = sorted(name for name in el.props if name not in known)
            if unknown:
                mismatches.append(f"{sid}.{method} ({el.kind}): unknown props {unknown}")
    assert not mismatches, "\n".join(mismatches)


def test_phase5_emitter_matrix_mounts_on_all_backends(
    qapplication: object,
    tk_root: object,
    recording_dpg_host: object,
) -> None:
    _ = (qapplication, tk_root, recording_dpg_host)
    scenarios: tuple[tuple[str, type, type, Any], ...] = (
        ("qt", PySide6UiLibrary, QtUnifiedNativeLibrary, qapplication),
        ("tk", TkinterUiLibrary, TkUnifiedNativeLibrary, tk_root),
        ("dpg", DearPyGuiUiLibrary, DpgUnifiedNativeLibrary, recording_dpg_host),
    )
    call_site = 5000
    for sid, spec_t, lib_t, _ctx in scenarios:
        eng = MountableEngine(spec_t.WIDGET_SPECS)
        lib = lib_t()
        for method, kw in _EMITTER_CALLS:
            el = _emit(sid, lib, method, kw)
            if el is None:
                continue
            node = eng.mount(
                el,
                slot_id=("matrix", sid, method),
                call_site_id=call_site,
            )
            call_site += 1
            assert node.element.kind == el.kind, f"{sid}.{method}"
            assert node.mountable is not None
