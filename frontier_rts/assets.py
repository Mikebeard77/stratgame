from __future__ import annotations

import math
import random
from pathlib import Path

import pygame

from .config import TILE_SIZE


Color = tuple[int, int, int]
PROCESSED_DIR = Path(__file__).resolve().parents[1] / "assets" / "generated" / "processed"
AI_MAP_BACKGROUND = PROCESSED_DIR / "mission_map_ai_background.png"


class AssetManager:
    def __init__(self) -> None:
        self.font = pygame.font.SysFont("consolas", 16)
        self.small_font = pygame.font.SysFont("consolas", 13)
        self.big_font = pygame.font.SysFont("georgia", 34, bold=True)
        self.tiles = self._make_tiles()
        self.terrain_materials = self._make_terrain_materials()
        self.units = self._make_units()
        self.buildings = self._make_buildings()
        self.icons = self._make_icons()

    def unit_sprite(self, kind: str, facing: str, anim_time: float, state: str) -> pygame.Surface:
        frames = self.units[(kind, facing)]
        frame_index = 0
        if state in {"moving", "harvesting", "returning", "building"}:
            frame_index = int(anim_time * 6) % len(frames)
        elif state == "attacking":
            frame_index = int(anim_time * 8) % len(frames)
        return frames[frame_index]

    def build_terrain_surface(self, mission_map) -> pygame.Surface:
        width = mission_map.width * TILE_SIZE
        height = mission_map.height * TILE_SIZE
        ai_map = _load_map_background((width, height))
        if ai_map is not None:
            return ai_map
        surface = pygame.Surface((width, height)).convert()
        _paint_grass(surface, width, height, self.terrain_materials.get("grass"))
        _paint_terrain_patches(
            surface,
            mission_map,
            "dirt",
            self.terrain_materials.get("dirt"),
            self.terrain_materials.get("grass"),
        )
        _paint_terrain_patches(
            surface,
            mission_map,
            "water",
            self.terrain_materials.get("water"),
            self.terrain_materials.get("grass"),
        )
        _paint_forest(surface, mission_map, self.terrain_materials.get("forest"))
        _paint_ground_details(surface, mission_map, enabled=not self.terrain_materials)
        return surface

    def _make_tiles(self) -> dict[str, pygame.Surface]:
        tiles = {
            "grass": _tile([(50, 119, 55), (66, 143, 63), (42, 96, 49)], seed=3),
            "dirt": _tile([(126, 95, 48), (151, 116, 58), (93, 72, 44)], seed=9),
            "forest": _forest_tile(),
            "water": _tile([(31, 75, 105), (43, 103, 137), (20, 54, 84)], seed=14),
        }
        for name in list(tiles):
            tiles[name] = _load_processed(f"{name}.png", (TILE_SIZE, TILE_SIZE)) or tiles[name]
        return tiles

    def _make_terrain_materials(self) -> dict[str, pygame.Surface]:
        materials: dict[str, pygame.Surface] = {}
        for name in ("grass", "dirt", "water", "forest"):
            material = _load_processed(f"terrain_{name}_clean.png", (512, 512))
            if material is None:
                material = _load_processed(f"terrain_{name}.png", (512, 512))
            if material is not None:
                materials[name] = material
        return materials

    def _make_units(self) -> dict[tuple[str, str], list[pygame.Surface]]:
        result: dict[tuple[str, str], list[pygame.Surface]] = {}
        for kind in ("worker", "soldier", "raider"):
            ai_sprite = _load_processed(f"{kind}_clean.png", (44, 44))
            if ai_sprite is None:
                ai_sprite = _load_processed(f"{kind}.png", (44, 44))
            for facing in ("north", "south", "east", "west"):
                if ai_sprite is not None:
                    result[(kind, facing)] = _ai_unit_frames(ai_sprite, facing)
                else:
                    result[(kind, facing)] = [_unit_sprite(kind, facing, frame) for frame in range(2)]
        return result

    def _make_buildings(self) -> dict[str, pygame.Surface]:
        buildings = {
            "town_hall": _town_hall(),
            "barracks": _barracks(),
            "warcamp": _warcamp(),
            "gold_mine": _gold_mine(),
        }
        sizes = {
            "town_hall": (96, 96),
            "barracks": (96, 64),
            "warcamp": (96, 96),
            "gold_mine": (64, 64),
        }
        for name, size in sizes.items():
            source = _load_processed(f"{name}_clean.png", size) or _load_processed(f"{name}.png", size)
            if source is not None:
                buildings[name] = _outline_alpha(source, (13, 18, 18, 190), passes=2)
        return buildings

    def _make_icons(self) -> dict[str, pygame.Surface]:
        return {
            "build_barracks": _icon_building(),
            "train_soldier": _icon_sword(),
            "stop": _icon_stop(),
        }


def draw_panel(surface: pygame.Surface, rect: pygame.Rect) -> None:
    pygame.draw.rect(surface, (36, 34, 31), rect)
    pygame.draw.rect(surface, (87, 77, 58), rect, 2)
    inner = rect.inflate(-6, -6)
    pygame.draw.rect(surface, (48, 47, 42), inner)


def _load_processed(filename: str, size: tuple[int, int]) -> pygame.Surface | None:
    path = PROCESSED_DIR / filename
    if not path.exists():
        return None
    try:
        surface = pygame.image.load(path).convert_alpha()
    except pygame.error:
        return None
    if surface.get_size() != size:
        surface = pygame.transform.scale(surface, size)
    return surface


def _load_map_background(size: tuple[int, int]) -> pygame.Surface | None:
    if not AI_MAP_BACKGROUND.exists():
        return None
    try:
        surface = pygame.image.load(AI_MAP_BACKGROUND).convert()
    except pygame.error:
        return None
    if surface.get_size() != size:
        surface = pygame.transform.scale(surface, size)
    return surface


def _ai_unit_frames(base: pygame.Surface, facing: str) -> list[pygame.Surface]:
    sprite = pygame.transform.flip(base, True, False) if facing == "west" else base.copy()
    if facing == "north":
        tint = pygame.Surface(sprite.get_size(), pygame.SRCALPHA)
        tint.fill((20, 30, 45, 36))
        sprite.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    sprite = _outline_alpha(sprite, (9, 12, 15, 220), passes=2)
    bob = pygame.Surface(sprite.get_size(), pygame.SRCALPHA)
    bob.blit(sprite, (0, -1))
    return [sprite, bob]


def _outline_alpha(surface: pygame.Surface, color: tuple[int, int, int, int], passes: int = 1) -> pygame.Surface:
    base = surface.copy().convert_alpha()
    width, height = base.get_size()
    outline = pygame.Surface((width, height), pygame.SRCALPHA)
    offsets = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    if passes > 1:
        offsets.extend([(-1, -1), (1, -1), (-1, 1), (1, 1), (-2, 0), (2, 0), (0, -2), (0, 2)])
    for y in range(height):
        for x in range(width):
            if base.get_at((x, y)).a == 0:
                continue
            for ox, oy in offsets:
                nx = x + ox
                ny = y + oy
                if 0 <= nx < width and 0 <= ny < height and base.get_at((nx, ny)).a == 0:
                    outline.set_at((nx, ny), color)
    outline.blit(base, (0, 0))
    return outline


def _blit_material(surface: pygame.Surface, material: pygame.Surface, rect: pygame.Rect) -> None:
    material_w, material_h = material.get_size()
    y = rect.top
    while y < rect.bottom:
        src_y = y % material_h
        h = min(material_h - src_y, rect.bottom - y)
        x = rect.left
        while x < rect.right:
            src_x = x % material_w
            w = min(material_w - src_x, rect.right - x)
            surface.blit(material, (x, y), pygame.Rect(src_x, src_y, w, h))
            x += w
        y += h


def _paint_grass(surface: pygame.Surface, width: int, height: int, material: pygame.Surface | None) -> None:
    if material is not None:
        _blit_material(surface, material, pygame.Rect(0, 0, width, height))
        return
    rng = random.Random(101)
    surface.fill((48, 108, 49))
    for y in range(0, height, 4):
        for x in range(0, width, 4):
            roll = rng.randrange(100)
            if roll < 48:
                color = (55 + rng.randrange(-5, 8), 124 + rng.randrange(-8, 9), 54 + rng.randrange(-4, 8))
            elif roll < 82:
                color = (42 + rng.randrange(-4, 7), 94 + rng.randrange(-7, 9), 43 + rng.randrange(-4, 8))
            else:
                color = (67 + rng.randrange(-5, 8), 137 + rng.randrange(-7, 9), 61 + rng.randrange(-5, 8))
            pygame.draw.rect(surface, color, (x, y, 4, 4))
    for _ in range(340):
        x = rng.randrange(width)
        y = rng.randrange(height)
        radius_x = rng.randrange(14, 42)
        radius_y = rng.randrange(8, 28)
        color = rng.choice([(39, 94, 45), (62, 131, 56), (71, 122, 53)])
        pygame.draw.ellipse(surface, color, (x - radius_x, y - radius_y, radius_x * 2, radius_y * 2))


def _paint_terrain_patches(
    surface: pygame.Surface,
    mission_map,
    terrain: str,
    material: pygame.Surface | None,
    grass_material: pygame.Surface | None,
) -> None:
    colors = {
        "dirt": [(118, 88, 50), (137, 103, 58), (98, 73, 43), (151, 118, 68)],
        "water": [(19, 57, 77), (26, 74, 98), (15, 45, 66), (38, 91, 109)],
    }[terrain]
    for y in range(mission_map.height):
        for x in range(mission_map.width):
            if mission_map.terrain[y][x] != terrain:
                continue
            rng = random.Random(2000 + x * 97 + y * 193 + (0 if terrain == "dirt" else 7000))
            left = x * TILE_SIZE
            top = y * TILE_SIZE
            if material is not None:
                _blit_material(surface, material, pygame.Rect(left, top, TILE_SIZE, TILE_SIZE))
            else:
                for yy in range(top, top + TILE_SIZE, 4):
                    for xx in range(left, left + TILE_SIZE, 4):
                        pygame.draw.rect(surface, rng.choice(colors), (xx, yy, 4, 4))
            if terrain == "water":
                for _ in range(2):
                    sx = left + rng.randrange(3, 24)
                    sy = top + rng.randrange(6, 26)
                    pygame.draw.line(surface, (61, 114, 128), (sx, sy), (sx + rng.randrange(6, 16), sy + rng.randrange(-1, 2)), 1)
            else:
                for _ in range(4):
                    px = left + rng.randrange(0, TILE_SIZE)
                    py = top + rng.randrange(0, TILE_SIZE)
                    pygame.draw.rect(surface, rng.choice(colors), (px, py, rng.randrange(2, 6), rng.randrange(1, 3)))
            _break_terrain_edges(surface, mission_map, x, y, terrain, rng, grass_material)


def _break_terrain_edges(
    surface: pygame.Surface,
    mission_map,
    x: int,
    y: int,
    terrain: str,
    rng: random.Random,
    grass_material: pygame.Surface | None,
) -> None:
    terrain_colors = {
        "dirt": [(118, 88, 50), (137, 103, 58), (98, 73, 43)],
        "water": [(19, 57, 77), (26, 74, 98), (15, 45, 66)],
    }[terrain]
    grass_colors = [(48, 108, 49), (55, 124, 54), (42, 94, 43), (67, 137, 61)]
    left = x * TILE_SIZE
    top = y * TILE_SIZE
    edges = [
        ((x, y - 1), "north"),
        ((x, y + 1), "south"),
        ((x - 1, y), "west"),
        ((x + 1, y), "east"),
    ]
    for neighbor, side in edges:
        if mission_map.in_bounds(neighbor) and mission_map.terrain_at(neighbor) == terrain:
            continue
        for _ in range(3):
            if side in {"north", "south"}:
                cx = left + rng.randrange(-4, TILE_SIZE + 5)
                cy = top + (rng.randrange(-2, 13) if side == "north" else TILE_SIZE - rng.randrange(-2, 13))
                rx = rng.randrange(11, 24)
                ry = rng.randrange(7, 16)
            else:
                cx = left + (rng.randrange(-2, 13) if side == "west" else TILE_SIZE - rng.randrange(-2, 13))
                cy = top + rng.randrange(-4, TILE_SIZE + 5)
                rx = rng.randrange(7, 16)
                ry = rng.randrange(11, 24)
            _stamp_material_ellipse(
                surface,
                grass_material,
                pygame.Rect(cx - rx, cy - ry, rx * 2, ry * 2),
                rng.choice(grass_colors),
                alpha=185,
            )


def _paint_edge_grass(
    surface: pygame.Surface,
    grass_material: pygame.Surface | None,
    rect: pygame.Rect,
    fallback_color: Color,
) -> None:
    if rect.width <= 0 or rect.height <= 0:
        return
    if grass_material is not None:
        _blit_material(surface, grass_material, rect)
    else:
        pygame.draw.rect(surface, fallback_color, rect)


def _stamp_material_ellipse(
    surface: pygame.Surface,
    material: pygame.Surface | None,
    rect: pygame.Rect,
    fallback_color: Color,
    alpha: int = 230,
) -> None:
    clipped = rect.clip(surface.get_rect())
    if clipped.width <= 0 or clipped.height <= 0:
        return
    if material is None:
        blob = pygame.Surface(clipped.size, pygame.SRCALPHA)
        shifted = pygame.Rect(rect.x - clipped.x, rect.y - clipped.y, rect.width, rect.height)
        pygame.draw.ellipse(blob, (*fallback_color, alpha), shifted)
        surface.blit(blob, clipped)
        return
    patch = pygame.Surface(clipped.size, pygame.SRCALPHA)
    mask = pygame.Surface(clipped.size)
    mask.fill((0, 0, 0))
    shifted = pygame.Rect(rect.x - clipped.x, rect.y - clipped.y, rect.width, rect.height)
    pygame.draw.ellipse(mask, (255, 255, 255), shifted)
    material_w, material_h = material.get_size()
    for y in range(clipped.height):
        for x in range(clipped.width):
            if mask.get_at((x, y)).r:
                r, g, b, _a = material.get_at(((clipped.x + x) % material_w, (clipped.y + y) % material_h))
                patch.set_at((x, y), (r, g, b, alpha))
    surface.blit(patch, clipped)


def _paint_forest(surface: pygame.Surface, mission_map, material: pygame.Surface | None) -> None:
    for y in range(mission_map.height):
        for x in range(mission_map.width):
            if mission_map.terrain[y][x] != "forest":
                continue
            rng = random.Random(9000 + x * 131 + y * 313)
            if material is not None:
                _blit_material(surface, material, pygame.Rect(x * TILE_SIZE, y * TILE_SIZE, TILE_SIZE, TILE_SIZE))
                continue
            cx = x * TILE_SIZE + TILE_SIZE // 2
            cy = y * TILE_SIZE + TILE_SIZE // 2
            pygame.draw.ellipse(surface, (24, 70, 35), (cx - 22, cy - 15, 44, 30))
            for _ in range(2):
                tx = x * TILE_SIZE + rng.randrange(1, TILE_SIZE)
                ty = y * TILE_SIZE + rng.randrange(2, TILE_SIZE + 8)
                _draw_world_tree(surface, tx, ty, rng)


def _draw_world_tree(surface: pygame.Surface, x: int, y: int, rng: random.Random) -> None:
    trunk = rng.choice([(82, 57, 33), (96, 65, 36), (68, 49, 31)])
    dark = rng.choice([(13, 54, 30), (17, 67, 34), (22, 77, 38)])
    mid = rng.choice([(28, 103, 47), (34, 118, 51), (38, 96, 45)])
    light = rng.choice([(55, 132, 61), (68, 142, 67), (48, 122, 56)])
    pygame.draw.rect(surface, trunk, (x - 2, y - 5, 4, 12))
    pygame.draw.polygon(surface, dark, [(x, y - 28), (x - 13, y - 8), (x + 13, y - 8)])
    pygame.draw.polygon(surface, mid, [(x, y - 22), (x - 15, y), (x + 15, y)])
    pygame.draw.polygon(surface, light, [(x, y - 18), (x - 10, y - 3), (x + 9, y - 3)])
    pygame.draw.line(surface, (8, 37, 24), (x - 10, y - 5), (x + 10, y - 5), 1)


def _paint_ground_details(surface: pygame.Surface, mission_map, enabled: bool = True) -> None:
    if not enabled:
        return
    rng = random.Random(404)
    blocked = {"forest", "water"}
    for _ in range(620):
        x = rng.randrange(1, mission_map.width - 1)
        y = rng.randrange(1, mission_map.height - 1)
        if mission_map.terrain[y][x] in blocked:
            continue
        px = x * TILE_SIZE + rng.randrange(0, TILE_SIZE)
        py = y * TILE_SIZE + rng.randrange(0, TILE_SIZE)
        if rng.randrange(100) < 55:
            pygame.draw.rect(surface, rng.choice([(89, 88, 74), (117, 113, 91), (58, 77, 57)]), (px, py, 3, 2))
        else:
            color = rng.choice([(221, 188, 70), (202, 218, 125), (170, 196, 88)])
            surface.set_at((px, py), color)


def _tile(colors: list[Color], seed: int) -> pygame.Surface:
    rng = random.Random(seed)
    small = pygame.Surface((16, 16))
    base = colors[0]
    small.fill(base)
    for _ in range(44):
        x = rng.randrange(16)
        y = rng.randrange(16)
        color = rng.choice(colors)
        small.set_at((x, y), color)
    for _ in range(7):
        x = rng.randrange(15)
        y = rng.randrange(15)
        color = rng.choice(colors)
        pygame.draw.rect(small, color, (x, y, 2, 1))
    return pygame.transform.scale(small, (TILE_SIZE, TILE_SIZE))


def _forest_tile() -> pygame.Surface:
    small = pygame.Surface((16, 16))
    small.fill((24, 68, 35))
    trunks = [(79, 57, 33), (96, 67, 36)]
    leaves = [(20, 88, 39), (30, 111, 47), (13, 52, 31)]
    for x, y in ((3, 5), (8, 3), (12, 7), (5, 11)):
        pygame.draw.rect(small, trunks[(x + y) % 2], (x, y + 3, 2, 4))
        pygame.draw.rect(small, leaves[(x + y) % 3], (x - 2, y, 6, 5))
        pygame.draw.rect(small, leaves[(x + y + 1) % 3], (x - 1, y - 2, 4, 5))
    return pygame.transform.scale(small, (TILE_SIZE, TILE_SIZE))


def _unit_sprite(kind: str, facing: str, frame: int) -> pygame.Surface:
    small = pygame.Surface((16, 16), pygame.SRCALPHA)
    shadow = (0, 0, 0, 88)
    pygame.draw.ellipse(small, shadow, (3, 11, 10, 3))
    bob = frame % 2
    if kind == "worker":
        _draw_worker(small, facing, bob)
    elif kind == "soldier":
        _draw_soldier(small, facing, bob)
    else:
        _draw_raider(small, facing, bob)
    return pygame.transform.scale(small, (32, 32))


def _draw_worker(small: pygame.Surface, facing: str, bob: int) -> None:
    x = 8
    y = 7 - bob
    outline = (20, 25, 30)
    blue = (33, 84, 158)
    gold = (218, 169, 54)
    skin = (207, 151, 94)
    pygame.draw.rect(small, outline, (x - 4, y - 2, 8, 9))
    pygame.draw.rect(small, blue, (x - 3, y, 6, 6))
    pygame.draw.rect(small, skin, (x - 2, y - 4, 4, 4))
    pygame.draw.rect(small, gold, (x - 3, y - 5, 6, 2))
    if facing in {"east", "west"}:
        sign = 1 if facing == "east" else -1
        pygame.draw.line(small, (101, 72, 39), (x, y + 1), (x + sign * 5, y - 3), 1)
        pygame.draw.line(small, (181, 182, 158), (x + sign * 4, y - 4), (x + sign * 7, y - 2), 1)
    else:
        pygame.draw.line(small, (101, 72, 39), (x - 5, y - 2), (x + 4, y + 4), 1)
        pygame.draw.line(small, (181, 182, 158), (x - 6, y - 3), (x - 3, y - 1), 1)
    _legs(small, x, y, bob, (36, 42, 58))


def _draw_soldier(small: pygame.Surface, facing: str, bob: int) -> None:
    x = 8
    y = 7 - bob
    outline = (15, 21, 29)
    steel = (159, 169, 168)
    blue = (31, 75, 153)
    gold = (226, 176, 61)
    pygame.draw.rect(small, outline, (x - 4, y - 3, 8, 10))
    pygame.draw.rect(small, steel, (x - 3, y - 1, 6, 6))
    pygame.draw.rect(small, blue, (x - 4, y + 1, 3, 5))
    pygame.draw.rect(small, gold, (x - 3, y - 5, 6, 3))
    if facing == "west":
        pygame.draw.line(small, (222, 222, 195), (x - 3, y - 2), (x - 7, y - 7), 1)
    elif facing == "east":
        pygame.draw.line(small, (222, 222, 195), (x + 3, y - 2), (x + 7, y - 7), 1)
    elif facing == "north":
        pygame.draw.line(small, (222, 222, 195), (x + 3, y - 3), (x + 3, y - 8), 1)
    else:
        pygame.draw.line(small, (222, 222, 195), (x + 3, y), (x + 5, y + 5), 1)
    _legs(small, x, y, bob, (49, 52, 62))


def _draw_raider(small: pygame.Surface, facing: str, bob: int) -> None:
    x = 8
    y = 7 - bob
    outline = (10, 18, 16)
    green = (64, 133, 67)
    dark = (31, 37, 35)
    rust = (142, 77, 42)
    bone = (218, 207, 158)
    pygame.draw.rect(small, outline, (x - 5, y - 3, 10, 10))
    pygame.draw.rect(small, dark, (x - 3, y, 6, 6))
    pygame.draw.rect(small, green, (x - 3, y - 5, 6, 5))
    pygame.draw.rect(small, bone, (x - 5, y - 4, 2, 2))
    pygame.draw.rect(small, bone, (x + 3, y - 4, 2, 2))
    pygame.draw.line(small, rust, (x - 5, y + 2), (x + 5, y - 4), 1)
    if facing in {"east", "west"}:
        sign = 1 if facing == "east" else -1
        pygame.draw.line(small, bone, (x + sign * 4, y - 1), (x + sign * 8, y - 3), 1)
    _legs(small, x, y, bob, (24, 49, 34))


def _legs(small: pygame.Surface, x: int, y: int, bob: int, color: Color) -> None:
    pygame.draw.rect(small, color, (x - 3, y + 6, 2, 4 - bob))
    pygame.draw.rect(small, color, (x + 1, y + 6, 2, 3 + bob))


def _town_hall() -> pygame.Surface:
    surf = pygame.Surface((96, 96), pygame.SRCALPHA)
    _shadow(surf, (8, 72, 80, 14))
    pygame.draw.rect(surf, (41, 31, 25), (16, 34, 64, 44))
    pygame.draw.rect(surf, (112, 80, 48), (20, 38, 56, 36))
    pygame.draw.rect(surf, (42, 81, 148), (12, 24, 72, 18))
    pygame.draw.polygon(surf, (29, 52, 105), [(10, 28), (48, 8), (86, 28)])
    pygame.draw.rect(surf, (214, 169, 61), (44, 58, 12, 20))
    pygame.draw.rect(surf, (34, 28, 23), (44, 58, 12, 20), 2)
    pygame.draw.rect(surf, (191, 194, 178), (24, 48, 12, 10))
    pygame.draw.rect(surf, (57, 54, 49), (24, 48, 12, 10), 1)
    _pixel_noise(surf, (24, 42, 68, 30), [(151, 108, 60), (82, 59, 39)])
    return surf


def _barracks() -> pygame.Surface:
    surf = pygame.Surface((96, 64), pygame.SRCALPHA)
    _shadow(surf, (8, 48, 80, 12))
    pygame.draw.rect(surf, (39, 30, 24), (14, 28, 68, 28))
    pygame.draw.rect(surf, (128, 84, 48), (18, 30, 60, 24))
    pygame.draw.polygon(surf, (37, 70, 136), [(10, 30), (48, 8), (86, 30)])
    pygame.draw.rect(surf, (202, 164, 58), (42, 38, 14, 18))
    pygame.draw.line(surf, (219, 220, 198), (70, 18), (84, 8), 2)
    pygame.draw.line(surf, (219, 220, 198), (70, 18), (84, 28), 2)
    return surf


def _warcamp() -> pygame.Surface:
    surf = pygame.Surface((96, 96), pygame.SRCALPHA)
    _shadow(surf, (10, 72, 78, 14))
    pygame.draw.rect(surf, (18, 25, 22), (16, 38, 64, 38))
    pygame.draw.rect(surf, (55, 85, 50), (20, 42, 56, 30))
    for x in (14, 28, 66, 80):
        pygame.draw.polygon(surf, (210, 199, 151), [(x, 42), (x + 5, 18), (x + 10, 42)])
    pygame.draw.polygon(surf, (35, 45, 38), [(12, 42), (48, 14), (84, 42)])
    pygame.draw.rect(surf, (102, 52, 39), (42, 58, 14, 18))
    pygame.draw.circle(surf, (102, 172, 74), (48, 40), 6)
    return surf


def _gold_mine() -> pygame.Surface:
    surf = pygame.Surface((64, 64), pygame.SRCALPHA)
    _shadow(surf, (6, 46, 52, 10))
    pygame.draw.polygon(surf, (73, 70, 65), [(8, 50), (20, 20), (34, 10), (54, 30), (58, 52)])
    pygame.draw.polygon(surf, (103, 101, 91), [(16, 48), (28, 22), (42, 20), (52, 48)])
    for rect in ((22, 34, 8, 6), (36, 28, 7, 5), (40, 42, 10, 5)):
        pygame.draw.rect(surf, (221, 178, 53), rect)
        pygame.draw.rect(surf, (116, 77, 28), rect, 1)
    return surf


def _icon_building() -> pygame.Surface:
    surf = pygame.Surface((30, 30), pygame.SRCALPHA)
    pygame.draw.rect(surf, (43, 79, 143), (5, 9, 20, 14))
    pygame.draw.polygon(surf, (218, 170, 61), [(3, 10), (15, 2), (27, 10)])
    pygame.draw.rect(surf, (26, 24, 21), (12, 16, 6, 8))
    return surf


def _icon_sword() -> pygame.Surface:
    surf = pygame.Surface((30, 30), pygame.SRCALPHA)
    pygame.draw.line(surf, (220, 221, 196), (21, 4), (8, 21), 3)
    pygame.draw.line(surf, (37, 69, 132), (10, 19), (17, 26), 3)
    pygame.draw.line(surf, (218, 170, 61), (7, 17), (13, 23), 2)
    return surf


def _icon_stop() -> pygame.Surface:
    surf = pygame.Surface((30, 30), pygame.SRCALPHA)
    pygame.draw.rect(surf, (132, 45, 40), (7, 7, 16, 16))
    pygame.draw.rect(surf, (229, 205, 151), (7, 7, 16, 16), 2)
    return surf


def _shadow(surf: pygame.Surface, rect: tuple[int, int, int, int]) -> None:
    pygame.draw.ellipse(surf, (0, 0, 0, 80), rect)


def _pixel_noise(surf: pygame.Surface, rect: tuple[int, int, int, int], colors: list[Color]) -> None:
    x, y, w, h = rect
    for i in range(18):
        px = x + (i * 11) % max(1, w)
        py = y + (i * 7) % max(1, h)
        pygame.draw.rect(surf, colors[i % len(colors)], (px, py, 2, 2))


def pulse_color(base: Color, t: float) -> Color:
    factor = 0.85 + math.sin(t * 6) * 0.15
    return tuple(min(255, max(0, int(channel * factor))) for channel in base)
