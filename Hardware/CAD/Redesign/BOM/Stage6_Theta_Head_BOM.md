# Stage 6 BOM — Theta Rotary-Vacuum Head (`2× 6804` Top-Gear Hex-Sleeve)

**Reference plate:** [`guide/stage6_theta_head_exploded.png`](../guide/stage6_theta_head_exploded.png)

> **Print order:** Print **`Theta-FitCoupon.stl` first** (`4.00 g`, bench-only) to verify the `6804` (`Ø32.16` / `Ø20.00`), `MPCF 06-01` (`AF14.16`), and `HANPOSE 28HD1411` (`Ø5.10`) fits before printing the 7 head parts.

## 3D-Printed Parts (PLA+, 0 Supports)
| Check | Part | STL / Print STEP | Qty | `BED_FACE` | Mass Each (g) | Notes |
|---|---|---|---:|:---:|---:|---|
| ☐ | `Theta-FitCoupon` *(bench only)* | `parts/Theta-FitCoupon.stl` | 1 | `−Z` | 4.00 | Not installed; print first to dial in fits |
| ☐ | `Theta-Cartridge` | `parts/Theta-Cartridge.stl` | 1 | `+Z` | 8.55 | Under-deck stationary frame (`6×` brass inserts) |
| ☐ | `Theta-FillerPlate` | `parts/Theta-FillerPlate.stl` | 1 | `+Z` | 1.17 | Top flanged deck pilot washer |
| ☐ | `Theta-Barrel` | `parts/Theta-Barrel.stl` | 1 | `+Z` | 10.74 | Dual `6804` outer-race bearing housing |
| ☐ | `Theta-Retainer` | `parts/Theta-Retainer.stl` | 1 | `−Z` | 2.36 | Lower bearing race clamp ring |
| ☐ | `Theta-SpindleGear` | `parts/Theta-SpindleGear.stl` | 1 | `+Z` | 9.21 | Integral 30T Mod-1 gear + `Ø20` split `AF14` hex sleeve |
| ☐ | `Theta-HexClamp` | `parts/Theta-HexClamp.stl` | 1 | `−Z` | 3.28 | Split clamp ring locking `MPCF 06-01` hex flats |
| ☐ | `Theta-Pinion` | `parts/Theta-Pinion.stl` | 1 | `−Z` | 4.88 | 30T Mod-1 split-clamp motor pinion (`Ø5` shaft) |

## Fasteners, Nuts & Inserts
| Check | Category | Specification | Qty | Joint / Usage | Sizing & Fit Note |
|---|---|---|---:|---|---|
| ☐ | Screw | M2.5×6 SHCS | 4 | HANPOSE `28HD1411` NEMA 11 to `X-Carriage` deck | `2 mm` deck grip leaves `4 mm` into motor (`23×23 mm`) |
| ☐ | Screw | M3×10 SHCS | 3 | `Theta-FillerPlate` + deck into `Theta-Cartridge` | `5 mm` deck + `1.6 mm` flange + `3 mm` insert (`+0.4 mm`) |
| ☐ | Screw | M3×12 SHCS | 2 | `Theta-Pinion` (`×1`) + `Theta-HexClamp` (`×1`) | `9 mm` across split hub ears + `2.4 mm` M3 nut |
| ☐ | Screw | M3×25 SHCS | 3 | `Theta-Retainer` + `Theta-Barrel` into cartridge posts | `17.2 mm` barrel + `3 mm` retainer + `4.8 mm` post (`6 mm` pilot) |
| ☐ | Hex nut | DIN 934 M3 (`5.5 mm` AF) | 2 | `Theta-Pinion` (`×1`) + `Theta-HexClamp` (`×1`) | Anti-rotation fenced nut seats |
| ☐ | Insert | M3×3.0×4.5 brass heat-set insert | 6 | `Theta-Cartridge` (`3×` top deck + `3×` lower posts) | `Ø4.10 mm` pilots (`4.2 mm` top / `6.0 mm` post depth) |

## Purchased (COTS) Components
| Check | Component | Qty | Specification / Note |
|---|---|---:|---|
| ☐ | HANPOSE `28HD1411` NEMA 11 stepper motor | 1 | `28×28×28`, `Ø5×15 mm` shaft, `Ø22` pilot, `23×23` M2.5 taps |
| ☐ | `6804-2RS` or `6804-ZZ` ball bearing | 2 | `20 mm` ID × `32 mm` OD × `7 mm` wide (matched pair) |
| ☐ | `MPCF 06-01` push-in pneumatic fitting | 1 | `Ø6` tube, `G1/8` female, `AF14` hex, `28 mm` overall |
| ☐ | FESTO `VASB-15-1/8-PUR-B` (`1395671`) cup | 1 | `G1/8` male vacuum suction cup (`Ø15` bellows) |
| ☐ | `Ø6 mm` OD PU pneumatic tubing | 1 | Flexible service loop (`±180°` bounded rotation + unwind) |
