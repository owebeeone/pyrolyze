from __future__ import annotations

import copy
import importlib
import pickle

from compat_sentinel import sentinel
import pytest


@pytest.mark.parametrize(
    ("module_name", "attribute"),
    [
        ("pyrolyze.api", "MISSING"),
        ("pyrolyze.lifecycle", "_SENTINEL"),
        ("pyrolyze.runtime.app_context", "_APP_CONTEXT_MISSING"),
        ("pyrolyze.runtime.context_state_lcm._base", "USE_OWNER"),
        ("pyrolyze.runtime.context_state_lcm._base", "USE_FACTORY"),
        ("pyrolyze.runtime.context_state_lcm._support", "_BOUND_METHOD_SELF_MISSING"),
        ("pyrolyze.runtime.slot_call_core", "_CALLABLE_CACHE_MISSING"),
        ("pyrolyze.runtime.slot_call_semantics", "_EFFECT_DEPS_UNSET"),
        ("pyrolyze.runtime.ui_nodes", "_MISSING"),
    ],
)
def test_runtime_sentinel_preserves_identity(module_name: str, attribute: str) -> None:
    module = importlib.import_module(module_name)
    value = getattr(module, attribute)

    assert isinstance(value, sentinel)
    assert value.__module__ == module_name
    assert copy.copy(value) is value
    assert copy.deepcopy(value) is value
    assert pickle.loads(pickle.dumps(value)) is value


def test_public_missing_type_remains_an_annotation_alias() -> None:
    from pyrolyze.api import MISSING, MissingType

    assert MissingType is sentinel
    assert isinstance(MISSING, MissingType)
    assert repr(MISSING) == "MISSING"


def test_pyside_event_sentinel_preserves_identity() -> None:
    pytest.importorskip("PySide6.QtCore")
    from pyrolyze.pyrolyze_pyside6 import _NO_EVENT_PAYLOAD

    assert isinstance(_NO_EVENT_PAYLOAD, sentinel)
    assert copy.copy(_NO_EVENT_PAYLOAD) is _NO_EVENT_PAYLOAD
    assert pickle.loads(pickle.dumps(_NO_EVENT_PAYLOAD)) is _NO_EVENT_PAYLOAD
