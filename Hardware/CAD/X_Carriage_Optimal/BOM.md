# Bill of Materials — Optimal Inline X-Carriage (`X_Carriage_Optimal`)

Exact hardware list verified against [`model.py`](model.py) and [`README.md`](README.md). Quantities are for **one complete carriage assembly** (choose one gear pair: `46:26` reduction, `36:36` `1:1`, or `32:40` overdrive).

## 1. 3D-Printed Parts (7 parts per build)

**M3 pinch clamp retrofit:** reprint only the `Pinion.stl` matching the installed Wheel. Fit one M3 × 12 mm socket head screw and one standard M3 hex nut, as on the Collet.

**Loose insert retrofit, any ratio:** reprint only [Bridge.stl](parts/Bridge.stl) and [Rack.stl](parts/Rack.stl). Fit three inserts in the Bridge and four in the Rack. Reuse the Yoke, Keeper, Collet, both gears and all screws.

**Separate boom-clearance retrofit:** if the Rack rubs the 2020 but the inserts are secure, print only [Yoke.stl](parts/Yoke.stl) (19.44 mm print height). This raises the Rack 1.65 mm for a nominal 2.04 mm gap.

Print in **PLA or PETG** (PETG/ASA recommended if the NEMA 11 runs warm), `0.4 mm` nozzle, `0.2 mm` layers, `≥ 4` perimeters, solid hubs/teeth, **0 supports**, **Arachne / variable-width perimeters** enabled for gear & GT2 teeth.

| # | Part | Qty | Print Orientation | Shared Across All Ratios? | File Path |
| :-: | :--- | :-: | :--- | :---: | :--- |
| 1 | **Bridge** | 1 | Bottom down (`-Z`) | Yes (byte-identical) | `parts/Bridge.stl` |
| 2 | **Yoke** | 1 | Inverted (`+Z`) | Yes | `parts/Yoke.stl` |
| 3 | **Rack** | 1 | Bottom down (`-Z`) | Yes | `parts/Rack.stl` |
| 4 | **Keeper** | 1 | Bottom down (`-Z`) | Yes | `parts/Keeper.stl` |
| 5 | **Collet** | 1 | Inverted (`+Z`) | Yes | `parts/Collet.stl` |
| 6 | **Wheel** *(spindle gear)* | 1 | Bottom down (`-Z`) | Pick 1 ratio | `parts/Wheel.stl` (`46T`) · `variants/ratio_1_to_1/parts/Wheel.stl` (`36T`) · `variants/ratio_overdrive/parts/Wheel.stl` (`32T`) |
| 7 | **Pinion** *(motor gear)* | 1 | Inverted (`+Z`) | Pick matching ratio | `parts/Pinion.stl` (`26T`) · `variants/ratio_1_to_1/parts/Pinion.stl` (`36T`) · `variants/ratio_overdrive/parts/Pinion.stl` (`40T`) |

- **Total printed solid PLA mass:** `60.07 g` (`46:26` reduction) · `57.85 g` (`36:36` `1:1`) · `57.95 g` (`32:40` overdrive).
- **Swapping ratios later:** Reprint **only `Wheel.stl` and `Pinion.stl`** (2 parts).

## 2. Fasteners (17 screws, 7 heat-set inserts, 2 hex nuts)

| # | Item | Spec / Standard | Qty | Used For | Notes |
| :-: | :--- | :--- | :-: | :--- | :--- |
| 1 | **M3 × 8 mm SHCS** | ISO 4762 Socket Head Cap | **5** | 2× Lower MGN12H (`Bridge`), 3× `Keeper` → `Bridge` | Install the 2 lower MGN screws through the empty `Bridge` barrel before seating bearings |
| 2 | **M3 × 10 mm BHCS** | **ISO 7380-1 Button Head** | **2** | 2× Upper MGN12H (`Yoke` + `Bridge`) | **Must be button head** (tall socket caps do not clear the recessed `Yoke` seats) |
| 3 | **M3 × 12 mm SHCS** | ISO 4762 Socket Head Cap | **6** | 4× GT2 belt lock (`Yoke` → `Rack`), 1× `Collet`, 1× `Pinion` | 7.6 mm deck, 4.4 mm reach; tighten the 4 belt screws in alternating diagonals |
| 4 | **M2.5 × 8 mm SHCS** | ISO 4762 Socket Head Cap | **4** | 4× NEMA 11 motor → `Bridge` flange | For `1:1` / overdrive, tighten before sliding `Pinion` onto the shaft |
| 5 | **Brass heat-set insert** | `M3 × 3.0 mm L × 4.5 mm OD` | **7** | 3× `Bridge` (`Keeper`), 4× `Rack` (belt lock) | Set flush in `Ø3.80 mm` pilot bores; 0.15 mm lead-in to Ø4.07 mm |
| 6 | **M3 Hex Nut** | DIN 934 / ISO 4032 | **2** | 1× `Collet`, 1× `Pinion` pinch clamp | Seat one flat against each anti-rotation fence |

## 3. Bearings, Motion, Actuation & Pneumatics (COTS)

| # | Component | Specification / Part Number | Qty | Notes |
| :-: | :--- | :--- | :-: | :--- |
| 1 | **Ball Bearing** | `6804-2RS` (`20 mm ID × 32 mm OD × 7 mm W`) | **2** | Stacked pair inside `Bridge` bore |
| 2 | **Linear Carriage Block** | `MGN12H` (`20 × 20 mm` M3 pitch, `45.4 × 27 × 10 mm`) | **1** | Rides on existing MGN12 rail & 2020 boom *(not MGN12C)* |
| 3 | **Stepper Motor** | `NEMA 11` (`28 × 28 × 34 mm`, `Ø5 × 15 mm` shaft, `Ø22 × 2 mm` pilot, `23 × 23 mm` M2.5) | **1** | Connected to SKR `MOTOR2_1` |
| 4 | **Pneumatic Fitting** | `MPCF 06-01` (Female G1/8, `Ø6 mm` push-to-connect, AF14 hex, 28 mm H) | **1** | Drops into `Wheel` AF14.18 internal hex |
| 5 | **Vacuum Suction Cup** | `FESTO VASB-15-1/8-PUR-B` (`1395671`, G1/8 male, Ø15 mm bellows) | **1** | Screws into `MPCF 06-01` from below; verify vacuum-tight seal |
| 6 | **Vacuum Tubing** | `Ø6 mm OD` Polyurethane (PU) pneumatic tube | 1× loop | Leave loose vertical service loop for ±180° rotation |
| 7 | **Timing Belt** | `GT2` 6 mm wide, 2 mm pitch (open-ended) | Existing | Clamped teeth-down between `Yoke` and `Rack` (7 pitches/end) |
| 8 | **Cable / Zip Ties** | Nylon, `≤ 2.5 mm` wide | **1–2** | Anchors PU hose return leg to the two `Ø3.4 mm` `Yoke` eyes |
| 9 | **G1/8 Vacuum Thread Sealant / Sealing Washer** | PTFE tape, liquid anaerobic thread sealant, or approved G1/8 vacuum seal | **1** | Seals the `MPCF 06-01` ↔ `FESTO VASB-15` joint across the 1.6 mm `Wheel` web; leak-test & pull-out check before lifting |
