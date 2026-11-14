"""Word lists per language and difficulty, and a deck that never repeats a word in a game."""

import json
import random
from pathlib import Path

WORDS_DIRECTORY = Path(__file__).parent / "resources" / "words"

WordsByLevel = dict[int, list[str]]


def load_words(language: str) -> WordsByLevel:
    raw_levels = json.loads((WORDS_DIRECTORY / f"{language}.json").read_text(encoding="utf-8"))

    return {int(level): words for level, words in raw_levels.items()}


class WordDeck:
    """Draws words of a requested difficulty without repeating any until all are used."""

    def __init__(self, words_by_level: WordsByLevel, rng: random.Random | None = None):
        self._words_by_level = words_by_level
        self._rng = rng or random.Random()
        self._remaining: WordsByLevel = {}
        self._refill_all()

    def _refill_all(self) -> None:
        for level, words in self._words_by_level.items():
            shuffled_words = list(words)
            self._rng.shuffle(shuffled_words)
            self._remaining[level] = shuffled_words

    def _levels_nearest_first(self, level: int) -> list[int]:
        return sorted(self._remaining, key=lambda candidate: (abs(candidate - level), candidate))

    def draw(self, level: int) -> str:
        for candidate_level in self._levels_nearest_first(level):
            if self._remaining[candidate_level]:
                return self._remaining[candidate_level].pop()

        self._refill_all()
        return self.draw(level)
