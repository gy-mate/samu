"""Game rules of Samu, free of any UI code so they can be unit-tested."""

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from samu.words import Word, WordDeck

# Every game lasts the same, so that all scores can be compared.
GAME_SECONDS = 6 * 60

MIN_DIFFICULTY = 1
MAX_DIFFICULTY = 4
NORMAL_DIFFICULTY = 2

GUESS_COST = 1.0
SKIP_COST = 0.5
HINT_COST = 0.5
# The word on screen when the time runs out may still be guessed, for half a point.
OVERTIME_GUESS_POINTS = 0.5


def words_in_round(round_index: int) -> int:
    """How many words each player gets in the given (0-based) round: 2, 4, 5, 6, 7…"""
    if round_index == 0:
        return 2

    return round_index + 3


def clamp_difficulty(level: int) -> int:
    return max(MIN_DIFFICULTY, min(MAX_DIFFICULTY, level))


class GameClock:
    """A countdown that can be paused, measured with a monotonic time source."""

    def __init__(self, duration_seconds: float, now: Callable[[], float] = time.monotonic):
        self._now = now
        self._remaining_at_last_pause = duration_seconds
        self._resumed_at: float | None = None

    @property
    def is_running(self) -> bool:
        return self._resumed_at is not None

    def resume(self) -> None:
        if self._resumed_at is None:
            self._resumed_at = self._now()

    def pause(self) -> None:
        if self._resumed_at is not None:
            self._remaining_at_last_pause = self.remaining()
            self._resumed_at = None

    def remaining(self) -> float:
        if self._resumed_at is None:
            return max(0.0, self._remaining_at_last_pause)

        elapsed_since_resume = self._now() - self._resumed_at
        return max(0.0, self._remaining_at_last_pause - elapsed_since_resume)

    @property
    def is_over(self) -> bool:
        return self.remaining() <= 0


@dataclass
class GameStats:
    guessed: int = 0
    skipped: int = 0
    penalties: int = 0
    hints: int = 0


@dataclass
class GameState:
    """One game of a duo: the shared score, the turn order and the word on screen."""

    player_names: tuple[str, str]
    deck: WordDeck
    clock: GameClock
    score: float = 0
    difficulty: int = NORMAL_DIFFICULTY
    turn_index: int = 0
    used_in_turn: float = 0.0
    current_word: Word | None = None
    is_hint_shown: bool = False
    is_overtime: bool = False
    stats: GameStats = field(default_factory=GameStats)

    @property
    def round_index(self) -> int:
        return self.turn_index // 2

    @property
    def describer_index(self) -> int:
        return self.turn_index % 2

    @property
    def describer(self) -> str:
        return self.player_names[self.describer_index]

    @property
    def guesser(self) -> str:
        return self.player_names[1 - self.describer_index]

    @property
    def turn_quota(self) -> int:
        return words_in_round(self.round_index)

    @property
    def left_in_turn(self) -> float:
        return max(0.0, self.turn_quota - self.used_in_turn)

    @property
    def words_left_in_turn(self) -> int:
        """At most how many more words this turn shows; a half left still gets a word."""
        return math.ceil(self.left_in_turn)

    @property
    def is_turn_over(self) -> bool:
        return self.used_in_turn >= self.turn_quota

    def draw_word(self) -> Word:
        self.current_word = self.deck.draw(self.difficulty)
        self.is_hint_shown = False
        return self.current_word

    def use_hint(self) -> None:
        """Show the current word's hints, once per word, for half a point."""
        if self.is_hint_shown:
            return

        self.is_hint_shown = True
        self.score = max(0, self.score - HINT_COST)
        self.stats.hints += 1

    def start_overtime(self) -> None:
        """The time is up, but the word on screen may still be finished for half a point."""
        self.is_overtime = True
        self.clock.pause()

    def got_it(self, difficulty_change: int = 0) -> None:
        """The guesser found the word; optionally make the next word harder or easier."""
        self.score += OVERTIME_GUESS_POINTS if self.is_overtime else 1
        self.stats.guessed += 1
        self.difficulty = clamp_difficulty(self.difficulty + difficulty_change)
        self.used_in_turn += GUESS_COST

    def skip(self, difficulty_change: int = 0) -> None:
        """Give up on the word; optionally make the next word harder or easier."""
        self.stats.skipped += 1
        self.difficulty = clamp_difficulty(self.difficulty + difficulty_change)
        self.used_in_turn += SKIP_COST

    def penalty(self) -> None:
        """The describer used a word of more than one syllable; the score never goes below 0."""
        self.score = max(0, self.score - 1)
        self.stats.penalties += 1

    def next_turn(self) -> None:
        self.turn_index += 1
        self.used_in_turn = 0.0
