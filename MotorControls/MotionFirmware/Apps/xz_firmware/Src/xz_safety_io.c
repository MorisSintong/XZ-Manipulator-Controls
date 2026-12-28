#include "xz_safety_io.h"

#include "xz_config.h"

/* ---- PLC input ------------------------------------------------------------ */

xz_err_t xz_plc_in_init(xz_plc_in_t *plc, uint32_t debounce_ms,
                        uint32_t stuck_high_ms, uint32_t now_ms)
{
    if (plc == NULL) {
        return XZ_ERR_NULL;
    }
    if ((debounce_ms < XZ_PLC_DEBOUNCE_MIN_MS) || (debounce_ms > XZ_PLC_DEBOUNCE_MAX_MS)
        || (stuck_high_ms <= debounce_ms) || (stuck_high_ms > XZ_TIMEOUT_MAX_MS)) {
        return XZ_ERR_RANGE;
    }
    /* The level is unknown until debounced: start a pending measurement of
     * the (assumed inactive) line so a quiet input arms after debounce_ms. */
    *plc = (xz_plc_in_t){
        .debounce_ms = debounce_ms,
        .stuck_high_ms = stuck_high_ms,
        .raw_change_ms = now_ms,
        .raw_pending = true,
    };
    return XZ_OK;
}

void xz_plc_in_sample(xz_plc_in_t *plc, bool raw_active, uint32_t now_ms)
{
    if (plc == NULL) {
        return;
    }
    if (raw_active != plc->raw) {
        plc->raw = raw_active;
        plc->raw_change_ms = now_ms;
        if (plc->stable_known && (raw_active == plc->stable)) {
            if (plc->raw_pending) {
                ++plc->glitch_count; /* returned before qualifying */
            }
            plc->raw_pending = false;
            if (!plc->stable) {
                /* Returned to stable-inactive after a sub-debounce glitch:
                 * restore arming if a gated window (e.g. HE2) disarmed it. */
                plc->armed = true;
            }
        } else {
            plc->raw_pending = true;
        }
    }
    if (plc->raw_pending && ((uint32_t)(now_ms - plc->raw_change_ms) >= plc->debounce_ms)) {
        plc->raw_pending = false;
        plc->stable = plc->raw;
        plc->stable_known = true;
        if (plc->stable) {
            plc->active_since_ms = now_ms;
            if (plc->armed) {
                plc->edge_latched = true;
                plc->edge_time_ms = now_ms;
                ++plc->edge_count;
            }
        } else {
            plc->armed = true;
            plc->stuck_high = false;
        }
    }
    if (plc->stable_known && plc->stable
        && ((uint32_t)(now_ms - plc->active_since_ms) >= plc->stuck_high_ms)) {
        plc->stuck_high = true;
        plc->edge_latched = false; /* invalidate edge; require fresh rising edge after release */
    }
}

bool xz_plc_in_level(const xz_plc_in_t *plc)
{
    return (plc != NULL) && plc->stable_known && plc->stable;
}

bool xz_plc_in_consume_edge(xz_plc_in_t *plc)
{
    if (plc == NULL) {
        return false;
    }
    const bool edge = plc->edge_latched;
    plc->edge_latched = false;
    return edge;
}

void xz_plc_in_discard_pending_and_edge(xz_plc_in_t *plc)
{
    if (plc == NULL) {
        return;
    }
    plc->edge_latched = false;
    if (plc->raw || (plc->stable_known && plc->stable)) {
        plc->armed = false;
    }
}

bool xz_plc_in_consume_fresh_edge(xz_plc_in_t *plc, uint32_t now_ms, uint32_t max_age_ms)
{
    if ((plc == NULL) || !plc->edge_latched) {
        return false;
    }
    plc->edge_latched = false;
    if (plc->stuck_high) {
        return false;
    }
    return (uint32_t)(now_ms - plc->edge_time_ms) <= max_age_ms;
}

bool xz_plc_in_stuck_high(const xz_plc_in_t *plc)
{
    return (plc != NULL) && plc->stuck_high;
}

/* ---- Vacuum ---------------------------------------------------------------- */

xz_err_t xz_vacuum_init(xz_vacuum_t *vac, uint32_t max_on_ms)
{
    if (vac == NULL) {
        return XZ_ERR_NULL;
    }
    if ((max_on_ms == 0U) || (max_on_ms > XZ_VACUUM_MAX_ON_MS)) {
        return XZ_ERR_RANGE;
    }
    *vac = (xz_vacuum_t){.max_on_ms = max_on_ms};
    return XZ_OK;
}

xz_err_t xz_vacuum_request(xz_vacuum_t *vac, bool on, uint32_t now_ms)
{
    if (vac == NULL) {
        return XZ_ERR_NULL;
    }
    if (!on) {
        vac->on = false;
        return XZ_OK;
    }
    if (vac->timed_out) {
        vac->on = false;
        return XZ_ERR_FAULT;
    }
    if (!vac->on) {
        /* Repeated ON requests never extend the ceiling. */
        vac->on = true;
        vac->on_since_ms = now_ms;
    }
    return XZ_OK;
}

bool xz_vacuum_tick(xz_vacuum_t *vac, uint32_t now_ms)
{
    if ((vac == NULL) || !vac->on) {
        return false;
    }
    if ((uint32_t)(now_ms - vac->on_since_ms) < vac->max_on_ms) {
        return false;
    }
    vac->on = false;
    vac->timed_out = true;
    ++vac->timeout_count;
    return true;
}

void xz_vacuum_force_off(xz_vacuum_t *vac)
{
    if (vac != NULL) {
        vac->on = false;
    }
}

bool xz_vacuum_output(const xz_vacuum_t *vac)
{
    return (vac != NULL) && vac->on && !vac->timed_out;
}

bool xz_vacuum_timed_out(const xz_vacuum_t *vac)
{
    return (vac != NULL) && vac->timed_out;
}

void xz_vacuum_clear_fault(xz_vacuum_t *vac)
{
    if (vac != NULL) {
        vac->on = false;
        vac->timed_out = false;
    }
}

/* ---- PLC Ready ------------------------------------------------------------ */

bool xz_plc_ready_compute(const xz_plc_ready_inputs_t *in)
{
    if (in == NULL) {
        return false;
    }
    return in->homed && in->state_ready && !in->faulted && !in->estop_active
        && !in->pick_in_progress;
}

/* ---- Classification detection pulse outputs (HE0 Cap / HE2 Non-Cap) ------- */

xz_err_t xz_detect_pulse_init(xz_detect_pulse_t *p, uint32_t pulse_ms)
{
    if (p == NULL) {
        return XZ_ERR_NULL;
    }
    if (pulse_ms > XZ_DETECT_PULSE_MAX_MS) {
        return XZ_ERR_RANGE;
    }
    *p = (xz_detect_pulse_t){.pulse_ms = pulse_ms};
    return XZ_OK;
}

void xz_detect_pulse_trigger(xz_detect_pulse_t *p, bool is_capacitor, uint32_t now_ms)
{
    if ((p == NULL) || (p->pulse_ms == 0U)) {
        return;
    }
    p->started_ms = now_ms;
    p->cap_on = is_capacitor;
    p->non_cap_on = !is_capacitor;
}

void xz_detect_pulse_tick(xz_detect_pulse_t *p, uint32_t now_ms)
{
    if ((p == NULL) || (!p->cap_on && !p->non_cap_on)) {
        return;
    }
    if ((uint32_t)(now_ms - p->started_ms) >= p->pulse_ms) {
        p->cap_on = false;
        p->non_cap_on = false;
    }
}

void xz_detect_pulse_force_off(xz_detect_pulse_t *p)
{
    if (p != NULL) {
        p->cap_on = false;
        p->non_cap_on = false;
    }
}

bool xz_detect_pulse_cap_output(const xz_detect_pulse_t *p)
{
    return (p != NULL) && p->cap_on;
}

bool xz_detect_pulse_non_cap_output(const xz_detect_pulse_t *p)
{
    return (p != NULL) && p->non_cap_on;
}
