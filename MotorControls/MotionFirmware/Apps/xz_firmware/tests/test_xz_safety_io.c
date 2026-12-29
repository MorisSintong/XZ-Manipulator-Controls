#include "test_util.h"

#include "xz_config.h"
#include "xz_safety_io.h"

#define DEBOUNCE 8U
#define STUCK    100U

static xz_plc_in_t make_plc(uint32_t now_ms)
{
    xz_plc_in_t plc;
    XZ_CHECK_EQ(xz_plc_in_init(&plc, DEBOUNCE, STUCK, now_ms), XZ_OK);
    return plc;
}

/* Sample every millisecond over [from, to) with a constant raw level (wrap-safe). */
static void hold(xz_plc_in_t *plc, bool raw, uint32_t from, uint32_t to)
{
    const uint32_t count = (uint32_t)(to - from);
    for (uint32_t i = 0U; i < count; ++i) {
        xz_plc_in_sample(plc, raw, (uint32_t)(from + i));
    }
}

static void test_plc_init_validation(void)
{
    xz_plc_in_t plc;
    XZ_CHECK_EQ(xz_plc_in_init(NULL, DEBOUNCE, STUCK, 0U), XZ_ERR_NULL);
    XZ_CHECK_EQ(xz_plc_in_init(&plc, XZ_PLC_DEBOUNCE_MIN_MS - 1U, STUCK, 0U), XZ_ERR_RANGE);
    XZ_CHECK_EQ(xz_plc_in_init(&plc, XZ_PLC_DEBOUNCE_MAX_MS + 1U, STUCK, 0U), XZ_ERR_RANGE);
    XZ_CHECK_EQ(xz_plc_in_init(&plc, DEBOUNCE, DEBOUNCE, 0U), XZ_ERR_RANGE);
    XZ_CHECK_EQ(xz_plc_in_init(&plc, DEBOUNCE, XZ_TIMEOUT_MAX_MS + 1U, 0U), XZ_ERR_RANGE);
    XZ_CHECK_EQ(xz_plc_in_init(&plc, DEBOUNCE, DEBOUNCE + 1U, 0U), XZ_OK);
    XZ_CHECK(!xz_plc_in_level(&plc));
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));
    XZ_CHECK(!xz_plc_in_level(NULL));
    XZ_CHECK(!xz_plc_in_consume_edge(NULL));
    XZ_CHECK(!xz_plc_in_stuck_high(NULL));
}

static void test_plc_boot_high_never_fabricates_trigger(void)
{
    /* Input already active when the firmware boots: no edge, ever, until it drops. */
    xz_plc_in_t plc = make_plc(0U);
    hold(&plc, true, 0U, 50U);
    XZ_CHECK(xz_plc_in_level(&plc));
    XZ_CHECK_EQ(plc.edge_count, 0U);
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));

    /* Still high past stuck_high_ms: diagnostic, but still no edge. */
    hold(&plc, true, 50U, 200U);
    XZ_CHECK(xz_plc_in_stuck_high(&plc));
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));

    /* Releasing and re-asserting is a genuine edge and clears stuck-high. */
    hold(&plc, false, 200U, 220U);
    XZ_CHECK(!xz_plc_in_level(&plc));
    XZ_CHECK(!xz_plc_in_stuck_high(&plc));
    hold(&plc, true, 220U, 240U);
    XZ_CHECK(xz_plc_in_consume_edge(&plc));
}

static void test_plc_high_within_first_debounce_window_is_not_a_trigger(void)
{
    xz_plc_in_t plc = make_plc(0U);
    hold(&plc, false, 0U, 3U);
    hold(&plc, true, 3U, 60U); /* rose before the inactive level was ever confirmed */
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));
    XZ_CHECK_EQ(plc.edge_count, 0U);
}

static void test_plc_rejects_sub_debounce_glitches(void)
{
    xz_plc_in_t plc = make_plc(0U);
    hold(&plc, false, 0U, 100U);
    XZ_CHECK(!xz_plc_in_level(&plc));

    /* A pulse one millisecond shorter than the debounce time. */
    hold(&plc, true, 100U, 100U + DEBOUNCE - 1U);
    hold(&plc, false, 100U + DEBOUNCE - 1U, 200U);
    XZ_CHECK(!xz_plc_in_level(&plc));
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));
    XZ_CHECK_EQ(plc.glitch_count, 1U);

    /* Several 1 ms spikes. */
    for (uint32_t t = 200U; t < 260U; t += 10U) {
        xz_plc_in_sample(&plc, true, t);
        xz_plc_in_sample(&plc, false, t + 1U);
    }
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));
    XZ_CHECK_EQ(plc.glitch_count, 7U);
    XZ_CHECK_EQ(plc.edge_count, 0U);
}

static void test_plc_edge_latches_once_and_clears_on_consume(void)
{
    xz_plc_in_t plc = make_plc(0U);
    hold(&plc, false, 0U, 100U);

    /* Stable exactly at debounce_ms after the raw rise. */
    hold(&plc, true, 100U, 100U + DEBOUNCE);
    XZ_CHECK(!xz_plc_in_level(&plc));
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));
    xz_plc_in_sample(&plc, true, 100U + DEBOUNCE);
    XZ_CHECK(xz_plc_in_level(&plc));

    /* Keep it high: the latch persists until consumed, then reports exactly once. */
    hold(&plc, true, 109U, 150U);
    XZ_CHECK(xz_plc_in_consume_edge(&plc));
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));
    hold(&plc, true, 150U, 180U);
    XZ_CHECK(!xz_plc_in_consume_edge(&plc)); /* level alone is not a new edge */
    XZ_CHECK_EQ(plc.edge_count, 1U);

    /* A second full cycle yields a second edge. */
    hold(&plc, false, 180U, 200U);
    hold(&plc, true, 200U, 220U);
    XZ_CHECK(xz_plc_in_consume_edge(&plc));
    XZ_CHECK_EQ(plc.edge_count, 2U);
}

static void test_plc_unconsumed_edge_is_not_duplicated(void)
{
    xz_plc_in_t plc = make_plc(0U);
    hold(&plc, false, 0U, 50U);
    hold(&plc, true, 50U, 70U);
    hold(&plc, false, 70U, 90U);
    hold(&plc, true, 90U, 110U);
    XZ_CHECK(xz_plc_in_consume_edge(&plc)); /* single latch flag */
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));
}

static void test_plc_stuck_high_flag(void)
{
    xz_plc_in_t plc = make_plc(0U);
    hold(&plc, false, 0U, 50U);
    hold(&plc, true, 50U, 50U + DEBOUNCE + STUCK - 1U);
    XZ_CHECK(!xz_plc_in_stuck_high(&plc));
    xz_plc_in_sample(&plc, true, 50U + DEBOUNCE + STUCK);
    XZ_CHECK(xz_plc_in_stuck_high(&plc));
    hold(&plc, false, 200U, 230U);
    XZ_CHECK(!xz_plc_in_stuck_high(&plc));
}

static void test_plc_is_wrap_safe(void)
{
    const uint32_t base = UINT32_MAX - 30U;
    xz_plc_in_t plc = make_plc(base);
    hold(&plc, false, base, base + 20U);
    hold(&plc, true, base + 20U, base + 40U); /* crosses the 32-bit wrap */
    XZ_CHECK(xz_plc_in_level(&plc));
    XZ_CHECK(xz_plc_in_consume_edge(&plc));
}

static void test_vacuum_init_validation(void)
{
    xz_vacuum_t vac;
    XZ_CHECK_EQ(xz_vacuum_init(NULL, 100U), XZ_ERR_NULL);
    XZ_CHECK_EQ(xz_vacuum_init(&vac, 0U), XZ_ERR_RANGE);
    XZ_CHECK_EQ(xz_vacuum_init(&vac, XZ_VACUUM_MAX_ON_MS + 1U), XZ_ERR_RANGE);
    XZ_CHECK_EQ(xz_vacuum_init(&vac, XZ_VACUUM_MAX_ON_MS), XZ_OK);
    XZ_CHECK(!xz_vacuum_output(&vac));
    XZ_CHECK(!xz_vacuum_timed_out(&vac));
    XZ_CHECK(!xz_vacuum_output(NULL));
    XZ_CHECK(!xz_vacuum_timed_out(NULL));
    XZ_CHECK_EQ(xz_vacuum_request(NULL, true, 0U), XZ_ERR_NULL);
    XZ_CHECK(!xz_vacuum_tick(NULL, 0U));
}

static void test_vacuum_hard_max_on_cutoff(void)
{
    xz_vacuum_t vac;
    XZ_CHECK_EQ(xz_vacuum_init(&vac, 50U), XZ_OK);
    XZ_CHECK_EQ(xz_vacuum_request(&vac, true, 1000U), XZ_OK);
    XZ_CHECK(xz_vacuum_output(&vac));
    XZ_CHECK(!xz_vacuum_tick(&vac, 1049U));
    XZ_CHECK(xz_vacuum_output(&vac));

    /* Re-requesting ON must not extend the ceiling. */
    XZ_CHECK_EQ(xz_vacuum_request(&vac, true, 1049U), XZ_OK);
    XZ_CHECK(xz_vacuum_tick(&vac, 1050U)); /* trips exactly once */
    XZ_CHECK(!xz_vacuum_output(&vac));
    XZ_CHECK(xz_vacuum_timed_out(&vac));
    XZ_CHECK(!xz_vacuum_tick(&vac, 1051U));
    XZ_CHECK_EQ(vac.timeout_count, 1U);

    /* Latched: ON refused and output stays off until the fault is cleared. */
    XZ_CHECK_EQ(xz_vacuum_request(&vac, true, 1100U), XZ_ERR_FAULT);
    XZ_CHECK(!xz_vacuum_output(&vac));
    xz_vacuum_clear_fault(&vac);
    XZ_CHECK(!xz_vacuum_timed_out(&vac));
    XZ_CHECK(!xz_vacuum_output(&vac));
    XZ_CHECK_EQ(xz_vacuum_request(&vac, true, 1200U), XZ_OK);
    XZ_CHECK(xz_vacuum_output(&vac));
}

static void test_vacuum_force_off_is_immediate_and_keeps_fault(void)
{
    xz_vacuum_t vac;
    XZ_CHECK_EQ(xz_vacuum_init(&vac, 50U), XZ_OK);
    XZ_CHECK_EQ(xz_vacuum_request(&vac, true, 0U), XZ_OK);
    XZ_CHECK(xz_vacuum_output(&vac));
    xz_vacuum_force_off(&vac);
    XZ_CHECK(!xz_vacuum_output(&vac));
    XZ_CHECK(!xz_vacuum_tick(&vac, 1000U)); /* off means no timeout can trip */
    XZ_CHECK(!xz_vacuum_timed_out(&vac));

    XZ_CHECK_EQ(xz_vacuum_request(&vac, true, 2000U), XZ_OK);
    XZ_CHECK(xz_vacuum_tick(&vac, 2050U));
    xz_vacuum_force_off(&vac);
    XZ_CHECK(xz_vacuum_timed_out(&vac)); /* force_off does not clear the latch */
    xz_vacuum_force_off(NULL);
}

static void test_vacuum_off_request_and_wrap_safety(void)
{
    xz_vacuum_t vac;
    XZ_CHECK_EQ(xz_vacuum_init(&vac, 50U), XZ_OK);
    XZ_CHECK_EQ(xz_vacuum_request(&vac, true, UINT32_MAX - 15U), XZ_OK); /* 0xFFFFFFF0 */
    XZ_CHECK(!xz_vacuum_tick(&vac, 0x21U)); /* 49 ms later, across the wrap */
    XZ_CHECK(xz_vacuum_tick(&vac, 0x22U));  /* 50 ms */

    xz_vacuum_clear_fault(&vac);
    XZ_CHECK_EQ(xz_vacuum_request(&vac, true, 10U), XZ_OK);
    XZ_CHECK_EQ(xz_vacuum_request(&vac, false, 20U), XZ_OK);
    XZ_CHECK(!xz_vacuum_output(&vac));
}

static void test_plc_ready_requires_every_condition(void)
{
    for (unsigned mask = 0U; mask < 32U; ++mask) {
        const xz_plc_ready_inputs_t in = {
            .homed = (mask & 1U) != 0U,
            .state_ready = (mask & 2U) != 0U,
            .faulted = (mask & 4U) != 0U,
            .estop_active = (mask & 8U) != 0U,
            .pick_in_progress = (mask & 16U) != 0U,
        };
        /* homed=1, ready=1, fault=0, estop=0, busy=0  =>  0b00011 */
        XZ_CHECK_EQ(xz_plc_ready_compute(&in), mask == 3U);
    }
    XZ_CHECK(!xz_plc_ready_compute(NULL));
}

static void test_plc_fresh_edge_rejects_stale_and_stuck_high(void)
{
    xz_plc_in_t plc = make_plc(0U);
    hold(&plc, false, 0U, 20U);

    /* Fresh rising edge within max_age_ms is accepted. */
    hold(&plc, true, 20U, 30U); /* qualifies at t=28 */
    XZ_CHECK(xz_plc_in_consume_fresh_edge(&plc, 50U, 100U));
    XZ_CHECK(!xz_plc_in_consume_fresh_edge(&plc, 50U, 100U));

    /* Stale edge older than max_age_ms is discarded. */
    hold(&plc, false, 50U, 70U);
    hold(&plc, true, 70U, 80U); /* qualifies at t=78 */
    hold(&plc, false, 80U, 100U);
    XZ_CHECK(!xz_plc_in_consume_fresh_edge(&plc, 250U, 100U));

    /* Edge latched while sensor becomes stuck_high is invalidated even after release. */
    hold(&plc, true, 250U, 400U); /* qualifies at 258, stuck_high at 358 */
    XZ_CHECK(xz_plc_in_stuck_high(&plc));
    hold(&plc, false, 400U, 420U); /* clears stuck_high, must NOT resurrect old edge */
    XZ_CHECK(!xz_plc_in_stuck_high(&plc));
    XZ_CHECK(!xz_plc_in_consume_fresh_edge(&plc, 420U, 500U));
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));
}

static void test_detect_pulse_one_shot_mutual_exclusion_and_wrap(void)
{
    xz_detect_pulse_t p;
    XZ_CHECK_EQ(xz_detect_pulse_init(NULL, 1000U), XZ_ERR_NULL);
    XZ_CHECK_EQ(xz_detect_pulse_init(&p, XZ_DETECT_PULSE_MAX_MS + 1U), XZ_ERR_RANGE);
    XZ_CHECK_EQ(xz_detect_pulse_init(&p, 0U), XZ_OK);
    xz_detect_pulse_trigger(&p, true, 10U);
    XZ_CHECK(!xz_detect_pulse_cap_output(&p));
    XZ_CHECK(!xz_detect_pulse_non_cap_output(&p));

    /* 1000 ms capacitor pulse (HE0) turns off cleanly at +1000 ms. */
    XZ_CHECK_EQ(xz_detect_pulse_init(&p, 1000U), XZ_OK);
    xz_detect_pulse_trigger(&p, true, UINT32_MAX - 100U);
    XZ_CHECK(xz_detect_pulse_cap_output(&p));
    XZ_CHECK(!xz_detect_pulse_non_cap_output(&p));
    xz_detect_pulse_tick(&p, 898U); /* 999 ms elapsed across uint32 wrap */
    XZ_CHECK(xz_detect_pulse_cap_output(&p));
    xz_detect_pulse_tick(&p, 899U); /* 1000 ms elapsed */
    XZ_CHECK(!xz_detect_pulse_cap_output(&p));
    XZ_CHECK(!xz_detect_pulse_non_cap_output(&p));

    /* Non-cap (HE2/PB0) immediately clears active cap (HE0/PA0), and force_off clears both. */
    xz_detect_pulse_trigger(&p, true, 2000U);
    XZ_CHECK(xz_detect_pulse_cap_output(&p));
    xz_detect_pulse_trigger(&p, false, 2200U);
    XZ_CHECK(!xz_detect_pulse_cap_output(&p));
    XZ_CHECK(xz_detect_pulse_non_cap_output(&p));
    xz_detect_pulse_force_off(&p);
    XZ_CHECK(!xz_detect_pulse_cap_output(&p));
    XZ_CHECK(!xz_detect_pulse_non_cap_output(&p));
}

static void test_plc_discard_requires_full_debounced_release_before_rearm(void)
{
    xz_plc_in_t plc;
    XZ_CHECK_EQ(xz_plc_in_init(&plc, 8U, 500U, 0U), XZ_OK);
    /* Arm normally with 8 ms stable inactive. */
    for (uint32_t t = 0U; t <= 10U; ++t) {
        xz_plc_in_sample(&plc, false, t);
    }
    /* Sub-debounce active pulse starts during HE2 at t=199, disarmed at t=200. */
    xz_plc_in_sample(&plc, true, 199U);
    xz_plc_in_discard_pending_and_edge(&plc);
    /* 1 ms inactive bounce at t=201 followed by active at t=202..215 MUST NOT qualify. */
    xz_plc_in_sample(&plc, false, 201U);
    for (uint32_t t = 202U; t <= 215U; ++t) {
        xz_plc_in_sample(&plc, true, t);
    }
    XZ_CHECK(!xz_plc_in_consume_edge(&plc));

    /* Full 8 ms continuous inactive (t=220..228) re-arms cleanly, then rising edge qualifies. */
    for (uint32_t t = 220U; t <= 228U; ++t) {
        xz_plc_in_sample(&plc, false, t);
    }
    for (uint32_t t = 229U; t <= 238U; ++t) {
        xz_plc_in_sample(&plc, true, t);
    }
    XZ_CHECK(xz_plc_in_consume_edge(&plc));
}

int main(void)
{
    XZ_RUN(test_plc_init_validation);
    XZ_RUN(test_plc_discard_requires_full_debounced_release_before_rearm);
    XZ_RUN(test_plc_fresh_edge_rejects_stale_and_stuck_high);
    XZ_RUN(test_plc_boot_high_never_fabricates_trigger);
    XZ_RUN(test_plc_high_within_first_debounce_window_is_not_a_trigger);
    XZ_RUN(test_plc_rejects_sub_debounce_glitches);
    XZ_RUN(test_plc_edge_latches_once_and_clears_on_consume);
    XZ_RUN(test_plc_unconsumed_edge_is_not_duplicated);
    XZ_RUN(test_plc_stuck_high_flag);
    XZ_RUN(test_plc_is_wrap_safe);
    XZ_RUN(test_vacuum_init_validation);
    XZ_RUN(test_vacuum_hard_max_on_cutoff);
    XZ_RUN(test_vacuum_force_off_is_immediate_and_keeps_fault);
    XZ_RUN(test_vacuum_off_request_and_wrap_safety);
    XZ_RUN(test_plc_ready_requires_every_condition);
    XZ_RUN(test_detect_pulse_one_shot_mutual_exclusion_and_wrap);
    return xz_test_finish("xz_safety_io");
}
