"""Vibration feedback through iOS's feedback generators; does nothing on other platforms."""

import functools
from typing import Any

import toga

# UIImpactFeedbackStyle and UINotificationFeedbackType values.
LIGHT_IMPACT = 0
HEAVY_IMPACT = 2
SUCCESS = 0
WARNING = 1
ERROR = 2


def _is_ios() -> bool:
    return toga.platform.current_platform == "iOS"


@functools.cache
def _impact_generator(style: int) -> Any:
    from rubicon.objc import ObjCClass

    return ObjCClass("UIImpactFeedbackGenerator").alloc().initWithStyle(style)


@functools.cache
def _notification_generator() -> Any:
    from rubicon.objc import ObjCClass

    return ObjCClass("UINotificationFeedbackGenerator").alloc().init()


def _impact(style: int) -> None:
    if _is_ios():
        _impact_generator(style).impactOccurred()


def _notify(feedback_type: int) -> None:
    if _is_ios():
        _notification_generator().notificationOccurred(feedback_type)


def tap() -> None:
    _impact(LIGHT_IMPACT)


def heavy() -> None:
    _impact(HEAVY_IMPACT)


def success() -> None:
    _notify(SUCCESS)


def warning() -> None:
    _notify(WARNING)


def error() -> None:
    _notify(ERROR)
