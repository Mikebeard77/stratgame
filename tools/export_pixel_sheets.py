import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pygame

from frontier_rts.assets import AssetManager


OUT_DIR = ROOT / "assets" / "generated" / "sprites"


def main() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    assets = AssetManager()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, object] = {}
    manifest["tiles"] = _save_grid("tiles.png", assets.tiles)
    manifest["buildings"] = _save_grid("buildings.png", assets.buildings)
    manifest["icons"] = _save_grid("icons.png", assets.icons)
    manifest["units"] = _save_units("units.png", assets)

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    pygame.quit()


def _save_grid(filename: str, surfaces: dict[str, pygame.Surface]) -> dict[str, dict[str, int]]:
    padding = 4
    cell_w = max(surface.get_width() for surface in surfaces.values())
    cell_h = max(surface.get_height() for surface in surfaces.values())
    sheet = pygame.Surface((len(surfaces) * (cell_w + padding) + padding, cell_h + padding * 2), pygame.SRCALPHA)
    manifest = {}
    for index, (name, surface) in enumerate(surfaces.items()):
        x = padding + index * (cell_w + padding)
        y = padding
        sheet.blit(surface, (x, y))
        manifest[name] = {"x": x, "y": y, "w": surface.get_width(), "h": surface.get_height()}
    pygame.image.save(sheet, OUT_DIR / filename)
    return manifest


def _save_units(filename: str, assets: AssetManager) -> dict[str, dict[str, int]]:
    padding = 4
    entries = []
    for (kind, facing), frames in assets.units.items():
        for frame_index, surface in enumerate(frames):
            entries.append((f"{kind}_{facing}_{frame_index}", surface))
    cell = 32
    cols = 8
    rows = (len(entries) + cols - 1) // cols
    sheet = pygame.Surface((cols * (cell + padding) + padding, rows * (cell + padding) + padding), pygame.SRCALPHA)
    manifest = {}
    for index, (name, surface) in enumerate(entries):
        col = index % cols
        row = index // cols
        x = padding + col * (cell + padding)
        y = padding + row * (cell + padding)
        sheet.blit(surface, (x, y))
        manifest[name] = {"x": x, "y": y, "w": surface.get_width(), "h": surface.get_height()}
    pygame.image.save(sheet, OUT_DIR / filename)
    return manifest


if __name__ == "__main__":
    main()

