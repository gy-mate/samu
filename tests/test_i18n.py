import pytest

from samu import i18n


def test_windows_language_ids_map_to_language_codes():
    hungarian_hungary = 0x040E
    german_austria = 0x0C07

    assert i18n.windows_language_code(hungarian_hungary) == "hu_HU"
    assert i18n.windows_language_code(german_austria) == "de_AT"
    assert i18n.windows_language_code(0) == ""


def test_linux_languages_come_from_language_then_the_locale(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("LANGUAGE", "fr_FR:hu")
    monkeypatch.setenv("LANG", "de_DE.UTF-8")
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.delenv("LC_MESSAGES", raising=False)

    assert i18n._posix_language_codes()[:3] == ["fr_FR", "hu", "de_DE.UTF-8"]


def test_the_first_language_samu_speaks_is_chosen(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(i18n, "_preferred_language_codes", lambda: ["fr-FR", "hu_HU", "en"])

    assert i18n.detect_language() == "hu"
