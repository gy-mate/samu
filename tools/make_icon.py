"""Draw Samu's app icon, a low-poly (prism-style) cave entrance, in every size Briefcase needs.

Usage: uv run python tools/make_icon.py

Writes into icons/:
- samu-<size>.png for iOS (and its splash screen) and Linux;
- samu-round-<size>.png, samu-square-<size>.png (also the splash screen) and
  samu-adaptive-<size>.png for Android;
- samu.icns for macOS and samu.ico for Windows.
"""

import itertools
import math
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ICONS_DIRECTORY = Path(__file__).resolve().parent.parent / "icons"
IOS_SIZES = [20, 29, 40, 58, 60, 76, 80, 87, 120, 152, 167, 180, 640, 1024, 1280, 1920]
LINUX_SIZES = [16, 32, 64, 128, 256, 512]
ICNS_SIZES = [16, 32, 128, 256, 512]
ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
ANDROID_LAUNCHER_SIZES = [48, 72, 96, 144, 192]
ANDROID_SPLASH_SIZES = [320, 480, 640, 960, 1280]
ANDROID_ADAPTIVE_SIZES = [108, 162, 216, 324, 432]

# Android masks an adaptive icon's 108 dp layer down to its middle 72 dp. The icon fills this
# share of the layer, over a blurred copy of itself, so little of the cave is cut off.
ADAPTIVE_ICON_SHARE = 0.8
ADAPTIVE_BACKDROP_BLUR = 0.04

RENDER_SIZE = 2048
FINAL_SIZE = 1024
SEED = 11

Color = tuple[float, float, float]
Point = tuple[float, float]

# Light falls from the top left. In 3D for the rock mesh, in 2D for the cave's own facets.
LIGHT_DIRECTION = (-0.45, -0.6, 0.66)
LIGHT_DIRECTION_2D = (-0.6, -0.8)

MESH_CELLS = 9
VERTEX_JITTER = 0.34
FACET_DEPTH = 0.6

ROCK_LIGHT: Color = (104, 118, 152)
ROCK_DARK: Color = (58, 68, 98)
GROUND_NEAR: Color = (78, 82, 104)
GROUND_FAR: Color = (50, 54, 72)
LIP: Color = (92, 104, 136)
CAVE_WALL: Color = (52, 56, 80)
CAVE_DEPTH: Color = (16, 17, 26)
STALACTITE: Color = (88, 98, 128)
BOULDER: Color = (96, 106, 134)
LOG: Color = (92, 58, 36)
FLAME_OUTER: Color = (226, 92, 38)
FLAME_MIDDLE: Color = (246, 150, 52)
FLAME_INNER: Color = (255, 214, 102)
GLOW: tuple[int, int, int] = (255, 150, 70)

CAVE_CENTER_X = 0.5
CAVE_FLOOR_Y = 0.85
CAVE_HALF_WIDTH = 0.4
CAVE_HEIGHT = 0.66
CAVE_VANISHING_POINT = (0.51, 0.6)
ARCH_SEGMENTS = 13
ARCH_ROUGHNESS = 0.07
LIP_SCALE = 1.12
TUNNEL_RING_SCALES = [1.0, 0.81, 0.64, 0.49, 0.36, 0.2]

# Hanging from the arch: (position along it from 0 = right foot to 1 = left foot,
# half of the base's span in the same units, length).
STALACTITES = [
    (0.33, 0.022, 0.09),
    (0.45, 0.026, 0.16),
    (0.55, 0.02, 0.1),
    (0.66, 0.016, 0.06),
]
# Resting at the entrance: (center x, center y, radius).
BOULDERS = [(0.1, 0.87, 0.075), (0.9, 0.885, 0.065), (0.23, 0.92, 0.035), (0.78, 0.925, 0.032)]

# The bonfire sits on the tunnel floor, a little inside the entrance.
FIRE_BASE = (0.5, 0.79)
FIRE_WIDTH = 0.17
FIRE_HEIGHT = 0.21
# Soft light around the fire: (radius, opacity) of each low-poly ring, outermost first.
GLOW_RINGS = [(0.3, 16), (0.21, 22), (0.13, 30), (0.07, 38)]
GLOW_BLUR = 0.025
GLOW_CORNERS = 9


def mix(first: Color, second: Color, amount: float) -> Color:
    amount = max(0.0, min(1.0, amount))
    red, green, blue = (a + (b - a) * amount for a, b in zip(first, second, strict=True))

    return red, green, blue


def shaded(color: Color, brightness: float) -> tuple[int, int, int]:
    red, green, blue = (max(0, min(255, int(channel * brightness))) for channel in color)

    return red, green, blue


def facing_light(direction: Point) -> float:
    """How much a face pointing in the given 2D direction faces the light, from -1 to 1."""
    length = math.hypot(*direction) or 1
    return (direction[0] * LIGHT_DIRECTION_2D[0] + direction[1] * LIGHT_DIRECTION_2D[1]) / length


class Canvas:
    def __init__(self, rng: random.Random):
        self.image = Image.new("RGB", (RENDER_SIZE, RENDER_SIZE))
        self.draw = ImageDraw.Draw(self.image)
        self.rng = rng

    def polygon(self, corners: list[Point], color: Color, brightness: float = 1.0) -> None:
        """Fill a facet; a little random variation keeps neighbouring facets apart."""
        jittered_brightness = brightness * self.rng.uniform(0.94, 1.06)
        self.draw.polygon(
            [(x * RENDER_SIZE, y * RENDER_SIZE) for x, y in corners],
            fill=shaded(color, jittered_brightness),
        )


# ----------------------------------------------------------------------------- rock face


def rock_color(x: float, y: float) -> Color:
    if y >= CAVE_FLOOR_Y:
        return mix(GROUND_NEAR, GROUND_FAR, (y - CAVE_FLOOR_Y) / (1 - CAVE_FLOOR_Y))

    return mix(ROCK_LIGHT, ROCK_DARK, y * 0.7 + x * 0.35)


def mesh_vertices(rng: random.Random) -> list[list[tuple[float, float, float]]]:
    """A grid of (x, y, height) points, jittered inside the square but pinned at its edges."""
    cell = 1 / MESH_CELLS
    rows = []
    for row in range(MESH_CELLS + 1):
        vertices = []
        for column in range(MESH_CELLS + 1):
            x = column * cell
            y = row * cell
            if 0 < column < MESH_CELLS:
                x += rng.uniform(-VERTEX_JITTER, VERTEX_JITTER) * cell
            if 0 < row < MESH_CELLS:
                y += rng.uniform(-VERTEX_JITTER, VERTEX_JITTER) * cell
            vertices.append((x, y, rng.uniform(0, FACET_DEPTH) * cell))
        rows.append(vertices)

    return rows


def mesh_triangles(rows: list[list[tuple[float, float, float]]]):
    for row in range(MESH_CELLS):
        for column in range(MESH_CELLS):
            top_left = rows[row][column]
            top_right = rows[row][column + 1]
            bottom_left = rows[row + 1][column]
            bottom_right = rows[row + 1][column + 1]
            if (row + column) % 2 == 0:
                yield [top_left, top_right, bottom_right]
                yield [top_left, bottom_right, bottom_left]
            else:
                yield [top_left, top_right, bottom_left]
                yield [top_right, bottom_right, bottom_left]


def facet_brightness(triangle: list[tuple[float, float, float]]) -> float:
    """Lambert shading of the tilted triangle, which gives each facet its own shade."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = triangle
    edge_1 = (bx - ax, by - ay, bz - az)
    edge_2 = (cx - ax, cy - ay, cz - az)
    normal = (
        edge_1[1] * edge_2[2] - edge_1[2] * edge_2[1],
        edge_1[2] * edge_2[0] - edge_1[0] * edge_2[2],
        edge_1[0] * edge_2[1] - edge_1[1] * edge_2[0],
    )
    length = math.hypot(*normal) or 1
    if normal[2] < 0:
        normal = (-normal[0], -normal[1], -normal[2])

    lighting = sum(n / length * light for n, light in zip(normal, LIGHT_DIRECTION, strict=True))
    return 0.64 + 0.55 * lighting


def draw_rock_face(canvas: Canvas) -> None:
    for triangle in mesh_triangles(mesh_vertices(canvas.rng)):
        centroid_x = sum(vertex[0] for vertex in triangle) / 3
        centroid_y = sum(vertex[1] for vertex in triangle) / 3
        corners = [(x, y) for x, y, _ in triangle]
        canvas.polygon(corners, rock_color(centroid_x, centroid_y), facet_brightness(triangle))


# ------------------------------------------------------------------------------- the cave


def cave_outline(scale: float, roughness: list[float]) -> list[Point]:
    """The rough arch of the entrance, from its right foot over the top to its left foot,
    scaled by `scale` around the vanishing point deep inside."""
    vanishing_x, vanishing_y = CAVE_VANISHING_POINT
    arch = []
    for step in range(ARCH_SEGMENTS + 1):
        angle = math.pi * step / ARCH_SEGMENTS
        x = CAVE_CENTER_X + CAVE_HALF_WIDTH * roughness[step] * math.cos(angle)
        y = CAVE_FLOOR_Y - CAVE_HEIGHT * roughness[step] * math.sin(angle)
        arch.append(
            (vanishing_x + (x - vanishing_x) * scale, vanishing_y + (y - vanishing_y) * scale)
        )

    return arch


def outward_direction(first: Point, second: Point) -> Point:
    """Which way the edge between two outline points faces, away from the cave's inside."""
    middle_x = (first[0] + second[0]) / 2
    middle_y = (first[1] + second[1]) / 2
    return middle_x - CAVE_VANISHING_POINT[0], middle_y - CAVE_VANISHING_POINT[1]


def draw_ring(
    canvas: Canvas, outer: list[Point], inner: list[Point], color: Color, faces_inward: bool
) -> None:
    """A band of facets between two closed outlines, each lit by the way it faces."""
    closed_outer = [*outer, outer[0]]
    closed_inner = [*inner, inner[0]]
    for corner in range(len(outer)):
        outward = outward_direction(closed_outer[corner], closed_outer[corner + 1])
        face_direction = (-outward[0], -outward[1]) if faces_inward else outward
        brightness = 0.8 + 0.5 * facing_light(face_direction)
        canvas.polygon(
            [closed_outer[corner], closed_outer[corner + 1], closed_inner[corner]],
            color,
            brightness,
        )
        canvas.polygon(
            [closed_outer[corner + 1], closed_inner[corner + 1], closed_inner[corner]],
            color,
            brightness * 0.93,
        )


def point_along(outline: list[Point], fraction: float) -> Point:
    """The point at a fraction of the outline's corners, between them where it falls there."""
    position = fraction * (len(outline) - 1)
    index = min(len(outline) - 2, int(position))
    (first_x, first_y), (second_x, second_y) = outline[index], outline[index + 1]
    within = position - index

    return first_x + (second_x - first_x) * within, first_y + (second_y - first_y) * within


def draw_stalactite(
    canvas: Canvas, mouth: list[Point], position: float, half_span: float, length: float
) -> None:
    """A two-faced spike hanging from the arch's edge: lit on its left, in shadow on its right."""
    base_right = point_along(mouth, position - half_span)
    base_left = point_along(mouth, position + half_span)
    ridge = point_along(mouth, position + half_span * 0.15)
    tip = ((base_left[0] + base_right[0]) / 2, max(base_left[1], base_right[1]) + length)
    canvas.polygon([base_left, ridge, tip], STALACTITE, 1.15)
    canvas.polygon([ridge, base_right, tip], STALACTITE, 0.68)


def draw_boulder(canvas: Canvas, center_x: float, center_y: float, radius: float) -> None:
    """A low-poly rock: a fan of facets around an off-centre peak, lit from the top left."""
    corner_count = 7
    corners = []
    for corner in range(corner_count):
        angle = 2 * math.pi * corner / corner_count + canvas.rng.uniform(-0.25, 0.25)
        corner_radius = radius * canvas.rng.uniform(0.82, 1.12)
        y = center_y + math.sin(angle) * corner_radius * 0.7
        corners.append(
            (center_x + math.cos(angle) * corner_radius, min(y, center_y + radius * 0.35))
        )

    peak = (center_x - radius * 0.18, center_y - radius * 0.3)
    for first, second in itertools.pairwise([*corners, corners[0]]):
        middle = ((first[0] + second[0]) / 2, (first[1] + second[1]) / 2)
        direction = (middle[0] - peak[0], middle[1] - peak[1])
        canvas.polygon([peak, first, second], BOULDER, 0.86 + 0.4 * facing_light(direction))


def draw_cave(canvas: Canvas) -> None:
    roughness = [
        canvas.rng.uniform(1 - ARCH_ROUGHNESS, 1 + ARCH_ROUGHNESS) for _ in range(ARCH_SEGMENTS + 1)
    ]
    lip = cave_outline(LIP_SCALE, roughness)
    rings = [cave_outline(scale, roughness) for scale in TUNNEL_RING_SCALES]

    draw_ring(canvas, lip, rings[0], LIP, faces_inward=False)
    for ring_index, (outer, inner) in enumerate(itertools.pairwise(rings)):
        depth = ring_index / (len(rings) - 2)
        draw_ring(canvas, outer, inner, mix(CAVE_WALL, CAVE_DEPTH, depth), faces_inward=True)

    innermost = rings[-1]
    for first, second in itertools.pairwise([*innermost, innermost[0]]):
        canvas.polygon([CAVE_VANISHING_POINT, first, second], CAVE_DEPTH)

    for position, width, length in STALACTITES:
        draw_stalactite(canvas, rings[0], position, width, length)

    for center_x, center_y, radius in BOULDERS:
        draw_boulder(canvas, center_x, center_y, radius)

    draw_glow(canvas)
    draw_bonfire(canvas)


def draw_glow(canvas: Canvas) -> None:
    """Warm, see-through low-poly rings around the fire that tint the cave around it."""
    overlay = Image.new("RGBA", canvas.image.size, (0, 0, 0, 0))
    overlay_draw = ImageDraw.Draw(overlay)
    center_x, center_y = FIRE_BASE[0], FIRE_BASE[1] - FIRE_HEIGHT * 0.4
    for radius, opacity in GLOW_RINGS:
        corners = []
        for corner in range(GLOW_CORNERS):
            angle = 2 * math.pi * corner / GLOW_CORNERS + canvas.rng.uniform(-0.15, 0.15)
            corner_radius = radius * canvas.rng.uniform(0.9, 1.08)
            corners.append(
                (
                    (center_x + math.cos(angle) * corner_radius) * RENDER_SIZE,
                    (center_y + math.sin(angle) * corner_radius * 0.8) * RENDER_SIZE,
                )
            )
        overlay_draw.polygon(corners, fill=(*GLOW, opacity))

    overlay = overlay.filter(ImageFilter.GaussianBlur(GLOW_BLUR * RENDER_SIZE))
    canvas.image = Image.alpha_composite(canvas.image.convert("RGBA"), overlay).convert("RGB")
    canvas.draw = ImageDraw.Draw(canvas.image)


def draw_bonfire(canvas: Canvas) -> None:
    """Two crossed logs and layered two-faced flames, each face lit on its left."""
    base_x, base_y = FIRE_BASE
    half_width = FIRE_WIDTH / 2
    log_height = FIRE_HEIGHT * 0.12

    for direction in (-1, 1):
        far_end = (base_x + direction * half_width, base_y - log_height * 1.4)
        near_end = (base_x - direction * half_width, base_y + log_height * 0.3)
        thickness = log_height / 2
        canvas.polygon(
            [
                (far_end[0], far_end[1] - thickness),
                (near_end[0], near_end[1] - thickness),
                (near_end[0], near_end[1] + thickness),
                (far_end[0], far_end[1] + thickness),
            ],
            LOG,
            1.0 if direction < 0 else 0.8,
        )

    flame_base_y = base_y - log_height
    for color, width_share, height_share in (
        (FLAME_OUTER, 1.0, 1.0),
        (FLAME_MIDDLE, 0.7, 0.72),
        (FLAME_INNER, 0.4, 0.45),
    ):
        flame_half_width = half_width * 0.85 * width_share
        left = (base_x - flame_half_width, flame_base_y)
        right = (base_x + flame_half_width, flame_base_y)
        tip = (base_x + flame_half_width * 0.15, flame_base_y - FIRE_HEIGHT * height_share)
        middle = (base_x - flame_half_width * 0.1, flame_base_y)
        canvas.polygon([left, middle, tip], color, 1.08)
        canvas.polygon([middle, right, tip], color, 0.88)

    for side, height_share in ((-1, 0.62), (1, 0.5)):
        tongue_base = base_x + side * half_width * 0.55
        tongue_tip = (
            tongue_base + side * half_width * 0.25,
            flame_base_y - FIRE_HEIGHT * height_share,
        )
        canvas.polygon(
            [
                (tongue_base - half_width * 0.2, flame_base_y),
                (tongue_base + half_width * 0.2, flame_base_y),
                tongue_tip,
            ],
            FLAME_OUTER,
            0.95,
        )


def render_icon() -> Image.Image:
    canvas = Canvas(random.Random(SEED))
    draw_rock_face(canvas)
    draw_cave(canvas)

    return canvas.image.resize((FINAL_SIZE, FINAL_SIZE), Image.Resampling.LANCZOS)


# --------------------------------------------------------------------------------- export


def resized(icon: Image.Image, size: int) -> Image.Image:
    return icon.resize((size, size), Image.Resampling.LANCZOS)


def round_icon(icon: Image.Image) -> Image.Image:
    """The icon cut to a circle, for Android's round launcher icons."""
    mask = Image.new("L", icon.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, icon.width - 1, icon.height - 1), fill=255)
    rounded = icon.convert("RGBA")
    rounded.putalpha(mask)

    return rounded


def adaptive_icon(icon: Image.Image) -> Image.Image:
    """Android's adaptive-icon layer: the icon, a bit smaller, over a blurred copy of itself."""
    layer = icon.filter(ImageFilter.GaussianBlur(icon.width * ADAPTIVE_BACKDROP_BLUR))
    inner_size = round(icon.width * ADAPTIVE_ICON_SHARE)
    offset = (icon.width - inner_size) // 2
    layer.paste(resized(icon, inner_size), (offset, offset))

    return layer


def export(icon: Image.Image) -> None:
    ICONS_DIRECTORY.mkdir(exist_ok=True)
    for size in sorted(set(IOS_SIZES + LINUX_SIZES)):
        resized(icon, size).save(ICONS_DIRECTORY / f"samu-{size}.png")

    round_launcher_icon = round_icon(icon)
    for size in ANDROID_LAUNCHER_SIZES:
        resized(round_launcher_icon, size).save(ICONS_DIRECTORY / f"samu-round-{size}.png")

    for size in ANDROID_LAUNCHER_SIZES + ANDROID_SPLASH_SIZES:
        resized(icon, size).save(ICONS_DIRECTORY / f"samu-square-{size}.png")

    adaptive_layer = adaptive_icon(icon)
    for size in ANDROID_ADAPTIVE_SIZES:
        resized(adaptive_layer, size).save(ICONS_DIRECTORY / f"samu-adaptive-{size}.png")

    icon.save(ICONS_DIRECTORY / "samu.ico", sizes=[(size, size) for size in ICO_SIZES])

    with tempfile.TemporaryDirectory() as temporary_directory:
        iconset = Path(temporary_directory) / "samu.iconset"
        iconset.mkdir()
        for size in ICNS_SIZES:
            for scale in (1, 2):
                file_name = f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"
                pixels = size * scale
                icon.resize((pixels, pixels), Image.Resampling.LANCZOS).save(iconset / file_name)

        icns_path = Path(temporary_directory) / "samu.icns"
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(icns_path)], check=True)
        shutil.copy(icns_path, ICONS_DIRECTORY / "samu.icns")


if __name__ == "__main__":
    export(render_icon())
