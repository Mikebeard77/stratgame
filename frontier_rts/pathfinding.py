from __future__ import annotations

import heapq
from collections.abc import Callable, Iterable

Tile = tuple[int, int]


def manhattan(a: Tile, b: Tile) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def neighbors(tile: Tile) -> Iterable[Tile]:
    x, y = tile
    yield x + 1, y
    yield x - 1, y
    yield x, y + 1
    yield x, y - 1


def astar(
    start: Tile,
    goal: Tile,
    passable: Callable[[Tile], bool],
    width: int,
    height: int,
) -> list[Tile]:
    if start == goal:
        return []
    if not _in_bounds(start, width, height) or not _in_bounds(goal, width, height):
        return []
    if not passable(goal):
        return []

    open_heap: list[tuple[int, int, Tile]] = []
    heapq.heappush(open_heap, (manhattan(start, goal), 0, start))
    came_from: dict[Tile, Tile | None] = {start: None}
    cost_so_far: dict[Tile, int] = {start: 0}
    tie = 0

    while open_heap:
        _, _, current = heapq.heappop(open_heap)
        if current == goal:
            return _reconstruct_path(came_from, current)

        for nxt in neighbors(current):
            if not _in_bounds(nxt, width, height):
                continue
            if not passable(nxt):
                continue
            new_cost = cost_so_far[current] + 1
            if nxt not in cost_so_far or new_cost < cost_so_far[nxt]:
                cost_so_far[nxt] = new_cost
                tie += 1
                priority = new_cost + manhattan(nxt, goal)
                heapq.heappush(open_heap, (priority, tie, nxt))
                came_from[nxt] = current

    return []


def find_path_to_any(
    start: Tile,
    goals: Iterable[Tile],
    passable: Callable[[Tile], bool],
    width: int,
    height: int,
) -> list[Tile]:
    best_path: list[Tile] = []
    best_len: int | None = None
    for goal in sorted(set(goals), key=lambda tile: manhattan(start, tile)):
        path = astar(start, goal, passable, width, height)
        if path or start == goal:
            length = len(path)
            if best_len is None or length < best_len:
                best_path = path
                best_len = length
                if length <= 1:
                    break
    return best_path


def tiles_around_rect(tile_x: int, tile_y: int, tile_w: int, tile_h: int) -> list[Tile]:
    result: list[Tile] = []
    for x in range(tile_x - 1, tile_x + tile_w + 1):
        result.append((x, tile_y - 1))
        result.append((x, tile_y + tile_h))
    for y in range(tile_y, tile_y + tile_h):
        result.append((tile_x - 1, y))
        result.append((tile_x + tile_w, y))
    return result


def spiral_tiles(center: Tile, radius: int) -> Iterable[Tile]:
    cx, cy = center
    yield center
    for r in range(1, radius + 1):
        for x in range(cx - r, cx + r + 1):
            yield x, cy - r
            yield x, cy + r
        for y in range(cy - r + 1, cy + r):
            yield cx - r, y
            yield cx + r, y


def _reconstruct_path(came_from: dict[Tile, Tile | None], current: Tile) -> list[Tile]:
    path = [current]
    while came_from[current] is not None:
        current = came_from[current]  # type: ignore[assignment]
        path.append(current)
    path.reverse()
    return path[1:]


def _in_bounds(tile: Tile, width: int, height: int) -> bool:
    x, y = tile
    return 0 <= x < width and 0 <= y < height

