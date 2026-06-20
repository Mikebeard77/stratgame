import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pygame


IN_DIR = ROOT / "assets" / "generated" / "processed"

PALETTES = {
    "terrain_grass": [
        (25, 68, 35),
        (37, 91, 40),
        (55, 118, 47),
        (80, 137, 58),
        (105, 146, 71),
    ],
    "terrain_dirt": [
        (74, 53, 35),
        (96, 68, 40),
        (122, 86, 48),
        (146, 105, 58),
        (160, 120, 70),
    ],
    "terrain_water": [
        (13, 50, 58),
        (18, 69, 76),
        (26, 91, 94),
        (39, 116, 109),
        (82, 139, 123),
    ],
    "terrain_forest": [
        (9, 36, 24),
        (17, 58, 31),
        (25, 82, 39),
        (39, 108, 48),
        (67, 133, 54),
        (77, 63, 38),
    ],
}

MATERIAL_DOWNSCALE = {
    "terrain_grass": 64,
    "terrain_dirt": 96,
    "terrain_water": 96,
    "terrain_forest": 96,
}

SPRITE_NAMES = ["worker", "soldier", "raider", "town_hall", "barracks", "warcamp", "gold_mine"]


def main() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    for name, palette in PALETTES.items():
        src = IN_DIR / f"{name}.png"
        if not src.exists():
            continue
        surface = pygame.image.load(src).convert()
        styled = _quiet_material(surface, palette, MATERIAL_DOWNSCALE.get(name, 96))
        pygame.image.save(styled, IN_DIR / f"{name}_clean.png")

    for name in SPRITE_NAMES:
        src = IN_DIR / f"{name}.png"
        if not src.exists():
            continue
        surface = pygame.image.load(src).convert_alpha()
        pygame.image.save(_clarify_sprite(surface), IN_DIR / f"{name}_clean.png")
    pygame.quit()


def _quiet_material(surface: pygame.Surface, palette: list[tuple[int, int, int]], downscale: int) -> pygame.Surface:
    small = pygame.transform.smoothscale(surface, (downscale, downscale))
    small = _map_to_palette(small, palette)
    return pygame.transform.scale(small, surface.get_size())


def _map_to_palette(surface: pygame.Surface, palette: list[tuple[int, int, int]]) -> pygame.Surface:
    out = pygame.Surface(surface.get_size())
    width, height = surface.get_size()
    for y in range(height):
        for x in range(width):
            r, g, b, _a = surface.get_at((x, y))
            color = min(palette, key=lambda p: _dist((r, g, b), p))
            out.set_at((x, y), color)
    return out


def _clarify_sprite(surface: pygame.Surface) -> pygame.Surface:
    width, height = surface.get_size()
    out = pygame.Surface((width, height), pygame.SRCALPHA)
    for y in range(height):
        for x in range(width):
            r, g, b, a = surface.get_at((x, y))
            if a == 0:
                continue
            # Slightly compress noisy midtones while preserving faction colors and highlights.
            lum = (r * 30 + g * 59 + b * 11) // 100
            if lum < 54:
                r, g, b = max(0, r - 10), max(0, g - 10), max(0, b - 10)
            elif lum > 150:
                r, g, b = min(255, r + 18), min(255, g + 18), min(255, b + 18)
            else:
                r, g, b = min(255, int(r * 1.08)), min(255, int(g * 1.08)), min(255, int(b * 1.08))
            out.set_at((x, y), (r, g, b, a))
    return out


def _dist(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


if __name__ == "__main__":
    main()
