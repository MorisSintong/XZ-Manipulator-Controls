# X carriage v2 · rigid GT2 drive and continuous θ vacuum head

[FreeCAD assembly](X_Carriage.FCStd) · [Carriage](Carriage.png) · [Section](Section.png) · [Exploded](Exploded.png) · [Installed](Assembly.png) · [Generator](x_carriage.py)

**Build status: verified nominal CAD, not a tested rotary union.** The cut belt ends now share a single fixed rack. There is no sliding tensioner or spring on the carriage; use the existing far-end idler. The stationary manifold feeds one continuous rotating spindle through a lubricated radial seal. No hose crosses a rotating joint. The motor and tool axes are parallel and the gears remain 1:1. The ratio needs no firmware change, **but the tool centre has moved**: recalibrate pickup coordinates, camera offset, working height, θ zero and travel limits before automatic operation.

**No pipe threads in plastic.** A captive brass nut takes the Festo male plug directly. A second captive nut and a double-male brass nipple connect the stationary PCF. Verify thread form and hardware dimensions before printing; the nominal “1/8” size alone does not identify the fitting.

![Cut through both drive axes. Cyan is a bore witness. Red shows the two static face rings and the rotary O-ring.](Section.png)

## Print set

Print in the supplied STL orientations at 1:1. Dimensions are stock bounding boxes in assembly axes (mm), before tapping, thread cutting or heat setting. STEP shares the original `X-Carriage.stp` part datum; the assembly uses the transformed NX occurrence. Two parts are repeated: the second clamp goes +24 along Y, and the other bearing cup is flipped so both pockets face out.

| STL · STEP | Qty | X × Y × Z | Solid mm³ | STL facets | STL mm³ | Bed face |
|---|---:|---|---:|---:|---:|---|
| [Carriage](Carriage.stl) · [STEP](Carriage.step) | 1 | 45 × 70 × 37.7 | 33429.129 | 8204 | 33430.457 | Deck down |
| [Rack](Rack.stl) · [STEP](Rack.step) | 1 | 42.4 × 40 × 6 | 8972.370 | 3284 | 8972.471 | Teeth up |
| [Clamp](Clamp.stl) · [STEP](Clamp.step) | 2 | 22 × 16 × 7.7 | 1927.309 | 1044 | 1927.347 | Flat outer face down |
| [BearingCup](BearingCup.stl) · [STEP](BearingCup.step) | 2 | 32.4 × 30 × 10 | 4117.633 | 4824 | 4116.859 | Pocket up |
| [CollarCover](CollarCover.stl) · [STEP](CollarCover.step) | 1 | 32.4 × 30 × 14.2 | 7616.992 | 5328 | 7615.826 | Large opening down |
| [Gland](Gland.stl) · [STEP](Gland.step) | 1 | 32.4 × 30 × 2.6 | 1703.620 | 4320 | 1703.154 | Flat |
| [Manifold](Manifold.stl) · [STEP](Manifold.step) | 1 | 32.4 × 30 × 8.4 | 5384.606 | 5478 | 5382.940 | Nut pocket up |
| [NippleCap](NippleCap.stl) · [STEP](NippleCap.step) | 1 | 32.4 × 30 × 4.8 | 2969.667 | 4824 | 2968.860 | Larger opening up |
| [CupCage](CupCage.stl) · [STEP](CupCage.step) | 1 | 32.4 × 32.4 × 5.2 | 3256.607 | 2556 | 3254.970 | Nut pocket up, invert for assembly |
| [CupKey](CupKey.stl) · [STEP](CupKey.step) | 1 | 32.4 × 32.4 × 3.8 | 1905.919 | 2600 | 1904.882 | Flat |
| [Pinion](Pinion.stl) · [STEP](Pinion.step) | 1 | 33 × 33 × 11.8 | 4932.487 | 3122 | 4931.922 | Gear flat, nut slot up |
| [Spindle](Spindle.stl) · [STEP](Spindle.step) | 1 | 33.4 × 33.4 × 61.4 | 11212.636 | 7722 | 11209.695 | Flat flange down, shaft up |

- PLA/PLA+, 0.4 nozzle, 0.2 layers, **supports off**. Start with 5–6 walls, six solid skins, 40–50% infill for the chassis and dense or solid local fill at screw posts, rack, pinion, bearing seats and throughout the vacuum path. Use variable-width perimeters and inspect the 0.46-wide GT2 tips. Use a smooth build surface for the spindle sealing face and correct first-layer expansion at the slicer; the deck already has 0.3 relief. No trapped support, bridge membrane or slicer-generated supports are needed.
- The upright has tangent 45° M3 roofs, the set screw has a pitched roof, the two identical bearing cups avoid a buried shoulder, and the rotary seal is split across flat plates. The output flange supports every tooth from below; its three insert pilots have tapered roofs. The effective mesh width is 5.4 with 0.6 axial clearance from pinion to flange. Finish the entire journal circumference; never run a seal over raw layer ridges. Use calibrated test coupons for bores, journals, insert pilots and 14.2/13.2 AF pockets. Do not globally scale mating parts.
- **No tapping or die cutting.** All BSP threads are on purchased metal hardware. CAD shows matching nominal thread envelopes rather than helices. Both 14.2 AF nut sockets open upward in their STL files. Keep their floors and the mating seal faces flat; remove strings, finish the Ø4.2 airway and clean all debris before assembly.

## Hardware and supplies

| Qty | Item | Fit or location |
|---:|---|---|
| 1 each | Existing MGN12H, MGN12 rail, 20 × 20 boom, 6 mm open GT2 belt and remote tensioner | H block 20 × 20 M3 pitch; not NX's short C surrogate |
| 4 | M3 × 12 SHCS | H block, 8.4 under each head, 3.6 nominal thread engagement; confirm blind depth |
| 2 + 2 | M3 × 10 SHCS + M3 heat sets Ø4.6 × 5.7 | Rack to upright; Ø4 pilots |
| 4 + 4 | M3 × 8 SHCS + M3 heat sets Ø4.5 × 3 | Two per belt end; Ø3.9 pilots, 3.4 deep |
| 4 + 4 | M3 × 55 SHCS + M3 heat sets Ø4.5 × 3 | Top-down ties from nipple cap through stationary stack into deck; Ø3.9 through pilots |
| 3 + 3 | M3 × 12 SHCS + M3 heat sets Ø4.5 × 3 | CupKey and CupCage to spindle flange, Ø3.9 pilots |
| 1 + 4 | NEMA-11 + M2.5 × 8 SHCS | Body envelope 28.2 square × 32, Ø22 × 3 pilot, 23 square bolt pattern, Ø5 shaft with flat, 16 projection from face; check actual shaft and screw depth |
| 1 + 1 | M3 plain hex nut (5.5 AF × 2.4) + M3 × 6 socket set screw | Pinion, flat-point preferred |
| 2 | 608 bearings, 8 × 22 × 7 | Low-drag shielded, matched; two Ø22.1 nominal seats |
| 1 each | Precision inner spacer Ø8.2 ID × Ø11 OD × 6; thrust shim Ø8.2 × Ø11 × 1 | Ground metal, check actual ring lands; no contact with shields |
| 1 | Ø8 bore shaft stop collar, within Ø16 × 8 | Low-profile locking type, including recessed fastener; no projecting screws |
| 1 | 8 ID × 2 section NBR O-ring | Light compatible vacuum grease; spare recommended |
| 2 | NBR O-rings, 10 ID × 1.5 section | Static face seals at the two locknuts; 1.2 nominal assembled height |
| 2 | Brass **G1/8 BSPP** thin locknuts, 14 AF × 4.0 | One per interface; flat face toward the O-ring, minimal edge chamfer |
| 1 | Brass male-to-male hex nipple | 14 AF × 6 body, lower G1/8 × 7, upper 1/8 × 8 to match PCF; Ø4.2 bore envelope |
| 1 each | PCF 06-01 **female** 1/8, 14 AF; 6 OD × 4 ID PU tube | **BSPP vs BSPT unverified.** Check actual thread, usable depth and body; fitting envelope 25 tall incl. release ring |
| 1 | [Festo VASB-15-1/8-PUR-B, 1395671](https://www.festo.com/us/en/a/1395671) | Ø15 PUR bellows, G1/8 male brass plug with OL sealing ring, 3 nominal bore, 11 g; seats against the lower locknut |
| As needed | Vacuum-compatible sealant, face washer, PTFE tape if fitting permits, finishing tools | Seal porous stock and static joints; keep away from bearings and flow path |

## Assembly order and checks

1. Isolate power, support Z and release the remote idler. Check actual belt routing first: `FullAsm.stpx` lacks the pulley, return strand, idler and original gripper. The required belt plane is the confirmed **tab seat**, not an inferred tangent to the NX motor shaft. The 27 NX occurrences are references only. The hidden C block has 15 × 20 holes; do not use it as an H drilling template.
2. Install the long inserts flush from the top of the upright; install four short ones flush from the **underside** of the deck, four from the **top** of the rack and three from **below** the spindle flange. Test thermal displacement against the insert supplier's guidance. Keep the rack underside pristine. Check all seats lie flat, with no displaced plastic at the deck or pilot. Mount the bare saddle on the H block **before** fitting the motor and cartridge. Use all four rail screws.
3. Bolt the rack to the upright. Each 16-long jaw takes seven lands on 2 pitch, 0.6 high. Fit both cut ends teeth down in the 6.5-wide track, fully engaged, tails clear of one another. Tighten each cap evenly with the 6.1-wide pad toward the belt. The nominal compressed belt gap is 1.3 with 0.3 cap-to-ledge reserve. The short inserts end 3 above the underside and the specified screw tips 3.3 above it. Even the blind pilot leaves 2.6. Never substitute longer screws. Tension only at the far idler and mark both ends for slip inspection. This is positive tooth engagement, not a measured zero-backlash rating.
4. Bolt the motor from below through the Ø2.9 clearances; keep its wire exit outward on +Y, with a service loop and strain relief. The sides and top remain open. Set current conservatively and check PLA temperature after a loaded dwell. Slide the M3 nut **flats against the slot walls** into the 5.8-wide pinion trap. Start its grub screw before sliding onto the shaft. Align the flat to the screw, leave the hub 0.6 below the deck and level the upper gear faces. Confirm 0.6 clearance beneath the pinion. The radial hex key approaches along +X; do not crush the hub.
5. Trial-fit the 608s. Finish both Ø8 journals coaxially to a smooth, snug sliding fit to the actual races; aim at a few hundredths diametral running allowance, not a general-purpose 0.3 FDM gap. Lap seat faces together. The outward pockets are 7 deep and the two 3-thick inner shoulders separate outer races by 6. The nominal bearing centres are 13 apart. Shim for real bearing and print tolerances rather than clamping through balls. The two bearing outer faces are retained by the deck and collar cover around Ø18.5 reliefs.
6. Feed the integral geared spindle upward through the deck, engaging the pinion. Stack lower bearing and inverted cup, 6 inner spacer, upper cup and bearing, shim and locking collar. Jig the cups coaxially with the shaft; trial-locate with the tie bolts. Take out end float without drag and lock the collar **before** fitting its cover. The Ø11 integral lower thrust shoulder and top shim load inner lands only. Check runout at the cup and backlash through a full turn. A single 608 plus a 7-long outer dummy ring and matching inner spacer would lose the two-point support; it is not the verified build.
7. Polish and seal the neck, gland and air path; remove seam ridges, sharp edges and debris. The Ø11.6 × 2.6 gland around the Ø8 neck leaves 1.8 radial depth (10% nominal radial compression, about 67% cross-sectional fill). Lightly grease the 8 × 2 ring and slide it over a protected edge without twisting. Stack cover, gland plate, ring and manifold. Centre using the shaft, not screw clearance. Seal static split faces with a very thin compatible film **outside** the gland.
8. **Stationary side:** fit a 10 × 1.5 ring in the round seat under the manifold hex pocket. Pass the nipple's parallel lower end through NippleCap from above and screw the brass locknut onto it from below. Seal the metal thread with a vacuum-compatible sealant suitable for brass. Keep it off PLA, faces and bore. Seat the locknut in the manifold hex and tighten the four M3 × 55 ties diagonally. The nipple projects 0.2 through the 4 mm nut, leaving 1.0 to the manifold; verify these numbers on actual hardware. Counterhold the nipple while installing the PCF, push the 6 mm tube straight up and strain-relieve to the stationary carriage.
9. **Cup side:** pass the Festo stud up through CupKey, locating its 13 AF hex inside the 13.2 AF through-pocket. Fit the OL ring and tighten the brass nut directly against it **before** presenting the cartridge to the spindle. Use tools on brass only. Fit CupCage over the nut, small opening toward the spindle. Fit the second 10 × 1.5 ring in that opening, against the flat nut face. Align the three holes with the flange inserts and clock the key to the nearest equivalent hex position. Its three ±31° slots take up thread clocking without loosening the cup. Tighten all three M3 × 12 heads evenly from below. The nut is now captured between the smaller key opening below and shoulder above. Mark the screw heads and key; check for slip after cycling. The **cyan section witness** is a Ø2.9 clear line through the entire assembled air path.
10. Cap the outlet, leak-test stationary and rotating, compare vacuum decay, check drag and inspect for heat, wobble and rubbing over repeated full rotations. Hand-sweep the actual machine with hose, wiring, cup and belt installed. Verify camera and nozzle coordinates with power limited. Start slow and test with a restrained sample before picking components. PLA creep, spindle finish, wear, porosity, vacuum retention and the reported 250 mm/s and 3000 mm/s² operating regime are **not** qualified by a geometric check. Replace any cracked or leaking part; do not rely on a printed vacuum joint for a safety load.

## Brass interface selection

**Check the PCF 06-01 before ordering the nipple.** The manifold end must be a parallel G1/8 BSPP male for the captive G1/8 brass locknut. For a parallel G female PCF use a matching G male and suitable face seal. For a verified compatible tapered connection select a matching R1/8 BSPT male on the **PCF side only**, with the correct sealant. Do not force a tapered end into the parallel locknut. Confirm the 1/8 thread family from the supplier or with gauges, not just the designation; NPT is not interchangeable. The FCStd uses nominal Ø9.728 major envelopes (28 TPI, 0.907143 pitch), not a tolerance or taper gauge.

Measure the purchased nipple and nuts: the upper nut must cover the 4 mm threaded length without allowing the nipple to bottom against the manifold. Both static rings have 20% nominal axial compression in Ø13.9 × 1.2 seats between brass and plastic. Choose nuts with full flat sealing lands, without large chamfers or serrations. Reject parts whose real bearing faces cannot support the seals. Seal the metal thread paths as well as the external face joints; a ring around a threaded hole cannot stop leakage along unsealed threads. Where permitted use PTFE tape sparingly on metal only, clear of the first thread and the airflow.

## Festo interface

The [Festo 2026 catalogue, pp. 18 and 21](https://ftp.festo.com/Public/PNEUMATIC/SOFTWARE_SERVICE/Documentation/2026/EN/VAS-VASB_EN.PDF) lists L 25.5, L1 12, L2 4.7 and L3 20.8 for this cup. **4.7 mm male projection = 4.0 mm nominal brass-to-brass overlap + 0.7 mm free projection** into the seal cavity. No PLA or extra washer subtracts from the overlap. There is 0.5 mm nominal end clearance to the spindle. Confirm at least 3.5 mm effective thread after real thread runouts and chamfers; the model cannot establish full thread form. The 13.2 AF key engages 3.0 mm of the 13 AF Festo hex below the OL seal. The brass fitting, OL seal and flexible PUR are separate clearance references, not purchased-part manufacturing drawings. The washer section and bellows contours are schematic.

The [part data sheet](https://ftp.festo.com/Public/PNEUMATIC/SOFTWARE_SERVICE/DataSheet/EN_GB/1395671.pdf) specifies 5.6 mm height compensation. Account for bellows deflection at pickup; do not use the 8.5 N holding-force figure as a dynamic payload rating. The installed envelope shows an unloaded cup, not a deformation simulation.

The Festo seating face is at assembly **Z −21.035423** and the unloaded lip at **Z −41.835423**. The 14.2 AF nut pocket leaves **3.750 mm** to the closest bolt bore. Even at maximum clocking, the 13.2 AF hex corners stay at least **3.229 mm** from the arc slots. The Ø13 OL washer envelope fits inside the key. The spindle retains Ø8 bearing journals and a straight Ø4.2 vacuum bore above the seal.

## Dimensions, verification and rebuild

- The AP242 reader from `../Z_Limit/z_limit.py` resolves the original `id7` occurrence at **(108, 96.726494, 26.464577)**. Machine X travels along assembly +Y; the MGN interface is at assembly X 108 with hole offsets (Y,Z) = (±10, ±10). The upright is 8.4 thick with two 3-thick triangular 25 × 25 ribs. The deck ends at X 153 instead of v1's 173. At the NX pose the spindle axis is **(135, 81.726494)**, a change of **(−16.4, −15)** from the original tool; the motor axis is **(135, 111.726494)**. Both are 27 from the rail-block face, leaving 1.5 between the motor and proud M3 heads. Keep the motor off until the block is fastened.
- Rack root remains at **X 85, Z 42.964577**. The flat underside is Z 40.664577, versus extrusion maximum 36.460206: **4.204371 clearance** (v1 0.704371). Rack-to-H top gap 0.700. No bolt or insert below the rack. The 6 mm tube points straight up; only its straight installed segment is modelled. Cable loops, loose tube, remote drive hardware and product shape are outside the sweep.
- The model recomputed without invalid object states. All **69** installed part and hardware solids passed `isValid()`, `check(True)`, non-null, **one solid each**, positive dimensions and volume. Each of the twelve unique print stocks and its STEP re-import also matched the expected dimensions and volume within 0.001 mm and 0.001 mm³ respectively. Volumes are computed from the sections, gear polygon and cut hub. Installed volumes differ where fitting inserts changes stock: carriage 33335.428, rack 8924.869 and spindle 11177.010 mm³.
- All twelve STL readbacks were closed, one component, bed Z = 0 within 0.001, volume within 0.1% of CAD. Tessellation uses 0.05 mm linear and 0.1 rad angular deflection, non-relative. No downward triangles beyond a 45° support limit (0.05° mesh tolerance), except first-layer contact. This is a geometry check, not a print test.
- **2,346 moving-component pairs** screened, plus continuous swept volumes against the stationary NX geometry and driver, belt-back and bore gauges: **261** exact OCCT common-volume tests after bounding-box rejection; none reached **0.001 mm³**. The H sweep retains its rail channel; gear sweeps enclose the full tip circles and rotating flange. Keeping all 45.4 of the H on the 300 rail gives assembly centre Y **−7.3…247.3** (254.6 geometric span). A centred 224 span is Y 8…232 with 15.3 remaining per end. This does not establish physical stop or home locations.
- Involute spur pair: 20 teeth each, module 1.5, pressure angle 20°, centre distance 30, pitch Ø30, tip Ø33, root Ø26.25. **0.18 total tangential backlash** is split equally at the pitch circle. With each gear centred in its backlash, 120 counter-rotating phases over one repeating 18° pitch gave a closest planar distance of 0.084755. Subtracting the maximum combined motion to the nearest sample (16.5 × 0.15° in radians) bounds continuous separation at **≥0.041558** for the nominal CAD polygons. This is not the loaded flank gap or a guarantee against FDM errors. Centre the cartridge with the shaft and a mesh gauge before locking the stack; check for tight spots through 360°.
- Headless FreeCAD 26.3; GUI connection unavailable, so [render.py](render.py) used offscreen VTK with an OCCT section through both axes. `ruff check` passed. `basedpyright` reported zero errors; the default run also emitted 911 warnings, primarily dynamic FreeCAD/VTK and untyped Python APIs.

Close the document first. Run from the repository root with the FreeCAD distribution providing `MeshPart`, `shapely` and `vtk`. The source of truth is the constants in [x_carriage.py](x_carriage.py), including `FACE`, `PITCH`, `BELT`, `LAND`, `BASE`, `AXIS`, `MOD`, `LASH`, `REGISTER`, `GLAND_D` and `FLOW`. Generated production files in this directory are replaced; NX source files are only read.

```sh
freecadcmd -c "import runpy; runpy.run_path('Hardware/CAD/Archive/Standalone_Redesigns/X_Carriage/x_carriage.py', run_name='__main__')"
freecadcmd -c "import runpy; runpy.run_path('Hardware/CAD/Archive/Standalone_Redesigns/X_Carriage/render.py', run_name='__main__')"
ruff check Hardware/CAD/Archive/Standalone_Redesigns/X_Carriage/x_carriage.py Hardware/CAD/Archive/Standalone_Redesigns/X_Carriage/render.py
basedpyright Hardware/CAD/Archive/Standalone_Redesigns/X_Carriage/x_carriage.py Hardware/CAD/Archive/Standalone_Redesigns/X_Carriage/render.py
```
