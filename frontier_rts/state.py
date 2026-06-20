from __future__ import annotations

import math
from dataclasses import dataclass, field

from .config import ENEMY_FACTION, MAP_HEIGHT, MAP_WIDTH, PLAYER_FACTION, TILE_SIZE
from .data import BUILDING_SPECS, UNIT_SPECS
from .pathfinding import find_path_to_any, spiral_tiles, tiles_around_rect
from .world import GoldMine, MissionMap


SEPARATION_DISTANCE = 20.0


@dataclass
class Unit:
    id: int
    kind: str
    faction: str
    x: float
    y: float
    hp: int
    state: str = "idle"
    path: list[tuple[int, int]] = field(default_factory=list)
    target_id: int | None = None
    mine_id: int | None = None
    build_id: int | None = None
    carried_gold: int = 0
    attack_timer: float = 0.0
    gather_timer: float = 0.0
    repath_timer: float = 0.0
    facing: str = "south"
    anim_time: float = 0.0

    @property
    def spec(self):
        return UNIT_SPECS[self.kind]

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def tile(self) -> tuple[int, int]:
        return int(self.x // TILE_SIZE), int(self.y // TILE_SIZE)


@dataclass
class Building:
    id: int
    kind: str
    faction: str
    tile_x: int
    tile_y: int
    hp: int
    complete: bool = True
    construction_remaining: float = 0.0
    train_queue: list[str] = field(default_factory=list)
    train_remaining: float = 0.0

    @property
    def spec(self):
        return BUILDING_SPECS[self.kind]

    @property
    def tile_w(self) -> int:
        return self.spec.tile_w

    @property
    def tile_h(self) -> int:
        return self.spec.tile_h

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def center(self) -> tuple[float, float]:
        return (
            (self.tile_x + self.tile_w / 2) * TILE_SIZE,
            (self.tile_y + self.tile_h / 2) * TILE_SIZE,
        )


class GameState:
    def __init__(self) -> None:
        self.map = MissionMap()
        self.units: list[Unit] = []
        self.buildings: list[Building] = []
        self.resources = {PLAYER_FACTION: 80}
        self.selected_ids: set[int] = set()
        self.next_id = 1
        self.elapsed = 0.0
        self.message = "Gather gold, build a barracks, train soldiers, destroy the warcamp."
        self.message_timer = 7.0
        self.outcome: str | None = None
        self.enemy_waves: list[tuple[float, int]] = [(75.0, 2), (180.0, 3), (310.0, 4)]
        self.wave_index = 0
        self._setup_mission()

    def _setup_mission(self) -> None:
        self.add_building("town_hall", PLAYER_FACTION, 6, 28, complete=True)
        self.add_unit("worker", PLAYER_FACTION, 10.5 * TILE_SIZE, 30.5 * TILE_SIZE)
        self.add_unit("worker", PLAYER_FACTION, 10.5 * TILE_SIZE, 32.5 * TILE_SIZE)
        self.add_unit("worker", PLAYER_FACTION, 8.5 * TILE_SIZE, 33.5 * TILE_SIZE)

        self.add_building("warcamp", ENEMY_FACTION, 52, 29, complete=True)
        for x, y in ((49.5, 29.5), (49.5, 33.5), (55.5, 33.5)):
            guard = self.add_unit("raider", ENEMY_FACTION, x * TILE_SIZE, y * TILE_SIZE)
            guard.state = "guarding"

    def add_unit(self, kind: str, faction: str, x: float, y: float) -> Unit:
        unit = Unit(
            id=self._next_id(),
            kind=kind,
            faction=faction,
            x=x,
            y=y,
            hp=UNIT_SPECS[kind].max_hp,
        )
        self.units.append(unit)
        return unit

    def add_building(self, kind: str, faction: str, tile_x: int, tile_y: int, complete: bool) -> Building:
        spec = BUILDING_SPECS[kind]
        building = Building(
            id=self._next_id(),
            kind=kind,
            faction=faction,
            tile_x=tile_x,
            tile_y=tile_y,
            hp=spec.max_hp,
            complete=complete,
            construction_remaining=0 if complete else spec.build_time,
        )
        self.buildings.append(building)
        return building

    def tick(self, dt: float) -> list[str]:
        events: list[str] = []
        if self.outcome:
            return events

        self.elapsed += dt
        self.message_timer = max(0.0, self.message_timer - dt)
        self._spawn_enemy_waves(events)
        self._process_training(dt, events)

        for unit in list(self.units):
            if not unit.alive:
                continue
            unit.attack_timer = max(0.0, unit.attack_timer - dt)
            unit.repath_timer = max(0.0, unit.repath_timer - dt)
            unit.anim_time += dt
            self._update_unit(unit, dt, events)

        self._cleanup_dead()
        self._resolve_unit_overlaps()
        self._update_enemy_ai()
        self._update_auto_acquire()
        self._check_outcome(events)
        return events

    def can_place_building(self, kind: str, tile_x: int, tile_y: int) -> bool:
        spec = BUILDING_SPECS[kind]
        return self.map.can_place_building(tile_x, tile_y, spec.tile_w, spec.tile_h, self.live_buildings())

    def begin_building(self, worker_id: int, kind: str, tile_x: int, tile_y: int) -> bool:
        worker = self.unit_by_id(worker_id)
        if worker is None or worker.kind != "worker" or worker.faction != PLAYER_FACTION:
            return False
        spec = BUILDING_SPECS[kind]
        if self.resources[PLAYER_FACTION] < spec.cost:
            self.show_message("Not enough gold.")
            return False
        if not self.can_place_building(kind, tile_x, tile_y):
            self.show_message("Cannot build there.")
            return False
        self.resources[PLAYER_FACTION] -= spec.cost
        building = self.add_building(kind, PLAYER_FACTION, tile_x, tile_y, complete=False)
        worker.state = "building"
        worker.build_id = building.id
        worker.target_id = None
        worker.mine_id = None
        worker.path = self._path_to_rect(worker.tile, building.tile_x, building.tile_y, building.tile_w, building.tile_h)
        self.show_message(f"Building {building.spec.display_name}.")
        return True

    def queue_train(self, building_id: int, unit_kind: str) -> bool:
        building = self.building_by_id(building_id)
        if building is None or not building.complete or building.faction != PLAYER_FACTION:
            return False
        if building.kind != "barracks" or unit_kind != "soldier":
            return False
        spec = UNIT_SPECS[unit_kind]
        if self.resources[PLAYER_FACTION] < spec.cost:
            self.show_message("Not enough gold.")
            return False
        self.resources[PLAYER_FACTION] -= spec.cost
        building.train_queue.append(unit_kind)
        self.show_message("Training soldier.")
        return True

    def issue_move(self, unit_ids: list[int], world_x: float, world_y: float) -> int:
        center_tile = self._world_to_tile(world_x, world_y)
        units = sorted(
            [unit for unit in self.units if unit.id in unit_ids and unit.faction == PLAYER_FACTION and unit.alive],
            key=lambda item: item.id,
        )
        destinations = [
            tile
            for tile in spiral_tiles(center_tile, max(5, len(units) + 3))
            if self._passable(tile)
        ]
        reserved: set[tuple[int, int]] = set()
        moving_ids = {unit.id for unit in units}
        commanded = 0
        for index, unit in enumerate(units):
            if not destinations:
                break
            shift = index % len(destinations)
            ordered = destinations[shift:] + destinations[:shift]
            goal, path = self._first_reachable_goal(unit, ordered, reserved, moving_ids)
            if goal is None:
                continue
            unit.state = "moving"
            unit.target_id = None
            unit.mine_id = None
            unit.build_id = None
            unit.path = path
            reserved.add(goal)
            commanded += 1
        if commanded == 0 and units:
            self.show_message("No path to destination.")
        return commanded

    def issue_attack(self, unit_ids: list[int], target_id: int) -> None:
        target = self.entity_by_id(target_id)
        if target is None or getattr(target, "faction", PLAYER_FACTION) == PLAYER_FACTION:
            return
        for unit in self.units:
            if unit.id not in unit_ids or unit.faction != PLAYER_FACTION or not unit.alive:
                continue
            unit.state = "attacking"
            unit.target_id = target_id
            unit.mine_id = None
            unit.build_id = None
            unit.path = []
            unit.repath_timer = 0.0

    def issue_harvest(self, unit_ids: list[int], mine_id: int) -> None:
        mine = self.mine_by_id(mine_id)
        if mine is None or mine.amount <= 0:
            return
        for unit in self.units:
            if unit.id not in unit_ids or unit.kind != "worker" or unit.faction != PLAYER_FACTION or not unit.alive:
                continue
            unit.state = "harvesting"
            unit.mine_id = mine_id
            unit.target_id = None
            unit.build_id = None
            unit.gather_timer = 0.0
            unit.path = self._path_to_rect(unit.tile, mine.tile_x, mine.tile_y, mine.tile_w, mine.tile_h)

    def stop_units(self, unit_ids: list[int]) -> None:
        for unit in self.units:
            if unit.id in unit_ids and unit.faction == PLAYER_FACTION:
                unit.state = "idle"
                unit.path = []
                unit.target_id = None
                unit.mine_id = None
                unit.build_id = None

    def live_units(self, faction: str | None = None) -> list[Unit]:
        return [unit for unit in self.units if unit.alive and (faction is None or unit.faction == faction)]

    def live_buildings(self, faction: str | None = None) -> list[Building]:
        return [b for b in self.buildings if b.alive and (faction is None or b.faction == faction)]

    def unit_by_id(self, entity_id: int) -> Unit | None:
        return next((unit for unit in self.units if unit.id == entity_id and unit.alive), None)

    def building_by_id(self, entity_id: int) -> Building | None:
        return next((building for building in self.buildings if building.id == entity_id and building.alive), None)

    def entity_by_id(self, entity_id: int) -> Unit | Building | None:
        return self.unit_by_id(entity_id) or self.building_by_id(entity_id)

    def mine_by_id(self, mine_id: int) -> GoldMine | None:
        return next((mine for mine in self.map.mines if mine.id == mine_id), None)

    def entity_at_world(self, world_x: float, world_y: float, player_only: bool = False) -> Unit | Building | None:
        for unit in sorted(self.live_units(), key=lambda item: item.y, reverse=True):
            if player_only and unit.faction != PLAYER_FACTION:
                continue
            if math.dist((unit.x, unit.y), (world_x, world_y)) <= unit.spec.footprint + 6:
                return unit
        tile_x, tile_y = self._world_to_tile(world_x, world_y)
        for building in reversed(self.live_buildings()):
            if player_only and building.faction != PLAYER_FACTION:
                continue
            if building.tile_x <= tile_x < building.tile_x + building.tile_w and building.tile_y <= tile_y < building.tile_y + building.tile_h:
                return building
        return None

    def show_message(self, text: str, seconds: float = 3.0) -> None:
        self.message = text
        self.message_timer = seconds

    def _update_unit(self, unit: Unit, dt: float, events: list[str]) -> None:
        if unit.state in {"moving", "idle"}:
            self._follow_path(unit, dt)
            if unit.state == "moving" and not unit.path:
                unit.state = "idle"
            return
        if unit.state == "attacking":
            self._update_attack(unit, dt, events)
            return
        if unit.state == "harvesting":
            self._update_harvest(unit, dt, events)
            return
        if unit.state == "returning":
            self._update_return(unit, dt, events)
            return
        if unit.state == "building":
            self._update_build(unit, dt, events)
            return
        if unit.state == "guarding":
            return

    def _follow_path(self, unit: Unit, dt: float) -> None:
        if not unit.path:
            return
        target_tile = unit.path[0]
        if self._unit_on_tile(target_tile, exclude_id=unit.id) is not None:
            final_goal = unit.path[-1]
            new_path = self._path_to_tile_avoiding_units(unit.tile, final_goal, unit)
            if new_path and new_path != unit.path:
                unit.path = new_path
                target_tile = unit.path[0]
                if self._unit_on_tile(target_tile, exclude_id=unit.id) is not None:
                    return
            else:
                sidestep = self._sidestep_tile(unit, target_tile)
                if sidestep is not None and (not unit.path or unit.path[0] != sidestep):
                    unit.path = [sidestep] + unit.path
                return
        target_x = (target_tile[0] + 0.5) * TILE_SIZE
        target_y = (target_tile[1] + 0.5) * TILE_SIZE
        dx = target_x - unit.x
        dy = target_y - unit.y
        distance = math.hypot(dx, dy)
        if distance < 1.5:
            unit.x = target_x
            unit.y = target_y
            unit.path.pop(0)
            return
        step = unit.spec.speed * dt
        if step >= distance:
            unit.x = target_x
            unit.y = target_y
            unit.path.pop(0)
        else:
            unit.x += dx / distance * step
            unit.y += dy / distance * step
        unit.facing = _facing_from_delta(dx, dy)

    def _update_attack(self, unit: Unit, dt: float, events: list[str]) -> None:
        target = self.entity_by_id(unit.target_id or -1)
        if target is None:
            unit.state = "idle"
            unit.target_id = None
            unit.path = []
            return
        if self._distance_to_entity(unit, target) <= unit.spec.attack_range:
            unit.path = []
            if unit.attack_timer <= 0:
                target.hp -= unit.spec.attack_damage
                unit.attack_timer = unit.spec.attack_cooldown
                events.append("attack")
                tx, ty = target.center if isinstance(target, Building) else (target.x, target.y)
                unit.facing = _facing_from_delta(tx - unit.x, ty - unit.y)
        else:
            if unit.repath_timer <= 0 or not unit.path:
                unit.path = self._path_to_entity(unit, target)
                unit.repath_timer = 0.45
            self._follow_path(unit, dt)

    def _update_harvest(self, unit: Unit, dt: float, events: list[str]) -> None:
        mine = self.mine_by_id(unit.mine_id or -1)
        if mine is None or mine.amount <= 0:
            unit.state = "idle"
            unit.mine_id = None
            return
        if not self._adjacent_to_rect(unit.tile, mine.tile_x, mine.tile_y, mine.tile_w, mine.tile_h):
            if not unit.path:
                unit.path = self._path_to_rect(unit.tile, mine.tile_x, mine.tile_y, mine.tile_w, mine.tile_h)
            self._follow_path(unit, dt)
            return
        unit.gather_timer += dt
        if unit.gather_timer >= unit.spec.gather_time:
            unit.gather_timer = 0.0
            taken = min(unit.spec.carry_capacity, mine.amount)
            mine.amount -= taken
            unit.carried_gold = taken
            unit.state = "returning"
            unit.path = self._path_to_town_hall(unit.tile)
            events.append("harvest")

    def _update_return(self, unit: Unit, dt: float, events: list[str]) -> None:
        town_hall = self._nearest_player_town_hall(unit.tile)
        if town_hall is None:
            unit.state = "idle"
            return
        if not self._adjacent_to_rect(unit.tile, town_hall.tile_x, town_hall.tile_y, town_hall.tile_w, town_hall.tile_h):
            if not unit.path:
                unit.path = self._path_to_rect(unit.tile, town_hall.tile_x, town_hall.tile_y, town_hall.tile_w, town_hall.tile_h)
            self._follow_path(unit, dt)
            return
        self.resources[PLAYER_FACTION] += unit.carried_gold
        unit.carried_gold = 0
        events.append("deposit")
        if unit.mine_id and (mine := self.mine_by_id(unit.mine_id)) and mine.amount > 0:
            unit.state = "harvesting"
            unit.path = self._path_to_rect(unit.tile, mine.tile_x, mine.tile_y, mine.tile_w, mine.tile_h)
        else:
            unit.state = "idle"
            unit.mine_id = None

    def _update_build(self, unit: Unit, dt: float, events: list[str]) -> None:
        building = self.building_by_id(unit.build_id or -1)
        if building is None:
            unit.state = "idle"
            unit.build_id = None
            return
        if not self._adjacent_to_rect(unit.tile, building.tile_x, building.tile_y, building.tile_w, building.tile_h):
            if not unit.path:
                unit.path = self._path_to_rect(unit.tile, building.tile_x, building.tile_y, building.tile_w, building.tile_h)
            self._follow_path(unit, dt)
            return
        building.construction_remaining = max(0.0, building.construction_remaining - dt)
        if building.construction_remaining <= 0:
            building.complete = True
            unit.state = "idle"
            unit.build_id = None
            events.append("build_complete")
            self.show_message("Barracks complete.")

    def _process_training(self, dt: float, events: list[str]) -> None:
        for building in self.live_buildings(PLAYER_FACTION):
            if not building.complete or not building.train_queue:
                continue
            if building.train_remaining <= 0:
                unit_kind = building.train_queue[0]
                building.train_remaining = UNIT_SPECS[unit_kind].train_time
            building.train_remaining -= dt
            if building.train_remaining <= 0:
                unit_kind = building.train_queue.pop(0)
                spawn_tile = self._spawn_tile_for_building(building, avoid_units=True)
                if spawn_tile is not None:
                    x = (spawn_tile[0] + 0.5) * TILE_SIZE
                    y = (spawn_tile[1] + 0.5) * TILE_SIZE
                    self.add_unit(unit_kind, PLAYER_FACTION, x, y)
                    events.append("train")
                    self.show_message("Soldier ready.")
                building.train_remaining = 0.0

    def _spawn_enemy_waves(self, events: list[str]) -> None:
        if self.wave_index >= len(self.enemy_waves):
            return
        spawn_time, count = self.enemy_waves[self.wave_index]
        if self.elapsed < spawn_time:
            return
        warcamp = next((b for b in self.live_buildings(ENEMY_FACTION) if b.kind == "warcamp"), None)
        if warcamp is None:
            return
        for index in range(count):
            tile = self._spawn_tile_for_building(warcamp, radius=4 + index, avoid_units=True)
            if tile is None:
                continue
            raider = self.add_unit("raider", ENEMY_FACTION, (tile[0] + 0.5) * TILE_SIZE, (tile[1] + 0.5) * TILE_SIZE)
            target = self._nearest_player_entity(raider)
            if target is not None:
                raider.state = "attacking"
                raider.target_id = target.id
        self.wave_index += 1
        events.append("wave")
        self.show_message("Mireborn raiders are attacking!", 4.0)

    def _update_enemy_ai(self) -> None:
        for unit in self.live_units(ENEMY_FACTION):
            target = self.entity_by_id(unit.target_id or -1)
            if unit.state == "attacking" and target is not None and target.faction == PLAYER_FACTION:
                continue
            if unit.state == "guarding":
                target = self._nearest_player_entity(unit)
                if target is not None and self._distance_to_entity(unit, target) <= 230:
                    unit.state = "attacking"
                    unit.target_id = target.id
                continue
            target = self._nearest_player_entity(unit)
            if target is not None:
                unit.state = "attacking"
                unit.target_id = target.id
                unit.path = []
                unit.repath_timer = 0.0

    def _update_auto_acquire(self) -> None:
        for unit in self.live_units(PLAYER_FACTION):
            if unit.kind != "soldier" or unit.state != "idle":
                continue
            target = self._nearest_enemy_entity(unit, max_distance=150)
            if target is not None:
                unit.state = "attacking"
                unit.target_id = target.id

    def _cleanup_dead(self) -> None:
        self.selected_ids = {
            entity_id for entity_id in self.selected_ids if self.entity_by_id(entity_id) is not None
        }
        for unit in self.units:
            if unit.hp <= 0:
                unit.path = []
                unit.state = "dead"

    def _check_outcome(self, events: list[str]) -> None:
        warcamp_alive = any(b.kind == "warcamp" and b.faction == ENEMY_FACTION and b.alive for b in self.buildings)
        town_hall_alive = any(b.kind == "town_hall" and b.faction == PLAYER_FACTION and b.alive for b in self.buildings)
        if not warcamp_alive:
            self.outcome = "victory"
            self.show_message("Victory! The warcamp is broken.", 99.0)
            events.append("victory")
        elif not town_hall_alive:
            self.outcome = "defeat"
            self.show_message("Defeat. The Frontier Hall has fallen.", 99.0)
            events.append("defeat")

    def _path_to_tile(self, start: tuple[int, int], goal: tuple[int, int]) -> list[tuple[int, int]]:
        return find_path_to_any(start, [goal], self._passable, MAP_WIDTH, MAP_HEIGHT)

    def _path_to_rect(self, start: tuple[int, int], tile_x: int, tile_y: int, tile_w: int, tile_h: int) -> list[tuple[int, int]]:
        goals = [tile for tile in tiles_around_rect(tile_x, tile_y, tile_w, tile_h) if self._passable(tile)]
        return find_path_to_any(start, goals, self._passable, MAP_WIDTH, MAP_HEIGHT)

    def _path_to_entity(self, unit: Unit, target: Unit | Building) -> list[tuple[int, int]]:
        if isinstance(target, Unit):
            goals = [tile for tile in spiral_tiles(target.tile, 1) if self._passable(tile)]
            return find_path_to_any(unit.tile, goals, self._passable, MAP_WIDTH, MAP_HEIGHT)
        return self._path_to_rect(unit.tile, target.tile_x, target.tile_y, target.tile_w, target.tile_h)

    def _path_to_town_hall(self, start: tuple[int, int]) -> list[tuple[int, int]]:
        town_hall = self._nearest_player_town_hall(start)
        if town_hall is None:
            return []
        return self._path_to_rect(start, town_hall.tile_x, town_hall.tile_y, town_hall.tile_w, town_hall.tile_h)

    def _passable(self, tile: tuple[int, int]) -> bool:
        return not self.map.is_blocked(tile, self.live_buildings())

    def _first_reachable_goal(
        self,
        unit: Unit,
        goals: list[tuple[int, int]],
        reserved: set[tuple[int, int]],
        moving_ids: set[int],
    ) -> tuple[tuple[int, int] | None, list[tuple[int, int]]]:
        start = unit.tile
        for goal in goals:
            if goal in reserved:
                continue
            if self._unit_on_tile(goal, exclude_id=unit.id, ignore_ids=moving_ids) is not None:
                continue
            if goal == start:
                return goal, []
            path = self._path_to_tile_avoiding_units(start, goal, unit, ignore_ids=moving_ids)
            if path:
                return goal, path
        return None, []

    def _path_to_tile_avoiding_units(
        self,
        start: tuple[int, int],
        goal: tuple[int, int],
        unit: Unit,
        ignore_ids: set[int] | None = None,
    ) -> list[tuple[int, int]]:
        ignore_ids = ignore_ids or set()

        def passable(tile: tuple[int, int]) -> bool:
            if tile == start:
                return True
            if not self._passable(tile):
                return False
            return self._unit_on_tile(tile, exclude_id=unit.id, ignore_ids=ignore_ids) is None

        return find_path_to_any(start, [goal], passable, MAP_WIDTH, MAP_HEIGHT)

    def _spawn_tile_for_building(
        self,
        building: Building,
        radius: int = 3,
        avoid_units: bool = False,
    ) -> tuple[int, int] | None:
        center = int(building.center[0] // TILE_SIZE), int(building.center[1] // TILE_SIZE)
        for tile in spiral_tiles(center, radius):
            if self._passable(tile) and (not avoid_units or not self._unit_near_tile(tile)):
                return tile
        return None

    def _unit_near_tile(self, tile: tuple[int, int]) -> bool:
        center_x = (tile[0] + 0.5) * TILE_SIZE
        center_y = (tile[1] + 0.5) * TILE_SIZE
        return any(
            math.dist((unit.x, unit.y), (center_x, center_y)) < SEPARATION_DISTANCE
            for unit in self.live_units()
        )

    def _unit_on_tile(
        self,
        tile: tuple[int, int],
        exclude_id: int | None = None,
        ignore_ids: set[int] | None = None,
    ) -> Unit | None:
        ignore_ids = ignore_ids or set()
        for unit in self.live_units():
            if unit.id == exclude_id or unit.id in ignore_ids:
                continue
            if unit.tile == tile:
                return unit
        return None

    def _sidestep_tile(self, unit: Unit, blocked_tile: tuple[int, int]) -> tuple[int, int] | None:
        current = unit.tile
        dx = blocked_tile[0] - current[0]
        dy = blocked_tile[1] - current[1]
        if abs(dx) > abs(dy):
            candidates = [
                (current[0], current[1] - 1),
                (current[0], current[1] + 1),
                (current[0] - (1 if dx > 0 else -1), current[1]),
            ]
        else:
            candidates = [
                (current[0] - 1, current[1]),
                (current[0] + 1, current[1]),
                (current[0], current[1] - (1 if dy > 0 else -1)),
            ]
        candidates.extend(tile for tile in spiral_tiles(current, 2) if tile != current)
        seen: set[tuple[int, int]] = set()
        for tile in candidates:
            if tile in seen:
                continue
            seen.add(tile)
            if not self._passable(tile):
                continue
            if self._unit_on_tile(tile, exclude_id=unit.id) is not None:
                continue
            return tile
        return None

    def _resolve_unit_overlaps(self) -> None:
        units = self.live_units()
        for i, first in enumerate(units):
            for second in units[i + 1 :]:
                dx = second.x - first.x
                dy = second.y - first.y
                distance = math.hypot(dx, dy)
                min_distance = max(SEPARATION_DISTANCE, first.spec.footprint + second.spec.footprint)
                if distance >= min_distance:
                    continue
                if distance < 0.01:
                    angle = (first.id * 37 + second.id * 17) % 360
                    dx = math.cos(math.radians(angle))
                    dy = math.sin(math.radians(angle))
                    distance = 1.0
                push = (min_distance - distance) * 0.5
                nx = dx / distance
                ny = dy / distance
                self._try_push_unit(first, -nx * push, -ny * push)
                self._try_push_unit(second, nx * push, ny * push)

    def _try_push_unit(self, unit: Unit, dx: float, dy: float) -> None:
        world_w = self.map.width * TILE_SIZE
        world_h = self.map.height * TILE_SIZE
        new_x = min(max(unit.spec.footprint, unit.x + dx), world_w - unit.spec.footprint)
        new_y = min(max(unit.spec.footprint, unit.y + dy), world_h - unit.spec.footprint)
        if self._passable(self._world_to_tile(new_x, new_y)):
            unit.x = new_x
            unit.y = new_y

    def _nearest_player_town_hall(self, start: tuple[int, int]) -> Building | None:
        halls = [b for b in self.live_buildings(PLAYER_FACTION) if b.kind == "town_hall"]
        if not halls:
            return None
        return min(halls, key=lambda b: abs(b.tile_x - start[0]) + abs(b.tile_y - start[1]))

    def _nearest_player_entity(self, unit: Unit) -> Unit | Building | None:
        targets: list[Unit | Building] = self.live_units(PLAYER_FACTION) + self.live_buildings(PLAYER_FACTION)
        if not targets:
            return None
        return min(targets, key=lambda target: self._distance_to_entity(unit, target))

    def _nearest_enemy_entity(self, unit: Unit, max_distance: float) -> Unit | Building | None:
        targets: list[Unit | Building] = self.live_units(ENEMY_FACTION) + self.live_buildings(ENEMY_FACTION)
        if not targets:
            return None
        target = min(targets, key=lambda item: self._distance_to_entity(unit, item))
        return target if self._distance_to_entity(unit, target) <= max_distance else None

    def _distance_to_entity(self, unit: Unit, target: Unit | Building) -> float:
        if isinstance(target, Unit):
            return max(0.0, math.dist((unit.x, unit.y), (target.x, target.y)) - target.spec.footprint)
        left = target.tile_x * TILE_SIZE
        top = target.tile_y * TILE_SIZE
        right = (target.tile_x + target.tile_w) * TILE_SIZE
        bottom = (target.tile_y + target.tile_h) * TILE_SIZE
        closest_x = min(max(unit.x, left), right)
        closest_y = min(max(unit.y, top), bottom)
        return math.dist((unit.x, unit.y), (closest_x, closest_y))

    @staticmethod
    def _adjacent_to_rect(tile: tuple[int, int], tile_x: int, tile_y: int, tile_w: int, tile_h: int) -> bool:
        x, y = tile
        in_x_band = tile_x - 1 <= x <= tile_x + tile_w
        in_y_band = tile_y - 1 <= y <= tile_y + tile_h
        inside = tile_x <= x < tile_x + tile_w and tile_y <= y < tile_y + tile_h
        return in_x_band and in_y_band and not inside

    @staticmethod
    def _world_to_tile(world_x: float, world_y: float) -> tuple[int, int]:
        return int(world_x // TILE_SIZE), int(world_y // TILE_SIZE)

    def _next_id(self) -> int:
        entity_id = self.next_id
        self.next_id += 1
        return entity_id


def _facing_from_delta(dx: float, dy: float) -> str:
    if abs(dx) > abs(dy):
        return "east" if dx > 0 else "west"
    return "south" if dy > 0 else "north"
