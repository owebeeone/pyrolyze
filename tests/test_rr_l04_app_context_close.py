"""RT-16: AppContextStore.close_all runs every closer before reporting errors."""

from __future__ import annotations

from typing import Callable

import pytest

from pyrolyze.runtime import AppContextKey, AppContextStore


def _key(name: str, close: Callable[[str], None]) -> AppContextKey[str]:
    return AppContextKey(name, factory=lambda _host: name, close=close)


def test_single_failing_closer_does_not_stop_the_others() -> None:
    log: list[str] = []
    error = ValueError("middle failed")

    def fail(value: str) -> None:
        log.append(value)
        raise error

    store = AppContextStore()
    for key in (_key("a", log.append), _key("b", fail), _key("c", log.append)):
        store.get(key)

    with pytest.raises(ValueError) as caught:
        store.close_all()

    assert caught.value is error
    assert log == ["c", "b", "a"]

    # The store is closed after the failed close; a second call is a no-op.
    store.close_all()
    assert log == ["c", "b", "a"]
    with pytest.raises(RuntimeError, match="closed"):
        store.get(_key("d", log.append))


def test_multiple_failing_closers_raise_exception_group_in_close_order() -> None:
    log: list[str] = []
    first_error = ValueError("c failed")
    second_error = KeyError("a failed")

    def fail_with(error: Exception) -> Callable[[str], None]:
        def close(value: str) -> None:
            log.append(value)
            raise error

        return close

    store = AppContextStore()
    for key in (
        _key("a", fail_with(second_error)),
        _key("b", log.append),
        _key("c", fail_with(first_error)),
    ):
        store.get(key)

    with pytest.raises(ExceptionGroup) as caught:
        store.close_all()

    assert list(caught.value.exceptions) == [first_error, second_error]
    assert log == ["c", "b", "a"]
