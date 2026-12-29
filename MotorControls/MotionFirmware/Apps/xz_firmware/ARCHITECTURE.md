# `XZ-Firmware` Stage 4 Architecture Specification

**Target:** STM32H723ZET6 (ARM Cortex-M7, BTT SKR Octopus Pro V1.1)  
**Artifact:** `XZ-Firmware.elf` / `.hex` / `.bin` (`FIRMWARE_APP=xz_firmware`)  
**Standard:** `CODING_STANDARD.md` (strict C11, zero heap, bounded loops, exhaustive FSMs, host-testable pure core)

---

## 1. Module Architecture (Pure Core vs. STM32H723 BSP)

Pure core modules (`Inc/xz_*.h`, `Src/xz_*.c`) MUST NOT include `stm32h7xx_hal.h` or CMSIS headers; they compile identically on x86_64 host CTest and ARM Cortex-M7.

| Layer | Module | Responsibility |
| :--- | :--- | :--- |
| **Pure Core** | `xz_types.h`, `xz_config.h` | Fixed-width types, `xz_err_t` (`XZ_NODISCARD`), heap poisoning, physical constants, per-size pick depth buckets (`pick_depth_by_size_01mm[4]`), and default safe config (`bounds_confirmed = false`, `dry_run = true`). |
| **Pure Core** | `xz_safety_io.h/.c` | Debounced PLC trigger input (`PG11` active-LOW, default `8 ms`, fresh-edge latching via `xz_plc_in_consume_fresh_edge`), mutually-exclusive 1 s classification pulse timer (`HE0-`/`PA0` cap, `HE2-`/`PB0` non-cap), optional PLC Ready predicate, vacuum solenoid controller (`HE1-`/`PA3`, `max_on_ms = 15000`, immediate `force_off`). |
| **Pure Core** | `xz_kinematics.h/.c` | Integer-safe X (`64 usteps/0.1 mm`), Z (`320 usteps/0.1 mm`), R (`round(corr_01deg * 64 / 9)` folded to `[-1800, 1800]`), soft-limit bounds, `class_id` bin selection (`bits 0..3`: `0`=non-elco→HE2 pulse-only pass-through in sequencer, `1`=Elco Benar→pass bin, `2`=Elco Terbalik→rotate+pass bin), and size-bucket pick depth selection (`bits 4..5`: `0`=default, `1`=small, `2`=medium, `3`=large). |
| **Pure Core** | `xz_protocol.h/.c` | 18-byte `VisionSystem` Host→STM32 parser (`AA 55 ... CRC16-CCITT ... 0D 0A`) with `class_id` bitfield validation (`bits 6..7 == 0`), `corr_01deg ∈ [-1800, 1800]`, inter-byte timeout resync, duplicate `obj_id` suppression window, `XZ_DIAG_R_NEUTRAL_REQUIRED` (bit 18) + `RN`/`OK` HOME ack constants, and `D3 7E` binary reply encoder (`STATUS` 116 B, `HOME_RESULT` 124 B, `COMMAND_RESULT` 356 B). |
| **Pure Core** | `xz_watchdog.h/.c` | 4-bit liveness supervisor (`SEQ | ENCODER | PLC | COMMS`); authorizes `IWDG1` kick only when all subsystems report within deadline. |
| **Pure Core** | `xz_sequencer.h/.c` | Exhaustive 18-state pick-and-place FSM driven via `xz_seq_ops_t` vtable. `STATUS.state` is emitted in the wire encoding of `motion_diagnostics_design.md` (`0`=boot/unhomed, `1`=homing, `2`=ready, `3`=moving incl. `WAIT_PLC`, `4`=aborted/`ESTOP`, `5`=fault), not the internal enum value. |
| **STM32 BSP** | `xz_board.h`, `xz_board.c` | Implements `fw_app_init()`, `fw_app_poll()`, `fw_app_tim_irq(axis)`, `fw_app_error_handler()`. Binds `TIM2`/`TIM5`/`TIM23` (`stepgen.c` + `motion_profile.c`), `SPI1` (`tmc_axis.c` + `stall_detect.c`), `I2C1`/`I2C4` (`as5600` + Sector 3 `CAL_FLASH` LUTs), `PG11`/`PC5`/`PA0`/`PA3`/`PB0`/`PB11` GPIOs, `USART2` + `USB-C CDC` (`Apps/usb_cdc/`), and `IWDG1` (~1 s timeout). `PG15` (`B1`/`STOP7`) EXTI is disabled; conveyor panel uses physical mains shutoff. |

---

## 2. System FSM & Transitions

```text
BOOT -> UNHOMED -> HOMING_Z -> HOMING_X -> RETURN_STANDBY -> READY
                                             │ (valid PICK accepted)
                    ┌────────────────────────┘
                    ▼
          MOVE_X_PICK (pre-position at safe_z) -> [WAIT_PLC (if enabled)] -> MOVE_Z_PICK_DOWN
                                                                                   │
                    ┌──────────────────────────────────────────────────────────────┘
                    ▼
           VACUUM_GRIP -> MOVE_Z_PICK_UP -> [ROTATE_R (if class 2 & |corr|>0)]
                                                        │
                    ┌───────────────────────────────────┘
                    ▼
        MOVE_X_PLACE -> MOVE_Z_PLACE_DOWN -> VACUUM_RELEASE -> MOVE_Z_PLACE_UP -> RETURN_STANDBY -> READY

Any state ──(software CMD_ABORT / ESTOP)─► ESTOP (latched)
Any state ──(axis/vac/timeout fault)─────► FAULT (latched)
ESTOP ──(release / clear)────────────────► FAULT
FAULT ──(recovery HOME + healthy)────────► HOMING_Z
```

---

## 3. Testable Fail-Safe Invariants

1. **Boot & Fault Safe Outputs:** On boot, reset, `FAULT`, `ESTOP`, or `fw_app_error_handler()`, hardware outputs are immediately forced via atomic `BSRR`:
   - `TMC_ENN0/1/2` = **HIGH** (motors disabled), `TMC_STEP0/1/2` = **LOW**.
   - `XZ_CAP_DETECTED` (`PA0` / `J64` `HE0-`), `XZ_VACUUM` (`PA3` / `J64` `HE1-`), `XZ_NON_CAP_DETECTED` (`PB0` / `J64` `HE2-`), and `XZ_HE3` (`PB11` / `J64` `HE3-`) = **LOW** (de-energized).
2. **Classification Pulses & PLC Ready Output:** On accepted `PICK`, `XZ_CAP_DETECTED` (`PA0`/`HE0-`, classes `1`/`2`) or `XZ_NON_CAP_DETECTED` (`PB0`/`HE2-`, class `0`) pulses **HIGH** for `detect_pulse_ms` (`1000 ms` default, mutually exclusive) to trigger the PLC's classification latches; any fault or `CMD_ABORT` immediately clears both. `HE3` (`PB11`) drives PLC Ready (`XZ_BOARD_PLC_READY_ON_HE3=1` default) to FP0H `X3` (`I_MCU_Rdy`): `HIGH` only when homed, unfaulted, and at `safe_z` (`READY`, `MOVE_X_PICK`, `WAIT_PLC`); `LOW` on boot, fault, homing, or Z descent.
3. **Motion Gating:** `PICK` commands are rejected (`DIAG_NOT_HOMED` / `DIAG_CONFIG_INVALID` / `DIAG_REJECTED`) until both Z and X are homed, `bounds_confirmed == true`, coordinates are inside soft limits, and the sequencer is `READY`.
4. **Dry-Run Protection:** When `dry_run == true` (default at boot until explicitly armed), `VACUUM_GRIP` never energizes the vacuum output and Z stays at `safe_z_01mm`.
5. **Vacuum Hard Timeout:** Vacuum cannot remain energized longer than `max_on_ms` (default `15000 ms`); expiry forces vacuum OFF and latches `FAULT`.
6. **Watchdog Liveness:** `IWDG1` (~1 s) is kicked exclusively in the main superloop after all 4 subsystem liveness bits are set; never in an ISR.

7. **R-Axis Neutral Recovery:** If an abort/E-Stop/fault interrupts `ROTATE_R` or R unwind in `RETURN_STANDBY`, `r_uncertain` latches `XZ_DIAG_R_NEUTRAL_REQUIRED` (bit 18). Subsequent `HOME` commands are rejected until the operator restores the open-loop nozzle to neutral and sends `HOME` with `(x_01mm, y_01mm) = (0x524E, 0x4F4B)` (`'RN'`, `'OK'`).

---

## 4. Hardware Resource & Pin Ownership (Octopus Pro V1.1)

| Resource | Assignment | Notes |
| :--- | :--- | :--- |
| `PG15` (`B1` / `STOP7`) | *(Unused — EXTI disabled)* | MCU E-Stop pin is not wired; physical mains shutoff on conveyor panel (software `CMD_ABORT` and fault latches remain active) |
| `TIM23` / `TIM5` / `TIM2` | R / X / Z step timers (`fw_app_tim_irq(2/1/0)`) | **NVIC prio `1` / `2` / `3`** (`xz_board.h`; above comms prio `5`) |
| `SPI1` (`PA5`/`PA6`/`PA7`) | Shared TMC2240 bus (`CS0` `PD11`, `CS1` `PC4`, `CS2` `PC6`) | Mode 3, 3.125 MHz |
| `I2C1` (`PB8`/`PB9`), `I2C4` (`PB6`/`PB7`) | X and Z AS5600 encoders + Sector 3 `CAL_FLASH` LUTs (`0x08060000`) | 64-bit unwrap reads guarded by PRIMASK save/restore; `XZ_BOARD_REQUIRE_ENCODERS=1` production default |
| `USB1_OTG_HS` (`PA11`/`PA12`) + `USART2` (`PD5`/`PD6`) | Binary 18-byte `VisionSystem` host link (`D3 7E` replies) | USB-CDC uses DWC2 FIFO mode (no DMA cache hazard) |
| `PG11` (`J33` `STOP3`) | PLC "Part Ready" dry-contact input (`GPIO_PULLUP`, on-board `R27` 10 kΩ pull-up + `R31`/`C15` RC filter, active-LOW) | Debounced `8 ms` default; frees `J40` (`PC5`) for NPN inductive Z probe |
| `PC5` (`J40` `PROBE`) | Z lower-travel inductive probe (`LJ12A3-4-Z/BX` NPN NO, `J38=12V`, `J84` installed, active-LOW) | `2 ms` debounced; immediately halts downward Z motion (`axis_stop_unsafe`) |
| `PA0` (`J64` `HE0-`) | Capacitor-detected PLC pulse (`HY1904C` low-side MOSFET via `CD4504B`, `10 kΩ` pull-down, `V_FUSED` 24 V) | `1000 ms` pulse on accepted capacitor `PICK` (`class 1`/`2`) |
| `PA3` (`J64` `HE1-`, macro-overridable) | Vacuum solenoid output (`HY1904C` + `SS54` flyback diode, `V_FUSED` 24 V) | `15 s` hard cutoff; `__HAL_RCC_GPIOA_CLK_ENABLE()` in `force_safe_outputs()` |
| `PB0` (`J64` `HE2-`) | Non-capacitor-detected PLC pulse (`HY1904C` + `CD4504B`, `V_FUSED` 24 V) | `1000 ms` pulse on accepted non-capacitor `PICK` (`class 0`) |
| `PB11` (`J64` `HE3-`) | PLC Ready / Safe-Z output (`XZ_BOARD_PLC_READY_ON_HE3=1`) | Wired to FP0H `X3` (`I_MCU_Rdy`); forced `LOW` at boot/fault, `LOW` during pick/home |
| `PD15` (`LD2` / `FAN5`) | Heartbeat / fault status LED | `1 Hz` Ready, `4 Hz` Active, fast blink Fault |
| `IWDG1` | Hardware Independent Watchdog (~1 s LSI timeout) | Kicked only via `xz_watchdog` in superloop (`XZ_BOARD_DEBUG_FREEZE_IWDG=0` production default) |
