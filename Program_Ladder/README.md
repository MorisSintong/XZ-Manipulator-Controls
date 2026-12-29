# PLC Conveyor Ladder Program (`Program_Ladder`)

This directory contains the ladder logic for the continuous-feed capacitor sorting conveyor workstation on a **Panasonic `FP0H-C32T`** PLC (Control FPWIN Pro7 / IEC 61131-3).

---

## 1. Subsystem Overview

The Panasonic `FP0H-C32T` operates as the industrial material handling layer, responsible for:
- **Continuous-feed conveyor (`Y003`)**: Runs automatically when the PLC is in `RUN` (no Start/Stop/E-Stop pushbuttons; system shutoff is via the physical mains power switch).
- **Boom stop-and-handshake (`X1`, `X3`, `X4`, `Y004`)**: Stops the belt under the X-axis boom on Photoelectric Sensor 2 (`X1`), waits `80 ms` (`T_Settle`) for mechanical settle, asserts `Y004` → panel relay → STM32 `PG11` (`J33 STOP3`, active-LOW) **only while `X3` (`I_MCU_Rdy`) is ON**, latches ACK on `O_PG11 & !I_MCU_Rdy`, latches `M_VacSeen` when `X4` (`I_Vac`) activates during the busy pick (`M_Ack & !I_MCU_Rdy & I_Vac`), and latches `M_PickDone` only when vacuum releases (`!I_Vac`) and STM32 returns `X3` ON (blocks pre-grip fault + `HOME` false completion).
- **Pneumatic sorting pushers (`Y001`, `Y002`)**:
  - **Non-Capacitor (`X2` → `Y001` `O_SilA`):** `2.5 s` transit → stop belt → `5.0 s` push + `0.5 s` retract settle → resume.
  - **Capacitor (`X0` → boom pick/rotate/place back on belt → `Y002` `O_SilB`):** `3.5 s` transit → stop belt → `4.0 s` push + `0.5 s` retract settle → resume.
- **Vacuum pass-through (`X4` → `Y000`)**: Direct mirror of STM32 `HE1-`/`PA3` (`xz_firmware` enforces the `15 s` hard ON cutoff).

---

## 2. Project Files

| File | Type | Description |
| :--- | :--- | :--- |
| `FP0H_Conveyor_Fixed.ldt` | IEC 61131-3 Ladder (`rungkit`) | Verified 18-rung continuous-feed ladder (`r1`–`r18`, single `O_Conv` coil, false-ACK-proof `PG11`/`X3` handshake, `M_VacSeen`/`!I_Vac` completion interlock, full cylinder retract settle) |
| `FP0H_Conveyor_Fixed.ldtest` | Simulation Test Suite (`rungkit`) | 6 automated scenarios (`3,946` scans): continuous feed, capacitor cycle, non-capacitor cycle, `X3 OFF at X1 arrival` false-ACK guard, vacuum mirror, fault/abort + `HOME` without vacuum grip |
| `FP0H_Conveyor_Fixed.xml` | PLCopen XML | Standard IEC 61131-3 XML export (`<block typeName="TON">` with `IN`/`PT`/`Q`/`ET`) for import/reference in FPWIN Pro7 |
| `FP0H_Conveyor_Fixed_IEC.pdf` | Reference Schematic PDF | 4-page printable ladder diagram with standard IEC 61131-3 `TON` Function Blocks and I/O allocation |
| `TUGAS_AKHIR_CX.cxp` | Legacy OMRON CX-Programmer | Archived legacy OMRON CP1E/CP2E project *(superseded by Panasonic `FP0H-C32T`)* |

---

## 3. Physical I/O Allocation (`FP0H-C32T`)

| Pin | IEC Addr | Symbol | Dir | Device / STM32 Wiring |
| :--- | :--- | :--- | :---: | :--- |
| **`X0`** | `%IX0.0` | `I_Cap` | IN | SKR `J64 HE0-` (`PA0`) via CH1 relay — Capacitor Detected (`1 s` pulse) |
| **`X1`** | `%IX0.1` | `I_Sens2` | IN | Photoelectric Sensor 2 (Boom arrival) |
| **`X2`** | `%IX0.2` | `I_NonCap` | IN | SKR `J64 HE2-` (`PB0`) via CH3 relay — Non-Capacitor Detected (`1 s` pulse) |
| **`X3`** | `%IX0.3` | `I_MCU_Rdy` | IN | SKR `J64 HE3-` (`PB11`) via CH4 relay — STM32 Ready / Safe-Z (`XZ_BOARD_PLC_READY_ON_HE3=1`) |
| **`X4`** | `%IX0.4` | `I_Vac` | IN | SKR `J64 HE1-` (`PA3`) via CH2 relay — Vacuum Solenoid Request |
| **`Y000`** | `%QX0.0` | `O_Vac` | OUT | Vacuum Solenoid Valve (direct mirror of `X4`) |
| **`Y001`** | `%QX0.1` | `O_SilA` | OUT | Sorting Cylinder A — Non-Capacitor Pusher (`5.0 s` push + `0.5 s` retract) |
| **`Y002`** | `%QX0.2` | `O_SilB` | OUT | Sorting Cylinder B — Capacitor Pusher (`4.0 s` push + `0.5 s` retract) |
| **`Y003`** | `%QX0.3` | `O_Conv` | OUT | Conveyor Motor Contactor (single output coil, continuous feed) |
| **`Y004`** | `%QX0.4` | `O_PG11` | OUT | Part-In-Position Trigger → Panel Relay dry contact → SKR `J33 STOP3` (`PG11`, active-LOW) |

---

## 4. Standard IEC 61131-3 `TON` Timers

| Instance | Preset (`PT`) | Purpose |
| :--- | :---: | :--- |
| `T_Settle` | `T#80ms` | Belt stop / mechanical settle before asserting `Y004` (`PG11`) |
| `T_GoSilB` | `T#3500ms` | Conveyor transit from X-boom to Cylinder B (`Y002`) |
| `T_SilB` | `T#4s` | Cylinder B (`Y002`) push duration (conveyor held OFF) |
| `T_RetSilB` | `T#500ms` | Cylinder B retract clearance before conveyor resumes |
| `T_GoSilA` | `T#2500ms` | Conveyor transit from X-boom to Cylinder A (`Y001`) |
| `T_SilA` | `T#5s` | Cylinder A (`Y001`) push duration (conveyor held OFF) |
| `T_RetSilA` | `T#500ms` | Cylinder A retract clearance before conveyor resumes |

---

## 5. Offline Verification

```powershell
rungkit check Program_Ladder/FP0H_Conveyor_Fixed.ldt
rungkit test Program_Ladder/FP0H_Conveyor_Fixed.ldt Program_Ladder/FP0H_Conveyor_Fixed.ldtest
```
