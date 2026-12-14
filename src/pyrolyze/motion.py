"""Immutable motion recipes. Backends own placement, frame clocks and input."""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, exp, sin
from typing import TYPE_CHECKING, ClassVar, TypeVar

from pyrolyze.api import MISSING, MissingType
from pyrolyze.runtime.app_context import AppContextKey, _NativePropKey
from pyrolyze.runtime.drip import Drip

if TYPE_CHECKING:
    from pyrolyze.backends.model import UiWidgetSpec


@dataclass(frozen=True, slots=True)
class Motion:
    enabled: bool
    DEFAULT: ClassVar[Motion]
    OFF: ClassVar[Motion]


Motion.DEFAULT = Motion(True)
Motion.OFF = Motion(False)


@dataclass(frozen=True, slots=True)
class Mode:
    spatial: bool
    effects: bool
    NORMAL: ClassVar[Mode]
    REDUCED: ClassVar[Mode]
    INSTANT: ClassVar[Mode]

    def restrict(self, other: Mode) -> Mode:
        if not self.effects or not other.effects:
            return Mode.INSTANT
        return Mode.NORMAL if self.spatial and other.spatial else Mode.REDUCED


Mode.NORMAL = Mode(True, True)
Mode.REDUCED = Mode(False, True)
Mode.INSTANT = Mode(False, False)


@dataclass(frozen=True, slots=True)
class Curve:
    spring: bool
    EASE: ClassVar[Curve]
    SPRING: ClassVar[Curve]

    def sample(self, start: float, end: float, speed: float, elapsed: float,
               duration: float) -> tuple[float, float]:
        """Position and velocity per second, with an exact finite endpoint."""
        if elapsed >= duration:
            return end, 0.0
        t = elapsed / duration
        a = start - end
        if not self.spring:
            return end + a * (1 - t)**3, -3 * a * (1 - t)**2 / duration
        b = (speed * duration + 7 * a) / 8
        c, s = cos(8 * t), sin(8 * t)
        decay = exp(-7 * t)
        offset = decay * (a * c + b * s)
        return end + offset, (8 * decay * (b * c - a * s) - 7 * offset) / duration


Curve.EASE = Curve(False)
Curve.SPRING = Curve(True)


def _duration(value: int) -> None:
    if type(value) is not int or value < 1:
        raise ValueError("duration_ms must be a positive integer")


@dataclass(frozen=True, slots=True)
class LayoutMotion:
    curve: Curve = Curve.EASE
    duration_ms: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.curve, Curve):
            raise TypeError("expected a Curve")
        if self.duration_ms is not None:
            _duration(self.duration_ms)

    @property
    def seconds(self) -> float:
        return (self.duration_ms or (420 if self.curve.spring else 180)) / 1000


@dataclass(frozen=True, slots=True)
class ButtonMotion:
    duration_ms: int = 100

    def __post_init__(self) -> None:
        _duration(self.duration_ms)


@dataclass(frozen=True, slots=True)
class BackgroundMotion:
    duration_ms: int = 180

    def __post_init__(self) -> None:
        _duration(self.duration_ms)


_Recipe = TypeVar("_Recipe", LayoutMotion, ButtonMotion, BackgroundMotion)


@dataclass(frozen=True, slots=True)
class MotionPolicy:
    mode: Mode = Mode.NORMAL
    layout: LayoutMotion | Motion = Motion.OFF
    button: ButtonMotion | Motion = Motion.OFF
    background: BackgroundMotion | Motion = Motion.OFF
    follow_system: bool = True

    def __post_init__(self) -> None:
        if type(self.follow_system) is not bool:
            raise TypeError("follow_system must be a boolean")
        if not isinstance(self.mode, Mode):
            raise TypeError("mode must be a Mode")
        for family, value in ((LayoutMotion, self.layout), (ButtonMotion, self.button),
                              (BackgroundMotion, self.background)):
            if not isinstance(value, (family, Motion)):
                raise TypeError(f"expected {family.__name__} or Motion")

    def effective_mode(self, reduced: bool) -> Mode:
        """Only an explicit user choice may opt out of the platform preference."""
        return self.mode.restrict(Mode.REDUCED) if self.follow_system and reduced else self.mode

    def with_defaults(self, *, mode: Mode | MissingType = MISSING,
                      follow_system: bool | MissingType = MISSING,
                      layout: LayoutMotion | Motion | MissingType = MISSING,
                      button: ButtonMotion | Motion | MissingType = MISSING,
                      background: BackgroundMotion | Motion | MissingType = MISSING) -> MotionPolicy:
        return MotionPolicy(
            self.mode if mode is MISSING else mode,
            self.layout if layout is MISSING else layout,
            self.button if button is MISSING else button,
            self.background if background is MISSING else background,
            self.follow_system if follow_system is MISSING else follow_system,
        )

    def nested(self, child: MotionPolicy) -> MotionPolicy:
        return child.with_defaults(mode=self.mode.restrict(child.mode))

    def resolve(self, family: type[_Recipe], local: object = MISSING) -> _Recipe | None:
        if local is MISSING:
            local = (self.layout if family is LayoutMotion else
                     self.button if family is ButtonMotion else self.background)
        if isinstance(local, Motion):
            return family() if local.enabled else None
        if not isinstance(local, family):
            raise TypeError(f"expected {family.__name__} or Motion")
        return local


@dataclass(frozen=True, slots=True)
class _Binding:
    """Live scope sources, outermost first. The host supplies the static baseline."""

    local: object
    sources: tuple[Drip[object], ...] = ()

    def policy(self, baseline: MotionPolicy) -> MotionPolicy:
        for source in self.sources:
            baseline = baseline.nested(_validate_policy(source.get()))
        return baseline


def _validate_motion(spec: UiWidgetSpec, value: object) -> None:
    """Check the generated recipe union before either renderer mounts a widget."""
    prop = spec.props.get("motion")
    if prop is None:
        raise TypeError(f"{spec.kind} does not support motion")
    if prop.annotation is not None and prop.annotation.value is not None:
        if not isinstance(value, prop.annotation.value):
            raise TypeError(f"{spec.kind}.motion expects {prop.annotation.expr}")


def _validate_policy(value: object) -> MotionPolicy:
    if not isinstance(value, MotionPolicy):
        raise TypeError("MOTION_POLICY requires a MotionPolicy")
    return value


MOTION_POLICY: AppContextKey[MotionPolicy] = _NativePropKey(
    "motion", lambda _: MotionPolicy(), prop_name="motion", validate=_validate_policy, bind=_Binding
)
