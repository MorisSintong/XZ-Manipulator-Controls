# System Architecture & Technical Specification

**Project:** Integrasi Computer Vision dan Sistem Sortasi Konveyor untuk Pengendalian Kualitas (Quality Control) Komponen Kapasitor Berdasarkan Polaritas  
**Repository:** `XZ-Manipulator-Controls`  

**Implementation status:** All core subsystems are implemented and individually bench-qualified for the **BIGTREETECH SKR Octopus Pro V1.1 (STM32H723ZET6)** board (`MotionFirmware.ioc`, `Core/`, `Drivers/STM32H7xx_HAL_Driver/`):
- **VisionSystem:** 7-phase live hardware qualification completed (`2026-12-19`, Hikrobot `MV-CE050-30UC` Binning 2×2 `1296×972`, `yolo26n` FP32 CUDA Graph @ `28.86 FPS`, `99.80%` 4-class accuracy across 500 live frames, `0/400` polarity flips, `1σ = 0.11°–0.43°`), plus physical conveyor 3×3 homography calibration (`2026-12-23`, `VisionSystem/homography.json`, **`0.116 mm RMS`**), capacitor diameter/size-bucket packing, L-to-R FIFO queue, and pass-through QC.
- **MotionFirmware (`XZ-Firmware` Stage 4 + 6 bench/diag profiles):** Dual **AS5600** encoders are wired (`I2C1` on `J73`, `I2C4` on `J43` + `J35` 3.3 V) and Flash Sector 3 LUT-calibrated (`±0.0117 mm` X / `±0.0019 mm` Z). `Apps/xz_firmware/` implements the 18-state X/Z/R pick-rotate-place sequencer with camera-guided X pre-positioning, PLC stop-under-boom interlock (`PG11` trigger / `PA0` cap 1 s pulse / `PB0` non-cap 1 s pulse; `PB11` spare), vacuum actuation (`PA3`, 15 s cutoff), NEMA 11 `36T:36T` R-axis (`TIM23`/`MOTOR2_1`), size-bucketed pick depths, external PLC/contactor E-Stop + software `CMD_ABORT` (`PG15` EXTI disabled), R-neutral recovery, and native USB-C CDC + `USART2` transport (`6/6` host CTest passing).
- **Architecture & RTOS decision:** The firmware intentionally runs a deterministic bare-metal superloop with priority-tiered hardware ISRs (`TIM23`/`TIM5`/`TIM2` prio 1–3; `PG15` EXTI disabled) rather than FreeRTOS—the 400 MHz Cortex-M7 has ample CPU margin with no slow blocking workloads, and an RTOS remains deferred unless heavy async stacks (Ethernet/CANopen/SD/HMI) are added later.
- **Remaining Stage 4 work (Physical Cell Qualification & Data Gathering):** `XZ-Firmware` ships with safe `bounds_confirmed=false`, `dry_run=true` defaults. Physical Z/R direction checks, 128 µstep SG4/ISR load verification, `X0` nozzle-to-`P1` homography offset, conveyor travel/coasting measurements ($d_{\text{coast}}$), calibrated `SAFE_Z`/`PICK_DEPTH` per size bucket, vacuum dwell tuning, and live 100-part end-to-end sorting trials remain to be gathered on the assembled cell.

---

## 1. High-Level System Architecture

The automated quality control and sorting cell integrates three synchronized layers:
1. **Perception & Decision Layer (Host PC - Python / `yolo26n`):**
   - Overhead industrial camera **Hikrobot `MV-CE050-30UC`** (`MVS SDK`, `BayerGR8`, 2×2 hardware binning `1296×972`, `8 ms` exposure, `0 dB` gain, `28.86 FPS` live, preset stored in `VisionSystem/camera_config.json` & camera `UserSet1`), with automatic OpenCV fallback.
   - Real-time detection of electrolytic capacitors (`Kapasitor_Elco_Orientas_Benar`, `Kapasitor_Orientasi_Salah`, `Bukan_Kapasitor`) via `yolo26n` accelerated by FP32 `torch.cuda.CUDAGraph` (`10.30 ms` mean on GTX 1660 Ti, bit-identical to eager FP32).
   - Continuous orientation angle calculation ($[0^\circ, 360^\circ)$) via `extract_padded_roi` + two-sided `BG_DIFF` (Otsu fallback) + PCA major axis + hybrid `taper_mass`/brightness polarity (`utils/angle_calculator.py`), using the compass convention **`DEFAULT_SUDUT_REF = 0.0°` (leads UP = `BENAR`)**.
   - Live physical qualification (`2026-12-19`, 500 frames across 10 real-case scenarios) achieved **`99.80%`** 4-class accuracy, **`0/400`** polarity flips, and **`1σ = 0.11°–0.43°`** repeatability (`144/144` synthetic 360° sweep `≤ 0.37°`).
   - Centroid-based conveyor tracking (`--flow-dir down` default) with one-shot inspection-line trigger latch, circular-median angle smoothing (`--angle-window 5`), pass-through QC (default skips `Elco_Benar`, `--pick-pass` overrides), 16-entry FIFO command queue, capacitor diameter estimation + optional discrete size buckets (`class_id` bits `4..5`), invalid `<5×5 px` ROI guard (`UKUR GAGAL`), born-beyond-line re-ID suppression, and capped `untrigger()` retry (`max_retries=20`).
   - Pixel-to-millimeter mapping uses the physically calibrated 3×3 homography (**`VisionSystem/homography.json`**, **`0.116 mm RMS`** on `2026-12-23`, auto-loaded by `4_detect_realtime.py`; linear fallback available).
   - Packet assembly (18-byte binary + CRC16-CCITT) transmitted over USB-C CDC or `USART2` (`115200 8N1`) to STM32H723, with automatic session logging (`vision_events.csv`, `stm32_diag.csv`, `session_meta.json`).
2. **Motion & Actuation Layer (BTT SKR Octopus Pro V1.1 / STM32H723ZET6):**
   - Physical socket mapping (see [`docs/hardware/wiring.md`](../hardware/wiring.md)): X-axis (`motor=1`, `TIM5`) on `MOTOR0`, Z-axis (`motor=0`, `TIM2`) on `MOTOR1`, and Rotation ($R/\theta$-axis, `motor=2`, `TIM23`, NEMA 11 `36T:36T` 1:1 spur gear) on `MOTOR2_1`.
   - Dual AS5600 magnetic encoders (`0x36`, Flash Sector 3 LUT-calibrated) on independent `I2C1` (`PB8`/`PB9` on `J73`) and `I2C4` (`PB6`/`PB7` on `J43`, powered from **`J35` `PWR-DET` Pin 3 `3.3V`**), shared TMC2240 `SPI1` (`PA5`/`PA6`/`PA7`, Mode 3, 3.125 MHz), native USB-C CDC (`PA11`/`PA12`, `USB1_OTG_HS`), and `USART2` (`PD5`/`PD6` on `J26`).
   - Discrete safety & PLC I/O (`xz_firmware`): PLC part-arrived dry-contact trigger on **`PG11` (`J33 STOP3`, active-LOW)**, PLC classification pulses on **`PA0` (`J64 HE0-` → CH1, cap 1 s)** and **`PB0` (`J64 HE2-` → CH3, non-cap 1 s; `PB11`/`HE3-` spare)**, Vacuum solenoid output on **`PA3` (`J64 HE1-` → CH2, 15 s cutoff)**, external PLC/contactor E-Stop chain (`PG15` EXTI disabled; software `CMD_ABORT` active), and **`LJ12A3-4-Z/BX` NPN NO** inductive Z lower-travel probe on **`PC5` (`J40 PROBE`, `J38=12V`, `J84` installed, clear HIGH / metal LOW)**.
3. **Material Handling & Interlocking Layer (OMRON PLC):**
   - Conveyor belt drive control and stop-under-boom indexing (`Program_Ladder/TUGAS_AKHIR_CX.cxp`).
   - Photoelectric Sensor 1 (camera zone) and Sensor 2 (pickup boom arrival), `TIMH` alignment/settle timers, and `PG11`/`PA0` interlock handshake with STM32.
   - Hardware E-Stop fail-safe trip circuit.

```mermaid
flowchart TD
    subgraph HostPC ["Perception Layer (Host PC / Python)"]
        Cam[Hikrobot MV-CE050-30UC<br/>Binning 2x2 · 28.86 FPS] --> Cap[MVS SDK Acquisition]
        Cap --> YOLO[yolo26n CUDA Graph FP32]
        YOLO --> Angle[BG_DIFF + PCA + Taper-Mass<br/>& Diameter Estimation]
        Angle --> Track[L-to-R Tracker, Pass-Through QC<br/>& Homography 0.116mm RMS]
        Track --> UART_TX[18B Binary Packet + CRC16]
    end

    subgraph MCU ["Motion Control Hardware (SKR Octopus Pro V1.1 / STM32H723ZET6)"]
        UART_RX["USB-C CDC (PA11/PA12) / USART2 (J26)"] --> Parser[CRC16 Validator & XZ Sequencer]
        Parser --> MotionTask[XZ-Firmware 18-State Sequencer<br/>X Pre-Pos -> WAIT_PLC -> Pick/Rotate/Place]
        MotionTask --> EncTask[Dual AS5600 Concurrent I2C1/I2C4]
        MotionTask --> Telemetry[D3 7E Binary Replies + RTT Ch 0/1]

        MotionTask -->|SPI1 & TIM2/TIM5/TIM23| TMC[3x TMC2240: X/Z NEMA 17 + R NEMA 11]
        MotionTask -->|J64 HE1- PA3 -> 24V Relay| Vac[Vacuum Solenoid Ejector]
        EncTask -->|I2C1 J73 / I2C4 J43+J35| AS5600[Dual AS5600 Encoders + Sector 3 LUT]
    end

    subgraph PLC ["Material Handling Layer (OMRON PLC)"]
        Sensor[Photoelectric Sensors 1 & 2] --> Ladder[Conveyor Stop-Under-Boom Ladder]
        Ladder --> Motor[Conveyor Belt Motor Drive]
        Ladder <-->|PG11 Trigger / PA0 Ready| MotionTask
    end

    UART_TX -->|USB-C CDC / 115200 UART| UART_RX
    TMC --> XZ_Gantry[XZ+R Cartesian Manipulator]
```

---

## 2. Subsystem Functional Breakdown

### A. Vision System (`VisionSystem/`)
- **Inputs:** Live frames from overhead **Hikrobot `MV-CE050-30UC`** (`MVS SDK`, `BayerGR8`, 2×2 binning `1296×972`, `8 ms` exposure, `0 dB` gain, `28.86 FPS`, saved in `camera_config.json` & `UserSet1`), with automatic OpenCV fallback.
- **Processing:**
  - Bounding-box inference via `yolo26n` (`VisionSystem/03_Models/best.pt`) with FP32 `torch.cuda.CUDAGraph` (`10.30 ms` mean on GTX 1660 Ti).
  - Pixel-to-millimeter mapping via physically calibrated 3×3 homography (`VisionSystem/homography.json`, **`0.116 mm RMS`** on `2026-12-23`, generated with `calibration_grid_a4.pdf` + `tools/interactive_homography.py`), plus capacitor body diameter estimation and optional discrete size buckets (`--enable-size-buckets`, `SMALL ≤ 8.5 mm`, `MEDIUM ≤ 12.5 mm`, `LARGE > 12.5 mm`).
  - `extract_padded_roi` + `BG_DIFF` (Otsu fallback) + PCA + hybrid `taper_mass`/brightness estimates orientation $\theta \in [0.0^\circ, 360.0^\circ)$ (`DEFAULT_SUDUT_REF = 0.0°` = leads UP / `BENAR`), with `UKUR GAGAL` rejection for empty/`<5×5 px` ROIs. Verified at **`99.80%`** 4-class accuracy and **`0/400`** polarity flips (`1σ = 0.11°–0.43°`) on 500 live camera frames (`2026-12-19`).
  - Centroid tracking (`--flow-dir down` default) with one-shot inspection-line trigger latch, circular-median angle smoothing (`--angle-window 5`), pass-through QC for `Elco_Benar` (opt-in `--pick-pass`), 16-entry host-side FIFO queue, and capped `untrigger()` retries (`max_retries=20`).
- **Outputs:** Framed 18-byte binary telemetry packet (`0xAA 0x55` + CRC16-CCITT) dispatched to STM32 + automatic session CSV/metadata logs.

### B. Motion Controller Firmware (`MotorControls/MotionFirmware/`)
- **Target hardware:** STM32H723ZET6 on the **BIGTREETECH SKR Octopus Pro V1.1** (400 MHz CPU / 200 MHz HCLK / 100 MHz APB1 & APB2 from 25 MHz HSE), defined by `MotionFirmware.ioc`, with 3× TMC2240 drivers on `MOTOR0` (X), `MOTOR1` (Z), and `MOTOR2_1` ($R/\theta$, NEMA 11 `36T:36T` 1:1 spur gear).
- **Selectable firmware profiles** (7 profiles built side-by-side from a shared CubeMX STM32H7 HAL base):
  - **`xz_firmware` (Stage 4 production profile — `XZ-Firmware.*`):** Full 18-state X/Z/R pick-rotate-place sequencer with **camera-guided X pre-positioning** (`MOVE_X_PICK` → `WAIT_PLC` while keeping `PA0` Ready HIGH), OMRON PLC dry-contact trigger handshake (`PG11`/`J33` active-LOW, `8 ms` debounce, fresh-edge latch), conveyor hold (`PA0`/`J64 HE0-`), vacuum dwell/cutoff safety (`PA3`/`J64 HE1-`, `15 s` ceiling), size-bucketed `pick_depth_by_size_01mm`, E-Stop prio-0 inhibit & R-neutral recovery (`RN`/`OK` ack for `XZ_DIAG_R_NEUTRAL_REQUIRED`), dual-transport binary USB-C CDC + `USART2` parser, IWDG1 4-bit liveness supervisor, and probe-agnostic RTT Ch 0 NDJSON telemetry (see [`Apps/xz_firmware/README.md`](../../MotorControls/MotionFirmware/Apps/xz_firmware/README.md)).
  - **`motion_diagnostics` (default CMake profile):** Cooperative foreground metrology executor with circular `USART2` DMA, 1 MHz timer-compare stepping (`TIM2`/`TIM5`), and `356/124/116`-byte binary evidence records.
  - **`stallguard_cli`:** Interactive ASCII console (`USB-CDC` / `USART2` + SEGGER RTT Ch 0/1) for two-end StallGuard4 homing, Flash Sector 3 LUT calibration (`cal_lut`), and `500–992 Hz` binary RTT streaming.
  - **`motion_characterization` & `as5600_tuner`:** Passive-by-default bench metrology (`motion-characterize`) and AS5600 alignment/filter tuning with Scrutiny RTT debugger support.
  - **`z_bounce_emulation` & `usb_cdc`:** Single-axis Z bounce / emulation responder and standalone portable TinyUSB `USB1_OTG_HS` CDC module + test app.
- **`xz_firmware` safety defaults:** Ships with `bounds_confirmed=false` and `dry_run=true` until physical bench limits, Z/R direction, `X0` offset, and `SAFE_Z`/`PICK_DEPTH` are qualified on the assembled cell.

### C. Industrial Conveyor Controller (`Program_Ladder/`)
- **Target:** OMRON PLC (`CP1E` / `CP1L` / `CP2E` series, see [`Program_Ladder/README.md`](../../Program_Ladder/README.md)) programmed via CX-Programmer (`TUGAS_AKHIR_CX.cxp`).
- **Functions:**
  - Conveyor continuous feed while STM32 `PA0` (`0.05`) is `ON`, immediate stop-under-boom (`TIMH 0000`/`0001`) on Photoelectric Sensor 2 (`0.04`), and isolated dry-contact part-ready trigger (`100.01` → `PG11`).
  - Hardware E-Stop fail-safe trip circuit (`0.02` NC wired into contactor power path).

---

## 3. Target Physical Sorting Lifecycle (Pre-Position + Stop-Under-Boom)

Because an XZ+R gantry has no along-belt $Y$ tracking axis, the Stage 4 cell combines **camera-guided X pre-positioning** with a **PLC stop-under-boom pick**:

```text
1. Capacitor enters conveyor ➔ Travels through Camera Inspection Zone (Sensor 1 / overhead FOV).
2. Vision (yolo26n + BG_DIFF/PCA + homography) computes (X, Y), diameter/size bucket, angle, and QC class.
3. Pass-through QC: Elco_Benar passes untouched (default); Elco_Salah / Non-Elco enters host FIFO -> 18B PICK sent to STM32.
4. STM32 immediately pre-positions X to pick_x at safe_z (keeping PA0 Ready HIGH so belt keeps feeding), then waits in WAIT_PLC.
5. Capacitor triggers PLC Sensor 2 ➔ PLC stops conveyor under boom, settles (TIMH 0001 = 80 ms), asserts PG11.
6. STM32 drops PA0 LOW (holding belt), plunges Z to size-bucketed pick_depth, energizes vacuum (PA3, 150 ms dwell), retracts Z to safe_z.
7. NEMA 11 R-axis rotates gripper by shortest angular correction [-180°, +180°]; X traverses to destination bin (pass or reject).
8. Z descends to place_z, vacuum releases (100 ms dwell), Z retracts to safe_z, R unwinds hose offset, X returns to standby_x, PA0 returns HIGH ➔ PLC resumes belt.
```

---

## 4. Development Objectives, Diagnostics Roadmap & Next To-Do

### A. Staged Hardware Bring-Up Objectives

| Stage | Scope & Hardware State | Objectives & Verification Milestones |
| :--- | :--- | :--- |
| **Stage 1 — Core Bring-Up** *(Done)* | Steppers + TMC2240 drivers; J-Link OB SWD (`J72`) + USB-C CDC (`PA11`/`PA12`) | Validated TMC2240 `SPI1` comms, motor current/polarity, StallGuard4 sensorless homing (`stallguard_cli`), and USB-C Virtual COM (`Apps/usb_cdc/`). |
| **Stage 2 — AS5600 Closed-Loop & Assembled Mechanics** *(Done)* | Dual AS5600 (`I2C1` `J73`, `I2C4` `J43`+`J35`), Production 16-part CAD (`X_Carriage_Optimal` 1:1) | Verified magnet health (`AGC=36–38` X / `71` Z), Flash Sector 3 LUT (`±0.0117 mm` X / `±0.0019 mm` Z), `500–992 Hz` RTT Ch 1 diagnostics (`2026-12-10`), and 36-run FEA comparison (`2026-12-21`). |
| **Stage 3 — Vision Qualification, Homography & Wiring** *(Done)* | Hikrobot `MV-CE050-30UC`, `yolo26n` CUDA Graph, `homography.json`, `J64`/`PG11`/`PC5` wiring | Qualified 7-phase Vision (`28.86 FPS`, `99.80%` 4-class, `0/400` flips, `2026-12-19`), belt homography (**`0.116 mm RMS`**, `2026-12-23`), and hardened `XZ-Firmware` (`6/6` host CTest) + 3D/2D wiring atlas. |
| **Stage 4 — Full Cell Bench Testing & Integration** *(Active — Next To-Do)* | Assembled XZ+R cell + `XZ-Firmware` + `VisionSystem` + OMRON PLC + Vacuum | Execute physical bench test campaign below, replace safe inert defaults with measured values, and validate `N = 100` live capacitor sorting trials. |

### B. Immediate Stage 4 Physical Bench Testing & Data-Gathering Checklist

1. **Z & R Polarity + 128 µstep SG4/ISR Load (`M0`/`M2`):** Low-current jog to verify `XZ_BOARD_Z_INVERT_DIR` (upward homing away from belt) and R rotation sign; confirm StallGuard4 threshold and TIM2/TIM5/TIM23 ISR margin at `128` µsteps (`25,600` µsteps/rev).
2. **Conveyor Transit & Stopping Characterization:** Measure `Camera/Sensor 1 → Sensor 2` transit time and belt coasting distance $d_{\text{coast}}$ to tune PLC `TIMH 0000`/`0001` and confirm X pre-positioning headroom (consider setting `standby_x_01mm` near belt center `~1120` to cut worst-case X travel from `2.14 s` to `1.12 s`).
3. **Machine Datum (`X0`), Z Inductive Probe (`PC5`) & Size-Bucket Depths:** Measure physical `X0` offset at homography origin `P1` (`X_machine = X0 + X_grid`), qualify the `J40/PC5` NPN NO inductive Z lower-travel stop (`J38=12V`, `J84` installed), measure `SAFE_Z` and `pick_depth_by_size_01mm` (`SMALL`/`MEDIUM`/`LARGE`) + `place_pass_x`/`place_reject_x`, and evaluate capacitor-height parallax ($h_{\text{cap}}$) if needed.
4. **Vacuum Dwell & Enclosed Thermal Soak:** Measure real suction grip/release times (`150 ms` / `100 ms` defaults) on sample capacitors and verify TMC2240 temperatures under the closed `SKR_Enclosure` hood.
5. **End-to-End Sorting Trials (`N = 100`):** Run integrated Vision (`4_detect_realtime.py --session-dir VisionSystem/results/stage4_run1`) + `XZ-Firmware` (`bounds_confirmed=true`, `dry_run=false`) + OMRON PLC (`TUGAS_AKHIR_CX.cxp`) and record accuracy, cycle time, and fault-recovery evidence in `docs/testing/records/`.

### C. Diagnostic Data Available from Dual AS5600 Encoders & TMC2240 Drivers

With dual AS5600 encoders polling every `2 ms` alongside TMC2240 SPI telemetry, the firmware produces three cross-checked diagnostic layers (see [`motion_diagnostics_design.md`](motion_diagnostics_design.md) and [`diag_record_fields.h`](../../MotorControls/MotionFirmware/Apps/motion_diagnostics/Inc/diag_record_fields.h)):

1. **Encoder & Magnet Health:** 12-bit raw angle (`0..4095`, `0.0879°/count`), signed multi-turn `unwrap_counts` (continuous up to `250 rev/s`), `AS5600 STATUS` (`MD`/`ML`/`MH`), `AGC` airgap gain (`0..128` @ 3.3 V; `0..255` @ 5 V), volatile `CONF` check (`0x0300` / `SF=2x` in `motion_diagnostics`; `SF=8x, FTH=6 LSB` in `stallguard_cli`), and `max_sample_gap_us` (`I2C` stall detection).
2. **Three-Way Motion Evidence per Phase (`DIAG_COMMAND_RESULT` 356 B / `DIAG_HOME_RESULT` 124 B):**
   - **Step Engine (`TIM2`/`TIM5`):** `commanded_delta_steps`, `emitted_delta_steps`, `quant_residual_nm`, `move_duration_us`.
   - **TMC2240 Electrical (`SPI1`):** `mscnt_start/end/expected/observed`, `driver_mode`, `sg_baseline`, `sg_trigger`, `DRV_STATUS`, `GSTAT`.
   - **AS5600 Mechanical:** `unwrap_start/end/delta`, `displacement_um`, `home_offset_counts`, plus live `follow_err` / `follow_err_peak` and `AX_FAULT_STEP_LOSS` detection in `stallguard_cli`.
3. **Automated Host Metrology (`packages/motion_diagnostics` & `tools/diag`):** Computes bias, MAE, max |error|, RMSE, sample SD, and ISO-style 1D accuracy/repeatability analogues (`AP_1D_adaptation`, `RP_1D_adaptation`) grouped by axis, phase, target, and approach direction (backlash/hysteresis), excluding clamped or faulted trials.

### D. Host Visualization & Observability Tooling Goals

To inspect this telemetry effectively across bring-up, tuning, and full system integration, host visualization uses three complementary tools over USB-C CDC (`Apps/usb_cdc/`) and `tools/diag` outputs:

| Tool | Target Development Role | Data Source / Integration Path | Primary Diagnostic Use Cases |
| :--- | :--- | :--- | :--- |
| **Serial Studio** | Live bench bring-up dashboard *(zero PC code)* | Connects directly to the STM32 USB-C CDC COM port (`XZ-MotionControls`) via lightweight CSV/JSON telemetry frames | Real-time verification of AS5600 magnet airgap (`AGC`/`STATUS`), live `SG4_RESULT` bars during manual jogs, and `cmd vs. enc` tracking during Stage 2 bring-up. |
| **PlotJuggler** | High-rate servo, StallGuard4 & vibration analysis (`200–1000 Hz`) | Imports CSV logs exported by `motion-diag`, or streams live UDP/JSON packets via a small Python serial-to-UDP bridge (`127.0.0.1:9870`) | Overlaying `follow_err`, velocity/accel ramps, `MSCNT`, and `SG4_RESULT` on synchronized time axes; running FFTs on `follow_err`/`AGC` to expose belt tooth pitch resonance or lead-screw eccentricity. |
| **Rerun (`rerun.io`)** | Full-system `VisionSystem` + `MotionFirmware` synchronized replay | Python `rerun-sdk` logging both vision and STM32 USB-C CDC streams into a single `.rrd` timeline | Scrubbing camera frames, YOLO/PCA orientation overlays, a 2D X-Z gantry schematic (`commanded vs. AS5600`), `follow_err`, `SG4`, and fault markers side-by-side to diagnose missed picks and produce thesis visual evidence. |

---

## 5. Related Specifications

- **Host ➔ STM32 Command Wire Format:** [`communication_protocol.md`](communication_protocol.md)
- **STM32 ➔ Host Diagnostic Records & Metrology Design:** [`motion_diagnostics_design.md`](motion_diagnostics_design.md)
- **Portable TinyUSB USB-C CDC Module & Integration Guide:** [`Apps/usb_cdc/README.md`](../../MotorControls/MotionFirmware/Apps/usb_cdc/README.md)
- **SKR Octopus Pro V1.1 Pinout & Harness Wiring:** [`../hardware/wiring.md`](../hardware/wiring.md)
- **Mechanical & Electrical Bill of Materials:** [`../hardware/bom_and_mechanics.md`](../hardware/bom_and_mechanics.md)
- **Verification & Test Plan Index:** [`../testing/README.md`](../testing/README.md)
