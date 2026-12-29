#ifndef XZ_BOARD_H
#define XZ_BOARD_H

/*
 * STM32H723ZET6 (BTT SKR Octopus Pro V1.1) board port of XZ-Firmware.
 *
 * Implements the shared Core/ entry points declared in fw_app.h
 * (fw_app_init/poll/tim_irq/usart2_irq/error_handler), and binds the pure
 * C11 core (xz_sequencer, xz_protocol, xz_safety_io, xz_watchdog) to the
 * hardware.
 *
 * Vendor headers are included here, BEFORE any xz_*.h: xz_types.h poisons
 * heap identifiers that the HAL/CMSIS/newlib headers still declare.
 * Every macro below may be overridden on the compiler command line.
 */

#if defined(__GNUC__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wpedantic"
#pragma GCC diagnostic ignored "-Wundef"
#pragma GCC diagnostic ignored "-Wconversion"
#pragma GCC diagnostic ignored "-Wsign-conversion"
#pragma GCC diagnostic ignored "-Wcast-qual"
#pragma GCC diagnostic ignored "-Wshadow"
#pragma GCC diagnostic ignored "-Wstrict-prototypes"
#pragma GCC diagnostic ignored "-Wswitch-default"
#pragma GCC diagnostic ignored "-Wswitch-enum"
#endif
#include "main.h" /* IWYU pragma: export */
#include "fw_app.h" /* IWYU pragma: export */
#if defined(__GNUC__)
#pragma GCC diagnostic pop
#endif

/* ---- Discrete safety I/O (Octopus Pro V1.1 wiring) ------------------------ */

/** Panasonic FP0H-C32T PLC "part ready" input (Y004 via panel relay): J33 STOP3 (PG11),
 *  on-board 10 kΩ pull-up (R27) + RC filter (R31/C15), active-LOW (closed to GND = ready). */
#ifndef XZ_PLC_IN_GPIO_Port
#define XZ_PLC_IN_GPIO_Port         GPIOG
#endif
#ifndef XZ_PLC_IN_Pin
#define XZ_PLC_IN_Pin               GPIO_PIN_11
#endif
#ifndef XZ_PLC_IN_GPIO_CLK_ENABLE
#define XZ_PLC_IN_GPIO_CLK_ENABLE() __HAL_RCC_GPIOG_CLK_ENABLE()
#endif
/** 0: input LOW means "part ready" (relay dry contact shorts PG11 to GND). */
#ifndef XZ_PLC_IN_ACTIVE_HIGH
#define XZ_PLC_IN_ACTIVE_HIGH       0
#endif

/** Capacitor-detected PLC pulse output: J64 HE0- (PA0), HY1904C low-side MOSFET
 *  via CD4504B (V_FUSED). Pulsed HIGH (1 s default) to trigger PLC self-lock. */
#ifndef XZ_CAP_DETECTED_GPIO_Port
#define XZ_CAP_DETECTED_GPIO_Port      GPIOA
#endif
#ifndef XZ_CAP_DETECTED_Pin
#define XZ_CAP_DETECTED_Pin            GPIO_PIN_0
#endif
#ifndef XZ_CAP_DETECTED_GPIO_CLK_ENABLE
#define XZ_CAP_DETECTED_GPIO_CLK_ENABLE() __HAL_RCC_GPIOA_CLK_ENABLE()
#endif

/** Vacuum solenoid output: J64 HE1- (PA3), HY1904C + SS54 flyback (V_FUSED). HIGH = ON. */
#ifndef XZ_VACUUM_GPIO_Port
#define XZ_VACUUM_GPIO_Port         GPIOA
#endif
#ifndef XZ_VACUUM_Pin
#define XZ_VACUUM_Pin               GPIO_PIN_3
#endif
#ifndef XZ_VACUUM_GPIO_CLK_ENABLE
#define XZ_VACUUM_GPIO_CLK_ENABLE() __HAL_RCC_GPIOA_CLK_ENABLE()
#endif

/** Non-capacitor-detected PLC pulse output: J64 HE2- (PB0), HY1904C low-side MOSFET
 *  via CD4504B (V_FUSED). Pulsed HIGH (1 s default) to trigger PLC self-lock. */
#ifndef XZ_NON_CAP_DETECTED_GPIO_Port
#define XZ_NON_CAP_DETECTED_GPIO_Port  GPIOB
#endif
#ifndef XZ_NON_CAP_DETECTED_Pin
#define XZ_NON_CAP_DETECTED_Pin        GPIO_PIN_0
#endif
#ifndef XZ_NON_CAP_DETECTED_GPIO_CLK_ENABLE
#define XZ_NON_CAP_DETECTED_GPIO_CLK_ENABLE() __HAL_RCC_GPIOB_CLK_ENABLE()
#endif

/** PLC Ready / Safe-Z output: J64 HE3- (PB11) -> Panasonic FP0H X3 (I_MCU_Rdy),
 *  forced LOW at boot/fault; HIGH only when homed, unfaulted, and at safe_z.
 *  Override with -DXZ_BOARD_PLC_READY_ON_HE3=0 if HE3 is unwired. */
#ifndef XZ_HE3_GPIO_Port
#define XZ_HE3_GPIO_Port            GPIOB
#endif
#ifndef XZ_HE3_Pin
#define XZ_HE3_Pin                  GPIO_PIN_11
#endif
#ifndef XZ_HE3_GPIO_CLK_ENABLE
#define XZ_HE3_GPIO_CLK_ENABLE()    __HAL_RCC_GPIOB_CLK_ENABLE()
#endif
#ifndef XZ_BOARD_PLC_READY_ON_HE3
#define XZ_BOARD_PLC_READY_ON_HE3   1
#endif

/** Z lower-travel inductive safety probe: J40 PROBE (PC5), LJ12A3-4-Z/BX (NPN NO)
 *  with J38=12 V and J84 (PULL UP) installed -> EL357C U16 drives PC5 HIGH when
 *  clear and LOW when metal is detected (or on 12 V loss). */
#ifndef XZ_Z_MIN_PROBE_GPIO_Port
#define XZ_Z_MIN_PROBE_GPIO_Port    GPIOC
#endif
#ifndef XZ_Z_MIN_PROBE_Pin
#define XZ_Z_MIN_PROBE_Pin          GPIO_PIN_5
#endif
#ifndef XZ_Z_MIN_PROBE_GPIO_CLK_ENABLE
#define XZ_Z_MIN_PROBE_GPIO_CLK_ENABLE() __HAL_RCC_GPIOC_CLK_ENABLE()
#endif
#ifndef XZ_Z_MIN_PROBE_ACTIVE_HIGH
#define XZ_Z_MIN_PROBE_ACTIVE_HIGH  0
#endif

/* ---- Drive train ------------------------------------------------------------ */

/** Full steps per motor revolution (1.8 deg NEMA17). Microsteps per full step
 *  are derived as XZ_USTEPS_PER_REV / this value (25600 / 200 = 128). */
#ifndef XZ_BOARD_MOTOR_FULLSTEPS
#define XZ_BOARD_MOTOR_FULLSTEPS    200U
#endif

/** TMC2240 GCONF.shaft per axis; chosen so +steps = machine +direction
 *  (X away from the post, Z DOWN, R = positive corr_01deg). */
#ifndef XZ_BOARD_X_INVERT_DIR
#define XZ_BOARD_X_INVERT_DIR       1
#endif
#ifndef XZ_BOARD_Z_INVERT_DIR
#define XZ_BOARD_Z_INVERT_DIR       0
#endif
#ifndef XZ_BOARD_R_INVERT_DIR
#define XZ_BOARD_R_INVERT_DIR       1
#endif

/** Positioning speeds/accelerations (mm/s, mm/s^2; R in deg/s, deg/s^2). */
#ifndef XZ_BOARD_X_SPEED_MM_S
#define XZ_BOARD_X_SPEED_MM_S       100
#endif
#ifndef XZ_BOARD_X_ACCEL_MM_S2
#define XZ_BOARD_X_ACCEL_MM_S2      1000
#endif
#ifndef XZ_BOARD_Z_SPEED_MM_S
#define XZ_BOARD_Z_SPEED_MM_S       15
#endif
#ifndef XZ_BOARD_Z_ACCEL_MM_S2
#define XZ_BOARD_Z_ACCEL_MM_S2      150
#endif
#ifndef XZ_BOARD_R_SPEED_DEG_S
#define XZ_BOARD_R_SPEED_DEG_S      360
#endif
#ifndef XZ_BOARD_R_ACCEL_DEG_S2
#define XZ_BOARD_R_ACCEL_DEG_S2     1200
#endif
#ifndef XZ_BOARD_R_VMIN_DEG_S
#define XZ_BOARD_R_VMIN_DEG_S       15
#endif
#ifndef XZ_BOARD_R_RUN_CURRENT_MA
#define XZ_BOARD_R_RUN_CURRENT_MA   1000U
#endif

/* ---- StallGuard4 homing ----------------------------------------------------- */

/** 1: seek MIN then MAX and calibrate the travel against the measured span;
 *  0: seek the MIN (home) end only and use the nominal span. Z defaults to
 *  single-end so the nozzle is never driven into the conveyor. */
#ifndef XZ_BOARD_X_HOME_TWO_END
#define XZ_BOARD_X_HOME_TWO_END     1
#endif
#ifndef XZ_BOARD_Z_HOME_TWO_END
#define XZ_BOARD_Z_HOME_TWO_END     0
#endif
/** Two-end homing: |measured - nominal span| above this fails homing (0.1 mm). */
#ifndef XZ_BOARD_HOME_SPAN_TOL_01MM
#define XZ_BOARD_HOME_SPAN_TOL_01MM 50
#endif
/** Seek travel allowance beyond the nominal span before declaring no stall (mm). */
#ifndef XZ_BOARD_SEEK_EXTRA_MM
#define XZ_BOARD_SEEK_EXTRA_MM      20
#endif
/** Standstill after the final retract before the encoder reference is taken. */
#ifndef XZ_BOARD_REF_SETTLE_MS
#define XZ_BOARD_REF_SETTLE_MS      50U
#endif

/* ---- Service periods ---------------------------------------------------------- */

#ifndef XZ_BOARD_ENC_PERIOD_MS
#define XZ_BOARD_ENC_PERIOD_MS      2U
#endif
#ifndef XZ_BOARD_ENC_HEALTH_MS
#define XZ_BOARD_ENC_HEALTH_MS      100U
#endif
/** No fresh AS5600 sample for this long: continuity lost, watchdog disarmed. */
#ifndef XZ_BOARD_ENC_STALE_MS
#define XZ_BOARD_ENC_STALE_MS       50U
#endif
#ifndef XZ_BOARD_TMC_HEALTH_MS
#define XZ_BOARD_TMC_HEALTH_MS      20U
#endif
#ifndef XZ_BOARD_TMC_PROBE_MS
#define XZ_BOARD_TMC_PROBE_MS       500U
#endif
/** Liveness supervisor cycle deadline (must stay well below the ~1 s IWDG1). */
#ifndef XZ_BOARD_WDG_DEADLINE_MS
#define XZ_BOARD_WDG_DEADLINE_MS    250U
#endif
/** 1: require calibrated, continuous AS5600 encoder feedback on X/Z (fail-safe
 *  production default); 0: permit open-loop bench commissioning without encoders. */
#ifndef XZ_BOARD_REQUIRE_ENCODERS
#define XZ_BOARD_REQUIRE_ENCODERS   1
#endif

/** 0: production default (IWDG1 keeps running on debugger halt);
 *  1: commissioning-only freeze of IWDG1 when halted by SWD debugger. */
#ifndef XZ_BOARD_DEBUG_FREEZE_IWDG
#define XZ_BOARD_DEBUG_FREEZE_IWDG  0
#endif

/** Non-blocking CDC TX FIFO wait (0 ms prevents host backpressure delaying safety). */
#ifndef XZ_BOARD_USB_TX_TIMEOUT_MS
#define XZ_BOARD_USB_TX_TIMEOUT_MS  0U
#endif
/** Periodic RTT Ch 0 NDJSON status line period (ms; 0 disables periodic stat). */
#ifndef XZ_BOARD_RTT_STAT_MS
#define XZ_BOARD_RTT_STAT_MS        1000U
#endif

/* ---- NVIC priorities (lower = more urgent) ------------------------------------ */

#define XZ_BOARD_IRQ_PRIO_TIM23     1U  /* R step timer */
#define XZ_BOARD_IRQ_PRIO_TIM5      2U  /* X step timer */
#define XZ_BOARD_IRQ_PRIO_TIM2      3U  /* Z step timer */

#endif /* XZ_BOARD_H */
