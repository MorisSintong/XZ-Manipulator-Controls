# Z motor saddle · LE-8-4040W

**Use `Z_StepperMount.step` at the NX origin, or print `Z_StepperMount.stl` as supplied.** The mounting face is at Z = −90.564 mm. The STEP and FCStd are in machine coordinates; the STL is deliberately upside down. All dimensions below are millimetres unless noted.

**Assembly hold point:** the saddle clears each imported component. The supplied drive parts do **not** all clear each other. Before machining or printing for service, verify the actual shaft lengths, coupling engagement, motor threads and rear encoder recess against the hardware. The saddle does not move any of those datums to mask a collision. See [stock conflicts](#stock-conflicts).

[Isolated part](Mount.png) · [Installed views](Assembly.png) · [XZ section](Section.png) · [Exploded layout](Exploded.png)

## Why replace the original

The AP242 occurrence `id11` of `Z-StepperMount.stp` has a 3 mm roof, Ø24 centre opening and four Ø4.31 holes. The side ears are only 3.2 thick with a Ø8 × 2 recess, leaving 1.2 at each Ø4 fixing. Both fixings lie at the same Z = −113.064. There is no vertically spaced fastener couple to resist pitching at that interface. The STEP volume is 20,229.537 mm³. Extending the tower below the motor removes the opportunity for support from the table; it does **not** increase the horizontal lever arm of the motor.

The replacement uses an 8 mm deck, two 14 mm cheeks and continuous triangular webs 11.5 mm thick beside the motor. The deck extends to X = 85 and the sloping web runs back from Z = −97.564 to a knee at X = 33, Z = −144. Each side has two clamps at Z = −96 and −188. The 92 mm pitch converts a pitching moment into separated reactions. For example, a vertical load *F* at X = 61 gives 61*F* N·mm about the side bolt line (for *F* in N), or an idealized total horizontal couple force of 61*F*/92 before accounting for the heel, friction and compliance. For equal width and modulus the solid deck strip has (8/3)³ ≈ 19 times the original local bending inertia. Neither number is an assembly stiffness or load rating.

A **fifth M5 on +X** passes through the 9 mm lower crosspiece at Z = −188. It provides direct compressive bearing on the column under downward thrust and ties the cheeks together. The V starts at −151, 4 below the rail end, and closes at −173 without a horizontal print bridge. The crosspiece ends at X = 29 and its fitted bolt head at X = 35. The entire X ≥ 36 housing removal corridor remains open. This is a real constraint on height adjustment: the crosspiece must stay below the rail. It is not a freely sliding mount through the rail or a snap-on clamp. No comparative FEM, physical deflection, fatigue, thermal or creep test was performed.

## Interfaces and fit

| Interface | Measured reference and design response |
|---|---|
| Tower | The end face of `id30` is re-extruded unscaled to Z = −300…+150. One longitudinal slot per face, centre pitch 40 between opposite faces, 90° around the section, no vertical pitch. The nominal series-8 throat is **8.30** wide, not 8.00. The outer rebate is 11.10 wide × 1.40 deep; the 8.30 neck runs to depth 5.60. Nut bearing lands are at ±14.40; the central cavity floor is at ±7.50 (12.50 depth). |
| Keys | Each side has a 7.80 × 3.40 tongue from Z = −107 to −177, 0.60 tip bevels and ramped ends. Nominal lateral play 0.25 per side. The keys align the cheeks to the slots; they **do not** prevent vertical slip. The 40.00 inside span and heel are clamping datums. Check the cooled print against the actual post; do not force it over burrs. |
| Motor | Shaft, pilot, coupling and leadscrew centres X = 61.000, Y = 0.000. The motor boss measures Ø21.970 with a root transition to Ø22.986. The new Ø22.300 register has a 0.70 × 45° root relief at the motor seat (0.330 nominal diametral FDM clearance so no sanding/reaming is needed). Four Ø3.60 through holes at X = 45.5 / 76.5, Y = ±15.5, **31 × 31** pitch. No shims are designed in. |
| Rail and block | The 6709K302 file says 280 in its name but the occurrence spans **300**, X = 20…35, Y = ±7.5, Z = −147…153. The deck starts at X = 37.5, leaving 2.5. The full carriage envelope X = 24.7…48, Y = ±17 is swept from the `Z_Limit` travel offsets of −20 to +73.8; at the low end the block spans Z = −7.83984…54.2602. |
| Coupling | Ø19.05, Z = −83.532…−57.624. Its bottom enters the Ø22.3 bore by 0.968; radial gap 1.625. A Ø3 tool corridor from −Y to each clamp axis at (X,Z) = (55.9,−80.382) and (66.1,−60.774) clears the saddle and fasteners. Use a straight key. The deck top is at −82.564. |
| Motor and encoder | Body Y = ±21.2 against inner web faces at ±22.5; 1.3 per side. The housing spans X = 36…86, Y = ±29.5 and Z = −158…−147. The lower clamp leaves 1.0 to the full vertical removal box, not just to the shaped housing. Route the lead down and toward +X, clear of the heel; check plug and bend radius on the actual loom. |
| Limit sensor | The existing `Z_Limit` assembly at its lowest axis position −55 extends down to −81, leaving 1.564 over the deck. The M3 heads rise above the deck but miss that assembly. Higher sensor settings move the station away. |

## Hardware for one saddle

| Qty | Item | Fit requirement |
|---:|---|---|
| 1 | PLA/PLA+ saddle | One piece, no supports, no inserts. |
| 4 | M5 × 25 socket-head cap screws | Two per side, Ø8.5 × 5 head, 4 mm hex. |
| 1 | M5 × 20 socket-head cap screw | +X lower heel, same head. Do not substitute a taller stack. |
| 5 | M5 flat washers | Ø10 × 1.0. |
| 5 | M5 series-8 end-loading sliding nuts | Flat 13 across × 15 along × 5 thick; no protruding neck. Nominal 4.4 thread engagement at all five stations. |
| 4 | M3 × 12 socket-head cap screws | 2.5 mm hex, 3.5 nominal entry into the flange after the deck and washer. Verify actual motor thread and permissible depth first. |
| 4 | M3 flat washers | Ø7 × 0.5. |

Reuse the motor, drive, encoder, limit station and their existing fasteners. The hardware shapes in the views model clearance and seating, not screw threads. M5 nut position and screw length are coupled: the tips finish 10 from the post centre, 0.6 short of the back of the nominal nut. Recheck this if using different washers or nuts.

## Print and installation

1. Use the supplied STL without auto-orientation, 0.4 nozzle, 0.2 layers, dry PLA or PLA+, supports **off**. Start with 6–8 walls, 8 solid top and bottom layers and 45–60% gyroid; use local solid infill at the clamps and deck. Use calibrated extrusion and the filament maker's temperature range. Add an outside brim only if needed for warping. Keep it out of the pilot.
2. The deck top and both long arms share the bed. Print +Z is machine −Z, so deck bending fibres and M5 clamp axes lie in the layer plane. M3 heads clamp through the stack in compression. The inverted V, tangent teardrops, 0.35 perimeter relief and key ramps grow at a rise/run of 1.10 or steeper. There is no flat bridge across the post. Diagonal web shear and reversing thrust still load layer bonds; do not treat PLA as isotropic or tighten to metal-joint torque.
3. Check the register, hole centres, fork span, key width, flatness and squareness after cooling. Remove burrs only; bring a tight pilot to size with a controlled concentric finishing operation. If the seating faces rock, the keys bind or the axis is off, correct the print rather than drawing it in with screws.
4. Isolate power and support the moving axis. Expose the lower end of the post **before** attaching the base. Feed the upper two side nuts first and retain them at −96. Slide the empty saddle upward from the bottom with both keys engaged. Do not try to spring the cheeks open. Feed the two remaining side nuts and the front nut from below, stopping at −188. Align to the original flange Z, start all five screws with washers, seat the heel and snug opposite pairs progressively. Do not crush the polymer.
5. Once the stock conflicts below are resolved on the physical machine, offer the motor upward from below without its encoder. Seat the boss fully, then tighten the four M3s from above in a cross pattern. Fit the coupling per its engagement instructions, with the clamp sockets accessible from −Y. Fit the rear magnet, board and housing from below and secure the cable away from the carriage and rotating parts.
6. With the axis supported, check free rotation, shaft separation, runout, sensor gap and full hand travel before powering. Witness-mark the saddle, check vertical slip and deck deflection under the actual thrust, then recheck after heat soak. If the motor heats the seat toward the filament's softening range or the mount creeps, stop and reassess the material and structure. A geometric pass is not a rated-load proof.

## Verification record

FreeCAD 26.3 headless, OCCT B-rep checks and explicit `MeshPart` tessellation. `Z_StepperMount.FCStd` stores the single generated saddle; change the top-level driving constants in `z_stepper_mount.py` and regenerate rather than editing generated faces. The two scripts reuse the read-only `Z_Limit/z_limit.py` AP242 occurrence reader and travel policy. Run from this directory with the FreeCAD command-line environment (including its bundled VTK):

```sh
freecadcmd -c 'import runpy; runpy.run_path("z_stepper_mount.py", run_name="__main__")'
freecadcmd -c 'import runpy; runpy.run_path("render.py", run_name="__main__")'
ruff check z_stepper_mount.py render.py
basedpyright z_stepper_mount.py render.py
```

| Check | Result |
|---|---|
| Generated saddle and STEP readback | Non-null, `isValid() = True`, `check(True)` clean, 1 solid, X [−16,85], Y [−34,34], Z [−201,−82.564]; 101 × 68 × 118.436. Volume **229,707.834796 mm³**; gross analytic stock 236,402.805 mm³ before hole and edge deductions. Register and four mounting cylinders checked by centre and radius. |
| FCStd reopened | `isValid() = True`, `check(True)` clean, 1 solid; same machine bounds, hole centres and 229,707.834796 mm³ volume. |
| STL readback | 0.05 linear deflection / 0.1 rad angular deflection. 1 closed component, 7,176 triangles, 229,709.796875 mm³. Bed bounds (0,0,0) to (101,68,118.436) within 0.0001. Of downward facets not on the bed, maximum angle from vertical **42.886374°**, **0** over 45°. |
| Fastener margins | Deck perimeter ligament to nearest M3 ≥ 5.50 even subtracting 0.35 at both perimeter and bore entry. M5 edge margin ≥ 8.83 even using the teardrop apex. Both exceed 3.5. The two web walls are each 11.5. |
| Motion and removal | Including fasteners: 71.224157 minimum to the swept carriage box, 1.000000 minimum to the downward encoder removal box. |
| Python checks | Explicit file paths: Ruff passed. Basedpyright reported 0 errors and 605 warnings (dynamic FreeCAD/VTK bindings, incomplete annotations and unused call results). |

The following are **saddle versus reference** intersections. `clear()` uses bounding-box rejection when separated, otherwise absolute OCCT common volume; rejection threshold 0.001 mm³. The checks also cover the five clamp assemblies against the post, the motor hardware against the saddle and coupling, and pairwise hardware envelopes.

| Component | Common volume, mm³ |
|---|---:|
| Extended 450 mm LE-8-4040W | 0.000000 |
| 6709K302 | 0.000000 |
| 6709K12 at lower travel | 0.000000 |
| 6627T92 | 0.000000 |
| Encoder-Housing-z | 0.000000 |
| AS5600 board | 0.000000 |
| Magnet | 0.000000 |
| 2764K135 | 0.000000 |
| 97783A180 | 0.000000 |
| Z_Limit at lowest adjustment | 0.000000 |

### Stock conflicts

Separate one-time OCCT `common()` measurements on **unmodified FullAsm occurrences**, not the replacement, found these intersections. They are not assertions of a collision-free drive train. The renderer preserves their NX placements. The full-height view shows the extended post; the adjacent detail is enlarged. The section cuts just behind Y = 0. The exploded layout shortens the tower and rail for display only and omits the long screw, carriage and sensor for clarity.

| Existing pair | Common volume, mm³ | Action before use |
|---|---:|---|
| Motor / leadscrew | 180.56221 | Shaft end −64.532 versus screw start −74.382: 9.850 axial overlap. Verify actual shaft lengths and the coupling manufacturer's engagement and end-gap limits. These solids cannot both occupy the imported position as drawn. |
| Motor / housing | 78.78647 | Verify the rear cap, locating features and housing relief. |
| Motor / AS5600 | 2.75695 | Confirm board stand-off and magnet gap. |
| Coupling / screw | 0.01440 | Check actual bore and screw-end fit; do not infer clearance from the nominal thread representation. |
| Coupling / motor | 0.00000 | No imported common volume for this pair. |

The original references were not modified. A nominally coaxial CAD mount cannot resolve incompatible stock lengths, guarantee a precision printed fit, or establish allowable axial thrust without physical measurements.
