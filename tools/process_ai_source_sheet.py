import os
import sys
from collections import deque
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pygame


SOURCE = ROOT / "assets" / "generated" / "source" / "ai_pixel_rts_source_sheet.png"
OUT_DIR = ROOT / "assets" / "generated" / "processed"

CROPS = {
    "worker": ((45, 48, 185, 185), (32, 32), True),
    "soldier": ((292, 40, 230, 230), (32, 32), True),
    "raider": ((620, 46, 225, 215), (32, 32), True),
    "town_hall": ((62, 296, 540, 350), (96, 96), True),
    "barracks": ((60, 680, 550, 300), (96, 64), True),
    "warcamp": ((642, 330, 540, 330), (96, 96), True),
    "gold_mine": ((1000, 980, 235, 250), (64, 64), True),
    "grass": ((28, 998, 224, 224), (32, 32), False),
    "dirt": ((280, 998, 224, 224), (32, 32), False),
    "forest": ((530, 995, 225, 230), (32, 32), False),
    "water": ((775, 998, 215, 225), (32, 32), False),
}


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"Missing source sheet: {SOURCE}")
    pygame.init()
    pygame.display.set_mode((1, 1))
    sheet = pygame.image.load(SOURCE).convert_alpha()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, (rect, size, remove_background) in CROPS.items():
        crop = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
        crop.blit(sheet, (0, 0), rect)
        if remove_background:
            crop = _remove_dark_sheet_background(crop)
        scaled = pygame.transform.smoothscale(crop, size)
        pygame.image.save(scaled, OUT_DIR / f"{name}.png")
    pygame.quit()


def _remove_dark_sheet_background(surface: pygame.Surface) -> pygame.Surface:
    surface = surface.copy().convert_alpha()
    width, height = surface.get_size()
    seen: set[tuple[int, int]] = set()
    queue: deque[tuple[int, int]] = deque()
    for x in range(width):
        queue.append((x, 0))
        queue.append((x, height - 1))
    for y in range(height):
        queue.append((0, y))
        queue.append((width - 1, y))

    while queue:
        x, y = queue.popleft()
        if (x, y) in seen or x < 0 or y < 0 or x >= width or y >= height:
            continue
        seen.add((x, y))
        r, g, b, a = surface.get_at((x, y))
        if not _is_sheet_background(r, g, b, a):
            continue
        surface.set_at((x, y), (r, g, b, 0))
        queue.append((x + 1, y))
        queue.append((x - 1, y))
        queue.append((x, y + 1))
        queue.append((x, y - 1))
    return surface


def _is_sheet_background(r: int, g: int, b: int, a: int) -> bool:
    if a == 0:
        return True
    spread = max(r, g, b) - min(r, g, b)
    return 10 <= r <= 62 and 10 <= g <= 64 and 12 <= b <= 74 and spread <= 24


if __name__ == "__main__":
    main()
