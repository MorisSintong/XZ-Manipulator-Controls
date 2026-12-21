# XZ manipulator · Prior vs After | 21 December 2026

**The redesign clears three measured interferences and stiffens the top mount and saddle. It is not a structural sign-off.** The two motor mounts exceed the 50 MPa peak screen in these fixtures. The gantry also exceeds the conservative 25 MPa screen. Verify the clamp load paths, belt route and encoder gaps before operation.

[Full assembly](renders/compare_full_assembly.png) · [Side-by-side performance heatmap](charts/performance_heatmap_side_by_side.png) · [Mass and stiffness](charts/mass_and_stiffness.png) · [Stress and safety](charts/stress_and_safety_factor.png) · [36 solver rows](comparison_summary.csv) · [Measurements, coordinates, load patches and source hashes](results.json)

## Scorecard

| Measure | Prior | After |
|---|---:|---:|
| Solid PLA+ mass, eight matched functions | 171.60 g | 210.69 g (+22.8%) |
| Printed inventory including new functions | 9 occurrences | 16 parts, 286.63 g |
| Valid solids; watertight, consistently wound, manifold meshes | 9/9 solids; 8/8 mesh files | 16/16; 16/16 |
| Printed-to-printed interference, installed pose | 0 of 36; 0 mm³ | 0 of 120; 0 mm³ |
| Same six printed-to-COTS checks | 3; 83.218 mm³ | 0; 0 mm³ |
| Fine peak below 50 / 25 MPa, eight functions | 7 / 6 | 6 / 5 |
| Worst matched displacement | 2.695 mm, top mount | 1.893 mm, X motor mount |

Four of eight functions deflect less; three are lighter. The paired total includes **Bridge + Yoke once** and both old tabs. The seven additions weigh 75.94 g. These are solid-equivalent print masses, not slicer estimates, moving mass or complete-machine weight.

## Fine mesh results

Prior → After. Peak and P99 are integration-point von Mises stresses in MPa. The last column is the After refinement change in displacement / peak / P99 (%). Individual results, including both levels, mm, µm, stiffness, specific stiffness and both safety factors, are in the CSV. Links show installed orientation, independently fitted views.

| Function | Mass (g) | Max (µm) | Peak (MPa) | P99 (MPa) | After SF XY / Z | Refinement (%) |
|---|---:|---:|---:|---:|---:|---:|
| [ZGantry](renders/compare_zgantry.png) | 33.74 → 27.74 | 376 → 226 | 11.99 → 27.85 | 5.95 → 6.87 | 1.80 / 0.90 | 2.7 / 6.6 / 4.7 |
| [Z-StepperMount](renders/compare_z_steppermount.png) | 25.08 → 54.58 | 1,664 → 1,364 | 57.85 → 74.09 | 40.90 → 25.27 | 0.67 / 0.34 | 1.5 / 27.5 / 2.1 |
| [ZaxisTopMount](renders/compare_zaxistopmount.png) | 17.93 → 37.20 | 2,695 → 156 | 13.00 → 10.24 | 9.99 → 2.61 | 4.88 / 2.44 | 2.5 / 3.8 / 20.9 |
| [X-StepperMount](renders/compare_x_steppermount.png) | 22.37 → 17.86 | 1,676 → 1,893 | 41.17 → 53.79 | 13.09 → 14.30 | 0.93 / 0.46 | 3.0 / 11.9 / 10.0 |
| [X encoder](renders/compare_encoder_housing_x.png) | 10.98 → 17.12 | 1.85 → 18.56 | 0.57 → 2.44 | 0.24 → 0.82 | 20.47 / 10.24 | 3.5 / 2.2 / 5.9 |
| [Z encoder](renders/compare_encoder_housing_z.png) | 11.15 → 17.17 | 1.83 → 26.42 | 0.49 → 3.58 | 0.23 → 1.22 | 13.95 / 6.98 | 2.9 / 6.0 / 0.3 |
| [X-Carriage → saddle](renders/compare_saddle.png) | 49.79 → 36.77 | 93.75 → 18.19 | 1.43 → 1.68 | 0.68 → 0.76 | 29.85 / 14.92 | 0.9 / 1.2 / 3.7 |
| [Two tabs → Rack](renders/compare_tabs.png) | 0.56 → 2.25 | 7.62 → 7.73 | 7.97 → 4.80 | 5.17 → 1.70 | 10.41 / 5.20 | 9.6 / 15.3 / 6.6 |

- **Gantry:** 17.8% lighter and 40% less deflection, but the elevated T8 region has a 27.85 MPa local peak. Inspect the bridge root; do not infer better strength from stiffness alone.
- **Z motor:** 118% heavier. Nominal stress falls, but P99 still exceeds 25 MPa. The clamp-hole peak drops from 94.47 to 74.09 MPa with refinement. Model clamp contact and preload before interpreting local yield. Specific stiffness falls from 0.73 to 0.41 N/mm/g.
- **Top:** about 17× stiffer for 2.07× mass. P99 remains mesh-sensitive. **X motor:** 20% lighter but 13% more deflection, with a high fork-root peak. Specific stiffness improves from 1.61 to 1.79 N/mm/g, not absolute stiffness.
- **Encoders:** approximately 56% and 54% heavier and more compliant under the common rim fixture, despite better centering. These are housing maxima, not predicted IC positions.
- **Carriage:** [Bridge alone](renders/compare_x_carriage.png) weighs 23.08 g, with 18.19 µm, 0.690 MPa peak and 0.401 MPa P99. The isolated 13.69 g Yoke under opposed belt pulls gives 5.48 µm and 1.70 MPa peak. The bonded saddle is the fairer functional comparison: 5.15× the stiffness and 26% less mass, but mildly higher stresses. Bonding omits joint slip. **Rack:** peak falls 40%; the 1.5% displacement difference is smaller than refinement sensitivity. This does not prove insert retention or tooth life.

## 3D FEA Contour Plates (Prior vs. After)

| Frame and drive | Sensors and carriage |
|---|---|
| [Z gantry](fea_plates/fea_zgantry.png) | [X encoder housing](fea_plates/fea_encoder_housing_x.png) |
| [Z stepper mount](fea_plates/fea_z_steppermount.png) | [Z encoder housing](fea_plates/fea_encoder_housing_z.png) |
| [Z axis top mount](fea_plates/fea_zaxistopmount.png) | [X carriage → bonded Bridge + Yoke](fea_plates/fea_x_carriage_saddle.png) |
| [X stepper mount](fea_plates/fea_x_steppermount.png) | [Two tabs → Rack](fea_plates/fea_tabs_rack.png) |

Each row shares one scale across the pair: von Mises stress in MPa (γ = 0.6) above, displacement in µm (linear) below. Views show undeformed geometry, fitted independently. Stress contours and nodal maxima use CalculiX's extrapolated nodal tensors. **Gauss max**, P99 and SF_Z use the integration points reported in the CSV; the nodal stress maximum is a separate value. Regenerate with `& "$HOME/Tools/build123d/Scripts/python.exe" -B render_fea_plates.py` from this directory. The renderer re-solves only the matched fine meshes and checks each against both saved data files.

For exact mesh reproduction, append `--study-work "$env:TEMP/xz-study-20261221"` to reuse the STEP inputs retained by `--keep-work` below. New solver outputs go to a separate temporary directory. Rebuilding the bonded STEP can change local triangulation; if the mesh count changes, the renderer reports it and rejects deviations above 0.5%.

## Fit and FDM evidence

The [archive audit](../../../../Hardware/CAD/Production/Frame/baseline_audit.json) maps the original STEPs into world coordinates. After uses the nine installed frame STEPs and seven named occurrences in the [36:36 assembly](../../../../Hardware/CAD/Production/X_Carriage_Optimal/variants/ratio_1_to_1/optimal_xcarriage_asm.step). Exact solid intersections over 0.001 mm³ count. The six matched interfaces are each encoder against its motor and PCB, and the cap against the guide rail and KFL08. Prior Z housing/PCB, Z housing/motor and cap/rail overlaps were 1.418, 78.786 and 3.014 mm³ respectively. No full-machine or travel-wide clearance claim follows. The unchanged [KFL08 control](../../../../Hardware/CAD/COTS/Z-Rod-Bearing.stp) has the same installed bounds; STEP volumes 4,911.276 vs 4,911.336 mm³ differ by 0.0012%.

- Measured magnet-to-package radial offset: X 0.071 → 0.001 mm; Z 0.056 → effectively zero. Axial clearance stays **0 mm X, 0.70 mm Z**. Verify positive X clearance and resolve the Z screw's 0.8 mm head in 0.6 mm available space.
- The [head routing study](../../../../Hardware/CAD/Production/X_Carriage_Optimal/README.md) puts the backing midpoint 9.22 mm above the tangent, with reference angles up to 8.89° motor / 11.27° idler (12.59° at adjustment). The tangent is below the boom top. Check and redirect the spans under tension throughout travel. The older 7.57 mm rise is an earlier **Yoke**, not the archived carriage.
- `results.json` records solid bounds, exchange extents including NX construction curves, CG vectors, shifts, bed areas and overhangs. Prior print history is unknown: assumed bed faces in table order are −X, +Z, +Z, +Z, −X, −Z, −Y, +Z. After uses the released STLs. Area fraction counts downward facets with normal Z below −cos(45°), excluding direct bed triangles, divided by total surface. It does not distinguish bridges or certify support-free printing. X mount improves 8.01% → 0.08%, while top increases 0 → 0.35%.
- Direct layer-normal load is high on both Z mounts and encoder caps. X belt pull is in-plane but motor weight is cross-layer. Gantry and tabs/Rack direct loads are in-plane; bending still induces interlayer stress. Prior carriage belt force is cross-layer, After Yoke belt force in-plane, Bridge gravity cross-layer. `peak_patch_normal_fraction` is a geometric indicator, not a failure criterion.

### Net-new Production parts

| Part | Valid / solids | Mass (g) | Watertight / manifold | Overhang (%) |
|---|---:|---:|---|---:|
| X-Idler-Housing | yes / 1 | 23.40 | yes / yes | 0.019 |
| X-Idler-Slider | yes / 1 | 7.60 | yes / yes | 0.072 |
| Z-Limit | yes / 1 | 26.11 | yes / yes | 0.614 |
| Wheel | yes / 1 | 9.77 | yes / yes | 0.000 |
| Pinion | yes / 1 | 4.09 | yes / yes | 0.000 |
| Keeper | yes / 1 | 1.69 | yes / yes | 0.000 |
| Collet | yes / 1 | 3.29 | yes / yes | 0.000 |

## How to reproduce and interpret the screen

Run from this directory on the CAD workstation, with `f3d` on PATH and FreeCAD 26.3 plus bundled CalculiX 2.23 under `~/Tools/FreeCAD/bin`:

```powershell
& "$HOME/Tools/build123d/Scripts/python.exe" -B run_comparison_study.py --keep-work "$env:TEMP/xz-study-20261221"
```

Use a new work directory to retain the solver decks, logs and `.dat` fields; omit the option for temporary work. `--charts-only` reads the saved JSON. Input hashes and Python package versions are recorded. F3D 4.0.1 used OSMesa. Legacy STEP readers emit unresolved-reference warnings; transforms, solid counts, validity, round trips and volumes are checked independently. FreeCAD's additional `check(True)` flags self-intersections on three Prior files containing construction curves (isolated solids passed separately) and `InvalidCurveOnSurface` on the six matched After frame exchanges. These are **not** clean Boolean-diagnostic passes; review them before further CAD operations. No source geometry was repaired.

**Loads.** [Board](../../../../MotorControls/MotionFirmware/Apps/xz_firmware/Inc/xz_board.h) defaults are 1,000 / 150 mm/s² and 1,200°/s². [Configuration](../../../../MotorControls/MotionFirmware/Apps/xz_firmware/Inc/xz_config.h) gives 40 and 8 mm/rev and 1:1 rotation; its 20T comment is not the physical head. World +Y is X travel; gravity is −Z. Triple acceleration only: 3 m/s², 10.25665 N/kg vertical including gravity, 62.83 rad/s². Motor weights are **assumptions**, not vendor data: CAD volumes × steel-equivalent 7.85 g/cm³ rounded up to 10 g for 6627T91/92, and [NEMA 11 envelope](../../../../Hardware/CAD/Production/X_Carriage_Optimal/BOM.md) similarly, yielding 0.64 / 0.80 / 0.22 kg. Head adds 0.25 kg fittings/payload; saddle hardware allowance 0.20 kg gives 0.67 kg travelling, 2.01 N inertia. Add 0.60 kg boom/guide, X motor and 0.30 kg Z stack for 2.21 kg lifted: 22.67 N thrust, 96.20 N·mm at assumed 30% efficiency. R reaction uses a 0.10 kg ring at 19 mm: 2.27 N·mm. These are static sizing scenarios, not measured running or stall loads.

**Matched restraints and forces.** All fixture translations fixed. Identical world rules and force vectors follow corresponding hardware; hole sizes, positions, contact areas and lever arms can change. See JSON for actual patch centroids and couples.

1. Four HGH bores fixed; remote boom and carriage loads at Y120 and Y221.73 transferred to elbow holes, X motor to fork, upward thrust at nut bore.
2. Two column clamp bores fixed; Z motor weight + thrust and screw torque at flange holes.
3. Four column bores fixed; KFL fasteners carry full axial thrust and a conservative lateral load equal to X inertia. Cases 2 and 3 are separate reaction bounds, not simultaneous thrust allocations.
4. Fork tie holes fixed; 60 N along +Y at pulley X85 plus X motor weight at X45 transferred to flange holes.
5. Both encoder cases use a common motor-rim band ±1.1 mm axially, 18–22.5 mm square radius; 10 N outward tug plus 10 g PCB at offset pads. This idealizes different fasteners and collar contact.
6. Carriage and Bridge fixed on X108 block footprint, gravity and inertia split between motor and spindle, R torque at motor. Two opposed 30 N pulls apply at belt seats or Bridge transfer pad. Isolated Yoke fixes the mating pad only. Both tabs and Rack fix the screw/insert bores with ±30 N shear on their respective engagement faces.

**Numerics.** Gmsh quadratic straight-sided C3D10, positive volumes, two independent sizes per model. All 36 meshes within 0.46% of STEP volume; force and moment residuals below 0.000015 N and 0.0017 N·mm. Peak and unweighted P99 use four Gauss points per tet. Refinement = 100 × |fine − coarse| / fine; 17 of 18 displacement changes below 5%, Rack 9.62%. Peaks and P99 are less stable; two levels do not establish convergence. Stiffness index = reference force / maximum nodal displacement, normalized by solid grams for specific stiffness. Reference is thrust for gantry, resultant for motor, cap and PCB cases, sum of span magnitudes (60 N, not net force) for saddle and clamp. Compare **within rows**, not as directional spring constants. Isotropic linear PLA+ E = 3,200 MPa, ν = 0.36, density 1.24 g/cm³; SF XY/Z = 50/25 MPa respectively divided by peak. Neither scalar captures anisotropy, infill, creep, thermal softening, preload, friction or fatigue. Beyond yield, the elastic solution flags risk, not actual deformation or failure load.
