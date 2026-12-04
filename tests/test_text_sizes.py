import pytest

from samu import text_sizes


def test_sizes_stay_as_designed_off_android():
    assert text_sizes.toga_size(15) == 15
    assert text_sizes.default_font_style() == {}


def test_android_sizes_keep_the_iphones_proportions(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(text_sizes, "is_android", lambda: True)

    assert text_sizes.toga_size(40) == 30
    assert text_sizes.toga_size(15) == 11
    assert text_sizes.default_font_style() == {"font_size": 13}
