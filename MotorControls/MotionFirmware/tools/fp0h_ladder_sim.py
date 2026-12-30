"""Exact 17-rung Panasonic FP0H-C32T ladder logic simulator.

Mirrors `Program_Ladder/FP0H_Conveyor_Fixed.ldt` scan-for-scan with IEC TON
timers and rising-edge detection on `I_Cap` (X0), `I_NonCap` (X2), and
`I_Sens2` (X1).

Run directly to execute all 5 verification scenarios from
`Program_Ladder/FP0H_Conveyor_Fixed.ldtest` (and `rungkit test` if installed).
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class TonTimer:
    """IEC on-delay timer (TON)."""

    pt_ms: float
    et_ms: float = 0.0
    q: bool = False
    _prev_en: bool = False

    def update(self, enable: bool, dt_ms: float) -> bool:
        if not enable:
            self.et_ms = 0.0
            self.q = False
            self._prev_en = False
            return False
        if not self._prev_en:
            # Start at ET=0 on the rising edge of enable; accumulate dt on subsequent scans.
            self._prev_en = True
            self.et_ms = 0.0
            self.q = self.pt_ms <= 0.0
            return self.q
        self.et_ms = min(self.pt_ms, self.et_ms + max(0.0, dt_ms))
        self.q = self.et_ms >= self.pt_ms
        return self.q

    def reset(self) -> None:
        self.et_ms = 0.0
        self.q = False
        self._prev_en = False


class FP0HLadderSim:
    """Scan-accurate simulator for `Program_Ladder/FP0H_Conveyor_Fixed.ldt`."""

    def __init__(self) -> None:
        # Physical inputs (%IX0.0 .. %IX0.4)
        self.I_Cap: bool = False      # X0: STM32 HE0-/PA0 Capacitor detected
        self.I_Sens2: bool = False    # X1: Photoelectric Sensor 2 (boom arrival)
        self.I_NonCap: bool = False   # X2: STM32 HE2-/PB0 Non-capacitor detected
        self.I_MCU_Rdy: bool = False  # X3: STM32 HE3-/PB11 Ready feedback
        self.I_Vac: bool = False      # X4: STM32 HE1-/PA3 Vacuum request

        # Physical outputs (%QX0.0 .. %QX0.4)
        self.O_Vac: bool = False      # Y000: Vacuum solenoid
        self.O_SilA: bool = False     # Y001: Cylinder A (Non-Cap pusher)
        self.O_SilB: bool = False     # Y002: Cylinder B (Cap pusher)
        self.O_Conv: bool = False     # Y003: Conveyor motor contactor
        self.O_PG11: bool = False     # Y004: Trigger -> STM32 PG11 (active-LOW)

        # Internal flags
        self.M_Cap: bool = False
        self.M_NonCap: bool = False
        self.M_Active: bool = False
        self.M_HoldBoom: bool = False
        self.M_Ack: bool = False
        self.M_VacSeen: bool = False
        self.M_PickDone: bool = False
        self.M_SilB_End: bool = False
        self.M_CapDone: bool = False
        self.M_SilA_End: bool = False
        self.M_NCapDone: bool = False

        # IEC TON timers (matching FP0H_Conveyor_Fixed.ldt verbatim)
        self.T_Settle: TonTimer = TonTimer(80.0)
        self.T_GoSilB: TonTimer = TonTimer(3500.0)
        self.T_SilB: TonTimer = TonTimer(4000.0)
        self.T_RetSilB: TonTimer = TonTimer(500.0)
        self.T_GoSilA: TonTimer = TonTimer(2500.0)
        self.T_SilA: TonTimer = TonTimer(5000.0)
        self.T_RetSilA: TonTimer = TonTimer(500.0)

        # Edge-detection history
        self._prev_cap: bool = False
        self._prev_non_cap: bool = False
        self._prev_sens2: bool = False

        self.elapsed_ms: float = 0.0
        self.scan_count: int = 0

    def step(self, dt_ms: float) -> None:
        """Execute one complete 17-rung scan cycle."""
        dt = max(0.0, float(dt_ms))
        self.elapsed_ms += dt
        self.scan_count += 1

        # Rising edges sampled at top of scan
        rise_cap = self.I_Cap and not self._prev_cap
        rise_non_cap = self.I_NonCap and not self._prev_non_cap
        rise_sens2 = self.I_Sens2 and not self._prev_sens2
        self._prev_cap = self.I_Cap
        self._prev_non_cap = self.I_NonCap
        self._prev_sens2 = self.I_Sens2

        # --- RUNGS 1-2: Mutually-exclusive classification latches ---
        self.M_Cap = (
            (rise_cap and not self.M_NonCap and not self.M_Active) or self.M_Cap
        ) and not self.M_CapDone
        self.M_NonCap = (
            (rise_non_cap and not self.M_Cap and not self.M_Active) or self.M_NonCap
        ) and not self.M_NCapDone

        # --- RUNG 3: Sensor 2 arrival gate ---
        self.M_Active = (
            (rise_sens2 and (self.M_Cap or self.M_NonCap)) or self.M_Active
        ) and not self.M_CapDone and not self.M_NCapDone

        # --- RUNGS 4-11: Capacitor branch (Boom Hold -> PG11 -> Cylinder B) ---
        self.M_HoldBoom = self.M_Active and self.M_Cap and not self.M_PickDone

        prev_pg11 = self.O_PG11
        t_settle = self.T_Settle.update(self.M_HoldBoom, dt)
        self.O_PG11 = (  # pyright: ignore[reportConstantRedefinition]
            self.M_HoldBoom
            and t_settle
            and (self.I_MCU_Rdy or prev_pg11)
            and not self.M_Ack
        )

        self.M_Ack = (
            (self.O_PG11 and not self.I_MCU_Rdy) or self.M_Ack
        ) and not self.M_CapDone

        self.M_VacSeen = (
            (self.M_Ack and not self.I_MCU_Rdy and self.I_Vac) or self.M_VacSeen
        ) and not self.M_CapDone

        self.M_PickDone = (
            (self.M_Ack and self.M_VacSeen and not self.I_Vac and self.I_MCU_Rdy)
            or self.M_PickDone
        ) and not self.M_CapDone

        t_go_sil_b = self.T_GoSilB.update(self.M_PickDone and not self.M_SilB_End, dt)

        self.O_SilB = (t_go_sil_b or self.O_SilB) and not self.M_SilB_End

        t_sil_b = self.T_SilB.update(self.O_SilB, dt)

        r11_en = (t_sil_b or self.M_SilB_End) and not self.M_CapDone
        self.M_SilB_End = r11_en
        t_ret_sil_b = self.T_RetSilB.update(r11_en, dt)
        self.M_CapDone = r11_en and t_ret_sil_b

        # --- RUNGS 12-15: Non-capacitor branch (Transit -> Cylinder A) ---
        t_go_sil_a = self.T_GoSilA.update(
            self.M_Active and self.M_NonCap and not self.M_SilA_End, dt
        )

        self.O_SilA = (t_go_sil_a or self.O_SilA) and not self.M_SilA_End

        t_sil_a = self.T_SilA.update(self.O_SilA, dt)

        r15_en = (t_sil_a or self.M_SilA_End) and not self.M_NCapDone
        self.M_SilA_End = r15_en
        t_ret_sil_a = self.T_RetSilA.update(r15_en, dt)
        self.M_NCapDone = r15_en and t_ret_sil_a

        # --- RUNG 16: Single conveyor output coil ---
        self.O_Conv = (
            not self.M_HoldBoom
            and not self.O_SilB
            and not self.M_SilB_End
            and not self.O_SilA
            and not self.M_SilA_End
        )

        # --- RUNG 17: Vacuum solenoid pass-through ---
        self.O_Vac = self.I_Vac

    def run_scans(self, count: int, scan_ms: float = 10.0) -> None:
        for _ in range(count):
            self.step(scan_ms)

    def run_ms(self, duration_ms: float, scan_ms: float = 10.0) -> None:
        if scan_ms <= 0.0:
            raise ValueError(f"scan_ms must be > 0, got {scan_ms}")
        remaining = float(duration_ms)
        while remaining > 1e-9:
            dt = min(scan_ms, remaining)
            self.step(dt)
            remaining -= dt

    def wait_until(
        self, attr: str, expected: bool, within_ms: float, scan_ms: float = 10.0
    ) -> None:
        if scan_ms <= 0.0:
            raise ValueError(f"scan_ms must be > 0, got {scan_ms}")
        elapsed = 0.0
        while elapsed < within_ms:
            self.step(scan_ms)
            elapsed += scan_ms
            if bool(getattr(self, attr)) is expected:
                return
        raise AssertionError(
            f"Timed out waiting for {attr} == {expected} within {within_ms}ms "
            f"(actual={getattr(self, attr)}, t={self.elapsed_ms:.0f}ms)"
        )

    def snapshot(self) -> dict[str, bool]:
        """Return current I/O & key internal flags for telemetry logging."""
        return {
            "I_Cap": self.I_Cap,
            "I_Sens2": self.I_Sens2,
            "I_NonCap": self.I_NonCap,
            "I_MCU_Rdy": self.I_MCU_Rdy,
            "I_Vac": self.I_Vac,
            "O_Vac": self.O_Vac,
            "O_SilA": self.O_SilA,
            "O_SilB": self.O_SilB,
            "O_Conv": self.O_Conv,
            "O_PG11": self.O_PG11,
            "M_Cap": self.M_Cap,
            "M_NonCap": self.M_NonCap,
            "M_Active": self.M_Active,
            "M_HoldBoom": self.M_HoldBoom,
            "M_Ack": self.M_Ack,
            "M_VacSeen": self.M_VacSeen,
            "M_PickDone": self.M_PickDone,
            "M_SilA_End": self.M_SilA_End,
            "M_SilB_End": self.M_SilB_End,
        }


def _run_self_tests() -> None:
    """Replay all 5 test scenarios from Program_Ladder/FP0H_Conveyor_Fixed.ldtest."""

    # Test 1: continuous feed
    plc = FP0HLadderSim()
    plc.I_MCU_Rdy = True
    plc.run_scans(5)
    assert plc.O_Conv is True
    assert plc.O_SilA is False
    assert plc.O_SilB is False
    assert plc.O_PG11 is False
    assert plc.O_Vac is False
    print("[PASS] 1/6 continuous feed")

    # Test 2: capacitor cycle
    plc = FP0HLadderSim()
    plc.I_MCU_Rdy = True
    plc.run_scans(2)
    assert plc.O_Conv is True

    plc.I_Cap = True
    plc.run_scans(1)
    assert plc.M_Cap is True
    plc.I_NonCap = True
    plc.run_scans(1)
    assert plc.M_NonCap is False
    plc.I_NonCap = False
    plc.I_Cap = False

    plc.I_Sens2 = True
    plc.run_scans(1)
    assert plc.M_Active is True
    assert plc.M_HoldBoom is True
    assert plc.O_Conv is False
    assert plc.O_PG11 is False

    plc.wait_until("O_PG11", True, within_ms=200.0)
    cap_pg11_scan = plc.scan_count
    assert cap_pg11_scan == 13, f"Expected O_PG11 on at scan 13, got {cap_pg11_scan}"
    assert plc.O_Conv is False

    plc.I_MCU_Rdy = False
    plc.run_scans(2)
    assert plc.M_Ack is True
    assert plc.O_PG11 is False
    assert plc.O_Conv is False

    plc.I_Vac = True
    plc.run_ms(200.0)
    assert plc.M_VacSeen is True
    plc.I_Vac = False

    plc.run_ms(12000.0)
    assert plc.O_Conv is False
    assert plc.M_PickDone is False

    plc.I_MCU_Rdy = True
    plc.I_Sens2 = False
    plc.run_scans(2)
    assert plc.M_PickDone is True
    assert plc.M_HoldBoom is False
    assert plc.O_Conv is True

    plc.run_ms(3000.0)
    assert plc.O_SilB is False
    assert plc.O_Conv is True
    plc.wait_until("O_SilB", True, within_ms=1000.0)
    cap_silb_scan = plc.scan_count
    assert cap_silb_scan == 1586, f"Expected O_SilB on at scan 1586, got {cap_silb_scan}"
    assert plc.O_Conv is False

    plc.run_ms(3800.0)
    assert plc.O_SilB is True
    assert plc.O_Conv is False
    plc.wait_until("O_SilB", False, within_ms=500.0)
    assert plc.M_SilB_End is True
    assert plc.O_Conv is False

    plc.wait_until("O_Conv", True, within_ms=800.0)
    cap_done_scan = plc.scan_count
    # M_CapDone pulses on scan 2036 and clears M_Active/M_Cap/resumes O_Conv on scan 2037.
    assert cap_done_scan == 2037, f"Expected O_Conv resume after M_CapDone at scan 2037, got {cap_done_scan}"
    assert plc.M_Active is False
    assert plc.M_Cap is False
    assert plc.O_SilB is False
    print("[PASS] 2/6 capacitor cycle (exact scans: O_PG11=13, O_SilB=1586, resume=2037)")

    # Test 3: non-capacitor cycle
    plc = FP0HLadderSim()
    plc.I_MCU_Rdy = True
    plc.run_scans(2)

    plc.I_NonCap = True
    plc.run_scans(1)
    assert plc.M_NonCap is True
    plc.I_NonCap = False

    plc.I_Sens2 = True
    plc.run_scans(1)
    assert plc.M_Active is True
    assert plc.O_Conv is True
    assert plc.O_PG11 is False
    plc.I_Sens2 = False

    plc.run_ms(2000.0)
    assert plc.O_SilA is False
    assert plc.O_Conv is True
    plc.wait_until("O_SilA", True, within_ms=1000.0)
    ncap_sila_scan = plc.scan_count
    assert ncap_sila_scan == 254, f"Expected O_SilA on at scan 254, got {ncap_sila_scan}"
    assert plc.O_Conv is False

    plc.run_ms(2500.0)
    assert plc.O_SilA is True
    assert plc.O_Conv is False
    plc.run_ms(2200.0)
    assert plc.O_SilA is True
    assert plc.O_Conv is False

    plc.wait_until("O_SilA", False, within_ms=600.0)
    assert plc.M_SilA_End is True
    assert plc.O_Conv is False
    plc.wait_until("O_Conv", True, within_ms=800.0)
    ncap_done_scan = plc.scan_count
    # M_NCapDone pulses on scan 804 and clears M_Active/M_NonCap/resumes O_Conv on scan 805.
    assert ncap_done_scan == 805, f"Expected O_Conv resume after M_NCapDone at scan 805, got {ncap_done_scan}"
    assert plc.M_Active is False
    assert plc.M_NonCap is False
    print("[PASS] 3/6 non-capacitor cycle (exact scans: O_SilA=254, resume=805)")

    # Test 4: capacitor edge case (X3 OFF at X1 arrival)
    plc = FP0HLadderSim()
    plc.I_MCU_Rdy = False
    plc.run_scans(2)

    plc.I_Cap = True
    plc.run_scans(1)
    plc.I_Cap = False
    plc.I_Sens2 = True
    plc.run_scans(1)
    assert plc.M_HoldBoom is True
    assert plc.O_Conv is False

    plc.run_ms(500.0)
    assert plc.O_PG11 is False
    assert plc.M_Ack is False
    assert plc.M_PickDone is False
    assert plc.O_Conv is False

    plc.I_MCU_Rdy = True
    plc.run_scans(1)
    assert plc.O_PG11 is True
    assert plc.M_Ack is False
    assert plc.M_PickDone is False
    assert plc.O_Conv is False

    plc.I_MCU_Rdy = False
    plc.run_scans(2)
    assert plc.M_Ack is True
    assert plc.O_PG11 is False
    assert plc.O_Conv is False

    plc.I_Vac = True
    plc.run_ms(100.0)
    assert plc.M_VacSeen is True
    plc.I_Vac = False

    plc.I_MCU_Rdy = True
    plc.I_Sens2 = False
    plc.run_scans(2)
    assert plc.M_PickDone is True
    assert plc.O_Conv is True
    print("[PASS] 4/6 capacitor edge case (X3 OFF at arrival)")

    # Test 5: vacuum mirror
    plc = FP0HLadderSim()
    plc.run_scans(1)
    plc.I_Vac = True
    plc.run_scans(1)
    assert plc.O_Vac is True
    plc.run_ms(10000.0)
    assert plc.O_Vac is True
    plc.I_Vac = False
    plc.run_scans(1)
    assert plc.O_Vac is False
    print("[PASS] 5/6 vacuum mirror")

    # Test 6: fault/abort + HOME without vacuum grip must NOT latch PickDone
    plc = FP0HLadderSim()
    plc.I_MCU_Rdy = True
    plc.run_scans(2)
    plc.I_Cap = True
    plc.run_scans(1)
    plc.I_Cap = False
    plc.I_Sens2 = True
    plc.run_scans(1)
    plc.wait_until("O_PG11", True, within_ms=200.0)
    plc.I_MCU_Rdy = False
    plc.run_scans(5)
    assert plc.M_Ack is True
    assert plc.M_VacSeen is False
    plc.I_MCU_Rdy = True
    plc.run_scans(10)
    assert plc.M_PickDone is False
    assert plc.M_HoldBoom is True
    assert plc.O_Conv is False
    assert plc.O_SilB is False
    print("[PASS] 6/6 fault/abort + HOME without vacuum holds belt & blocks SilB")

    # Optional cross-check with rungkit if available on PATH
    rungkit = shutil.which("rungkit")
    ladder_dir = Path(__file__).resolve().parents[3] / "Program_Ladder"
    ldt = ladder_dir / "FP0H_Conveyor_Fixed.ldt"
    ldtest = ladder_dir / "FP0H_Conveyor_Fixed.ldtest"
    if rungkit and ldt.is_file() and ldtest.is_file():
        res = subprocess.run([rungkit, "test", str(ldt), str(ldtest)], check=False)
        if res.returncode != 0:
            raise SystemExit(res.returncode)
        print("[PASS] rungkit cross-check")
    else:
        print("[INFO] rungkit not on PATH; skipped rungkit cross-check")


if __name__ == "__main__":
    _run_self_tests()
