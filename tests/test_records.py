from datetime import date, datetime

import pytest

from samu.records import PlayedGame, RecordScope, RecordTracker, best_scores, game_day


@pytest.mark.parametrize(
    ("moment", "expected_day"),
    [
        (datetime(2026, 11, 14, 4, 59), date(2026, 11, 13)),
        (datetime(2026, 11, 14, 5, 0), date(2026, 11, 14)),
        (datetime(2026, 11, 14, 23, 59), date(2026, 11, 14)),
        (datetime(2026, 11, 15, 0, 30), date(2026, 11, 14)),
    ],
)
def test_game_day_starts_at_five_in_the_morning(moment: datetime, expected_day: date):
    assert game_day(moment) == expected_day


GAMES = [
    PlayedGame("duo1", 10, datetime(2026, 11, 10, 20, 0)),
    PlayedGame("duo2", 15, datetime(2026, 11, 11, 20, 0)),
    PlayedGame("duo1", 4, datetime(2026, 11, 14, 2, 0)),
    PlayedGame("duo1", 6, datetime(2026, 11, 14, 6, 0)),
    PlayedGame("duo2", 8, datetime(2026, 11, 14, 7, 0)),
]


def test_best_scores_per_scope():
    bests = best_scores(GAMES, "duo1", now=datetime(2026, 11, 14, 21, 0))

    assert bests == {
        RecordScope.ALL_DUOS_EVER: 15,
        RecordScope.DUO_EVER: 10,
        RecordScope.ALL_DUOS_TODAY: 8,
        RecordScope.DUO_TODAY: 6,
    }


def test_best_scores_are_none_without_games():
    bests = best_scores([], "duo1", now=datetime(2026, 11, 14, 21, 0))

    assert set(bests.values()) == {None}


def test_tracker_reports_each_scope_once_and_the_most_prestigious_first():
    tracker = RecordTracker(
        {
            RecordScope.ALL_DUOS_EVER: 15,
            RecordScope.DUO_EVER: 10,
            RecordScope.ALL_DUOS_TODAY: 8,
            RecordScope.DUO_TODAY: 6,
        }
    )

    assert tracker.update(6) is None
    assert tracker.update(7) is RecordScope.DUO_TODAY
    assert tracker.update(8) is None
    assert tracker.update(9) is RecordScope.ALL_DUOS_TODAY
    assert tracker.update(16) is RecordScope.ALL_DUOS_EVER
    assert tracker.update(17) is None
    assert tracker.beaten == set(RecordScope)


def test_tracker_ignores_scopes_without_earlier_games():
    tracker = RecordTracker(
        {
            RecordScope.ALL_DUOS_EVER: 3,
            RecordScope.DUO_EVER: None,
            RecordScope.ALL_DUOS_TODAY: None,
            RecordScope.DUO_TODAY: None,
        }
    )

    assert tracker.update(1) is None
    assert tracker.update(4) is RecordScope.ALL_DUOS_EVER
    assert tracker.beaten == {RecordScope.ALL_DUOS_EVER}
