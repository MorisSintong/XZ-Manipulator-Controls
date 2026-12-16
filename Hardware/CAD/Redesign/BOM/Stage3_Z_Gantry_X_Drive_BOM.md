# Stage 3 BOM — Z Gantry & X Drive Root

**Reference plate:** [`guide/stage3_z_gantry_x_drive_exploded.png`](../guide/stage3_z_gantry_x_drive_exploded.png)

> **Prerequisite:** Uses `ZGantry` (with `2×` top inserts), `6709K12` HGH15 block, and flipped brass T8 nut already staged on the tower in Stage 2.

## 3D-Printed Parts (PLA+, 0 Supports)
| Check | Part | STL / Print STEP | Qty | `BED_FACE` | Mass Each (g) | Notes |
|---|---|---|---:|:---:|---:|---|
| ☐ | `X-StepperMount` | `parts/X-StepperMount.stl` | 1 | `+Z` | 17.86 | Double-cheek fork + captive M3 hex pockets |
| ☐ | `Encoder-Housing-x` | `parts/Encoder-Housing-x.stl` | 1 | `−X` | 17.12 | Widened `6.5×18.0 mm` wire exit & `25.6 mm` JST port |

## Fasteners, Nuts, T-Nuts & Inserts
| Check | Category | Specification | Qty | Joint / Usage | Sizing & Fit Note |
|---|---|---|---:|---|---|
| ☐ | Screw | M3×6 wafer head | 2 | AS5600 PCB to `Encoder-Housing-x` | `Ø6` head; `0.80 mm` head leaves `+0.10 mm` nominal clearance |
| ☐ | Screw | M3×8 SHCS | 4 | X NEMA 17 (`6627T91`) to `X-StepperMount` | `4 mm` flange leaves `4 mm` into motor |
| ☐ | Screw | M3×8 or M3×10 SHCS | 2 | Flipped brass T8 nut to `ZGantry` (upward) | `3.5` flange + `1.7` shoulder; set inserts `1.3 mm` below bridge top. `2.8 / 3.0 mm` engagement; longer screw exits into open air. |
| ☐ | Screw | M3×12 SHCS | 1 | `Encoder-Housing-x` split-collar pinch ear | `11.6 mm` across ears into heat-set insert |
| ☐ | Screw | M3×16 SHCS | 2 | `X-StepperMount` fork to `ZGantry` saddle | `12.3 mm` through fork + `2.4 mm` M3 nut |
| ☐ | Screw | M4×8 SHCS | 4 | `ZGantry` to `6709K12` HGH15 block | `3 mm` web + `5 mm` block (`26×26 mm` pattern) |
| ☐ | Screw | M5×8 SHCS | 2 | `2020` elbow upright legs to `2020` boom | `3 mm` seat + `5 mm` into V-slot T-nut |
| ☐ | Screw | M5×14 SHCS | 2 | `2020` elbow feet to `ZGantry` saddle | `9 mm` saddle-to-seat + `4 mm` M5 nut |
| ☐ | Hex nut | DIN 934 M3 (`5.5 mm` AF) | 2 | `X-StepperMount` `+X` fork traps | Install fork **before** bolting elbows |
| ☐ | Hex nut | DIN 934 M5 (`8 mm` AF, `4 mm` thick) | 2 | Under `ZGantry` saddle for elbow feet | Pairs with `M5×14 SHCS` |
| ☐ | T-nut | M5 T-nut (`2020` V-slot) | 2 | Boom `−X` slot root | Pairs with `M5×8 SHCS` |
| ☐ | Insert | M3×3.0×4.5 brass heat-set insert | 3 | `Encoder-Housing-x`: PCB `×2` + pinch ear `×1` | Set flush before fitting hardware (`Ø4.00` pilots) |

## Purchased (COTS) Components
| Check | Component | Qty | Specification / Note |
|---|---|---:|---|
| ☐ | `6627T91` NEMA 17 stepper motor (X) | 1 | `31×31 mm` M3 mounting pattern |
| ☐ | AS5600 magnetic encoder PCB | 1 | Verify physical X magnet gap (`> 0 mm`) before running |
| ☐ | `Ø6 × 2.5 mm` diametric magnet | 1 | Centered on X motor rear shaft |
| ☐ | `2020` aluminium 90° elbow bracket | 2 | Indexed feet seated in `ZGantry` grooves (`Y = ±21.5`) |
| ☐ | `20 × 20 mm` V-slot aluminium boom | 1 | `300 mm` long (`Y = −30..+270`) |
| ☐ | GT2 20T drive pulley | 1 | Align belt centerline to `X = 85.0 mm` |
