"""Vibration feedback through iOS's feedback generators and Android's haptic feedback.

It does nothing on the other platforms.
"""

import functools
from typing import Any

import toga

from samu import android

# UIImpactFeedbackStyle and UINotificationFeedbackType values.
LIGHT_IMPACT = 0
HEAVY_IMPACT = 2
SUCCESS = 0
WARNING = 1
ERROR = 2

# Android's HapticFeedbackConstants values. CONFIRM and REJECT need API level 30; older
# versions get the fallback given with them.
ANDROID_LONG_PRESS = 0
ANDROID_VIRTUAL_KEY = 1
ANDROID_CONFIRM = 16
ANDROID_REJECT = 17
ANDROID_CONFIRM_AND_REJECT_API_LEVEL = 30


def _is_ios() -> bool:
    return toga.platform.current_platform == "iOS"


def _is_android() -> bool:
    return toga.platform.current_platform == "android"


@functools.cache
def _impact_generator(style: int) -> Any:
    from rubicon.objc import ObjCClass

    return ObjCClass("UIImpactFeedbackGenerator").alloc().initWithStyle(style)


@functools.cache
def _notification_generator() -> Any:
    from rubicon.objc import ObjCClass

    return ObjCClass("UINotificationFeedbackGenerator").alloc().init()


@functools.cache
def _android_api_level() -> int:
    return android.java_class("android.os.Build$VERSION").SDK_INT


def _android_feedback(constant: int, fallback: int) -> None:
    if constant in (ANDROID_CONFIRM, ANDROID_REJECT) and (
        _android_api_level() < ANDROID_CONFIRM_AND_REJECT_API_LEVEL
    ):
        constant = fallback

    decor_view = android.current_activity().getWindow().getDecorView()
    decor_view.performHapticFeedback(constant)


def _impact(style: int) -> None:
    if _is_ios():
        _impact_generator(style).impactOccurred()
    elif _is_android():
        android_constant = ANDROID_LONG_PRESS if style == HEAVY_IMPACT else ANDROID_VIRTUAL_KEY
        _android_feedback(android_constant, fallback=android_constant)


def _notify(feedback_type: int) -> None:
    if _is_ios():
        _notification_generator().notificationOccurred(feedback_type)
    elif _is_android():
        if feedback_type == SUCCESS:
            _android_feedback(ANDROID_CONFIRM, fallback=ANDROID_VIRTUAL_KEY)
        elif feedback_type == ERROR:
            _android_feedback(ANDROID_REJECT, fallback=ANDROID_LONG_PRESS)
        else:
            _android_feedback(ANDROID_LONG_PRESS, fallback=ANDROID_LONG_PRESS)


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
