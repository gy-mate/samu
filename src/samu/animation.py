"""Looping Canvas animations: passing the phone between players, and record confetti."""

import asyncio
import math
import random
import time
from collections.abc import Callable
from dataclasses import dataclass

import toga
from toga.constants import Baseline
from toga.fonts import SYSTEM

FRAMES_PER_SECOND = 30

CONFETTI_COLORS = ["#e63946", "#f4a261", "#e9c46a", "#2a9d8f", "#457b9d", "#9b5de5", "#f15bb5"]
PLAYER_COLORS = ["#457b9d", "#e76f51"]

FrameDrawer = Callable[[toga.Canvas, float, float, float], None]


class CanvasAnimation:
    """Redraws a canvas about 30 times a second with a frame drawer until stopped."""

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
        started_at = time.monotonic()
        while True:
            self.canvas.root_state.drawing_actions.clear()
            self._draw_frame(self.canvas, time.monotonic() - started_at, self._width, self._height)
            self.canvas.redraw()
            await asyncio.sleep(1 / FRAMES_PER_SECOND)


def _centered_text(
    canvas: toga.Canvas, text: str, center_x: float, center_y: float, size: float, color: str
) -> None:
    font = toga.Font(family=SYSTEM, size=round(size), weight="bold")
    text_width, _ = canvas.measure_text(text, font=font)
    canvas.fill_style = color
    canvas.fill_text(text, center_x - text_width / 2, center_y, font=font, baseline=Baseline.MIDDLE)


def handover_drawer(from_name: str, to_name: str, to_index: int) -> FrameDrawer:
    """A phone flying in an arc from one player to the other, with a pulsing warning."""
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

        flight_duration = 1.6
        progress = (elapsed % flight_duration) / flight_duration
        eased_progress = 0.5 - math.cos(progress * math.pi) / 2
        phone_x = left_x + (right_x - left_x) * eased_progress
        phone_y = avatar_y - math.sin(eased_progress * math.pi) * height * 0.45
        phone_width = avatar_radius * 0.75
        phone_height = phone_width * 1.8

        with canvas.state():
            canvas.translate(phone_x, phone_y)
            canvas.rotate(eased_progress * 2 * math.pi)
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

        warning_scale = 1 + 0.15 * math.sin(elapsed * 6)
        _centered_text(canvas, "⚠️", width / 2, height * 0.16, 34 * warning_scale, "#e63946")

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
