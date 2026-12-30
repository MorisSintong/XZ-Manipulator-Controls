# Bill of Materials & Mechanical Specification

**Project:** 2-Axis (XZ) Cartesian Manipulator & Vision-Based Sorting Conveyor  
**Undergraduate Thesis:** Integrasi Computer Vision dan Sistem Sortasi Konveyor untuk Pengendalian Kualitas Komponen Kapasitor Berdasarkan Polaritas  

---

## 1. System Overview & Gantry Kinematics

The physical sorting manipulator is a 2-Axis Cartesian Robot operating in the vertical-longitudinal plane ($X$ and $Z$ axes):
- **$X$-Axis (Horizontal / Conveyor Transverse):** Moves the end-effector across the conveyor belt width to align with detected capacitors or sorting bins.
- **$Z$-Axis (Vertical / Pick-and-Place):** Lowers and raises the pneumatic suction gripper toward the conveyor bed.
- **End-Effector:** Integrated pneumatic vacuum suction cup (`FESTO VASB-15-1/8-PUR-B`) rotated by an open-loop NEMA 11 stepper ($R/\theta$ axis, `36T:36T` 1:1 spur gear pair) for continuous angular polarity correction ($\pm 180^\circ$).

```text
                  +===============================+
                  |       X-Axis Linear Rail      |
                  +===============================+
                                  |
                                  v  [X-Carriage]
                         +-----------------+
                         |  Z-Axis Column  |
                         |   (Lead Screw)  |
                         +-----------------+
                                  |
                                  v  [Z-Stage]
                         +-----------------+
                         | Reorientation   |
                         | Servo Motor     |
                         +-----------------+
                                  |
                                  v
                        ( Vacuum Suction )
                               (Cup)
                                 |
                                 v
               === [ Moving Conveyor Belt ] ===
```

---

## 2. Mechanical Hardware Specifications

| Component | Specification | Description |
| :--- | :--- | :--- |
| **X-Axis Drive** | GT2 Timing Belt (2 mm pitch, 6 mm width) / Linear Guide Rail | High-speed horizontal positioning |
| **X-Axis Resolution** | 20-tooth GT2 Pulley (40 mm/rev) | **640 µsteps/mm** @ 1/128 microstepping (`xz_config.h`; 80 steps/mm @ 1/16) |
| **Z-Axis Drive** | T8 Lead Screw (8 mm diameter, 2 mm pitch, 4-start, 8 mm lead) | High holding force against gravitational sag |
| **Z-Axis Resolution** | 8 mm advance per revolution | **3,200 µsteps/mm** @ 1/128 microstepping (`xz_config.h`; 400 steps/mm @ 1/16) |
| **Measured Travel Span** | **$X$: 224.0 mm, $Z$: 93.6 mm** (rail length 300 mm) | Software safe defaults: $X$ 10.0–213.9 mm, $Z$ 5.0–88.6 mm (`xz_config.h`) |
| **End-Effector Gripper**| Pneumatic Suction Cup (`FESTO VASB-15-1/8-PUR-B`, Ø15 mm) + `MPCF 06-01` G1/8 | Non-destructive capacitor pick-up with Ø6 mm OD PU hose loop |
| **End-Effector Rotation**| **NEMA 11 Stepper** (`28×28×34 mm`) + **`36T:36T` (1:1)** spur gear (`X_Carriage_Optimal`) | Driven open-loop by 3rd TMC2240 on `MOTOR2_1` (`TIM23`, `25,600 µsteps/rev`, supersedes early `MG90S`/`SG90` proposal baseline) |

---

## 3. Electrical & Actuator Bill of Materials (BOM)

| Subsystem | Part Name | Manufacturer / Model | Quantity | Operating Specs |
| :--- | :--- | :--- | :---: | :--- |
| **MCU Board** | SKR Octopus Pro V1.1 | BIGTREETECH `SKR Octopus Pro V1.1` with STM32H723ZET6 | 1 | Arm Cortex-M7 up to 550 MHz (configured at 400 MHz in `MotionFirmware`), 512 KB Flash, 564 KB RAM (`ST DS13313`, external, not bundled in repo) |
| **Stepper Drivers** | TMC2240 Stepper Driver | BIGTREETECH (BTT) / MKS TMC2240 v1.0 (SPI Mode) | 3 | 4.5–36 V DC (`VS` abs max 41 V), up to 3.0 A peak / 2.1 A RMS (`R_REF = 12 kΩ`, `ADI TMC2240 Datasheet` Rev. 2, pp. 1, 11, 46–48; `BTT TMC2240 v1.0 User Manual` p. 4); sockets `MOTOR0` (X), `MOTOR1` (Z), `MOTOR2_1` ($\theta$) on shared `SPI1` |
| **Position Feedback** | Magnetic Rotary Encoders | ams-OSRAM / Infineon `AS5600` Breakout Module | 2 | 12-bit contactless rotary encoder (4096 counts/rev, ±1° system INL, fixed 7-bit I2C `0x36`; `ams/Infineon AS5600 Datasheet` v1-06, pp. 8, 10), dual hardware I2C buses (`I2C1` on `PB8`/`PB9` `J73`, `I2C4` on `PB6`/`PB7` `J43`) |
| **Z lower travel detector** | M12 Inductive Probe (PNP NO, 5–36 V) | Industrial M12 inductive sensor (PNP NO; verify unit) | 1 | [Adjustable holder](#6-z-lower-travel-detector). Wired to **`J40 / PROBE / PC5`** (12 V via `J38`, `J84` removed, onboard `R46` + `EL357C` optocoupler; `docs/hardware/wiring.md`). |
| **Motors** | Bipolar Stepper Motors | NEMA 17 (`6627T91` X, `6627T92` Z; 1.5–1.8 A/phase) + NEMA 11 (`28×28×34 mm` R/θ) | 2 + 1 | $1.8^\circ$ step angle (200 full steps/rev); 128 µstep production profile (`25,600 µsteps/rev`) |
| **Pneumatics** | Vacuum Generator / Ejector | Venturi Vacuum Ejector + Solenoid Valve (12V/24V) | 1 | Fast-response vacuum pull and blow-off release |
| **Power Supply** | Industrial SMPS | 24V DC, 10A (240W) | 1 | Powers stepper drivers, PLC, and solenoid valves |
| **Logic Supply** | Step-down Regulators | 24V ➔ 5V (3A) and 5V/24V ➔ 3.3V | 1 set | Powers auxiliary 5V loads and 3.3V logic/sensors as required |
| **Vision Camera** | Overhead Inspection Camera | **Hikrobot `MV-CE050-30UC`** (USB3 Vision / MVS SDK) | 1 | `BayerGR8`, 2×2 hardware binning (`1296×972`), `8 ms` exposure, `0 dB` gain, `28.86 FPS` live (`UserSet1`) |
| **Conveyor PLC** | Programmable Logic Controller| Panasonic `FP0H-C32T` | 1 | 16 DI / 16 DO sinking transistor PLC (`X0`–`X4`, `Y000`–`Y004`) for conveyor motor, Cylinders A/B, Vacuum & `PG11` panel relay |

---

## 4. Pneumatic & Solenoid Gripper Control

The vacuum suction request is issued from STM32 **`PA3` (`J64 HE1−`, onboard `HY1904C` low-side MOSFET)** through CH2 of the **4-channel 24 V active-LOW relay module** (`docs/hardware/wiring.md`), with a hard firmware ceiling of `XZ_VACUUM_MAX_ON_MS = 15,000 ms`:

```text
    STM32 PA3 (J64 HE1−) ➔ 4-Ch 24V Active-LOW Relay (CH2) ➔ FP0H X4 → Y000 (flyback-protected) ➔ 24V Solenoid Valve ➔ Venturi Ejector
```

- **Pick Action:** `PA3` asserts HIGH (`HE1−` pulls low) $\to$ relay closes $\to$ solenoid valve energized $\to$ Venturi generator creates vacuum (`150 ms` grip dwell).
- **Drop/Sort Action:** `PA3` de-asserts LOW $\to$ solenoid de-energized $\to$ atmospheric bleed opens (`100 ms` release dwell) $\to$ capacitor drops into sorting bin.

## 5. Octopus Pro V1.1 controller enclosure

[FreeCAD assembly](../../Hardware/CAD/SKR_Enclosure/XZ_Octopus.FCStd) · [Two-shell STEP](../../Hardware/CAD/SKR_Enclosure/XZ_Octopus.step) · [Fit gauge](../../Hardware/CAD/SKR_Enclosure/FitGauge.stl) · [Tray](../../Hardware/CAD/SKR_Enclosure/Tray.stl) · [Hood](../../Hardware/CAD/SKR_Enclosure/Hood.stl)

This is a **ventilated, low-voltage prototype** for the stationary frame, not a sealed or safety-rated cabinet. Keep the PSU, mains, PLC, valve driver and moving cable loads outside. Mount away from the gantry travel, conveyor debris, liquid and loose conductive parts. Allow space for plug withdrawal, wire bends and unobstructed airflow.

### Fit before printing both shells

1. With power off, print **FitGauge.stl** first. It reproduces the board seats and right-side wall, not the full load-bearing tray. Use the [BTT size drawing](../../Hardware/BIGTREETECH-OCTOPUS-Pro/Hardware/BIGTREETECH%20Octopus%20Pro%20-%20SIZE.pdf) orientation: motor plugs at the back, power on the left. Expect 160 × 100 mm, four holes on 150 × 90 mm centres, 5 mm in from each edge. Verify M3 clearance and screw head space against the terminal block.
2. Check all four seats touch without bowing the board. Try the actual USB-C and USB-A overmoulds, microSD insertion/ejection and recessed reset with a blunt nonconductive tip. The FreeCAD assembly embeds BTT’s [complete beta STEP](../../Hardware/BIGTREETECH-OCTOPUS-Pro/3D/Octopus_Pro%20-%20beta.stp), registered by M9–M12 and seated on the 8 mm posts. Toggle **Hood** to see it. The STEP represents the PCB as a 0.732 mm shell with mounting artwork, not drilled mounting holes. The case still budgets 1.6 mm for the production PCB. The beta’s RJ11 is not a required port: [V1.1 changed CAN to a two-pin header](../../Hardware/BIGTREETECH-OCTOPUS-Pro/README.md).
3. **Check the front-right mounting screw before installing it.** In the beta STEP, J84’s horizontal pins foul a 6 mm screw head at M9. The [V1.1 board photo](../../Hardware/BIGTREETECH-OCTOPUS-Pro/Hardware/BIGTREETECH%20Octopus%20Pro%20V1.1-Pin.jpg) shows different geometry there. Verify the screw, washer and post clear the actual header and solder joints. Do not clamp against pins or energize with a metal-to-pin contact.
4. Measure the installed driver + heatsink stack from the PCB top. The low-profile hood allows 34.2 mm to the underside of the roof, leaving **6.2 mm over a 28 mm stack** and 12.2 mm above a 22 mm plug. These are fit allowances, not components added to BTT’s model. Keep wiring off the heatsinks. Check the actual lead bends before tightening the hood. To regenerate, close the document and run `freecadcmd -c "import runpy; runpy.run_path('Hardware/CAD/SKR_Enclosure/enclosure.py', run_name='__main__')"` from the repository root with BTT’s STEP present. This replaces the CAD and print files. The exported STEP contains only the two enclosure shells.

### Parts and assembly

- **Print** one tray and one hood as exported (floor and exterior roof on the bed). Suggested starting point: PETG or ASA, 0.4 mm nozzle, 0.2 mm layers, four perimeters, five top/bottom layers. Check the side-port bridges in the slicer and add local support if necessary. Deburr all openings. Body 186 × 130 × 50 mm; overall 197 × 168 × 50 mm including feet and tie saddles, excluding fastener heads, wires and plugs.
- **Fasteners:** eight M3 heat-set inserts (4.6 mm OD × 5.7 mm long, nominal 4.0 mm pilot — match to the insert maker and test in the gauge); four M3 × 12 PCB screws with thin insulating washers ≤6 mm OD; **four M3 × 25 lid screws with 0.5 mm washers**. Do not reuse the longer lid screws from the tall hood. Before mounting the tray, set the four PCB inserts flush from the **flat underside**. The relieved front-right seat clears the J84 solder pins. Check that the pins miss the seat and screw, and no metal projects below the base. Set the four lid inserts flush from the **tops of the locating spigots**. Do not bottom out screws or force the board.
- **Mount** the tray with four M5 fasteners and washers to a panel or matching T-nuts on two stationary rails. Four 5.8 × 11 mm slots in 5 mm tabs, centres 160 × 150 mm, travel along the 150 mm direction. Choose fastener length to suit the actual panel/slot. Do not rely on a single cantilevered tab.
- **Passive cooling:** keep all four vented walls and the 13 roof slots above drivers 0–2 clear. Reducing the air gap over the heatsinks from 20.2 to 6.2 mm can restrict natural convection even with more side openings. The [TMC2240 manual](../../Hardware/BIGTREETECH-Stepper-Motor-Driver/TMC2240/Hardware/BIGTREETECH%20TMC2240%20v1.0%20User%20Manual.pdf) requires active cooling above 1.2 A or above 24 V; do not use this passive setup beyond those limits. The [loaded bench record](../testing/records/rtt_assembled_full_diagnostics_20261210/README.md) reports a 78.2 °C Z-driver plateau, **not** a qualification of the closed enclosure. Before unattended operation, run a supervised loaded cycle with the hood fitted and confirm all three driver temperatures stabilize within their operating limits.

### Screw-terminal access with the hood fitted

Disconnect 24 V and USB and verify the board is unpowered. The rounded L opening gives a straight screwdriver path to all eight **J67** power screws and all eight **J64** heater screws. Feed the power leads from the left and HE0–HE3 leads from the front. Use a slim shaft with at least 30 mm of reach below the handle. The CAD checks use a 6 mm shaft over J67 and a 4 mm shaft over J64; match the tip to the actual screw. Verify polarity on the silkscreen, not the beta STEP. Only MAIN POWER is required for [this project’s supply configuration](wiring.md).

The amber terminal guard is absent from the beta model. The roof clears a 24.5 × 82 mm straight lift; check your guard’s release and swing with power off. If it binds, remove the hood rather than forcing it. Refit the guard before power-up. Keep tools, wire strands and debris out of the opening. Use the revised tray and hood together: the Ready/vacuum gate moved 5 mm to clear HE3.

### Lay-in cable map

Looking down with the motors at the back, lay the connected looms in the open tray. Use ties up to 4 mm wide through the transverse tunnels below the cables; anchor moving harnesses independently on the machine. Sleeve abrasion points, keep signals away from motor/power wiring, and leave the D27 sight line clear under the leftmost slot in the shorter roof bank.

| Edge, left to right | Loom | Clear opening (mm) |
| :--- | :--- | :--- |
| Left, front half | BED OUT / BED POWER | 39 × 16 |
| Left, rear half | Fused 24 V MAIN POWER pair (tie saddle) / MOTOR POWER | 39.5 × 16 |
| Back | X, Z, θ at MOTOR0, MOTOR1, MOTOR2_1 | 10 × 12 each |
| Back, right | X encoder J73 and optional USART2 J26 | 22 × 12 |
| Front, left | HE0–HE3 | 46.5 × 17.5 |
| Front | Spare (`J50`/`J51` unused; Ready & Vacuum routed via `J64 HE0/HE1`) | 18 × 12 |
| Front, centre | Z encoder `J43`/`J35` (`I2C4`) and removable `J72` SWD/RTT lead | 22 × 12 |
| Front, right | E-Stop `J34` (`STOP7`/`PG15`), PLC dry-contact `J33` (`STOP3`/`PG11`), and Z probe `J40` (`PROBE`/`PC5`) | 18 × 12 |

Connect J72 and set jumpers with the hood off. Before closing, check that no leads sit on a locating pin or cover the heatsinks. Verify LED visibility and interlock operation before unattended use. The STOP7 software input does not replace the external emergency-stop chain.

## 6. Z lower travel detector

[Production set](../../Hardware/CAD/Production/README.md) · [Installed holder STEP](../../Hardware/CAD/Production/Frame/parts/Z-Limit.step) · [Print STL](../../Hardware/CAD/Production/Frame/parts/Z-Limit.stl) · [Generator](../../Hardware/CAD/Production/Frame/zlimit_v2.py) · [Installed view](../../Hardware/CAD/Production/Frame/zlimit_v2_mated.png)

Use the **side of the moving Z block** as the target. The fixed switch looks across the direction of travel, not up into the descending boom. Overtravel passes the nose rather than hitting it. No moving cable, adhesive, drilled bearing or added flag. This measures boom position, **not** belt height, nozzle compression or part height. A different cup, payload, belt or boom deflection can change the first contact height.

The [NX assembly](../../Hardware/CAD/Archive/Baseline/FullAsm.stpx) uses a 6709K12 surrogate for the HGH15. Its unobstructed side land measures 16.25 × 37.90 mm at CAD Y = 16.59. The 12 mm nose is centred at X = 33.5. Verify this face is present, ferrous, wide enough and clear of protruding screws on the actual block. The [Lorentzzi example](https://lorentzzi.com/products/proximity-sensor/inductive-proximity-sensor/lj12a3-4-z-bx-3-wire-inductive-proximity-sensor/) specifies a non-flush 4 mm sensor with a 15 × 15 × 1 mm steel test target. [Finglai](https://www.finglai.com/products/sensors/cylinder-proximity-sensors/M12-4mm/LJ12A3-4-Z_BX.html) lists M12 × 1 × 60, a 0–3.2 mm setting range and different supply variants. **4 mm is not the stopping distance.** Verify the actual label, thread, cap length, supplied nuts and sensing response.

### Fit and adjust

1. Isolate energy and support the vertical load independently. Print **Z-Limit.stl** once in its supplied bed orientation. Check the 12.6 mm bore and 5.6 mm screw holes. Use a measured 2 mm plastic shim. Neither the shim nor any sensor hardware is a moving target.
2. Fit two slot-8 M5 roll-in nuts to the 40 × 40 column face **opposite the X motor**, on the side the long boom extends toward (+Y). Use two M5 × 35 socket screws with 1 mm washers, 32 mm apart vertically. The 7.6 × 3 mm locating rib enters the 8.3 mm throat. The reference nut is 13 × 15 × 5 mm; check seating, thread engagement and no bottoming on the actual profile. Do not force a different slot series. The rib prevents twist; clamping friction retains height. The V notch marks the switch centre for a witness line across the post.
3. Fit the LJ12 with its supplied M12 nuts and washers **one pair on either side of the ear**. Keep the non-flush nose proud and the lead stationary. With the centre of the long metal land opposite it, use the removable **2 mm** shim to set the lateral gap. Counterhold the nuts, remove the shim, check alignment again and secure the cable to the pillar with slack for adjustment. Check full passage of end seals, screws, the gantry plate and all cables. No part should touch the sensor. Do not tighten against the blue cap or rely on plastic threads.
4. Loosen both M5 screws just enough to slide the mount vertically for trip adjustment. Move **up** to trip earlier on descent. Retighten, witness-mark and recheck the gap. The screw adjustment sets height; barrel projection sets clearance. The drawing's station height is illustrative, not a calibrated set point.

### Prove detection before relying on it

- **Not an installed interlock.** The holder alone cannot stop motion. [XZ-Firmware](../../MotorControls/MotionFirmware/Apps/xz_firmware/README.md) has an unverified Z direction, and its StallGuard homing is not this detector. Do not run two-end homing into the conveyor. Per [`wiring.md`](wiring.md), the PNP inductive probe wires to **`J40/PROBE/PC5`** (onboard `EL357C` optocoupler, `12 V` via `J38`, `J84` removed), while the PLC trigger uses an isolated dry contact on **`J33/STOP3/PG11`**. Never feed an unconditioned industrial output directly to a 3.3 V pin. A normally open sensor can read *clear* with a broken cable or lost supply. Provide an independent travel restraint that arrests the load before damaging the cup, not the printed bracket. Do not remove holding torque under gravity without a load-retaining mechanism.
- With drive motion inhibited and the axis supported, check the sensor and controller indication over the entire approach and retreat. Verify clear with only the rail present, then **one clean transition** onto the block and a continuous asserted state through the required run-on distance. Watch for early pulses from end-cap screws or dropout before the metal land. Reject direct sensing if intermittent; use a mechanically retained mild-steel flag on the moving gantry with its own clearance check instead. The land is finite: latch the first valid trip, inhibit further downward moves and allow only controlled upward recovery. Test startup already asserted, loss of sensor power and a disconnected lead before enabling normal motion.
- Establish the forbidden height with a non-damaging spacer and the real tool geometry, **not a stall**. Include the highest obstruction and worst loaded deflection across X. Set the normal software limit first, then the independent trip, then the backup stop, all before damaging compression. With the cup removed or clear of the belt, measure travel from trip to standstill under load. Begin slowly, verify the physical sign, then qualify repeated descents at the maximum permitted speed, payload and worst X extension. Allow more clearance at the latest observed trip than the worst measured run-on plus switch scatter, compliance and an explicit margin. If the normal pick cannot fit that window, reduce approach speed or change the mechanics, not the safety margin.
- For planning only, constant-deceleration travel is `v × total latency + v² / (2 × guaranteed deceleration)` before adding tolerances. At 15 mm/s and **if** 150 mm/s² is achieved on descent, braking alone is 0.75 mm; every 10 ms adds 0.15 mm. The [configured acceleration](../../MotorControls/MotionFirmware/Apps/xz_firmware/Inc/xz_board.h) is not measured stopping performance. Requalify after any tool, height, speed or load change.

### Production datum

Use `python -B -m Hardware.CAD.Production.Frame.zlimit_v2` from the repository root with the build123d interpreter. The 7 mm ear locates the probe at X = 33.5 mm, nominal Z = −35 mm; the holder can slide from Z = −62 to +119 mm. At −65 mm boom displacement the nominal lateral clearance is 2 mm. These are CAD coordinates, not a calibrated trip point.

### Archived FreeCAD alternative

The [old holder](../../Hardware/CAD/Archive/Standalone_Redesigns/Z_Limit/Z_Limit.FCStd) and [gap gauge](../../Hardware/CAD/Archive/Standalone_Redesigns/Z_Limit/GapGauge.stl) are reference-only. The old holder is not interchangeable with the production washer stack.

In FreeCAD select **Setup**. `SensorZ` slides the station from −55 to +115 mm relative to the post midpoint; `Gap` adjusts the barrel from 1.5 to 2.5 mm. `BoomDZ` moves the complete boom and `SaddleDY` moves the X saddle. These are **NX displacements**, not firmware commands. Increasing CAD Z goes up. The example at `SensorZ = 16`, `BoomDZ = −14` shows the target opposite the switch. Zero both motion offsets for the NX pose. The [measured travel](../testing/records/rtt_assembled_full_diagnostics_20261210/README.md) and [visualization datum](../../MotorControls/MotionFirmware/tools/rtt_assembled_to_rerun.py) define the swept bounds. Clearance over the slot range does not imply useful detection at every height. The conveyor, actual cup and harness bends are absent from NX and require physical measurement.

Rebuild from the repository root with the document closed: `freecadcmd -c "import runpy; runpy.run_path('Hardware/CAD/Archive/Standalone_Redesigns/Z_Limit/z_limit.py', run_name='__main__')"`. It reads the NX STEP references without changing them. Only the holder and temporary gauge are printed; the STEP contains the holder at the illustrated station in NX coordinates.
