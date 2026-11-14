"""High scores: all-time and daily (05:00–05:00 local time), per duo and across all duos."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import Enum

DAY_STARTS_AT_HOUR = 5


class RecordScope(Enum):
    """Ordered from the most to the least prestigious."""

    ALL_DUOS_EVER = "all_duos_ever"
    DUO_EVER = "duo_ever"
    ALL_DUOS_TODAY = "all_duos_today"
    DUO_TODAY = "duo_today"


@dataclass(frozen=True)
class PlayedGame:
    profile_id: str
    score: float
    finished_at: datetime


def game_day(moment: datetime) -> date:
    """The day a moment belongs to, where days start at 05:00 local time."""
    if moment.tzinfo is not None:
        moment = moment.astimezone()

    return (moment - timedelta(hours=DAY_STARTS_AT_HOUR)).date()


def _best(scores: Iterable[float]) -> float | None:
    return max(scores, default=None)


def best_scores(
    games: Iterable[PlayedGame], profile_id: str, now: datetime
) -> dict[RecordScope, float | None]:
    """The best score in every scope, or None where no game has been played yet."""
    games = list(games)
    today = game_day(now)
    games_today = [game for game in games if game_day(game.finished_at) == today]

    return {
        RecordScope.ALL_DUOS_EVER: _best(game.score for game in games),
        RecordScope.DUO_EVER: _best(game.score for game in games if game.profile_id == profile_id),
        RecordScope.ALL_DUOS_TODAY: _best(game.score for game in games_today),
        RecordScope.DUO_TODAY: _best(
            game.score for game in games_today if game.profile_id == profile_id
        ),
    }


class RecordTracker:
    """Notices, during a game, the moment the score beats an earlier best for the first time."""

    def __init__(self, previous_bests: dict[RecordScope, float | None]):
        self._previous_bests = previous_bests
        self.beaten: set[RecordScope] = set()

    def update(self, score: float) -> RecordScope | None:
        """Return the most prestigious scope newly beaten by this score, if any."""
        newly_beaten = [
            scope
            for scope, best in self._previous_bests.items()
            if best is not None and score > best and scope not in self.beaten
        ]
        self.beaten.update(newly_beaten)

        for scope in RecordScope:
            if scope in newly_beaten:
                return scope

        return None
