import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from frontier_rts.game import RTSGame


def main() -> None:
    game = RTSGame(headless=True)
    for _ in range(20):
        game.update(1 / 60)
        game.draw()
    assert game.assets.tiles
    assert game.assets.units
    assert game.assets.buildings
    assert game.state.live_units()
    assert game.state.live_buildings()


if __name__ == "__main__":
    main()
