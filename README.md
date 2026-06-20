# Frontier RTS Vertical Slice

A greenfield Python + Pygame real-time strategy prototype with a chunky early-fantasy pixel-art direction.

## Run

```powershell
python main.py
```

## Controls

- Left-click a friendly unit or building to select it.
- Drag-select friendly units.
- Right-click terrain to move selected units.
- Right-click a gold mine with workers selected to harvest.
- Right-click enemy units or buildings to attack.
- Select a worker and press `B`, or click `Barracks`, to place a barracks.
- Select a completed barracks and press `S`, or click `Soldier`, to train soldiers.
- Use WASD, arrow keys, or screen-edge panning to move the camera.
- Press `Space` to center the camera on the current selection.
- Press `R` to restart, `Esc` to cancel placement or quit.

## Goal

Gather gold, build a barracks, train soldiers, survive scripted Mireborn raids, and destroy the warcamp.

## Art Pipeline

The runtime assets are organized behind `frontier_rts.assets.AssetManager`. AI image source sheets live under `assets/generated/source/`, processed runtime crops live under `assets/generated/processed/`, and exported debug sheets live under `assets/generated/sprites/`.

To process the current AI source sheet into runtime crops:

```powershell
python tools\process_ai_source_sheet.py
python tools\process_ai_terrain_sheet.py
python tools\style_art_assets.py
python tools\process_ai_map_background.py
```

To export the active runtime surfaces back to sprite sheets:

```powershell
python tools\export_pixel_sheets.py
```

## Verify

```powershell
python -m unittest discover -s tests
python tools\smoke_test.py
```
