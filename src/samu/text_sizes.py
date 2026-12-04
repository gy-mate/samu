"""Font sizes, designed in iOS points, converted to what Toga needs on each platform.

Toga turns 1 pt into 1.33 sp on Android, so there the sizes are scaled back to keep the
iPhone's proportions.
"""

from typing import Any

import toga

ANDROID_SCALE = 0.75
# Without a font size a widget gets the platform's default: 17 pt on iOS, but a small 14 sp on
# Android. On Android, Samu's widgets get the iOS default instead.
IOS_DEFAULT_SIZE = 17


def is_android() -> bool:
    return toga.platform.current_platform == "android"


def toga_size(points: float) -> int:
    """The font size to give Toga for a size in iOS points; Toga only takes whole sizes."""
    return round(points * ANDROID_SCALE) if is_android() else round(points)


def default_font_style() -> dict[str, Any]:
    """Style for widgets without their own font size, so they match Samu's texts on Android."""
    return {"font_size": toga_size(IOS_DEFAULT_SIZE)} if is_android() else {}
