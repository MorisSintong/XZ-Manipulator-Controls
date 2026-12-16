# Stage 4 BOM — X Carriage & Hard-Stop GT2 Belt Lock

**Reference plate:** [`guide/stage4_x_carriage_belt_exploded.png`](../guide/stage4_x_carriage_belt_exploded.png)

## 3D-Printed Parts (PLA+, 0 Supports)
| Check | Part | STL / Print STEP | Qty | `BED_FACE` | Mass Each (g) | Notes |
|---|---|---|---:|:---:|---:|---|
| ☐ | `X-Carriage` | `parts/X-Carriage.stl` | 1 | `−Y` | 37.06 | MGN12H `20×20` pattern + integral GT2 rack with raised stop lands (`−Y` down prints teeth in XY) |
| ☐ | `tabs` | `parts/tabs.stl` | 2 | `+Z` | 1.93 | `5.0 mm` grip hard-stop keeper caps for `M3×8 or M3×10 SHCS` |

## Fasteners & Inserts
| Check | Category | Specification | Qty | Joint / Usage | Sizing & Fit Note |
|---|---|---|---:|---|---|
| ☐ | Screw | M3×6 SHCS | 4 | `X-Carriage` to MGN12H linear block | `2 mm` web + `4 mm` block (`20×20 mm` pattern) |
| ☐ | Screw | M3×8 or M3×10 SHCS | 4 | `2×` `tabs` keepers to `X-Carriage` belt shelf | `5.0 mm` grip + `3.0 mm` engagement; `3.0 / 1.0 mm` tip clearance |
| ☐ | Insert | M3×3.0×4.5 brass heat-set insert | 4 | `X-Carriage` belt shelf (`X = 77.5/92.5`, `Y = 81.73/111.73`) | Set flush (`Ø4.00 × 6.0 mm` pilots); keep stop lands flat |

## Purchased (COTS) Components
| Check | Component | Qty | Specification / Note |
|---|---|---:|---|
| ☐ | MGN12 linear rail | 1 | `300 mm` long, mounted on `+X` face of `2020` boom |
| ☐ | MGN12H long linear carriage block | 1 | **`20×20 mm` M3 mounting pattern** (not MGN12C `15 mm`) |
| ☐ | GT2 timing belt (`2 mm` pitch × `6 mm` wide) | 1 | Open-ended run; clamp teeth-down into rack, tension via Stage 5 |
