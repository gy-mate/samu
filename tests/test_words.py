import re
from collections import Counter

import pytest
from syllables import is_one_syllable

from samu.i18n import LANGUAGE_NAMES, TEXTS
from samu.words import load_words

WORDS_PER_LANGUAGE = 1000
WORDS_PER_LEVEL = 250
HINTS_PER_WORD = 3
OPTIONAL_PART = re.compile(r"\([^()]*\)")


@pytest.mark.parametrize("language", list(LANGUAGE_NAMES))
def test_every_language_has_1000_unique_words_in_four_equal_levels(language: str):
    words = load_words(language)
    texts = [word.text.casefold() for word in words]

    assert len(words) == WORDS_PER_LANGUAGE
    assert [text for text, count in Counter(texts).items() if count > 1] == []
    assert Counter(word.level for word in words) == dict.fromkeys(range(1, 5), WORDS_PER_LEVEL)
    assert [word.text for word in words if not word.text.strip() or " " in word.text] == []


@pytest.mark.parametrize("language", list(LANGUAGE_NAMES))
def test_every_word_has_three_one_syllable_hints(language: str):
    words_with_bad_hints = [
        word.text
        for word in load_words(language)
        if len(word.hints) != HINTS_PER_WORD
        or not all(is_one_syllable(hint, language) for hint in word.hints)
    ]

    assert words_with_bad_hints == []


@pytest.mark.parametrize("language", list(LANGUAGE_NAMES))
def test_variants_turn_back_into_the_word(language: str):
    bad_variants = [
        word.display
        for word in load_words(language)
        if word.display is not None
        and word.text
        not in (word.display.replace("(", "").replace(")", ""), OPTIONAL_PART.sub("", word.display))
    ]

    assert bad_variants == []


def test_every_ui_text_is_translated():
    untranslated = [
        key for key, translations in TEXTS.items() if set(translations) != set(LANGUAGE_NAMES)
    ]

    assert untranslated == []
