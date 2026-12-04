"""
A one-syllable word-describing game for two
"""

import asyncio
import functools
import inspect
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import toga
from toga.fonts import SYSTEM
from toga.style.pack import BOLD, CENTER, COLUMN, NORMAL, ROW

from samu import haptics
from samu.animation import CanvasAnimation, confetti_drawer, handover_drawer
from samu.game import (
    GAME_SECONDS,
    MAX_DIFFICULTY,
    MIN_DIFFICULTY,
    GameClock,
    GameState,
    GameStats,
)
from samu.i18n import LANGUAGE_NAMES, detect_language, text
from samu.records import PlayedGame, RecordScope, RecordTracker, best_scores
from samu.storage import Profile, Storage
from samu.text_sizes import default_font_style, is_android, toga_size
from samu.words import WordDeck, load_words

IS_ANDROID = is_android()

# The practice round has no clock; this one is never started.
TUTORIAL_CLOCK_SECONDS = 1

# The radio-like options for the next word's difficulty after a guess: (change, text key).
DIFFICULTY_CHOICES = [(-1, "next_easier"), (0, "next_same"), (+1, "next_harder")]

CLOCK_REFRESH_SECONDS = 0.25
# When to lay a newly shown screen out again, in seconds (see Samu.schedule_relayout).
RELAYOUT_DELAYS = (0.05, 0.3)
# In landscape, the game screen's left column (word) and right column (buttons) share the width.
LANDSCAPE_WORD_SHARE = 3
LANDSCAPE_BUTTON_SHARE = 2
# The narrowest a landscape phone's button column gets, minus some slack.
LANDSCAPE_BUTTON_COLUMN_TEXT_WIDTH = 290
WARNING_BACKGROUND = "#fff3cd"
DARK_TEXT = "#222222"
MUTED_TEXT = "#666666"
ALERT_TEXT = "#c0392b"

SCREEN_MARGIN = 16
# An iPhone screen is about 393 pt wide; minus the margins on both sides and some slack.
PHONE_TEXT_WIDTH = 345

LARGEST_WORD_FONT_SIZE = 44
SMALLEST_WORD_FONT_SIZE = 14
# Room left beside the word, so rounding in the text measurement never clips a letter.
WORD_WIDTH_SAFETY = 12

DIFFICULTY_ON = "🔴"
DIFFICULTY_OFF = "⭕️"


def difficulty_symbols(level: int) -> str:
    return DIFFICULTY_ON * level + DIFFICULTY_OFF * (MAX_DIFFICULTY - level)


def format_clock(seconds: float) -> str:
    whole_seconds = math.ceil(seconds)
    return f"{whole_seconds // 60}:{whole_seconds % 60:02d}"


def format_moment(moment: datetime) -> str:
    return moment.astimezone().strftime("%Y-%m-%d %H:%M")


@functools.cache
def measuring_canvas() -> toga.Canvas:
    """Never shown; only measures how wide a text would be drawn in a given font."""
    return toga.Canvas()


def text_width(content: str, size: int, is_bold: bool) -> float:
    """How wide the text is at a font size in iOS points, as Toga lays it out."""
    font = toga.Font(family=SYSTEM, size=toga_size(size), weight=BOLD if is_bold else NORMAL)
    width, _ = measuring_canvas().measure_text(content, font=font)

    return width


def wrap_to_phone_width(
    content: str, size: int, is_bold: bool, max_width: float = PHONE_TEXT_WIDTH
) -> str:
    """Break long texts into lines, since Toga labels on iOS never wrap by themselves.

    A label wider than the screen would otherwise widen the whole layout beyond it.
    """
    lines: list[str] = []
    current_line = ""
    for word in content.split(" "):
        extended_line = f"{current_line} {word}" if current_line else word
        if current_line and text_width(extended_line, size, is_bold) > max_width:
            lines.append(current_line)
            current_line = word
        else:
            current_line = extended_line
    lines.append(current_line)

    return "\n".join(lines)


def heading(content: str, size: int = 24, color: str | None = None) -> toga.Label:
    label = toga.Label(
        wrap_to_phone_width(content, size, is_bold=True),
        font_size=toga_size(size),
        font_weight=BOLD,
        text_align=CENTER,
    )
    if color is not None:
        label.style.color = color

    return label


def paragraph(content: str, size: int = 15, color: str | None = None) -> toga.Label:
    label = toga.Label(
        wrap_to_phone_width(content, size, is_bold=False),
        font_size=toga_size(size),
        text_align=CENTER,
    )
    if color is not None:
        label.style.color = color

    return label


def format_score(score: float, language: str) -> str:
    """Whole scores without decimals; half points with the language's decimal separator."""
    if score == int(score):
        return str(int(score))

    formatted = f"{score:.1f}"
    return formatted if language == "en" else formatted.replace(".", ",")


def with_tap_feedback(handler):
    """Wrap a button handler so that pressing the button also gives a light haptic tap."""
    if inspect.iscoroutinefunction(handler):

        async def tapped_async(widget: toga.Widget, **kwargs: object) -> None:
            haptics.tap()
            await handler(widget, **kwargs)

        return tapped_async

    def tapped(widget: toga.Widget, **kwargs: object) -> None:
        haptics.tap()
        handler(widget, **kwargs)

    return tapped


def button(content: str, on_press, **style: Any) -> toga.Button:
    """A button with a haptic tap; a font_size in the style is in iOS points."""
    if "font_size" in style:
        style["font_size"] = toga_size(style["font_size"])
    else:
        style.update(default_font_style())

    if IS_ANDROID:
        # Material buttons need about 48 dp with their padding; a fixed height crops the text.
        style.pop("height", None)

    widget = toga.Button(content, on_press=with_tap_feedback(on_press), **style)
    if IS_ANDROID:
        # Keep the texts as written, like on the other platforms, not in Material's capitals.
        widget._impl.native.setAllCaps(False)

    return widget


def big_button(content: str, on_press, **style: Any) -> toga.Button:
    return button(content, on_press, font_size=17, height=48, **style)


def small_button(content: str, on_press, **style: Any) -> toga.Button:
    return button(content, on_press, font_size=14, height=34, **style)


@dataclass
class FinishedGame:
    duo_name: str
    stats: GameStats
    saved_game: PlayedGame
    beaten_scopes: list[RecordScope]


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
        self.finished_game: FinishedGame | None = None
        self.is_tutorial = False
        # Chosen with the radio-like buttons; applied to the next guess, then back to "same".
        self.next_difficulty_change = 0
        self.difficulty_choice_buttons: dict[int, toga.Button] = {}
        self.is_game_layout_landscape = False

        self.window = toga.MainWindow(
            title=self.formal_name,
            on_hide=self.on_window_hidden,
            on_lose_focus=self.on_window_hidden,
            on_resize=self.on_window_resized,
        )
        self.main_window = self.window
        if self.storage.data.profiles:
            self.show_menu()
        else:
            self.show_welcome()
        self.window.show()

        self.clock_refresher = asyncio.create_task(self.refresh_clock_forever())

    # ------------------------------------------------------------------ helpers

    @property
    def language(self) -> str:
        return self.storage.data.settings.language

    def t(self, key: str, **values: object) -> str:
        return text(key, self.language, **values)

    def score_text(self, score: float) -> str:
        return format_score(score, self.language)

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
        self.schedule_relayout(content)

        if animation is not None:
            animation.start()

    def schedule_relayout(self, content: toga.Widget) -> None:
        """Lay the screen out again shortly after showing it.

        On iOS a scroll container can lay out its content before it knows its own width; the
        content then shrinks to its narrowest and sits on the left. A second layout fixes that.
        """
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return

        for delay in RELAYOUT_DELAYS:
            loop.call_later(delay, self.relayout_if_shown, content)

    def relayout_if_shown(self, content: toga.Widget) -> None:
        if self.window.content is content:
            content.refresh()

    @property
    def is_landscape(self) -> bool:
        width, height = self.window.size
        return width > height

    def on_window_resized(self, window: toga.Window, **kwargs: object) -> None:
        """Rebuild the game screen when the phone is turned; re-lay any other screen out."""
        if self.is_game_screen_shown and self.is_game_layout_landscape != self.is_landscape:
            self.show_game()
        elif self.window.content is not None:
            self.window.content.refresh()

    def duo_name_of(self, played_game: PlayedGame) -> str:
        profile = self.storage.find_profile(played_game.profile_id)
        return profile.duo_name if profile is not None else "?"

    async def confirm_deleting(self, game: PlayedGame) -> bool:
        """Ask for confirmation, then delete a saved game."""
        confirmation = toga.ConfirmDialog(
            self.t("delete_confirm_title"),
            self.t(
                "delete_confirm_message",
                duo=self.duo_name_of(game),
                score=self.score_text(game.score),
            ),
        )
        if not await self.window.dialog(confirmation):
            return False

        self.storage.delete_game(game)
        return True

    # --------------------------------------------------------------------- menu

    def show_menu(self, widget: toga.Widget | None = None) -> None:
        settings = self.storage.data.settings
        profiles = self.storage.data.profiles
        self.profile = self.storage.find_profile(settings.last_profile_id) or (
            profiles[-1] if profiles else None
        )

        duo_section = toga.Box(direction=COLUMN, gap=6)
        duo_section.add(heading(self.t("duo"), size=18))
        if self.profile is not None:
            duo_selection = toga.Selection(
                items=[{"name": profile.duo_name, "id": profile.id} for profile in profiles],
                accessor="name",
                **default_font_style(),
            )
            duo_selection.value = duo_selection.items[profiles.index(self.profile)]
            duo_selection.on_change = self.on_duo_change
            duo_section.add(duo_selection)
        else:
            duo_section.add(paragraph(self.t("no_duo_yet"), color=MUTED_TEXT))

        start_button = big_button(self.t("start"), self.on_start, font_weight=BOLD)
        start_button.enabled = self.profile is not None

        menu = toga.Box(
            children=[
                heading("Samu", size=40),
                paragraph(self.t("tagline"), color=MUTED_TEXT),
                toga.Divider(),
                duo_section,
                start_button,
                toga.Divider(),
                self.records_section(),
                toga.Divider(),
                button(self.t("settings"), self.show_settings),
            ],
            direction=COLUMN,
            margin=SCREEN_MARGIN,
            gap=14,
        )
        self.show(toga.ScrollContainer(content=menu, horizontal=False))

    def show_settings(self, widget: toga.Widget | None = None) -> None:
        settings = self.storage.data.settings

        language_selection = toga.Selection(
            items=list(LANGUAGE_NAMES.values()),
            value=LANGUAGE_NAMES[self.language],
            **default_font_style(),
        )
        language_selection.on_change = self.on_language_change

        pause_switch = toga.Switch(
            self.t("pause_on_handover"),
            value=settings.pause_on_handover,
            on_change=self.on_pause_switch_change,
            **default_font_style(),
        )
        settings_page = toga.Box(
            children=[
                heading(self.t("settings"), size=28),
                toga.Box(
                    children=[
                        toga.Label(self.t("language"), flex=1, **default_font_style()),
                        language_selection,
                    ],
                    direction=ROW,
                    align_items=CENTER,
                ),
                pause_switch,
                toga.Divider(),
                self.duos_section(),
                toga.Divider(),
                self.new_duo_section(),
                toga.Divider(),
                big_button(self.t("back"), self.show_menu),
            ],
            direction=COLUMN,
            margin=SCREEN_MARGIN,
            gap=18,
        )
        self.show(toga.ScrollContainer(content=settings_page, horizontal=False))

    def duos_section(self) -> toga.Box:
        section = toga.Box(direction=COLUMN, gap=8)
        section.add(heading(self.t("duos"), size=18))
        if not self.storage.data.profiles:
            section.add(paragraph(self.t("no_duos"), color=MUTED_TEXT))

        for profile in self.storage.data.profiles:
            duo_label = toga.Label(
                wrap_to_phone_width(profile.duo_name, size=17, is_bold=False),
                flex=1,
                **default_font_style(),
            )
            section.add(
                toga.Box(
                    children=[
                        duo_label,
                        small_button("✏️", self.edit_duo_handler(profile), width=44),
                        small_button("🗑", self.delete_duo_handler(profile), width=44),
                    ],
                    direction=ROW,
                    align_items=CENTER,
                    gap=8,
                )
            )

        return section

    def new_duo_section(self) -> toga.Box:
        self.player_a_input = toga.TextInput(
            placeholder=self.t("player_a"), flex=1, **default_font_style()
        )
        self.player_b_input = toga.TextInput(
            placeholder=self.t("player_b"), flex=1, **default_font_style()
        )
        self.new_duo_error = paragraph("", size=13, color=ALERT_TEXT)

        return toga.Box(
            children=[
                heading(self.t("new_duo"), size=18),
                toga.Box(children=[self.player_a_input, self.player_b_input], direction=ROW, gap=8),
                button(self.t("create_duo"), self.on_create_duo),
                self.new_duo_error,
            ],
            direction=COLUMN,
            gap=6,
        )

    def edit_duo_handler(self, profile: Profile):
        def on_edit(widget: toga.Widget, **kwargs: object) -> None:
            self.show_duo_editor(profile)

        return on_edit

    def delete_duo_handler(self, profile: Profile):
        async def on_delete(widget: toga.Widget, **kwargs: object) -> None:
            confirmation = toga.ConfirmDialog(
                self.t("delete_duo_title"),
                self.t("delete_duo_message", duo=profile.duo_name),
            )
            if await self.window.dialog(confirmation):
                self.storage.delete_profile(profile)
                self.show_settings()

        return on_delete

    def show_duo_editor(self, profile: Profile) -> None:
        player_a_input = toga.TextInput(value=profile.player_a, **default_font_style())
        player_b_input = toga.TextInput(value=profile.player_b, **default_font_style())
        error_label = paragraph("", size=13, color=ALERT_TEXT)

        def on_save(widget: toga.Widget, **kwargs: object) -> None:
            names = self.validated_names(player_a_input, player_b_input, error_label)
            if names is None:
                return

            self.storage.rename_profile(profile, *names)
            self.show_settings()

        editor = toga.Box(
            children=[
                heading(self.t("edit_duo"), size=28),
                toga.Label(self.t("player_a"), **default_font_style()),
                player_a_input,
                toga.Label(self.t("player_b"), **default_font_style()),
                player_b_input,
                error_label,
                big_button(self.t("save"), on_save, font_weight=BOLD),
                big_button(self.t("cancel"), self.show_settings),
            ],
            direction=COLUMN,
            margin=SCREEN_MARGIN,
            gap=10,
        )
        self.show(toga.ScrollContainer(content=editor, horizontal=False))

    def validated_names(
        self, player_a_input: toga.TextInput, player_b_input: toga.TextInput, error: toga.Label
    ) -> tuple[str, str] | None:
        """The two trimmed names, or None (with an error shown) if they're missing or equal."""
        player_a = (player_a_input.value or "").strip()
        player_b = (player_b_input.value or "").strip()
        if not player_a or not player_b or player_a.casefold() == player_b.casefold():
            error.text = self.t("names_needed")
            return None

        return player_a, player_b

    def records_section(self) -> toga.Box:
        section = toga.Box(direction=COLUMN, gap=4)
        section.add(heading(self.t("records"), size=18))

        if self.profile is not None:
            bests = best_scores(
                self.storage.data.games, self.profile.id, datetime.now().astimezone()
            )

            def score_text(scope: RecordScope) -> str:
                best = bests[scope]
                return self.t("no_score") if best is None else self.score_text(best)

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

        duo_last_game = self.storage.last_game_of(self.profile.id) if self.profile else None
        if duo_last_game is not None:
            section.add(
                paragraph(
                    self.t(
                        "last_game",
                        score=self.score_text(duo_last_game.score),
                        when=format_moment(duo_last_game.finished_at),
                    ),
                    size=13,
                    color=MUTED_TEXT,
                )
            )
            section.add(
                small_button(self.t("delete_last_result"), self.on_delete_last_game_from_menu)
            )

        return section

    async def on_delete_last_game_from_menu(self, widget: toga.Widget, **kwargs: object) -> None:
        if self.profile is None:
            return

        duo_last_game = self.storage.last_game_of(self.profile.id)
        if duo_last_game is not None and await self.confirm_deleting(duo_last_game):
            self.show_menu()

    def on_language_change(self, widget: toga.Selection, **kwargs: object) -> None:
        chosen_name = widget.value
        self.storage.data.settings.language = next(
            code for code, name in LANGUAGE_NAMES.items() if name == chosen_name
        )
        self.storage.save()
        self.show_settings()

    def on_duo_change(self, widget: toga.Selection, **kwargs: object) -> None:
        selected_row: Any = widget.value
        self.storage.data.settings.last_profile_id = selected_row.id
        self.storage.save()
        self.show_menu()

    def on_create_duo(self, widget: toga.Button, **kwargs: object) -> None:
        names = self.validated_names(self.player_a_input, self.player_b_input, self.new_duo_error)
        if names is None:
            return

        self.profile = self.storage.add_profile(*names)
        self.show_settings()

    def on_pause_switch_change(self, widget: toga.Switch, **kwargs: object) -> None:
        self.storage.data.settings.pause_on_handover = widget.value
        self.storage.save()

    # ------------------------------------------------------------- first launch

    def show_welcome(self) -> None:
        """On first launch: ask for the two players' names, then start a practice round."""
        player_a_input = toga.TextInput(placeholder=self.t("player_a"), **default_font_style())
        player_b_input = toga.TextInput(placeholder=self.t("player_b"), **default_font_style())
        error_label = paragraph("", size=13, color=ALERT_TEXT)

        def on_start_tutorial(widget: toga.Widget, **kwargs: object) -> None:
            names = self.validated_names(player_a_input, player_b_input, error_label)
            if names is None:
                return

            self.profile = self.storage.add_profile(*names)
            self.start_tutorial()

        welcome = toga.Box(
            children=[
                heading("Samu", size=40),
                heading(self.t("welcome_title"), size=24),
                paragraph(self.t("tagline"), color=MUTED_TEXT),
                paragraph(self.t("welcome_text"), size=17),
                player_a_input,
                player_b_input,
                error_label,
                big_button(self.t("start_tutorial"), on_start_tutorial, font_weight=BOLD),
            ],
            direction=COLUMN,
            margin=SCREEN_MARGIN,
            gap=12,
        )
        self.show(toga.ScrollContainer(content=welcome, horizontal=False))

    def start_tutorial(self) -> None:
        """One easy practice word for each player: no clock, no points, no records."""
        assert self.profile is not None

        self.is_tutorial = True
        self.game = GameState(
            player_names=(self.profile.player_a, self.profile.player_b),
            deck=self.deck_for(self.profile),
            clock=GameClock(TUTORIAL_CLOCK_SECONDS),
            difficulty=MIN_DIFFICULTY,
        )
        self.show_handover(is_first_turn=True)

    def next_tutorial_turn(self) -> None:
        game = self.game
        assert game is not None

        if game.describer_index == 0:
            game.next_turn()
            self.show_handover()
        else:
            self.finish_tutorial()

    def finish_tutorial(self, widget: toga.Widget | None = None, **kwargs: object) -> None:
        self.is_tutorial = False
        self.game = None
        haptics.success()

        done = toga.Box(
            children=[
                heading(self.t("tutorial_done_title"), size=30),
                paragraph(self.t("tutorial_done_text"), size=17),
                toga.Box(flex=1),
                big_button(self.t("menu"), self.show_menu, font_weight=BOLD),
            ],
            direction=COLUMN,
            margin=SCREEN_MARGIN,
            gap=16,
        )
        self.show(toga.ScrollContainer(content=done, horizontal=False))

    # ---------------------------------------------------------------- game flow

    def on_start(self, widget: toga.Widget | None = None, **kwargs: object) -> None:
        if self.profile is None:
            return

        self.is_tutorial = False
        self.game = GameState(
            player_names=self.profile.take_turn_order(),
            deck=self.deck_for(self.profile),
            clock=GameClock(GAME_SECONDS),
        )
        self.storage.save()
        previous_bests = best_scores(
            self.storage.data.games, self.profile.id, datetime.now().astimezone()
        )
        self.record_tracker = RecordTracker(previous_bests)
        self.show_handover(is_first_turn=True)

    def deck_for(self, profile: Profile) -> WordDeck:
        """A deck in the current language that skips the words this duo has already seen."""
        return WordDeck(
            load_words(self.language),
            used=profile.used_words_in(self.language),
            on_draw=lambda word: self.storage.save(),
        )

    def show_handover(self, is_first_turn: bool = False) -> None:
        game = self.game
        assert game is not None

        clock_keeps_running = (
            not is_first_turn
            and not self.is_tutorial
            and not self.storage.data.settings.pause_on_handover
        )
        if clock_keeps_running:
            game.clock.resume()
        else:
            game.clock.pause()

        haptics.warning()
        haptics.heavy()
        self.next_difficulty_change = 0

        title_key = "first_turn" if is_first_turn else "switch_warning"
        animation = CanvasAnimation(
            handover_drawer(game.guesser, game.describer, game.describer_index)
        )
        children: list[toga.Widget] = [
            heading(self.t(title_key, describer=game.describer), size=28, color=ALERT_TEXT),
            animation.canvas,
            paragraph(self.t("hide_screen", guesser=game.guesser), size=17, color=DARK_TEXT),
        ]

        clock_label = None
        if self.is_tutorial:
            children.append(paragraph(self.t("tutorial_title"), size=17, color=DARK_TEXT))
        else:
            clock_status_key = "clock_running" if clock_keeps_running else "clock_paused"
            clock_label = heading("", size=20, color=DARK_TEXT)
            children.extend(
                [
                    paragraph(self.t("turn_size", count=game.turn_quota), size=17, color=DARK_TEXT),
                    paragraph(self.t(clock_status_key), color=DARK_TEXT),
                    clock_label,
                ]
            )

        children.append(
            big_button(self.t("ready", describer=game.describer), self.on_ready, font_weight=BOLD)
        )
        screen = toga.Box(
            children=children,
            direction=COLUMN,
            margin=SCREEN_MARGIN,
            gap=12,
            background_color=WARNING_BACKGROUND,
        )
        scroller = toga.ScrollContainer(
            content=screen, horizontal=False, background_color=WARNING_BACKGROUND
        )
        self.show(scroller, animation, clock_label=clock_label)
        self.refresh_clock_label()

    def on_ready(self, widget: toga.Widget, **kwargs: object) -> None:
        game = self.game
        assert game is not None

        if not self.is_tutorial:
            game.clock.resume()
        game.draw_word()
        self.show_game()

    def show_game(self) -> None:
        game = self.game
        assert game is not None

        clock_label = heading("", size=22)
        score_label = heading("", size=22)
        quota_label = paragraph("", size=14, color=ALERT_TEXT if game.is_overtime else MUTED_TEXT)
        difficulty_label = heading("", size=15)
        word_label = heading("", size=LARGEST_WORD_FONT_SIZE)
        hints_label = paragraph("", size=17)
        hint_button = small_button(self.t("hint"), self.on_hint)
        note_label = paragraph("", size=13, color=ALERT_TEXT)

        self.game_screen_widgets = {
            "score": score_label,
            "quota": quota_label,
            "difficulty": difficulty_label,
            "word": word_label,
            "hints": hints_label,
            "hint_button": hint_button,
            "note": note_label,
        }

        if self.is_tutorial:
            top_children: list[toga.Widget] = [
                toga.Box(
                    children=[
                        heading(self.t("tutorial_title"), size=15, color=MUTED_TEXT),
                        toga.Box(flex=1),
                        small_button(self.t("skip_tutorial"), self.finish_tutorial),
                    ],
                    direction=ROW,
                    align_items=CENTER,
                ),
                heading(self.t("tutorial_rule", guesser=game.guesser), size=17),
            ]
        else:
            # In overtime the clock has stopped at 0:00, so there's nothing left to pause.
            pause_buttons = [] if game.is_overtime else [button("⏸", self.on_pause, width=44)]
            top_children = [
                toga.Box(
                    children=[
                        *pause_buttons,
                        clock_label,
                        toga.Box(flex=1),
                        score_label,
                        toga.Box(flex=1),
                        button(self.t("end_game"), self.on_end_game),
                    ],
                    direction=ROW,
                    align_items=CENTER,
                ),
                quota_label,
            ]
            if not game.is_overtime:
                top_children.append(difficulty_label)

        self.difficulty_choice_buttons = {
            change: button(
                "",
                self.difficulty_choice_handler(change),
                font_size=13,
                height=34,
                flex=1,
            )
            for change, _ in DIFFICULTY_CHOICES
        }
        if game.is_overtime:
            # Only the word on screen is left: no next word to choose, no hint, no penalty.
            bottom_children: list[toga.Widget] = [
                big_button(self.t("got_it_overtime"), self.on_got_it, font_weight=BOLD),
                small_button(self.t("skip"), self.on_skip),
            ]
        else:
            bottom_children = [
                big_button(self.t("got_it"), self.on_got_it, font_weight=BOLD),
                paragraph(self.t("next_word"), size=12, color=MUTED_TEXT),
                toga.Box(
                    children=list(self.difficulty_choice_buttons.values()),
                    direction=ROW,
                    gap=4,
                ),
                small_button(self.t("skip"), self.on_skip),
                small_button(self.t("penalty"), self.on_penalty),
            ]
        self.is_game_layout_landscape = self.is_landscape
        if self.is_tutorial:
            explanation_width = (
                LANDSCAPE_BUTTON_COLUMN_TEXT_WIDTH
                if self.is_game_layout_landscape
                else PHONE_TEXT_WIDTH
            )
            explanations = "\n".join(
                wrap_to_phone_width(line, size=12, is_bold=False, max_width=explanation_width)
                for line in self.t("tutorial_buttons").splitlines()
            )
            bottom_children.append(
                toga.Label(explanations, font_size=toga_size(12), color=MUTED_TEXT)
            )

        word_area = [
            *top_children,
            toga.Box(flex=1),
            word_label,
            hints_label,
            *([] if game.is_overtime else [hint_button]),
            note_label,
            toga.Box(flex=1),
        ]
        if self.is_game_layout_landscape:
            # Side by side: the word on the left, the buttons (scrollable if short) on the right.
            screen = toga.Box(
                children=[
                    toga.Box(
                        children=word_area, direction=COLUMN, gap=6, flex=LANDSCAPE_WORD_SHARE
                    ),
                    toga.ScrollContainer(
                        content=toga.Box(children=bottom_children, direction=COLUMN, gap=8),
                        horizontal=False,
                        flex=LANDSCAPE_BUTTON_SHARE,
                    ),
                ],
                direction=ROW,
                margin=SCREEN_MARGIN,
                gap=16,
            )
        else:
            screen = toga.Box(
                children=[*word_area, *bottom_children],
                direction=COLUMN,
                margin=SCREEN_MARGIN,
                gap=8,
            )
        self.show(
            screen,
            clock_label=None if self.is_tutorial else clock_label,
            is_game_screen=True,
        )
        self.update_game_screen()

    def update_game_screen(self) -> None:
        game = self.game
        assert game is not None and game.current_word is not None

        word = game.current_word
        widgets = self.game_screen_widgets
        widgets["score"].text = f"{self.t('score')}: {self.score_text(game.score)}"
        quota_text = (
            self.t("overtime_note")
            if game.is_overtime
            else self.t("words_left", count=game.words_left_in_turn)
        )
        widgets["quota"].text = wrap_to_phone_width(quota_text, size=14, is_bold=False)
        widgets[
            "difficulty"
        ].text = f"{self.t('difficulty')}  {difficulty_symbols(game.difficulty)}"
        widgets["word"].text = word.shown
        widgets["word"].style.font_size = toga_size(self.word_font_size(word.shown))
        widgets["hints"].text = (
            wrap_to_phone_width(" · ".join(word.hints), size=17, is_bold=False)
            if game.is_hint_shown
            else ""
        )
        widgets["hint_button"].enabled = not game.is_hint_shown and bool(word.hints)
        self.update_difficulty_choice()
        self.refresh_clock_label()

    def difficulty_choice_handler(self, change: int):
        def on_choose(widget: toga.Widget, **kwargs: object) -> None:
            self.next_difficulty_change = change
            self.update_difficulty_choice()

        return on_choose

    def update_difficulty_choice(self) -> None:
        """Mark the chosen option like a radio button: ◉ for the chosen one, ○ for the rest."""
        for change, text_key in DIFFICULTY_CHOICES:
            marker = "◉" if change == self.next_difficulty_change else "○"
            self.difficulty_choice_buttons[change].text = f"{marker} {self.t(text_key)}"

    def word_font_size(self, word: str) -> int:
        """The largest font size at which the word fits its area's width on one line."""
        window_width = self.window.size[0] or PHONE_TEXT_WIDTH + 2 * SCREEN_MARGIN
        available_width = window_width - 2 * SCREEN_MARGIN - WORD_WIDTH_SAFETY
        if self.is_game_layout_landscape:
            available_width *= LANDSCAPE_WORD_SHARE / (
                LANDSCAPE_WORD_SHARE + LANDSCAPE_BUTTON_SHARE
            )

        for size in range(LARGEST_WORD_FONT_SIZE, SMALLEST_WORD_FONT_SIZE, -1):
            if text_width(word, size, is_bold=True) <= available_width:
                return size

        return SMALLEST_WORD_FONT_SIZE

    def on_got_it(self, widget: toga.Widget, **kwargs: object) -> None:
        haptics.success()
        difficulty_change = self.next_difficulty_change
        self.next_difficulty_change = 0
        if self.is_tutorial:
            self.next_tutorial_turn()
            return

        game = self.game
        tracker = self.record_tracker
        assert game is not None and tracker is not None

        game.got_it(difficulty_change)
        # Records beaten are only celebrated on the game-over page.
        tracker.update(game.score)
        self.continue_after_word()

    def on_skip(self, widget: toga.Widget, **kwargs: object) -> None:
        difficulty_change = self.next_difficulty_change
        self.next_difficulty_change = 0
        if self.is_tutorial:
            self.next_tutorial_turn()
            return

        game = self.game
        assert game is not None

        game.skip(difficulty_change)
        self.continue_after_word()

    def on_penalty(self, widget: toga.Widget, **kwargs: object) -> None:
        haptics.error()
        if self.is_tutorial:
            self.game_screen_widgets["note"].text = wrap_to_phone_width(
                self.t("tutorial_penalty_note"), size=13, is_bold=False
            )
            return

        game = self.game
        assert game is not None

        game.penalty()
        self.update_game_screen()

    def on_hint(self, widget: toga.Widget, **kwargs: object) -> None:
        game = self.game
        assert game is not None

        game.use_hint()
        self.update_game_screen()

    def continue_after_word(self) -> None:
        game = self.game
        assert game is not None

        if game.is_overtime or game.clock.is_over:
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

    def on_pause(self, widget: toga.Widget | None = None, **kwargs: object) -> None:
        """Stop the clock and hide the word until the players resume."""
        game = self.game
        if game is None or self.is_tutorial or not self.is_game_screen_shown:
            return

        game.clock.pause()
        page = toga.Box(
            children=[
                heading(self.t("paused"), size=32),
                paragraph(
                    self.t(
                        "paused_info",
                        time=format_clock(game.clock.remaining()),
                        score=self.score_text(game.score),
                    ),
                    size=17,
                ),
                toga.Box(flex=1),
                big_button(self.t("resume"), self.on_resume, font_weight=BOLD),
                big_button(self.t("end_game"), self.on_end_game),
            ],
            direction=COLUMN,
            margin=SCREEN_MARGIN,
            gap=16,
        )
        self.show(toga.ScrollContainer(content=page, horizontal=False))

    def on_resume(self, widget: toga.Widget, **kwargs: object) -> None:
        game = self.game
        assert game is not None

        game.clock.resume()
        self.show_game()

    def on_window_hidden(self, window: toga.Window, **kwargs: object) -> None:
        """Leaving the app (or the window losing focus) pauses a running game."""
        if self.game is not None and self.game.clock.is_running:
            self.on_pause()

    def on_end_game(self, widget: toga.Widget, **kwargs: object) -> None:
        self.finish_game()

    def finish_game(self) -> None:
        game = self.game
        tracker = self.record_tracker
        assert game is not None and tracker is not None and self.profile is not None

        game.clock.pause()
        haptics.heavy()
        saved_game = self.storage.add_game(self.profile.id, game.score, datetime.now().astimezone())
        self.game = None
        self.finished_game = FinishedGame(
            duo_name=self.profile.duo_name,
            stats=game.stats,
            saved_game=saved_game,
            beaten_scopes=[scope for scope in RecordScope if scope in tracker.beaten],
        )
        self.show_game_over()

    def show_game_over(self) -> None:
        finished = self.finished_game
        assert finished is not None

        stats = finished.stats
        children: list[toga.Widget] = [
            heading(self.t("time_up"), size=30),
            heading(
                self.t(
                    "final_score",
                    duo=finished.duo_name,
                    score=self.score_text(finished.saved_game.score),
                ),
                size=24,
            ),
            paragraph(
                self.t(
                    "summary",
                    guessed=stats.guessed,
                    skipped=stats.skipped,
                    penalties=stats.penalties,
                    hints=stats.hints,
                ),
                color=MUTED_TEXT,
            ),
        ]

        animation = None
        if finished.beaten_scopes:
            haptics.success()
            animation = CanvasAnimation(confetti_drawer(), height=200)
            children.append(animation.canvas)
            # Only the rarest record broken is shown; beaten_scopes runs from rarest to commonest.
            rarest_scope = finished.beaten_scopes[0]
            children.append(
                heading(self.t(f"record_{rarest_scope.value}"), size=18, color="#1e8449")
            )
        else:
            children.append(paragraph(self.t("no_record"), color=MUTED_TEXT))

        children.extend(
            [
                toga.Box(flex=1),
                big_button(self.t("play_again"), self.on_start, font_weight=BOLD),
                big_button(self.t("menu"), self.show_menu),
                small_button(self.t("delete_result"), self.on_delete_finished_game),
            ]
        )

        screen = toga.Box(children=children, direction=COLUMN, margin=SCREEN_MARGIN, gap=12)
        self.show(toga.ScrollContainer(content=screen, horizontal=False), animation)

    async def on_delete_finished_game(self, widget: toga.Widget, **kwargs: object) -> None:
        finished = self.finished_game
        if finished is None or not self.storage.is_saved(finished.saved_game):
            return

        if await self.confirm_deleting(finished.saved_game):
            self.finished_game = None
            self.show_menu()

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
                self.on_time_up()

    def on_time_up(self) -> None:
        """A word on screen may still be finished for half a point; otherwise the game ends."""
        game = self.game
        assert game is not None

        if self.is_game_screen_shown and game.current_word is not None:
            game.start_overtime()
            haptics.warning()
            self.show_game()
        else:
            self.finish_game()


def main():
    return Samu()
