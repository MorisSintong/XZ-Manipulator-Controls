# Stage 5 BOM — X Idler Tensioner

**Reference plate:** [`guide/stage5_x_idler_exploded.png`](../guide/stage5_x_idler_exploded.png)

> **Prerequisite:** Uses the GT2 belt routed from Stage 4. Tensioning stroke is `10 mm` (`Y = 279..289`).

## 3D-Printed Parts (PLA+, 0 Supports)
| Check | Part | STL / Print STEP | Qty | `BED_FACE` | Mass Each (g) | Notes |
|---|---|---|---:|:---:|---:|---|
| ☐ | `X-Idler-Housing` | `parts/X-Idler-Housing.stl` | 1 | `+Y` | 23.40 | Seats at `Y = 270`; segmented `−X` slot key only, both belt paths open |
| ☐ | `X-Idler-Slider` | `parts/X-Idler-Slider.stl` | 1 | `+Y` | 7.60 | Anti-twist clevis with captive M4 heel & M5 axle nut traps |

## Fasteners, Nuts & T-Nuts
| Check | Category | Specification | Qty | Joint / Usage | Sizing & Fit Note |
|---|---|---|---:|---|---|
| ☐ | Screw | M4×8 SHCS | 2 | `X-Idler-Housing` to `2020` boom `−X` slot | `2.2 mm` grip to boom face (`Y = 251.4 / 264.2`) |
| ☐ | Screw | M4×25 SHCS | 1 | Belt tension adjuster (`+Y` end wall → slider heel) | Drives `10 mm` tensioning stroke |
| ☐ | Screw | M5×20 SHCS | 1 | 20T GT2 idler axle through clevis cheeks | Passes from `−X` access slot into `+X` M5 nut trap |
| ☐ | Hex nut | DIN 934 M4 (`7 mm` AF) | 1 | `X-Idler-Slider` heel pocket | Captive tension nut |
| ☐ | Hex nut | DIN 934 M5 (`8 mm` AF, `4 mm` thick) | 1 | `X-Idler-Slider` `+X` axle trap | Captive axle nut |
| ☐ | T-nut | M4 T-nut (`2020` V-slot) | 2 | Boom `−X` slot tip | Pairs with `2× M4×8 SHCS` |

## Purchased (COTS) Components
| Check | Component | Qty | Specification / Note |
|---|---|---:|---|
| ☐ | 20T GT2 toothed idler pulley | 1 | `Ø5 mm` bore, `8.5 mm` hub width, `Ø18 mm` flanges |
