import pytest

from samu.i18n import LANGUAGE_NAMES, TEXTS
from samu.words import load_words

WORDS_PER_LEVEL = 125


@pytest.mark.parametrize("language", list(LANGUAGE_NAMES))
def test_every_language_has_125_unique_single_words_per_level(language: str):
    words_by_level = load_words(language)
    all_words = [word for words in words_by_level.values() for word in words]

    assert sorted(words_by_level) == [1, 2, 3, 4]
    assert {level: len(words) for level, words in words_by_level.items()} == dict.fromkeys(
        range(1, 5), WORDS_PER_LEVEL
    )
    assert len(all_words) == 500

    duplicates = sorted({word for word in all_words if all_words.count(word) > 1})
    assert duplicates == []
    assert [word for word in all_words if not word.strip() or " " in word] == []


def test_every_ui_text_is_translated():
    untranslated = [
        key for key, translations in TEXTS.items() if set(translations) != set(LANGUAGE_NAMES)
    ]

    assert untranslated == []
