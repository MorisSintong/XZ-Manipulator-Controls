# XZ manipulator wiring references

Open either page directly from disk (`file://`) with JavaScript enabled. No server, build or network connection is needed.

- **[3D Three.js Workbench](index.html)** — keep `vendor/three-bundle.js`, `vendor/cad-models.js` and `vendor/cad-manipulator.js` alongside the page. Use a WebGL 2 browser. Drag to orbit, right-drag to pan and scroll to zoom, or focus the canvas and use the arrow and +/− keys. Choose a subsystem to isolate its harness, then select a CAD part for its source path or a wire for its endpoints. Select **X_Carriage_Optimal** for a close-up of the head. **Reset View** restores the overview. Labels and illustrative signal flow can be switched off.
- **[2D Bench Schematic Atlas](2d-atlas.html)** — inspect the system map and detail drawings, check jumpers, or search the 78-pin table by header, GPIO, signal, color or subsystem. This view does not require WebGL.

## Offline CAD assemblies

The workbench decodes ten embedded GLBs in memory, at one scene unit per millimetre. The full [XZ manipulator](../../Hardware/CAD/Wiring_Parts/xz_manipulator_full_optimal.step) stands beside the controls. Its 4040 column, 2020 boom and [36T:36T X_Carriage_Optimal](../../Hardware/CAD/Production/X_Carriage_Optimal/variants/ratio_1_to_1/optimal_xcarriage_asm.step) share one installed assembly (185.7 × 525.6 × 414.2 mm, Y up). The motors, encoder boards and M12 probe are part of that assembly, not loose copies.

| Bench connection | Installed endpoint |
| --- | --- |
| MOTOR0 / MOTOR1 | X / Z NEMA 17 motors |
| MOTOR2 (MOTOR2_1 header) · TMC2240 | R-axis NEMA 11, 28 × 28 × 34 mm, on X_Carriage_Optimal |
| J73 · I2C1 | X AS5600 |
| J43 · I2C4 + J35.3 supply | Z AS5600 |
| J40 · PROBE / PC5 | M12 PNP probe cable on the Z-limit bracket |
| Vacuum solenoid | Suction nozzle, shown as a thick turquoise pneumatic line without signal pulses |

The harnesses follow the assembly’s local contact centres into the scene. Each bundle ends at the corresponding socket, pad group or cable entry; the R motor uses its rear cap centre. The 6 mm OD PU hose terminates at the top of the installed PU stub. The vacuum path illustrates function, not a fitting specification. Confirm the valve port assignment on the installed manifold.

The remaining project STEP models are:

- `Hardware/BIGTREETECH-OCTOPUS-Pro/3D/Octopus_Pro - beta.stp` and `Hardware/BIGTREETECH-Stepper-Motor-Driver/TMC2240/3D/TMC2240_V1.0.step`. The board model already includes driver assemblies, so the TMC2240 appears on a separate detail pad beside MOTOR0. The populated beta model is **not** a socket installation guide: leave MOTOR3 and MOTOR7 empty.
- Seven nominal equipment models in [`Hardware/CAD/Wiring_Parts/`](../../Hardware/CAD/Wiring_Parts/): `relay_4ch_24v.step`, `omron_plc_cp1e.step`, `spare_panel_relay.step`, `psu_24v_lrs350.step`, `vacuum_solenoid_valve.step`, `estop_b1_box.step` and `nucleo_f446re.step`.

The layout is an exploded wiring reference, not a mounting plan. Flat termination labels identify the external host, USB-UART adapter and protected valve driver. At J26, connect **pin 8 (PD5 TX) to host RX** and **pin 10 (PD6 RX) to host TX**; use pin 6 for ground and leave pins 2 and 4 open.

The colored V1.1 pin graphic reverses the J26 TX/RX labels. Follow the V1.1 schematic (sheet 5) and the wiring specification instead.

## Before wiring

The [wiring specification](../hardware/wiring.md) (§7.1) governs the relay harness. Connect **J64 `HE0-`, `HE1-`, `HE2-`, `HE3-`** (`PA0`, `PA3`, `PB0`, `PB11`) to `IN1`–`IN4` respectively. With the driver sockets at the top, use the right-hand terminal of each pair. Set all four H/L jumpers to **L**. Leave `HE0+`–`HE3+` (fixed 24 V `V_FUSED`) and relay NC contacts open. J58–J61 are not required; do not use `BED_OUT` / `PA1`.

`xz_board.h` is aligned for `XZ_PLC_IN` on `J33` / `PG11` active-LOW (`GPIO_PULLUP`), Ready on `PA0` (`HE0-`), and Vacuum on `PA3` (`HE1-`, 15 s cutoff). `PB0` (`HE2-`) and `PB11` (`HE3-`) are provisioned in hardware only; CH3 and CH4 firmware logic is pending. Use the isolated panel relay dry contact on `J33` and reserve `J40` / `PC5` for the PNP probe. `B1` is a firmware stop, not the industrial safety chain.

Disconnect power before wiring. The harness shows functional connections, not fabrication dimensions or a certified terminal layout. The beta board and nominal equipment models simplify some sockets and cable entries. Verify the installed parts, encoder pad labels, PLC terminals, coil pairs, connector orientation and jumper positions against their silkscreens and schematics. Wire colors are illustrative except for the specified brown, blue and black probe leads.
