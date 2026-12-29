/*
 * xz_firmware_sim — Native C11 Software-in-the-Loop (SIL) virtual UART server.
 *
 * Links the exact production C11 xz_core library (xz_protocol, xz_sequencer,
 * xz_kinematics, xz_safety_io, xz_watchdog, xz_config) against a time-based
 * 3-axis plant, virtual Panasonic FP0H PLC PG11 trigger, and J64 relay monitor, and
 * serves the exact 18-byte 0xAA 0x55 binary UART protocol over TCP
 * (compatible with pyserial `socket://127.0.0.1:<port>`).
 *
 * Usage:
 *   xz_firmware_sim [--port 7777] [--speed-scale 1.0] [--auto-plc-ms 50]
 *                   [--plc-timeout] [--external-plc] [--plc-trigger-timeout-ms 10000]
 *                   [--auto-home] [--inject-r-fault] [--drop-rx-byte N]
 *                   [--dry-run] [--quiet] [--telemetry-ms N]
 *
 * Prints `SIL_READY port=<port>` on stdout once listening.
 */

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
typedef SOCKET sil_sock_t;
#define SIL_INVALID_SOCK INVALID_SOCKET
#define SIL_CLOSE_SOCK(s) closesocket(s)
#else
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
typedef int sil_sock_t;
#define SIL_INVALID_SOCK (-1)
#define SIL_CLOSE_SOCK(s) close(s)
#endif

#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef alloca
#undef alloca
#endif
#include "xz_config.h"
#include "xz_kinematics.h"
#include "xz_protocol.h"
#include "xz_safety_io.h"
#include "xz_sequencer.h"

/* ---- Wall-clock helpers -------------------------------------------------- */

static uint64_t wall_ms_now(void)
{
#ifdef _WIN32
    return (uint64_t)GetTickCount64();
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000ULL + (uint64_t)(ts.tv_nsec / 1000000L);
#endif
}

static void sleep_ms(uint32_t ms)
{
#ifdef _WIN32
    Sleep(ms);
#else
    struct timespec ts;
    ts.tv_sec = (time_t)(ms / 1000U);
    ts.tv_nsec = (long)((ms % 1000U) * 1000000UL);
    nanosleep(&ts, NULL);
#endif
}

/* ---- Simulated 3-axis plant ---------------------------------------------- */

typedef enum {
    SIM_PLANT_IDEAL = 0,
    SIM_PLANT_RTT_20261210 = 1,
} sim_plant_profile_t;

typedef struct {
    int32_t pos_steps;
    int32_t target_steps;
    int32_t steps_per_ms;
    double pos_f;
    double vel_steps_per_ms;
    double max_vel_steps_per_ms;
    double accel_steps_per_ms2;
    int8_t last_dir;
    bool busy;
    bool fault;
    bool homing;
    uint32_t home_done_ms;
} sim_axis_t;

typedef struct {
    sim_axis_t ax[3]; /* 0=X, 1=Z, 2=R */
    sim_plant_profile_t profile;
    double speed_scale;
    uint32_t home_z_ms;
    uint32_t home_x_ms;
    uint32_t rng_state;
    bool vacuum;
    bool plc_ready;
    bool cap_detected;
    bool non_cap_detected;
    bool estop;
    uint32_t overlap_violations;

    /* PLC trigger automation */
    bool plc_level;
    bool plc_auto_enabled;
    bool plc_external;
    uint32_t plc_auto_delay_ms;
    bool plc_armed;
    uint32_t plc_fire_at_ms;
    uint32_t plc_release_at_ms;
    char stdin_buf[128];
    size_t stdin_len;
    bool stdin_discard;

    /* Fault injection */
    bool inject_r_fault;
    bool r_fault_injected;
    uint32_t r_fault_at_ms;
    uint32_t r_fault_clear_at_ms;

    /* Active TCP client socket */
    sil_sock_t client;
    bool quiet;
    uint32_t sim_now_ms;
    uint32_t rx_frames;
    uint32_t tx_frames;
} sim_plant_t;

static double plant_rand_unit(sim_plant_t *p)
{
    /* Deterministic xorshift32 -> approximate zero-mean unit-variance sample */
    uint32_t s = 0U;
    double acc = 0.0;
    for (int k = 0; k < 4; ++k) {
        uint32_t x = p->rng_state;
        if (x == 0U) {
            x = 0x20261210U;
        }
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        p->rng_state = x;
        s = x;
        acc += ((double)(s & 0xFFFFU) / 65535.0) - 0.5;
    }
    return acc * 1.7320508; /* std ~ 1.0 */
}

static void plant_update_axes(sim_plant_t *p, uint32_t now_ms, uint32_t dt_ms)
{
    p->sim_now_ms = now_ms;
    if (p->r_fault_injected && p->ax[XZ_AXIS_R].fault
        && ((int32_t)(now_ms - p->r_fault_clear_at_ms) >= 0)) {
        p->ax[XZ_AXIS_R].fault = false;
    }
    for (uint8_t i = 0U; i < 3U; ++i) {
        sim_axis_t *a = &p->ax[i];
        if (!a->busy) {
            a->vel_steps_per_ms = 0.0;
            continue;
        }
        if (a->homing) {
            if ((int32_t)(now_ms - a->home_done_ms) >= 0) {
                a->pos_steps = 0;
                a->pos_f = 0.0;
                a->target_steps = 0;
                a->vel_steps_per_ms = 0.0;
                a->busy = false;
                a->homing = false;
            }
            continue;
        }
        if ((i == (uint8_t)XZ_AXIS_R) && p->inject_r_fault && !p->r_fault_injected
            && ((int32_t)(now_ms - p->r_fault_at_ms) >= 0)) {
            a->fault = true;
            a->busy = false;
            a->vel_steps_per_ms = 0.0;
            p->r_fault_injected = true;
            p->r_fault_clear_at_ms = now_ms + 50U;
            if (!p->quiet) {
                fprintf(stderr, "[SIL] t=%u INJECTED R-axis fault mid-rotation\n", now_ms);
            }
            continue;
        }
        if (p->profile == SIM_PLANT_RTT_20261210) {
            /* Trapezoidal velocity/acceleration profile calibrated from 20261210 RTT logs */
            const double dt = (double)dt_ms;
            const double rem = (double)a->target_steps - a->pos_f;
            const double dist = fabs(rem);
            if (dist <= 0.5) {
                a->pos_f = (double)a->target_steps;
                a->pos_steps = a->target_steps;
                a->vel_steps_per_ms = 0.0;
                a->busy = false;
                continue;
            }
            const double dir = (rem > 0.0) ? 1.0 : -1.0;
            a->last_dir = (rem > 0.0) ? 1 : -1;
            const double vmax = a->max_vel_steps_per_ms;
            const double acc = a->accel_steps_per_ms2;
            const double v_brake = sqrt(2.0 * acc * dist);
            const double v_des = (v_brake < vmax) ? v_brake : vmax;
            double v_mag = fabs(a->vel_steps_per_ms);
            if (v_mag < v_des) {
                v_mag += acc * dt;
                if (v_mag > v_des) {
                    v_mag = v_des;
                }
            } else {
                v_mag -= acc * dt;
                if (v_mag < v_des) {
                    v_mag = v_des;
                }
            }
            if (v_mag < 0.05) {
                v_mag = 0.05;
            }
            const double step_f = v_mag * dt;
            if (step_f >= dist) {
                a->pos_f = (double)a->target_steps;
                a->pos_steps = a->target_steps;
                a->vel_steps_per_ms = 0.0;
                a->busy = false;
            } else {
                a->pos_f += dir * step_f;
                a->pos_steps = (int32_t)llround(a->pos_f);
                a->vel_steps_per_ms = dir * v_mag;
            }
        } else {
            const int32_t delta = a->target_steps - a->pos_steps;
            const int32_t step = (int32_t)((int64_t)a->steps_per_ms * (int64_t)dt_ms);
            if ((delta == 0) || (step <= 0) || ((delta > 0) ? (delta <= step) : (-delta <= step))) {
                a->pos_steps = a->target_steps;
                a->pos_f = (double)a->target_steps;
                a->vel_steps_per_ms = 0.0;
                a->busy = false;
            } else {
                a->pos_steps += (delta > 0) ? step : -step;
                a->pos_f = (double)a->pos_steps;
                a->vel_steps_per_ms = (delta > 0) ? (double)a->steps_per_ms : -(double)a->steps_per_ms;
                a->last_dir = (delta > 0) ? 1 : -1;
            }
        }
    }
}

/* ---- xz_seq_ops_t callbacks ---------------------------------------------- */

static xz_err_t op_start_home_z(void *ctx)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    p->ax[XZ_AXIS_Z].fault = false;
    p->ax[XZ_AXIS_R].fault = false;
    p->ax[XZ_AXIS_Z].homing = true;
    p->ax[XZ_AXIS_Z].busy = true;
    p->ax[XZ_AXIS_Z].vel_steps_per_ms = 0.0;
    p->ax[XZ_AXIS_Z].home_done_ms = p->sim_now_ms + p->home_z_ms;
    return XZ_OK;
}

static xz_err_t op_start_home_x(void *ctx)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    p->ax[XZ_AXIS_X].fault = false;
    p->ax[XZ_AXIS_X].homing = true;
    p->ax[XZ_AXIS_X].busy = true;
    p->ax[XZ_AXIS_X].vel_steps_per_ms = 0.0;
    p->ax[XZ_AXIS_X].home_done_ms = p->sim_now_ms + p->home_x_ms;
    return XZ_OK;
}

static xz_err_t op_move_x(void *ctx, int32_t target_steps)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    sim_axis_t *a = &p->ax[XZ_AXIS_X];
    a->target_steps = target_steps;
    a->homing = false;
    a->busy = (a->pos_steps != target_steps);
    return XZ_OK;
}

static xz_err_t op_move_z(void *ctx, int32_t target_steps)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    sim_axis_t *a = &p->ax[XZ_AXIS_Z];
    a->target_steps = target_steps;
    a->homing = false;
    a->busy = (a->pos_steps != target_steps);
    return XZ_OK;
}

static xz_err_t op_move_r(void *ctx, int32_t delta_steps)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    sim_axis_t *a = &p->ax[XZ_AXIS_R];
    a->target_steps = a->pos_steps + delta_steps;
    a->homing = false;
    a->busy = (delta_steps != 0);
    if (a->busy && p->inject_r_fault && !p->r_fault_injected) {
        /* Fire on the very next plant tick so fault injection never races with --speed-scale. */
        p->r_fault_at_ms = p->sim_now_ms;
    }
    return XZ_OK;
}

static bool op_axis_busy(void *ctx, xz_axis_t axis)
{
    const sim_plant_t *p = (const sim_plant_t *)ctx;
    return ((uint8_t)axis < 3U) ? p->ax[(uint8_t)axis].busy : false;
}

static bool op_axis_fault(void *ctx, xz_axis_t axis)
{
    const sim_plant_t *p = (const sim_plant_t *)ctx;
    return ((uint8_t)axis < 3U) ? p->ax[(uint8_t)axis].fault : false;
}

static void op_abort_all(void *ctx)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    for (uint8_t i = 0U; i < 3U; ++i) {
        p->ax[i].busy = false;
        p->ax[i].homing = false;
        p->ax[i].vel_steps_per_ms = 0.0;
        p->ax[i].pos_f = (double)p->ax[i].pos_steps;
        p->ax[i].target_steps = p->ax[i].pos_steps;
    }
}

static void op_set_vacuum(void *ctx, bool on)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    p->vacuum = on;
}

static void op_set_plc_ready(void *ctx, bool ready)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    p->plc_ready = ready;
}

static void op_set_cap_detected(void *ctx, bool on)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    p->cap_detected = on;
    if (p->cap_detected && p->non_cap_detected) {
        ++p->overlap_violations;
    }
}

static void op_set_non_cap_detected(void *ctx, bool on)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    p->non_cap_detected = on;
    if (p->cap_detected && p->non_cap_detected) {
        ++p->overlap_violations;
    }
}

static bool op_emit_reply(void *ctx, const uint8_t *frame, size_t len)
{
    sim_plant_t *p = (sim_plant_t *)ctx;
    if ((p->client == SIL_INVALID_SOCK) || (frame == NULL) || (len == 0U)) {
        return false;
    }
    size_t sent_total = 0U;
    while (sent_total < len) {
        const int n = (int)send(p->client, (const char *)(frame + sent_total),
                                (int)(len - sent_total), 0);
        if (n <= 0) {
            return false;
        }
        sent_total += (size_t)n;
    }
    ++p->tx_frames;
    if (!p->quiet) {
        const uint8_t rec_type = (len > 3U) ? frame[3] : 0U;
        fprintf(stderr, "[SIL] t=%u TX type=0x%02X len=%u (total=%u)\n", p->sim_now_ms,
                (unsigned)rec_type, (unsigned)len, p->tx_frames);
    }
    return true;
}

static void op_fill_status_hw(void *ctx, xz_diag_status_t *st)
{
    const sim_plant_t *p = (const sim_plant_t *)ctx;
    st->x_position_steps = p->ax[XZ_AXIS_X].pos_steps;
    st->z_position_steps = p->ax[XZ_AXIS_Z].pos_steps;
    st->x_unwrap_counts = p->ax[XZ_AXIS_X].pos_steps;
    st->z_unwrap_counts = p->ax[XZ_AXIS_Z].pos_steps;
}

/* ---- Non-blocking external PLC stdin parser ------------------------------ */

static void consume_stdin_bytes(sim_plant_t *p, const char *data, size_t n)
{
    for (size_t i = 0U; i < n; ++i) {
        const char ch = data[i];
        if (ch == '\r') {
            continue;
        }
        if (ch == '\n') {
            if (!p->stdin_discard) {
                p->stdin_buf[p->stdin_len] = '\0';
                if (strcmp(p->stdin_buf, "PLC 1") == 0) {
                    p->plc_level = true;
                } else if (strcmp(p->stdin_buf, "PLC 0") == 0) {
                    p->plc_level = false;
                }
            }
            p->stdin_len = 0U;
            p->stdin_discard = false;
        } else if (p->stdin_discard) {
            /* Discard remaining bytes of an invalid or overlong line until '\n'. */
            continue;
        } else if (ch == '\0') {
            /* Reject lines containing embedded NUL bytes through the next '\n'. */
            p->stdin_discard = true;
            p->stdin_len = 0U;
        } else if ((p->stdin_len + 1U) < sizeof(p->stdin_buf)) {
            p->stdin_buf[p->stdin_len++] = ch;
        } else {
            /* Reject overlong lines through the next '\n' instead of parsing tail. */
            p->stdin_discard = true;
            p->stdin_len = 0U;
        }
    }
}

static void poll_external_plc_stdin(sim_plant_t *p)
{
#ifdef _WIN32
    HANDLE h = GetStdHandle(STD_INPUT_HANDLE);
    if ((h != NULL) && (h != INVALID_HANDLE_VALUE)) {
        DWORD avail = 0U;
        if (PeekNamedPipe(h, NULL, 0U, NULL, &avail, NULL) && (avail > 0U)) {
            char tmp[128];
            const DWORD to_read = (avail < (DWORD)sizeof(tmp)) ? avail : (DWORD)sizeof(tmp);
            DWORD got = 0U;
            if (ReadFile(h, tmp, to_read, &got, NULL) && (got > 0U)) {
                consume_stdin_bytes(p, tmp, (size_t)got);
            }
        }
    }
#else
    fd_set rfds;
    FD_ZERO(&rfds);
    FD_SET(STDIN_FILENO, &rfds);
    struct timeval tv;
    tv.tv_sec = 0;
    tv.tv_usec = 0;
    if (select(STDIN_FILENO + 1, &rfds, NULL, NULL, &tv) > 0) {
        char tmp[128];
        const ssize_t got = read(STDIN_FILENO, tmp, sizeof(tmp));
        if (got > 0) {
            consume_stdin_bytes(p, tmp, (size_t)got);
        }
    }
#endif
}

/* ---- Socket helpers ------------------------------------------------------ */

static void set_nonblocking(sil_sock_t s)
{
#ifdef _WIN32
    u_long mode = 1UL;
    (void)ioctlsocket(s, (long)FIONBIO, &mode);
#else
    const int flags = fcntl(s, F_GETFL, 0);
    if (flags >= 0) {
        (void)fcntl(s, F_SETFL, flags | O_NONBLOCK);
    }
#endif
}

/* ---- Main ---------------------------------------------------------------- */

int main(int argc, char **argv)
{
    uint16_t port = 7777U;
    double speed_scale = 1.0;
    uint32_t auto_plc_ms = 50U;
    bool plc_timeout_mode = false;
    bool external_plc = false;
    uint32_t plc_trigger_timeout_ms = XZ_DEFAULT_PLC_TRIGGER_TIMEOUT_MS;
    bool auto_home = false;
    bool inject_r_fault = false;
    uint32_t drop_rx_byte = 0U; /* 1-based byte index to drop, 0 = disabled */
    bool dry_run = false;
    bool quiet = false;
    uint32_t telemetry_ms = 0U;
    sim_plant_profile_t plant_profile = SIM_PLANT_IDEAL;

    for (int i = 1; i < argc; ++i) {
        if ((strcmp(argv[i], "--port") == 0) && ((i + 1) < argc)) {
            port = (uint16_t)strtoul(argv[++i], NULL, 10);
        } else if ((strcmp(argv[i], "--speed-scale") == 0) && ((i + 1) < argc)) {
            speed_scale = strtod(argv[++i], NULL);
            if (speed_scale < 0.1) {
                speed_scale = 0.1;
            }
        } else if ((strcmp(argv[i], "--auto-plc-ms") == 0) && ((i + 1) < argc)) {
            auto_plc_ms = (uint32_t)strtoul(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--plc-timeout") == 0) {
            plc_timeout_mode = true;
        } else if (strcmp(argv[i], "--external-plc") == 0) {
            external_plc = true;
        } else if ((strcmp(argv[i], "--plc-trigger-timeout-ms") == 0) && ((i + 1) < argc)) {
            plc_trigger_timeout_ms = (uint32_t)strtoul(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--auto-home") == 0) {
            auto_home = true;
        } else if (strcmp(argv[i], "--inject-r-fault") == 0) {
            inject_r_fault = true;
        } else if ((strcmp(argv[i], "--drop-rx-byte") == 0) && ((i + 1) < argc)) {
            drop_rx_byte = (uint32_t)strtoul(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--dry-run") == 0) {
            dry_run = true;
        } else if (strcmp(argv[i], "--quiet") == 0) {
            quiet = true;
        } else if ((strcmp(argv[i], "--telemetry-ms") == 0) && ((i + 1) < argc)) {
            telemetry_ms = (uint32_t)strtoul(argv[++i], NULL, 10);
        } else if ((strcmp(argv[i], "--plant-profile") == 0) && ((i + 1) < argc)) {
            const char *prof = argv[++i];
            if (strcmp(prof, "rtt-20261210") == 0) {
                plant_profile = SIM_PLANT_RTT_20261210;
            } else if (strcmp(prof, "ideal") == 0) {
                plant_profile = SIM_PLANT_IDEAL;
            } else {
                fprintf(stderr, "[SIL] Unknown --plant-profile '%s' (expected ideal|rtt-20261210)\n",
                        prof);
                return 2;
            }
        } else if ((strcmp(argv[i], "-h") == 0) || (strcmp(argv[i], "--help") == 0)) {
            printf("Usage: xz_firmware_sim [--port N] [--speed-scale F] [--auto-plc-ms N]\n"
                   "  [--plc-timeout] [--external-plc] [--plc-trigger-timeout-ms N] [--auto-home]\n"
                   "  [--inject-r-fault] [--drop-rx-byte N] [--dry-run] [--quiet]\n"
                   "  [--telemetry-ms N] [--plant-profile ideal|rtt-20261210]\n");
            return 0;
        }
    }

#ifdef _WIN32
    WSADATA wsa;
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
        fprintf(stderr, "[SIL] WSAStartup failed\n");
        return 1;
    }
#endif

    sil_sock_t listen_sock = socket(AF_INET, SOCK_STREAM, 0);
    if (listen_sock == SIL_INVALID_SOCK) {
        fprintf(stderr, "[SIL] socket() failed\n");
        return 1;
    }

    int reuse = 1;
    (void)setsockopt(listen_sock, SOL_SOCKET, SO_REUSEADDR, (const char *)&reuse,
                     (socklen_t)sizeof(reuse));

    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons(port);

    if (bind(listen_sock, (struct sockaddr *)&addr, (socklen_t)sizeof(addr)) != 0) {
        fprintf(stderr, "[SIL] bind(127.0.0.1:%u) failed\n", (unsigned)port);
        SIL_CLOSE_SOCK(listen_sock);
        return 1;
    }

    struct sockaddr_in bound;
    socklen_t bound_len = (socklen_t)sizeof(bound);
    if (getsockname(listen_sock, (struct sockaddr *)&bound, &bound_len) == 0) {
        port = ntohs(bound.sin_port);
    }

    if (listen(listen_sock, 1) != 0) {
        fprintf(stderr, "[SIL] listen() failed\n");
        SIL_CLOSE_SOCK(listen_sock);
        return 1;
    }
    set_nonblocking(listen_sock);

    /* Configure live-calibrated production geometry for SIL */
    xz_config_t cfg;
    (void)xz_config_set_defaults(&cfg);
    cfg.config_id = 2;
    cfg.bounds_confirmed = true;
    cfg.dry_run = dry_run;
    cfg.require_plc_trigger = true;
    cfg.safe_z_01mm = 1046;
    cfg.pick_depth_01mm = 1396;
    cfg.place_z_01mm = 1386;
    cfg.standby_x_01mm = 1100;
    cfg.place_pass_x_01mm = 1800;
    cfg.place_reject_x_01mm = 300;
    cfg.plc_trigger_timeout_ms = plc_trigger_timeout_ms;
    cfg.vacuum_grip_dwell_ms = (speed_scale >= 5.0) ? 20U : 150U;
    cfg.vacuum_release_dwell_ms = (speed_scale >= 5.0) ? 20U : 100U;

    sim_plant_t plant;
    memset(&plant, 0, sizeof(plant));
    plant.client = SIL_INVALID_SOCK;
    plant.quiet = quiet;
    plant.profile = plant_profile;
    plant.speed_scale = speed_scale;
    plant.rng_state = 0x20261210U;
    plant.plc_external = external_plc;
    plant.plc_auto_enabled = (!plc_timeout_mode) && (!external_plc);
    plant.plc_auto_delay_ms = auto_plc_ms;
    plant.inject_r_fault = inject_r_fault;

    if (plant_profile == SIM_PLANT_RTT_20261210) {
        /*
         * Bench-calibrated dynamics from docs/testing/records/rtt_assembled_full_diagnostics_20261210:
         *   X (GT2 20T, 640 ustep/mm):   150 mm/s (96 steps/ms), 1500 mm/s^2 (0.96 steps/ms^2)
         *   Z (T8x8,   3200 ustep/mm):    20 mm/s (64 steps/ms),  240 mm/s^2 (0.768 steps/ms^2)
         *   R (25600/360 = 71.111/deg):  70.3 deg/s (5.0 steps/ms), 735 deg/s^2 (0.0523 steps/ms^2)
         *   Homing (Phase A1): ~11.0 s Z + ~12.0 s X (scaled by 1/speed_scale).
         */
        const double s = speed_scale;
        const double s2 = s * s;
        plant.ax[XZ_AXIS_X].max_vel_steps_per_ms = 96.0 * s;
        plant.ax[XZ_AXIS_X].accel_steps_per_ms2 = 0.96 * s2;
        plant.ax[XZ_AXIS_Z].max_vel_steps_per_ms = 64.0 * s;
        plant.ax[XZ_AXIS_Z].accel_steps_per_ms2 = 0.768 * s2;
        plant.ax[XZ_AXIS_R].max_vel_steps_per_ms = 5.0 * s;
        plant.ax[XZ_AXIS_R].accel_steps_per_ms2 = 0.0523 * s2;
        plant.ax[XZ_AXIS_X].steps_per_ms = (int32_t)(96.0 * s);
        plant.ax[XZ_AXIS_Z].steps_per_ms = (int32_t)(64.0 * s);
        plant.ax[XZ_AXIS_R].steps_per_ms = (int32_t)(5.0 * s);
        uint32_t hz = (uint32_t)(11000.0 / s);
        uint32_t hx = (uint32_t)(12000.0 / s);
        plant.home_z_ms = (hz < 300U) ? 300U : ((hz > 12000U) ? 12000U : hz);
        plant.home_x_ms = (hx < 300U) ? 300U : ((hx > 12000U) ? 12000U : hx);
    } else {
        /* Base velocities: X=100mm/s (64 steps/ms), Z=15mm/s (48 steps/ms), R=360deg/s (26 steps/ms) */
        plant.ax[XZ_AXIS_X].steps_per_ms = (int32_t)(64.0 * speed_scale);
        plant.ax[XZ_AXIS_Z].steps_per_ms = (int32_t)(48.0 * speed_scale);
        plant.ax[XZ_AXIS_R].steps_per_ms = (int32_t)(26.0 * speed_scale);
        plant.home_z_ms = 300U;
        plant.home_x_ms = 300U;
    }
    for (uint8_t i = 0U; i < 3U; ++i) {
        if (plant.ax[i].steps_per_ms < 1) {
            plant.ax[i].steps_per_ms = 1;
        }
    }

    const xz_seq_ops_t ops = {
        .ctx = &plant,
        .start_home_z = op_start_home_z,
        .start_home_x = op_start_home_x,
        .move_x = op_move_x,
        .move_z = op_move_z,
        .move_r = op_move_r,
        .axis_busy = op_axis_busy,
        .axis_fault = op_axis_fault,
        .abort_all_axes = op_abort_all,
        .set_vacuum = op_set_vacuum,
        .set_plc_ready = op_set_plc_ready,
        .set_cap_detected = op_set_cap_detected,
        .set_non_cap_detected = op_set_non_cap_detected,
        .emit_reply = op_emit_reply,
        .fill_status_hw = op_fill_status_hw,
    };

    xz_proto_parser_t parser;
    (void)xz_proto_parser_init(&parser, XZ_DEFAULT_FRAME_TIMEOUT_MS);

    xz_plc_in_t plc;
    (void)xz_plc_in_init(&plc, cfg.plc_debounce_ms, cfg.plc_stuck_high_ms, 0U);

    xz_seq_t seq;
    const uint64_t t0 = wall_ms_now();
    uint32_t last_ms = 0U;
    (void)xz_seq_init(&seq, &cfg, &ops, &plc, &parser, 0U);
    xz_seq_step(&seq, 0U, false); /* BOOT -> UNHOMED */

    if (auto_home) {
        const xz_cmd_t home_cmd = {
            .command_type = XZ_CMD_HOME,
            .obj_id = 1U,
        };
        xz_seq_submit(&seq, &home_cmd, 0U);
        for (uint32_t t = 1U; t <= 10000U && (xz_seq_state(&seq) != XZ_STATE_READY); ++t) {
            plant_update_axes(&plant, t, 1U);
            xz_seq_step(&seq, t, false);
        }
    }

    printf("SIL_READY port=%u\n", (unsigned)port);
    fflush(stdout);

    xz_state_t prev_state = xz_seq_state(&seq);
    uint32_t rx_byte_count = 0U;
    uint32_t last_tel_ms = 0U;

    for (;;) {
        const uint32_t now_ms = (uint32_t)(wall_ms_now() - t0);
        const uint32_t dt_ms = (now_ms >= last_ms) ? (now_ms - last_ms) : 0U;
        last_ms = now_ms;

        /* Accept new client if none connected */
        if (plant.client == SIL_INVALID_SOCK) {
            sil_sock_t c = accept(listen_sock, NULL, NULL);
            if (c != SIL_INVALID_SOCK) {
                set_nonblocking(c);
                plant.client = c;
                if (!quiet) {
                    fprintf(stderr, "[SIL] t=%u client connected\n", now_ms);
                }
            }
        }

        /* Drain TCP RX -> xz_proto_parser -> xz_seq_submit */
        if (plant.client != SIL_INVALID_SOCK) {
            uint8_t rx_buf[256];
            const int n = (int)recv(plant.client, (char *)rx_buf, (int)sizeof(rx_buf), 0);
            if (n > 0) {
                for (int i = 0; i < n; ++i) {
                    ++rx_byte_count;
                    if ((drop_rx_byte != 0U) && (rx_byte_count == drop_rx_byte)) {
                        if (!quiet) {
                            fprintf(stderr, "[SIL] t=%u DROPPED rx byte #%u (0x%02X)\n", now_ms,
                                    rx_byte_count, (unsigned)rx_buf[i]);
                        }
                        continue;
                    }
                    xz_cmd_t cmd;
                    const xz_proto_result_t st =
                        xz_proto_parser_feed(&parser, rx_buf[i], now_ms, &cmd);
                    if (st == XZ_PROTO_FRAME_OK) {
                        ++plant.rx_frames;
                        if (!quiet) {
                            fprintf(stderr,
                                    "[SIL] t=%u RX cmd=%u obj=%u cls=%u x=%d corr=%d\n", now_ms,
                                    (unsigned)cmd.command_type, (unsigned)cmd.obj_id,
                                    (unsigned)cmd.class_id, (int)cmd.x_01mm, (int)cmd.corr_01deg);
                        }
                        xz_seq_submit(&seq, &cmd, now_ms);
                    }
                }
            } else if (n == 0) {
                if (!quiet) {
                    fprintf(stderr, "[SIL] t=%u client disconnected\n", now_ms);
                }
                SIL_CLOSE_SOCK(plant.client);
                plant.client = SIL_INVALID_SOCK;
            }
        }

        xz_proto_parser_tick(&parser, now_ms);

        /* Virtual Panasonic FP0H PLC PG11 edge generator (or external stdin) */
        if (plant.plc_external) {
            poll_external_plc_stdin(&plant);
        } else {
            const xz_state_t st_now = xz_seq_state(&seq);
            if (plant.plc_auto_enabled && (st_now == XZ_STATE_WAIT_PLC) && !plant.plc_armed) {
                plant.plc_armed = true;
                plant.plc_fire_at_ms = now_ms + plant.plc_auto_delay_ms;
                plant.plc_release_at_ms = plant.plc_fire_at_ms + 30U;
            } else if (st_now != XZ_STATE_WAIT_PLC) {
                plant.plc_armed = false;
            }
            if (plant.plc_armed && ((int32_t)(now_ms - plant.plc_fire_at_ms) >= 0)
                && ((int32_t)(now_ms - plant.plc_release_at_ms) < 0)) {
                plant.plc_level = true;
            } else {
                plant.plc_level = false;
            }
        }
        (void)xz_plc_in_sample(&plc, plant.plc_level, now_ms);

        /* Advance simulated axes and firmware sequencer */
        if (dt_ms > 0U) {
            plant_update_axes(&plant, now_ms, dt_ms);
        }
        xz_seq_step(&seq, now_ms, plant.estop);

        const xz_state_t st_after = xz_seq_state(&seq);
        if ((st_after != prev_state) && !quiet) {
            fprintf(stderr, "[SIL] t=%u state %u -> %u (vac=%u cap=%u noncap=%u)\n", now_ms,
                    (unsigned)prev_state, (unsigned)st_after, (unsigned)plant.vacuum,
                    (unsigned)plant.cap_detected, (unsigned)plant.non_cap_detected);
            prev_state = st_after;
        }

        if ((telemetry_ms > 0U) && ((now_ms - last_tel_ms) >= telemetry_ms)) {
            last_tel_ms = now_ms;
            /* Physical (unscaled) velocity in mm/s, plus RTT-20261210 AS5600 tracking err & SG4 */
            const double inv_s = (plant.speed_scale > 0.0) ? (1.0 / plant.speed_scale) : 1.0;
            const double xv_mms = (plant.ax[XZ_AXIS_X].vel_steps_per_ms * inv_s) * (1000.0 / 640.0);
            const double zv_mms = (plant.ax[XZ_AXIS_Z].vel_steps_per_ms * inv_s) * (1000.0 / 3200.0);
            double x_err_um = 0.0;
            double z_err_um = 0.0;
            double x_sg4 = 0.0;
            double z_sg4 = 0.0;
            if (plant.profile == SIM_PLANT_RTT_20261210) {
                const double x_frac = fabs(xv_mms) / 150.0;
                const double z_frac = fabs(zv_mms) / 20.0;
                const double x_dir = (xv_mms >= 0.0) ? 1.0 : -1.0;
                const double z_dir = (zv_mms >= 0.0) ? 1.0 : -1.0;
                /* Phase A2/A3 measured lag, noise std, and bidirectional hysteresis */
                x_err_um = -(xv_mms / 150.0) * 206.3
                           + (plant.ax[XZ_AXIS_X].busy ? (10.56 * plant_rand_unit(&plant)) : 0.0)
                           + ((double)plant.ax[XZ_AXIS_X].last_dir * 4.885);
                z_err_um = -(zv_mms / 20.0) * 37.0
                           + (plant.ax[XZ_AXIS_Z].busy
                                  ? (((z_dir < 0.0) ? 1.86 : 1.37) * plant_rand_unit(&plant))
                                  : 0.0)
                           + ((double)plant.ax[XZ_AXIS_Z].last_dir * 0.975);
                /* Phase A2/A4 measured SG4: X 188 idle -> 405 @ 150 mm/s; Z 244 idle -> 375 UP / 384 DN */
                x_sg4 = 188.0 + (404.8 - 188.0) * ((x_frac > 1.0) ? 1.0 : x_frac)
                        + (plant.ax[XZ_AXIS_X].busy ? (4.0 * plant_rand_unit(&plant)) : 0.0);
                const double z_sg4_run = (z_dir < 0.0) ? 374.7 : 384.0;
                z_sg4 = 244.0 + (z_sg4_run - 244.0) * ((z_frac > 1.0) ? 1.0 : z_frac)
                        + (plant.ax[XZ_AXIS_Z].busy ? (2.5 * plant_rand_unit(&plant)) : 0.0);
                (void)x_dir;
            }
            fprintf(stderr,
                    "SIL_TEL,%u,%u,%d,%d,%d,%u,%u,%u,%u,%u,%u,%u,%.2f,%.2f,%.2f,%.2f,%.1f,%.1f\n",
                    now_ms, (unsigned)st_after, plant.ax[XZ_AXIS_X].pos_steps,
                    plant.ax[XZ_AXIS_Z].pos_steps, plant.ax[XZ_AXIS_R].pos_steps,
                    (unsigned)plant.vacuum, (unsigned)plant.plc_ready,
                    (unsigned)plant.cap_detected, (unsigned)plant.non_cap_detected,
                    (unsigned)plant.plc_level, plant.rx_frames, plant.tx_frames, xv_mms, zv_mms,
                    x_err_um, z_err_um, x_sg4, z_sg4);
            fflush(stderr);
        }

        sleep_ms(1U);
    }
}
