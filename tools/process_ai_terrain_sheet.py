import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pygame


SOURCE = ROOT / "assets" / "generated" / "source" / "ai_terrain_materials.png"
OUT_DIR = ROOT / "assets" / "generated" / "processed"


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"Missing source sheet: {SOURCE}")
    pygame.init()
    pygame.display.set_mode((1, 1))
    sheet = pygame.image.load(SOURCE).convert()
    width, height = sheet.get_size()
    half_w = width // 2
    half_h = height // 2
    margin = max(4, min(width, height) // 128)
    crops = {
        "terrain_grass": pygame.Rect(margin, margin, half_w - margin * 2, half_h - margin * 2),
        "terrain_dirt": pygame.Rect(half_w + margin, margin, half_w - margin * 2, half_h - margin * 2),
        "terrain_water": pygame.Rect(margin, half_h + margin, half_w - margin * 2, half_h - margin * 2),
        "terrain_forest": pygame.Rect(half_w + margin, half_h + margin, half_w - margin * 2, half_h - margin * 2),
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, rect in crops.items():
        crop = pygame.Surface(rect.size)
        crop.blit(sheet, (0, 0), rect)
        scaled = pygame.transform.smoothscale(crop, (512, 512))
        pygame.image.save(scaled, OUT_DIR / f"{name}.png")
    pygame.quit()


if __name__ == "__main__":
    main()
