# Z top mount — original KFL08, one printed part

Keep the existing **KFL08 bearing** and **four M6 tapped post holes**. Replace only the original 6 mm top plate. The new part sits at Z = 150.00 mm and puts the KFL08 bore on the true screw axis, **X = 61.000, Y = 0.000 mm**. The flat flange seat is at Z = 181.40 mm. No inserts, new post holes or additional printed retainers are needed.

[Print STL](ZTopMount.stl) · [NX-coordinate STEP](ZTopMount.step) · [FreeCAD assembly](Z_TopMount.FCStd) · [Printed mount](Mount.png) · [Installed at upper travel](Assembly.png) · [Sections](Section.png)

![Exploded assembly with the retained KFL08, hardware and machine interfaces](Exploded.png)

## Bill of materials

| Qty | Item | Specification and use |
|---:|---|---|
| 1 | ZTopMount | One piece, PLA+ or PETG; print as exported |
| 1 | Existing KFL08 | Reuse `Z-Rod-Bearing.stp` hardware, Ø8 bore, 36 mm flange pitch, 4 mm ears |
| 4 | **M6 × 1 × 10** socket-head cap screws | DIN 912; Ø10 × 6 mm heads, 5 mm hex key, **no washers** |
| 2 | **M5 × 0.8 × 15** socket-head cap screws | DIN 912; Ø8.5 × 5 mm heads, 4 mm hex key |
| 2 | Thin M5 shim rings | **5.3 ID × 8 OD × 0.2 mm** steel, one under each flange screw head; not a thick or wide washer |
| 2 | M5 × 0.8 regular hex nuts | DIN 934, 8 mm across flats × 4 mm thick, not locknuts |

Reuse the tapped 4040 extrusion, 6709K302 rail and T8 screw. The only screw lengths used are **10 mm under the M6 heads and 15 mm under the M5 heads**. The two thin shims and regular nuts are required in addition to the six screws.

## Short-screw stack and limits

**M6 × 10:** Each Ø11 counterbore extends 13.6 mm down from the deck to Z = 154.8. The head bears directly on a 4.8 mm printed floor, leaving **10 − 4.8 = 5.2 mm nominal penetration** into the tapped aluminium. The head top is 7.6 mm below the deck. A conventional 1.6 mm washer would leave only 3.4 mm of plastic at 5 mm engagement, below the 3.5 mm floor limit. A thin washer could spread load but would need a wider bore or thinner floor. The chosen washerless design keeps the thicker floor and at least **3.1 mm radial wall** continuously from the head seat to the deck. Direct head pressure can still indent or creep the plastic: print these regions solid and use modest preload.

**M5 × 15:** The KFL08 has an R1 fillet immediately beside each hole. FreeCAD finds **0.003051 mm³** interference between a bare Ø8.5 head and the original casting. A Ø10 washer fouls it by 0.490053 mm³ and even Ø9 by 0.036037 mm³. The narrow Ø8 × 0.2 shim raises the head clear; both head and shim have zero common volume with the casting. Centre the shim: its outside edge is nominally tangent to the start of the fillet. Do not omit it or substitute a 1 mm washer, which would take away the screw-tip allowance.

| M5 stack, head underside to tip | mm |
|---|---:|
| Thin steel shim | 0.2 |
| Existing KFL08 ear | 4.0 |
| Seat to nut top, including pitched transition | 6.2 |
| DIN 934 nut, fully traversed | 4.0 |
| Tip beyond nut | 0.6 |
| **Total** | **15.0** |

The uninterrupted solid land above the pitched roof is **4.537215 mm**, not the entire 6.2 mm. The circular clearance in the print is Ø6.0 to bring the corner-to-round transition under 45° while preserving that land. The unmodified Ø5 flange holes locate the fasteners. Keeping Ø5.4 in the print would require at least 1.919 mm of rise from the nominal nut corners, leaving only 4.281 mm of continuous land in this stack.

**Inspect the actual stack before loading.** Nominal penetration is not a guarantee of full-form thread length: screw-tip chamfers, the post tap lead, screw length tolerance, nut chamfers and printed seat errors reduce it. The M6 design has only 0.2 mm reserve above the 5.0 mm insertion target; the M5 tip has 0.1 mm reserve above 0.5 mm. Measure the actual screw lengths and printed heights. If the M6 insertion is under 5 mm, the M5 tip extends less than 0.5 mm past the nut or the bearing does not sit flat, do not force the joint or load the axis. The 5.2 mm aluminium engagement is under one nominal diameter; verify thread strength against the actual loads.

## Fit and load path

- **Column:** OCCT finds the plate (`id28`) holes at exactly (±15, ±15). The extrusion (`id30`) has Ø5.90 raw pilot centres at (±15.025, ±15.025), within about 0.000001 mm per coordinate. The printed Ø6.50 holes stay at **(±15.000, ±15.000)**. Following the pilots gives 0.03536 mm radial offset, leaving nominal radial margins of 0.21464 mm at the shank and 0.46464 mm at the head. All four heads have vertical access for a 5 mm hex key.
- **Threads:** Check each tap for sound threads and adequate depth. A smooth Ø5.9 bore does not demonstrate usable M6 threads. The NX post occurrence spans −150 to +150 mm; the assembly extends its end profile down to −300 mm without changing the top or source STEP.
- **Rail:** The 6709K302 spans X = 20–35, Y = ±7.5 and reaches Z = 153. The vault spans X = 18.5–36.5, Y = ±9, with spring at Z = 154.4 and crown at 164.3. The two front corners slope diagonally to preserve the counterbore walls. Main pitch is 1.1 mm rise per mm run and corner pitch is 1.05. The crown retains 4.1 mm of deck. OCCT measures **1.50 mm minimum distance** to the rail, with no flat bridge.
- **Structure:** The 51 mm wide deck is 18.4 mm thick, with twin 4.8 mm longitudinal ribs rising another 13 mm. They pass between the M6 rows and spread into the 32 × 50 mm bearing pad. No printed material extends below the column top. At X = 22 mm, the STEP section measures 902.82 mm² and the centroidal second moment about Y is **46,470.45 mm⁴**. A solid 51 × 6 mm strip gives 918 mm⁴. This compares section geometry, not assembled stiffness or load capacity. Layer adhesion, shell thickness, material modulus, creep and thread condition matter; no fatigue or structural load test was performed.
- **KFL08:** The imported `id27` is an unchanged solid translated **+0.05 mm X, +25.4 mm Z** from the original X = 60.95, Z = 156 seat. The flat footprint measures **27 × 47 mm** in X × Y. It has two Ø5 holes at (61, ±18) and a central Ø8 bore. The printed Ø14 centre relief gives 3 mm radial plastic clearance to the Ø8 screw. Of the 758.237789 mm² underside, 637.286472 mm² makes planar contact: **100% of the available area outside the three clearance openings**. Neither ear overhangs. The pad spans 50 mm along Y; check any different casting at the chamfered corners.
- **M5 capture:** Each 8.4 mm AF guide admits the nut from below and prevents rotation. A 1.9 mm high ruled roof transitions to the circular passage. Nut top Z = 175.2, bottom Z = 171.2; the M5 tip reaches 170.6. The nut seats on sloping shoulders, not a broad flat shelf. The guide is open underneath: support the nuts until threaded and catch them during service.
- **Screw:** The original `id24` has optimal bounds X = 57–65, Y = ±4, Z = −74.382 to +225.618. The KFL08 top is at 193.4, leaving 32.218 mm of exposed screw above. The nominal Ø8-on-Ø8 fit gives no guaranteed running allowance. Check the physical fit, straightness and locking method. Follow the bearing maker’s instructions and preserve provision for screw expansion; do not inadvertently fix both ends axially. The STEP does not resolve separate locking hardware or thread tolerances.

![Stepped XZ section through post bolts and screw, with rail, flange and M5 capture details](Section.png)

## Print and install

1. Use the STL in millimetres at 100%, flat column face on the bed, ribs up. No supports or raft. Use a 0.4 mm nozzle, 0.2 mm layers, 5–6 walls, at least 6 solid top and bottom layers, and 45–60% infill. Use dense local infill around the bolt stations, webs and bearing pad. The outer footprint and round first-layer entries have 0.32 mm elephant-foot relief. Check the nut guide mouths for first-layer squeeze.
2. Use a clean, level bed. Follow filament-specific temperature and cooling guidance. Check the slice at both nut roofs and the rail crown. Calibrate hole compensation first: M5 screws should pass freely and nuts should slide but not turn. Reject a warped seat. The geometric overhang screen does not guarantee fit or layer strength on every printer. Avoid heat with PLA+; inspect PETG for clamp relaxation.
3. Isolate power, support the moving axis and lower it for access. Mark the original bearing orientation, release its locking hardware as necessary, remove the KFL08 and remove the old plate. Inspect post taps, screw crests, bearing and washers. Verify that the flange fits freely and both narrow washers seat flat.
4. Slide the new mount down over the screw with the vault above the rail. Seat it squarely on the post. Start the four M6 × 10 screws **without washers** by hand. Leave them slightly loose for alignment; do not pull down a bowed part with the screws.
5. Slide the existing KFL08 onto the screw and seat the flange on the pad. Feed the M5 nuts up the guides from below with a small flat-ended tool. Hold each until its M5 × 15 screw and **one 0.2 mm shim** engage. Check the thread projection, flange seating and screw alignment.
6. Rotate the screw by hand, snug the M6 screws diagonally, then snug the M5 pair alternately. Use light preload appropriate to the plastic and sloping nut seats, not generic steel-joint torque tables. Restore the bearing’s intended locking arrangement. Check screw rotation, axial accommodation and free motion through the full stroke before powered use. Inspect after the first runs for settling, cracks or loose fasteners.
7. To service the KFL08, lower and support the carriage, release the bearing as required, catch the two nuts and remove the M5 pair. The four M6 screws remain installed.

## Verification and regeneration

| Check | Result |
|---|---|
| FreeCAD B-rep, STEP and reopened FCStd | `isValid()` true, 1 solid, `check(True)` clean; volume **103,787.680742 mm³** for each |
| Installed mount bounds | X −25.5…78, Y −25.5…25.5, Z 150…181.4; **103.5 × 51 × 31.4 mm** |
| Volume estimate | 103,812.856568 mm³ from pad / web areas, hole deductions and vault volume; within 0.03% |
| KFL08 reference | Valid, 1 solid, 4,911.276334 mm³; optimal X 47.5…74.5, Y ±23.5, Z 181.4…193.4 |
| Reopened STL | One connected closed mesh, 8,950 facets, 103,790.226562 mm³; minimum XYZ = 0, size 103.5 × 51 × 31.4 mm |
| Downward facets | **43.962044° maximum from vertical; 0 violations >45°** |

STEP and FCStd readbacks agree with the generated part within 0.001 mm³. STL deflection is 0.05 mm absolute linear and 0.1 rad angular. The support screen evaluates `asin(−normal.z)` for every downward triangle except those wholly on the bed.

| Interference check | Common volume (mm³) | Observation |
|---|---:|---|
| 4040 post | 0.000000 | Seat at Z = 150 |
| 6709K302 rail | 0.000000 | Vault margins above |
| 6709K12 carriage | 0.000000 | ≥1.939843 mm below the mounting plane |
| ZGantry | 0.000000 | ≥15.739843 mm below |
| T8 nut | 0.000000 | ≥52.239834 mm below |
| 97783A180 screw | 0.000000 | Coaxial KFL08 bore |
| Seated KFL08 vs mount | 0.000000 | Full available landing area supported |
| All 66 internal pairs including shims, bolt heads, shanks, nuts, housing and print | 0.000000 | Nominal mating envelopes |

`TRAVEL_Z[1] = +73.8 mm` was added to all three moving references. Lower poses down to −20 mm increase vertical clearance. The checks include Ø11 vertical head/driver gauges, solid annular floor and 3.1 mm radial wall gauges at each M6 station, plus Ø8.5 head access at each M5 station. Thread envelopes use Ø6 shanks above the post and Ø4.8 roots inside the raw pilots; M5 nuts use a nominal major-diameter bore. These represent engagement without treating uncut threads as interference. They are not thread-strength or torque simulations.

From this directory, with the portable FreeCAD runtime, its VTK/Pillow packages and Windows Segoe UI fonts:

```powershell
freecadcmd -c "import runpy; runpy.run_path('z_top_mount.py', run_name='__main__')"
freecadcmd -c "import runpy; runpy.run_path('render.py', run_name='__main__')"
ruff check z_top_mount.py render.py
basedpyright z_top_mount.py render.py
```

The top-level constants in `z_top_mount.py` drive the design. The generator reuses `../Z_Limit/z_limit.py` for AP242 positions and travel limits. The FreeCAD document opens with the printable solid; show `Hardware` and `UpperTravel` and their members for machine context. `render.py` reads the saved solids; the exploded view shortens and separates the machine references for clarity. The XZ section steps between the M6 row and the screw centreline.
