"""Access to the Android activity and Java classes, through Chaquopy; only usable on Android."""

from typing import Any

import toga
import toga.platform


def is_android_backend() -> bool:
    """Whether Samu runs with Toga's Android backend, not e.g. the tests' dummy one on Android."""
    return toga.platform.backend == "toga_android"


def current_activity() -> Any:
    """The running app's Android activity (toga-android's MainActivity)."""
    app = toga.App.app
    assert app is not None, "Samu isn't running"

    return app._impl.native


def java_class(name: str) -> Any:
    from java import jclass  # ty: ignore[import-not-found]

    return jclass(name)
