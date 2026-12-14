# Z top mount — 608ZZ floating-end support

The ribbed body sits at **Z = 150.00 mm**. The bearing axis is **X = 61.000, Y = 0.000 mm**. The cap retains the outer ring; the screw must slide axially through the inner ring. Do not fit a collar, adhesive or axial stop here. The motor end must provide the screw’s axial restraint.

[Exploded assembly](Exploded.png) · [Printed parts](Mount.png) · [Cross sections](Section.png) · [Installed at upper travel](Assembly.png)

![Exploded view with screw, washer, bearing and nut positions](Exploded.png)

## Parts and hardware

| Qty | Item | Specification / use |
|---:|---|---|
| 1 | [ZTopBody](ZTopBody.stl) | PLA+ or PETG, upright; [STEP in NX coordinates](ZTopBody.step) |
| 1 | [ZTopCap](ZTopCap.stl) | Same material, broad top face on bed; [STEP in NX coordinates](ZTopCap.step) |
| 1 | 608ZZ | 8 × 22 × 7 mm, steel shields both sides; check actual ring and shield geometry before fitting |
| 4 | M6 × 1 × 30 socket-head cap screws | ISO 4762 / DIN 912; 5 mm hex key; under-head length 30 mm |
| 4 | M6 flat washers | DIN 125 A, 6.4 ID × 12 OD × 1.6 mm |
| 2 | M3 × 0.5 × 20 socket-head cap screws | ISO 4762 / DIN 912; 2.5 mm hex key |
| 2 | M3 flat washers | DIN 125 A, 3.2 ID × 7 OD × 0.5 mm, under heads |
| 2 | M3 × 0.5 hex nuts | DIN 934 regular, 5.5 mm across flats × 2.4 mm thick; not locknuts |

Reuse the tapped 4040 post, rail and T8 screw. Remove the original top plate and flanged bearing; no inserts, lower retainer or new post holes are required.

## Interface findings

- **Measured discrepancy:** the original 6 mm plate (`id28`) has Ø5.90 holes centred exactly at (±15, ±15). OCCT finds the post’s raw Ø5.90 pilot centres at (±15.025, ±15.025), within about 0.000001 mm per coordinate. The printed pattern stays at **(±15.000, ±15.000)** as requested. A nominal Ø6 shank following a pilot is displaced radially by 0.03536 mm, leaving about **0.21464 mm** nominal radial clearance in Ø6.50. The Ø13 flat land leaves 0.465 mm minimum radial margin around an offset Ø12 washer. This is not a measurement of the physical taps.
- The NX post occurrence spans −150 to +150 mm. The assembly reproduces its end profile down to **−300 mm**, without moving the top or changing the source STEP. The profile does not specify tap depth or thread quality. **Before use, check all four real M6 threads:** the stack consumes 18.4 + 1.6 = 20 mm, leaving 10 mm engagement. Require usable thread and bottom clearance beyond that. A smooth Ø5.9 bore is not evidence of a sound M6 thread; verify thread retention in the actual extrusion before loading it.
- The original bearing (`id27`) centres at X = 60.95 mm. The replacement centres on the screw (`id24`), not that bearing. The screw’s optimal bounds are X = 57–65, Y = −4 to +4 and Z = −74.382 to +225.618 mm. Nominal Ø8 on Ø8 gives **no guaranteed running allowance**. Measure over the crests and trial-slide the bearing along the working length. Reject a binding or excessively loose fit; do not drive it over the threads or clamp the inner ring to compensate. A properly fitted smooth journal is preferable for sustained high speed or load.
- The 6709K302 rail ends at Z = 153. The body has an open-bottom vault X = 18.5–36.5, Y = ±9.0, spring Z = 154.4, peak Z = 164.3. Relative to the rail’s X = 20–35, Y = ±7.5 envelope, margins are **1.50 mm at each X end, 1.50 mm each side, and at least 1.40 mm vertically** even at the spring. The roof rises 1.1 mm per mm of run; there is no horizontal ceiling. The minimum deck above the peak is 4.1 mm.

## Load path and bearing stack

The deck is 18.4 mm thick. Two 4.8 mm wide longitudinal webs rise another 13 mm and spread into the 30 × 46 mm cartridge. They pass between the M6 rows, preserving straight top access. The 47 mm wide deck and chamfered pad overhang the 40 mm post to provide full washer lands. All printed material is at or above the top face.

A transverse OCCT section at X = 22 mm through the vault has area 821.19 mm² and centroidal second moment about Y of **43,673 mm⁴**. A solid 47 × 6 mm rectangular strip has 846 mm⁴. This compares section geometry only, not assembled stiffness: polymer modulus, shell/infill layout, layer adhesion, thread condition, creep and actual loads matter. No load rating, stress analysis or fatigue life is inferred.

![Stepped XZ section and local rail, bearing and nut sections](Section.png)

- Ø22.20 seat minus Ø22 bearing gives 0.20 mm diametral allowance. Seat floor Z = 173.9; outer ring top Z = 180.9; body rim Z = 181.4. A Ø12 passage on each side gives 2 mm radial clearance to the screw. Recesses keep the inner race and shield faces off the plastic.
- The cap’s stepped lip projects 0.60 mm. Its Ø17 inner step is relieved, leaving **Ø19.6–21.6 mm** as the actual contact band, inside the Ø17–22 annulus. The lower shoulder contacts Ø19.6–22. Verify that both bands sit on metal outer ring, not a shield or edge chamfer, for the particular bearing. The model uses nominal concentric inner/outer ring and recessed shield envelopes, not internal rolling elements.
- Nominal take-up is **7.00 + 0.60 − 7.50 = 0.10 mm**. The model shows first contact: the cap underside is at Z = 181.5, 0.10 mm above the rim. Tightening takes up the gap elastically at the ears; it must not compress the bearing by 0.10 mm. The free-state solids do not overlap. Actual clamping depends on measured bearing width and printed heights. Check for rocking and free rotation; do not force the gap closed.
- The two M3 stations are X = 61, Y = ±17.5 mm. Each upward-entry 5.9 mm AF guide narrows on six sloping shoulders into a 3.5 mm AF screw passage. The cap holes are Ø3.5. The nut is rotationally trapped and retained by the screw, not latched when the screw is absent. Its nominal top is Z = 170.4, bottom 168.0; the screw tip reaches Z = 167.0. The sloping seat bears initially around the nut perimeter, not across a flat shelf. Use light, even preload; real chamfers and plastic bedding change seating height. Inspect for pull-through and creep.

## Printing and fitting

1. Use the supplied STLs **as oriented**, millimetres, 100% scale. Body underside down; cap outer face down with the lip up. Both have 0.32 mm radial first-layer relief. Disable supports and rafts. Keep outer perimeters accurate and the bed clean and flat.
2. Use a 0.4 mm nozzle, 0.2 mm nominal layers, 5–6 walls, at least 6 solid top/bottom layers and 45–60% infill. Use solid local infill around screws, ribs and bearing seats; print the cap solid. Inspect the slicer preview for continuous lip paths (two 0.5 mm lines or variable widths) and nut shoulders. Follow the filament maker’s temperature and cooling recommendations. Keep PLA+ away from heat; check PETG for clamp relaxation.
3. **Resolve the half-layer seat:** from the body bed the recessed floor is at 23.5 mm and the bearing shoulder at 23.9 mm. Use local 0.1 mm layers around 23.4–24.0 mm so the shoulder is not rounded by 0.1 mm. The body rim is 31.4 mm; the inverted cap’s lip finishes at 5.6 mm. Verify the sliced planes. A fixed 0.2 mm layer grid cannot guarantee the nominal pinch.
4. Calibrate hole compensation with a same-material test before committing to the full body. Target a 22.20 mm finished pocket, slip fit without sanding, clean Ø6.5 holes, and sliding but non-rotating nuts. Check warp against a straightedge. A geometric screen cannot guarantee printer tolerances or freedom from stringing.

## Assembly and service

1. Isolate power, support the moving axis and lower it for access. Remove the old support. Check the column end for burrs and use the thread and bearing fit checks above.
2. Slide the body over the screw, centre the vault over the rail, and seat it on the post. Start all M6 screws and washers by hand. Do not use the screws to pull down a warped part or bend the leadscrew.
3. Slip the 608ZZ down the screw into the pocket, seating it by the outer ring. Align the body to the relaxed screw, rotate by hand and snug the M6 screws diagonally in small increments. Check that the post face is fully seated and the screw rotates without side load.
4. Place the cap lip down. Feed each M3 nut up its guide from below with a small flat-ended tool. Hold it until the corresponding screw and washer have engaged. Tighten alternately just enough to remove outer-ring movement. Do not use steel-joint torque tables on the printed shoulders.
5. Confirm free rotation and axial slip, then hand-traverse the full stroke. Verify clearance at the actual upper stop before powered operation. Check for loosening, rubbing or settling after the first runs. For bearing service, lower the carriage, catch the nuts from below, remove only the two M3 screws and lift the cap and bearing off the screw. The four post screws stay in place.

## Reproduction and inspection

From this directory, with the portable FreeCAD runtime, its VTK/Pillow packages and Windows Segoe UI fonts:

```powershell
freecadcmd -c "import runpy; runpy.run_path('z_top_mount.py', run_name='__main__')"
freecadcmd -c "import runpy; runpy.run_path('render.py', run_name='__main__')"
ruff check z_top_mount.py render.py
basedpyright z_top_mount.py render.py
```

Edit the top-level dimensions in `z_top_mount.py` and regenerate. The [FreeCAD document](Z_TopMount.FCStd) contains separate body and cap solids in machine coordinates; show the hidden `Hardware` and `UpperTravel` groups for context. The generator reuses `../Z_Limit/z_limit.py` for AP242 placement and travel limits. The renderer reads the saved solids. The exploded view shortens and displaces the column, rail and screw for visibility; the XZ section steps between the front fastener row and the screw centreline.

| Model / STEP / reopened FCStd | Size X × Y × Z (mm) | Volume (mm³) | `isValid()` / solids / BOP check |
|---|---|---:|---|
| ZTopBody | 100.5 × 47 × 31.4 | 95,260.028444 | True / 1 / clean |
| ZTopCap | 28 × 45 × 5.6 | 5,041.477659 | True / 1 / clean |

Analytical volume estimates before detailed edge breaks and transition corrections: 95,320.75 and 5,052.08 mm³. Both are within 0.3%. STEP and FCStd readbacks agree with source B-reps within 0.001 mm³.

| Reopened STL | Facets | Volume (mm³) | Max downward angle from vertical | >45° |
|---|---:|---:|---:|---:|
| ZTopBody | 5,680 | 95,263.062500 | 43.020742° | 0 |
| ZTopCap | 4,340 | 5,041.749512 | 42.919998° | 0 |

Both STLs are single connected closed meshes, with minimum Z = 0. Tessellation uses 0.05 mm absolute linear deflection and 0.1 rad angular deflection. The screen evaluates every downward facet except triangles wholly on the bed, using `asin(−normal.z)`.

| Installed mount, hardware and bearing against | Common volume (mm³) | Clearance observation |
|---|---:|---|
| 4040 post | 0.000000 | Planar contact at Z = 150 |
| 6709K302 rail | 0.000000 | Vault margins above |
| 6709K12 carriage | 0.000000 | ≥1.939843 mm below body |
| ZGantry | 0.000000 | ≥15.739843 mm below body |
| T8 nut | 0.000000 | ≥52.239834 mm below body |
| 97783A180 screw | 0.000000 | Nominal crest contact at bearing ID |
| 171 internal pairs, including fasteners, races and both prints | 0.000000 | First-contact assembly; no elastic strain modelled |

Upper travel is `TRAVEL_Z[1] = +73.8 mm` added to each movable reference. The lower endpoint is −20 mm, so every lower pose increases vertical separation. The model checks an unobstructed Ø13 vertical gauge over every full washer land, a Ø7 gauge over each cap station, and screw passage through each nut guide. Thread engagement is not solid interference: M6 envelopes use full Ø6 above the post and a Ø4.8 thread-root representation inside the raw pilots; the M3 nut uses a nominal major-diameter mating bore. Neither the NX pilot nor the drawn root is a simulated tapped thread. The zeroes apply to these defined envelopes, not to overlapping uncut thread-major cylinders.
