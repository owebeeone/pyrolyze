"""RT-16: environment-driven trace configuration tolerates bad input."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

from pyrolyze.runtime import (
    TraceChannel,
    configure_trace,
    configure_trace_from_env,
    reset_trace,
    trace_enabled,
)


@pytest.fixture(autouse=True)
def _reset_trace_state() -> None:
    reset_trace()
    yield
    reset_trace()


def test_unknown_env_channel_is_ignored_with_warning() -> None:
    with pytest.warns(RuntimeWarning, match="bogus"):
        enabled = configure_trace_from_env({"PYROLYZE_TRACE": "flush, bogus"})

    assert enabled == frozenset({TraceChannel.FLUSH})
    assert trace_enabled(TraceChannel.FLUSH) is True


def test_empty_env_mapping_does_not_read_os_environ(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYROLYZE_TRACE", "flush")

    enabled = configure_trace_from_env({})

    assert enabled == frozenset()
    assert trace_enabled(TraceChannel.FLUSH) is False


def test_none_env_reads_os_environ(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYROLYZE_TRACE", "reconcile")

    assert configure_trace_from_env() == frozenset({TraceChannel.RECONCILE})


def test_programmatic_unknown_channel_still_raises() -> None:
    with pytest.raises(ValueError):
        configure_trace(enabled={"bogus"})


def test_import_with_unknown_env_channel_does_not_fail() -> None:
    env = dict(os.environ)
    env["PYROLYZE_TRACE"] = "1"
    result = subprocess.run(
        [sys.executable, "-c", "import pyrolyze.runtime"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "PYROLYZE_TRACE" in result.stderr
    assert "'1'" in result.stderr
