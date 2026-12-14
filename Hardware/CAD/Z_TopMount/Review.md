# Z top mount — original KFL08, one printed part

Keep the existing **KFL08 bearing** and **four M6 tapped post holes**. Replace only the original 6 mm top plate. The new part sits at Z = 150.00 mm and puts the KFL08 bore on the true screw axis, **X = 61.000, Y = 0.000 mm**. The flat flange seat is at Z = 181.40 mm. No inserts, new post holes or additional printed retainers are needed.

[Print STL](ZTopMount.stl) · [NX-coordinate STEP](ZTopMount.step) · [FreeCAD assembly](Z_TopMount.FCStd) · [Printed mount](Mount.png) · [Installed at upper travel](Assembly.png) · [Sections](Section.png)

![Exploded assembly with the retained KFL08, hardware and machine interfaces](Exploded.png)

## Bill of materials

| Qty | Item | Specification and use |
|---:|---|---|
| 1 | ZTopMount | One piece, PLA+ or PETG; print as exported |
| 1 | Existing KFL08 | Reuse `Z-Rod-Bearing.stp` hardware, Ø8 bore, 36 mm flange pitch, 4 mm ears |
| 4 | M6 × 1 × 30 socket-head cap screws | ISO 4762 / DIN 912; 5 mm hex key; reuse if under-head length and thread engagement match |
| 4 | M6 flat washers | DIN 125 A, 6.4 ID × 12 OD × 1.6 mm |
| 2 | M5 × 0.8 × 25 socket-head cap screws | ISO 4762 / DIN 912; 4 mm hex key; Ø8.5 × 5 mm heads |
| 2 | Narrow M5 flat washers | **5.3 ID × 8 OD × 1.0 mm** steel shim rings; check dimensions rather than substituting a standard wide washer |
| 2 | M5 × 0.8 regular hex nuts | DIN 934, 8 mm across flats × 4 mm thick, not locknuts |

Reuse the existing tapped 4040 extrusion, 6709K302 rail and T8 screw. **Check screw lengths** before reusing fasteners from the thin plate. The printed plate stack is thicker; M6 specifies the thread, not the required length.

### Why the narrow washers matter

The KFL08 has an R1 casting fillet next to each bolt. At the modelled ear face, OCCT finds overlap of **0.490053 mm³** for a concentric Ø10 washer, **0.036037 mm³** for Ø9 and **0.003051 mm³** for Ø8.5. An Ø8 × 1 washer clears it, and raises the Ø8.5 head above the fillet. The Ø8 washer is nominally tangent to the start of the fillet: centre it carefully, verify both washers lie flat on the actual casting and do not force a tilted washer down. The physical bearing may differ from the reference, especially near the fillets, locking screws and collar.

## Fit and load path

- **Column:** OCCT finds the plate (`id28`) holes at exactly (±15, ±15). The extrusion (`id30`) has Ø5.90 raw pilot centres at (±15.025, ±15.025), within about 0.000001 mm per coordinate. The printed Ø6.50 holes stay at **(±15.000, ±15.000)**. A nominal Ø6 shank following a pilot is offset by 0.03536 mm radially, leaving 0.21464 mm nominal minimum radial clearance. A Ø12 washer still has 0.465 mm radial margin on its Ø13 land. Straight access from above remains clear at all four M6 stations.
- **Threads:** The raw model does not show tap depth or thread quality. The 18.4 mm deck and 1.6 mm washer use 20 mm of a 30 mm screw, leaving **10 mm engagement**. Check each physical tap for sound threads and bottom clearance beyond this depth. A smooth Ø5.9 bore does not demonstrate usable M6 threads. The NX post occurrence spans −150 to +150 mm; the assembly extends its end profile down to −300 mm, leaving the top and source STEP unchanged.
- **Rail:** The 6709K302 spans X = 20–35, Y = ±7.5 and reaches Z = 153. The open-bottom vault spans X = 18.5–36.5, Y = ±9, with spring at Z = 154.4 and crown at 164.3. This gives **1.5 mm on each X and Y side and at least 1.4 mm above** at the spring. Each roof face rises 1.1 mm per mm of run, leaving 4.1 mm of deck at the crown. There is no horizontal bridge.
- **Structure:** The 51 mm wide deck is 18.4 mm thick, with twin 4.8 mm longitudinal ribs rising a further 13 mm. They pass between the M6 rows, spread into the 32 × 50 mm chamfered bearing pad, and end flush with its upper face. No printed material extends below the column top. At X = 22 mm through the vault, the STEP cross-section measures 894.79 mm² and its centroidal second moment about Y is **46,452.50 mm⁴**. A solid 51 × 6 mm rectangular strip gives 918 mm⁴. This is a section comparison, not an assembled stiffness or load rating. Layer adhesion, shell thickness, material modulus, creep, actual forces and thread condition matter; no fatigue or structural load test was performed.
- **KFL08:** The imported `id27` is an unchanged single solid translated **+0.05 mm X, +25.4 mm Z** from the original X = 60.95, Z = 156 seat. The exact flat footprint measures **27 × 47 mm** in X × Y rather than the often-quoted 27 × 48 mm nominal envelope. It has two Ø5 holes at (61, ±18) and a central Ø8 bore. The printed pad has Ø5.4 circular passages and a Ø14 centre relief, leaving 3 mm radial plastic clearance to the Ø8 screw. The flange is entirely within the pad, with no unsupported ears. Of its 758.237789 mm² underside, 648.030719 mm² makes planar contact: **100% of the available area outside the three relief openings**. The remaining 110.207070 mm² is exactly the clearance annuli, not unsupported perimeter. The pad spans 50 mm along Y, allowing for a nominal 48 mm long flange; confirm any different casting against the chamfered corners.
- **M5 capture:** Each 8.4 mm AF guide admits the nut from below and retains it against rotation. A 2.6 mm high ruled roof transitions from the hexagon to a round Ø5.4 passage. Nut top Z = 166.4, bottom Z = 162.4; the M5 tip reaches 161.4, giving 1 mm past the nominal nut while staying above the underside. The nut seats on sloping shoulders, not a broad flat shelf. Nut chamfers and plastic bedding change seating height. The guide is open underneath: support the nuts until threaded and catch them during service.
- **Screw:** The original `id24` has optimal bounds X = 57–65, Y = ±4, Z = −74.382 to +225.618. The KFL08 top is at 193.4, leaving 32.218 mm of exposed screw above. The nominal Ø8-on-Ø8 fit gives no guaranteed running allowance. Check the physical fit, straightness and locking method. Follow the bearing maker’s instructions and preserve provision for screw expansion; do not inadvertently fix both ends axially. The STEP does not resolve separate locking hardware or thread tolerances.

![Stepped XZ section through post bolts and screw, with rail, flange and M5 capture details](Section.png)

## Print and install

1. Use the STL in millimetres at 100%, flat column face on the bed, ribs up. No supports or raft. Use a 0.4 mm nozzle, 0.2 mm layers, 5–6 walls, at least 6 solid top and bottom layers, and 45–60% infill. Use dense local infill around the bolt stations, webs and bearing pad. The outer footprint and round first-layer entries have 0.32 mm elephant-foot relief. Check the nut guide mouths for first-layer squeeze.
2. Use a clean, level bed. Follow filament-specific temperature and cooling guidance. Check the slice at both nut roofs and the rail crown. Calibrate hole compensation first: M5 screws should pass freely and nuts should slide but not turn. Reject a warped seat. The geometric overhang screen does not guarantee fit or layer strength on every printer. Avoid heat with PLA+; inspect PETG for clamp relaxation.
3. Isolate power, support the moving axis and lower it for access. Mark the original bearing orientation, release its locking hardware as necessary, remove the KFL08 and remove the old plate. Inspect post taps, screw crests, bearing and washers. Verify that the flange fits freely and both narrow washers seat flat.
4. Slide the new mount down over the screw with the vault above the rail. Seat it squarely on the post. Start the four M6 screws with their washers by hand. Leave them slightly loose for alignment; do not pull down a bowed part with the screws.
5. Slide the existing KFL08 onto the screw and seat the flange on the pad. Feed the M5 nuts up the two guides from below with a small flat-ended tool. Hold each until its M5 screw and narrow washer engage. Check that the flange is fully seated and the T8 screw is not being bent sideways.
6. Rotate the screw by hand, snug the M6 screws diagonally, then snug the M5 pair alternately. Use light preload appropriate to the plastic and sloping nut seats, not generic steel-joint torque tables. Restore the bearing’s intended locking arrangement. Check screw rotation, axial accommodation and free motion through the full stroke before powered use. Inspect after the first runs for settling, cracks or loose fasteners.
7. To service the KFL08, lower and support the carriage, release the bearing as required, catch the two nuts and remove the M5 pair. The four M6 screws remain installed.

## Verification and regeneration

| Check | Result |
|---|---|
| FreeCAD B-rep, STEP and reopened FCStd | `isValid()` true, 1 solid, `check(True)` clean; volume **107,772.128469 mm³** for each |
| Installed mount bounds | X −25.5…78, Y −25.5…25.5, Z 150…181.4; **103.5 × 51 × 31.4 mm** |
| Analytical volume estimate | 107,799.882413 mm³ before detailed edge and roof corrections; within 0.03% |
| KFL08 reference | Valid, 1 solid, 4,911.276334 mm³; optimal X 47.5…74.5, Y ±23.5, Z 181.4…193.4 |
| Reopened STL | One connected closed mesh, 6,904 facets, 107,775.718750 mm³; minimum XYZ = 0, size 103.5 × 51 × 31.4 mm |
| Downward facets | **43.020742° maximum from vertical; 0 violations >45°** |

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
| All 120 internal pairs including washers, bolt heads, shanks, nuts, housing and print | 0.000000 | Nominal mating envelopes |

`TRAVEL_Z[1] = +73.8 mm` was added to all three moving references. Any lower pose down to −20 mm increases vertical clearance. The checks include Ø13 vertical tool/washer gauges at the M6 stations and Ø8.5 head access at the M5 stations. Thread envelopes use Ø6 shanks above the post and Ø4.8 roots inside the raw pilots; M5 nuts use a nominal major-diameter bore. These represent engagement without treating uncut threads as interference. They are not thread-strength or torque simulations.

From this directory, with the portable FreeCAD runtime, its VTK/Pillow packages and Windows Segoe UI fonts:

```powershell
freecadcmd -c "import runpy; runpy.run_path('z_top_mount.py', run_name='__main__')"
freecadcmd -c "import runpy; runpy.run_path('render.py', run_name='__main__')"
ruff check z_top_mount.py render.py
basedpyright z_top_mount.py render.py
```

The top-level constants in `z_top_mount.py` drive the design. The generator reuses `../Z_Limit/z_limit.py` for AP242 positions and travel limits. The FreeCAD document opens with the printable solid; show `Hardware` and `UpperTravel` and their members for machine context. `render.py` reads the saved solids; the exploded view shortens and separates the machine references for clarity. The XZ section steps between the M6 row and the screw centreline.
