# X carriage · over-boom GT2 and integrated vacuum head

[World-frame STEP](optimal_xcarriage_asm.step) · [Print files](parts/) · [Measurements](verification_report.json) · [A3 drawing](renders/technical_drawing.svg) · [CalculiX study](fem_study.json) · [Views](renders/)

**Installed coordinates in mm:** +Y travel, +X outward from the block face X108, +Z up. The spindle is at (137.00, 96.73); the gear underside is at Z5.00. `model.py` rotates its fabrication frame −90° about Z, then translates by (108, 96.73, 5). Remove the previous carriage and duplicate reference stubs before integrating. The MGN12C in the reference assembly has a different screw pattern. Use an MGN12H with the specified 20 mm pattern.

The bearing barrel spans Z10–26 and the motor mounts at Z14. The MGN bolts remain at Z16.46 and Z36.47. This puts the lower pair **through the barrel's height** rather than above a suspended deck. The cup lip is at Z−15.80. Set the machine's pickup datum for this new height; the lip is 26.54 mm higher than in the previous reinforced design.

## Choosing a drive

Counts are **spindle Wheel : motor Pinion**. All three use module 1, the same motor and spindle locations, and the same five structural prints: Bridge, Keeper, Collet, Rack and Yoke. Swap **both gears together**. The stock list and load cases below apply to all three; the original drawings and assembly dimensions describe the reduction.

| Nominal CAD measurement | [Reduction](optimal_xcarriage_asm.step) | [1:1](variants/ratio_1_to_1/optimal_xcarriage_asm.step) | [Overdrive](variants/ratio_overdrive/optimal_xcarriage_asm.step) |
|---|---:|---:|---:|
| Wheel : Pinion (teeth) | 46 : 26 | 36 : 36 | 32 : 40 |
| Motor : spindle ratio | 1.769231 : 1 | 1 : 1 | 0.8 : 1 |
| Spindle speed / motor speed | 0.565217× | 1× | 1.25× |
| Firmware steps/degree vs motor | 1.769231× | 1× | 0.8× |
| Centre distance (mm) | 36.00 | 36.00 | 36.00 |
| [Shared parts](parts/) / reprint from reduction | 7 / none | 5 / [Wheel + Pinion](variants/ratio_1_to_1/parts/) | 5 / [Wheel + Pinion](variants/ratio_overdrive/parts/) |
| Pinion to M2.5 caps (mm) | 0.223 radial | 0.500 axial | 0.500 axial |
| Wheel to M2.5 caps at slot limit (mm, radial bound) | 0.225 | 5.443 | 7.443 |
| Cup lip below lowest print / all other hardware (mm) | 13.2 / 13.2 | 14.2 / 14.0 | 14.2 / 14.0 |
| Solid PLA, seven prints (g) | 59.436 | 57.220 | 57.314 |
| Evidence | [Report](verification_report.json) · [Views](renders/) | [Report](variants/ratio_1_to_1/verification_report.json) · [Views](variants/ratio_1_to_1/renders/) | [Report](variants/ratio_overdrive/verification_report.json) · [Views](variants/ratio_overdrive/renders/) |

For firmware, multiply motor steps per degree (including microstepping) by Wheel teeth / Pinion teeth to get steps per **spindle** degree. If the existing setting already includes the 46:26 reduction, multiply it by **0.565217** for 1:1 or **0.452174** for overdrive. Check rotation sign, home and travel calibration before operation.

### Fitting either alternate pair

Both alternate pairs use 20° involutes with a 0.80 mm addendum so the tooth tips pass the 0.8 mm two-bead check. Nominal transverse contact ratios are **1.389** (1:1) and **1.387** (overdrive). The radial material from Wheel root to bearing land is 5.05 and 3.05 mm respectively. Both gears pass Augura and `cad step dfm`; the shared Collet and Rack retain the findings discussed under Verification.

- The 3.0 mm tooth faces occupy world Z4.00–7.00. The M2.5 cap undersides are at Z7.50. The pinion sweeps under the heads, **not** past their sides. Its recessed underside preserves the original split hub and pinch-bolt height. The smaller Wheels have solid webs instead of the reduction's lightening holes. The cup, fitting and tube release sit 1 mm lower, with the same capture web and thread engagement. Reset pickup Z for a lip at **−16.80 mm**.
- **Tighten the four motor screws before installing the Pinion.** Stage the motor at nominal centres, then slide the Pinion up from below, align the faces and tighten its pinch bolt. Check backlash and free turning. To adjust the slots, remove the Pinion first; the mounted disc covers all four key paths. The slot ends are access checks, not running centre distances. Do not follow the reduction's in-place adjustment procedure for these pairs.
- The `asm_section.png` view includes a second parallel slice below the motor through two cap centres, at the same scale. The separation between the silver heads and orange disc is the axial gap. The `asm_iso.png` view looks up at the mesh and cup.

The full tip discs clear the Bridge by 3 mm. At the two slot stops and centre the smallest Pinion-to-MGN12H gaps are 9.261 mm (1:1) and 7.837 mm (overdrive). The minimum tip-disc gap to the four endpoint obstacles occurs at the ZGantry: 33.769 and 31.791 mm, respectively. These are geometric checks at the listed positions, not a continuous travel simulation.

Each linked directory includes all seven bed-oriented STEP/STL pairs. The common STEP files are byte-identical to `parts/`; `shared` in each report records their SHA-256 digests and the matching Bridge FEM volume. The existing 15 N / ±10 N / 3 N structural study therefore applies to that same Bridge under those loads; it is not a tooth-strength or motor-torque qualification. Check tooth paths in the slicer and test load and backlash on the actual parts.

To regenerate from this directory, run `variants/verify.py`, `variants/mesh_study.py`, then `variants/render.py` with the build123d interpreter and `-B`, passing `ratio_1_to_1` or `ratio_overdrive` as the sole argument to each script. The two packages share `variants/model.py` and the parent geometry, audit and render routines. Neither generation path writes the reduction files.

## Over-boom drive

The **Yoke** shares the two upper MGN screws with the Bridge. Its soffit starts at Z41.65, 1.68 above the Z39.97 block top. The **Rack** starts at Z36.85, 0.38979 above the imported 2020. The local belt ends face teeth down and engage seven 2 mm pitches each, with a 4 mm centre gap.

**Four M3 screws straddle X85.** At each end (Y87.73 and Y105.73), the bolt axes are at X77.50 and X92.50. A single ribbed rack ties each pair together under the full 6 mm belt width. Equal screw loads cancel about the belt axis: the net lever arm is 0 mm, not 7.5 mm. The plate has 2.60 mm of uninterrupted material below the tooth valleys and at least 1.65 mm outside the nominal insert OD. A 6.0 mm tongue fits a 6.4 mm channel. With both shoulders seated, the gap between the lands and tongue is 0.58 mm for a nominal 0.63 mm backing. This **0.05 mm squeeze is a fit target**, not a guaranteed pressure or a torque specification. Verify the actual belt, print dimensions and contact witness across both edges before powered travel.

The installed belt tooth tips reach Z39.52; the valley floor is Z39.45. The local compressed backing extends from Z40.27 to Z40.85. Its midpoint Z40.56 is **7.57 mm above** the specified Z32.99 pulley tangent; it is not a measured cord depth. The tangent itself is 3.47 mm below the boom top. The STEP shows local clamped ends, **not a validated full belt path**. A straight tangent at that height cannot pass through the boom. Check routing, transition clearance and tension over travel; lift or redirect the run before the extrusion if necessary.

### Endpoint keep-outs

The audit intersects each unmodified STEP with X60–100, Z36.85–52 and the full 32 mm rack length. At −75 mm that length is Y5.73–37.73; at +125 mm it is Y205.73–237.73. Each post is also checked with a conservative Ø8 cylinder from Z36.85 through the screw head at Z52.25. Distances below are minimum 3D surface gaps to those cylinders, **not** the much smaller rack-to-boom gap.

| STEP | Local obstacle | Nearest post guard (mm) |
|---|---|---:|
| ZGantry | X60–70.60, Y5.73–12.55, Z36.85–38.460157 | 3.163100 |
| X-StepperMount | None; Y clearance 24.63, X max 72.99, Z max 52.22 | 32.567464 |
| X-Idler-Housing | None; Y clearance 3.77, Z max 38.62 | 9.013017 |
| X-Idler-Slider | None; Y clearance 37.57, Z max 34.02 (2.83 below rack) | 41.568468 |

The gantry's global X79.90 extremity does not reach the clamp band. At the local X70.60 limit the outboard boss at X73.50 has 2.90 mm of projected X clearance. No kick-out, hook or one-sided clamp is needed.

## Print and source

Print one of each STL as exported: PLA/PETG, 0.4 mm nozzle, 0.2 mm layers, ≥4 perimeters, solid hubs and teeth, supports off. Bridge, Wheel, Keeper and Rack print bottom down; Pinion, Collet and Yoke print inverted. Horizontal bores have 44° roofs measured from vertical. The 1.6 mm structural-wall target excludes tooth tips and edge breaks. Inspect the GT2 profile in the slicer.

- MGN12H on MGN12 and 2020, 6 mm GT2. Lower pair **M3×8 socket heads** (3.6 mm grip, 4.4 mm thread). Upper pair **M3×10 ISO 7380-1 button heads** in recessed Yoke seats (6.4 mm grip, 3.6 mm thread). Four **M3×12** belt screws through the 7.6 mm Yoke deck.
- Two 6804-2RS (20 × 32 × 7); three M3×8 Keeper screws. Seven M3 short inserts total, Ø4.7 × 4.3 long in Ø4.1 pilots.
- NEMA 11 (28 square, 34 long, Ø5 × 15 shaft, Ø22 × 2 pilot, 23 square pitch), four M2.5×8. M2.5×12 + nut for Pinion, M3×12 + nut for Collet. Socket heads except for the two upper MGN screws.
- MPCF 06-01, Festo VASB-15-1/8-PUR-B 1395671, Ø6 PU tube, loose loop tie. Stock parts in the STEP are dimensional stand-ins.

## Assembly

1. Set all seven inserts flush. **Attach Bridge and Yoke with the barrel empty.** Lower each M3×8 screw horizontally into the open bearing seat, thread pointing toward the rail. Slide it into the rear port. Pass a straight 2.5 mm hex key through the corresponding small front port. Fit the two upper button heads through the Yoke, then tighten all four screws. Position Rack over the extrusion and engage both belt ends before tightening the four screws from above in alternating diagonals. Verify all four stops seat without twisting the belt; do not compensate for a loose belt by crushing PLA. Reverse this sequence for service: remove the rotating stack and bearings before attempting to undo the block screws.
2. Seat bearings from above and fit Keeper. Insert Wheel from below; slide Collet against the inner race and pinch with bolt facing forward. Ø32.16 seat and Ø19.98 journal are clearance fits. Measure and compensate the print or shim to actual races. Adjust packing and collet position to remove end float without binding. Check runout and drag with an indicator; CAD cannot certify physical zero play.
3. Lower AF14 MPCF into AF14.18 socket. Cup screws through the Ø10.2 opening, capturing the 1.6 mm web. **Confirm sealing and retention:** a 4.7 mm projection leaves 3.1 mm nominal engagement and a metal face seal cannot seat across the web. Use only an approved vacuum-tight arrangement, leak-test and verify pull-out before lifting.
4. Start motor outboard and pinch the shaft with the teeth level. The module-1 46:26 gears give 1.769:1 reduction at 36 mm nominal centres. Move inward only until lash is small and a full turn remains free; ±0.5 mm slots are adjustment travel, not a guaranteed operating range. Tie the service loop at the yoke eyes. Use a Ø11.8 OD / Ø6.3 ID split sleeve to release the tube. No continuous rotation without a swivel.

## Inline load paths

Two splayed webs and a central rib carry the bearing wall into the MGN contact pad. The motor flange has a continuous U-section edge: the rear chord tapers into the pad, the front returns to the barrel, and both turn around the outboard screws. The inverted Yoke arches from the upper bolt lands into an inclined underside over the block. Its front edge follows the rotating clamp envelope rather than a straight wall. The recesses require button heads, not tall socket caps.

[Bridge plot](renders/fem_bridge.png) · [Yoke plot](renders/fem_yoke.png) · [Rack plot](renders/fem_clamp.png) · [Load cases, reactions and mesh refinement](fem_study.json)

| PLA, worst of ±Y | Nodes / C3D10 | Peak stress (MPa) | Safety factor | Max motion (mm) | Seat tilt (mrad) |
|---|---:|---:|---:|---:|---:|
| Bridge, original | 31,193 / 16,600 | 9.425 | 3.71 | 0.77928 | 14.169 |
| Bridge, reinforced | 51,146 / 26,972 | 5.760 | 6.08 | 0.10952 | 1.692 |
| **Bridge, inline** | 35,469 / 18,634 | 4.0645 | 8.611 | **0.04546** | 0.831 |
| Yoke, original | 21,796 / 12,118 | 14.859 | 2.36 | 0.11131 | — |
| Yoke, reinforced | 31,263 / 18,347 | 10.765 | 3.25 | 0.06118 | — |
| Yoke, prior one-sided | 38,329 / 22,833 | 8.2776 | 4.228 | 0.06016 | — |
| **Yoke, four posts** | 43,931 / 25,402 | 7.8431 | 4.463 | **0.07030** | — |
| **Rack, four posts** | 26,425 / 14,580 | 7.6562 | 4.571 | **0.01837** | — |

Both meshes meet the 80 µm and SF 4 limits for all three parts. The open centre and relieved leg reduce Yoke volume from 11,083.5 to 10,635.8 mm³ despite the wider span. The 7.4 mm heel stiffens the arch while the outboard posts extend the deflection arm. Coarse-to-fine displacement changes (Bridge, Yoke, Rack) were +1.97%, +0.66%, +2.85%; stress changes −18.65%, +4.04%, −3.53%. The larger of extrapolated nodal and raw integration-point stress controls. Peaks at fixed faces are mesh sensitive, not strength allowables.

CalculiX 2.23 uses solid isotropic PLA (3,000 MPa modulus, ν = 0.35, 35 MPa yield). The Bridge is fixed where its rear face contacts the 45.4 × 27 mm block. Loads are 15 N down on the shoulder, ±10 N along travel on the bearing wall and 3 N down on the motor flange. The Yoke is fixed on its actual rounded Bridge contact; 40 N acts on each active 6 × 14 mm end separately, not across the centre gap.

Rack pilots are fixed over the insert depth. A screening reaction of 40 N total acts on the backing lands; 40 N shear on seven active flanks adds 12.195 N separation per loaded end. Cases are +Y, −Y and both opposed together. The applied transverse prying moment is numerically zero; opposed loads give 32.187 and 32.203 N support reactions. Against a rigid tongue, 16 land sections retain at least **35.991 µm** of the nominal 50 µm squeeze. Maximum edge mismatch was 0.0491 µm; edge-to-centre bow reached 5.573 µm. These results support no edge lift under the stated tractions, **not perfectly uniform pressure**. Belt stiffness, fastener preload, creep and coupled contact need physical verification.

For PETG with the same Poisson ratio, multiply displacement and tilt by 3,000 divided by the printed modulus in MPa. Scale the safety factor by the printed yield strength divided by 35 MPa. These are estimates, not material qualification: verify printed stiffness, interlayer strength, bolt/clamp slip and creep under sustained belt load before operation.

## Verification

Run `verify.py`, `mesh_study.py`, `fem_study.py`, `render.py` and `drawing.py` in that order with `C:/Users/limbongmoris/Tools/build123d/Scripts/python.exe -B`. Keep `fem_study.json`: `baseline_*` and `reinforced` are archived results. The `stiffened` records are regenerated from the inline geometry using isolated Gmsh, FreeCADCmd and CalculiX 2.23. The A3 sheet is 1:1 when printed without scaling.

The report includes the real boom, rail and C-block envelope at nominal (excludes buried MGN screw threads against the incorrect C pattern only), ZGantry and X-StepperMount at −75 mm, and both idler parts at +125 mm. The H-block pairwise checks include all screws. A separate solid 10 × 45.4 × 27 mm block tests the two printed parts and all four endpoint obstacles without rail relief or screw holes. This is discrete endpoint verification, not a continuous dynamic simulation.

| Metric | Legacy | Reinforced | Inline |
|---|---:|---:|---:|
| Installed prints | 10 | 7 | 7 |
| Solid PLA mass | 81.113 g | 78.863 g | **59.436 g** |
| Printed CG from face | 22.139 mm | 10.992 mm | 13.844 mm |
| Travel × outward × vertical (mm) | 62.48 × 97.20 × 91.41 | 83.10 × 79.27 × 76.59 | 78.36 × 89.20 × 51.85 |
| Spindle from face | 43.4 mm | 25.8 mm | 29.0 mm |
| Motor from face | 23.72 mm | 20.4 mm | 22.8 mm |
| Cup lip below lowest print | — | 13.2 mm | 13.2 mm |
| Clamp sweep to Bridge | — | 0.363 mm | 4.953 mm |

The inline design saves 19.427 g over the reinforced one, at the cost of 3.2 mm more spindle offset to clear the Yoke and screw heads. The radius bound of 20.447 mm includes the clamp lug and fasteners. Clearance is 1.350 mm to the Yoke, 1.200 mm to Keeper screws and at least **1.053 mm** to the motor including the full slot allowance. Both motor slot endpoints were tested against Bridge and Keeper. All 18 staged tool paths and both lower bolt loading envelopes are clear.

All seven printed solids round-trip through STEP with watertight STL meshes and no measured surface exceeding 45° unsupported. The assembly has 53 solids, 1,378 pairs, seven intentional knurl fits and zero other overlap. All seven nominal/endpoint reference checks returned 0 mm³. Minimum rack-to-imported-boom gap: 0.38979 mm.

Mass and CG use the printed solids only, at 1.24 g/cm³, counting both legacy tabs but no coupon. Augura flags the split Collet because its centre projects into the bore; its bed contacts surround that projection (largest angular gap 3.973°, versus 180° for tipping). These checks do not certify every feature for every slicer. The independent two-bead check flags the 0.67 mm Wheel tooth tips and narrow Rack features. Check variable-width paths at the teeth, and inspect the local thin edges at the Bridge driver ports before printing. The detailed DFM findings are retained in the measurements report.
