"""Plays whole games through the real UI handlers, on Toga's headless dummy backend."""

import asyncio
import os
from pathlib import Path

import pytest

os.environ["TOGA_BACKEND"] = "toga_dummy"

import toga_dummy.paths  # noqa: E402

from samu.app import Samu  # noqa: E402
from samu.game import GameClock  # noqa: E402
from samu.records import RecordScope  # noqa: E402


@pytest.fixture
def data_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(toga_dummy.paths.Paths, "get_data_path", lambda self: tmp_path)
    return tmp_path


def run(scenario) -> None:
    async def main() -> None:
        app = Samu(formal_name="Samu", app_id="hu.gy-mate.samu")
        await scenario(app)

    asyncio.run(main())


async def let_animations_draw() -> None:
    await asyncio.sleep(0.1)


def create_duo(app: Samu, player_a: str, player_b: str) -> None:
    app.player_a_input.value = player_a
    app.player_b_input.value = player_b
    app.on_create_duo(app.player_a_input)


def test_a_whole_game_with_handovers_records_and_saving(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        assert app.profile is not None and app.profile.duo_name == "Anna & Béla"

        app.on_start()
        game = app.game
        assert game is not None
        assert not game.clock.is_running, "the clock must wait for the first player"
        await let_animations_draw()

        app.on_ready(app.window.content)
        assert app.is_game_screen_shown and game.clock.is_running
        assert game.current_word

        app.on_got_it(app.window.content)
        app.on_skip(app.window.content)
        assert app.is_game_screen_shown and game.left_in_turn == 0.5

        app.on_got_it_harder(app.window.content)
        assert game.describer == "Béla" and not app.is_game_screen_shown
        assert not game.clock.is_running, "the clock pauses during the handover by default"
        await let_animations_draw()

        app.on_ready(app.window.content)
        app.on_penalty(app.window.content)
        assert game.score == 1
        app.on_end_game(app.window.content)

        assert app.game is None
        assert [saved.score for saved in app.storage.data.games] == [1]
        assert (data_directory / "samu.json").exists()

        app.show_menu()
        app.on_start()
        second_game = app.game
        assert second_game is not None
        app.on_ready(app.window.content)
        app.on_got_it(app.window.content)
        app.on_got_it(app.window.content)
        assert app.record_tracker is not None
        assert app.record_tracker.beaten == set(RecordScope)
        assert not second_game.clock.is_running, "the celebration pauses the clock"
        await let_animations_draw()

        app.on_celebration_done(app.window.content)
        assert second_game.describer == "Béla", "after the celebration the turn ends as usual"

    run(scenario)


def test_clock_keeps_running_at_handover_when_switched_off(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.storage.data.settings.pause_on_handover = False
        app.on_start()
        game = app.game
        assert game is not None

        app.on_ready(app.window.content)
        app.on_skip(app.window.content)
        app.on_skip(app.window.content)
        app.on_skip(app.window.content)
        app.on_skip(app.window.content)
        assert game.describer == "Béla" and game.clock.is_running

    run(scenario)


def test_the_game_ends_when_time_is_up(data_directory: Path):
    async def scenario(app: Samu) -> None:
        create_duo(app, "Anna", "Béla")
        app.on_start()
        game = app.game
        assert game is not None

        game.clock = GameClock(0.05)
        app.on_ready(app.window.content)
        await asyncio.sleep(0.5)

        assert app.game is None
        assert len(app.storage.data.games) == 1

    run(scenario)


def test_language_and_settings_survive_a_restart(data_directory: Path):
    async def first_launch(app: Samu) -> None:
        app.storage.data.settings.language = "hu"
        app.storage.data.settings.minutes = 3
        create_duo(app, "Anna", "Béla")

    async def second_launch(app: Samu) -> None:
        assert app.language == "hu"
        assert app.storage.data.settings.minutes == 3
        assert app.profile is not None and app.profile.player_b == "Béla"

    run(first_launch)
    run(second_launch)
