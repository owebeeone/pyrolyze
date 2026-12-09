from __future__ import annotations

import dataclasses

import pytest

from pyrolyze.backends.model import MountParamSpec, PropMode, TypeRef, UiPropSpec


@pytest.mark.parametrize(
    "make",
    [
        lambda **doc: UiPropSpec("min_width", TypeRef("float | None"), PropMode.CREATE_UPDATE, **doc),
        lambda **doc: MountParamSpec("stretch", TypeRef("int | None"), **doc),
    ],
)
def test_doc_is_optional_and_last(make) -> None:
    spec = make()
    assert spec.doc is None
    assert dataclasses.fields(spec)[-1].name == "doc"

    documented = make(doc="Only inside a row or column.")
    assert documented.doc == "Only inside a row or column."
    assert documented != spec


def test_existing_positional_construction_is_unchanged() -> None:
    prop = UiPropSpec("title", TypeRef("str"), PropMode.CREATE_UPDATE, None, None, "setTitle_")
    assert prop.setter_name == "setTitle_"
    assert prop.doc is None

    param = MountParamSpec("row", TypeRef("int"), True, "0")
    assert (param.keyed, param.default_repr, param.doc) == (True, "0", None)
