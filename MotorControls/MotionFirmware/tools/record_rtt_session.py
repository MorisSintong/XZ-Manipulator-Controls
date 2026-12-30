"""Auto-recording SEGGER RTT session logger for STM32H723 xz_firmware (PC 2).

Creates a timestamped folder under MotorControls/MotionFirmware/logs/rtt_YYYYMMDD_HHMMSS/
and streams `probe-rs attach --chip STM32H723ZETx <elf>` simultaneously to:
  - live console (with local wall-clock timestamp)
  - rtt_raw.log      (every stdout/stderr line with ISO-8601 host timestamp)
  - rtt_events.ndjson (extracted JSON objects from RTT Ch 0 with host_iso/host_epoch_s)
  - session_meta.json (hostname, start/end timestamps, ELF SHA-256, line counts)

Zero third-party dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

FW_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ELF_CANDIDATES = (
    FW_ROOT / "build" / "Release-XZFirmware-Live" / "MotionFirmware.elf",
    FW_ROOT / "build" / "Release-XZFirmware" / "MotionFirmware.elf",
    FW_ROOT / "build" / "Debug-XZFirmware" / "MotionFirmware.elf",
)
DEFAULT_LOGS_DIR = FW_ROOT / "logs"


def _find_default_elf() -> Path | None:
    for candidate in DEFAULT_ELF_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _extract_json_object(line: str) -> dict[str, object] | None:
    start = line.find("{")
    end = line.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        obj = json.loads(line[start : end + 1])
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Auto-record STM32H723 SEGGER RTT session to timestamped log files."
    )
    parser.add_argument(
        "--chip",
        default="STM32H723ZETx",
        help="probe-rs target chip name (default: STM32H723ZETx)",
    )
    parser.add_argument(
        "--elf",
        type=Path,
        default=None,
        help="Path to MotionFirmware.elf (auto-detects Release-XZFirmware-Live by default)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_LOGS_DIR,
        help="Parent directory for rtt_YYYYMMDD_HHMMSS session folders",
    )
    parser.add_argument(
        "--probe",
        default=None,
        help="Optional probe-rs --probe selector (VID:PID[:SERIAL])",
    )
    args = parser.parse_args(argv)

    probe_rs = shutil.which("probe-rs")
    if not probe_rs:
        print("[ERROR] probe-rs not found on PATH.", file=sys.stderr)
        return 1

    elf_path = args.elf if args.elf is not None else _find_default_elf()
    if elf_path is None or not elf_path.is_file():
        print(
            "[ERROR] MotionFirmware.elf not found. Build Release-XZFirmware-Live or pass --elf <path>.",
            file=sys.stderr,
        )
        return 1
    elf_path = elf_path.resolve()

    now_local = datetime.now().astimezone()
    stamp = now_local.strftime("%Y%m%d_%H%M%S")
    session_dir = (args.out_dir / f"rtt_{stamp}").resolve()
    session_dir.mkdir(parents=True, exist_ok=True)

    cmd = [probe_rs, "attach", "--chip", args.chip]
    if args.probe:
        cmd.extend(["--probe", args.probe])
    cmd.append(str(elf_path))

    meta: dict[str, object] = {
        "hostname": socket.gethostname(),
        "started_local_iso": now_local.isoformat(timespec="milliseconds"),
        "started_utc_iso": now_local.astimezone(timezone.utc).isoformat(timespec="milliseconds"),
        "chip": args.chip,
        "elf_path": str(elf_path),
        "elf_sha256": _sha256_file(elf_path),
        "command": cmd,
        "raw_lines": 0,
        "ndjson_events": 0,
        "exit_code": None,
        "ended_local_iso": None,
    }
    meta_path = session_dir / "session_meta.json"
    raw_path = session_dir / "rtt_raw.log"
    ndjson_path = session_dir / "rtt_events.ndjson"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print("=" * 70)
    print("  STM32H723 SEGGER RTT AUTO-RECORDER (xz_firmware)")
    print("=" * 70)
    print(f"  ELF         : {elf_path}")
    print(f"  Session Dir : {session_dir}")
    print("  Press Ctrl+C to stop recording cleanly.")
    print("=" * 70)

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    raw_lines = 0
    ndjson_events = 0
    try:
        with (
            raw_path.open("w", encoding="utf-8", buffering=1) as raw_f,
            ndjson_path.open("w", encoding="utf-8", buffering=1) as ndjson_f,
        ):
            assert proc.stdout is not None
            for line in proc.stdout:
                text = line.rstrip("\r\n")
                ts_now = datetime.now().astimezone()
                iso = ts_now.isoformat(timespec="milliseconds")
                short_ts = ts_now.strftime("%H:%M:%S.%f")[:-3]

                raw_f.write(f"{iso} | {text}\n")
                raw_lines += 1

                obj = _extract_json_object(text)
                if obj is not None:
                    obj["host_iso"] = iso
                    obj["host_epoch_s"] = round(time.time(), 3)
                    ndjson_f.write(json.dumps(obj, separators=(",", ":")) + "\n")
                    ndjson_events += 1

                print(f"[{short_ts}] {text}", flush=True)
    except KeyboardInterrupt:
        print("\n[INFO] Stopping RTT capture (Ctrl+C)...")
        if proc.poll() is None:
            if sys.platform == "win32":
                proc.terminate()
            else:
                proc.send_signal(signal.SIGINT)
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2.0)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        exit_code = proc.returncode
        end_local = datetime.now().astimezone()
        meta["raw_lines"] = raw_lines
        meta["ndjson_events"] = ndjson_events
        meta["exit_code"] = exit_code
        meta["ended_local_iso"] = end_local.isoformat(timespec="milliseconds")
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(
            f"[OK] Saved {raw_lines} raw lines ({ndjson_events} NDJSON events) -> {session_dir}"
        )

    return 0 if exit_code in (0, None) else exit_code


if __name__ == "__main__":
    raise SystemExit(main())
