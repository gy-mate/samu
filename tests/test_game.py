import random

import pytest

from samu.game import GAME_SECONDS, GameClock, GameState, words_in_round
from samu.words import Word, WordDeck


class FakeTime:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def make_words(per_level: int) -> list[Word]:
    return [
        Word(f"word{level}-{index}", level, hints=("a", "b", "c"))
        for level in range(1, 5)
        for index in range(per_level)
    ]


def make_game(duration_seconds: float = 300) -> GameState:
    deck = WordDeck(make_words(per_level=5), used=set())
    return GameState(player_names=("Anna", "Béla"), deck=deck, clock=GameClock(duration_seconds))


def test_an_overtime_guess_is_worth_half_a_point_and_stops_the_clock():
    game = make_game()
    game.clock.resume()
    game.draw_word()
    game.got_it()

    game.start_overtime()
    assert not game.clock.is_running
    game.got_it()
    assert game.score == 1.5


def test_skipping_in_overtime_costs_no_points():
    game = make_game()
    game.got_it()
    game.start_overtime()
    game.skip()

    assert game.score == 1


def test_every_game_lasts_six_minutes():
    assert GAME_SECONDS == 6 * 60


def test_round_sizes_are_2_then_4_then_growing_by_one():
    assert [words_in_round(round_index) for round_index in range(6)] == [2, 4, 5, 6, 7, 8]


def test_players_alternate_and_both_get_the_same_quota_per_round():
    game = make_game()
    turns = []
    for _ in range(6):
        turns.append((game.describer, game.guesser, game.turn_quota))
        game.next_turn()

    assert turns == [
        ("Anna", "Béla", 2),
        ("Béla", "Anna", 2),
        ("Anna", "Béla", 4),
        ("Béla", "Anna", 4),
        ("Anna", "Béla", 5),
        ("Béla", "Anna", 5),
    ]


def test_guess_uses_one_and_skip_uses_half_of_the_quota():
    game = make_game()
    game.skip()
    assert game.left_in_turn == 1.5
    assert not game.is_turn_over

    game.got_it()
    assert game.left_in_turn == 0.5
    assert not game.is_turn_over

    game.skip()
    assert game.is_turn_over


def test_four_skips_end_a_two_word_turn():
    game = make_game()
    for _ in range(3):
        game.skip()
        assert not game.is_turn_over

    game.skip()
    assert game.is_turn_over


def test_scoring_and_penalty_do_not_use_the_quota():
    game = make_game()
    game.got_it()
    game.got_it()
    game.penalty()

    assert game.score == 1
    assert game.used_in_turn == 2
    assert (game.stats.guessed, game.stats.penalties) == (2, 1)


def test_score_never_goes_below_zero():
    game = make_game()
    game.got_it()
    game.penalty()
    game.penalty()

    assert game.score == 0
    assert game.stats.penalties == 2


def test_words_left_is_a_whole_number_rounded_up():
    game = make_game()
    game.next_turn()
    game.next_turn()
    assert game.words_left_in_turn == 4

    game.skip()
    assert game.words_left_in_turn == 4, "3½ left still means up to 4 more words"

    game.got_it()
    game.got_it()
    game.got_it()
    assert game.left_in_turn == 0.5
    assert game.words_left_in_turn == 1


def test_difficulty_starts_normal_and_stays_within_bounds():
    game = make_game()
    assert game.difficulty == 2

    for _ in range(5):
        game.got_it(difficulty_change=+1)
    assert game.difficulty == 4

    for _ in range(5):
        game.skip(difficulty_change=-1)
    assert game.difficulty == 1

    game.got_it(difficulty_change=-1)
    assert game.difficulty == 1


def test_skipping_keeps_the_level_unless_a_change_is_chosen():
    game = make_game()
    game.skip()
    assert game.difficulty == 2

    game.skip(difficulty_change=+1)
    assert game.difficulty == 3


def test_next_turn_resets_the_used_quota():
    game = make_game()
    game.got_it()
    game.got_it()
    game.next_turn()

    assert game.used_in_turn == 0
    assert game.left_in_turn == 2


def test_clock_only_counts_down_while_running():
    fake_time = FakeTime()
    clock = GameClock(60, now=fake_time)
    fake_time.now = 10
    assert clock.remaining() == 60

    clock.resume()
    fake_time.now = 25
    assert clock.remaining() == 45

    clock.pause()
    fake_time.now = 100
    assert clock.remaining() == 45

    clock.resume()
    fake_time.now = 150
    assert clock.remaining() == 0
    assert clock.is_over


@pytest.mark.parametrize("level", [1, 2, 3, 4])
def test_deck_draws_requested_level_without_repeats(level: int):
    words = make_words(per_level=3)
    deck = WordDeck(words, used=set(), rng=random.Random(1))

    drawn = sorted(deck.draw(level).text for _ in range(3))
    assert drawn == sorted(word.text for word in words if word.level == level)


def test_deck_falls_back_to_nearest_level_then_starts_over():
    words = [Word("easy", 1), Word("normal", 2), Word("hard", 4)]
    used: set[str] = set()
    deck = WordDeck(words, used=used, rng=random.Random(1))

    assert [deck.draw(2).text for _ in range(3)] == ["normal", "easy", "hard"]
    assert used == {"easy", "normal", "hard"}

    assert deck.draw(2).text == "normal"
    assert used == {"normal"}, "once every word was used, the memory starts over"


def test_deck_skips_words_the_duo_has_already_seen_and_reports_each_draw():
    words = make_words(per_level=2)
    seen_before = {word.text for word in words if word.level == 1}
    used = set(seen_before)
    reported: list[str] = []
    deck = WordDeck(words, used=used, on_draw=lambda word: reported.append(word.text))

    drawn = deck.draw(1)

    assert drawn.text not in seen_before
    assert drawn.level == 2, "the nearest level with unseen words"
    assert reported == [drawn.text]
    assert drawn.text in used


def test_word_shows_its_variant_when_it_has_one():
    assert Word("gulyás", 2, display="gulyás(leves)").shown == "gulyás(leves)"
    assert Word("kutya", 1).shown == "kutya"


def test_hint_costs_half_a_point_once_per_word_and_never_goes_below_zero():
    game = make_game()
    game.draw_word()
    game.got_it()
    game.use_hint()
    game.use_hint()
    assert game.score == 0.5
    assert game.stats.hints == 1

    game.use_hint()
    assert game.score == 0.5, "only one hint per word"

    game.draw_word()
    assert not game.is_hint_shown
    game.use_hint()
    game.draw_word()
    game.use_hint()
    assert game.score == 0
    assert game.stats.hints == 3
