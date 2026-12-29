# Testing Methodology & Acceptance Criteria

**Project:** XZ-Manipulator-Controls Quality Control & Sorting System  
**Test Reference Document:** [`Perencanaan_Test_Realcase_XZ_Manipulator_Lengkap.xlsx`](Perencanaan_Test_Realcase_XZ_Manipulator_Lengkap.xlsx)  

---

## 1. Testing Hierarchy

To ensure system reliability before full-speed conveyor integration, the verification process follows a multi-tier V-model testing architecture:

```text
               +-------------------------------------------+
               | Level 4: End-to-End Sorting Integration   |
               +-------------------------------------------+
                                   ^
               +-------------------------------------------+
               | Level 3: Hardware-in-the-Loop (HIL)       |
               +-------------------------------------------+
                                   ^
               +-------------------------------------------+
               | Level 2: Subsystem Bench Tests            |
               +-------------------------------------------+
                                   ^
               +-------------------------------------------+
               | Level 1: Unit & Driver Verification       |
               +-------------------------------------------+
```

---

## 2. Test Suites & Verification Matrix

### Level 1: Unit & Driver Verification
- **AS5600 Magnetic Encoder Driver:**
  - Fast-read register integrity, magnet status diagnostics (`MD`, `ML`, `MH`), noise variance measurement at standstill.
  - Test harness located at [`MotorControls/Drivers/AS5600/tests/`](../../MotorControls/Drivers/AS5600/tests).
  - Empirical 4-stage bench characterization records: [`as5600_weak_magnet_baseline_20261206`](records/as5600_weak_magnet_baseline_20261206/README.md) → [`as5600_x_marginal_gap_20261208`](records/as5600_x_marginal_gap_20261208/README.md) → [`as5600_x_fixed_enclosure_20261208`](records/as5600_x_fixed_enclosure_20261208/README.md) → [`as5600_post_lut_verified_20261208`](records/as5600_post_lut_verified_20261208/README.md).
- **TMC2240 Stepper Driver:**
  - SPI communication verify (`IFCNT`, `GCONF`, `DRV_STATUS`).
  - Current scaling (`GLOBALSCALER`, `IHOLD_IRUN`) and microstep accuracy ($1/16$, $1/256$).
  - StallGuard4 homing threshold tuning (`SG4_THRS`) without hard mechanical crashes.
  - Test harness located at [`MotorControls/Drivers/TMC2240-Driver/Tests/`](../../MotorControls/Drivers/TMC2240-Driver/Tests).

### Level 2: Subsystem Bench Tests *(Verified)*
- **Vision Pipeline & Live Camera Qualification:**
  - Offline verification (`58` `verify_vision_system.py` + `42` `pytest`): continuous angle $\le \pm 2.5^\circ$ across $[0^\circ, 360^\circ)$, circular-median smoothing, diameter/size-bucket packing, 3×3 homography, 18-byte CRC16 framing, and MVS SDK lifecycle.
  - Live hardware qualification ([`vision_system_full_qualification_20261219`](records/vision_system_full_qualification_20261219/README.md)): Hikrobot `MV-CE050-30UC` Binning 2×2 `1296×972` + `yolo26n` CUDA Graph @ `28.86 FPS`, `99.80%` 4-class accuracy across 500 live frames, `0/400` flips, `1σ = 0.11°–0.43°`.
  - Physical conveyor homography ([`HOMOGRAPHY_CALIBRATION_NOTES.md`](../../VisionSystem/05_Hasil_Pengujian/HOMOGRAPHY_CALIBRATION_NOTES.md)): `VisionSystem/homography.json` calibrated to **`0.116 mm RMS`** (`2026-12-23`).
- **Motion Firmware, Assembled Mechanics & Protocol Tests:**
  - Dual-axis + R-axis RTT diagnostics on assembled frame ([`rtt_assembled_full_diagnostics_20261210`](records/rtt_assembled_full_diagnostics_20261210/README.md)), CAD 36-run FEA comparison ([`cad_redesign_comparison_20261221`](records/cad_redesign_comparison_20261221/README.md)), Stage 4 `xz_firmware` host CTest (`6/6` via `just test-host-xz`), and 11-test mock UART emulation ([`MotorControls/tests/emulation/`](../../MotorControls/tests/emulation)).
  - **Pending Level 2/3 measurements:** Z/R physical polarity + 128 µstep SG4/ISR load, vacuum grip/release dwell (`150 ms` / `100 ms` defaults) on real capacitors, and closed-hood `SKR_Enclosure` thermal soak.

### Level 3: Hardware-in-the-Loop (HIL) *(Next Active Phase)*
- **Conveyor Transit, Coasting & PLC Stop-Under-Boom Handshake:**
  - Measure `Sensor 1 → Sensor 2` travel time (verifying camera-guided X pre-positioning budget before Sensor 2 stops the belt) and belt coasting distance $d_{\text{coast}}$ to tune PLC `TIMH 0000` / `TIMH 0001`.
  - Verify `PG11` (`J33 STOP3` ← `Y004`) trigger + `PA0`/`PB0` (`J64 HE0-`/`HE2-` → `X0`/`X2`) 1 s classification pulses + `PB11` (`J64 HE3-` → `X3`) PLC Ready handshake and `PC5` (`J40 PROBE`) NPN NO inductive Z lower-travel stop (`LJ12A3-4-Z/BX`, `J38=12V`, `J84` installed) under live conveyor operation.
- **Machine Datum & Repeatability:**
  - Measure machine origin offset `X0` at homography anchor `P1`, calibrate `SAFE_Z` and `pick_depth_by_size_01mm` (`SMALL`/`MEDIUM`/`LARGE`), and verify closed-loop X/Z positioning repeatability ($\le \pm 0.2\ \text{mm}$) plus NEMA 11 R-axis angular accuracy & backlash.

### Level 4: Real-Case End-to-End Sorting *(Pending Level 3 Sign-Off)*
- **Sorting Success Rate:**
  - Testing batches of $N = 100$ capacitors with varied orientations and random mixed polarities using `XZ-Firmware` (`bounds_confirmed=true`, `dry_run=false`), `4_detect_realtime.py --session-dir VisionSystem/results/stage4_run1`, and Panasonic `FP0H-C32T` PLC (`Program_Ladder/FP0H_Conveyor_Fixed.ldt`).
  - Target criteria: $\ge 95\%$ correct classification and placement accuracy, plus logged cycle-time breakdown (`X pre-position`, `Z plunge/lift`, `vacuum dwell`, `R rotate`, `place`).

---

## 3. Data Capture & Telemetry Transport Policy (SEGGER RTT vs. UART)

All hardware test campaigns must separate **high-rate real-time telemetry** from **interactive diagnostics / vision command transport**:

| Transport | Intended Role | Rate / Behavior |
| :--- | :--- | :--- |
| **SEGGER RTT Channel 1 (`rtt-bridge`)** or **Scrutiny RTT** | **Mandatory** for high-speed / near-real-time full-machine diagnostic capture (continuous encoder trajectories, 20 Hz PLL velocity sweeps, live TMC2240 StallGuard4 & `CS_ACTUAL` curves, AS5600 `MAGNITUDE`/`AGC`, `VM`, driver temperatures, closed-loop tracking residuals, FFT/PSD noise sweeps). | **500–1000 Hz** (`rtt 1 [hz]`, default `500 Hz`) non-blocking `32 KB` ring buffer (`SEGGER_RTT_MODE_NO_BLOCK_SKIP`, `_SEGGER_RTT = 0x24000028`) over J-Link SWD; concurrent dual-I²C IT encoder reads + staggered ADC/encoder diagnostics (`500.14 Hz` exact, `max dt = 2.85 ms`, `0` drops; `880 Hz` at `rtt 1 1000` in `-O0` Debug, `0` drops), completely decoupled from UART. |
| **UART (`COM11`, 115,200 baud)** + **RTT Channel 0 (ASCII mirror)** | User-viewable interactive CLI diagnostics (`get`, `diag`, `home`, `jog`, `cal_lut`, `rtt [0|1] [hz]`), static point-by-point checks, and the **18-byte binary `VisionSystem` protocol (`0xAA 0x55`)**. | Intentionally throttled (`4 Hz` status, `50 Hz` homing, `~20 Hz` on-demand CLI) so text output never saturates UART. **Do not** poll ASCII `diag` over UART to capture moving-axis waveforms. |

**Unified 24-Channel RTT Channel 1 Schema (`stallguard_cli`):**
`t` (ms, `0.01 ms` DWT resolution), `xr/xu/xc/xv/xp/xsg/xcs/xmg/xag` (X calibrated raw, uncal raw, unwrapped counts, PLL `deg/s`, stepgen µsteps, live StallGuard4, `CS_ACTUAL`, AS5600 magnitude & AGC), `zr/zu/zc/zv/zp/zsg/zcs/zmg/zag` (Z mirror), `rp/rsg` (Rotation Theta µsteps & StallGuard4), `vm` (bus voltage mV), `xt/zt` (X/Z TMC2240 junction temp in `0.1 °C`).

Example headless high-speed capture directly into Rerun `.rrd` + `.jsonl` (enable via CLI `rtt 1` or `rtt 1 1000`, disable via `rtt 0`):
```powershell
rtt-bridge jlink --device STM32H723ZE --channel 1 --rtt-address 0x24000028 --duration 15 --no-rerun --rrd build/capture.rrd --jsonl build/capture.jsonl --summary-json
```

---

## 4. Automated Test Execution Commands

See [`docs/testing/README.md`](README.md) for the complete host and firmware verification command matrix.

### Full Verification Shortcut (`justfile`)
```powershell
# Run ruff, ty, all Python suites (VisionSystem + motion_diagnostics + diag CLI), and all C host CTest suites (incl. xz_firmware)
just verify
```

### Vision System Programmatic Verification
```powershell
# Run the automated vision verification suite (58 tests: Angle, CRC, Homography, Debounce, MVS SDK, Launchers)
uv run --project VisionSystem python VisionSystem\tests\verify_vision_system.py
# Run pytest suite (42 tests: binary transport, size buckets & diameter, debug tools)
uv run --project VisionSystem pytest VisionSystem\tests
# Or run standalone offline validation
uv run --project VisionSystem python VisionSystem\04_Source_Code\3_test_offline.py
```

### STM32 Firmware, UART Protocol & Driver Verification
```powershell
# 1. Stage 4 XZ-Firmware host CTest (6/6 suites)
just test-host-xz

# 2. STM32H723 UART Protocol Emulation Suite (11 test cases, mock server)
uv run --project VisionSystem python MotorControls\tests\emulation\run_tests.py --mode mock

# 3. AS5600 Host CTest verification (CMake host branch requires Clang)
cmake -S MotorControls\Drivers\AS5600 -B MotorControls\Drivers\AS5600\build-host -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++
cmake --build MotorControls\Drivers\AS5600\build-host
ctest --test-dir MotorControls\Drivers\AS5600\build-host --output-on-failure
```

---

## 5. Test Matrix Tracking Sheet

All quantitative measurements, sensor readings, motor current logs, and sorting success tallies are recorded in the official spreadsheet:  
👉 [`Perencanaan_Test_Realcase_XZ_Manipulator_Lengkap.xlsx`](Perencanaan_Test_Realcase_XZ_Manipulator_Lengkap.xlsx)
