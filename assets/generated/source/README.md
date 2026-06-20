# AI Image Source Asset Slots

Save image-model source PNGs here before cleanup into `assets/generated/processed/`.

## Full Mission Map

Source: `ai_mission_map_background.png`

Process into the runtime background:

```powershell
python tools\process_ai_map_background.py
```

Prompt direction:

```text
Use case: stylized-concept
Asset type: full mission map background for a top-down pixel-art RTS prototype
Primary request: a single full-bleed original fantasy RTS battlefield map background, not a tile sheet.
Scene/backdrop: dense frontier pine forest, lower-left player clearing, central dirt attack road, rocky gold-mine clearings, blue-green pond, right-side hostile warcamp clearing.
Style/medium: saturated chunky early-1990s fantasy RTS pixel art, top-down orthographic game terrain, hard silhouettes, controlled palette, readable paths.
Composition/framing: complete square mission map, no visible grid, no gutters, no black spaces, no UI, no units, no buildings, no text.
Constraints: original fantasy setting only; do not copy Warcraft factions, buildings, logos, names, or exact visual designs.
Avoid: tile seams, checkerboard layout, black gaps, noisy grass, photorealism, labels, watermark.
```

## Source Sheet

Source: `ai_pixel_rts_source_sheet.png`

Prompt direction:

```text
Use case: stylized-concept
Asset type: pixel-art RTS source sheet
Primary request: original early-90s fantasy RTS pixel-art source sheet for a top-down strategy game.
Subject: blue-gold timber frontier workers, soldiers, town hall, barracks; green-black swamp raiders and warcamp; grass, dirt, forest, water, and gold mine terrain tiles.
Style/medium: chunky low-resolution pixel art, hard outlines, saturated limited palette, readable silhouettes, orthographic top-down game sprites.
Composition/framing: organized sprite and tile sheet, generous padding around each asset, no labels.
Constraints: original factions only; do not copy Warcraft units, buildings, logos, names, or exact compositions; no watermark; no text.
```
