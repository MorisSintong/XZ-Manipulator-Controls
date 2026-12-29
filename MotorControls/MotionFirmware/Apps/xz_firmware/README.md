# `XZ-Firmware` (Stage 4)

`XZ-Firmware` is the release-profile STM32H723 firmware for the SKR Octopus Pro V1.1 X/Z/R manipulator. It provides bounded 18-state pick-rotate-place sequencing with camera-guided X pre-positioning, PLC trigger input (`PG11`) and 1 s self-lock classification pulses (`PA0`/`HE0-` capacitor detected, `PB0`/`HE2-` non-capacitor detected), vacuum control (`PA3`/`HE1-`, 15 s cutoff), `PC5` (`J40`) Z-MIN inductive lower-travel safety interlock, StallGuard4 crash detection, size-bucketed pick depths (`class_id` bits `4..5`), dual AS5600 encoder supervision (`XZ_BOARD_REQUIRE_ENCODERS=1`), fault/R-neutral recovery (`XZ_DIAG_R_NEUTRAL_REQUIRED` + `RN`/`OK` HOME ack), dual binary transport over USB-C CDC + `USART2`, RTT Ch 0 NDJSON telemetry, and `IWDG1`-supervised operation.

- Architecture: [`ARCHITECTURE.md`](ARCHITECTURE.md)
- Coding standard: [`CODING_STANDARD.md`](CODING_STANDARD.md)

## Pin map

| Function | MCU pin / connector | Configuration |
| :--- | :--- | :--- |
| PLC trigger input | `PG11` / `J33` `STOP3` | `GPIO_PULLUP`, active-LOW dry contact (`COM`/`NO`), 8 ms debounce; remove `J19` (`DIAG3`) and keep `MOTOR3` empty |
| Capacitor detected out | `PA0` / `J64` `HE0-` | `1000 ms` pulse on accepted capacitor `PICK` (`class 1/2`) to latch PLC self-lock (`HY1904C` via `CD4504B`, `V_FUSED`) |
| Vacuum output | `PA3` / `J64` `HE1-` | 15 s hard ON cutoff; pin/port macro-overridable in `xz_board.h` |
| Non-capacitor out | `PB0` / `J64` `HE2-` | `1000 ms` pulse on accepted non-capacitor `PICK` (`class 0`) to latch PLC self-lock |
| PLC Ready output (`HE3`) | `PB11` / `J64` `HE3-` | Fail-safe Ready (`XZ_BOARD_PLC_READY_ON_HE3=1` default) → FP0H `X3` (`I_MCU_Rdy`); `HIGH` at `READY`/`MOVE_X_PICK`/`WAIT_PLC`, `LOW` during pick/home/fault |
| Z-MIN inductive probe | `PC5` / `J40` `PROBE` | `LJ12A3-4-Z/BX` NPN NO, `J38=12V`, `J84` installed, active-LOW (`2 ms` debounce), halts downward Z motion |
| E-Stop | *(Not wired on MCU)* | `PG15`/`J34` `STOP7` EXTI disabled in firmware; physical mains shutoff on conveyor panel; MCU uses software `CMD_ABORT` & fault latches |
| Heartbeat / status LED | `PD15` / `FAN5` | Ready/active/fault indication |
| X axis | `TIM5` (prio `2`), `SPI1`, `I2C1` | `I2C1` encoder on `PB8`/`PB9` (`J73`) |
| Z axis | `TIM2` (prio `3`), `SPI1`, `I2C4` | `I2C4` encoder on `PB6`/`PB7` (`J43`, `3.3V` from `J35` Pin 3) |
| R/theta axis | `TIM23` (prio `1`), `SPI1` | Open-loop NEMA 11 (`1:1`, `XZ_R_STEPS_NUM/DEN = 64/9` in `xz_config.h`; CAD `36T:36T`); interrupted move latches `R_NEUTRAL_REQUIRED` (bit 18) |
| Host binary link | `PA11`/`PA12` USB-C CDC; `PD5`/`PD6` `USART2` (`J26`) | 18-byte VisionSystem frames (incl. size buckets in `class_id` bits `4..5`) and `D3 7E` replies |

## Build

```powershell
# Inert safe defaults (bounds_confirmed=0, dry_run=1) -> build/Release-XZFirmware/XZ-Firmware.{elf,hex,bin}
cmake --preset Release-XZFirmware
cmake --build --preset Release-XZFirmware --target XZ-Firmware

# Live-calibrated commissioning preset (XZ_LIVE_CALIBRATED=ON: bounds_confirmed=1, dry_run=0, place_z=138.6 mm)
# NOTE: Both place_pass_x and place_reject_x are currently equal at 110.0 mm (1100) for commissioning until separate bin coordinates are measured.
cmake --preset Release-XZFirmware-Live
cmake --build --preset Release-XZFirmware-Live --target XZ-Firmware
```

## Host tests

```powershell
just test-host-xz
```

## Diagnostics over SEGGER RTT (Channel 0 NDJSON)

`xz_board.c` emits probe-agnostic, non-blocking (`SEGGER_RTT_MODE_NO_BLOCK_SKIP`, `4096`-byte up-buffer) line-delimited JSON on RTT Channel 0 from the main superloop only. The same firmware works with SEGGER J-Link (`JLinkRTTClient` / `rtt-bridge jlink`), `probe-rs attach`, or OpenOCD `rtt server`.

| `ev` | Trigger | Fields |
| :--- | :--- | :--- |
| `boot` | Once at `fw_app_init()` | `t`, `usb`, `cfg_ok`, `dry`, `bounds`, `x_drv`, `z_drv`, `r_drv` |
| `cmd` | Valid 18 B host frame | `t`, `src` (`"usb"`\|`"uart"`), `type`, `obj`, `cls`, `x`, `y`, `ang`, `corr` |
| `rx_err` | Parser CRC/format error | `t`, `src`, `kind` (`"crc"`\|`"fmt"`), `crc_n`, `fmt_n` |
| `reply` | Every `D3 7E` TX frame | `t`, `rec` (`129`/`130`/`131`), `len`, `ok`, `seq`, `st`, `faults` |
| `state` | State, fault, PLC, vacuum, cap/non-cap, or Z-probe edge | `t`, `from`, `to`, `faults`, `homed`, `estop` (`0`), `plc`, `vac`, `cap`, `ncap`, `zprobe` |
| `stat` | Periodic (`XZ_BOARD_RTT_STAT_MS`, default `1000 ms`, `0` disables) | `t`, `st`, `faults`, `homed`, `x_st`, `z_st`, `x_enc`, `z_enc`, `x_agc`, `z_agc`, `x_drv`, `z_drv`, `usb_up`, `rx_ok`, `rx_err`, `rej`, `drops`, `rtt_drops` |

## Pre-hardware bring-up & Stage 4 next to-do checklist

- **Open hardware item (M0 — Z/R direction):** Z homing direction is unverified (`XZ_BOARD_Z_INVERT_DIR = 0` vs `stallguard_cli` `invert_dir=true`); a wrong sign drives Z toward the conveyor. Jog Z and R at low current first to confirm physical direction before the first Z home.
- **Open hardware item (M2 — 128 µstep SG4 & ISR load):** Existing StallGuard4 tuning was characterized at 16 µsteps; verify `sg4_thrs_home`/`drop_ratio` and `TIM2`/`TIM5`/`TIM23` ISR headroom at 128 µsteps (`25,600` µsteps/rev) on the bench.
- **Conveyor timing & `standby_x` tuning:** Measure `Sensor 1 → Sensor 2` transit time and belt coasting distance $d_{\text{coast}}$ on the real conveyor; consider setting `XZ_DEFAULT_STANDBY_X_01MM` near belt center (`~1120` = `112 mm`) to halve worst-case X pre-positioning time (`2.14 s → 1.12 s`).
- **Machine datum & size-bucketed Z depths:** Measure the single machine offset `X0` at homography anchor `P1` (`VisionSystem/homography.json`, `0.116 mm RMS`), qualify `SAFE_Z`, `pick_depth_by_size_01mm` (`SMALL`/`MEDIUM`/`LARGE`), `place_pass_x`/`place_reject_x`, and real vacuum grip/release dwell (`150 ms` / `100 ms` defaults).
- **Wiring safety checks (power off):** Verify the spare conveyor panel relay `COM`/`NO` dry contact wired to `J33` (`STOP3`/`PG11`) is isolated from `24 V`/mains, `J19` (`DIAG3`) is removed, and `MOTOR3` is empty.
- **Z lower-travel inductive probe:** `LJ12A3-4-Z/BX` NPN NO on `J40` (`PROBE`/`PC5`) with `J38 = 12 V` and `J84` installed (`PC5 = 1` clear, `0` triggered) — `XZ_Z_HOME_SPAN_01MM = 1446` (`144.60 mm` travel from top hard stop to lowered probe; earlier probe mount measured `136.24 mm`).
- **Commissioning flags:** Keep `bounds_confirmed=false` and `dry_run=true` until mechanical limits and safe travel are confirmed. Use `-DXZ_BOARD_DEBUG_FREEZE_IWDG=1` and/or `-DXZ_BOARD_REQUIRE_ENCODERS=0` only during bench bring-up; keep both at production defaults (`0` / `1`) for release builds.
- **R-axis neutral recovery:** If an E-Stop/fault interrupts `ROTATE_R` or R unwind, `STATUS` sets `XZ_DIAG_R_NEUTRAL_REQUIRED` (bit 18) and `HOME` is rejected until the operator restores the nozzle to neutral and sends `HOME` with `x_01mm = 0x524E` (`'RN'`) and `y_01mm = 0x4F4B` (`'OK'`).
