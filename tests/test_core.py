import unittest
import math

from frontier_rts.config import PLAYER_FACTION, TILE_SIZE
from frontier_rts.data import BUILDING_SPECS, UNIT_SPECS
from frontier_rts.pathfinding import astar
from frontier_rts.state import GameState


class PathfindingTests(unittest.TestCase):
    def test_astar_avoids_blocked_tiles(self) -> None:
        blocked = {(2, 0), (2, 1), (2, 3), (2, 4)}

        def passable(tile: tuple[int, int]) -> bool:
            return tile not in blocked

        path = astar((0, 2), (4, 2), passable, 5, 5)
        self.assertTrue(path)
        self.assertIn((2, 2), path)
        self.assertNotIn((2, 1), path)


class GameStateTests(unittest.TestCase):
    def test_building_placement_and_start_build(self) -> None:
        state = GameState()
        worker = next(unit for unit in state.live_units(PLAYER_FACTION) if unit.kind == "worker")
        state.resources[PLAYER_FACTION] = 200
        starting_gold = state.resources[PLAYER_FACTION]

        self.assertFalse(state.can_place_building("barracks", 6, 28))
        self.assertTrue(state.can_place_building("barracks", 12, 34))
        self.assertTrue(state.begin_building(worker.id, "barracks", 12, 34))
        self.assertEqual(state.resources[PLAYER_FACTION], starting_gold - BUILDING_SPECS["barracks"].cost)
        barracks = next(building for building in state.live_buildings(PLAYER_FACTION) if building.kind == "barracks")
        self.assertFalse(barracks.complete)

    def test_worker_harvests_and_deposits_gold(self) -> None:
        state = GameState()
        worker = next(unit for unit in state.live_units(PLAYER_FACTION) if unit.kind == "worker")
        mine = state.map.mines[0]
        starting_gold = state.resources[PLAYER_FACTION]

        state.issue_harvest([worker.id], mine.id)
        for _ in range(900):
            state.tick(1 / 30)
            if state.resources[PLAYER_FACTION] > starting_gold:
                break

        self.assertGreater(state.resources[PLAYER_FACTION], starting_gold)
        self.assertLess(mine.amount, 760)

    def test_training_cost_and_spawn(self) -> None:
        state = GameState()
        barracks = state.add_building("barracks", PLAYER_FACTION, 12, 34, complete=True)
        state.resources[PLAYER_FACTION] = 100
        starting_units = len(state.live_units(PLAYER_FACTION))

        self.assertTrue(state.queue_train(barracks.id, "soldier"))
        self.assertEqual(state.resources[PLAYER_FACTION], 100 - UNIT_SPECS["soldier"].cost)
        for _ in range(int(UNIT_SPECS["soldier"].train_time * 30) + 5):
            state.tick(1 / 30)

        self.assertEqual(len(state.live_units(PLAYER_FACTION)), starting_units + 1)
        self.assertFalse(barracks.train_queue)

    def test_move_command_assigns_reachable_distinct_destinations(self) -> None:
        state = GameState()
        units = [unit for unit in state.live_units(PLAYER_FACTION) if unit.kind == "worker"]

        commanded = state.issue_move([unit.id for unit in units], 31 * TILE_SIZE, 21 * TILE_SIZE)

        self.assertEqual(commanded, len(units))
        self.assertTrue(all(unit.path or unit.tile == (31, 21) for unit in units))
        destinations = {unit.path[-1] for unit in units if unit.path}
        self.assertEqual(len(destinations), len(units))

    def test_overlap_resolution_separates_units(self) -> None:
        state = GameState()
        first = state.add_unit("soldier", PLAYER_FACTION, 14.5 * TILE_SIZE, 36.5 * TILE_SIZE)
        second = state.add_unit("soldier", PLAYER_FACTION, 14.5 * TILE_SIZE, 36.5 * TILE_SIZE)

        state.tick(1 / 30)

        self.assertGreater(math.dist((first.x, first.y), (second.x, second.y)), 15)

    def test_moving_unit_paths_around_idle_unit_blocker(self) -> None:
        state = GameState()
        state.enemy_waves = []
        state.units = []
        mover = state.add_unit("soldier", PLAYER_FACTION, 14.5 * TILE_SIZE, 36.5 * TILE_SIZE)
        blocker = state.add_unit("soldier", PLAYER_FACTION, 15.5 * TILE_SIZE, 36.5 * TILE_SIZE)

        state.issue_move([mover.id], 19.5 * TILE_SIZE, 36.5 * TILE_SIZE)
        for _ in range(240):
            state.tick(1 / 30)
            if mover.tile[0] >= 18:
                break

        self.assertGreaterEqual(mover.tile[0], 18)
        self.assertEqual(blocker.tile, (15, 36))

    def test_units_can_pass_head_on_without_deadlock(self) -> None:
        state = GameState()
        state.enemy_waves = []
        state.units = []
        first = state.add_unit("soldier", PLAYER_FACTION, 14.5 * TILE_SIZE, 36.5 * TILE_SIZE)
        second = state.add_unit("soldier", PLAYER_FACTION, 18.5 * TILE_SIZE, 36.5 * TILE_SIZE)

        state.issue_move([first.id], 19.5 * TILE_SIZE, 36.5 * TILE_SIZE)
        state.issue_move([second.id], 13.5 * TILE_SIZE, 36.5 * TILE_SIZE)
        for _ in range(360):
            state.tick(1 / 30)
            if first.tile[0] >= 18 and second.tile[0] <= 14:
                break

        self.assertGreaterEqual(first.tile[0], 18)
        self.assertLessEqual(second.tile[0], 14)

    def test_initial_guards_hold_until_player_approaches(self) -> None:
        state = GameState()

        for _ in range(90):
            state.tick(1 / 30)

        guards = [unit for unit in state.live_units() if unit.faction != PLAYER_FACTION and unit.state == "guarding"]
        self.assertEqual(len(guards), 3)

    def test_combat_can_destroy_warcamp_and_trigger_victory(self) -> None:
        state = GameState()
        warcamp = next(building for building in state.live_buildings() if building.kind == "warcamp")
        soldier = state.add_unit("soldier", PLAYER_FACTION, (warcamp.tile_x - 1 + 0.5) * TILE_SIZE, (warcamp.tile_y + 1) * TILE_SIZE)
        warcamp.hp = 5

        state.issue_attack([soldier.id], warcamp.id)
        for _ in range(40):
            state.tick(1 / 30)
            if state.outcome == "victory":
                break

        self.assertEqual(state.outcome, "victory")

    def test_destroyed_town_hall_triggers_defeat(self) -> None:
        state = GameState()
        town_hall = next(building for building in state.live_buildings(PLAYER_FACTION) if building.kind == "town_hall")
        town_hall.hp = 0

        state.tick(1 / 30)

        self.assertEqual(state.outcome, "defeat")


if __name__ == "__main__":
    unittest.main()
