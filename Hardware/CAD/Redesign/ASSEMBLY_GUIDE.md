# XZ manipulator · Full assembly guide

**Redesign v2 · Mechanical assembly · All dimensions in mm**

Stand the column upright. **+Z** is up, **+X** points out through the Z rail toward the carriage deck, and **+Y** runs along the boom from the X motor to the idler. The machine calls travel along this boom the **X axis**. Dashed lines show assembly axes, not distances. Each detail has its own scale; the short rail, post and screw sections represent continuous stock.

> **Check Z screw-head height before fitting the housing.** The PCB face is only **0.60 mm** from the flat Z endbell. A nominal **0.80 mm** wafer head, as illustrated, interferes by **0.20 mm**. The installed projection must be **≤ 0.60 mm** just to sit flush; require positive clearance in the actual stack. Do not force the housing home or shift the PCB seat. Source a verified thinner head or stop for a design review.
>
> **Measure the X magnet gap.** The nominal X package-to-magnet gap is **0.0**; the Z gap is **0.7**. Check the actual IC and magnet heights, shaft end play and runout. Require positive clearance through a full turn and a valid sensor reading before operation. Stop if either package can touch the magnet.

## Print checklist and bed orientations

Use PLA+, **0.4 mm nozzle, 0.2 mm layers, 4 walls, 0 supports**. Use the bed-oriented [STLs](parts/) or [print STEPs](parts_print/) as supplied. `BED_FACE` is the outward face placed down when starting from an assembly-coordinate STEP; do not rotate a bed-oriented file a second time. Print ten designs, **eleven pieces**. Mass is the solid CAD estimate at 1.24 g/cm³, not a slicer or spool allowance.

| Check | Design | Qty | `BED_FACE` | PLA+ g each | Stage |
|---|---|---:|:---:|---:|:---:|
| ☐ | `Z-StepperMount` | 1 | +Z | 54.58 | 1 |
| ☐ | `Encoder-Housing-z` | 1 | −Z | 17.85 | 1 |
| ☐ | `ZaxisTopMount` | 1 | +Z | 37.20 | 2 |
| ☐ | `ZGantry` | 1 | −X | 29.44 | 3 |
| ☐ | `X-StepperMount` | 1 | +Z | 17.86 | 3 |
| ☐ | `Encoder-Housing-x` | 1 | −X | 17.80 | 3 |
| ☐ | `X-Carriage` | 1 | −Y | 34.95 | 4 |
| ☐ | `tabs` | 2 | +Z | 1.12 | 4 |
| ☐ | `X-Idler-Housing` | 1 | +Y | 24.37 | 5 |
| ☐ | `X-Idler-Slider` | 1 | +Y | 7.60 | 5 |
| | **Total (unrounded volumes)** | **11** | | **243.87** | |

Deburr the slot keys, teardrop entrances, nut pockets and belt teeth. Check the printed parts for warping and layer separation. Keep the small lands beneath the keeper feet flat. Never open a blind insert pilot all the way through.

## Master fastener and hardware BOM

**Render key:** teal = structural prints; orange = keepers and slider; grey = purchased components; green = PCB; gunmetal = screws; bright steel = nuts; gold = inserts; bronze = T8 nut. Screw lengths are measured **under the head**. SHCS means ISO 4762 socket-head cap screw; use coarse metric threads.

**† Stack-derived selections** are not supplier depth guarantees. Check thread form, usable tap depth and screw protrusion on the actual parts before tightening. The five stages use **46 screws/bolts**, **8 hex nuts**, **6 T-nuts** and **10 inserts**, without spares. Keep the thin PCB screws separate from the equal-length socket-head screws.

| Size and head | Qty | Stage and joint | Sizing check |
|---|---:|---|---|
| M3×6 SHCS † | 10 | 3: T8 flange ×2; 4: MGN12H ×4, keepers ×4 | 3.5 flange + 2.5 pilot; 2 web + 4 block; 3 keeper + 3 insert |
| M3×6 wafer head | 4 | 1, 3: AS5600 ×2 per board | Ø6 head; verify Z projection **≤ 0.60** and X clearance against 0.90 allowance |
| M3×8 SHCS † | 8 | 1: Z motor ×4; 3: X motor ×4 | 3 / 4 flange leaves 5 / 4 in motor |
| M3×12 SHCS | 2 | 1, 3: encoder pinch ×1 each | 11.6 across open clamp ears |
| M3×16 SHCS † | 2 | 3: mount fork | 12.3 through fork + 2.4 nut |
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
| DIN 934 M3, 5.5 across flats | 2 | 3: fork, +X pockets |
| DIN 934 M4, 7 across flats | 1 | 5: slider heel |
| DIN 934 M5, 8 across flats, 4 thick | 5 | 2: KFL08 ×2; 3: elbow feet ×2; 5: axle ×1 |
| M4 T-nut for 4040, slot 8 | 2 | 1: opposing side slots |
| M5 T-nut for 2020 V-slot | 2 | 3: boom root |
| M4 T-nut for 2020 V-slot | 2 | 5: boom tip |
| M3×3.0×4.5 brass heat-set insert | 10 | 1, 3: PCB ×2 and pinch ear ×1 per housing; 4: belt shelf ×4 |

| Purchased component | Qty | Stage / specification |
|---|---:|---|
| 4040 column | 1 | 1–2: 450 long, four M6 end taps on 30 × 30 pattern |
| `6709K302` Z rail and `6709K12` HGH15 block | 1 each | 1–3: 15 wide; audited rail spans Z −147 to +153. Check actual length, not the filename. |
| `6627T92` and `6627T91` NEMA 17 motors | 1 each | 1: Z; 3: X; 31 × 31 hole pattern |
| AS5600 PCB and Ø6 × 2.5 diametric magnet | 2 each | 1, 3: one pair per motor |
| `2764K135` flexible coupling | 1 | 1: motor to leadscrew |
| `97783A180` Ø8 × 300 leadscrew and brass T8 flanged nut | 1 each | 1–3: verify matching thread, lead and hand on the bench |
| KFL08, Ø8 bore (`Z-Rod-Bearing.stp`) | 1 | 2: unmodified purchased bearing, 36 ear spacing |
| 2020 aluminium 90° elbow | 2 | 3: indexed feet, one each side |
| 20 × 20 V-slot boom and MGN12 rail | 1 each | 3–5: 300 long, Y −30 to +270 |
| MGN12H long block | 1 | 4: 20 × 20 mounting pattern; grey C model is a visual proxy only |
| GT2 timing belt, 2 pitch × 6 wide | 1 run | 4–5: cut to actual routing after trial fit |
| GT2 drive pulley and 20T GT2 idler | 1 each | 3–5: verify drive pulley on shaft; idler Ø5 bore, 8.5 hub width, Ø18 flanges |

These counts cover the shown joints. Rail attachment kits, pulley retention, coupling hardware, magnet retention and electrical wiring belong to their respective purchased assemblies. The locked inputs do not define a separate rail screw schedule or a belt cut length. Verify those supplies before starting. The drive pulley and belt are routing prerequisites, not shown in the exploded plates.

### Bench preparation

- Isolate power and support the vertical load. Use a square, calipers, depth gauge, metric hex keys, small spanners, a temperature-controlled insert tool and a flat setting block. Keep rail blocks on their rails or transfer keepers.
- **Set all ten inserts before fitting hardware.** The order is thread × length × outside diameter. Hold the Ø4.00 pilot vertical. Start the 3.0-long insert squarely, warm it at the insert supplier's PLA setting and press slowly until flush. Withdraw straight, hold square until cool, then verify the thread by hand. The pinch ears and belt shelf have 4.0-deep pilots. The PCB pilots are 3.8 deep on Z and 3.5 on X, with Ø3.4 through relief below; keep this relief clear. Reject raised, tilted or spinning inserts. Never use screw torque to pull an insert into place.
- **Encoder pattern:** viewed in PCB coordinates, the 16.000 × 16.000 square has Ø3.35 locating pins at (−8, −8) and (+8, +8). Install the two board inserts in the opposite diagonal at (−8, +8) and (+8, −8). The wafer heads face the motor, never the outside of the deck. Keep the PCB flat and do not countersink it.
- Dry-fit metal threads before clamping plastic. Check that a head bears on its seat rather than the end of the screw bottoming out. Tighten opposing screws in small alternating steps. Do not use the motor, rail block or bearing as a lever to correct misalignment.

## Stage 1 · Z tower base

![Stage 1](guide/stage1_z_base_exploded.png)

1. **Prepare the column.** Put the Z rail on +X; leave its upper end accessible. Preload one **M4 4040 T-nut** in each ±Y slot. Slide the cradle on from an open end, keys in the side slots and relief around the rail. The T-nuts run **inside** the extrusion, not between screw heads and plastic. Align the side bores at Z −113.06 and start **2 × M4×12 SHCS**. Square the deck before snugging.
2. **Fit the Z motor.** Seat `6627T92` from below, shaft up through the deck. Fit **4 × M3×8 SHCS** from above. Start all four, then tighten diagonally. Fit `2764K135` and the Ø8 screw coaxially at X 61, Y 0. Verify the two shafts do not bottom against each other in the coupling. Leave the screw free to align at the top.
3. **Fit the Z encoder.** Set **1 insert** from the −X outer ear and **2 inserts** flush from the PCB seat inside the housing. Center and secure the magnet on the rotating axis. Feed the wires through the exit and face the IC toward the magnet. Lower the board over the two diagonal Ø3.35 pins onto all four bosses (seat Z = −152.200). From the motor side (+Z), fit **2 × M3×6 wafer-head screws** into the opposite diagonal. Snug alternately without bowing the PCB. Measure both head projections: **0.80 mm will not fit the 0.60 mm gap**. Proceed only if the screw heads clear the endbell.
4. Slip the housing squarely over the rear endbell, not over the motor case screws. Start **1 × M3×12 SHCS** from +X into the insert. Snug only until the collar resists movement; do not close the slit by force. Recheck magnet clearance.

## Stage 2 · Z top cap and bearing

![Stage 2](guide/stage2_z_top_exploded.png)

1. **Before closing the tower**, transfer the HGH15 block onto the rail and thread the brass nut onto the screw with its flange down. Support both for Stage 3. Do not let the block run off an open rail end.
2. Press **2 × DIN 934 M5 nuts** into the underside hex pockets, flats parallel to X. Their centers are X 60.95, Y ±18. A 4 mm nut sits about 1 mm proud of the 3 mm pocket. Hold the nuts in place while lowering the cap.
3. Engage the three keys with the column; the open side and roof relief clear the +X rail. The return ribs straddle the rail. Start **4 × M6×16 SHCS** down into verified M6 taps. The nominal Ø5.9 printed holes are close fitting: check free passage and actual threads before tightening.
4. Pass the screw through the unmodified KFL08. Fit **2 × M5×15 external hex bolts** down through its ears and the cap into the nuts. Center the bearing without side-loading the screw. Turn the screw by hand while progressively tightening the cap, bearing and coupling. Stop if torque rises or the coupling bends.

## Stage 3 · Z gantry and X drive root

![Stage 3](guide/stage3_z_gantry_x_drive_exploded.png)

1. **3A — Saddle.** With the block supported, seat the gantry back against `6709K12`. Insert **4 × M4×8 SHCS** from +X through the counterbores on the 26 × 26 pattern. Seat the nut flange from below. Use **2 × M3×6 SHCS** upward at X 61, Y ±8. **Leave the other two flange holes empty:** only the ±Y pair has Ø2.8 pilots. Do not drill the arch. The 2.5 engagement uses the full pilot depth; check the screw tips before seating.
2. **3C — Fork first.** Before obstructing access with an elbow, slide the fork over the saddle's −Y edge. Seat **2 × DIN 934 M3 nuts** in the +X traps. Drive **2 × M3×16 SHCS** from −X, through both cheeks and the saddle, at Y −24.5 and Z 29.91 / 39.91. Confirm that the nut flats cannot spin.
3. **3B — Boom.** Preload **2 × M5 2020 T-nuts** in the −X slot. Locate both elbow feet in the saddle grooves at Y ±21.5. From above, fit **2 × M5×14 SHCS** through the feet and saddle, with **2 × DIN 934 M5 nuts** below. Pass **2 × M5×8 SHCS** through the upright legs into the boom T-nuts. Square the boom to the column and tighten both brackets evenly.
4. **3C — Motor.** Seat `6627T91` behind the flange, shaft toward +X. Use **4 × M3×8 SHCS** from +X. Fit the drive pulley and align the belt centerline at X 85 before locking it to the shaft.
5. **3D — X encoder.** Set **1 clamp insert from −Z** and **2 PCB inserts** flush from inside the housing. The ears face −Y. Center and secure the magnet, route the wires and face the IC toward the magnet. Drop the board over the two diagonal Ø3.35 pins (seat X = 18.481). From the motor side (+X), secure the opposite diagonal with **2 × M3×6 wafer-head screws**. A 0.80 mm head leaves only 0.10 mm nominal endbell clearance. Trial-fit and physically measure the X magnet gap. If the heads and magnet clear throughout rotation, snug the **M3×12 pinch SHCS from +Z** and recheck.

## Stage 4 · X carriage and hard-stop belt lock

![Stage 4](guide/stage4_x_carriage_belt_exploded.png)

1. Set **4 brass inserts** into the upward-facing pilots at X 77.5 / 92.5 and Y 81.73 / 111.73 in the reference pose. Check that all four stop lands remain flat.
2. Mount the rail along the +X boom face. Use the physical **MGN12H**, not the grey MGN12C STEP proxy with 15 mm longitudinal pitch. Seat the carriage on the **20 × 20** pattern, shelf above the boom. Fit **4 × M3×6 SHCS** from +X through the recessed web. Move the carriage by hand; verify clearance under the shelf (nominal 0.34).
3. Dry-fit the two keepers. Leave both off while feeding the belt. Assemble the Stage 5 idler, then return here with it near the slack end of its stroke. Route the belt around the drive and idler without twisting. Bring one end to each rack from opposite directions, **teeth down**, backing up. Drop the teeth into the six grooves at each end; do not overlap the tails.
4. Put each orange keeper tongue down over the belt. Start **2 × M3×6 SHCS per keeper** and alternate until both feet contact the hard stops. If a foot rocks or stands proud, lift the keeper and re-index the belt. **Do not use the keeper screws to tension the belt.**

## Stage 5 · X idler and belt tension

![Stage 5](guide/stage5_x_idler_exploded.png)

1. Insert **1 × DIN 934 M4 nut** through the open end of the orange clevis against its heel. Slide the empty clevis, heel first, into the housing from −Y. Start the **M4×25 tension SHCS** from the +Y end to retain it.
2. Load **2 × M4 2020 T-nuts** into the boom's −X slot. Slide the housing onto the +Y tip, engaging the top, bottom and side keys. Secure from −X with **2 × M4×8 SHCS** at Y 251.4 / 264.2. Confirm the housing is square and the rail end is clear.
3. Move the slider to full extension, axle center Y 289. Drop the **20T GT2 idler** through the top window between the integral pads. Load **1 × DIN 934 M5 nut** from +X and the **M5×20 axle SHCS** from −X through the access slot, cheeks and bearing. Secure it and verify free rotation without flange rub.
4. Back off the tensioner while moving the axle toward Y 279; keep the M4 threads engaged. Fit the belt as in Stage 4. Turn the end screw clockwise in small increments to pull the slider toward +Y. The available stroke is **10 mm**, Y 279–289. If the belt is loose at the limit, reset the belt ends with the tension released; do not force the heel against the housing.
5. Set tension to the belt supplier's specification. Verify that the belt runs centrally on both pulleys and does not saw across a window edge. Recheck after several slow hand traverses.

## Final inspection before powered motion

- [ ] Remove tools and temporary restraints only after supporting the Z load. Confirm the carriage, fork, T-nuts, bearing nuts, coupling and axle are secure; no plastic cracks or lifted inserts.
- [ ] Traverse slowly by hand through the intended range. Check both boom extremes at both Z extremes (reference offsets: X travel along Y −75 to +125; Z −65 to +70). Stop before any contact, rail overrun, wire strain or binding.
- [ ] Check the belt line with a straightedge. The nominal 20T upper tangent is near Z 32.99, below the carriage's approximately Z 39.5 pitch line. Verify the actual approach angles and clearance throughout travel; do not use extra tension to hide misalignment.
- [ ] Confirm both boards are positively retained, both magnets secure and concentric, and the **physical X gap is positive** throughout rotation. Check sensor status and angle continuity independently before enabling motor motion.
- [ ] After these checks, jog slowly away from the stops. Recheck fasteners, belt tracking, pulley retention and sensor readings after the first cycles.
