# X idler · guided GT2 take-up

[Assembly model](X_Idler.FCStd) · [Idler](Idler.png) · [Horizontal section](Section.png) · [Exploded](Exploded.png) · [At full travel](Assembly.png) · [Generator](x_idler.py) · [Renderer](render.py)

**The idler fits; the existing carriage does not pick up this straight belt.** The requested 20-tooth pulley puts the upper pitch line at Z 32.985198 and the belt back at Z 33.465198. The [v2 rack](../X_Carriage/Review.md) starts its tooth bed at Z 42.964577. Even the belt back is **9.499379 mm below the rack root**. The two straight strands are clearance gauges, not a connected drive. A straight, untwisted 20T loop at the specified motor axis and a direct connection to these jaws cannot coexist. Resolve the belt attachment or routing separately before cutting a belt or operating the machine. Do not pull the belt diagonally into the jaws. The NX files and v2 carriage remain unchanged.

![Horizontal section through the axle and tension screw. The two nuts on the left sit behind the lips of the back slot.](Section.png)

## Mechanism and controls

Machine X is NX **+Y**. Dimensions are mm. The teal shoe slides over the back of the boom; a 12-long, 5.8-wide key protrudes 1.35 into the −X V-slot between the two T-nuts. Two M5 fasteners at Y 236 and 260 register to the slot centre Z 26.460206, **not** the shaft centre. The 4-thick end toe bears against the aluminium at Y 270; the common planar contact area is 48.283 mm². The toe stops at X 79.5, before either belt run. The offset contact still loads the shoe and mounting screws in bending; it is the draw screw, not the entire mount, that has no nominal off-axis moment.

The gold fork runs on a flat floor between two 45° retaining ways. The open forward bay permits top loading without splitting the housing. A single 4 mm hex key operates the mounting screws, axle and rear adjuster. An M5 screw pulls through the 8-thick end wall into a **metal** nut between vertical flats. No adjuster threads in PLA and no extra printed knob. An exposed nut slot is intentional: the screw traps the nut once engaged. The rear thrust washer spreads load, but PLA can still creep.

In FreeCAD, select **Setup → Tension** and enter −6 to +6. The slider, idler, shims, axle and captive nuts translate together, the belt gauges change length and the screw stays seated. Screw rotation is not simulated. No macro is required to adjust the saved file. `NXBoom` contains the AP242 extrusion, rail, stepper mount and motor; `CarriageAtLimit` is the complete fitted v2 replacement at H-block centre Y 247.3. Hide these groups to isolate the take-up. `StraightWitnesses` and `TakeUp → Wrap` are not stock parts.

| Tension | Axle Y | Retained guide length | Gap to rear wall | Screw tip past nut | Extra path vs. minimum |
|---:|---:|---:|---:|---:|---:|
| −6 | 300 | 15.5 | 12.5 | 3 | 0 |
| 0 | 306 | 21.5 | 6.5 | 9 | 12 |
| +6 | 312 | 27.5 | 0.5 | 15 | 24 |

Both the pin centre and the draw axis are at **X 85, Z 26.619**. The 12 mm setting range is not a hard travel stop. A single turn of M5 × 0.8 advances the idler 0.8 and takes up 1.6 of belt path in the parallel-strand geometry. Do not drive into the wall. At the maximum setting the screw tip reaches the back of the fork opening, with 1 mm longitudinal clearance to the Ø18 flange envelope.

## Bill of materials

| Qty | Part | Specification and fit |
|---:|---|---|
| 1 | [IdlerBody STL](IdlerBody.stl) · [STEP](IdlerBody.step) | PLA or PLA+ shoe, rails and thrust wall |
| 1 | [IdlerSlider STL](IdlerSlider.stl) · [STEP](IdlerSlider.step) | PLA or PLA+ double-shear fork and nut seats |
| 1 | GT2 20T bearing idler | 2 mm pitch, 6 mm belt, Ø5 bore, Ø18 maximum flanges, 8.5 overall, 7 clear track; require a supported inner-race stack |
| 2 | M5 thin bearing shims | 5.3 ID × 7 OD × 0.5, one at each inner race; verify against actual bearing lands |
| 2 | Selective trim shims | 5.3 ID × 7 OD × 0.25 for 8.5 overall; omit for 9.0. Measure before ordering. |
| 1 | M5 × 25 SHCS | Axle, Ø8.5 × 5 head, 4 mm socket; check smooth bearing fit and thread runout |
| 1 | M5 × 35 SHCS | End adjuster, fully threaded, 0.8 pitch, same head |
| 2 | M5 plain hex nuts | 8 across flats × 4 thick, one each for axle and adjuster; 8.4 AF pockets |
| 1 | M5 thrust washer | 5.3 ID × 10 OD × 1 under adjuster head |
| 2 | M5 × 16 SHCS | −X mount; same head, 24 mounting pitch |
| 2 | M5 washers | 5.3 ID × 10 OD × 0.8, under mounting heads |
| 2 | End-load M5 slot nuts | Match the actual 2020 profile. Model: 10 long × 9.8 wide, 3.5 deep, flat seat 1.7 inside the face, 45° sides taper to 5.6. No raised nose. |
| Existing | 20 × 20 boom, MGN12 rail and H block, motor, matching drive pulley, open 6 mm GT2 belt, v2 carriage | Pulley absent in NX. Verify the actual drive pulley, attachment and routing before service. |

**Axial stack:** 8.5 + 2 × 0.5 = 9.5, not 10. The extra 0.25 each side fills the specified gap symmetrically without bending the arms inward. For intermediate widths use equal trim `(10 − measured bearing span)/2 − 0.5` each side. Only load inner rings, not flanges, shields or balls. Reject incompatible bearing lands or unsupported split races. The nominal CAD shows smooth thread envelopes and a tooth-root cylinder for the idler, not thread helices, individual teeth or bearing internals.

## Printing and assembly

1. Print both STLs as supplied, at 1:1, on the broad bottom faces with NX Z upward. PLA/PLA+, 0.4 nozzle, 0.2 layers, **supports off**. Start with six perimeters, six solid top and bottom layers and 45–55% infill; use solid fill around fasteners, fork roots, end stop and guide lips. Belt pull and all fastener axes lie in the layer plane. Teardrop bores, a pitched nut roof, an open-top nut slot and sloped guide returns avoid bridges. The outside bed edges have 0.3 relief. Compensate residual first-layer expansion locally rather than globally scaling parts.
2. Isolate power, support the boom and slacken the belt. Deburr the slot and check real nut profiles. Confirm both T-nuts bear on the lips, not the slot bottom. Nominal thread overlap is 3.2, with 0.6 to the extrusion behind each tip. Check that this is sufficient for the service load and nut material. Never substitute longer screws blindly.
3. Verify Ø5.6 screw clearances, the Ø9.2 head recess, nut seats and the 10.0 fork gap. Check movement before fitting hardware. With the body off the boom, insert the axle nut from −X with its flats vertical. Fit the pulley and matched shims, pass the M5 × 25 from +X and secure the nut. Check free rotation without play or flange rub. Fit the draw nut from above, flats against the slot walls, and align its bore. Keep the loose nut upright until threaded.
4. Leave the draw screw out. Lower the complete fork vertically into the loading bay with axle Y **284** (14 beyond the stop datum); its leading face is 1 clear of the toe and its heel 0.5 clear of the retaining ways. Push it toward +Y under the lips. With both nuts seated, feed the M5 × 35 and washer through the end wall, engage by hand and bring the axle to Y 300. Do not use the screw to force a tight slide.
5. Start the two rear-slot nuts loosely on the shoe, align with the −X slot and slide the assembly along −Y to the stop. Hold the toe square against the end face while securing the two screws evenly. Verify that neither rail nor H block touches the housing. Check both belt windows throughout the travel range. The fork can be removed by reversing the loading sequence with the belt released.
6. **Only after resolving the carriage interface**, route the belt around the idler with the teeth inward. Take up slack from the +Y end in small increments, checking tracking, clamp slip and bearing drag. Backing off requires belt pull or manual return. Use the belt supplier's tension method, not a screw-torque estimate. Mark settings, hand-sweep the full machine and recheck after a loaded dwell. No load rating, thermal life, print test or long-term creep qualification is implied.

## Geometry and verification

STEP parts use the nominal installed NX coordinates. Both STL files use a translated, positive bed frame. Each print solid and its STEP re-import passed non-null, `isValid()`, `check(True)`, exactly **one solid**, and analytic dimensions and volumes within 0.001 mm and 0.001 mm³. The 16 hardware envelopes and three belt gauges also passed the solid checks. All assembly objects recomputed without invalid states.

| Print | X × Y × Z | B-rep and STEP mm³ | STL facets | STL mm³ | Steepest downward facet from vertical |
|---|---|---:|---:|---:|---:|
| IdlerBody | 40.6 × 130 × 36.3 | 53,357.629567 | 1,284 | 53,357.753906 | 45.000033° |
| IdlerSlider | 31.6 × 44.5 × 26.5 | 28,535.826492 | 2,044 | 28,535.931641 | 45.000110° |

- FreeCAD 26.3, OCCT and MeshPart, absolute deflections **0.05 mm / 0.1 rad**. Both STL readbacks were closed, one connected component, Z minimum 0 within 0.001, dimensions within 0.001 and volume within 0.1%. Zero unsupported facets beyond 45° with 0.05° float tolerance; only triangles entirely on the bed were excluded.
- **0.25 per side** across the 31.6 wide slider in a 32.1 throat. The chamfer offsets are measured normal to the 45° faces; the minimum exact body-to-slider distance is 0.25 at each setting. The lower running allowance is 0.25. Minimum calculated structural ligament is **3.094** at the axle nut roof; head roof 3.178, axle nut and head lands 5.10 and 5.55, draw-nut floor 5.150, draw heel 6.5, way walls 4.25 and bed 4.55.
- Back shoe to v2 rack **3.545577**, body to saddle **2.700**, rail and H block each **3.000** at the limiting carriage position. Both straight witnesses are 6 wide × 1.38 thick from Y −53.2 to the axle; pitch radius 20/π, tooth side 0.9 below pitch and backing 0.48 above. Nominal lower/upper distances to aluminium are **0.800 / 1.025**. The half-wrap meets the idler root gauge. This tests free space, not engagement with the v2 clamps or a supplied motor pulley.
- **Interference: 0.000 mm³ peak** at each of −6, 0 and +6. For each setting the generator checked 210 pairs among 18 installed components and three belt witnesses, plus 1,533 pairs against 69 fitted v2 parts and four NX references. Of 1,743 pairs per setting, 80 reached exact OCCT common-volume tests after bounding-box rejection; all were below 0.001 mm³. The separate loading pose passed another 45 pairs, 27 exact. These are nominal sampled placements, not a continuous dynamic sweep or a tolerance-stack analysis.
- The nominal assembly uses the `FullAsm.stpx` AP242 transforms via the v2 reader. Some original NX STEP headers issue OCCT authorisation-field warnings; the script verifies the required solids and positions and leaves those sources untouched. The GUI RPC endpoint was unavailable; all four views use offscreen VTK from the saved FreeCAD model. The section cuts at shaft Z, removing the upper half and cropping the boom. The exploded stack is displaced for clarity, not an assembly path.

## Rebuild

Close the two FCStd files first. Use the repository root and the FreeCAD distribution with `MeshPart`, `shapely` and `vtk`. The v2 generator, saved v2 assembly, v2 renderer, `Z_Limit/z_limit.py` and the NX sources are read-only dependencies. Edit the top-level constants in [x_idler.py](x_idler.py): `DATUM`, `FIX_Y`, `KEY_D`, `CENTRE`, `STROKE`, `PLAY`, `GUIDE`, `WALL`, `FORK`, `PULLEY`, `SHIM`, `DRAW_SEAT` and the fastener stack. Regeneration replaces the production files in this directory.

```sh
freecadcmd -c "import runpy; runpy.run_path('Hardware/CAD/Archive/Standalone_Redesigns/X_Idler/x_idler.py', run_name='__main__')"
freecadcmd -c "import runpy; runpy.run_path('Hardware/CAD/Archive/Standalone_Redesigns/X_Idler/render.py', run_name='__main__')"
ruff check Hardware/CAD/Archive/Standalone_Redesigns/X_Idler/x_idler.py Hardware/CAD/Archive/Standalone_Redesigns/X_Idler/render.py
basedpyright Hardware/CAD/Archive/Standalone_Redesigns/X_Idler/x_idler.py Hardware/CAD/Archive/Standalone_Redesigns/X_Idler/render.py
```

Ruff passed. Basedpyright reported **0 errors, 738 warnings**, including the dynamic FreeCAD and VTK APIs and untyped functions.

