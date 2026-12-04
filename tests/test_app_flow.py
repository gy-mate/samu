"""Plays whole games through the real UI handlers, on Toga's headless dummy backend."""

import asyncio
import os
from pathlib import Path

import pytest

os.environ["TOGA_BACKEND"] = "toga_dummy"

# toga-dummy needs Pillow, which has no build for Android yet.
pytest.importorskip("PIL", reason="toga-dummy needs Pillow, which this platform lacks")

import toga
import toga_dummy.paths

from samu.app import (
    CLOCK_REFRESH_SECONDS,
    PHONE_TEXT_WIDTH,
    Samu,
    text_width,
    wrap_to_phone_width,
)
from samu.game import GameClock
from samu.records import RecordScope


@pytest.fixture
def data_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(toga_dummy.paths.Paths, "get_data_path", lambda self: tmp_path)
    return tmp_path


def run(scenario) -> None:
    async def main() -> None:
        app = Samu(formal_name="Samu", app_id="hu.gy-mate.samu")
        await scenario(app)

    asyncio.run(main())


def pressed_button() -> toga.Button:
    return toga.Button("pressed")


async def let_animations_draw() -> None:
    await asyncio.sleep(0.1)


def create_duo(app: Samu, player_a: str, player_b: str) -> None:
    """Create a duo through the form on the Settings page (skipping the first-launch welcome)."""
    app.show_settings()
    app.player_a_input.value = player_a
    app.player_b_input.value = player_b
    app.on_create_duo(app.player_a_input)


def shown_page(app: Samu) -> toga.Widget:
    content = app.window.content
    if isinstance(content, toga.ScrollContainer):
        assert content.content is not None
        return content.content

    assert content is not None
    return content


def texts_on(page: toga.Widget) -> list[str]:
    """The texts of the page's labels and buttons (line breaks undone), nested boxes included."""
    found = []
    for child in page.children:
        if isinstance(child, (toga.Label, toga.Button)):
            found.append(child.text.replace("\n", " "))
        found.extend(texts_on(child))

    return found


def test_first_launch_asks_for_names_then_gives_each_player_a_practice_word(
    data_directory: Path,
):
    async def scenario(app: Samu) -> None:
        welcome = shown_page(app)
        assert app.t("welcome_title") in texts_on(welcome)

        name_inputs = [child for child in welcome.children if isinstance(child, toga.TextInput)]
        name_inputs[0].value = "Anna"
        name_inputs[1].value = "Béla"
        start_button = next(
            child
            for child in welcome.children
            if isinstance(child, toga.Button) and child.text == app.t("start_tutorial")
        )
        start_button.on_press()

        assert app.is_tutorial and app.profile is not None
        game = app.game
        assert game is not None and game.describer == "Anna"
        app.on_ready(pressed_button())
        assert game.current_word is not None and game.current_word.level == 1
        assert not game.clock.is_running, "the practice round has no clock"
        assert app.t("tutorial_title") in texts_on(shown_page(app))

        app.on_penalty(pressed_button())
        app.on_hint(pressed_button())
        app.on_got_it(pressed_button())
        assert game.describer == "Béla"

        app.on_ready(pressed_button())
        app.on_skip(pressed_button())
        assert not app.is_tutorial and app.game is None
        assert app.t("tutorial_done_title") in texts_on(shown_page(app))
        assert app.storage.data.games == [], "the practice round isn't saved"
        assert len(app.profile.used_words_in(app.language)) == 2

    run(scenario)


def test_pausing_stops_the_clock_and_hides_the_word_until_resumed(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.on_start()
        app.on_ready(pressed_button())
        game = app.game
        assert game is not None and game.current_word is not None

        app.on_pause(pressed_button())
        assert not game.clock.is_running
        assert not app.is_game_screen_shown
        assert game.current_word.shown not in texts_on(shown_page(app))

        app.on_resume(pressed_button())
        assert game.clock.is_running and app.is_game_screen_shown

    run(scenario)


def test_turning_the_phone_switches_the_game_screen_between_one_and_two_columns(
    data_directory: Path,
):
    async def scenario(app: Samu) -> None:
        app.window.size = (393, 852)
        create_duo(app, "Anna", "Béla")
        app.on_start()
        app.on_ready(pressed_button())
        assert shown_page(app).style.direction == "column"

        app.window.size = (852, 393)
        app.on_window_resized(app.window)
        landscape_screen = shown_page(app)
        assert landscape_screen.style.direction == "row"
        assert len(landscape_screen.children) == 2
        assert app.is_game_screen_shown, "still the same word, just laid out side by side"

        app.window.size = (393, 852)
        app.on_window_resized(app.window)
        assert shown_page(app).style.direction == "column"

    run(scenario)


def test_new_duos_are_created_on_the_settings_page_not_the_menu(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        assert app.t("new_duo") in texts_on(shown_page(app)), "still on Settings"
        assert app.profile is not None and app.profile.duo_name == "Anna & Béla"

        app.show_menu()
        assert app.t("new_duo") not in texts_on(shown_page(app))

    run(scenario)


def test_the_difficulty_choice_applies_to_one_guess_then_resets(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.on_start()
        app.on_ready(pressed_button())
        game = app.game
        assert game is not None and game.difficulty == 2

        app.difficulty_choice_handler(+1)(pressed_button())
        assert app.difficulty_choice_buttons[+1].text.startswith("◉")
        assert app.difficulty_choice_buttons[0].text.startswith("○")

        app.on_got_it(pressed_button())
        assert game.difficulty == 3
        assert app.next_difficulty_change == 0
        assert app.difficulty_choice_buttons[0].text.startswith("◉"), "back to 'same'"

        app.on_skip(pressed_button())
        assert game.difficulty == 3, "with 'same' chosen, skipping keeps the level"

        app.difficulty_choice_handler(-1)(pressed_button())
        app.on_skip(pressed_button())
        assert game.difficulty == 2, "the choice applies to skipping too"
        assert app.next_difficulty_change == 0

    run(scenario)


def test_leaving_the_app_pauses_a_running_game(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.on_start()
        app.on_ready(pressed_button())
        assert app.game is not None

        app.on_window_hidden(app.window)
        assert not app.game.clock.is_running
        assert app.t("paused") in texts_on(shown_page(app))

    run(scenario)


def test_a_duo_doesnt_see_the_same_word_again_after_a_restart(data_directory: Path):
    first_game_words: set[str] = set()

    async def first_launch(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.on_start()
        app.on_ready(pressed_button())
        app.on_skip(pressed_button())
        app.on_skip(pressed_button())
        assert app.profile is not None
        first_game_words.update(app.profile.used_words_in(app.language))
        app.on_end_game(pressed_button())

    async def second_launch(app: Samu) -> None:
        assert app.profile is not None
        assert app.profile.used_words_in(app.language) == first_game_words
        app.on_start()
        app.on_ready(pressed_button())
        assert app.game is not None and app.game.current_word is not None
        assert app.game.current_word.text not in first_game_words

    run(first_launch)
    assert len(first_game_words) == 3
    run(second_launch)


def test_a_whole_game_with_handovers_records_and_saving(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        assert app.profile is not None and app.profile.duo_name == "Anna & Béla"

        app.on_start()
        game = app.game
        assert game is not None
        assert not game.clock.is_running, "the clock must wait for the first player"
        await let_animations_draw()

        app.on_ready(pressed_button())
        assert app.is_game_screen_shown and game.clock.is_running
        assert game.current_word

        app.on_got_it(pressed_button())
        app.on_skip(pressed_button())
        assert app.is_game_screen_shown and game.left_in_turn == 0.5

        app.difficulty_choice_handler(+1)(pressed_button())
        app.on_got_it(pressed_button())
        assert game.describer == "Béla" and not app.is_game_screen_shown
        assert not game.clock.is_running, "the clock pauses during the handover by default"
        await let_animations_draw()

        app.on_ready(pressed_button())
        app.on_penalty(pressed_button())
        assert game.score == 1
        app.on_end_game(pressed_button())

        assert app.game is None
        assert [saved.score for saved in app.storage.data.games] == [1]
        assert (data_directory / "samu.json").exists()

        app.show_menu()
        app.on_start()
        second_game = app.game
        assert second_game is not None
        assert second_game.describer == "Béla", "the other player starts the next game"
        app.on_ready(pressed_button())
        app.on_got_it(pressed_button())
        app.on_got_it(pressed_button())
        assert app.record_tracker is not None
        assert app.record_tracker.beaten == set(RecordScope)
        assert second_game.describer == "Anna", "a record doesn't interrupt the game"
        assert not app.is_game_screen_shown, "it's the handover to Anna"

        app.on_end_game(pressed_button())
        assert app.finished_game is not None
        assert app.finished_game.beaten_scopes == list(RecordScope)
        assert app.animation is not None, "the records are celebrated at the end"
        game_over_texts = texts_on(shown_page(app))
        shown_records = [
            scope for scope in RecordScope if app.t(f"record_{scope.value}") in game_over_texts
        ]
        assert shown_records == [RecordScope.ALL_DUOS_EVER], "only the rarest record is shown"
        assert not any("🏆" in text for text in game_over_texts)
        await let_animations_draw()

    run(scenario)


def test_starter_alternates_between_games_and_survives_a_restart(data_directory: Path):
    starters: list[str] = []

    async def play_one_game(app: Samu) -> None:
        if app.profile is None:
            create_duo(app, "Anna", "Béla")

        app.on_start()
        assert app.game is not None
        starters.append(app.game.describer)
        app.on_end_game(pressed_button())

    for _ in range(3):
        run(play_one_game)

    assert starters == ["Anna", "Béla", "Anna"]


def test_score_shown_never_goes_below_zero(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.on_start()
        app.on_ready(pressed_button())
        app.on_penalty(pressed_button())

        assert app.game is not None and app.game.score == 0
        assert app.game_screen_widgets["score"].text.endswith(": 0")

    run(scenario)


def test_the_finished_result_can_be_deleted_after_confirming(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.on_start()
        app.on_ready(pressed_button())
        app.on_got_it(pressed_button())
        app.on_end_game(pressed_button())
        assert len(app.storage.data.games) == 1

        app.window._impl.dialog_responses = {"ConfirmDialog": [False, True]}
        await app.on_delete_finished_game(pressed_button())
        assert len(app.storage.data.games) == 1, "cancelling keeps the result"

        await app.on_delete_finished_game(pressed_button())
        assert app.storage.data.games == []
        assert app.finished_game is None

        scroller = app.window.content
        assert isinstance(scroller, toga.ScrollContainer) and scroller.content is not None
        title = scroller.content.children[0]
        assert isinstance(title, toga.Label) and title.text == "Samu", "back on the main menu"

    run(scenario)


def play_and_end_a_game(app: Samu) -> None:
    app.on_start()
    app.on_ready(pressed_button())
    app.on_end_game(pressed_button())


def test_the_menu_deletes_the_selected_duos_last_result(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        anna_and_bela = app.profile
        assert anna_and_bela is not None
        play_and_end_a_game(app)
        play_and_end_a_game(app)
        first_game, second_game = app.storage.data.games

        app.show_menu()
        create_duo(app, "Csaba", "Dóra")
        play_and_end_a_game(app)
        other_duos_game = app.storage.data.games[-1]

        app.storage.data.settings.last_profile_id = anna_and_bela.id
        app.show_menu()
        app.window._impl.dialog_responses = {"ConfirmDialog": [True]}
        await app.on_delete_last_game_from_menu(pressed_button())

        assert app.storage.data.games == [first_game, other_duos_game]
        assert second_game not in app.storage.data.games

    run(scenario)


def test_long_words_get_a_smaller_font_than_short_ones(data_directory: Path):
    async def scenario(app: Samu) -> None:
        short_word_size = app.word_font_size("ló")
        long_word_size = app.word_font_size("környezetszennyezés")

        assert long_word_size < short_word_size

    run(scenario)


def test_clock_keeps_running_at_handover_when_switched_off(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.storage.data.settings.pause_on_handover = False
        app.on_start()
        game = app.game
        assert game is not None

        app.on_ready(pressed_button())
        app.on_skip(pressed_button())
        app.on_skip(pressed_button())
        app.on_skip(pressed_button())
        app.on_skip(pressed_button())
        assert game.describer == "Béla" and game.clock.is_running

    run(scenario)


class ManualTime:
    """A time source that only moves when a test moves it, so slow machines can't race it."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


async def run_out_of_time(time_source: ManualTime) -> None:
    time_source.now += 3600
    await asyncio.sleep(CLOCK_REFRESH_SECONDS * 3)


async def play_until_time_is_up(app: Samu) -> None:
    """Start a game, in portrait, whose clock runs out while the second word is on screen."""
    app.window.size = (393, 852)
    create_duo(app, "Anna", "Béla")
    app.on_start()
    game = app.game
    assert game is not None

    time_source = ManualTime()
    game.clock = GameClock(60, now=time_source)
    app.on_ready(pressed_button())
    app.on_got_it(pressed_button())
    await run_out_of_time(time_source)


def test_the_word_on_screen_can_be_finished_for_half_a_point_after_time_is_up(
    data_directory: Path,
):
    async def scenario(app: Samu) -> None:
        await play_until_time_is_up(app)
        game = app.game
        assert game is not None and game.is_overtime and app.is_game_screen_shown

        texts = texts_on(shown_page(app))
        assert app.t("got_it_overtime") in texts and app.t("skip") in texts
        for hidden_button in ("got_it", "hint", "penalty", "next_same"):
            assert not any(text.endswith(app.t(hidden_button)) for text in texts), hidden_button
        assert "⏸" not in texts

        app.on_got_it(pressed_button())
        assert app.game is None
        assert [saved.score for saved in app.storage.data.games] == [1.5]

    run(scenario)


def test_skipping_the_overtime_word_ends_the_game_without_losing_points(
    data_directory: Path,
):
    async def scenario(app: Samu) -> None:
        await play_until_time_is_up(app)
        assert app.game is not None and app.game.is_overtime

        app.on_skip(pressed_button())
        assert app.game is None
        assert [saved.score for saved in app.storage.data.games] == [1]

    run(scenario)


def test_the_game_ends_at_once_when_time_runs_out_during_a_handover(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.storage.data.settings.pause_on_handover = False
        app.on_start()
        game = app.game
        assert game is not None

        time_source = ManualTime()
        game.clock = GameClock(60, now=time_source)
        app.on_ready(pressed_button())
        app.on_got_it(pressed_button())
        app.on_got_it(pressed_button())
        assert not app.is_game_screen_shown, "it's the handover to Béla"
        await run_out_of_time(time_source)

        assert app.game is None
        assert [saved.score for saved in app.storage.data.games] == [2]

    run(scenario)


def test_long_headings_are_broken_into_lines_that_fit_a_phone():
    wrapped = wrap_to_phone_width(
        "Csere! Add át a telefont Szabolcs kezébe!", size=28, is_bold=True
    )

    lines = wrapped.splitlines()
    assert len(lines) > 1
    assert " ".join(lines) == "Csere! Add át a telefont Szabolcs kezébe!"
    assert all(text_width(line, 28, is_bold=True) <= PHONE_TEXT_WIDTH for line in lines)


def test_duos_can_be_renamed(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        profile = app.profile
        assert profile is not None

        app.show_duo_editor(profile)
        scroller = app.window.content
        assert isinstance(scroller, toga.ScrollContainer) and scroller.content is not None
        editor = scroller.content
        player_a_input, player_b_input = [
            widget for widget in editor.children if isinstance(widget, toga.TextInput)
        ]
        player_b_input.value = "anna"
        save_button = next(
            widget
            for widget in editor.children
            if isinstance(widget, toga.Button) and widget.text == app.t("save")
        )
        save_button.on_press()
        assert profile.player_b == "Béla", "two equal names are refused"

        player_a_input.value = " Anikó "
        player_b_input.value = "Bence"
        save_button.on_press()
        assert (profile.player_a, profile.player_b) == ("Anikó", "Bence")

    run(scenario)


def test_deleting_a_duo_deletes_its_results_too(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        anna_and_bela = app.profile
        assert anna_and_bela is not None
        play_and_end_a_game(app)

        app.show_menu()
        create_duo(app, "Csaba", "Dóra")
        play_and_end_a_game(app)
        other_duos_game = app.storage.data.games[-1]

        app.window._impl.dialog_responses = {"ConfirmDialog": [False, True]}
        await app.delete_duo_handler(anna_and_bela)(pressed_button())
        assert anna_and_bela in app.storage.data.profiles, "cancelling keeps the duo"

        await app.delete_duo_handler(anna_and_bela)(pressed_button())
        assert anna_and_bela not in app.storage.data.profiles
        assert app.storage.data.games == [other_duos_game]

    run(scenario)


def test_language_and_settings_survive_a_restart(data_directory: Path):
    async def first_launch(app: Samu) -> None:
        app.storage.data.settings.language = "hu"
        app.storage.data.settings.pause_on_handover = False
        create_duo(app, "Anna", "Béla")

    async def second_launch(app: Samu) -> None:
        assert app.language == "hu"
        assert not app.storage.data.settings.pause_on_handover
        assert app.profile is not None and app.profile.player_b == "Béla"

    run(first_launch)
    run(second_launch)
