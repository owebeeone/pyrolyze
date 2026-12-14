"""Desktop provider discovery must work without importing an actual toolkit."""

from importlib.metadata import EntryPoint
from types import ModuleType
from unittest.mock import patch

import pytest

from pyrolyze.desktop import load_desktop_backend


def test_external_provider_and_unknown_backend() -> None:
    provider = ModuleType("example.desktop")
    entry = EntryPoint(
        name="example", value=provider.__name__, group="pyrolyze.desktop"
    )
    with (
        patch.dict("sys.modules", {provider.__name__: provider}),
        patch("pyrolyze.desktop.entry_points", return_value=(entry,)) as entries,
    ):
        assert load_desktop_backend("example") is provider
        entries.assert_called_once_with(group="pyrolyze.desktop", name="example")
    with pytest.raises(ValueError):
        load_desktop_backend("../unknown")
