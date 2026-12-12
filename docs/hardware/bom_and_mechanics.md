# Bill of Materials & Mechanical Specification

**Project:** 2-Axis (XZ) Cartesian Manipulator & Vision-Based Sorting Conveyor  
**Undergraduate Thesis:** Integrasi Computer Vision dan Sistem Sortasi Konveyor untuk Pengendalian Kualitas Komponen Kapasitor Berdasarkan Polaritas  

---

## 1. System Overview & Gantry Kinematics

The physical sorting manipulator is a 2-Axis Cartesian Robot operating in the vertical-longitudinal plane ($X$ and $Z$ axes):
- **$X$-Axis (Horizontal / Conveyor Transverse):** Moves the end-effector across the conveyor belt width to align with detected capacitors or sorting bins.
- **$Z$-Axis (Vertical / Pick-and-Place):** Lowers and raises the pneumatic suction gripper toward the conveyor bed.
- **End-Effector:** Integrated vacuum suction cup with a miniature servo motor for continuous angular polarity correction ($[0^\circ, 360^\circ)$).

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
| **X-Axis Resolution** | 20-tooth GT2 Pulley (40 mm/rev) | $\approx 80\ \text{steps/mm}$ @ 1/16 microstepping |
| **Z-Axis Drive** | T8 Lead Screw (8 mm diameter, 2 mm pitch, 4-start, 8 mm lead) | High holding force against gravitational sag |
| **Z-Axis Resolution** | 8 mm advance per revolution | $\approx 400\ \text{steps/mm}$ @ 1/16 microstepping |
| **Stroke Length** | $X$: 300 mm, $Z$: 150 mm | Tailored to industrial conveyor width |
| **End-Effector Gripper**| Pneumatic Suction Cup (SMC / Festo industrial silicone cup) | Non-destructive capacitor pick-up |
| **End-Effector Rotation**| MG90S / SG90 Metal-Gear Micro Servo *(thesis baseline)* | Continuous capacitor polarity angle adjustment *(see note below)* |

> [!NOTE]
> **End-Effector Rotation Hardware Option:** The thesis baseline BOM specifies a compact PWM servo (`MG90S`/`SG90`) for rotational correction. The current harness document instead provisions an optional third BTT/MKS TMC2240 in the SKR Octopus Pro **Driver 2 / `MOTOR2_1`** socket (`PF11`/`PG3`/`PG5`/`PC6`) with an open-loop NEMA 11 stepper for $\theta$-axis actuation (`BIGTREETECH Octopus Pro V1.1-sch.pdf`, Sheet 1; `docs/hardware/wiring.md` §1). Neither rotational actuator nor the vacuum valve is driven in the current dry-run `motion_diagnostics` firmware profile.

---

## 3. Electrical & Actuator Bill of Materials (BOM)

| Subsystem | Part Name | Manufacturer / Model | Quantity | Operating Specs |
| :--- | :--- | :--- | :---: | :--- |
| **MCU Board** | SKR Octopus Pro V1.1 | BIGTREETECH `SKR Octopus Pro V1.1` with STM32H723ZET6 | 1 | Arm Cortex-M7 up to 550 MHz (configured at 400 MHz in `MotionFirmware`), 512 KB Flash, 564 KB RAM (`ST DS13313`, external, not bundled in repo) |
| **Stepper Drivers** | TMC2240 Stepper Driver | BIGTREETECH (BTT) / MKS TMC2240 v1.0 (SPI Mode) | 3 | 4.5–36 V DC (`VS` abs max 41 V), up to 3.0 A peak / 2.1 A RMS (`R_REF = 12 kΩ`, `ADI TMC2240 Datasheet` Rev. 2, pp. 1, 11, 46–48; `BTT TMC2240 v1.0 User Manual` p. 4); sockets `MOTOR0` (X), `MOTOR1` (Z), `MOTOR2_1` ($\theta$) on shared `SPI1` |
| **Position Feedback** | Magnetic Rotary Encoders | ams-OSRAM / Infineon `AS5600` Breakout Module | 2 | 12-bit contactless rotary encoder (4096 counts/rev, ±1° system INL, fixed 7-bit I2C `0x36`; `ams/Infineon AS5600 Datasheet` v1-06, pp. 8, 10), dual hardware I2C buses (`I2C1` on `PB8`/`PB9` `J73`, `I2C4` on `PB6`/`PB7` `J43`) |
| **Proximity Sensor** | 3-Wire Inductive Proximity Sensor | 5V NPN/PNP Inductive Sensor | 1 | Connect through the board's dedicated `PROBE` input (`PC5`, `EL357C` optocoupler; internal pull-down on `PC5` documented in `BTT_Octopus_pro_EN.pdf` V1.0 manual §2.7, p. 13 — verify on V1.1) |
| **Motors** | Bipolar Stepper Motors | NEMA 17 (1.5 A - 1.8 A/phase) | 2 | $1.8^\circ$ step angle (200 full steps/rev) |
| **Pneumatics** | Vacuum Generator / Ejector | Venturi Vacuum Ejector + Solenoid Valve (12V/24V) | 1 | Fast-response vacuum pull and blow-off release |
| **Power Supply** | Industrial SMPS | 24V DC, 10A (240W) | 1 | Powers stepper drivers, PLC, and solenoid valves |
| **Logic Supply** | Step-down Regulators | 24V ➔ 5V (3A) and 5V/24V ➔ 3.3V | 1 set | Powers auxiliary 5V loads and 3.3V logic/sensors as required |
| **Vision Camera** | Overhead Inspection Camera | USB 2.0 / USB 3.0 Industrial Webcam | 1 | 1080p @ 30 FPS, fixed focal length, overhead perpendicular mount |
| **Conveyor PLC** | Programmable Logic Controller| OMRON CP2E / CP1E | 1 | Relay/Transistor outputs for AC/DC conveyor motor & interlocks |

---

## 4. Pneumatic & Solenoid Gripper Control

The vacuum suction subsystem is driven by the STM32 via an optocoupled MOSFET / relay module:

```text
    STM32 GPIO (3.3V) ➔ Optocoupler (PC817) ➔ Power MOSFET (IRFZ44N / Relay) ➔ 24V Solenoid Valve ➔ Vacuum Generator
```

- **Pick Action:** Solenoid valve energized $\to$ Venturi generator creates vacuum $\to$ Suction cup secures capacitor.
- **Drop/Sort Action:** Solenoid valve de-energized $\to$ Atmospheric bleed valve opens $\to$ Capacitor drops into sorting bin.

## 5. Octopus Pro V1.1 controller enclosure

[FreeCAD assembly](../../Hardware/CAD/SKR_Enclosure/XZ_Octopus.FCStd) · [Two-shell STEP](../../Hardware/CAD/SKR_Enclosure/XZ_Octopus.step) · [Fit gauge](../../Hardware/CAD/SKR_Enclosure/FitGauge.stl) · [Tray](../../Hardware/CAD/SKR_Enclosure/Tray.stl) · [Hood](../../Hardware/CAD/SKR_Enclosure/Hood.stl)

This is a **ventilated, low-voltage prototype** for the stationary frame, not a sealed or safety-rated cabinet. Keep the PSU, mains, PLC, valve driver and moving cable loads outside. Mount away from the gantry travel, conveyor debris, liquid and loose conductive parts. Allow space for plug withdrawal, wire bends and unobstructed airflow.

### Fit before printing both shells

1. With power off, print **FitGauge.stl** first. It reproduces the board seats and right-side wall, not the full load-bearing tray. Use the [BTT size drawing](../../Hardware/BIGTREETECH-OCTOPUS-Pro/Hardware/BIGTREETECH%20Octopus%20Pro%20-%20SIZE.pdf) orientation: motor plugs at the back, power on the left. Expect 160 × 100 mm, four holes on 150 × 90 mm centres, 5 mm in from each edge. Verify M3 clearance and screw head space against the terminal block.
2. Check all four seats touch without bowing the board. Try the actual USB-C and USB-A overmoulds, microSD insertion/ejection and recessed reset with a blunt nonconductive tip. The [vendor STEP](../../Hardware/BIGTREETECH-OCTOPUS-Pro/3D/Octopus_Pro%20-%20beta.stp) is **beta**, not a V1.1 production inspection model. Its old RJ11 is not a required port: [V1.1 changed CAN to a two-pin header](../../Hardware/BIGTREETECH-OCTOPUS-Pro/README.md). The model assumes 1.6 mm PCB thickness. Check the tallest underside pin against the 8 mm standoffs.
3. Measure the installed driver + heatsink stack from the PCB top. The low-profile hood allows 34.2 mm to the underside of the roof, leaving **6.2 mm over a 28 mm stack** and 12.2 mm above a 22 mm plug. Keep wiring off the heatsinks. Check the actual lead bends before tightening the hood. If needed, edit the dimensions and lid screw length in [enclosure.py](../../Hardware/CAD/SKR_Enclosure/enclosure.py) and rebuild from the repository root with the document closed: `freecadcmd -c "import runpy; runpy.run_path('Hardware/CAD/SKR_Enclosure/enclosure.py', run_name='__main__')"`. This replaces the CAD and print files. In FreeCAD, expand the two cuts to reposition individual tool groups. Clearance models are not printable hardware.

### Parts and assembly

- **Print** one tray and one hood as exported (floor and exterior roof on the bed). Suggested starting point: PETG or ASA, 0.4 mm nozzle, 0.2 mm layers, four perimeters, five top/bottom layers. Check the side-port bridges in the slicer and add local support if necessary. Deburr all openings. Body 186 × 130 × 50 mm; overall 197 × 168 × 50 mm including feet and tie saddles, excluding fastener heads, wires and plugs.
- **Fasteners:** eight M3 heat-set inserts (4.6 mm OD × 5.7 mm long, nominal 4.0 mm pilot — match to the insert maker and test in the gauge); four M3 × 12 PCB screws with thin insulating washers ≤6 mm OD; **four M3 × 25 lid screws with 0.5 mm washers**. Do not reuse the longer lid screws from the tall hood. Before mounting the tray, set the four PCB inserts flush from the **flat underside**. The relieved front-right seat clears the J84 solder pins. Check that the pins miss the seat and screw, and no metal projects below the base. Set the four lid inserts flush from the **tops of the locating spigots**. Do not bottom out screws or force the board.
- **Mount** the tray with four M5 fasteners and washers to a panel or matching T-nuts on two stationary rails. Four 5.8 × 11 mm slots in 5 mm tabs, centres 160 × 150 mm, travel along the 150 mm direction. Choose fastener length to suit the actual panel/slot. Do not rely on a single cantilevered tab.
- **Passive cooling:** keep all four vented walls and the 13 roof slots above drivers 0–2 clear. Reducing the air gap over the heatsinks from 20.2 to 6.2 mm can restrict natural convection even with more side openings. The [TMC2240 manual](../../Hardware/BIGTREETECH-Stepper-Motor-Driver/TMC2240/Hardware/BIGTREETECH%20TMC2240%20v1.0%20User%20Manual.pdf) requires active cooling above 1.2 A or above 24 V; do not use this passive setup beyond those limits. The [loaded bench record](../testing/records/rtt_assembled_full_diagnostics_20261210/README.md) reports a 78.2 °C Z-driver plateau, **not** a qualification of the closed enclosure. Before unattended operation, run a supervised loaded cycle with the hood fitted and confirm all three driver temperatures stabilize within their operating limits.

### Lay-in cable map

Looking down with the motors at the back, lay the connected looms in the open tray. Use ties up to 4 mm wide through the transverse tunnels below the cables; anchor moving harnesses independently on the machine. Sleeve abrasion points, keep signals away from motor/power wiring, and leave the D27 sight line clear under the leftmost slot in the shorter roof bank.

| Edge, left to right | Loom | Clear opening (mm) |
| :--- | :--- | :--- |
| Left | Fused 24 V MAIN POWER pair | 22 × 16 |
| Back | X, Z, θ at MOTOR0, MOTOR1, MOTOR2_1 | 10 × 12 each |
| Back, right | X encoder J73 and optional USART2 J26 | 22 × 12 |
| Front | Ready J50 and external vacuum control J51 | 18 × 12 |
| Front, centre | Z encoder J43/J35 and removable J72 SWD/RTT lead | 22 × 12 |
| Front, right | STOP7 J34, PLC J40 and endstop leads | 18 × 12 |

Connect J72 and set jumpers with the hood off. Before closing, check that no leads sit on a locating pin or cover the heatsinks. Verify LED visibility and interlock operation before unattended use. The STOP7 software input does not replace the external emergency-stop chain.
