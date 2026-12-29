# XZ-Manipulator-Controls

**Integrasi Computer Vision dan Sistem Sortasi Konveyor untuk Pengendalian Kualitas (*Quality Control*) Komponen Kapasitor Berdasarkan Polaritas.**

Undergraduate Thesis Engineering Repository (*Tugas Akhir - Teknik Elektro / Sistem Komputer*).

---

## 1. System Overview

This repository contains software, firmware, mechanical CAD, wiring visualizations, and test documentation for an automated capacitor inspection and sorting prototype:
1. **Perception & Quality Control ([`VisionSystem/`](VisionSystem/README.md)):** Real-time overhead computer vision pipeline using a **Hikrobot `MV-CE050-30UC`** industrial camera (`MVS SDK`, Hardware Binning 2×2 `1296×972`, `8 ms` exposure, `0 dB` gain, `UserSet1`), **`yolo26n`** with **FP32 CUDA Graph** (`28.86 FPS` live, `99.80%` 4-class accuracy across 500 live frames), continuous $[0^\circ, 360^\circ)$ angle & `BG_DIFF + taper_mass` polarity (`DEFAULT_SUDUT_REF = 0.0°` compass UP = `BENAR`, `0/400` flips, `1σ = 0.11°–0.43°`), capacitor diameter/size-bucket estimation, L-to-R FIFO tracking with pass-through QC, and **calibrated 3×3 belt homography** ([`VisionSystem/homography.json`](VisionSystem/homography.json), **`0.116 mm RMS`** on `2026-12-23`).
2. **Motion & Actuation ([`MotorControls/`](MotorControls/README.md)):** 2-Axis ($XZ$) + Rotation ($R/\theta$, NEMA 11 `36T:36T` 1:1 spur gear) manipulator firmware for **STM32H723ZET6** on a **BIGTREETECH SKR Octopus Pro V1.1** board, 3× **TMC2240** SPI stepper drivers, and dual **AS5600** 12-bit magnetic encoders (Flash Sector 3 LUT-calibrated to `±0.0117 mm` X / `±0.0019 mm` Z). The Stage 4 production profile **[`XZ-Firmware`](MotorControls/MotionFirmware/Apps/xz_firmware/README.md)** implements an 18-state pick-rotate-place sequencer with camera-guided X pre-positioning, PLC stop-under-boom handshake (`PG11`/`PA0`), vacuum control (`PA3`, 15 s cutoff), size-bucketed pick depths, E-Stop/fault/R-neutral recovery, and native USB-C CDC + `USART2` binary transport (currently shipping with safe `bounds_confirmed=false`, `dry_run=true` defaults pending physical Stage 4 bench qualification).
3. **Conveyor & Material Handling ([`Program_Ladder/`](Program_Ladder/README.md)):** Continuous-feed conveyor workstation interlocked via a **Panasonic `FP0H-C32T` PLC** (FPWIN Pro7, `X0`–`X4` / `Y000`–`Y004`) stopping the capacitor under the X-axis boom on Optical Sensor 2 (`X1`), with `80 ms` settle (`T_Settle`) + `Y004`/`PG11` trigger + `PB11`/`X3` Ready handshake and Cylinders A/B (`Y001`/`Y002`).

```mermaid
flowchart LR
    A[Hikrobot MV-CE050-30UC<br/>Binning 2x2 · 28.86 FPS] --> B[Vision System<br/>yolo26n CUDA Graph + Homography 0.116mm]
    B -->|18B Binary + CRC16-CCITT<br/>USB-C CDC / USART2| C[Motion Controller<br/>STM32H723ZET6 SKR Octopus Pro V1.1]
    C -->|SPI1 + TIM2/TIM5/TIM23| D[3x TMC2240 Drivers<br/>X/Z NEMA 17 + R NEMA 11]
    C -->|I2C1 / I2C4| E[Dual AS5600 Encoders<br/>Sector 3 LUT Calibrated]
    C -->|J64 HE1- PA3 -> 24V Relay| F[Vacuum Solenoid &<br/>Venturi Suction Cup]
    G[Conveyor Belt] <-->|Sensor 2 & Cylinders A/B| H[Panasonic FP0H-C32T<br/>Ladder Logic]
    H <-->|Y004->PG11 / HE0-3 -> X0,X4,X2,X3| C
```

---

## 2. Current Project Status & Next To-Do (Stage 4 Integration)

| Subsystem | Current Status | Key Evidence |
| :--- | :--- | :--- |
| **Mechanical CAD & Enclosure** | ✅ **Production 16-part CAD + FEA verified** | [`Hardware/CAD/Production/README.md`](Hardware/CAD/Production/README.md), [`cad_redesign_comparison_20261221`](docs/testing/records/cad_redesign_comparison_20261221/README.md) (`0 mm³` interference, 36 CalculiX FEA runs) |
| **AS5600 + TMC2240 + RTT Telemetry** | ✅ **Bench & assembled mechanics verified** | [`as5600_post_lut_verified_20261208`](docs/testing/records/as5600_post_lut_verified_20261208/README.md), [`rtt_assembled_full_diagnostics_20261210`](docs/testing/records/rtt_assembled_full_diagnostics_20261210/README.md) (`500–992 Hz`, `0` drops) |
| **VisionSystem + Homography** | ✅ **7-phase live qualification + belt homography done** | [`vision_system_full_qualification_20261219`](docs/testing/records/vision_system_full_qualification_20261219/README.md) (`99.80%`, `28.86 FPS`), [`HOMOGRAPHY_CALIBRATION_NOTES.md`](VisionSystem/05_Hasil_Pengujian/HOMOGRAPHY_CALIBRATION_NOTES.md) (`0.116 mm RMS`) |
| **Stage 4 `XZ-Firmware` + Wiring** | ✅ **Code, safety hardening & 3D/2D wiring atlas complete** | [`Apps/xz_firmware/README.md`](MotorControls/MotionFirmware/Apps/xz_firmware/README.md) (`6/6` host CTest), [`docs/wiring-visualization/`](docs/wiring-visualization/README.md) |
| **Physical Stage 4 Cell Qualification** | ⏳ **Next To-Do (Active Bench Testing & Data Gathering)** | End-to-end physical pick-rotate-place trials pending hardware measurements below |

> **Architecture Decision (Bare-Metal Superloop + Pre-Positioning):** Stage 4 stays on the deterministic bare-metal superloop + priority-tiered hardware ISRs (`TIM23`/`TIM5`/`TIM2` prio 1–3; `PG15` EXTI disabled; physical mains shutoff on conveyor panel) rather than adding FreeRTOS prematurely (400 MHz Cortex-M7 has ample headroom with no slow blocking workloads). Because an XZ+R gantry has no along-belt $Y$ tracking axis, `XZ-Firmware` **pre-positions X** as soon as Vision sends `PICK`, pulses `PA0` (`HE0-` → `X0`, cap) or `PB0` (`HE2-` → `X2`, non-cap) for 1 s while holding `PB11` (`HE3-` → `X3`) Ready HIGH, and waits for `PG11` (`Y004`) before plunging Z.

### Immediate Next To-Do (Bench Testing & Data Gathering)
1. **Z & R Direction + 128 µstep Verification (`M0`/`M2`):** Low-current jog to confirm `XZ_BOARD_Z_INVERT_DIR` (preventing downward homing into the belt) and `R` CW/CCW sign, then qualify StallGuard4 homing (`sg4_thrs_home`) and timer ISR headroom at 128 µsteps on the assembled rig.
2. **Conveyor Travel Time & Coasting Data:** Measure `Sensor 1 → Sensor 2` transit time (confirming X pre-positioning budget; consider setting `standby_x_01mm` near belt center `~1120` to halve worst-case X travel from `2.14 s` to `1.12 s`) and stopping/coasting distance $d_{\text{coast}}$ to tune PLC `TIMH 0000` / `TIMH 0001`.
3. **Machine-Frame Calibration (`X0`, `SAFE_Z`, `PICK_DEPTH` per Size Bucket):** Measure the single machine origin offset `X0` at homography anchor `P1`, qualify `J40/PC5` NPN NO inductive Z lower-travel stop (`LJ12A3-4-Z/BX`, `J38=12V`, `J84` installed), set `SAFE_Z` + `pick_depth_by_size_01mm` (`SMALL`/`MEDIUM`/`LARGE`) + `place_pass_x`/`place_reject_x`, and verify whether capacitor height parallax ($h_{\text{cap}}$) correction is needed.
4. **Vacuum Dwell & Thermal Envelope:** Measure physical Venturi grip/release dwell (`150 ms` / `100 ms` defaults) on real capacitors and verify TMC2240 driver temperatures inside the enclosed `SKR_Enclosure` hood during sustained cycles.
5. **End-to-End Closed-Loop Sorting Trials (`N = 100`):** Run live Vision (`4_detect_realtime.py` with `camera_config.json` + `homography.json`, auto-logging to a session dir or explicit `--session-dir <path>`) + `XZ-Firmware` (`bounds_confirmed=true`, `dry_run=false`) + Panasonic `FP0H-C32T` PLC ladder (`Program_Ladder/FP0H_Conveyor_Fixed.ldt` / `.xml`) and log quantitative accuracy, repeatability, and cycle-time evidence into `docs/testing/`.

---

## 3. Documentation Architecture

All core engineering specifications, protocols, wiring diagrams, interactive harness viewers, logbooks, and test guides are structured in [`docs/`](docs/):

```text
docs/
├── architecture/
│   ├── system_overview.md            # Block diagrams, development roadmap, diagnostics & visualization goals
│   ├── communication_protocol.md     # 18-byte Host->STM32 UART/USB-CDC frame, size buckets, R-ack & CRC16
│   └── motion_diagnostics_design.md  # Dual-axis STM32->Host binary records, status bits & metrology
├── hardware/
│   ├── wiring.md                     # SKR Octopus Pro V1.1, TMC2240, AS5600, J64 relays (HE0–2), PG11 PLC & PC5 NPN probe
│   ├── bom_and_mechanics.md          # Bill of Materials, XZ+R gantry mechanics, SKR enclosure & Z-Limit
│   ├── diagnostics_datasheet_notes.md # Verified AS5600 & TMC2240 datasheet reference and open questions
│   └── Datasheets/                   # Bundled official vendor PDFs (TMC2240 Rev 2, AS5600 v1-06)
├── wiring-visualization/             # Offline 3D Three.js Workbench (index.html) & 2D Bench Atlas (2d-atlas.html)
├── logbook/                          # Multi-member Indonesian TA LaTeX logbook template & Weeks 1–10 PDFs
└── testing/
    ├── README.md                     # Automated test suites, qualification records & bench verification index
    ├── test_methodology.md           # V-model testing hierarchy, RTT vs. UART policy & verification commands
    ├── records/                      # Stage 1/2 bring-up, AS5600 LUT, RTT diagnostics, Vision 7-phase & CAD FEA
    └── Perencanaan_Test_Realcase_XZ_Manipulator_Lengkap.xlsx
```

---

## 4. Subsystems & Directory Layout

```text
XZ-Manipulator-Controls/
├── docs/                  # Architecture, wire contracts, hardware wiring, 3D/2D harness viewer, logbook & tests
├── Hardware/              # BTT Octopus Pro V1.1 & Stepper Driver submodules + Production 16-part CAD / Enclosure
├── MotorControls/         # Embedded STM32 firmware profiles, C drivers, emulation, MATLAB & CLI tools
├── packages/              # Shared Python libraries (motion_diagnostics framing, status bits, CSV & metrics)
├── Program_Ladder/        # Panasonic FP0H-C32T conveyor ladder logic (FPWIN Pro7 / IEC 61131-3)
├── legacy/                # Archived legacy NUCLEO-STM32F446RE hardware & firmware artifacts
└── VisionSystem/          # Host PC Python / yolo26n computer vision, calibrated homography & UART telemetry
```

| Subsystem / Directory | Primary Role | Documentation |
| :--- | :--- | :--- |
| **[`Hardware/CAD/Production/`](Hardware/CAD/Production/)** | Production 16-part CAD (`Frame` + `X_Carriage_Optimal` 36T:36T 1:1 head + `Z-Limit`), `SKR_Enclosure`, `Wiring_Parts` & COTS models | [`Hardware/CAD/Production/README.md`](Hardware/CAD/Production/README.md), [`docs/wiring-visualization/README.md`](docs/wiring-visualization/README.md) |
| **[`Hardware/BIGTREETECH-OCTOPUS-Pro/`](Hardware/BIGTREETECH-OCTOPUS-Pro/)** | Official BTT Octopus Pro V1.1 schematics, pinouts & hardware manual (git submodule) | [`docs/hardware/wiring.md`](docs/hardware/wiring.md) |
| **[`legacy/`](legacy/README.md)** | Archived `NUCLEO-F446RE` schematics/PCB (`XZ-Controller`), datasheets, and F446 TMC2240 examples | [`legacy/README.md`](legacy/README.md) |
| **[`MotorControls/`](MotorControls/)** | Embedded STM32 subsystem (multi-profile H723 firmware, drivers, emulation & host CLI) | [`MotorControls/README.md`](MotorControls/README.md) |
| ├── **[`MotionFirmware/`](MotorControls/MotionFirmware/)** | STM32H723ZET6 CMake/Ninja suite (`xz_firmware`, `motion_diagnostics`, `stallguard_cli`, `z_bounce_emulation`, `usb_cdc`, `motion_characterization`, `as5600_tuner`), flash/DFU scripts & BTT bootloader guide (`tools/btt_bootloader/`) | [`MotionFirmware/README.md`](MotorControls/MotionFirmware/README.md), [`Apps/xz_firmware/README.md`](MotorControls/MotionFirmware/Apps/xz_firmware/README.md), [`Apps/usb_cdc/README.md`](MotorControls/MotionFirmware/Apps/usb_cdc/README.md) |
| ├── **[`MotionFirmware/tools/diag/`](MotorControls/MotionFirmware/tools/diag/)** | Host Python bench CLI (`motion-diag`) for capture, sequences, heartbeats & reports | [`tools/diag/README.md`](MotorControls/MotionFirmware/tools/diag/README.md) |
| ├── **[`Drivers/`](MotorControls/Drivers/)** | Modular, host-tested C drivers for TMC2240 (SPI), AS5600 (I2C), and TinyUSB (`USB_OTG_HS`) | [`AS5600/README.md`](MotorControls/Drivers/AS5600/README.md), [`TMC2240-Driver/README.md`](MotorControls/Drivers/TMC2240-Driver/README.md) |
| ├── **[`matlab/`](MotorControls/matlab/)** | MATLAB/Simulink workspace for plant modeling, AS5600 noise analysis & thesis plots | [`matlab/README.md`](MotorControls/matlab/README.md) |
| ├── **[`Emulation/`](MotorControls/Emulation/)** | Python `MockFirmwareServer` for offline STM32H723 `VisionUart` TCP protocol testing | [`Emulation/README.md`](MotorControls/Emulation/README.md) |
| └── **[`tests/emulation/`](MotorControls/tests/emulation/)** | Automated STM32 UART protocol verification test suite | [`run_tests.py`](MotorControls/tests/emulation/run_tests.py) |
| **[`packages/motion_diagnostics/`](packages/motion_diagnostics/)** | Shared Python wire decoder, CRC16, correlation registry, long-form CSV & metrology | [`packages/motion_diagnostics/README.md`](packages/motion_diagnostics/README.md), [`motion_diagnostics_design.md`](docs/architecture/motion_diagnostics_design.md) |
| **[`VisionSystem/`](VisionSystem/)** | YOLO capacitor detection, continuous $[0^\circ, 360^\circ)$ orientation, circular-median smoothing, 3×3 homography calibration, conveyor tracking & bench debug tools (`04_Source_Code/tools/`) | [`VisionSystem/README.md`](VisionSystem/README.md) *(Indonesian)* |
| **[`Program_Ladder/`](Program_Ladder/)** | Panasonic `FP0H-C32T` conveyor control ladder logic (FPWIN Pro7 / IEC 61131-3 `.ldt`/`.xml`/`.pdf`) | [`Program_Ladder/README.md`](Program_Ladder/README.md) |

---

## 5. Quick Start Guide

### Prerequisites & Dependencies

You only need the toolchain for the subsystem(s) you plan to run. All Python projects use [`uv`](https://github.com/astral-sh/uv) and target **Python 3.10+** (examples use **Python 3.12**).

| Subsystem | Required Tools & Packages | Optional / Hardware-Only Dependencies |
| :--- | :--- | :--- |
| **All (Repo Checkout)** | `git` (with submodule support for `Hardware/BIGTREETECH-OCTOPUS-Pro` and `Hardware/BIGTREETECH-Stepper-Motor-Driver`) | — |
| **Vision System (`VisionSystem/`)** | `uv`, Python `>=3.10`. Declared in `VisionSystem/pyproject.toml`: `motion-diagnostics` (local editable), `numpy`, `opencv-python`, `pyserial`; dev group: `pytest>=8`, `ruff` | `ultralytics` (YOLO inference — installed separately via `uv pip install`), trained weights at `VisionSystem/03_Models/best.pt`, dataset at `VisionSystem/02_Dataset/` (offline eval), USB webcam & USB-UART adapter (`COMx`) |
| **Host Bench CLI (`MotorControls/MotionFirmware/tools/diag/`)** | `uv`, Python `>=3.10`. Declared in `tools/diag/pyproject.toml`: `motion-diagnostics` (local editable), `pyserial>=3.5`; dev group: `pytest>=8`, `ruff` | `rerun-sdk` (optional, for viewing `.rrd` timeline captures in `docs/testing/records/`), STM32H723 over USB-C CDC or `USART2` |
| **Shared Wire/Metrology Package (`packages/motion_diagnostics/`)** | `uv`, Python `>=3.10` (pure Python stdlib runtime; `hatchling` build backend; dev group: `pytest>=8`, `ruff`) | — |
| **STM32H723 Firmware Build (`MotorControls/MotionFirmware/`)** | **CMake `>=3.22`**, **Ninja**, **Arm GNU Toolchain** (`arm-none-eabi-gcc`, `arm-none-eabi-objcopy`, `arm-none-eabi-size`), plus **network + `git`** on first configure (`ENABLE_SCRUTINY=ON` by default fetches `scrutiny-embedded` `v0.7.2` via `FetchContent`; pass `-DENABLE_SCRUTINY=OFF` for offline builds) | `sccache` (optional compiler cache), **SEGGER J-Link** (`JLink.exe` for `flash.cmd` SWD flashing & `JLinkRTTViewer.exe` for RTT logs), or **STM32CubeProgrammer** (`STM32_Programmer_CLI.exe` for `flash_dfu.cmd` USB-C DFU) |
| **Host C Unit Tests (`AS5600`, `TMC2240-Driver`, `motion_diagnostics`)** | **CMake `>=3.22`**, **Ninja**, host C11 compiler (`clang` or `gcc`), `ctest`, plus `arm-none-eabi-gcc` for the Cortex-M7 compile pass in `run_tests.ps1` | — |
| **AS5600 Tuner (`as5600_tuner`)** | Same as STM32H723 Firmware Build (`ENABLE_SCRUTINY=ON`) | `scrutiny` CLI + `arm-none-eabi-c++filt` on `PATH` (for post-build `.sfd` generation & Scrutiny server/GUI), `rtt-bridge` (optional J-Link RTT-to-UDP bridge) |
| **MATLAB Analysis (`MotorControls/matlab/`)** | MATLAB (R2023a+ recommended; Signal Processing Toolbox for FFT/PSD noise analysis) | Simulink (for closed-loop plant models) |
| **Conveyor PLC (`Program_Ladder/`)** | **Panasonic Control FPWIN Pro7** (and `rungkit` for IEC `.ldt`/`.ldtest` simulation) | Panasonic `FP0H-C32T` PLC + USB programming cable |
| **ESP32 Legacy Serial Bridge (`VisionSystem/.../firmware_esp32/`)** | Arduino IDE / `arduino-cli` with ESP32 board package + `ESP32Servo` library | ESP32 DevKit (legacy bridge only; primary target is STM32H723) |

---

### Step 0: Clone Repository & Initialize Submodules

```powershell
git clone --recurse-submodules https://github.com/MorisSintong/XZ-Manipulator-Controls.git
cd XZ-Manipulator-Controls

# If already cloned without submodules:
git submodule update --init --recursive
```

---

### A. Vision System (Host PC)

Run from the repository root:

```powershell
# 1. Create venv and sync declared dependencies (numpy, opencv-python, pyserial, local motion-diagnostics, pytest, ruff)
uv sync --project VisionSystem --python 3.12

# 2. Verify offline math, CRC16 framing, tracker debounce, launcher portability & transport tests (no camera/YOLO/hardware needed)
uv run --project VisionSystem python VisionSystem\tests\verify_vision_system.py
uv run --project VisionSystem pytest VisionSystem\tests

# 3. (For live camera / image / video YOLO inference) Install Ultralytics into the VisionSystem venv
uv pip install --python VisionSystem\.venv\Scripts\python.exe ultralytics
# Ensure trained YOLO weights exist at: VisionSystem\03_Models\best.pt

# 4. Run real-time detection & 18-byte binary UART/USB-CDC telemetry stream
#    (auto-loads VisionSystem\camera_config.json and VisionSystem\homography.json when present)
uv run --project VisionSystem python VisionSystem\04_Source_Code\4_detect_realtime.py --uart-port COM11 --conf 0.55
# Or run offline on a video file without hardware:
uv run --project VisionSystem python VisionSystem\04_Source_Code\6_test_video.py --video path\to\video.mp4 --no-uart
# Bench debug, A4 calibration grid generator & data collection tools live in VisionSystem\04_Source_Code\tools\ (launchers 7_–9_ in 06_Launchers\)
```

---

### B. Host Bench Diagnostics & Characterization CLI (`motion-diag` / `motion-characterize`)

Used for live STM32H723 homing, move diagnostics, encoder noise capture, and motor characterization over UART/USB-CDC:

```powershell
# 1. Sync the host CLI environment (installs motion-diag, motion-characterize, pyserial, local motion-diagnostics)
uv sync --project MotorControls\MotionFirmware\tools\diag --python 3.12

# 2. Run unit tests for the shared wire library and host CLI (no hardware required)
uv run --project packages\motion_diagnostics pytest packages\motion_diagnostics\tests
uv run --project MotorControls\MotionFirmware\tools\diag pytest MotorControls\MotionFirmware\tools\diag\tests

# 3. Inspect available CLI commands
uv run --project MotorControls\MotionFirmware\tools\diag motion-diag --help
uv run --project MotorControls\MotionFirmware\tools\diag motion-characterize --help
```

---

### C. Motion Firmware, C Drivers & Emulation (STM32H723ZET6 / SKR Octopus Pro V1.1)

Ensure `cmake`, `ninja`, `arm-none-eabi-gcc`, and a host C compiler (`clang` or `gcc`) are on `PATH`:

```powershell
# 1. Build STM32H723 firmware profiles (Debug = motion_diagnostics; Release-XZFirmware = Stage 4 XZ-Firmware)
Push-Location MotorControls\MotionFirmware
cmake --preset Debug          # Add -DENABLE_SCRUTINY=OFF for offline builds
cmake --build --preset Debug
# Or build Stage 4 production release (XZ-Firmware):
cmake --preset Release-XZFirmware
cmake --build --preset Release-XZFirmware --target XZ-Firmware
Pop-Location

# 2. Run all host C & Python verification suites via justfile (or run individually below)
just verify           # ruff + ty + all Python tests + all C host tests (incl. just test-host-xz)

# 2b. Run host CTest + Cortex-M7 compile check for motion_diagnostics
# (Pass -HostCompiler clang if using LLVM-MinGW instead of gcc)
.\MotorControls\MotionFirmware\Apps\motion_diagnostics\Tests\run_tests.ps1 -HostCompiler clang

# 3. Run host C unit tests for AS5600 and TMC2240 drivers
cmake -S MotorControls\Drivers\AS5600 -B MotorControls\Drivers\AS5600\build-host -G Ninja -DCMAKE_C_COMPILER=clang -DAS5600_BUILD_TESTS=ON
cmake --build MotorControls\Drivers\AS5600\build-host
ctest --test-dir MotorControls\Drivers\AS5600\build-host --output-on-failure

cmake -S MotorControls\Drivers\TMC2240-Driver\Tests -B MotorControls\Drivers\TMC2240-Driver\Tests\build-host -G Ninja -DCMAKE_C_COMPILER=clang
cmake --build MotorControls\Drivers\TMC2240-Driver\Tests\build-host
ctest --test-dir MotorControls\Drivers\TMC2240-Driver\Tests\build-host --output-on-failure

# 4. Run STM32H723 mock UART protocol test suite (no hardware required)
uv run --project VisionSystem python MotorControls\tests\emulation\run_tests.py

# 5. Flash to SKR Octopus Pro V1.1
#    SWD via SEGGER J-Link (requires C:\tools\jlink\JLink.exe):
#    flash.cmd profiles: diagnostics | stallguard | zbounce | usb_cdc | characterization | as5600_tuner
Push-Location MotorControls\MotionFirmware
.\flash.cmd diagnostics
#    Or flash XZ-Firmware via probe-rs (J-Link OB):
#    probe-rs download --chip STM32H723ZETx build\Release-XZFirmware\XZ-Firmware.elf
#    probe-rs reset --chip STM32H723ZETx
#    Or USB-C DFU (requires STM32CubeProgrammer CLI + BOOT0 jumper fitted):
#    .\flash_dfu.cmd
Pop-Location
```

---
## 6. Developer & AI Assistant Guidelines

- **Vision Remediation Baseline & Guardrails:** Contributors working on the vision pipeline or STM32 integration must preserve the completed remediation baseline and verification contracts in [`VisionSystem/REMEDIATION_PLAN_AI.md`](VisionSystem/REMEDIATION_PLAN_AI.md).
- **Environment & Toolchains:** System setup guidelines, compiler paths, and developer preferences are detailed in [`AGENTS.md`](AGENTS.md) and [`CLAUDE.md`](CLAUDE.md).
