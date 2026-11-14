"""Draw Samu's app icon: a dark, low-poly (prism-style) cave, and export every size Briefcase needs.

Usage: uv run python tools/make_icon.py

Writes icons/samu-<size>.png for iOS (and its splash screen) and icons/samu.icns for macOS.
"""

import itertools
import math
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ICONS_DIRECTORY = Path(__file__).resolve().parent.parent / "icons"
PNG_SIZES = [20, 29, 40, 58, 60, 76, 80, 87, 120, 152, 167, 180, 640, 1024, 1280, 1920]
ICNS_SIZES = [16, 32, 128, 256, 512]

RENDER_SIZE = 2048
FINAL_SIZE = 1024
MESH_CELLS = 15
VERTEX_JITTER = 0.32
FACET_DEPTH = 0.55
LIGHT_DIRECTION = (-0.45, -0.6, 0.66)
SEED = 7

Color = tuple[float, float, float]

SKY_TOP: Color = (10, 14, 34)
SKY_HORIZON: Color = (34, 40, 86)
ROCK_LIGHT: Color = (62, 76, 104)
ROCK_DARK: Color = (26, 32, 50)
GROUND: Color = (18, 22, 34)
CAVE_RIM: Color = (20, 22, 34)
CAVE_DEPTH: Color = (5, 5, 9)
CAVE_GLIMMER: Color = (66, 38, 20)

RIDGE = [
    (0.0, 0.40),
    (0.16, 0.27),
    (0.33, 0.33),
    (0.52, 0.13),
    (0.72, 0.28),
    (0.86, 0.21),
    (1.0, 0.30),
]
CAVE_CENTER_X = 0.5
CAVE_FLOOR_Y = 0.86
CAVE_HALF_WIDTH = 0.27
CAVE_HEIGHT = 0.44
CAVE_VANISHING_POINT = (0.53, 0.70)
ARCH_SEGMENTS = 11
ARCH_ROUGHNESS = 0.12
TUNNEL_RING_SCALES = [1.0, 0.78, 0.57, 0.38, 0.2]


def mix(first: Color, second: Color, amount: float) -> Color:
    amount = max(0.0, min(1.0, amount))
    red, green, blue = (a + (b - a) * amount for a, b in zip(first, second, strict=True))

    return red, green, blue


def ridge_height(x: float) -> float:
    for (left_x, left_y), (right_x, right_y) in itertools.pairwise(RIDGE):
        if left_x <= x <= right_x:
            return left_y + (right_y - left_y) * (x - left_x) / (right_x - left_x)

    return RIDGE[-1][1]


def scene_color(x: float, y: float) -> Color:
    """The flat color of the sky, rock and ground at a point, before facet shading."""
    if y >= CAVE_FLOOR_Y:
        return mix(GROUND, CAVE_DEPTH, (y - CAVE_FLOOR_Y) / (1 - CAVE_FLOOR_Y) * 0.6)

    ridge = ridge_height(x)
    if y < ridge:
        return mix(SKY_TOP, SKY_HORIZON, y / ridge)

    return mix(ROCK_LIGHT, ROCK_DARK, (y - ridge) / (1 - ridge) * 0.9 + x * 0.25)


def cave_outline(scale: float, roughness: list[float]) -> list[tuple[float, float]]:
    """The cave mouth's rough arch, shrunk by `scale` towards the vanishing point deep inside."""
    vanishing_x, vanishing_y = CAVE_VANISHING_POINT
    arch = [
        (
            CAVE_CENTER_X
            + CAVE_HALF_WIDTH * roughness[step] * math.cos(math.pi * step / ARCH_SEGMENTS),
            CAVE_FLOOR_Y - CAVE_HEIGHT * roughness[step] * math.sin(math.pi * step / ARCH_SEGMENTS),
        )
        for step in range(ARCH_SEGMENTS + 1)
    ]

    return [
        (vanishing_x + (x - vanishing_x) * scale, vanishing_y + (y - vanishing_y) * scale)
        for x, y in arch
    ]


def draw_cave(draw: ImageDraw.ImageDraw, rng: random.Random) -> None:
    """A faceted tunnel: rings of triangles that darken towards a faint glow far inside."""

    def fill(corners: list[tuple[float, float]], color: Color) -> None:
        shade = rng.uniform(0.82, 1.18)
        draw.polygon(
            [(x * RENDER_SIZE, y * RENDER_SIZE) for x, y in corners],
            fill=tuple(min(255, int(channel * shade)) for channel in color),
        )

    outlines = [
        cave_outline(
            scale,
            roughness=[
                rng.uniform(1 - ARCH_ROUGHNESS, 1 + ARCH_ROUGHNESS)
                for _ in range(ARCH_SEGMENTS + 1)
            ],
        )
        for scale in TUNNEL_RING_SCALES
    ]
    for ring_index, (outer, inner) in enumerate(itertools.pairwise(outlines)):
        ring_color = mix(CAVE_RIM, CAVE_DEPTH, ring_index / (len(outlines) - 2))
        closed_outer = [*outer, outer[0]]
        closed_inner = [*inner, inner[0]]
        for corner in range(len(closed_outer) - 1):
            fill([closed_outer[corner], closed_outer[corner + 1], closed_inner[corner]], ring_color)
            fill(
                [closed_outer[corner + 1], closed_inner[corner + 1], closed_inner[corner]],
                ring_color,
            )

    innermost = outlines[-1]
    for corner in range(len(innermost)):
        next_corner = innermost[(corner + 1) % len(innermost)]
        fill([CAVE_VANISHING_POINT, innermost[corner], next_corner], CAVE_GLIMMER)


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
        normal = tuple(-component for component in normal)

    lighting = sum(n / length * light for n, light in zip(normal, LIGHT_DIRECTION, strict=True))
    return 0.72 + 0.42 * lighting


def triangles(rows: list[list[tuple[float, float, float]]]):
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


def draw_stars(draw: ImageDraw.ImageDraw, rng: random.Random) -> None:
    for _ in range(14):
        x = rng.uniform(0.04, 0.96)
        y = rng.uniform(0.03, ridge_height(x) - 0.05)
        radius = rng.uniform(0.0025, 0.006) * RENDER_SIZE
        brightness = int(rng.uniform(150, 235))
        center = (x * RENDER_SIZE, y * RENDER_SIZE)
        draw.ellipse(
            [center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius],
            fill=(brightness, brightness, min(255, brightness + 20)),
        )


def render_icon() -> Image.Image:
    rng = random.Random(SEED)
    image = Image.new("RGB", (RENDER_SIZE, RENDER_SIZE))
    draw = ImageDraw.Draw(image)

    for triangle in triangles(mesh_vertices(rng)):
        centroid_x = sum(vertex[0] for vertex in triangle) / 3
        centroid_y = sum(vertex[1] for vertex in triangle) / 3
        shade = facet_brightness(triangle)
        red, green, blue = (
            min(255, int(channel * shade)) for channel in scene_color(centroid_x, centroid_y)
        )
        corners = [(x * RENDER_SIZE, y * RENDER_SIZE) for x, y, _ in triangle]
        draw.polygon(corners, fill=(red, green, blue))

    draw_cave(draw, rng)
    draw_stars(draw, rng)

    return image.resize((FINAL_SIZE, FINAL_SIZE), Image.Resampling.LANCZOS)


def export(icon: Image.Image) -> None:
    ICONS_DIRECTORY.mkdir(exist_ok=True)
    for size in PNG_SIZES:
        icon.resize((size, size), Image.Resampling.LANCZOS).save(
            ICONS_DIRECTORY / f"samu-{size}.png"
        )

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
