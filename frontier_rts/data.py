from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UnitSpec:
    kind: str
    display_name: str
    max_hp: int
    speed: float
    attack_damage: int
    attack_range: float
    attack_cooldown: float
    cost: int = 0
    train_time: float = 0.0
    carry_capacity: int = 0
    gather_time: float = 0.0
    footprint: float = 12.0


@dataclass(frozen=True)
class BuildingSpec:
    kind: str
    display_name: str
    max_hp: int
    tile_w: int
    tile_h: int
    cost: int = 0
    build_time: float = 0.0


UNIT_SPECS: dict[str, UnitSpec] = {
    "worker": UnitSpec(
        kind="worker",
        display_name="Frontier Worker",
        max_hp=55,
        speed=78,
        attack_damage=3,
        attack_range=25,
        attack_cooldown=0.9,
        carry_capacity=10,
        gather_time=1.15,
        footprint=11,
    ),
    "soldier": UnitSpec(
        kind="soldier",
        display_name="Frontier Soldier",
        max_hp=95,
        speed=68,
        attack_damage=12,
        attack_range=28,
        attack_cooldown=0.85,
        cost=45,
        train_time=9.0,
        footprint=12,
    ),
    "raider": UnitSpec(
        kind="raider",
        display_name="Mireborn Raider",
        max_hp=76,
        speed=69,
        attack_damage=8,
        attack_range=27,
        attack_cooldown=1.0,
        footprint=12,
    ),
}


BUILDING_SPECS: dict[str, BuildingSpec] = {
    "town_hall": BuildingSpec(
        kind="town_hall",
        display_name="Frontier Hall",
        max_hp=720,
        tile_w=3,
        tile_h=3,
    ),
    "barracks": BuildingSpec(
        kind="barracks",
        display_name="Barracks",
        max_hp=480,
        tile_w=3,
        tile_h=2,
        cost=120,
        build_time=16.0,
    ),
    "warcamp": BuildingSpec(
        kind="warcamp",
        display_name="Mireborn Warcamp",
        max_hp=660,
        tile_w=3,
        tile_h=3,
    ),
}


TERRAIN_NAMES = {
    "grass": "Grass",
    "dirt": "Dirt",
    "forest": "Forest",
    "water": "Water",
}

