"""Word lists per language, and a deck that only repeats a word once a duo has seen them all."""

import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

WORDS_DIRECTORY = Path(__file__).parent / "resources" / "words"


@dataclass(frozen=True)
class Word:
    text: str
    level: int
    hints: tuple[str, ...] = ()
    display: str | None = None

    @property
    def shown(self) -> str:
        """The word as displayed, with an optional part in parentheses, e.g. "gulyás(leves)"."""
        return self.display or self.text


def load_words(language: str) -> list[Word]:
    raw_words = json.loads((WORDS_DIRECTORY / f"{language}.json").read_text(encoding="utf-8"))

    return [
        Word(
            text=raw["word"],
            level=raw["level"],
            hints=tuple(raw["hints"]),
            display=raw.get("display"),
        )
        for raw in raw_words
    ]


class WordDeck:
    """Draws words of a requested difficulty that the duo hasn't seen yet.

    `used` holds the texts of the words already shown to the duo; it's updated on every draw,
    and emptied once every word has been used, so the cycle starts over.
    """

    def __init__(
        self,
        words: list[Word],
        used: set[str],
        on_draw: Callable[[Word], None] | None = None,
        rng: random.Random | None = None,
    ):
        self._words = words
        self._used = used
        self._on_draw = on_draw
        self._rng = rng or random.Random()
        self._remaining: dict[int, list[Word]] = {}
        self._refill()

    def _refill(self) -> None:
        self._remaining = {}
        for word in self._words:
            if word.text not in self._used:
                self._remaining.setdefault(word.level, []).append(word)

        for level_words in self._remaining.values():
            self._rng.shuffle(level_words)

    def _levels_nearest_first(self, level: int) -> list[int]:
        return sorted(self._remaining, key=lambda candidate: (abs(candidate - level), candidate))

    def draw(self, level: int) -> Word:
        for candidate_level in self._levels_nearest_first(level):
            if self._remaining[candidate_level]:
                word = self._remaining[candidate_level].pop()
                self._used.add(word.text)
                if self._on_draw is not None:
                    self._on_draw(word)

                return word

        self._used.clear()
        self._refill()
        return self.draw(level)
