from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .config import MAP_HEIGHT, MAP_WIDTH, TILE_SIZE


@dataclass
class GoldMine:
    id: int
    tile_x: int
    tile_y: int
    amount: int
    tile_w: int = 2
    tile_h: int = 2

    @property
    def center(self) -> tuple[float, float]:
        return (
            (self.tile_x + self.tile_w / 2) * TILE_SIZE,
            (self.tile_y + self.tile_h / 2) * TILE_SIZE,
        )

    def contains_tile(self, tile: tuple[int, int]) -> bool:
        x, y = tile
        return self.tile_x <= x < self.tile_x + self.tile_w and self.tile_y <= y < self.tile_y + self.tile_h


class MissionMap:
    def __init__(self) -> None:
        self.width = MAP_WIDTH
        self.height = MAP_HEIGHT
        self.terrain = [["grass" for _ in range(self.width)] for _ in range(self.height)]
        self.mines: list[GoldMine] = []
        self.player_start = (9, 31)
        self.enemy_start = (53, 31)
        self._build_terrain()
        self._place_mines()

    def _build_terrain(self) -> None:
        for x in range(self.width):
            self._set(x, 0, "forest")
            self._set(x, self.height - 1, "forest")
        for y in range(self.height):
            self._set(0, y, "forest")
            self._set(self.width - 1, y, "forest")

        self._rect(2, 2, 16, 12, "forest")
        self._rect(2, 43, 18, 18, "forest")
        self._rect(21, 3, 14, 11, "forest")
        self._rect(38, 4, 22, 12, "forest")
        self._rect(23, 43, 18, 17, "forest")
        self._rect(47, 45, 14, 16, "forest")
        self._rect(30, 20, 5, 16, "forest")
        self._rect(40, 27, 3, 13, "forest")

        # Clear authored base pockets and carve an irregular central attack lane.
        self._blob(10, 32, 7, 9, "grass", seed=21)
        self._blob(54, 32, 7, 9, "grass", seed=22)
        self._path([(7, 32), (17, 32), (27, 31), (36, 32), (47, 32), (57, 32)], 2.6, "dirt", seed=31)
        self._path([(10, 24), (10, 31), (11, 39), (10, 43)], 2.2, "dirt", seed=32)
        self._path([(53, 24), (53, 31), (54, 39)], 2.4, "dirt", seed=33)
        self._path([(28, 32), (34, 31), (41, 32), (48, 32)], 3.0, "dirt", seed=34)

        self._blob(23, 26, 4.8, 3.2, "water", seed=41)
        self._blob(38, 40, 4.4, 2.7, "water", seed=42)

    def _place_mines(self) -> None:
        self.mines = [
            GoldMine(id=1001, tile_x=15, tile_y=26, amount=760),
            GoldMine(id=1002, tile_x=9, tile_y=39, amount=420),
            GoldMine(id=1003, tile_x=44, tile_y=22, amount=520),
        ]
        for mine in self.mines:
            self._rect(mine.tile_x, mine.tile_y, mine.tile_w, mine.tile_h, "dirt")

    def terrain_at(self, tile: tuple[int, int]) -> str:
        x, y = tile
        if not self.in_bounds(tile):
            return "forest"
        return self.terrain[y][x]

    def in_bounds(self, tile: tuple[int, int]) -> bool:
        x, y = tile
        return 0 <= x < self.width and 0 <= y < self.height

    def terrain_blocked(self, tile: tuple[int, int]) -> bool:
        return self.terrain_at(tile) in {"forest", "water"}

    def mine_at_tile(self, tile: tuple[int, int]) -> GoldMine | None:
        for mine in self.mines:
            if mine.amount > 0 and mine.contains_tile(tile):
                return mine
        return None

    def mine_at_world(self, world_x: float, world_y: float) -> GoldMine | None:
        tile = int(world_x // TILE_SIZE), int(world_y // TILE_SIZE)
        return self.mine_at_tile(tile)

    def is_blocked(self, tile: tuple[int, int], buildings: list[object] | tuple[object, ...] = ()) -> bool:
        if not self.in_bounds(tile) or self.terrain_blocked(tile):
            return True
        if self.mine_at_tile(tile) is not None:
            return True
        x, y = tile
        for building in buildings:
            if getattr(building, "hp", 1) <= 0:
                continue
            bx = getattr(building, "tile_x")
            by = getattr(building, "tile_y")
            bw = getattr(building, "tile_w")
            bh = getattr(building, "tile_h")
            if bx <= x < bx + bw and by <= y < by + bh:
                return True
        return False

    def can_place_building(
        self,
        tile_x: int,
        tile_y: int,
        tile_w: int,
        tile_h: int,
        buildings: list[object] | tuple[object, ...] = (),
    ) -> bool:
        for y in range(tile_y, tile_y + tile_h):
            for x in range(tile_x, tile_x + tile_w):
                if self.is_blocked((x, y), buildings):
                    return False
        return True

    def _set(self, x: int, y: int, terrain: str) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self.terrain[y][x] = terrain

    def _rect(self, x: int, y: int, w: int, h: int, terrain: str) -> None:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self._set(xx, yy, terrain)

    def _blob(self, cx: float, cy: float, rx: float, ry: float, terrain: str, seed: int) -> None:
        for y in range(math.floor(cy - ry - 2), math.ceil(cy + ry + 3)):
            for x in range(math.floor(cx - rx - 2), math.ceil(cx + rx + 3)):
                rng = random.Random(seed * 10000 + x * 97 + y * 193)
                nx = (x - cx + rng.uniform(-0.25, 0.25)) / rx
                ny = (y - cy + rng.uniform(-0.25, 0.25)) / ry
                threshold = 0.92 + rng.uniform(-0.22, 0.22)
                if nx * nx + ny * ny <= threshold:
                    self._set(x, y, terrain)

    def _path(self, points: list[tuple[float, float]], radius: float, terrain: str, seed: int) -> None:
        for index, (start, end) in enumerate(zip(points, points[1:])):
            sx, sy = start
            ex, ey = end
            steps = max(1, int(max(abs(ex - sx), abs(ey - sy)) * 2))
            for step in range(steps + 1):
                t = step / steps
                wobble = math.sin((step + index * 7) * 0.9) * 0.25
                x = sx + (ex - sx) * t
                y = sy + (ey - sy) * t + wobble
                self._blob(x, y, radius, radius * 0.78, terrain, seed=seed + index * 100 + step)
