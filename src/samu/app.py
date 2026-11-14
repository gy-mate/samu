"""
A one-syllable word-describing game for two
"""

import asyncio
import math
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Any

import toga
from toga.style.pack import BOLD, CENTER, COLUMN, ROW

from samu.animation import CanvasAnimation, confetti_drawer, handover_drawer
from samu.game import MAX_DIFFICULTY, GameClock, GameState
from samu.i18n import LANGUAGE_NAMES, detect_language, text
from samu.records import RecordScope, RecordTracker, best_scores
from samu.storage import Profile, Storage
from samu.words import WordDeck, load_words

CLOCK_REFRESH_SECONDS = 0.25
WARNING_BACKGROUND = "#fff3cd"
CELEBRATION_BACKGROUND = "#e8f7ee"
DARK_TEXT = "#222222"
MUTED_TEXT = "#666666"

# An iPhone screen is about 393 pt wide; minus the 16 pt margins on both sides.
PHONE_TEXT_WIDTH = 350

DIFFICULTY_ON = "🔴"
DIFFICULTY_OFF = "⭕️"


def difficulty_symbols(level: int) -> str:
    return DIFFICULTY_ON * level + DIFFICULTY_OFF * (MAX_DIFFICULTY - level)


def format_clock(seconds: float) -> str:
    whole_seconds = math.ceil(seconds)
    return f"{whole_seconds // 60}:{whole_seconds % 60:02d}"


def format_quota(count: float) -> str:
    whole, half = divmod(count, 1)
    return f"{int(whole)}½" if half else str(int(whole))


def word_font_size(word: str) -> int:
    """Shrink long words (e.g. German compounds) so they fit a phone's width."""
    return int(max(22, min(44, 330 / (0.62 * max(len(word), 1)))))


def wrap_to_phone_width(content: str, size: int, is_bold: bool) -> str:
    """Break long texts into lines, since Toga labels on iOS never wrap by themselves.

    A label wider than the screen would otherwise widen the whole layout beyond it.
    """
    average_character_width = size * (0.62 if is_bold else 0.56)
    characters_per_line = max(8, int(PHONE_TEXT_WIDTH / average_character_width))

    return textwrap.fill(content, width=characters_per_line, break_long_words=False)


def heading(content: str, size: int = 24, color: str | None = None) -> toga.Label:
    label = toga.Label(
        wrap_to_phone_width(content, size, is_bold=True),
        font_size=size,
        font_weight=BOLD,
        text_align=CENTER,
    )
    if color is not None:
        label.style.color = color

    return label


def paragraph(content: str, size: int = 15, color: str | None = None) -> toga.Label:
    label = toga.Label(
        wrap_to_phone_width(content, size, is_bold=False), font_size=size, text_align=CENTER
    )
    if color is not None:
        label.style.color = color

    return label


def big_button(content: str, on_press, **style: Any) -> toga.Button:
    return toga.Button(content, on_press=on_press, font_size=17, height=48, **style)


class Samu(toga.App):
    def startup(self):
        self.storage = Storage(Path(self.paths.data) / "samu.json", detect_language())
        self.game: GameState | None = None
        self.profile: Profile | None = None
        self.record_tracker: RecordTracker | None = None
        self.animation: CanvasAnimation | None = None
        self.clock_label: toga.Label | None = None
        self.is_game_screen_shown = False
        self.game_screen_widgets: dict[str, toga.Widget] = {}

        self.window = toga.MainWindow(title=self.formal_name)
        self.main_window = self.window
        self.show_menu()
        self.window.show()

        self.clock_refresher = asyncio.create_task(self.refresh_clock_forever())

    # ------------------------------------------------------------------ helpers

    @property
    def language(self) -> str:
        return self.storage.data.settings.language

    def t(self, key: str, **values: object) -> str:
        return text(key, self.language, **values)

    def show(
        self,
        content: toga.Widget,
        animation: CanvasAnimation | None = None,
        clock_label: toga.Label | None = None,
        is_game_screen: bool = False,
    ) -> None:
        if self.animation is not None:
            self.animation.stop()

        self.animation = animation
        self.clock_label = clock_label
        self.is_game_screen_shown = is_game_screen
        self.window.content = content

        if animation is not None:
            animation.start()

    # --------------------------------------------------------------------- menu

    def show_menu(self, widget: toga.Widget | None = None) -> None:
        settings = self.storage.data.settings
        profiles = self.storage.data.profiles
        self.profile = self.storage.find_profile(settings.last_profile_id) or (
            profiles[-1] if profiles else None
        )

        language_selection = toga.Selection(
            items=list(LANGUAGE_NAMES.values()), value=LANGUAGE_NAMES[self.language]
        )
        language_selection.on_change = self.on_language_change

        duo_section = toga.Box(direction=COLUMN, gap=6)
        duo_section.add(heading(self.t("duo"), size=18))
        if self.profile is not None:
            duo_selection = toga.Selection(
                items=[{"name": profile.duo_name, "id": profile.id} for profile in profiles],
                accessor="name",
            )
            duo_selection.value = duo_selection.items[profiles.index(self.profile)]
            duo_selection.on_change = self.on_duo_change
            duo_section.add(duo_selection)
        else:
            duo_section.add(paragraph(self.t("no_duo_yet"), color=MUTED_TEXT))

        self.player_a_input = toga.TextInput(placeholder=self.t("player_a"), flex=1)
        self.player_b_input = toga.TextInput(placeholder=self.t("player_b"), flex=1)
        self.new_duo_error = paragraph("", size=13, color="#c0392b")
        new_duo_section = toga.Box(
            children=[
                heading(self.t("new_duo"), size=18),
                toga.Box(children=[self.player_a_input, self.player_b_input], direction=ROW, gap=8),
                toga.Button(self.t("create_duo"), on_press=self.on_create_duo),
                self.new_duo_error,
            ],
            direction=COLUMN,
            gap=6,
        )

        minutes_input = toga.NumberInput(
            min=1,
            max=60,
            step=1,
            value=settings.minutes,
            on_change=self.on_minutes_change,
            width=90,
        )
        pause_switch = toga.Switch(
            self.t("pause_on_handover"),
            value=settings.pause_on_handover,
            on_change=self.on_pause_switch_change,
        )
        settings_section = toga.Box(
            children=[
                toga.Box(
                    children=[toga.Label(self.t("minutes"), flex=1), minutes_input],
                    direction=ROW,
                    align_items=CENTER,
                ),
                pause_switch,
            ],
            direction=COLUMN,
            gap=10,
        )

        start_button = big_button(self.t("start"), self.on_start, font_weight=BOLD)
        start_button.enabled = self.profile is not None

        menu = toga.Box(
            children=[
                heading("Samu", size=40),
                paragraph(self.t("tagline"), color=MUTED_TEXT),
                toga.Box(
                    children=[toga.Label(self.t("language"), flex=1), language_selection],
                    direction=ROW,
                    align_items=CENTER,
                ),
                toga.Divider(),
                duo_section,
                start_button,
                self.records_section(),
                toga.Divider(),
                new_duo_section,
                toga.Divider(),
                settings_section,
            ],
            direction=COLUMN,
            margin=16,
            gap=14,
        )
        self.show(toga.ScrollContainer(content=menu, horizontal=False))

    def records_section(self) -> toga.Box:
        section = toga.Box(direction=COLUMN, gap=4)
        section.add(heading(self.t("records"), size=18))
        if self.profile is None:
            return section

        bests = best_scores(self.storage.data.games, self.profile.id, datetime.now().astimezone())

        def score_text(scope: RecordScope) -> str:
            best = bests[scope]
            return self.t("no_score") if best is None else str(best)

        rows = [
            (self.t("this_duo"), RecordScope.DUO_EVER, RecordScope.DUO_TODAY),
            (self.t("all_duos"), RecordScope.ALL_DUOS_EVER, RecordScope.ALL_DUOS_TODAY),
        ]
        for title, ever_scope, today_scope in rows:
            section.add(
                paragraph(
                    f"{title}:  🏆 {self.t('ever')} {score_text(ever_scope)}"
                    f"   ·   ☀️ {self.t('today')} {score_text(today_scope)}"
                )
            )

        return section

    def on_language_change(self, widget: toga.Selection, **kwargs: object) -> None:
        chosen_name = widget.value
        self.storage.data.settings.language = next(
            code for code, name in LANGUAGE_NAMES.items() if name == chosen_name
        )
        self.storage.save()
        self.show_menu()

    def on_duo_change(self, widget: toga.Selection, **kwargs: object) -> None:
        selected_row: Any = widget.value
        self.storage.data.settings.last_profile_id = selected_row.id
        self.storage.save()
        self.show_menu()

    def on_create_duo(self, widget: toga.Button, **kwargs: object) -> None:
        player_a = (self.player_a_input.value or "").strip()
        player_b = (self.player_b_input.value or "").strip()
        if not player_a or not player_b or player_a.casefold() == player_b.casefold():
            self.new_duo_error.text = self.t("names_needed")
            return

        self.storage.add_profile(player_a, player_b)
        self.show_menu()

    def on_minutes_change(self, widget: toga.NumberInput, **kwargs: object) -> None:
        if widget.value is None:
            return

        self.storage.data.settings.minutes = int(widget.value)
        self.storage.save()

    def on_pause_switch_change(self, widget: toga.Switch, **kwargs: object) -> None:
        self.storage.data.settings.pause_on_handover = widget.value
        self.storage.save()

    # ---------------------------------------------------------------- game flow

    def on_start(self, widget: toga.Widget | None = None, **kwargs: object) -> None:
        if self.profile is None:
            return

        settings = self.storage.data.settings
        self.game = GameState(
            player_names=(self.profile.player_a, self.profile.player_b),
            deck=WordDeck(load_words(self.language)),
            clock=GameClock(settings.minutes * 60),
        )
        previous_bests = best_scores(
            self.storage.data.games, self.profile.id, datetime.now().astimezone()
        )
        self.record_tracker = RecordTracker(previous_bests)
        self.show_handover(is_first_turn=True)

    def show_handover(self, is_first_turn: bool = False) -> None:
        game = self.game
        assert game is not None

        clock_keeps_running = not is_first_turn and not self.storage.data.settings.pause_on_handover
        if clock_keeps_running:
            game.clock.resume()
        else:
            game.clock.pause()

        title_key = "first_turn" if is_first_turn else "switch_warning"
        clock_status_key = "clock_running" if clock_keeps_running else "clock_paused"
        animation = CanvasAnimation(
            handover_drawer(game.guesser, game.describer, game.describer_index)
        )
        clock_label = heading("", size=20, color=DARK_TEXT)

        screen = toga.Box(
            children=[
                heading(self.t(title_key, describer=game.describer), size=28, color="#c0392b"),
                animation.canvas,
                paragraph(self.t("hide_screen", guesser=game.guesser), size=17, color=DARK_TEXT),
                paragraph(self.t("turn_size", count=game.turn_quota), size=17, color=DARK_TEXT),
                paragraph(self.t(clock_status_key), color=DARK_TEXT),
                clock_label,
                big_button(
                    self.t("ready", describer=game.describer), self.on_ready, font_weight=BOLD
                ),
            ],
            direction=COLUMN,
            margin=16,
            gap=12,
            background_color=WARNING_BACKGROUND,
        )
        self.show(screen, animation, clock_label=clock_label)
        self.refresh_clock_label()

    def on_ready(self, widget: toga.Widget, **kwargs: object) -> None:
        game = self.game
        assert game is not None

        game.clock.resume()
        game.draw_word()
        self.show_game()

    def show_game(self) -> None:
        game = self.game
        assert game is not None

        clock_label = heading("", size=22)
        score_label = heading("", size=22)
        top_bar = toga.Box(
            children=[
                clock_label,
                toga.Box(flex=1),
                score_label,
                toga.Box(flex=1),
                toga.Button(self.t("end_game"), on_press=self.on_end_game),
            ],
            direction=ROW,
            align_items=CENTER,
        )
        players_label = paragraph("", size=16)
        quota_label = paragraph("", size=14, color=MUTED_TEXT)
        difficulty_label = heading("", size=22)
        word_label = heading("", size=44)

        self.game_screen_widgets = {
            "score": score_label,
            "players": players_label,
            "quota": quota_label,
            "difficulty": difficulty_label,
            "word": word_label,
        }

        screen = toga.Box(
            children=[
                top_bar,
                players_label,
                quota_label,
                difficulty_label,
                toga.Box(flex=1),
                word_label,
                toga.Box(flex=1),
                big_button(self.t("got_it"), self.on_got_it, font_weight=BOLD),
                big_button(self.t("got_it_harder"), self.on_got_it_harder),
                big_button(self.t("got_it_easier"), self.on_got_it_easier),
                big_button(self.t("skip"), self.on_skip),
                big_button(self.t("penalty"), self.on_penalty),
            ],
            direction=COLUMN,
            margin=16,
            gap=8,
        )
        self.show(screen, clock_label=clock_label, is_game_screen=True)
        self.update_game_screen()

    def update_game_screen(self) -> None:
        game = self.game
        assert game is not None

        widgets = self.game_screen_widgets
        widgets["score"].text = f"{self.t('score')}: {game.score}"
        widgets["players"].text = wrap_to_phone_width(
            self.t("describes", describer=game.describer, guesser=game.guesser),
            size=16,
            is_bold=False,
        )
        widgets["quota"].text = wrap_to_phone_width(
            self.t("words_left", count=format_quota(game.left_in_turn)), size=14, is_bold=False
        )
        widgets[
            "difficulty"
        ].text = f"{self.t('difficulty')}  {difficulty_symbols(game.difficulty)}"
        widgets["word"].text = game.current_word
        widgets["word"].style.font_size = word_font_size(game.current_word)
        self.refresh_clock_label()

    def on_got_it(self, widget: toga.Widget, **kwargs: object) -> None:
        self.guessed(difficulty_change=0)

    def on_got_it_harder(self, widget: toga.Widget, **kwargs: object) -> None:
        self.guessed(difficulty_change=+1)

    def on_got_it_easier(self, widget: toga.Widget, **kwargs: object) -> None:
        self.guessed(difficulty_change=-1)

    def guessed(self, difficulty_change: int) -> None:
        game = self.game
        tracker = self.record_tracker
        assert game is not None and tracker is not None

        game.got_it(difficulty_change)
        beaten_scope = tracker.update(game.score)
        if beaten_scope is not None:
            self.show_celebration(beaten_scope)
            return

        self.continue_after_word()

    def on_skip(self, widget: toga.Widget, **kwargs: object) -> None:
        game = self.game
        assert game is not None

        game.skip()
        self.continue_after_word()

    def on_penalty(self, widget: toga.Widget, **kwargs: object) -> None:
        game = self.game
        assert game is not None

        game.penalty()
        self.update_game_screen()

    def continue_after_word(self) -> None:
        game = self.game
        assert game is not None

        if game.clock.is_over:
            self.finish_game()
            return

        if game.is_turn_over:
            game.next_turn()
            self.show_handover()
            return

        game.draw_word()
        if self.is_game_screen_shown:
            self.update_game_screen()
        else:
            self.show_game()

    def show_celebration(self, scope: RecordScope) -> None:
        game = self.game
        assert game is not None

        game.clock.pause()
        animation = CanvasAnimation(confetti_drawer(), height=260)
        screen = toga.Box(
            children=[
                heading(self.t(f"record_{scope.value}"), size=28, color="#1e8449"),
                animation.canvas,
                heading(f"{self.t('score')}: {game.score}", size=26, color=DARK_TEXT),
                paragraph(self.t("clock_paused"), color=DARK_TEXT),
                big_button(self.t("keep_going"), self.on_celebration_done, font_weight=BOLD),
            ],
            direction=COLUMN,
            margin=16,
            gap=12,
            background_color=CELEBRATION_BACKGROUND,
        )
        self.show(screen, animation)

    def on_celebration_done(self, widget: toga.Widget, **kwargs: object) -> None:
        game = self.game
        assert game is not None

        game.clock.resume()
        self.continue_after_word()

    def on_end_game(self, widget: toga.Widget, **kwargs: object) -> None:
        self.finish_game()

    def finish_game(self) -> None:
        game = self.game
        tracker = self.record_tracker
        assert game is not None and tracker is not None and self.profile is not None

        game.clock.pause()
        self.storage.add_game(self.profile.id, game.score, datetime.now().astimezone())
        self.game = None

        beaten_scopes = [scope for scope in RecordScope if scope in tracker.beaten]
        record_lines = [self.t(f"record_{scope.value}") for scope in beaten_scopes]
        animation = CanvasAnimation(confetti_drawer(), height=200) if beaten_scopes else None

        children: list[toga.Widget] = [
            heading(self.t("time_up"), size=30),
            heading(
                self.t("final_score", duo=self.profile.duo_name, score=game.score),
                size=24,
            ),
            paragraph(
                self.t(
                    "summary",
                    guessed=game.stats.guessed,
                    skipped=game.stats.skipped,
                    penalties=game.stats.penalties,
                ),
                color=MUTED_TEXT,
            ),
        ]
        if animation is not None:
            children.append(animation.canvas)
        children.extend(heading(f"🏆 {line}", size=18, color="#1e8449") for line in record_lines)
        if not record_lines:
            children.append(paragraph(self.t("no_record"), color=MUTED_TEXT))
        children.extend(
            [
                toga.Box(flex=1),
                big_button(self.t("play_again"), self.on_start, font_weight=BOLD),
                big_button(self.t("menu"), self.show_menu),
            ]
        )

        screen = toga.Box(children=children, direction=COLUMN, margin=16, gap=12)
        self.show(toga.ScrollContainer(content=screen, horizontal=False), animation)

    # -------------------------------------------------------------------- clock

    def refresh_clock_label(self) -> None:
        if self.game is not None and self.clock_label is not None:
            self.clock_label.text = f"⏱ {format_clock(self.game.clock.remaining())}"

    async def refresh_clock_forever(self) -> None:
        while True:
            await asyncio.sleep(CLOCK_REFRESH_SECONDS)
            if self.game is None:
                continue

            self.refresh_clock_label()
            if self.game.clock.is_running and self.game.clock.is_over:
                self.finish_game()


def main():
    return Samu()
