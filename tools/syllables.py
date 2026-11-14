"""Count syllables in English, German and Hungarian words, to check that hints are one syllable."""

import functools
import re

HUNGARIAN_VOWELS = set("aáeéiíoóöőuúüű")
# Longest first, so diphthongs and doubled vowels are matched as one syllable nucleus.
GERMAN_VOWEL_NUCLEUS = re.compile(r"äu|eu|ei|ai|au|ie|aa|ee|oo|[aeiouyäöü]")
ENGLISH_VOWEL_GROUP = re.compile(r"[aeiouy]+")
# English loanwords that German speakers pronounce as one syllable, though spelt with two
# vowel groups.
GERMAN_ONE_SYLLABLE_LOANWORDS = {
    "beat",
    "byte",
    "code",
    "couch",
    "date",
    "deal",
    "fake",
    "foul",
    "game",
    "hype",
    "like",
    "steak",
    "stream",
    "team",
    "tour",
}


@functools.cache
def _english_pronunciations() -> dict[str, list[list[str]]]:
    import cmudict

    return cmudict.dict()


def _english_syllables(word: str) -> int:
    pronunciations = _english_pronunciations().get(word)
    if pronunciations:
        return min(
            sum(phoneme[-1].isdigit() for phoneme in pronunciation)
            for pronunciation in pronunciations
        )

    syllables = len(ENGLISH_VOWEL_GROUP.findall(word))
    if word.endswith("e") and not word.endswith("le") and syllables > 1:
        syllables -= 1

    return max(1, syllables)


def syllable_count(word: str, language: str) -> int:
    word = word.casefold()
    if language == "hu":
        return sum(letter in HUNGARIAN_VOWELS for letter in word)

    if language == "de":
        if word in GERMAN_ONE_SYLLABLE_LOANWORDS:
            return 1

        # The u of "qu" is a consonant sound (quer, Qual).
        return len(GERMAN_VOWEL_NUCLEUS.findall(word.replace("qu", "kw")))

    return _english_syllables(word)


def is_one_syllable(word: str, language: str) -> bool:
    return word.replace("'", "").isalpha() and syllable_count(word, language) == 1
