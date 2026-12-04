"""Looping Canvas animations: passing the phone between players, and record confetti."""

import asyncio
import functools
import math
import random
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass

import toga
import toga.platform
from toga.constants import Baseline
from toga.fonts import SYSTEM

from samu import android
from samu.text_sizes import toga_size

FALLBACK_FRAMES_PER_SECOND = 60
LOWEST_PLAUSIBLE_FRAMES_PER_SECOND = 24

PHONE_FLIGHT_SECONDS = 1.4
PHONE_REST_SECONDS = 0.35
PHONE_FADE_SECONDS = 0.3
PHONE_LOOP_SECONDS = PHONE_FLIGHT_SECONDS + PHONE_REST_SECONDS + 2 * PHONE_FADE_SECONDS

CONFETTI_COLORS = ["#e63946", "#f4a261", "#e9c46a", "#2a9d8f", "#457b9d", "#9b5de5", "#f15bb5"]
PLAYER_COLORS = ["#457b9d", "#e76f51"]

FrameDrawer = Callable[[toga.Canvas, float, float, float], None]


@functools.cache
def screen_frames_per_second() -> int:
    """The highest refresh rate of the screen, e.g. 120 on a ProMotion iPhone."""
    try:
        frames_per_second = _platform_frames_per_second()
    except Exception:
        frames_per_second = None

    # Some platforms report 0 or 1 when they don't know (Windows' "hardware default").
    if frames_per_second is None or frames_per_second < LOWEST_PLAUSIBLE_FRAMES_PER_SECOND:
        return FALLBACK_FRAMES_PER_SECOND

    return round(frames_per_second)


def _platform_frames_per_second() -> float | None:
    platform = toga.platform.current_platform
    if platform in ("iOS", "macOS"):
        from rubicon.objc import ObjCClass

        screen_class = "UIScreen" if platform == "iOS" else "NSScreen"
        return ObjCClass(screen_class).mainScreen.maximumFramesPerSecond

    if android.is_android_backend():
        display = android.current_activity().getWindowManager().getDefaultDisplay()
        return max(mode.getRefreshRate() for mode in display.getSupportedModes())

    if toga.platform.backend == "toga_gtk":
        from gi.repository import Gdk  # ty: ignore[import-not-found]

        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        return monitor.get_refresh_rate() / 1000  # GTK reports millihertz.

    if sys.platform == "win32":
        import ctypes

        vertical_refresh_rate_index = 116  # VREFRESH for GetDeviceCaps.
        screen_device_context = ctypes.windll.user32.GetDC(None)
        try:
            return ctypes.windll.gdi32.GetDeviceCaps(
                screen_device_context, vertical_refresh_rate_index
            )
        finally:
            ctypes.windll.user32.ReleaseDC(None, screen_device_context)

    return None


class CanvasAnimation:
    """Redraws a canvas at the screen's refresh rate with a frame drawer until stopped."""

    def __init__(self, draw_frame: FrameDrawer, height: int = 220):
        self.canvas = toga.Canvas(height=height, flex=1, on_resize=self._on_resize)
        self._draw_frame = draw_frame
        self._width = 320.0
        self._height = float(height)
        self._task: asyncio.Task | None = None

    def _on_resize(self, widget: toga.Canvas, width: int, height: int, **kwargs: object) -> None:
        self._width = float(width)
        self._height = float(height)

    def start(self) -> None:
        self.stop()
        self._task = asyncio.create_task(self._run())

    def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            self._task = None

    async def _run(self) -> None:
        frame_duration = 1 / screen_frames_per_second()
        started_at = time.monotonic()
        next_frame_at = started_at
        while True:
            self.canvas.root_state.drawing_actions.clear()
            self._draw_frame(self.canvas, time.monotonic() - started_at, self._width, self._height)
            self.canvas.redraw()

            # Schedule against the clock rather than sleeping a fixed time, so frames don't drift.
            next_frame_at = max(next_frame_at + frame_duration, time.monotonic())
            await asyncio.sleep(next_frame_at - time.monotonic())


_text_widths: dict[tuple[str, int], float] = {}


def _centered_text(
    canvas: toga.Canvas, text: str, center_x: float, center_y: float, size: float, color: str
) -> None:
    font = toga.Font(family=SYSTEM, size=toga_size(size), weight="bold")
    width_key = (text, toga_size(size))
    if width_key not in _text_widths:
        _text_widths[width_key] = canvas.measure_text(text, font=font)[0]

    text_width = _text_widths[width_key]
    canvas.fill_style = color
    canvas.fill_text(text, center_x - text_width / 2, center_y, font=font, baseline=Baseline.MIDDLE)


def ease_in_out(progress: float) -> float:
    return 0.5 - math.cos(min(1.0, max(0.0, progress)) * math.pi) / 2


def phone_pose(
    elapsed: float, left_x: float, right_x: float, ground_y: float, height: float
) -> tuple[float, float, float, float]:
    """Where the phone is (x, y), how it's tilted and how big it is at a moment of the loop.

    It flies in an arc to the next player, rests there, shrinks away and grows back at the
    start, so the loop never jumps.
    """
    cycle_time = elapsed % PHONE_LOOP_SECONDS
    flight_end = PHONE_FLIGHT_SECONDS
    rest_end = flight_end + PHONE_REST_SECONDS
    shrink_end = rest_end + PHONE_FADE_SECONDS

    if cycle_time < flight_end:
        progress = ease_in_out(cycle_time / PHONE_FLIGHT_SECONDS)
        x = left_x + (right_x - left_x) * progress
        y = ground_y - math.sin(progress * math.pi) * height * 0.45
        return x, y, math.sin(progress * math.pi) * 0.7, 1.0

    if cycle_time < rest_end:
        return right_x, ground_y, 0.0, 1.0

    if cycle_time < shrink_end:
        return right_x, ground_y, 0.0, 1 - ease_in_out((cycle_time - rest_end) / PHONE_FADE_SECONDS)

    return left_x, ground_y, 0.0, ease_in_out((cycle_time - shrink_end) / PHONE_FADE_SECONDS)


def handover_drawer(from_name: str, to_name: str, to_index: int) -> FrameDrawer:
    """A phone flying in an arc from one player to the other."""
    from_color = PLAYER_COLORS[1 - to_index]
    to_color = PLAYER_COLORS[to_index]

    def draw(canvas: toga.Canvas, elapsed: float, width: float, height: float) -> None:
        avatar_radius = min(width, height) * 0.13
        left_x = width * 0.18
        right_x = width * 0.82
        avatar_y = height * 0.62

        for center_x, name, color in (
            (left_x, from_name, from_color),
            (right_x, to_name, to_color),
        ):
            with canvas.fill(color=color):
                canvas.arc(center_x, avatar_y, avatar_radius)
            _centered_text(canvas, name[:1].upper(), center_x, avatar_y, avatar_radius, "white")
            _centered_text(canvas, name, center_x, avatar_y + avatar_radius * 1.6, 16, color)

        phone_x, phone_y, tilt, scale = phone_pose(elapsed, left_x, right_x, avatar_y, height)
        phone_width = avatar_radius * 0.75 * scale
        phone_height = phone_width * 1.8
        if scale <= 0:
            return

        with canvas.state():
            canvas.translate(phone_x, phone_y)
            canvas.rotate(tilt)
            with canvas.fill(color="#222222"):
                canvas.round_rect(
                    -phone_width / 2, -phone_height / 2, phone_width, phone_height, phone_width / 5
                )
            with canvas.fill(color="#8ecae6"):
                canvas.rect(
                    -phone_width * 0.38,
                    -phone_height * 0.38,
                    phone_width * 0.76,
                    phone_height * 0.7,
                )

    return draw


@dataclass
class _Confetto:
    x: float
    phase: float
    fall_speed: float
    spin_speed: float
    size: float
    color: str


def confetti_drawer(seed: int | None = None) -> FrameDrawer:
    """Falling, spinning confetti around a bouncing trophy."""
    rng = random.Random(seed)
    confetti = [
        _Confetto(
            x=rng.random(),
            phase=rng.random(),
            fall_speed=rng.uniform(0.25, 0.6),
            spin_speed=rng.uniform(2, 7),
            size=rng.uniform(6, 13),
            color=rng.choice(CONFETTI_COLORS),
        )
        for _ in range(70)
    ]

    def draw(canvas: toga.Canvas, elapsed: float, width: float, height: float) -> None:
        for confetto in confetti:
            fall_progress = (confetto.phase + elapsed * confetto.fall_speed) % 1.0
            sway = math.sin(elapsed * 2 + confetto.phase * 10) * 18
            confetto_x = confetto.x * width + sway
            confetto_y = fall_progress * (height + 40) - 20

            with canvas.state():
                canvas.translate(confetto_x, confetto_y)
                canvas.rotate(elapsed * confetto.spin_speed)
                with canvas.fill(color=confetto.color):
                    canvas.rect(
                        -confetto.size / 2, -confetto.size / 4, confetto.size, confetto.size / 2
                    )

        bounce = abs(math.sin(elapsed * 3.2)) * height * 0.12
        trophy_size = min(width, height) * 0.32
        _centered_text(canvas, "🏆", width / 2, height * 0.55 - bounce, trophy_size, "#e9c46a")

    return draw
