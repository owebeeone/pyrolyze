"""Equality used by every runtime change check.

User values reach dirty checks as state, memo and effect deps, call
arguments and UI props. Some types (arrays, dataframes, symbolic values)
return a non-bool from ``==`` whose truth value raises, and some raise from
``==`` itself. The runtime must treat those values as "changed" rather than
crash, and must still treat the same object as unchanged.
"""

from __future__ import annotations

from typing import Any


def values_equal(previous: Any, current: Any) -> bool:
    """Return whether ``current`` is unchanged from ``previous``.

    Identity wins first. Tuples and lists of the same type and length, and
    dicts with the same keys, compare item by item so that an unchanged item
    of an array-like type does not make the whole container look changed.
    Otherwise the result is ``bool(previous == current)``; if that comparison
    or its truth value raises, the values count as changed.
    """
    if previous is current:
        return True
    previous_type = type(previous)
    if previous_type is type(current):
        if previous_type is tuple or previous_type is list:
            return len(previous) == len(current) and all(
                values_equal(old, new) for old, new in zip(previous, current)
            )
        if previous_type is dict:
            return previous.keys() == current.keys() and all(
                values_equal(previous[key], current[key]) for key in previous
            )
    try:
        return bool(previous == current)
    except Exception:
        return False


def values_changed(previous: Any, current: Any) -> bool:
    """Return ``not values_equal(previous, current)``."""
    return not values_equal(previous, current)


__all__ = ["values_changed", "values_equal"]
