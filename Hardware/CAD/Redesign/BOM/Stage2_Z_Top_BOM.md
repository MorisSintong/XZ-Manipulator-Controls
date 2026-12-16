# Stage 2 BOM — Z Top Cap & Bearing

**Reference plate:** [`guide/stage2_z_top_exploded.png`](../guide/stage2_z_top_exploded.png)

> **Staging note:** `ZGantry` (with its `2×` top brass inserts pre-installed), the `HGH15` block, and the flipped brass `T8` nut are threaded onto the rail and leadscrew **before** closing the tower with `ZaxisTopMount` in Stage 2, then bolted in Stage 3.

## 3D-Printed Parts (PLA+, 0 Supports)
| Check | Part | STL / Print STEP | Qty | `BED_FACE` | Mass Each (g) | Notes |
|---|---|---|---:|:---:|---:|---|
| ☐ | `ZaxisTopMount` | `parts/ZaxisTopMount.stl` | 1 | `+Z` | 37.20 | Tapered `±Y` side-return ribs + captive M5 hex pockets |
| ☐ | `ZGantry` | `parts/ZGantry.stl` | 1 | `−X` | 27.74 | Staged on rail/leadscrew here; bolted in Stage 3 |

## Fasteners, Nuts & Inserts
| Check | Category | Specification | Qty | Joint / Usage | Sizing & Fit Note |
|---|---|---|---:|---|---|
| ☐ | Screw | M5×15 external hex bolt | 2 | KFL08 pillow bearing to `ZaxisTopMount` | `4 mm` ear + `3 mm` cap land + `4 mm` nut (`~4 mm` spare) |
| ☐ | Screw | M6×16 SHCS | 4 | `ZaxisTopMount` to `4040` column top taps | `6 mm` cap + `10 mm` tapped depth (`30×30 mm` pattern) |
| ☐ | Hex nut | DIN 934 M5 (`8 mm` AF, `4 mm` thick) | 2 | `ZaxisTopMount` underside captive pockets | Sits `~1 mm` proud of `3 mm` pocket (clear of column & gantry) |
| ☐ | Insert | M3×3.0×4.5 brass heat-set insert | 2 | `ZGantry` T8 bridge (installed from `+Z` top) | Pre-install before threading `ZGantry` onto leadscrew |

## Purchased (COTS) Components
| Check | Component | Qty | Specification / Note |
|---|---|---:|---|
| ☐ | `6709K12` HGH15 linear carriage block | 1 | Transfer onto Z rail before fitting top cap |
| ☐ | Brass T8 flanged leadscrew nut | 1 | Install **flipped (`10 mm` long barrel DOWN)** |
| ☐ | KFL08 pillow block bearing (`Ø8` bore) | 1 | Unmodified COTS (`Z-Rod-Bearing.stp`, `36 mm` ear spacing) |
