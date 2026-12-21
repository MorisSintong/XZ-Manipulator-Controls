# Stage 1 BOM — Z Tower Base

**Reference plate:** [`guide/stage1_z_base_exploded.png`](../guide/stage1_z_base_exploded.png)

## 3D-Printed Parts (PLA+, 0 Supports)
| Check | Part | STL / Print STEP | Qty | `BED_FACE` | Mass Each (g) | Notes |
|---|---|---|---:|:---:|---:|---|
| ☐ | `Z-StepperMount` | `parts/Z-StepperMount.stl` | 1 | `+Z` | 54.58 | Floating 450 mm 4040 column wrap |
| ☐ | `Encoder-Housing-z` | `parts/Encoder-Housing-z.stl` | 1 | `−Z` | 17.18 | Widened `6.5×18.0 mm` wire exit & `25.6 mm` JST port |

## Fasteners, T-Nuts & Inserts
| Check | Category | Specification | Qty | Joint / Usage | Sizing & Fit Note |
|---|---|---|---:|---|---|
| ☐ | Screw | M3×6 wafer head | 2 | AS5600 PCB to `Encoder-Housing-z` | `Ø6` head; verify installed projection `≤ 0.60 mm` against Z endbell |
| ☐ | Screw | M3×8 SHCS | 4 | Z NEMA 17 (`6627T92`) to `Z-StepperMount` | `3 mm` flange leaves `5 mm` into motor |
| ☐ | Screw | M3×12 SHCS | 1 | `Encoder-Housing-z` split-collar pinch ear | `11.6 mm` across ears into heat-set insert |
| ☐ | Screw | M4×12 SHCS | 2 | `Z-StepperMount` to `4040` column `±Y` slots | `4 mm` grip + `5.6 mm` to slot shoulder |
| ☐ | T-nut | M4 T-nut (4040, slot 8) | 2 | Opposing `±Y` column slots | Runs inside extrusion slot |
| ☐ | Insert | M3×3.0×4.5 brass heat-set insert | 3 | `Encoder-Housing-z`: PCB `×2` + pinch ear `×1` | Set flush before fitting hardware (`Ø4.00` pilots) |

## Purchased (COTS) Components
| Check | Component | Qty | Specification / Note |
|---|---|---:|---|
| ☐ | 4040 aluminium extrusion column | 1 | `450 mm` long, `4×` M6 end taps on `30×30 mm` pattern |
| ☐ | `6709K302` Z linear rail | 1 | `15 mm` wide (HGR15/6709K302, audited span `Z −147..+153`) |
| ☐ | `6627T92` NEMA 17 stepper motor (Z) | 1 | `31×31 mm` M3 mounting pattern |
| ☐ | AS5600 magnetic encoder PCB | 1 | Mounted on `16×16 mm` diagonal `Ø3.35` pins + inserts |
| ☐ | `Ø6 × 2.5 mm` diametric magnet | 1 | Centered on Z motor rear shaft |
| ☐ | `2764K135` flexible shaft coupling | 1 | Motor shaft to `Ø8` leadscrew |
| ☐ | `97783A180` `Ø8 × 300 mm` T8 leadscrew | 1 | Verify thread pitch/lead against brass T8 nut |
