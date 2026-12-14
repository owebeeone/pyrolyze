from dataclasses import FrozenInstanceError

import pytest

from pyrolyze.api import MISSING
from pyrolyze.motion import (
    BackgroundMotion, ButtonMotion, Curve, LayoutMotion, Mode, Motion,
    MotionPolicy, MOTION_POLICY,
)


def test_only_explicit_user_policy_overrides_platform_reduction():
    default = MotionPolicy()
    assert default.effective_mode(True) == Mode.REDUCED
    override = default.with_defaults(follow_system=False)
    assert default.nested(override).effective_mode(True) == Mode.NORMAL
    assert override.with_defaults(layout=LayoutMotion()).effective_mode(True) == Mode.NORMAL
    assert default.with_defaults(mode=Mode.REDUCED).nested(override).effective_mode(True) == Mode.REDUCED
    assert override.with_defaults(mode=Mode.INSTANT).effective_mode(False) == Mode.INSTANT
    with pytest.raises(TypeError):
        default.with_defaults(follow_system=None)


def test_motion_defaults_and_restrictions():
    off = MOTION_POLICY.factory(None)
    assert off == MotionPolicy()
    assert off.resolve(LayoutMotion, MISSING) is None
    spring = LayoutMotion(curve=Curve.SPRING)
    base = off.with_defaults(layout=spring, mode=Mode.REDUCED)
    assert base.resolve(LayoutMotion, MISSING) is spring
    assert base.resolve(LayoutMotion, Motion.DEFAULT) == LayoutMotion(curve=Curve.EASE)
    assert base.resolve(LayoutMotion, Motion.OFF) is None
    assert base.resolve(ButtonMotion, Motion.DEFAULT) == ButtonMotion()
    assert base.resolve(BackgroundMotion, Motion.DEFAULT) == BackgroundMotion()
    assert base.nested(off).mode == Mode.REDUCED
    assert base.nested(off.with_defaults(mode=Mode.INSTANT)).mode == Mode.INSTANT
    with pytest.raises(FrozenInstanceError):
        base.layout = None
    for invalid in (None, ButtonMotion(), "ease"):
        with pytest.raises(TypeError):
            base.resolve(LayoutMotion, invalid)
        with pytest.raises(TypeError):
            off.with_defaults(layout=invalid)


def test_spatial_curve_interrupt_and_bounded_effects():
    x, v = Curve.SPRING.sample(0, 100, 0, 0.08, 0.42)
    assert 0 < x < 100 and v > 0
    assert Curve.SPRING.sample(x, 0, v, 0, 0.42) == pytest.approx((x, v))
    for curve in (Curve.SPRING, Curve.EASE):
        assert curve.sample(20, 80, 110, 1, 0.42) == (80, 0)
    with pytest.raises(ValueError):
        LayoutMotion(duration_ms=0)
