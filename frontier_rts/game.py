from __future__ import annotations

import os
import sys

import pygame

from .assets import AssetManager, draw_panel, pulse_color
from .audio import AudioManager
from .config import (
    CAMERA_SPEED,
    EDGE_SCROLL,
    FPS,
    HUD_HEIGHT,
    PLAYER_FACTION,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SELECTION_DRAG_THRESHOLD,
    TILE_SIZE,
    VIEW_HEIGHT,
    VIEW_WIDTH,
)
from .data import BUILDING_SPECS, UNIT_SPECS
from .state import Building, GameState, Unit


class RTSGame:
    def __init__(self, headless: bool = False) -> None:
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
            os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Frontier RTS Vertical Slice")
        self.clock = pygame.time.Clock()
        self.assets = AssetManager()
        self.audio = AudioManager()
        self.state = GameState()
        self.terrain_surface = self.assets.build_terrain_surface(self.state.map)
        self.camera_x = 0.0
        self.camera_y = 18 * TILE_SIZE
        self.drag_start: tuple[int, int] | None = None
        self.drag_current: tuple[int, int] | None = None
        self.placement_kind: str | None = None
        self.running = True
        self.headless = headless

    def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000)
            self.handle_events()
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self._handle_key(event)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                self._handle_mouse_down(event)
            elif event.type == pygame.MOUSEBUTTONUP:
                self._handle_mouse_up(event)
            elif event.type == pygame.MOUSEMOTION:
                if self.drag_start is not None:
                    self.drag_current = event.pos

    def update(self, dt: float) -> None:
        self._pan_camera(dt)
        for event_name in self.state.tick(dt):
            self.audio.play(event_name)

    def draw(self) -> None:
        self.screen.fill((14, 18, 18))
        self._draw_world()
        self._draw_drag_box()
        self._draw_placement()
        self._draw_hud()
        self._draw_message()
        self._draw_outcome()

    def selected_entities(self) -> list[Unit | Building]:
        entities: list[Unit | Building] = []
        for entity_id in self.state.selected_ids:
            entity = self.state.entity_by_id(entity_id)
            if entity is not None and entity.faction == PLAYER_FACTION:
                entities.append(entity)
        return entities

    def _handle_key(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_ESCAPE:
            if self.placement_kind:
                self.placement_kind = None
            else:
                self.running = False
        elif event.key == pygame.K_r:
            self._restart()
        elif event.key == pygame.K_b:
            if any(isinstance(e, Unit) and e.kind == "worker" for e in self.selected_entities()):
                self.placement_kind = "barracks"
        elif event.key == pygame.K_s:
            self._train_from_selected()
        elif event.key == pygame.K_SPACE:
            self._focus_on_selection()

    def _handle_mouse_down(self, event: pygame.event.Event) -> None:
        if event.button == 1:
            if event.pos[1] >= VIEW_HEIGHT:
                self._handle_hud_click(event.pos)
                return
            self.drag_start = event.pos
            self.drag_current = event.pos
        elif event.button == 3:
            if self.placement_kind:
                self.placement_kind = None
                return
            if event.pos[1] < VIEW_HEIGHT:
                self._issue_context_command(event.pos)

    def _handle_mouse_up(self, event: pygame.event.Event) -> None:
        if event.button != 1 or self.drag_start is None:
            return
        start = self.drag_start
        current = event.pos
        self.drag_start = None
        self.drag_current = None
        if start[1] >= VIEW_HEIGHT:
            return
        if self.placement_kind:
            self._place_building(current)
            return
        if abs(current[0] - start[0]) > SELECTION_DRAG_THRESHOLD or abs(current[1] - start[1]) > SELECTION_DRAG_THRESHOLD:
            self._select_rect(start, current)
        else:
            self._select_at(current)

    def _handle_hud_click(self, pos: tuple[int, int]) -> None:
        for action, rect, _label, _icon in self._command_buttons():
            if rect.collidepoint(pos):
                if action == "build_barracks":
                    self.placement_kind = "barracks"
                elif action == "train_soldier":
                    self._train_from_selected()
                elif action == "stop":
                    self.state.stop_units([e.id for e in self.selected_entities() if isinstance(e, Unit)])
                self.audio.play("command")
                return

    def _train_from_selected(self) -> None:
        for entity in self.selected_entities():
            if isinstance(entity, Building) and entity.kind == "barracks":
                if self.state.queue_train(entity.id, "soldier"):
                    self.audio.play("command")
                return

    def _place_building(self, screen_pos: tuple[int, int]) -> None:
        if not self.placement_kind:
            return
        tile_x, tile_y = self._screen_to_tile(screen_pos)
        worker = next((e for e in self.selected_entities() if isinstance(e, Unit) and e.kind == "worker"), None)
        if worker is not None and self.state.begin_building(worker.id, self.placement_kind, tile_x, tile_y):
            self.audio.play("command")
            self.placement_kind = None

    def _issue_context_command(self, screen_pos: tuple[int, int]) -> None:
        world_x, world_y = self._screen_to_world(screen_pos)
        selected_units = [e for e in self.selected_entities() if isinstance(e, Unit)]
        if not selected_units:
            return
        target = self.state.entity_at_world(world_x, world_y)
        if target is not None and target.faction != PLAYER_FACTION:
            self.state.issue_attack([unit.id for unit in selected_units], target.id)
            self.audio.play("command")
            return
        mine = self.state.map.mine_at_world(world_x, world_y)
        if mine is not None:
            self.state.issue_harvest([unit.id for unit in selected_units], mine.id)
            self.audio.play("command")
            return
        if self.state.issue_move([unit.id for unit in selected_units], world_x, world_y):
            self.audio.play("command")

    def _select_at(self, screen_pos: tuple[int, int]) -> None:
        world_x, world_y = self._screen_to_world(screen_pos)
        entity = self.state.entity_at_world(world_x, world_y, player_only=True)
        self.state.selected_ids.clear()
        if entity is not None:
            self.state.selected_ids.add(entity.id)
            self.audio.play("select")

    def _select_rect(self, start: tuple[int, int], end: tuple[int, int]) -> None:
        left = min(start[0], end[0])
        top = min(start[1], end[1])
        right = max(start[0], end[0])
        bottom = max(start[1], end[1])
        selected: set[int] = set()
        for unit in self.state.live_units(PLAYER_FACTION):
            sx = int(unit.x - self.camera_x)
            sy = int(unit.y - self.camera_y)
            if left <= sx <= right and top <= sy <= bottom:
                selected.add(unit.id)
        self.state.selected_ids = selected
        if selected:
            self.audio.play("select")

    def _draw_world(self) -> None:
        source_rect = pygame.Rect(int(self.camera_x), int(self.camera_y), VIEW_WIDTH, VIEW_HEIGHT)
        self.screen.blit(self.terrain_surface, (0, 0), source_rect)

        for mine in self.state.map.mines:
            pos = (mine.tile_x * TILE_SIZE - self.camera_x, mine.tile_y * TILE_SIZE - self.camera_y)
            self.screen.blit(self.assets.buildings["gold_mine"], pos)
            if mine.amount <= 0:
                depleted = pygame.Surface((64, 64), pygame.SRCALPHA)
                depleted.fill((0, 0, 0, 120))
                self.screen.blit(depleted, pos)

        drawables: list[tuple[float, Unit | Building]] = []
        drawables.extend((b.tile_y * TILE_SIZE + b.tile_h * TILE_SIZE, b) for b in self.state.live_buildings())
        drawables.extend((u.y, u) for u in self.state.live_units())
        for _sort_y, entity in sorted(drawables, key=lambda item: item[0]):
            if isinstance(entity, Building):
                self._draw_building(entity)
            else:
                self._draw_unit(entity)

        pygame.draw.rect(self.screen, (0, 0, 0), (0, 0, VIEW_WIDTH, VIEW_HEIGHT), 2)

    def _draw_building(self, building: Building) -> None:
        sprite = self.assets.buildings[building.kind]
        x = building.tile_x * TILE_SIZE - self.camera_x
        y = building.tile_y * TILE_SIZE - self.camera_y
        shadow = pygame.Surface((building.tile_w * TILE_SIZE, max(12, building.tile_h * 8)), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 72), shadow.get_rect())
        self.screen.blit(shadow, (x, y + building.tile_h * TILE_SIZE - shadow.get_height() // 2))
        self.screen.blit(sprite, (x, y))
        if not building.complete:
            overlay = pygame.Surface((building.tile_w * TILE_SIZE, building.tile_h * TILE_SIZE), pygame.SRCALPHA)
            overlay.fill((72, 62, 43, 120))
            for line_x in range(0, overlay.get_width(), 12):
                pygame.draw.line(overlay, (215, 174, 91, 180), (line_x, overlay.get_height()), (line_x + 22, 0), 2)
            self.screen.blit(overlay, (x, y))
            progress = 1 - building.construction_remaining / max(0.01, building.spec.build_time)
            self._draw_progress_bar(x, y - 9, building.tile_w * TILE_SIZE, progress, (218, 170, 61))
        if building.id in self.state.selected_ids:
            pygame.draw.rect(self.screen, (236, 214, 96), (x - 2, y - 2, building.tile_w * TILE_SIZE + 4, building.tile_h * TILE_SIZE + 4), 2)
        self._draw_health_bar(x, y - 6, building.tile_w * TILE_SIZE, building.hp, building.spec.max_hp)

    def _draw_unit(self, unit: Unit) -> None:
        sprite = self.assets.unit_sprite(unit.kind, unit.facing, unit.anim_time, unit.state)
        x = unit.x - self.camera_x - sprite.get_width() / 2
        y = unit.y - self.camera_y - sprite.get_height() / 2
        shadow_rect = pygame.Rect(0, 0, int(sprite.get_width() * 0.68), 8)
        shadow_rect.center = (int(unit.x - self.camera_x), int(unit.y - self.camera_y + sprite.get_height() * 0.34))
        shadow = pygame.Surface(shadow_rect.size, pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 92), shadow.get_rect())
        self.screen.blit(shadow, shadow_rect)
        if unit.id in self.state.selected_ids:
            ring = pygame.Rect(0, 0, int(sprite.get_width() * 0.78), 10)
            ring.center = (int(unit.x - self.camera_x), int(unit.y - self.camera_y + sprite.get_height() * 0.31))
            pygame.draw.ellipse(self.screen, (246, 221, 84), ring, 2)
        self.screen.blit(sprite, (x, y))
        self._draw_health_bar(x + 5, y - 5, sprite.get_width() - 10, unit.hp, unit.spec.max_hp)
        if unit.kind == "worker" and unit.carried_gold:
            pygame.draw.rect(self.screen, (241, 197, 59), (x + sprite.get_width() - 13, y + 9, 6, 6))

    def _draw_health_bar(self, x: float, y: float, width: float, hp: int, max_hp: int) -> None:
        if hp >= max_hp:
            return
        pygame.draw.rect(self.screen, (30, 12, 12), (x, y, width, 4))
        fill = max(0, width * hp / max_hp)
        color = (55, 178, 74) if hp / max_hp > 0.45 else (217, 78, 52)
        pygame.draw.rect(self.screen, color, (x, y, fill, 4))

    def _draw_progress_bar(self, x: float, y: float, width: float, progress: float, color: tuple[int, int, int]) -> None:
        progress = min(1.0, max(0.0, progress))
        pygame.draw.rect(self.screen, (29, 24, 20), (x, y, width, 5))
        pygame.draw.rect(self.screen, color, (x, y, width * progress, 5))

    def _draw_drag_box(self) -> None:
        if self.drag_start is None or self.drag_current is None or self.placement_kind:
            return
        left = min(self.drag_start[0], self.drag_current[0])
        top = min(self.drag_start[1], self.drag_current[1])
        width = abs(self.drag_current[0] - self.drag_start[0])
        height = abs(self.drag_current[1] - self.drag_start[1])
        pygame.draw.rect(self.screen, (91, 176, 232), (left, top, width, height), 1)

    def _draw_placement(self) -> None:
        if not self.placement_kind:
            return
        mouse = pygame.mouse.get_pos()
        if mouse[1] >= VIEW_HEIGHT:
            return
        tile_x, tile_y = self._screen_to_tile(mouse)
        spec = BUILDING_SPECS[self.placement_kind]
        valid = self.state.can_place_building(self.placement_kind, tile_x, tile_y)
        rect = pygame.Rect(
            tile_x * TILE_SIZE - self.camera_x,
            tile_y * TILE_SIZE - self.camera_y,
            spec.tile_w * TILE_SIZE,
            spec.tile_h * TILE_SIZE,
        )
        color = (82, 210, 95, 98) if valid else (220, 68, 54, 105)
        overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
        overlay.fill(color)
        self.screen.blit(overlay, rect)
        pygame.draw.rect(self.screen, (235, 230, 176) if valid else (239, 91, 68), rect, 2)

    def _draw_hud(self) -> None:
        hud_rect = pygame.Rect(0, VIEW_HEIGHT, SCREEN_WIDTH, HUD_HEIGHT)
        draw_panel(self.screen, hud_rect)
        gold_text = self.assets.font.render(f"Gold: {self.state.resources[PLAYER_FACTION]}", False, (236, 208, 93))
        self.screen.blit(gold_text, (18, VIEW_HEIGHT + 14))
        time_text = self.assets.small_font.render(f"Time {int(self.state.elapsed // 60):02d}:{int(self.state.elapsed % 60):02d}", False, (194, 190, 170))
        self.screen.blit(time_text, (18, VIEW_HEIGHT + 38))

        selected = self.selected_entities()
        self._draw_selection_panel(selected)
        for _action, rect, label, icon_name in self._command_buttons():
            self._draw_command_button(rect, label, icon_name)

    def _draw_selection_panel(self, selected: list[Unit | Building]) -> None:
        panel = pygame.Rect(168, VIEW_HEIGHT + 12, 346, 102)
        pygame.draw.rect(self.screen, (30, 32, 30), panel)
        pygame.draw.rect(self.screen, (93, 82, 60), panel, 1)
        if not selected:
            text = self.assets.font.render("No selection", False, (166, 158, 134))
            self.screen.blit(text, (panel.x + 14, panel.y + 14))
            return
        if len(selected) > 1:
            workers = sum(isinstance(e, Unit) and e.kind == "worker" for e in selected)
            soldiers = sum(isinstance(e, Unit) and e.kind == "soldier" for e in selected)
            text = self.assets.font.render(f"Selected: {len(selected)}  Workers {workers}  Soldiers {soldiers}", False, (226, 221, 190))
            self.screen.blit(text, (panel.x + 14, panel.y + 14))
            return
        entity = selected[0]
        name = entity.spec.display_name
        hp = f"HP {entity.hp}/{entity.spec.max_hp}"
        self.screen.blit(self.assets.font.render(name, False, (226, 221, 190)), (panel.x + 14, panel.y + 12))
        self.screen.blit(self.assets.small_font.render(hp, False, (142, 220, 124)), (panel.x + 14, panel.y + 36))
        if isinstance(entity, Unit):
            status = entity.state.capitalize()
            if entity.kind == "worker" and entity.carried_gold:
                status += f" gold {entity.carried_gold}"
            self.screen.blit(self.assets.small_font.render(status, False, (190, 184, 158)), (panel.x + 14, panel.y + 58))
        elif isinstance(entity, Building):
            if not entity.complete:
                progress = 1 - entity.construction_remaining / max(0.01, entity.spec.build_time)
                status = f"Constructing {int(progress * 100)}%"
            elif entity.train_queue:
                status = f"Training {len(entity.train_queue)}"
            else:
                status = "Ready"
            self.screen.blit(self.assets.small_font.render(status, False, (190, 184, 158)), (panel.x + 14, panel.y + 58))

    def _command_buttons(self) -> list[tuple[str, pygame.Rect, str, str]]:
        selected = self.selected_entities()
        actions: list[tuple[str, str, str]] = []
        if any(isinstance(e, Unit) and e.kind == "worker" for e in selected):
            actions.append(("build_barracks", "Barracks (B)", "build_barracks"))
        if any(isinstance(e, Building) and e.kind == "barracks" and e.complete for e in selected):
            actions.append(("train_soldier", "Soldier (S)", "train_soldier"))
        if any(isinstance(e, Unit) for e in selected):
            actions.append(("stop", "Stop", "stop"))
        result = []
        start_x = 548
        for i, action in enumerate(actions):
            rect = pygame.Rect(start_x + i * 126, VIEW_HEIGHT + 24, 112, 68)
            result.append((action[0], rect, action[1], action[2]))
        return result

    def _draw_command_button(self, rect: pygame.Rect, label: str, icon_name: str) -> None:
        mouse_over = rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(self.screen, (64, 61, 52) if mouse_over else (47, 47, 42), rect)
        pygame.draw.rect(self.screen, (146, 126, 76), rect, 2)
        self.screen.blit(self.assets.icons[icon_name], (rect.x + 8, rect.y + 8))
        words = label.split(" ")
        first = words[0]
        rest = " ".join(words[1:])
        self.screen.blit(self.assets.small_font.render(first, False, (231, 222, 183)), (rect.x + 44, rect.y + 12))
        if rest:
            self.screen.blit(self.assets.small_font.render(rest, False, (188, 180, 151)), (rect.x + 44, rect.y + 30))

    def _draw_message(self) -> None:
        if self.state.message_timer <= 0:
            return
        text = self.assets.font.render(self.state.message, False, (248, 226, 133))
        rect = text.get_rect(center=(SCREEN_WIDTH // 2, 22))
        bg = rect.inflate(18, 8)
        pygame.draw.rect(self.screen, (25, 25, 22), bg)
        pygame.draw.rect(self.screen, (116, 91, 48), bg, 1)
        self.screen.blit(text, rect)

    def _draw_outcome(self) -> None:
        if not self.state.outcome:
            return
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 145))
        self.screen.blit(overlay, (0, 0))
        title = "VICTORY" if self.state.outcome == "victory" else "DEFEAT"
        color = pulse_color((237, 205, 92), pygame.time.get_ticks() / 1000) if title == "VICTORY" else (216, 76, 62)
        text = self.assets.big_font.render(title, False, color)
        self.screen.blit(text, text.get_rect(center=(SCREEN_WIDTH // 2, 248)))
        prompt = self.assets.font.render("Press R to restart or Esc to quit", False, (230, 224, 190))
        self.screen.blit(prompt, prompt.get_rect(center=(SCREEN_WIDTH // 2, 296)))

    def _pan_camera(self, dt: float) -> None:
        keys = pygame.key.get_pressed()
        mouse_x, mouse_y = pygame.mouse.get_pos()
        dx = 0
        dy = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a] or mouse_x <= EDGE_SCROLL:
            dx -= 1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d] or mouse_x >= SCREEN_WIDTH - EDGE_SCROLL:
            dx += 1
        if keys[pygame.K_UP] or keys[pygame.K_w] or mouse_y <= EDGE_SCROLL:
            dy -= 1
        if keys[pygame.K_DOWN] or keys[pygame.K_s] or (VIEW_HEIGHT - EDGE_SCROLL <= mouse_y < VIEW_HEIGHT):
            dy += 1
        self.camera_x = min(max(0.0, self.camera_x + dx * CAMERA_SPEED * dt), self.state.map.width * TILE_SIZE - VIEW_WIDTH)
        self.camera_y = min(max(0.0, self.camera_y + dy * CAMERA_SPEED * dt), self.state.map.height * TILE_SIZE - VIEW_HEIGHT)

    def _focus_on_selection(self) -> None:
        selected = self.selected_entities()
        if not selected:
            return
        entity = selected[0]
        if isinstance(entity, Unit):
            x, y = entity.x, entity.y
        else:
            x, y = entity.center
        self.camera_x = min(max(0.0, x - VIEW_WIDTH / 2), self.state.map.width * TILE_SIZE - VIEW_WIDTH)
        self.camera_y = min(max(0.0, y - VIEW_HEIGHT / 2), self.state.map.height * TILE_SIZE - VIEW_HEIGHT)

    def _restart(self) -> None:
        self.state = GameState()
        self.terrain_surface = self.assets.build_terrain_surface(self.state.map)
        self.camera_x = 0.0
        self.camera_y = 18 * TILE_SIZE
        self.placement_kind = None

    def _screen_to_world(self, pos: tuple[int, int]) -> tuple[float, float]:
        return pos[0] + self.camera_x, pos[1] + self.camera_y

    def _screen_to_tile(self, pos: tuple[int, int]) -> tuple[int, int]:
        world_x, world_y = self._screen_to_world(pos)
        return int(world_x // TILE_SIZE), int(world_y // TILE_SIZE)


def main() -> None:
    game = RTSGame()
    try:
        game.run()
    except KeyboardInterrupt:
        pygame.quit()
        sys.exit(130)
