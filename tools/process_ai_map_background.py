import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pygame

from frontier_rts.config import MAP_HEIGHT, MAP_WIDTH, TILE_SIZE


SOURCE = ROOT / "assets" / "generated" / "source" / "ai_mission_map_background.png"
OUT = ROOT / "assets" / "generated" / "processed" / "mission_map_ai_background.png"


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"Missing source image: {SOURCE}")
    pygame.init()
    pygame.display.set_mode((1, 1))
    source = pygame.image.load(SOURCE).convert()
    square = _center_square(source)
    target_size = (MAP_WIDTH * TILE_SIZE, MAP_HEIGHT * TILE_SIZE)
    # Reduce noise first, then scale up with nearest-neighbor so it stays chunky.
    # A generated full-map painting has richer color than a terrain tile sheet;
    # posterize it instead of forcing it into a tiny fixed palette.
    mid = pygame.transform.smoothscale(square, (1024, 1024))
    mid = _readability_grade(mid)
    final = pygame.transform.scale(mid, target_size)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(final, OUT)
    pygame.quit()


def _center_square(surface: pygame.Surface) -> pygame.Surface:
    width, height = surface.get_size()
    side = min(width, height)
    rect = pygame.Rect((width - side) // 2, (height - side) // 2, side, side)
    out = pygame.Surface((side, side))
    out.blit(surface, (0, 0), rect)
    return out


def _readability_grade(surface: pygame.Surface) -> pygame.Surface:
    out = pygame.Surface(surface.get_size())
    width, height = surface.get_size()
    for y in range(height):
        for x in range(width):
            r, g, b, _ = surface.get_at((x, y))
            r, g, b = _grade_color(r, g, b)
            out.set_at((x, y), (r, g, b))
    return out


def _grade_color(r: int, g: int, b: int) -> tuple[int, int, int]:
    lift = 4
    contrast = 1.08
    saturation = 1.25
    step = 24

    rr = 128 + (r - 128) * contrast + lift
    gg = 128 + (g - 128) * contrast + lift
    bb = 128 + (b - 128) * contrast + lift
    lum = rr * 0.30 + gg * 0.59 + bb * 0.11
    rr = lum + (rr - lum) * saturation
    gg = lum + (gg - lum) * saturation
    bb = lum + (bb - lum) * saturation

    if gg > rr + 8 and gg > bb + 4:
        rr *= 0.90
        gg *= 1.10
        bb *= 0.92
    elif bb > rr + 10 and gg > rr - 4:
        rr *= 0.82
        gg *= 1.10
        bb *= 1.18
    elif rr > gg + 8 and gg > bb - 2:
        rr *= 1.04
        bb *= 0.92

    return (_posterize(rr, step), _posterize(gg, step), _posterize(bb, step))


def _posterize(value: float, step: int) -> int:
    return max(0, min(255, int(round(value / step) * step)))


if __name__ == "__main__":
    main()
