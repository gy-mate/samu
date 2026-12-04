import os
import sys
import tempfile
from pathlib import Path

import pytest


def pytest_import_mode() -> str:
    """pytest's import mode: importlib, except on Android.

    On Android, Chaquopy keeps the tests inside the APK, where the importlib mode can't load
    them by their path. There the default mode is used, after importing the real samu package,
    so that this module can't hide it once pytest puts tests/ on sys.path.
    """
    if not hasattr(sys, "getandroidapilevel"):
        return "importlib"

    import samu  # noqa: F401

    return "prepend"


def run_tests():
    project_path = Path(__file__).parent.parent
    os.chdir(project_path)

    # Determine any args to pass to pytest. If there aren't any,
    # default to running the whole test suite.
    args = sys.argv[1:]
    if len(args) == 0:
        args = ["tests"]

    returncode = pytest.main(
        [
            # Turn up verbosity
            "-vv",
            # Disable color
            "--color=no",
            # Overwrite the cache directory to somewhere writable
            "-o",
            f"cache_dir={tempfile.gettempdir()}/.pytest_cache",
            # The packaged app has no pyproject.toml; without this, this module would hide
            # the samu package, as tests/ isn't a package.
            f"--import-mode={pytest_import_mode()}",
            *args,
        ]
    )

    print(f">>>>>>>>>> EXIT {returncode} <<<<<<<<<<")


if __name__ == "__main__":
    run_tests()
