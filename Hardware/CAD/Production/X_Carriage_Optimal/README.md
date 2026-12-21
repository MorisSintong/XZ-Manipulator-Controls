# X carriage · over-boom GT2 and integrated vacuum head

**Production: 36T Wheel : 36T Pinion (1:1).** [World-frame STEP](variants/ratio_1_to_1/optimal_xcarriage_asm.step) · [Seven print pairs](variants/ratio_1_to_1/parts/) · [Measurements](variants/ratio_1_to_1/verification_report.json) · [Views](variants/ratio_1_to_1/renders/) · [Shared CalculiX study](fem_study.json)

**Installed coordinates in mm:** +Y travel, +X outward from the block face X108, +Z up. The spindle is at (137.00, 96.73); the 36T tooth faces span Z4.00–7.00. `model.py` rotates its fabrication frame −90° about Z, then translates by (108, 96.73, 5). Remove the previous carriage and duplicate reference stubs before integrating. The MGN12C in the reference assembly has a different screw pattern. Use an MGN12H with the specified 20 mm pattern.

The bearing barrel spans Z10–26 and the motor mounts at Z14. The MGN bolts remain at Z16.46 and Z36.47. This puts the lower pair **through the barrel's height** rather than above a suspended deck. Set the pickup datum for the 1:1 cup lip at Z−16.80, 1 mm below the archived reduction.

## M3 Pinion pinch clamp

**Reprint only the motor Pinion for this retrofit:** [36T 1:1](variants/ratio_1_to_1/parts/Pinion.stl). Keep the matching 36T Wheel and the other five prints. Fit an **M3×12 socket head screw and standard M3 hex nut** as on the Collet. Seat one nut flat against the fence. The 9.0 mm grip leaves 3.0 mm of screw for the 2.4 mm nut and 0.6 mm of projection before tightening. Check that the split remains open and the shaft grips without cracking the hub.

The Ø3.30 mm tunnel is 6.25 mm off the Ø5.16 mm bore axis, leaving a 2.02 mm ligament. The hub still extends 7.60 mm below the web. A taper at the web keeps the lug clear of the Wheel. The full rotating envelope includes the screw and nut; its radius reaches 12.399 mm. At the inward motor slot stop it clears the Bridge by at least 5.00 mm and the cup and its hex fitting by at least 15.60 mm for every ratio. The Wheel clearances below are for the **lug and hardware**, not the meshing teeth.

## Loose heat-set inserts

**Reprint only [Bridge.stl](parts/Bridge.stl) and [Rack.stl](parts/Rack.stl)** for this fix, on any drive ratio. Reuse the Yoke, Keeper, Collet, Wheel, Pinion and all screws. The separate Yoke retrofit below is only for boom clearance.

Set seven **M3 × 3.0 mm L × 4.5 mm OD brass heat-set inserts** flush from the top: three in the Bridge for the Keeper and four in the Rack for the belt clamp. The **Ø3.80 mm** pilots give 0.70 mm nominal diametral interference. The 0.15 mm lead-in opens to Ø4.07 mm, still smaller than the knurls. Check that the first cooled insert is secure, sits square and accepts the screw freely before fitting the others. Do not drill the pilots out to the old Ø4.1 mm size.

The M3×8 Keeper screws pass through 2.4 mm of Keeper and reach 5.6 mm into the 6.4 mm blind holes, leaving **0.8 mm** tip clearance. The M3×12 belt screws reach 4.4 mm into the Rack, stopping 0.4 mm above its underside. Both sets span the full **3.0 mm** insert length. Check for displaced plastic below each insert before tightening.

## Production drive vs archived options

Counts are **spindle Wheel : motor Pinion**. All three use module 1, the same motor and spindle locations, and the same five structural prints: Bridge, Keeper, Collet, Rack and Yoke. Swap **both gears together**. The stock list and load cases below apply to all three; the [archived A3 drawing](../../Archive/X_Carriage_Optimal_Unused/renders/technical_drawing.svg) describes the reduction only.

| Nominal CAD measurement | [Archived reduction](../../Archive/X_Carriage_Optimal_Unused/optimal_xcarriage_asm.step) | [1:1](variants/ratio_1_to_1/optimal_xcarriage_asm.step) | [Overdrive](../../Archive/X_Carriage_Optimal_Unused/ratio_overdrive/optimal_xcarriage_asm.step) |
|---|---:|---:|---:|
| Wheel : Pinion (teeth) | 46 : 26 | 36 : 36 | 32 : 40 |
| Motor : spindle ratio | 1.769231 : 1 | 1 : 1 | 0.8 : 1 |
| Spindle speed / motor speed | 0.565217× | 1× | 1.25× |
| Firmware steps/degree vs motor | 1.769231× | 1× | 0.8× |
| Centre distance (mm) | 36.00 | 36.00 | 36.00 |
| [Shared parts](parts/) / reprint from reduction | 7 / none | 5 / [Wheel + Pinion](variants/ratio_1_to_1/parts/) | 5 / [Wheel + Pinion](../../Archive/X_Carriage_Optimal_Unused/ratio_overdrive/parts/) |
| Pinion to M2.5 caps (mm) | 0.223 radial | 0.500 axial | 0.500 axial |
| Wheel to M2.5 caps at slot limit (mm, radial bound) | 0.225 | 5.443 | 7.443 |
| Pinion clamp to Wheel, nominal / inward stop (mm) | 0.818 / 0.452 | 4.847 / 4.360 | 6.834 / 6.344 |
| Cup lip below lowest print / all other hardware (mm) | 13.2 / 13.2 | 14.2 / 14.0 | 14.2 / 14.0 |
| Solid PLA, seven prints (g) | 60.069 | 57.853 | 57.947 |
| Evidence | [Report](../../Archive/X_Carriage_Optimal_Unused/verification_report.json) · [Views](../../Archive/X_Carriage_Optimal_Unused/renders/) | [Report](variants/ratio_1_to_1/verification_report.json) · [Views](variants/ratio_1_to_1/renders/) | [Report](../../Archive/X_Carriage_Optimal_Unused/ratio_overdrive/verification_report.json) · [Views](../../Archive/X_Carriage_Optimal_Unused/ratio_overdrive/renders/) |

For firmware, multiply motor steps per degree (including microstepping) by Wheel teeth / Pinion teeth to get steps per **spindle** degree. If the existing setting already includes the 46:26 reduction, multiply it by **0.565217** for 1:1 or **0.452174** for overdrive. Check rotation sign, home and travel calibration before operation.

### Fitting the 1:1 pair or archived overdrive

Both alternate pairs use 20° involutes with a 0.80 mm addendum so the tooth tips pass the 0.8 mm two-bead check. Nominal transverse contact ratios are **1.389** (1:1) and **1.387** (overdrive). The radial material from Wheel root to bearing land is 5.05 and 3.05 mm respectively. Both gears pass Augura and `cad step dfm`; the shared Collet and Rack retain the findings discussed under Verification.

- The 3.0 mm tooth faces occupy world Z4.00–7.00. The M2.5 cap undersides are at Z7.50. The pinion sweeps under the heads, **not** past their sides. Its recessed underside preserves the original split hub and pinch-bolt height. The smaller Wheels have solid webs instead of the reduction's lightening holes. The cup, fitting and tube release sit 1 mm lower, with the same capture web and thread engagement. Reset pickup Z for a lip at **−16.80 mm**.
- **Tighten the four motor screws before installing the Pinion.** Stage the motor at nominal centres, then slide the Pinion up from below, align the faces and tighten its pinch bolt. Check backlash and free turning. To adjust the slots, remove the Pinion first; the mounted disc covers all four key paths. The slot ends are access checks, not running centre distances. Do not follow the reduction's in-place adjustment procedure for these pairs.
- The `asm_section.png` view includes a second parallel slice below the motor through two cap centres, at the same scale. The separation between the silver heads and orange disc is the axial gap. The `asm_iso.png` view looks up at the mesh and cup.

The full tip discs clear the Bridge by 3 mm. At the two slot stops and centre the smallest Pinion-to-MGN12H gaps are 9.261 mm (1:1) and 7.837 mm (overdrive). The minimum tip-disc gap to the four endpoint obstacles occurs at the ZGantry: 33.769 and 31.791 mm, respectively. These are geometric checks at the listed positions, not a continuous travel simulation.

The 1:1 and overdrive directories each include all seven bed-oriented STEP/STL pairs. The five common STEP and STL files are byte-identical to `parts/`; `shared` in each variant report records their SHA-256 digests and the matching Bridge, Yoke and Rack FEM results. These checks apply to the specified loads, not gear tooth strength or motor torque. Check tooth paths in the slicer and test load and backlash on the actual parts.

To regenerate from this directory, run `variants/verify.py`, `variants/mesh_study.py`, then `variants/render.py` with the build123d interpreter and `-B`, passing `ratio_1_to_1` as the sole argument to each script. `ratio_overdrive` targets only the archive. The two packages share `variants/model.py` and the parent geometry, audit and render routines. Neither generation path writes the reduction files.

## Over-boom drive

**Retrofit for a rubbing Rack: print only [Yoke.stl](parts/Yoke.stl)**, inverted as exported (19.44 mm tall instead of 17.79). All three ratios use the same Yoke. Reuse the Rack with its four inserts, Bridge, Keeper, Collet, both gears and all screws. The [transverse section](renders/boom_clearance.png) shows the gap below the Rack. Unload belt tension and support the carriage before removing the four belt screws and two upper button heads. Keep the lower mounting pair seated. Replace the Yoke, re-engage the belt, seat all four stops diagonally, then retension. With power off, check the smallest gap along the full stroke under tension and inspect for contact before driving the axis.

The new **Yoke** raises the entire clamp by 1.65 mm without moving the two upper MGN screws. The **Rack** underside moves from Z36.85 to Z38.50. Clearance to the imported 2020 top (Z36.460206) increases from **0.389794 to 2.039794 mm**. Thinning the Rack alone by the same amount would leave only 0.95 mm of tooth backing. The Rack top and Yoke soffit start at Z43.30, 3.33 above the specified Z39.97 block top. The Rack itself stops at X96.50, 1.50 short of the solid block envelope. The Yoke top is Z50.90. The local belt ends face teeth down and engage seven 2 mm pitches each, with a 4 mm centre gap.

**Four M3 screws straddle X85.** At each end (Y87.73 and Y105.73), the bolt axes are at X77.50 and X92.50. A single ribbed rack ties each pair together under the full 6 mm belt width. Equal screw loads cancel about the belt axis: the net lever arm is 0 mm, not 7.5 mm. The plate has 2.60 mm of uninterrupted material below the tooth valleys and at least 1.75 mm outside the nominal insert OD. A 6.0 mm tongue fits a 6.4 mm channel. With both shoulders seated, the gap between the lands and tongue is 0.58 mm for a nominal 0.63 mm backing. This **0.05 mm squeeze is a fit target**, not a guaranteed pressure or a torque specification. Verify the actual belt, print dimensions and contact witness across both edges before powered travel.

Belt tooth tips reach Z41.17; the valley floor is Z41.10. The compressed backing spans Z41.92–42.50. Its midpoint Z42.21 is **9.22 mm above** the specified Z32.99 pulley tangent, up from 7.57 mm. This midpoint is not a measured cord depth.

| Travel (mm) | Motor span (mm) | Motor entry, old → new | Idler span (mm) | Idler entry, old → new |
|---:|---:|---:|---:|---:|
| −75 | 58.93 | 7.319985° → 8.892226° | 246.27 | 1.760639° → 2.144071° |
| +125 | 258.93 | 1.674605° → 2.039331° | 46.27 | 9.291554° → 11.269444° |

Angles above horizontal are `atan2(rise, span)` from the **outer seat edges** (Y96.73 + travel ± 16) to fixed upper-tangent references at Y−53.20 and Y284.00. The idler’s ±5 mm adjustment changes its +125 mm angle to 10.195–12.593°. These are straight-line reference angles, **not measured wrap or a validated belt route**. The STEP shows local belt ends only. The tangent datum is 3.47 mm below the boom top; a straight run would intersect the extrusion envelope. Check both free spans, especially the short idler end, and lift or redirect them clear of the extrusion before operation. The Rack gap does not establish belt clearance.

### Endpoint keep-outs

The audit intersects each unmodified STEP with X60–100, Z38.50–53.90 and the full 32 mm rack length. At −75 mm that length is Y5.73–37.73; at +125 mm it is Y205.73–237.73. Each post is also checked with a conservative Ø8 cylinder from the Rack underside through the screw head. Distances below are minimum 3D surface gaps to those cylinders, **not** the Rack-to-boom gap.

| STEP | Local obstacle | Nearest post guard (mm) |
|---|---|---:|
| ZGantry | None; the previous local obstruction ends at Z38.460157 | 3.163351 |
| X-StepperMount | None; Y clearance 24.63, X max 72.99, Z max 52.22 | 32.567464 |
| X-Idler-Housing | None; Y clearance 3.77, Z max 38.62 | 9.952451 |
| X-Idler-Slider | None; Y clearance 37.57, Z max 34.02 (4.48 below Rack) | 41.940335 |

## Print and source

Print one of each STL as exported: PLA/PETG, 0.4 mm nozzle, 0.2 mm layers, ≥4 perimeters, solid hubs and teeth, supports off. Bridge, Wheel, Keeper and Rack print bottom down; Pinion, Collet and Yoke print inverted. Horizontal bores have 44° roofs measured from vertical. The 1.6 mm structural-wall target excludes tooth tips and edge breaks. Inspect the GT2 profile in the slicer.

OrcaSlicer with the 0.4 mm / 0.2 mm PLA profiles, four walls and Arachne produced 152 layers (19.73 g) for the Bridge and 24 layers (2.06 g) for the Rack. Neither had external bridge or support moves. The only overhang-wall moves were 32 short segments on the Bridge at print Z9 and Z29 (longest 0.019 mm), away from the inserts. The unchanged Yoke had 97 layers (9.65 g) and 38 external bridge moves at Z19.0 across the two button-head recess roofs (longest 5.79 mm); inspect those short bridges before fitting. These estimates use the slicer profile, not the solid PLA assumption used for mass and FEM.

- MGN12H on MGN12 and 2020, 6 mm GT2. Lower pair **M3×8 socket heads** (3.6 mm grip, 4.4 mm thread). Upper pair **M3×10 ISO 7380-1 button heads** in recessed Yoke seats (6.4 mm grip, 3.6 mm thread). Four **M3×12** belt screws through the unchanged 7.6 mm Yoke deck reach 4.4 mm into the Rack, ending 0.40 mm above its underside. Check actual tips for protrusion.
- Two 6804-2RS (20 × 32 × 7); three M3×8 Keeper screws. Seven [M3 brass heat-set inserts](#loose-heat-set-inserts), 3.0 mm long × 4.5 mm OD in Ø3.80 mm pilots.
- NEMA 11 (28 square, 34 long, Ø5 × 15 shaft, Ø22 × 2 pilot, 23 square pitch), four M2.5×8. One M3×12 + M3 hex nut each for Pinion and Collet. Including the belt screws, buy **six M3×12 socket heads** and **two M3 hex nuts**. [BOM](BOM.md): 17 screws, 2 nuts and 7 inserts in total.
- MPCF 06-01, Festo VASB-15-1/8-PUR-B 1395671, Ø6 PU tube, loose loop tie. Stock parts in the STEP are dimensional stand-ins.

The 26T, 36T and 40T Pinions sliced in OrcaSlicer with four Arachne walls, 100% infill and supports off at 0.4 mm nozzle / 0.2 mm layers: **60 layers / 3.70 g**, **48 / 4.04 g** and **48 / 4.93 g** respectively. Every layer has inner and outer walls. No support or overhang-wall moves were generated. Each Pinion has two 5.35 mm bridge moves across the teardrop roof at print Z10.8 (26T) or Z8.4 (36T and 40T). Check the bore for sag before fitting the bolt.

## Assembly

1. Set all seven inserts flush. **Attach Bridge and Yoke with the barrel empty.** Lower each M3×8 screw horizontally into the open bearing seat, thread pointing toward the rail. Slide it into the rear port. Pass a straight 2.5 mm hex key through the corresponding small front port. Fit the two upper button heads through the Yoke, then tighten all four screws. Position Rack over the extrusion and engage both belt ends before tightening the four screws from above in alternating diagonals. Verify all four stops seat without twisting the belt; do not compensate for a loose belt by crushing PLA. Reverse this sequence for service: remove the rotating stack and bearings before attempting to undo the block screws.
2. Seat bearings from above and fit Keeper. Insert Wheel from below; slide Collet against the inner race and pinch with bolt facing forward. Ø32.16 seat and Ø19.98 journal are clearance fits. Measure and compensate the print or shim to actual races. Adjust packing and collet position to remove end float without binding. Check runout and drag with an indicator; CAD cannot certify physical zero play.
3. Lower AF14 MPCF into AF14.18 socket. Cup screws through the Ø10.2 opening, capturing the 1.6 mm web. **Confirm sealing and retention:** a 4.7 mm projection leaves 3.1 mm nominal engagement and a metal face seal cannot seat across the web. Use only an approved vacuum-tight arrangement, leak-test and verify pull-out before lifting.
4. Tighten all four motor screws at 36 mm nominal centres **before** sliding on the 36T Pinion. Level its teeth with the 36T Wheel and tighten the pinch bolt. Check lash and free rotation over a full turn. Remove the Pinion before repositioning the motor; ±0.5 mm slots are adjustment travel, not a guaranteed operating range. Tie the service loop at the yoke eyes. Use a Ø11.8 OD / Ø6.3 ID split sleeve to release the tube. No continuous rotation without a swivel.

## Inline load paths

Two splayed webs and a central rib carry the bearing wall into the MGN contact pad. The motor flange has a continuous U-section edge: the rear chord tapers into the pad, the front returns to the barrel, and both turn around the outboard screws. The inverted Yoke arches from the upper bolt lands into an inclined underside over the block. Its front edge follows the rotating clamp envelope rather than a straight wall. The recesses require button heads, not tall socket caps.

[Bridge plot](renders/fem_bridge.png) · [Yoke plot](renders/fem_yoke.png) · [Rack plot](renders/fem_clamp.png) · [Load cases, reactions and mesh refinement](fem_study.json)

| PLA, worst of all cases | Nodes / C3D10 | Peak stress (MPa) | Safety factor | Max motion (mm) | Seat tilt (mrad) |
|---|---:|---:|---:|---:|---:|
| Bridge, original | 31,193 / 16,600 | 9.425 | 3.71 | 0.77928 | 14.169 |
| Bridge, reinforced | 51,146 / 26,972 | 5.760 | 6.08 | 0.10952 | 1.692 |
| **Bridge, inline** | 31,401 / 15,576 | 3.6011 | 9.719 | **0.04478** | 0.817 |
| Yoke, original | 21,796 / 12,118 | 14.859 | 2.36 | 0.11131 | — |
| Yoke, reinforced | 31,263 / 18,347 | 10.765 | 3.25 | 0.06118 | — |
| Yoke, prior one-sided | 38,329 / 22,833 | 8.2776 | 4.228 | 0.06016 | — |
| **Yoke, raised** | 40,104 / 22,165 | 8.7366 | 4.006 | **0.07774** | — |
| **Rack, four posts** | 24,830 / 13,297 | 7.3662 | 4.751 | **0.01913** | — |

The table shows the fine mesh. Both meshes meet the 80 µm and SF 4 screening limits for all three parts. The raised Yoke uses an 8.2 mm heel, wider shoulders and a Keeper driver relief. Its volume is 11,041.84 mm³. With both belt ends pulling in opposition the Yoke reaches 7.674 µm (SF 14.093) and Rack 19.133 µm (SF 4.805). Single-end loading governs Yoke stiffness and strength. Coarse-to-fine displacement changes (Bridge, Yoke, Rack) were +2.21%, +0.41%, +5.39%; peak stress changes +2.56%, +35.91%, −12.68%. The larger of extrapolated nodal and raw integration-point stress controls. **The Yoke’s SF 4.006 is marginal and the peak stress is mesh sensitive.** The Rack's lowest coarse-mesh SF was 4.149. Do not treat these screening results as printed strength ratings.

CalculiX 2.23 uses solid isotropic PLA (3,000 MPa modulus, ν = 0.35, 35 MPa yield). The Bridge is fixed where its rear face contacts the 45.4 × 27 mm block. Loads are 15 N down on the shoulder, ±10 N along travel on the bearing wall and 3 N down on the motor flange. The Yoke is fixed on its rounded Bridge contact; 40 N acts on each active 6 × 14 mm end separately and then on both ends in opposition, not across the centre gap.

The Rack model fixes the Ø3.80 mm pilot walls only within the 3.0 mm insert depth (Z40.30–43.30). A screening reaction of 40 N total acts on the backing lands; 40 N shear on seven active flanks adds 12.195 N separation per loaded end. Cases are +Y, −Y and both opposed together. The applied transverse prying moment is numerically zero; opposed loads give 32.098 and 32.293 N support reactions. Against a rigid tongue, all 16 land sections retain at least **35.108 µm** of the nominal 50 µm squeeze. Maximum edge mismatch was 0.0630 µm; cross-width variation reached 5.643 µm. These results show no edge lift under the stated tractions but do not establish insert pull-out strength or uniform pressure. Verify insert retention, belt stiffness, fastener preload and creep on the printed parts.

For PETG with the same Poisson ratio, multiply displacement and tilt by 3,000 divided by the printed modulus in MPa. Scale the safety factor by the printed yield strength divided by 35 MPa. These are estimates, not material qualification: verify printed stiffness, interlayer strength, bolt/clamp slip and creep under sustained belt load before operation.

## Verification

Use the `variants/` procedure above for 1:1. Parent `verify.py`, `mesh_study.py` and `render.py` target the archived 46:26 reduction and shared masters, not the production gear set. `fem_study.py` covers only the shared structure. Keep `fem_study.json`: `baseline_*` and `reinforced` are archived results. The `stiffened` records are regenerated from the inline geometry using isolated Gmsh, FreeCADCmd and CalculiX 2.23. The A3 sheet is 1:1 when printed without scaling.

For a Pinion-only rebuild, run `variants/verify.py ratio_1_to_1 --pinion-only`, then `variants/mesh_study.py ratio_1_to_1`. Verification uses the existing STEP/STL pairs for the six other prints without overwriting them.

The report includes the real boom, rail and C-block envelope at nominal (excludes buried MGN screw threads against the incorrect C pattern only), ZGantry and X-StepperMount at −75 mm, and both idler parts at +125 mm. The H-block pairwise checks include all screws. A separate solid 10 × 45.4 × 27 mm block tests all seven prints and four endpoint obstacles without rail relief or screw holes. This is discrete endpoint verification, not a continuous dynamic simulation.

### Historical reduction comparison (not production mass)

| Metric | Legacy | Reinforced | Inline 46:26 |
|---|---:|---:|---:|
| Installed prints | 10 | 7 | 7 |
| Solid PLA mass | 80.961 g | 78.863 g | **60.069 g** |
| Printed CG from face | 22.122 mm | 10.992 mm | 13.833 mm |
| Travel × outward × vertical (mm) | 62.48 × 97.20 × 91.41 | 83.10 × 79.27 × 76.59 | 78.36 × 89.20 × 53.50 |
| Spindle from face | 43.4 mm | 25.8 mm | 29.0 mm |
| Motor from face | 23.72 mm | 20.4 mm | 22.8 mm |
| Cup lip below lowest print | — | 13.2 mm | 13.2 mm |
| Clamp sweep to Bridge | — | 0.363 mm | 4.953 mm |

The M3 Pinion adds 0.036 g of solid PLA, bringing the reduction to 60.069 g against a 60.1 g limit. The inline design saves 18.794 g over the reinforced one, at the cost of 3.2 mm more spindle offset to clear the Yoke and screw heads. The Collet radius bound of 20.447 mm includes its lug and fasteners. Clearance is 1.350 mm to the Yoke, 1.200 mm to Keeper screws and at least **1.053 mm** to the motor including the full slot allowance. Both motor slot endpoints were tested against Bridge and Keeper. All 18 staged tool paths and both lower bolt loading envelopes are clear.

All seven printed solids round-trip through STEP with watertight STL meshes and no measured surface exceeding 45° unsupported. The assembly has 53 solids, 1,378 pairs, seven intentional knurl fits and zero other overlap. All seven nominal/endpoint reference checks returned 0 mm³. The audit rejects a Rack-to-imported-boom gap below 2.00 mm.

Mass and CG use the printed solids only, at 1.24 g/cm³, counting both legacy tabs but no coupon. Augura flags the split Collet because its centre projects into the bore; its bed contacts surround that projection (largest angular gap 3.973°, versus 180° for tipping). These checks do not certify every feature for every slicer. The independent two-bead check flags the 0.67 mm Wheel tooth tips and narrow Rack features. Check variable-width paths at the teeth, and inspect the local thin edges at the Bridge driver ports before printing. The detailed DFM findings are retained in the measurements report.
