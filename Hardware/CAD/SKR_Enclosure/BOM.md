# Octopus Pro enclosure · bill of materials

[Ordering workbook](SKR_Enclosure_BOM.xlsx) · [Exploded assembly](Exploded.png) · [Fit sections](Section.png) · [Open tray](Board.png) · [Closed case](Assembly.png)

All dimensions are in millimetres. One stationary, ventilated low-voltage enclosure needs two prints, one controller, a mounting panel and **36 fastener pieces**. The [FreeCAD assembly](XZ_Octopus.FCStd) includes the BTT beta reference and the hardware. The [STEP](XZ_Octopus.step) contains only the two printable shells in assembly orientation. The mounting panel, wiring and heatsink allowances are not supplied parts.

## Order list

Quantities include recommended spares in **Order** only. Confirm socket geometry, length under the head and insert pilot requirements with the supplier. Search terms and blank IDR price inputs are in the workbook; no prices or inventory are assumed.

| # | Joint | Item | Exact specification | Required | Order | Fit and ordering notes |
| --- | --- | --- | --- | ---: | ---: | --- |
| 1 | Lid + PCB | M3 heat-set insert | Brass, Ø4.6 × 5.7, M3 × 0.5 | 8 | 10 | Ø4 pilot. Set four flush at the pin tops and four flush on the underside. |
| 2 | Lid | M3 × 25 DIN 912 | Black steel, Ø5.5 × 3 head, 2.5 hex | 4 | 6 | 5.70 engagement. Tip 0.80 past brass, 3.50 above pocket bottom. |
| 3 | Lid | M3 DIN 125 washer | Steel, Ø3.2 ID × Ø7 OD × 0.5 | 4 | 6 | One under each lid head. Do not omit. |
| 4 | PCB | M3 × 12 DIN 912 | Black steel, Ø5.5 × 3 head, 2.5 hex | 3 | 5 | All except M9. Engagement 5.269 beta / 4.40 nominal PCB. |
| 5 | PCB | M3 insulating washer | Nylon, Ø3.2 ID × Ø5.5 OD × 0.5 | 3 | 5 | Minimum regular washer clearance 0.876. Do not fit Ø7 DIN 125 on the board. |
| 6 | PCB M9 | M3 × 14 nylon socket screw | Insulating PA66, DIN 912 form, Ø5.5 × 3 head, 2.5 hex | 1 | 3 | Front right only. Engagement 4.769 beta / 3.90 nominal. Check J84 physically before use. |
| 7 | PCB M9 | Relieved nylon spacer washer | Ø3.2 ID × Ø5.5 OD × 3.0, cut flat 0.25 forward of axis | 1 | 3 | Custom cut; keep rear segment. Face flat toward J84. Minimum beta clearance 0.366. |
| 8 | Panel | M5 × 12 DIN 912 | Black steel, Ø8.5 × 5 head, 4 hex | 4 | 6 | Through a 5 ear, 1 washer and 1.5 panel. Tip projects 0.5 past nut. |
| 9 | Panel | M5 DIN 125 washer | Steel, Ø5.3 ID × Ø10 OD × 1 | 4 | 6 | One under each head. Ø11 access through the gussets. |
| 10 | Panel | M5 DIN 934 hex nut | Steel, 8 across flats × 4, M5 × 0.8 | 4 | 6 | Full 4.00 engagement. Provide tool access behind the panel. |

## Interfaces to provide

| # | Item | Specification | Role | Check before assembly |
| --- | --- | --- | --- | --- |
| 1 | BTT Octopus Pro | 160 × 100 nominal, M3 datums 150 × 90, 5 from edges | PCB on four 8 mm posts | Confirm actual board thickness, J84 and USB overmoulds against FitGauge. |
| 2 | Stationary mounting panel | 1.5 thick with four M5 clearance holes on 160 × 150 centres | Behind 5.8 × 11 slotted ears | Supply separately. Clear screw tips to Z = −6.0 and allow rear nut access. |

The case body is 186 × 130 × 50; the printed assembly spans 197 × 168 × 50. With hardware the vertical range is −6.0 to +53.5. The 1.5 panel is the design interface for this specific nut and screw stack, not a requirement to use sheet metal for the printed case. Recalculate engagement before substituting a different mounting stack.

## Print list

One copy each. The gauge is a fit trial, **not** part of the finished assembly. Volumes are B-rep material volumes before infill. Masses are solid equivalents at 1.24 g/cm³ PLA+ and 1.27 g/cm³ PETG, not slicer predictions; they exclude skirts, brims and waste.

| Part | Size X × Y × Z | Volume (mm³) | PLA+ (g) | PETG (g) | Bed face in STL | Print notes |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Tray | 197 × 168 × 32 | 149843.733 | 185.81 | 190.30 | Floor, Z = 0 | Upright. Supports OFF. Keep Ø4 pilots and 5 × 2.6 tie tunnels clear. |
| Hood | 186 × 130 × 20 | 76367.052 | 94.70 | 96.99 | Outer roof, Z = 50 | Inverted in STL. Supports OFF. Do not fill vents or the two framed reveals. |
| FitGauge | 168 × 102 × 26 | 16107.793 | 19.97 | 20.46 | Flat rail, Z = 0 | Print first, supports OFF. Test the posts, ports, insert fit and bridging. |

[Tray.stl](Tray.stl) · [Hood.stl](Hood.stl) · [FitGauge.stl](FitGauge.stl). Start with PETG, 0.4 nozzle, 0.2 layers, four perimeters and five skins. Use normal bridge detection and tune cooling on the gauge. The port shoulders limit the longest flat bridge to 12.6; the tie tunnels bridge 5. No sacrificial supports are designed in. Check first-layer expansion and flatness before installing hardware.

## Assembly order

Follow the numbered leaders in [Exploded.png](Exploded.png). Each dashed axis joins one stack. Switch off and disconnect the controller before handling it.

| Step | Operation | Procedure | Check before continuing |
| ---: | --- | --- | --- |
| 1 | Prepare the tray | Trial-fit the gauge, print both shells, and deburr the ports, slots and pilots. | The PCB seats flat without rocking. Confirm plug access and a clear J84 relief. |
| 2 | Set the PCB inserts | Press four brass inserts from the flat underside with a heat-set tool. Cool before turning the tray over. | Flush at Z = 0. Pilot depth 6.4. Check for proud brass and displaced plastic. |
| 3 | Set the lid inserts | Heat-set the other four from above into the locating pins. | Flush at Z = 32. Pilot depth 10. Preserve the Ø7.6 locating surfaces. |
| 4 | Mount to the panel | Pass four M5 × 12 screws and washers through the ears and panel. Fit the four nuts behind the panel. | Align the slots, support all ears and tighten evenly. Leave access to the cable saddles. |
| 5 | Seat the Octopus Pro | Lower the PCB with motor connectors to the rear, power left and ports right. Align all four holes. | Inspect J84 pins above and below M9. Do not bend pins or force the board over a post. |
| 6 | Secure the PCB | Fit three M3 × 12 screws with thin nylon washers. At M9 fit the relieved 3 mm spacer and M3 × 14 nylon screw. | Flat toward front. Tighten lightly, without bowing the PCB. Check pin clearance and no protrusion below Z = 0. |
| 7 | Register the hood | Connect and strain-relieve looms on the eight saddles as needed. Lower the hood over all four locating pins. | Check all routes, the amber guard, driver stack, D27 sight line and split. No wire may cross a seating face. |
| 8 | Close the hood | Start four M3 × 25 screws with Ø7 washers. Tighten in a cross pattern. | Check the split closes evenly at Z = 30. Keep all vents open and verify temperatures under load. |

## Fit limits

- **M9 is not interchangeable with the other PCB joints.** The beta STEP shows a 0.73152-thick open shell with artwork instead of drilled holes. Its J84 pins clash with a standard Ø5.5 head at normal washer height. Make the special spacer by cutting the Ø5.5 ring along a chord at local Y = −0.25 and retaining Y ≥ −0.25. The head rises above J84. The nominal Ø3 shank-to-pin gap is only **0.066 mm** in the beta model; not a tolerance allowance. Use an insulating screw and verify actual clearance before tightening or energizing. If a pin touches or the spacer tips, stop and resolve the board-specific fit.
- The modeled PCB fasteners seat on the **beta** surface at Z = 11.93152. The three standard tips end at +0.43152 and M9 at +0.93152. For a nominal 1.60 PCB, tips end at +1.30 and +1.80. Engagement is axial overlap of nominal thread envelopes, not a pull-out rating. Only insert teeth intentionally displace pilot plastic.
- The sections show separate local cuts. Driver clearance uses a nominal 1.60 PCB and 28 stack, not a supplied heatsink: roof underside Z = 47 leaves **6.20**. Open roof area above drivers 0–2 is 62.6%, 52.6% and 59.8%, respectively. Check real wiring and heat dissipation; a passive enclosure is not thermal qualification. See the [system integration notes](../../../docs/hardware/bom_and_mechanics.md) for cooling limits and terminal access.
