# PLC Conveyor Ladder Program (`Program_Ladder`)

This directory contains the ladder logic program for the conveyor feeding and sorting workstation, developed in **OMRON CX-Programmer**.

---

## 1. Subsystem Overview

The PLC operates as the industrial material handling layer, responsible for:
- Conveyor belt start/stop and variable speed control.
- Optical proximity sensing for part presence and arrival gating.
- Interlocking with the STM32H723ZET6 (`BIGTREETECH SKR Octopus Pro V1.1`) motion controller (pickup synchronization, busy signals, and cycle completion — Stage 4 `XZ-Firmware` interlock).
- Emergency stop (E-STOP) hardware safety trip and fault monitoring *(industrial PLC E-Stop chain, separate from the MCU's `B1`/`PG15` firmware stop button in `docs/hardware/wiring.md`)*.

---

## 2. Project Files

| File | Type | Description |
| :--- | :--- | :--- |
| `TUGAS_AKHIR_CX.cxp` | CX-Programmer Project | Primary ladder logic project file |

---

## 3. Supported Hardware & Software

- **Programming Environment:** OMRON CX-One / CX-Programmer ([`CSM_CX-Programmer_DS_E_12_1`](https://www.ia.omron.com/data_pdf/cat/cx-programmer_ds_e_12_1.pdf))
- **Target PLC Families:** OMRON `CP1E` / `CP1L` / `CP2E` series ([`CP1L Operation Manual W462`](https://assets.omron.eu/downloads/latest/manual/en/w462_cp1l_cpu_unit_operation_manual_en.pdf), [`CP2E Datasheet P145`](https://files.omron.eu/downloads/latest/datasheet/en/p145_cp2e_datasheet_en.pdf))
- **Communication Interface:** Built-in USB peripheral port / RS-232C (Host Link) / Ethernet (model-dependent)

---

## 4. Conveyor Operational Logic

```text
       +------------------+
       |   System Start   |  ➔ Conveyor motor runs forward
       +------------------+
                 |
                 v
   [ Optical Sensor 1 Triggered ]  ➔ Part arrives in Camera Inspection Zone
                 |
                 v
   [ Inspection Dwell / Tracking ] ➔ PC Vision captures & computes coordinates
                 |
                 v
   [ Optical Sensor 2 Triggered ]  ➔ Part reaches Manipulator Pickup Station
                 |
                 v
     [ Interlock Signal to STM32 ] ➔ Conveyor halts/indexes; STM32 begins pick cycle
                 |
                 v
     [ STM32 "Cycle Complete" ]   ➔ Conveyor resumes motion for next part
```

---

## 5. Typical I/O Memory Allocation *(Design Reference)*

| Address | Type | Function | Device / Destination |
| :--- | :--- | :--- | :--- |
| **0.00** | Input | Start Push Button | Control Panel (NO) |
| **0.01** | Input | Stop Push Button | Control Panel (NC) |
| **0.02** | Input | E-Stop Button | Safety Interlock (NC) |
| **0.03** | Input | Photoelectric Sensor 1 | Inspection Trigger |
| **0.04** | Input | Photoelectric Sensor 2 | Manipulator Station Trigger |
| **0.05** | Input | Manipulator Ready | SKR `J64` `HE0-`/`PA0` via 4-Ch `24 V` Relay (`ON` = Conveyor OK, `OFF` = Hold/Stop) |
| **100.00**| Output | Conveyor Motor Contactor | Main Conveyor VFD / Relay (`ON` = Run, `OFF` = Stop) |
| **100.01**| Output | Part-In-Position Trigger Out | Spare panel relay dry contact → SKR `J33` `STOP3`/`PG11` active-LOW (`ON` = Part stopped under boom) |
| **100.02**| Output | Sorting Gating Solenoid | Auxiliary Reject Pusher *(optional)* |
| **100.03**| Output | Ready / Status Indicator | Tower Lamp (Green) |

## 6. Stage 4 Stop-Under-Boom Interlock & `TIMH` Rung Specification

Because the manipulator is a 2-axis **XZ + R** gantry (no along-conveyor $Y$ tracking axis), the PLC must **stop (index) the conveyor directly under the X-axis boom** before the Z-axis descends. Meanwhile, `XZ-Firmware` pre-positions X to `pick_x` at `safe_z` as soon as VisionSystem sends the `PICK` packet while keeping `HE0-`/`PA0` (`0.05`) **HIGH** so the belt keeps feeding the capacitor to Sensor 2 without deadlocking.

### Timing & Handshake Rules
1. **Manipulator Ready (`0.05` ← SKR `J64` `HE0-`/`PA0`):**
   - `ON` (`HIGH`): STM32 is homed, unfaulted, at `safe_z`, and permits conveyor feeding (`READY`, pre-trigger `MOVE_X_PICK`, and `WAIT_PLC`).
   - `OFF` (`LOW`): STM32 is picking (`MOVE_Z_PICK_DOWN` through `RETURN_STANDBY`), homing, unhomed, faulted, or in E-Stop → **Hold/Stop conveyor**.
2. **PLC Trigger (`100.01` → Spare Panel Relay → SKR `J33`/`PG11` active-LOW):**
   - Asserted only **after** the belt stops under the boom and settles (`T_settle`), and released as soon as the STM32 acknowledges by dropping `0.05` (`PA0`) `OFF` (so `PG11` never trips the `5 s` stuck-high diagnostic; frees `J40`/`PC5` for the `5–36 V` PNP inductive Z probe).
3. **Sensor 2 Placement vs. `TIMH` Delay:**
   - **Best accuracy (recommended):** Mount Photoelectric Sensor 2 (`0.04`) right at the X-axis boom centerline, shifted upstream only by the belt's measured braking/coasting distance $d_{\text{coast}}$ (typically `5–15 mm`). Set `T_align = #0000` (immediate stop on rising edge).
   - **If Sensor 2 stays ~0.5 s upstream:** Use OMRON's `10 ms` high-speed timer **`TIMH 0000`** (not `100 ms` `TIM`), tuned to $T_{\text{align}} = t_{\text{sensor}\to\text{boom}} - t_{\text{coast}}$ (e.g., `#0045` = `450 ms`). Add dynamic braking or a tighter VFD decel ramp if coasting distance varies.

### Internal Work Bits & Timers (`CP1E` / `CP1L` / `CP2E`)

| Address | Symbol | Function |
| :--- | :--- | :--- |
| **`W0.00`** | `SYS_RUN` | System run latch (Start `0.00`, Stop `0.01` NC, E-Stop `0.02` NC) |
| **`W0.01`** | `PART_APPROACH` | Latched on rising edge of Sensor 2 (`↑0.04`) until `T0000` expires |
| **`T0000`** | `TIMH 0000` | Alignment delay `#0045` (`450 ms`, `10 ms` units; `#0000` if sensor is at boom) |
| **`W0.02`** | `CONV_HOLD_PICK` | Latched when part reaches boom (`T0000` done); immediately cuts `100.00` |
| **`T0001`** | `TIMH 0001` | Belt stop / mechanical settle delay `#0008` (`80 ms`) before asserting `100.01` |
| **`W0.03`** | `MCU_PICK_ACK` | Latched when `W0.02` is ON and `0.05` (`PA0`) drops `OFF` (STM32 started Z descent) |
| **`W0.04`** | `CYCLE_DONE` | 1-scan pulse when `W0.03` is ON and `0.05` returns `ON`; clears `W0.02`/`W0.03` to resume belt |

### CX-Programmer Ladder Rungs

```text
Rung 1 — System Run Latch (fail-safe Stop/E-Stop)
|----[ 0.00 ]----+----[ 0.01 ]----[ 0.02 ]-------------------------( W0.00 )----|
|                |      (NC)        (NC)                            SYS_RUN
|----[ W0.00 ]---+

Rung 2 — Detect Part at Sensor 2 (rising edge) & Run Alignment Delay (TIMH 0000)
|----[ W0.00 ]----[ ↑0.04 ]----+----[/ W0.02 ]----[/ T0000 ]-------( W0.01 )----|
|                              |                                    PART_APPROACH
|----[ W0.00 ]----[ W0.01 ]----+
|
|----[ W0.01 ]-------------------------------------------------[ TIMH 0000 #0045 ]|
                                                                (450 ms; #0000 at boom)

Rung 3 — Latch Conveyor Hold Under Boom (clears only after MCU ACK + Ready returns ON)
|----[ W0.00 ]----[ T0000 ]----+----[/ W0.04 ]---------------------( W0.02 )----|
|                              |   CYCLE_DONE                       CONV_HOLD_PICK
|----[ W0.00 ]----[ W0.02 ]----+

Rung 4 — Belt Settle Delay (TIMH 0001) & Trigger STM32 PG11 (100.01) Until ACK
|----[ W0.02 ]-------------------------------------------------[ TIMH 0001 #0008 ]|
|                                                               (80 ms settle)
|----[ W0.02 ]----[ T0001 ]----[/ W0.03 ]--------------------------( 100.01 )---|
                                                                    PLC_TRIG -> PG11

Rung 5 — Latch STM32 Pick Acknowledge (PA0 dropped LOW) & Cycle Complete Pulse
|----[ W0.02 ]----[/ 0.05 ]----+----[/ W0.04 ]---------------------( W0.03 )----|
|                              |                                    MCU_PICK_ACK
|----[ W0.02 ]----[ W0.03 ]----+
|
|----[ W0.03 ]----[ 0.05 ]-----------------------------------------( W0.04 )----|
                                                                    CYCLE_DONE (1-scan clear)

Rung 6 — Fail-Safe Conveyor Motor Output (100.00) & Status Lamp (100.03)
|----[ W0.00 ]----[ 0.02 ]----[ 0.05 ]----[/ W0.02 ]---------------( 100.00 )---|
|                  (NC)       MCU_READY   CONV_HOLD_PICK            CONVEYOR_MOTOR
|----[ W0.00 ]----[ 0.05 ]-----------------------------------------( 100.03 )---|
                                                                    LAMP_GREEN
```

> [!IMPORTANT]
> - Keep `0.02` (E-Stop NC) in series with both `W0.00` and `100.00` (and wire the physical E-Stop into the contactor coil power path so safety never relies on PLC software alone).
> - Never let a latched `0.05` (`PA0`) signal restart the conveyor after a fault or E-Stop without an explicit Start (`0.00`) command.
> - In CX-Programmer, if `TIMH 0000` is set to `#0000` (sensor mounted right at the boom), replace `T0000` in Rung 3 directly with `[ ↑0.04 ]` and omit Rung 2 so `W0.02` latches in 1 PLC scan (`~1–5 ms`).
