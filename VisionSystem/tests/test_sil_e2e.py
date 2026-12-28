"""End-to-end Software-in-the-Loop (SIL) tests: real VisionSystem <-> real C11 xz_core.

Compiles `xz_firmware_sim` (linking the production C11 xz_protocol, xz_sequencer,
xz_kinematics, xz_safety_io, xz_watchdog, and xz_config) once per session, connects
the real `KoneksiUART` + `DiagnosticReceiver` over `socket://127.0.0.1:<port>`, and
verifies full binary UART framing, homing, pick-and-place, XSafetyGuard, PLC
timeout, R_NEUTRAL_REQUIRED recovery, and dropped-byte parser resync.
"""

from __future__ import annotations

import contextlib
import csv
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
XZ_TESTS_DIR = REPO_ROOT / "MotorControls" / "MotionFirmware" / "Apps" / "xz_firmware" / "tests"
VISION_SRC = REPO_ROOT / "VisionSystem" / "04_Source_Code"
DIAG_PKG_SRC = REPO_ROOT / "packages" / "motion_diagnostics" / "src"

for _p in (str(VISION_SRC), str(DIAG_PKG_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from motion_diagnostics.status_bits import StatusBits, command_succeeded
from utils.conveyor_tracker import ConveyorTracker
from utils.uart_handler import KoneksiUART
from utils.uart_protocol import XSafetyGuard


def _wait_until(predicate, timeout_s: float = 8.0, poll_s: float = 0.02) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(poll_s)
    return bool(predicate())


@pytest.fixture(scope="module")
def sil_binary(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Compile the native C11 xz_firmware_sim binary once per test module."""
    cmake = shutil.which("cmake")
    ninja = shutil.which("ninja")
    compiler = shutil.which("clang") or shutil.which("gcc")
    if not (cmake and ninja and compiler):
        pytest.skip("cmake/ninja/C compiler not available on PATH for C11 SIL build")
    assert cmake is not None and ninja is not None and compiler is not None

    build_dir = tmp_path_factory.mktemp("xz_sil_build")
    try:
        subprocess.run(
            [
                cmake,
                "-S",
                str(XZ_TESTS_DIR),
                "-B",
                str(build_dir),
                "-G",
                "Ninja",
                f"-DCMAKE_C_COMPILER={compiler}",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [cmake, "--build", str(build_dir), "--target", "xz_firmware_sim"],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        pytest.fail(f"SIL build failed:\n{exc.stdout}\n{exc.stderr}")
    exe_name = "xz_firmware_sim.exe" if os.name == "nt" else "xz_firmware_sim"
    binary = build_dir / exe_name
    assert binary.is_file(), f"Expected SIL binary at {binary}"
    return binary


@contextlib.contextmanager
def run_sil_server(binary: Path, *extra_args: str):
    """Launch xz_firmware_sim on an ephemeral localhost TCP port and yield socket:// URL."""
    cmd = [str(binary), "--port", "0", "--speed-scale", "15.0", "--quiet", *extra_args]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    try:
        assert proc.stdout is not None
        line = proc.stdout.readline().strip()
        if not line.startswith("SIL_READY port="):
            stderr_out = proc.stderr.read() if proc.stderr else ""
            raise RuntimeError(f"SIL failed to start: stdout={line!r}, stderr={stderr_out!r}")
        port = int(line.split("=", 1)[1])
        yield f"socket://127.0.0.1:{port}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3.0)


def _csv_rows(csv_path: Path, record_type: int, obj_id: int | None = None) -> list[dict[str, str]]:
    if not csv_path.is_file():
        return []
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows: list[dict[str, str]] = []
        for row in csv.DictReader(fh):
            if row.get("record_type") != str(record_type):
                continue
            if obj_id is not None and row.get("obj_id") != str(obj_id):
                continue
            rows.append(row)
        return rows


def _command_results(csv_path: Path, obj_id: int | None = None) -> list[int]:
    """Return status_bits for all logged COMMAND_RESULT (0x81) rows matching obj_id."""
    return [int(r["status_bits"]) for r in _csv_rows(csv_path, 0x81, obj_id) if r.get("status_bits")]


def _home_results(csv_path: Path) -> list[int]:
    """Return status_bits for all logged HOME_RESULT (0x82) rows."""
    return [int(r["status_bits"]) for r in _csv_rows(csv_path, 0x82) if r.get("status_bits")]


def test_sil_boot_unhomed_home_to_ready(sil_binary: Path, tmp_path: Path):
    """Real KoneksiUART boots UNHOMED (not ready), sends HOME, transitions to READY, writes CSV."""
    csv_path = tmp_path / "stm32_diag.csv"
    with run_sil_server(sil_binary) as url:
        uart = KoneksiUART(port=url, csv_path=csv_path, timeout=10.0)
        try:
            assert uart.is_connected
            assert uart.receiver is not None
            # Wait for initial startup STATUS heartbeat to arrive (UNHOMED -> not ready)
            assert _wait_until(
                lambda: uart.receiver is not None and uart.receiver.last_status_bits is not None,
                timeout_s=4.0,
            )
            assert uart.receiver.last_status_bits is not None
            assert not uart.is_ready
            assert (uart.receiver.last_status_bits & int(StatusBits.NOT_HOMED)) != 0

            # Issue real binary HOME command and wait for HOME_RESULT + READY
            assert uart.kirim_home()
            assert _wait_until(
                lambda: uart.is_ready and len(_home_results(csv_path)) >= 1,
                timeout_s=6.0,
            )
            homes = _home_results(csv_path)
            assert command_succeeded(homes[-1])
        finally:
            uart.tutup()

    # Verify diagnostic CSV actually logged records
    assert csv_path.is_file()
    with csv_path.open("r", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert len(rows) >= 3  # header + STATUS + HOME_RESULT


def test_sil_tracker_to_firmware_pick_and_place_all_classes(sil_binary: Path, tmp_path: Path):
    """End-to-end ConveyorTracker + XSafetyGuard -> binary UART -> C11 xz_sequencer for classes 0, 1, 2."""
    csv_path = tmp_path / "stm32_diag.csv"
    guard = XSafetyGuard(
        belt_x_min_mm=0.0,
        belt_x_max_mm=190.0,
        belt_margin_mm=5.0,
        x_offset_mm=15.0,
    )
    tracker = ConveyorTracker(
        inspection_line_y=0.5,
        flow_dir="down",
    )

    test_cases = [
        # (grid_x_mm, raw_cls, angle_deg, corr_deg, expected_wire_cls)
        (100.0, 1, 2.0, 0.0, 1),      # GOOD (PASS, 0 deg rotation)
        (80.0, 2, 180.0, 180.0, 2),   # REVERSED (180 deg rotation + unwind)
        (120.0, 0, 45.0, 0.0, 0),     # NON_ELCO (reject bin, no rotation)
    ]

    with run_sil_server(sil_binary, "--auto-home", "--auto-plc-ms", "20") as url:
        uart = KoneksiUART(port=url, csv_path=csv_path, timeout=10.0)
        try:
            assert _wait_until(lambda: uart.is_ready, timeout_s=4.0)

            for idx, (grid_x, raw_cls, ang, corr, exp_cls) in enumerate(test_cases, start=1):
                tracker.reset()
                decision = guard.evaluate(grid_x)
                assert decision.allowed and decision.x_machine_mm is not None

                # Move synthetic object across the inspection line y=200 (from y=160 to y=240)
                triggered = []
                for cy in (160, 180, 195, 210, 230):
                    det = {
                        "bbox": (180, cy - 20, 220, cy + 20),
                        "class_id": raw_cls,
                        "class_name": "cap",
                        "angle": ang,
                        "deviation": 0.0 if raw_cls != 2 else 180.0,
                        "servo_correction": corr,
                        "uart_msg": "",
                    }
                    triggered = tracker.update([det], frame_height=400)
                    if triggered:
                        break
                assert len(triggered) == 1
                item = triggered[0]
                assert item["class_id"] == exp_cls

                obj_id = 100 + idx
                assert uart.kirim_deteksi(
                    obj_id=obj_id,
                    class_id=item["class_id"],
                    x_mm=decision.x_machine_mm,
                    y_mm=50.0,
                    angle_deg=item["angle"],
                    servo_correction_deg=item["servo_correction"],
                    force=True,
                )
                assert _wait_until(
                    lambda oid=obj_id: len(_command_results(csv_path, oid)) >= 1
                    and not uart.has_inflight_pick,
                    timeout_s=8.0,
                )
                bits = _command_results(csv_path, obj_id)[-1]
                assert command_succeeded(bits), f"PICK obj={obj_id} failed: {bits:#x}"
        finally:
            uart.tutup()


def test_sil_out_of_bounds_x_rejected_by_guard_and_firmware(sil_binary: Path, tmp_path: Path):
    """213.6 mm is blocked by XSafetyGuard on host AND rejected by C11 firmware if sent unguarded."""
    guard = XSafetyGuard(
        belt_x_min_mm=0.0,
        belt_x_max_mm=220.0,
        belt_margin_mm=0.0,
        x_offset_mm=0.0,
    )
    assert guard.evaluate(213.5).allowed
    assert not guard.evaluate(213.6).allowed

    csv_path = tmp_path / "stm32_diag.csv"
    with run_sil_server(sil_binary, "--auto-home") as url:
        uart = KoneksiUART(port=url, csv_path=csv_path, timeout=10.0)
        try:
            assert _wait_until(lambda: uart.is_ready, timeout_s=4.0)
            # Bypass host guard to verify C11 firmware rejects 213.6 mm cleanly without losing READY
            assert uart.kirim_deteksi(
                obj_id=201,
                class_id=1,
                x_mm=213.6,
                y_mm=0.0,
                angle_deg=0.0,
                servo_correction_deg=0.0,
                force=True,
            )
            assert _wait_until(lambda: len(_command_results(csv_path, 201)) >= 1, timeout_s=4.0)
            bits = _command_results(csv_path, 201)[-1]
            assert (bits & int(StatusBits.REJECTED)) != 0
            assert not command_succeeded(bits)
            # Ordinary per-object rejection must keep the session ready for valid picks
            assert uart.is_ready
        finally:
            uart.tutup()


def test_sil_plc_trigger_timeout_cancels_and_recovers(sil_binary: Path, tmp_path: Path):
    """Missing PLC PG11 edge cancels WAIT_PLC cleanly and returns firmware to READY."""
    csv_path = tmp_path / "stm32_diag.csv"
    with run_sil_server(
        sil_binary,
        "--auto-home",
        "--plc-timeout",
        "--plc-trigger-timeout-ms",
        "350",
    ) as url:
        uart = KoneksiUART(port=url, csv_path=csv_path, timeout=10.0)
        try:
            assert _wait_until(lambda: uart.is_ready, timeout_s=4.0)
            assert uart.kirim_deteksi(
                obj_id=301,
                class_id=1,
                x_mm=100.0,
                y_mm=0.0,
                angle_deg=0.0,
                servo_correction_deg=0.0,
                force=True,
            )
            assert _wait_until(lambda: len(_command_results(csv_path, 301)) >= 1, timeout_s=5.0)
            bits = _command_results(csv_path, 301)[-1]
            assert (bits & int(StatusBits.CANCELLED)) != 0
            assert not command_succeeded(bits)
            # After returning to standby, STATUS confirms READY
            assert uart.kirim_status()
            assert _wait_until(lambda: uart.is_ready, timeout_s=4.0)
        finally:
            uart.tutup()


def test_sil_r_neutral_fault_and_ack_recovery(sil_binary: Path, tmp_path: Path):
    """Mid-rotation R fault sets R_NEUTRAL_REQUIRED, drops host ready, rejects plain HOME, recovers on RN/OK HOME."""
    csv_path = tmp_path / "stm32_diag.csv"
    with run_sil_server(
        sil_binary,
        "--auto-home",
        "--auto-plc-ms",
        "20",
        "--inject-r-fault",
    ) as url:
        uart = KoneksiUART(port=url, csv_path=csv_path, timeout=10.0)
        try:
            assert _wait_until(lambda: uart.is_ready, timeout_s=4.0)
            # Send a REVERSED (180 deg) PICK so R rotates and hits injected fault
            assert uart.kirim_deteksi(
                obj_id=401,
                class_id=2,
                x_mm=100.0,
                y_mm=0.0,
                angle_deg=180.0,
                servo_correction_deg=180.0,
                force=True,
            )
            assert _wait_until(lambda: len(_command_results(csv_path, 401)) >= 1, timeout_s=6.0)
            bits = _command_results(csv_path, 401)[-1]
            assert (bits & int(StatusBits.R_NEUTRAL_REQUIRED)) != 0
            # Host must immediately clear readiness on R_NEUTRAL_REQUIRED COMMAND_RESULT
            assert _wait_until(lambda: not uart.is_ready, timeout_s=2.0)

            # Wait >50 ms so the simulated transient R driver fault pin clears;
            # only latched R_NEUTRAL_REQUIRED remains to block plain HOME.
            time.sleep(0.1)
            rejected_mask = int(StatusBits.REJECTED | StatusBits.R_NEUTRAL_REQUIRED)
            assert uart.kirim_home()
            assert _wait_until(
                lambda: any(
                    (int(r["status_bits"]) & rejected_mask) == rejected_mask
                    for r in _csv_rows(csv_path, 0x83)
                    if r.get("status_bits")
                ),
                timeout_s=4.0,
            )
            assert len(_home_results(csv_path)) == 0
            assert not uart.is_ready

            # Explicit R-neutral acknowledged HOME ('RN'/'OK') must recover to READY
            assert uart.kirim_home_ack_r_neutral()
            assert _wait_until(
                lambda: uart.is_ready and len(_home_results(csv_path)) >= 1,
                timeout_s=6.0,
            )

            # Subsequent PICK succeeds end-to-end
            assert uart.kirim_deteksi(
                obj_id=402,
                class_id=1,
                x_mm=100.0,
                y_mm=0.0,
                angle_deg=0.0,
                servo_correction_deg=0.0,
                force=True,
            )
            assert _wait_until(lambda: len(_command_results(csv_path, 402)) >= 1, timeout_s=6.0)
            assert command_succeeded(_command_results(csv_path, 402)[-1])
        finally:
            uart.tutup()


def test_sil_dropped_rx_byte_resyncs_cleanly(sil_binary: Path, tmp_path: Path):
    """Dropping a byte mid-frame triggers 20 ms parser timeout/resync; subsequent PICK succeeds."""
    csv_path = tmp_path / "stm32_diag.csv"
    # Byte #5 is inside the first startup STATUS heartbeat; next heartbeat/command must resync cleanly.
    with run_sil_server(
        sil_binary,
        "--auto-home",
        "--auto-plc-ms",
        "20",
        "--drop-rx-byte",
        "5",
    ) as url:
        uart = KoneksiUART(port=url, csv_path=csv_path, timeout=10.0)
        try:
            # First startup STATUS loses byte #5, so 1 s heartbeat retry resyncs and brings session READY
            assert _wait_until(lambda: uart.is_ready, timeout_s=6.0)
            assert uart.kirim_deteksi(
                obj_id=501,
                class_id=1,
                x_mm=100.0,
                y_mm=0.0,
                angle_deg=0.0,
                servo_correction_deg=0.0,
                force=True,
            )
            assert _wait_until(lambda: len(_command_results(csv_path, 501)) >= 1, timeout_s=6.0)
            assert command_succeeded(_command_results(csv_path, 501)[-1])
        finally:
            uart.tutup()
