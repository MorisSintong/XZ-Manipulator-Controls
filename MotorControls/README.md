# MotorControls Subsystem

The **MotorControls** subsystem contains all embedded STM32H723 (`BIGTREETECH SKR Octopus Pro V1.1`) firmware, modular C drivers, host/UART emulation, and embedded verification suites for the 2-Axis (XZ) Cartesian Manipulator.

---

## 1. Directory Structure

```text
MotorControls/
├── Drivers/
│   ├── AS5600/                      # MISRA C-oriented 12-bit magnetic rotary encoder driver
│   ├── SEGGER_RTT/                  # SEGGER Real-Time Transfer telemetry library
│   ├── TMC2240-Driver/              # Trinamic TMC2240 SPI stepper driver package
│   └── tinyusb/                     # Portable TinyUSB stack for STM32H7 USB1_OTG_HS CDC
├── Emulation/                       # In-process Python MockFirmwareServer for offline UART protocol checks
├── MotionFirmware/                  # STM32CubeMX + CMake multi-profile H723 firmware suite
│   ├── Apps/                        # xz_firmware, motion_diagnostics, stallguard_cli, z_bounce_emulation, usb_cdc, motion_characterization, as5600_tuner
│   └── tools/                       # Host Python bench CLI (diag/) & BTT bootloader DFU guide PDF (btt_bootloader/)
├── matlab/                          # MATLAB/Simulink plant models, analysis scripts & thesis figures
└── tests/
    └── emulation/                   # Automated STM32 UART protocol verification test suite
```

---

## 2. Key Components

### A. Modular Drivers (`Drivers/`)
- **[`AS5600/`](Drivers/AS5600/README.md):**
  - High-precision 12-bit contactless magnetic rotary angle measurement over I2C (`I2C1` & `I2C4` on H723).
  - Used for closed-loop gantry shaft feedback and step-tracking verification.
  - Features MISRA C:2012-oriented coding, optional CMSIS-RTOS2 mutex port, and host CTest suites.
- **[`TMC2240-Driver/`](Drivers/TMC2240-Driver/README.md):**
  - Smart stepper driver operating over high-speed SPI (`SPI1` Mode 3 at 3.125 MHz on SKR Octopus Pro V1.1).
  - Features StealthChop2, SpreadCycle, and StallGuard4 (sensorless mechanical homing and stall detection).
  - Shared `tmc2240_hal.h` supports both `stm32h7xx_hal.h` and `stm32f4xx_hal.h` (legacy NUCLEO-F446RE examples archived under `legacy/TMC2240-Driver/`).
- **[`SEGGER_RTT/`](Drivers/SEGGER_RTT/README.md):** Minimal RTT debug channel with fixed up/down buffers for J-Link host logs and optional polled input.

### B. Motion Firmware & Host Diagnostics (`MotionFirmware/`)
- Built for the **STM32H723ZET6 (BIGTREETECH SKR Octopus Pro V1.1)** from a shared CubeMX STM32H7 HAL base (`MotionFirmware.ioc`) with **7 selectable application profiles** under [`MotionFirmware/Apps/`](MotionFirmware/Apps/):
  1. **[`xz_firmware/`](MotionFirmware/Apps/xz_firmware/README.md) *(Stage 4 production release — `XZ-Firmware.*`):*** 18-state X/Z/R pick-rotate-place sequencer with camera-guided X pre-positioning, PLC trigger (`PG11`) & 1 s classification pulses (`PA0` cap / `PB0` non-cap; `PB11` spare), vacuum control (`PA3`, 15 s cutoff), external PLC/contactor E-Stop + software `CMD_ABORT` (`PG15` EXTI disabled), R-neutral recovery, native USB-C CDC + `USART2`, RTT Ch 0 NDJSON, and `IWDG1` supervision (`6/6` host CTest via `just test-host-xz`).
  2. **[`motion_diagnostics/`](MotionFirmware/Apps/motion_diagnostics/README.md) *(default `Debug`/`Release`):*** Cooperative foreground state machine with circular `USART2` (`PD5`/`PD6`) RX DMA, 1 MHz timer-compare stepping (`TIM2`/`TIM5`), Z-then-X StallGuard4 homing, binary-only `USART2` metrology records (`356/124/116` bytes), and RTT-only human logs.
  3. **[`stallguard_cli/`](MotionFirmware/Apps/stallguard_cli/README.md):** Interactive ASCII console (`USB-CDC` / `USART2` + RTT Ch 0) with two-end StallGuard4 homing, Flash Sector 3 AS5600 LUT calibration (`cal_lut`), `soft`/`bounce` cycling, and 500–992 Hz binary RTT Ch 1 telemetry (`rtt 1 [hz]`).
  4. **[`motion_characterization/`](MotionFirmware/Apps/motion_characterization/README.md):** Passive-by-default metrology firmware over USB-C CDC for encoder, SPI, and step/axis characterization (`motion-characterize` CLI).
  5. **[`as5600_tuner/`](MotionFirmware/Apps/as5600_tuner/README.md):** Passive AS5600 magnet alignment, volatile `CONF` sweep, NDJSON capture, and Scrutiny RTT debugger instrumentation.
  6. **[`usb_cdc/`](MotionFirmware/Apps/usb_cdc/README.md):** Portable TinyUSB `USB1_OTG_HS` CDC transport module (`PA11`/`PA12`, `HSI48+CRS`, VBUS bypass) + standalone verification app.
  7. **[`z_bounce_emulation/`](MotionFirmware/Apps/z_bounce_emulation/README.md):** Single-axis Z StallGuard4 bounce demo and hybrid binary/ASCII `VisionUart` protocol responder (`MotionFirmware_ZBounceEmulation.*`).
- **[`MotionFirmware/tools/diag/`](MotionFirmware/tools/diag/README.md):** Host Python `motion-diag` and `motion-characterize` CLIs (built on shared [`packages/motion_diagnostics/`](../packages/motion_diagnostics/)) for capturing binary records, running scored positioning sequences, and generating metrology reports.

### C. Emulation & Verification (`Emulation/` & `tests/emulation/`)
- **[`Emulation/`](Emulation/README.md):** In-process `MockFirmwareServer` (`mock_firmware_server.py`) for headless STM32H723 `VisionUart` TCP protocol testing.
- **[`tests/emulation/`](tests/emulation/run_tests.py):** 11-test automated verification suite covering binary CRC16 framing, fault injection, burst stress testing, legacy ASCII compatibility, and Vision System protocol symmetry.

---

## 3. Hardware Interconnect & Pinouts

Refer to the complete master wiring specification:  
👉 **[`docs/hardware/wiring.md`](../docs/hardware/wiring.md)**

---

## 4. Getting Started & Building Firmware

Follow the setup and flashing guide in:  
👉 **[`MotionFirmware/README.md`](MotionFirmware/README.md)**
