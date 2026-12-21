# XZ manipulator · Archived v2 assembly guide

This guide includes retired carriage, belt clamp and theta parts. Use the [production set](../../Production/README.md) for the 36T:36T machine.

**Redesign v2 · Mechanical assembly · All dimensions in mm**

Stand the column upright. **+Z** is up, **+X** points out through the Z rail toward the carriage deck, and **+Y** runs along the boom from the X motor to the idler. The machine calls travel along this boom the **X axis**. Dashed lines show assembly axes, not distances. Each detail has its own scale; the short rail, post and screw sections represent continuous stock.

> **Check Z screw-head height before fitting the housing.** The PCB face is only **0.60 mm** from the flat Z endbell. A nominal **0.80 mm** wafer head, as illustrated, interferes by **0.20 mm**. The installed projection must be **≤ 0.60 mm** just to sit flush; require positive clearance in the actual stack. Do not force the housing home or shift the PCB seat. Source a verified thinner head or stop for a design review.
>
> **Measure the X magnet gap.** The nominal X package-to-magnet gap is **0.0**; the Z gap is **0.7**. Check the actual IC and magnet heights, shaft end play and runout. Require positive clearance through a full turn and a valid sensor reading before operation. Stop if either package can touch the magnet.

## Print checklist and bed orientations

Use PLA+, **0.4 mm nozzle, 0.2 mm layers, 4 walls, 0 supports**. Use the bed-oriented [legacy head STLs](parts/), [legacy print STEPs](parts_print/) or [frame prints](../../Production/Frame/parts/) as supplied. `BED_FACE` is the outward face placed down when starting from an assembly-coordinate STEP; do not rotate a bed-oriented file a second time. Print [Theta-FitCoupon.stl](parts/Theta-FitCoupon.stl) **first** and check the fits in Stage 6 before printing the head. The machine uses **17 designs, 18 installed pieces**. The coupon stays on the bench. Mass is the solid CAD estimate at 1.24 g/cm³, not a slicer or spool allowance.

| Check | Design | Qty | `BED_FACE` | PLA+ g each | Stage |
|---|---|---:|:---:|---:|:---:|
| ☐ | `Z-StepperMount` | 1 | +Z | 54.58 | 1 |
| ☐ | `Encoder-Housing-z` | 1 | −Z | 17.18 | 1 |
| ☐ | `ZaxisTopMount` | 1 | +Z | 37.20 | 2 |
| ☐ | `ZGantry` | 1 | −X | 27.74 | 2–3 |
| ☐ | `X-StepperMount` | 1 | +Z | 17.86 | 3 |
| ☐ | `Encoder-Housing-x` | 1 | −X | 17.12 | 3 |
| ☐ | `X-Carriage` | 1 | −Y | 36.91 | 4 |
| ☐ | `tabs` | 2 | +Z | 1.93 | 4 |
| ☐ | `X-Idler-Housing` | 1 | +Y | 23.40 | 5 |
| ☐ | `X-Idler-Slider` | 1 | +Y | 7.60 | 5 |
| ☐ | `Theta-Cartridge` | 1 | +Z | 8.55 | 6 |
| ☐ | `Theta-FillerPlate` | 1 | +Z | 1.17 | 6 |
| ☐ | `Theta-Barrel` | 1 | +Z | 10.74 | 6 |
| ☐ | `Theta-Retainer` | 1 | −Z | 2.36 | 6 |
| ☐ | `Theta-SpindleGear` | 1 | +Z | 9.21 | 6 |
| ☐ | `Theta-HexClamp` | 1 | −Z | 3.28 | 6 |
| ☐ | `Theta-Pinion` | 1 | −Z | 4.88 | 6 |
| | **Installed (unrounded volumes)** | **18** | | **283.63** | |
| ☐ | `Theta-FitCoupon` | 1 | −Z | 4.00 | 6 · bench only |

Deburr the slot keys, teardrop entrances, nut pockets and belt teeth. Check the printed parts for warping and layer separation. Keep the small lands beneath the keeper feet flat. Never open a blind insert pilot all the way through.

## Master fastener and hardware BOM

**Render key:** teal = structural prints; orange = keepers, slider and rotating head parts; grey = purchased components; green = PCB; gunmetal = screws; bright steel = nuts; gold = inserts; bronze = T8 nut and pneumatic fittings. Screw lengths are measured **under the head**. SHCS means ISO 4762 socket-head cap screw; use coarse metric threads.

**† Stack-derived selections** are not supplier depth guarantees. Check thread form, usable tap depth and screw protrusion on the actual parts before tightening. The six stages use **58 screws/bolts**, **10 hex nuts**, **6 T-nuts** and **18 inserts**, without spares. Keep the thin PCB screws separate from the equal-length socket-head screws.

| Size and head | Qty | Stage and joint | Sizing check |
|---|---:|---|---|
| M2.5×6 SHCS † | 4 | 6: HANPOSE motor | 2 grip leaves 4 in motor |
| M3×6 SHCS † | 4 | 4: MGN12H | 2 web + 4 block |
| M3×6 wafer head | 4 | 1, 3: AS5600 ×2 per board | Ø6 head; verify Z projection **≤ 0.60** and X clearance against 0.90 allowance |
| M3×8 SHCS † | 8 | 1: Z motor ×4; 3: X motor ×4 | 3 / 4 flange leaves 5 / 4 in motor |
| M3×8 or M3×10 SHCS † | 6 | 3: T8 flange ×2; 4: keepers ×4 | Choose six screws total. T8: 5.2 grip, 2.8 / 3.0 engagement. Keepers: 5.0 grip, 3.0 engagement with either length. |
| M3×10 SHCS † | 3 | 6: cartridge | 5 deck + 1.6 flange + 3 insert + 0.4 beyond |
| M3×12 SHCS | 4 | 1, 3: encoder pinch ×1 each; 6: pinion and hex clamp | 11.6 across encoder ears; 9 across split hubs + 2.4 nut |
| M3×16 SHCS † | 2 | 3: mount fork | 12.3 through fork + 2.4 nut |
| M3×25 SHCS † | 3 | 6: barrel and retainer | 17.2 barrel + 3 retainer leaves 4.8 into the post; 6-deep pilot |
| M4×8 SHCS † | 4 | 3: HGH15 | 3 web + 5 block; check bottoming |
| M4×8 SHCS | 2 | 5: idler housing | 2.2 grip to boom face |
| M4×12 SHCS † | 2 | 1: column sides | 4 grip + 5.6 to slot shoulder + 2.4 past shoulder; verify nut engagement |
| M4×25 SHCS | 1 | 5: tension adjuster | Through end wall into slider heel |
| M5×8 SHCS † | 2 | 3: elbows to boom | 3 from head seat to boom + 5 into slot |
| M5×14 SHCS † | 2 | 3: elbows to saddle | 9 saddle underside to casting seat + 4 nut |
| M5×15 external hex bolt | 2 | 2: KFL08 | 4 ear + 3 cap land + 4 nut; about 4 protrudes |
| M5×20 SHCS | 1 | 5: idler axle | Through both cheeks and Ø5 bearing |
| M6×16 SHCS † | 4 | 2: column end | 6 cap + 10 tapped depth |

| Nut or insert | Qty | Stage and joint |
|---|---:|---|
| DIN 934 M3, 5.5 across flats | 4 | 3: fork, +X pockets ×2; 6: pinion and hex clamp ×1 each |
| DIN 934 M4, 7 across flats | 1 | 5: slider heel |
| DIN 934 M5, 8 across flats, 4 thick | 5 | 2: KFL08 ×2; 3: elbow feet ×2; 5: axle ×1 |
| M4 T-nut for 4040, slot 8 | 2 | 1: opposing side slots |
| M5 T-nut for 2020 V-slot | 2 | 3: boom root |
| M4 T-nut for 2020 V-slot | 2 | 5: boom tip |
| M3×3.0×4.5 brass heat-set insert | 18 | 1, 3: PCB ×2 and pinch ear ×1 per housing; 2: T8 saddle ×2 for Stage 3; 4: belt shelf ×4; 6: cartridge ×6 |

| Purchased component | Qty | Stage / specification |
|---|---:|---|
| 4040 column | 1 | 1–2: 450 long, four M6 end taps on 30 × 30 pattern |
| `6709K302` Z rail | 1 | 1: 15 wide; audited rail spans Z −147 to +153. Check actual length, not the filename. |
| `6709K12` HGH15 block | 1 | 2–3: transfer before fitting the top cap |
| `6627T92` NEMA 17 motor | 1 | 1: Z; 31 × 31 hole pattern |
| `6627T91` NEMA 17 motor | 1 | 3: X; 31 × 31 hole pattern |
| AS5600 PCB | 2 | 1, 3: one per motor |
| Ø6 × 2.5 diametric magnet | 2 | 1, 3: one per motor |
| `2764K135` flexible coupling | 1 | 1: motor to leadscrew |
| `97783A180` Ø8 × 300 leadscrew | 1 | 1: verify thread, lead and hand against nut on the bench |
| Brass T8 flanged nut | 1 | 2–3: long barrel down |
| KFL08, Ø8 bore (`Z-Rod-Bearing.stp`) | 1 | 2: unmodified purchased bearing, 36 ear spacing |
| 2020 aluminium 90° elbow | 2 | 3: indexed feet, one each side |
| 20 × 20 V-slot boom | 1 | 3–5: 300 long, Y −30 to +270 |
| MGN12 rail | 1 | 4–5: 300 long, +X face of boom |
| MGN12H long block | 1 | 4: 20 × 20 mounting pattern; grey C model is a visual proxy only |
| GT2 timing belt, 2 pitch × 6 wide | 1 | 4–5: one run; cut to actual routing after trial fit |
| GT2 drive pulley | 1 | 3: verify fit on motor shaft |
| 20T GT2 idler | 1 | 5: Ø5 bore, 8.5 hub width, Ø18 flanges |
| HANPOSE `28HD1411` NEMA 11 motor | 1 | 6: verify 28 × 28 × 28 stand-in, Ø5 shaft projecting 15 from face, Ø22 pilot and 23 × 23 taps |
| 6804-2RS/ZZ bearing | 2 | 6: 20 ID × 32 OD × 7; use a matched pair of sealed or shielded bearings |
| MPCF 06-01 push-in fitting | 1 | 6: Ø6 tube, 1/8 female; verify 14 across flats, 28 overall and 10 grip length |
| Festo VASB-15 vacuum cup | 1 | 6: include matching male-thread connector; verify thread standard and seal against fitting |
| Ø6 OD PU hose | 1 | 6: one flexible run, 4 ID as illustrated; size the service loop on the machine |

These counts cover the shown joints. Rail attachment kits, pulley retention, coupling hardware, magnet retention and electrical wiring belong to their respective purchased assemblies. The locked inputs do not define a separate rail screw schedule or a belt cut length. Verify those supplies before starting. The drive pulley and belt are routing prerequisites, not shown in the exploded plates.

> Standalone per-stage Markdown and CSV BOM files live in [`Hardware/CAD/Archive/Redesign_Legacy/BOM/`](BOM/README.md).

### Stage allocation

Each section-specific BOM counts an item **once**, when first needed. The saddle and its two inserts are staged before closing the tower in Stage 2, then bolted in Stage 3. The belt is issued in Stage 4 and tensioned in Stage 5. A run of belt or hose counts as one item. The bench coupon is additional to the installed prints. The purchased column below is a procurement count, not a STEP count: the [donor STEP](../../Production/Frame/redesign_full_asm.step) contains 18 prints and 18 audited stock occurrences. Stage 6 motor, bearing, pneumatic and fastening hardware are illustrated in the guide, not additional master STEP occurrences.

| Stage | Installed prints | Screws/bolts | Hex nuts | T-nuts | Inserts | Purchased components |
|---|---:|---:|---:|---:|---:|---:|
| 1 · Z base | 2 | 9 | 0 | 2 | 3 | 7 |
| 2 · Z top | 2 | 6 | 2 | 0 | 2 | 3 |
| 3 · Gantry and drive | 2 | 19 | 4 | 2 | 3 | 7 |
| 4 · Carriage | 3 | 8 | 0 | 0 | 4 | 3 |
| 5 · Idler | 2 | 4 | 2 | 2 | 0 | 1 |
| 6 · Theta | 7 | 12 | 2 | 0 | 6 | 6 |
| **Total** | **18** | **58** | **10** | **6** | **18** | **27** |

### Bench preparation

- Isolate power and support the vertical load. Use a square, calipers, depth gauge, metric hex keys, small spanners, a temperature-controlled insert tool and a flat setting block. Keep rail blocks on their rails or transfer keepers.
- **Set all 18 inserts before fitting hardware.** The order is thread × length × outside diameter. Hold the pilot vertical (Ø4.00 in Stages 1–4, Ø4.10 in Stage 6). Start the 3.0-long insert squarely, warm it at the insert supplier's PLA setting and press slowly until flush with the **pilot mouth**. Withdraw straight, hold square until cool, then verify the thread by hand. The pinch ears have 4.0-deep pilots; the belt shelf has 6.0-deep pilots. The PCB pilots are 3.8 deep on Z and 3.5 on X, with Ø3.4 through relief below. The T8 pilots are 3.0 deep **below a 1.3-deep setting pocket**; see 3A before installing. Keep the Ø3.3 shank passages clear. Reject raised, tilted or spinning inserts. Never use screw torque to pull an insert into place.
- **Encoder pattern:** viewed in PCB coordinates, the 16.000 × 16.000 square has Ø3.35 locating pins at (−8, −8) and (+8, +8). Install the two board inserts in the opposite diagonal at (−8, +8) and (+8, −8). The wafer heads face the motor, never the outside of the deck. Keep the PCB flat and do not countersink it.
- Dry-fit metal threads before clamping plastic. Check that a head bears on its seat rather than the end of the screw bottoming out. Tighten opposing screws in small alternating steps. Do not use the motor, rail block or bearing as a lever to correct misalignment.
- **For the six interchangeable screws only:** use fully threaded SHCS without washers. Measure under the head and check the actual grip to the first brass thread. Require at least 2.5 engagement and, in each keeper, at least 0.5 free depth beyond the tip after heat-setting. At 7.7 actual length the T8 joint has exactly 2.5 nominal engagement; reject a shallow-set insert or a short screw that misses the minimum. The T8 barrel is Ø10.3 on a Ø16 screw circle: a Ø5.68 head leaves only 0.01 radial clearance. Check the actual heads and barrel for free seating before tightening.

## Stage 1 · Z tower base

![Stage 1](../../Production/Frame/guide/stage1_z_base_exploded.png)

### Section-specific BOM · Z base

| Type | Item | Qty |
|---|---|---:|
| Print | `Z-StepperMount` | 1 |
| Print | `Encoder-Housing-z` | 1 |
| Screw | M3×6 wafer head | 2 |
| Screw | M3×8 SHCS | 4 |
| Screw | M3×12 SHCS | 1 |
| Screw | M4×12 SHCS | 2 |
| T-nut | M4 T-nut for 4040, slot 8 | 2 |
| Insert | M3×3.0×4.5 brass heat-set insert | 3 |
| COTS | 4040 column | 1 |
| COTS | `6709K302` Z rail | 1 |
| COTS | `6627T92` NEMA 17 motor | 1 |
| COTS | AS5600 PCB | 1 |
| COTS | Ø6 × 2.5 diametric magnet | 1 |
| COTS | `2764K135` flexible coupling | 1 |
| COTS | `97783A180` Ø8 × 300 leadscrew | 1 |

### Assembly

1. **Prepare the column.** Put the Z rail on +X; leave its upper end accessible. Preload one **M4 4040 T-nut** in each ±Y slot. Slide the cradle on from an open end, keys in the side slots and relief around the rail. The T-nuts run **inside** the extrusion, not between screw heads and plastic. Align the side bores at Z −113.06 and start **2 × M4×12 SHCS**. Square the deck before snugging.
2. **Fit the Z motor.** Seat `6627T92` from below, shaft up through the deck. Fit **4 × M3×8 SHCS** from above. Start all four, then tighten diagonally. Fit `2764K135` and the Ø8 screw coaxially at X 61, Y 0. Verify the two shafts do not bottom against each other in the coupling. Leave the screw free to align at the top.
3. **Fit the Z encoder.** Set **1 insert** from the −X outer ear and **2 inserts** flush from the PCB seat inside the housing. Center and secure the magnet on the rotating axis. Feed the wires through the exit and face the IC toward the magnet. Lower the board over the two diagonal Ø3.35 pins onto all four bosses (seat Z = −152.200). From the motor side (+Z), fit **2 × M3×6 wafer-head screws** into the opposite diagonal. Snug alternately without bowing the PCB. Measure both head projections: **0.80 mm will not fit the 0.60 mm gap**. Proceed only if the screw heads clear the endbell.
4. Slip the housing squarely over the rear endbell, not over the motor case screws. Start **1 × M3×12 SHCS** from +X into the insert. Snug only until the collar resists movement; do not close the slit by force. Recheck magnet clearance.

## Stage 2 · Z top cap and bearing

![Stage 2](../../Production/Frame/guide/stage2_z_top_exploded.png)

### Section-specific BOM · Z top

| Type | Item | Qty |
|---|---|---:|
| Print | `ZaxisTopMount` | 1 |
| Print | `ZGantry` | 1 |
| Screw | M5×15 external hex bolt | 2 |
| Screw | M6×16 SHCS | 4 |
| Hex nut | DIN 934 M5, 8 across flats, 4 thick | 2 |
| Insert | M3×3.0×4.5 brass heat-set insert | 2 |
| COTS | `6709K12` HGH15 block | 1 |
| COTS | Brass T8 flanged nut | 1 |
| COTS | KFL08, Ø8 bore (`Z-Rod-Bearing.stp`) | 1 |

### Assembly

1. **Before closing the tower**, transfer the HGH15 block onto the rail. Thread the T8 nut onto the screw with the **10 mm barrel down** and the short 1.5 mm collar up. With both saddle inserts set, slide the gantry's closed Ø8.5 bore over the free upper end of the screw, above the nut. Support the block and saddle for Stage 3A. Keep the flange below the lower M4 access windows until the block screws are installed. Do not let the block run off an open rail end.
2. Press **2 × DIN 934 M5 nuts** into the underside hex pockets, flats parallel to X. Their centers are X 60.95, Y ±18. A 4 mm nut sits about 1 mm proud of the 3 mm pocket. Hold the nuts in place while lowering the cap.
3. Engage the three keys with the column; the open side and roof relief clear the +X rail. The return ribs straddle the rail. Start **4 × M6×16 SHCS** down into verified M6 taps. The nominal Ø5.9 printed holes are close fitting: check free passage and actual threads before tightening.
4. Pass the screw through the unmodified KFL08. Fit **2 × M5×15 external hex bolts** down through its ears and the cap into the nuts. Center the bearing without side-loading the screw. Turn the screw by hand while progressively tightening the cap, bearing and coupling. Stop if torque rises or the coupling bends.

## Stage 3 · Z gantry and X drive root

![Stage 3](../../Production/Frame/guide/stage3_z_gantry_x_drive_exploded.png)

### Section-specific BOM · Z gantry and X drive

Use the `ZGantry` with both inserts, HGH15 block and T8 nut already on the tower from Stage 2.

| Type | Item | Qty |
|---|---|---:|
| Print | `X-StepperMount` | 1 |
| Print | `Encoder-Housing-x` | 1 |
| Screw | M3×6 wafer head | 2 |
| Screw | M3×8 SHCS | 4 |
| Screw | M3×8 or M3×10 SHCS | 2 |
| Screw | M3×12 SHCS | 1 |
| Screw | M3×16 SHCS | 2 |
| Screw | M4×8 SHCS | 4 |
| Screw | M5×8 SHCS | 2 |
| Screw | M5×14 SHCS | 2 |
| Hex nut | DIN 934 M3, 5.5 across flats | 2 |
| Hex nut | DIN 934 M5, 8 across flats, 4 thick | 2 |
| T-nut | M5 T-nut for 2020 V-slot | 2 |
| Insert | M3×3.0×4.5 brass heat-set insert | 3 |
| COTS | `6627T91` NEMA 17 motor | 1 |
| COTS | AS5600 PCB | 1 |
| COTS | Ø6 × 2.5 diametric magnet | 1 |
| COTS | 2020 aluminium 90° elbow | 2 |
| COTS | 20 × 20 V-slot boom | 1 |
| COTS | GT2 drive pulley | 1 |

### Assembly

1. **3A — Saddle.** Before Stage 2, set **2 × M3×3.0×4.5 brass heat-set inserts from above (+Z)** at X 61, Y ±8. Use a setting tip no wider than Ø5.2 in each Ø5.6 pocket. Set the brass top flush with the pocket floor, **1.3 below the bridge top**, not flush with the bridge. Leave the 1.7 shoulder intact. With the saddle on the screw and the block supported, seat the gantry back against `6709K12`. Fit **4 × M4×8 SHCS** from +X through the counterbores on the 26 × 26 pattern. Bring the T8 nut up from below, **10 mm barrel down**, until its short collar enters the Ø10.4 recess and the flange sits flat beneath the bridge (reference Z 32.460157). Drive **2 × M3×8 or M3×10 SHCS upward from underneath** through the ±Y holes and Ø3.3 passages. Leave the other two flange holes empty. Check that both heads sit flat without rubbing the barrel. The 3.5 flange and 1.7 shoulder give 2.8 engagement with an 8 screw. A 10 screw uses all 3.0 of brass and projects 1.8 past it into open air (0.5 above the bridge). Turn the screw by hand to check for binding.
2. **3C — Fork first.** Before obstructing access with an elbow, slide the fork over the saddle's −Y edge. Seat **2 × DIN 934 M3 nuts** in the +X traps. Drive **2 × M3×16 SHCS** from −X, through both cheeks and the saddle, at Y −24.5 and Z 29.91 / 39.91. Confirm that the nut flats cannot spin.
3. **3B — Boom.** Preload **2 × M5 2020 T-nuts** in the −X slot. Locate both elbow feet in the saddle grooves at Y ±21.5. From above, fit **2 × M5×14 SHCS** through the feet and saddle, with **2 × DIN 934 M5 nuts** below. Pass **2 × M5×8 SHCS** through the upright legs into the boom T-nuts. Square the boom to the column and tighten both brackets evenly.
4. **3C — Motor.** Seat `6627T91` behind the flange, shaft toward +X. Use **4 × M3×8 SHCS** from +X. Fit the drive pulley and align the belt centerline at X 85 before locking it to the shaft.
5. **3D — X encoder.** Set **1 clamp insert from −Z** and **2 PCB inserts** flush from inside the housing. The ears face −Y. Center and secure the magnet, route the wires and face the IC toward the magnet. Drop the board over the two diagonal Ø3.35 pins (seat X = 18.481). From the motor side (+X), secure the opposite diagonal with **2 × M3×6 wafer-head screws**. A 0.80 mm head leaves only 0.10 mm nominal endbell clearance. Trial-fit and physically measure the X magnet gap. If the heads and magnet clear throughout rotation, snug the **M3×12 pinch SHCS from +Z** and recheck.

## Stage 4 · X carriage and hard-stop belt lock

![Stage 4](guide/stage4_x_carriage_belt_exploded.png)

### Section-specific BOM · X carriage and GT2 belt lock

| Type | Item | Qty |
|---|---|---:|
| Print | `X-Carriage` | 1 |
| Print | `tabs` | 2 |
| Screw | M3×6 SHCS | 4 |
| Screw | M3×8 or M3×10 SHCS | 4 |
| Insert | M3×3.0×4.5 brass heat-set insert | 4 |
| COTS | MGN12 rail | 1 |
| COTS | MGN12H long block | 1 |
| COTS | GT2 timing belt, 2 pitch × 6 wide | 1 |

### Assembly

1. Set **4 brass inserts** flush with the raised lands at X 77.5 / 92.5 and Y 81.73 / 111.73 in the reference pose. Do not push the inserts down to the floor of the 6.0-deep pilots. Check that all four stop lands remain flat.
2. Mount the rail along the +X boom face. Use the physical **MGN12H**, not the grey MGN12C STEP proxy with 15 mm longitudinal pitch. Seat the carriage on the **20 × 20** pattern, shelf above the boom. Fit **4 × M3×6 SHCS** from +X through the recessed web. Move the carriage by hand; verify clearance under the shelf (nominal 0.34).
3. Dry-fit the two keepers. Leave both off while feeding the belt. Assemble the Stage 5 idler, then return here with it near the slack end of its stroke. Route the belt around the drive and idler without twisting. Bring one end to each rack from opposite directions, **teeth down**, backing up. Drop the teeth into the six grooves at each end; do not overlap the tails.
4. Use the **5.0-grip keepers and raised shelf together**. Put each orange keeper tongue down over the belt. Start **2 × M3×8 or M3×10 SHCS per keeper** and alternate until both feet contact the hard stops. Both lengths engage the full 3.0 insert nominally. Tip clearance to the pilot floor is 3.0 with an 8 screw, 1.0 with a 10 screw and 0.7 at 10.3 actual length. If a foot rocks or stands proud, lift the keeper and re-index the belt. **Do not use the keeper screws to tension the belt.**

## Stage 5 · X idler and belt tension

![Stage 5](../../Production/Frame/guide/stage5_x_idler_exploded.png)

### Section-specific BOM · X idler tensioner

Use the belt from Stage 4. The idler includes its bearing.

| Type | Item | Qty |
|---|---|---:|
| Print | `X-Idler-Housing` | 1 |
| Print | `X-Idler-Slider` | 1 |
| Screw | M4×8 SHCS | 2 |
| Screw | M4×25 SHCS | 1 |
| Screw | M5×20 SHCS | 1 |
| Hex nut | DIN 934 M4, 7 across flats | 1 |
| Hex nut | DIN 934 M5, 8 across flats, 4 thick | 1 |
| T-nut | M4 T-nut for 2020 V-slot | 2 |
| COTS | 20T GT2 idler | 1 |

### Assembly

1. Insert **1 × DIN 934 M4 nut** through the open end of the orange clevis against its heel. Slide the empty clevis, heel first, into the housing from −Y. Start the **M4×25 tension SHCS** from the +Y end to retain it.
2. Load **2 × M4 2020 T-nuts** into the boom's −X slot. Engage the segmented key in that slot only. Seat the shoulders against the +Y boom end at Y 270, leaving the upper and lower belt paths open. Secure from −X with **2 × M4×8 SHCS** at Y 251.4 / 264.2. Check squareness and the 0.8 mm gap to the rail end.
3. Move the slider to full extension, axle center Y 289. Drop the **20T GT2 idler** through the top window between the integral pads. Load **1 × DIN 934 M5 nut** from +X and the **M5×20 axle SHCS** from −X through the access slot, cheeks and bearing. Secure it and verify free rotation without flange rub.
4. Back off the tensioner while moving the axle toward Y 279; keep the M4 threads engaged. Fit the belt as in Stage 4. Turn the end screw clockwise in small increments to pull the slider toward +Y. The available stroke is **10 mm**, Y 279–289. If the belt is loose at the limit, reset the belt ends with the tension released; do not force the heel against the housing.
5. Set tension to the belt supplier's specification. Turn the pulleys by hand and slowly traverse the carriage through its full stroke. **Check both belt edges at the 2020 slot mouths:** where a sloping run passes between the lips, a centered 6 mm belt has only **about 0.10 mm nominal clearance per side**. The 1.5 mm side allowance in the printed parts is not permissible belt wander at the extrusion. Stop and correct tracking if either edge rubs a lip, flange or window.

## Stage 6 · Theta Rotary-Vacuum Head (2× 6804 Top-Gear Hex-Sleeve)

![Stage 6: Deck and cartridge, spindle stack, vacuum fittings and motor drive](guide/stage6_theta_head_exploded.png)

### Section-specific BOM · Theta rotary-vacuum head

Use the Stage 4 `X-Carriage` v2 deck. In 6B–6D the assembly is turned sideways: **left is up toward the deck**, right is down toward the cup. The motor is a dimensional stand-in. Check the actual parts before committing to the head prints.

| Type | Item | Qty |
|---|---|---:|
| Bench | `Theta-FitCoupon` | 1 |
| Print | `Theta-Cartridge` | 1 |
| Print | `Theta-FillerPlate` | 1 |
| Print | `Theta-Barrel` | 1 |
| Print | `Theta-Retainer` | 1 |
| Print | `Theta-SpindleGear` | 1 |
| Print | `Theta-HexClamp` | 1 |
| Print | `Theta-Pinion` | 1 |
| Screw | M2.5×6 SHCS | 4 |
| Screw | M3×10 SHCS | 3 |
| Screw | M3×12 SHCS | 2 |
| Screw | M3×25 SHCS | 3 |
| Hex nut | DIN 934 M3, 5.5 across flats | 2 |
| Insert | M3×3.0×4.5 brass heat-set insert | 6 |
| COTS | HANPOSE `28HD1411` NEMA 11 motor | 1 |
| COTS | 6804-2RS/ZZ bearing | 2 |
| COTS | MPCF 06-01 push-in fitting | 1 |
| COTS | Festo VASB-15 vacuum cup | 1 |
| COTS | Ø6 OD PU hose | 1 |

### Assembly

1. **Print `Theta-FitCoupon.stl` first.** Use the same PLA+, orientation and slicer settings as the head. Try both bearings in the Ø32.16 seat and on the Ø20 journal. Check the fitting in the 14.16-across-flats socket and the actual Ø5 shaft in the Ø5.10 bore. Require a smooth sliding fit without rocking. Correct printer calibration and repeat the coupon if any fit binds or rocks. Do not force the races or install the coupon.
2. **6A — Prepare the cartridge.** Set **3 inserts from the flat deck face** into the inner Ø4.1 pilots, depth 4.2. Turn it over and set **3 from the ends of the outer posts**, depth 6. Keep all six flush. Fit the `Theta-FillerPlate` pilot down into the deck recess, flat toward the motor. Align the `Theta-Cartridge` underneath, posts down, leaving the open sector toward the motor. Pass **3 × M3×10 SHCS** down through the plate and deck into the inner inserts. Check that the plate sits flat and the hose passage is clear.
3. **6D — Mount the motor before the gears block access.** Check the stand-in dimensions against the motor, including the 0.6 lower edge break where the body passes the diagonal rib. Lower the motor onto the deck, shaft down. Check that the pilot seats without rocking or rib contact. From below, start **4 × M2.5×6 SHCS** in the 23 × 23 pattern. Tighten diagonally after checking the tapped depth.
4. **6B — Build the spindle stack.** Hold `Theta-SpindleGear` with its gear up and split journal down. Slide `Theta-Barrel` over the journal **before either bearing**, shoulder up and open seat down. Slide the two 6804 bearings on from below, face to face, without a shim. Support the race being fitted; never transmit press force through the balls. Place `Theta-Retainer` below the lower bearing. Lift the stack to the cartridge posts, align all three ears and drive **3 × M3×25 SHCS** upward through the retainer and barrel. Snug evenly; the 0.2 nominal axial allowance is not preload. Check free rotation.
5. **6C — Clamp the metal flats.** Slip `Theta-HexClamp` over the exposed split journal with its raised land toward the inner race. Verify that the VASB-15 connector matches the MPCF 06-01 female thread and seal. Join the metal parts using their specified sealing method, holding the flats with spanners, not the printed gear. Insert the fitting release end first **from below** until the 14 mm hex is inside the split socket. Seat **1 × DIN 934 M3 nut** against the clamp fence and fit **1 × M3×12 SHCS** through the ears. Tighten only enough to retain the fitting. Check that the clamp clears all three retainer screw heads throughout rotation.
6. **6D — Mesh the drive.** Fit `Theta-Pinion` onto the motor shaft, split hub toward the deck. Align both 30-tooth gear faces, with the top of each tooth band 7 below the deck underside. Seat the other **DIN 934 M3 nut** against its fence and tighten **1 × M3×12 SHCS** through the hub. Turn by hand before fitting the hose. Check for slight backlash, free running and no axial rub; the gear pair is 1:1 and reverses direction.
7. **6C — Connect vacuum and limit travel.** Feed the square-cut **Ø6 PU hose** down through the filler, deck, cartridge and hollow spindle into the push-in fitting. Seat fully and tug gently to check retention. Set neutral with an untwisted service loop clear of the gears and boom. Leak-test at the cup. This is **not a continuous rotary union**: enforce **±180° from neutral with software unwind**. Return toward neutral before another move would exceed either limit. Verify the loop by hand at both angular limits and all four travel corners; stop for any pull, kink or rub. Do not power theta until the limit and unwind behavior is verified.

## Final inspection before powered motion

- [ ] Remove tools and temporary restraints only after supporting the Z load. Confirm the carriage, fork, T-nuts, bearing nuts, coupling and axle are secure; no plastic cracks or lifted inserts.
- [ ] Traverse slowly by hand through the intended range. Check both boom extremes at both Z extremes (reference offsets: X travel along Y −75 to +125; Z −65 to +70). Stop before any contact, rail overrun, wire strain or binding.
- [ ] Check the belt line with a straightedge. The nominal 20T upper tangent is near Z 32.99, below the carriage's approximately Z 39.5 pitch line. Verify the actual approach angles and clearance throughout travel; do not use extra tension to hide misalignment.
- [ ] Confirm both boards are positively retained, both magnets secure and concentric, and the **physical X gap is positive** throughout rotation. Check sensor status and angle continuity independently before enabling motor motion.
- [ ] Confirm both theta clamps retain their parts, the cup holds vacuum, and the hose is untwisted at neutral. Verify the configured ±180° limits and unwind before commanding a pick.
- [ ] After these checks, jog slowly away from the stops. Recheck fasteners, belt tracking, pulley retention and sensor readings after the first cycles.
