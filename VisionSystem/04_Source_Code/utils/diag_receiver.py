"""Bounded binary RX/TX/log workers; inference never touches serial or disk I/O."""

import json
import logging
import queue
import sys
import threading
import time
from pathlib import Path

try:
    from motion_diagnostics.commands import (
        control_packet,
        decode_command,
        home_ack_r_neutral_packet,
    )
    from motion_diagnostics.correlation import Correlator
    from motion_diagnostics.csv_io import CsvWriter, record_rows
    from motion_diagnostics.frames import (
        CommandResult,
        HomeResult,
        Status,
        StreamDecoder,
    )
    from motion_diagnostics.status_bits import (
        StatusBits,
        command_succeeded,
        host_ready,
    )
except ModuleNotFoundError:
    _pkg_src = (
        Path(__file__).resolve().parents[3] / "packages" / "motion_diagnostics" / "src"
    )
    if _pkg_src.is_dir() and str(_pkg_src) not in sys.path:
        sys.path.insert(0, str(_pkg_src))
    from motion_diagnostics.commands import (
        control_packet,
        decode_command,
        home_ack_r_neutral_packet,
    )
    from motion_diagnostics.correlation import Correlator
    from motion_diagnostics.csv_io import CsvWriter, record_rows
    from motion_diagnostics.frames import (
        CommandResult,
        HomeResult,
        Status,
        StreamDecoder,
    )
    from motion_diagnostics.status_bits import (
        StatusBits,
        command_succeeded,
        host_ready,
    )

# Firmware State enum value for READY (motion/motion_diagnostics convention)
_FIRMWARE_STATE_READY = 2

# Critical fault bits on COMMAND_RESULT that invalidate readiness (motion blocked / latched fault).
# Ordinary per-object soft-limit rejections carry REJECTED | LIMIT_FAULT (0x8008) and keep READY.
_COMMAND_LATCHING_FAULT_BITS = (
    StatusBits.ABORTED
    | StatusBits.NOT_HOMED
    | StatusBits.DRIVER_FAULT
    | StatusBits.ENCODER_INVALID
    | StatusBits.SAMPLE_OVERRUN
    | StatusBits.STEP_TIMING_FAULT
    | StatusBits.MSCNT_MISMATCH
    | StatusBits.TX_BACKPRESSURE
    | StatusBits.HOME_FAILED
    | StatusBits.CONFIG_INVALID
    | StatusBits.POSITION_UNCERTAIN
    | StatusBits.R_NEUTRAL_REQUIRED
)


class DiagnosticReceiver:
    def __init__(
        self,
        serial,
        csv_path,
        config=None,
        capacity=128,
        timeout=25.0,
        writer_factory=CsvWriter,
    ):
        if capacity < 1 or timeout <= 0:
            raise ValueError("positive bounded queue capacity and timeout required")
        self.serial = serial
        self.config = config or {}
        self.csv_path = Path(csv_path)
        self.correlator = Correlator(timeout=timeout)
        self.decoder = StreamDecoder()
        self.tx = queue.Queue(capacity)
        self.logs = queue.Queue(capacity)
        self.raw_chunks = queue.Queue(max(128, capacity))
        self.stop = threading.Event()
        self._state_lock = threading.Lock()
        self._submit_lock = threading.Lock()
        self.fault = None
        self.ready = False
        self.last_firmware_state: int | None = None
        self.last_homed_mask: int | None = None
        self.last_status_bits: int | None = None
        self._heartbeat_at = 0.0
        self._heartbeat_id = 65534
        self.overflows = 0
        self.sent_failures = 0
        self.admission_failures = 0
        self.writer_factory = writer_factory
        self.threads = [
            threading.Thread(target=self._writer, name="diag-tx", daemon=True),
            threading.Thread(target=self._reader, name="diag-rx", daemon=True),
            threading.Thread(target=self._logger, name="diag-log", daemon=True),
        ]

    def start(self):
        self._heartbeat_at = time.monotonic()
        self._send_heartbeat()
        for thread in self.threads:
            thread.start()
        return self

    def _next_control_id(self) -> int:
        with self._state_lock:
            obj_id = self._heartbeat_id
            self._heartbeat_id = (self._heartbeat_id - 1) % 65536
            return obj_id

    def _send_heartbeat(self):
        return self.submit(control_packet(2, self._next_control_id()), force_control=True)

    def request_status(self) -> bool:
        """Request an immediate STATUS (0x02) snapshot from STM32."""
        return bool(self._send_heartbeat())

    def send_home(self) -> bool:
        """Issue an ordinary RE-HOME / fault-recovery command (0x04) to STM32."""
        ok = bool(self.submit(control_packet(4, self._next_control_id()), force_control=True))
        if ok:
            self._set_ready(False)
        return ok

    def send_home_ack_r_neutral(self) -> bool:
        """Issue an explicit operator-acknowledged HOME (0x04) after manually returning R to neutral."""
        ok = bool(
            self.submit(
                home_ack_r_neutral_packet(self._next_control_id()), force_control=True
            )
        )
        if ok:
            self._set_ready(False)
        return ok

    def send_abort(self) -> bool:
        """Issue a software ABORT command (0x03) to STM32."""
        ok = bool(self.submit(control_packet(3, self._next_control_id()), force_control=True))
        if ok:
            self._set_ready(False)
        return ok

    @property
    def has_inflight_pick(self) -> bool:
        """True while a previously admitted PICK (type 1) is still awaiting COMMAND_RESULT."""
        with self.correlator.lock:
            return any(
                s.command.command_type == 1
                and not s.completed
                and not s.missing
                and s.state in ("pending", "sent")
                for s in self.correlator.sent.values()
            )

    def reject_admission(self, reason):
        self._count("admission_failures")
        logging.getLogger(__name__).warning("UART admission rejected: %s", reason)
        return False

    def _fail(self, reason):
        with self._state_lock:
            if self.fault is None:
                self.fault = str(reason)
            self.ready = False

    def _count(self, name):
        with self._state_lock:
            setattr(self, name, getattr(self, name) + 1)

    def _set_ready(self, value):
        with self._state_lock:
            self.ready = bool(value) and self.fault is None and not self.stop.is_set()

    def submit(self, frame: bytes, force_control=False, **metadata):
        try:
            if not isinstance(frame, bytes):
                raise TypeError("binary runtime accepts bytes only")
            command = decode_command(frame)
        except (ValueError, TypeError) as exc:
            return self.reject_admission(exc)
        # Control traffic is allowed before READY; it does not clear a fault.
        if force_control and command.command_type == 1:
            return self.reject_admission("pick cannot bypass readiness")
        with self._submit_lock:
            if (
                self.stop.is_set()
                or self.fault
                or (command.command_type == 1 and not self.ready)
            ):
                return self.reject_admission(self.fault or "serial session is not ready")
            sent = None
            try:
                sent = self.correlator.register(command, **metadata)
                self.tx.put_nowait((frame, sent.host_send_seq))
                return True
            except queue.Full:
                if sent is not None:
                    self.correlator.mark_sent(sent.host_send_seq, False)
                self._count("overflows")
                self._count("admission_failures")
                self._fail("TX queue overflow")
            except ValueError as exc:
                self.reject_admission(exc)
                if "exhausted" in str(exc):
                    self._fail(exc)
                return False
        return False

    def _writer(self):
        while not self.stop.is_set():
            try:
                frame, seq = self.tx.get(timeout=0.05)
            except queue.Empty:
                continue
            try:
                with self._submit_lock:
                    with self.correlator.lock:
                        belongs_to_session = seq in self.correlator.sent
                    if self.stop.is_set() or not belongs_to_session or self.fault:
                        self.correlator.mark_sent(seq, False)
                        continue
                if self.stop.is_set():
                    self.correlator.mark_sent(seq, False)
                    continue
                if self.serial.write(frame) != len(frame):
                    raise OSError("short serial write; execution uncertain")
                if not self.correlator.mark_sent(seq):
                    self._fail("session reset during write; execution uncertain")
            except Exception as exc:  # noqa: BLE001 - worker boundary must publish every failure
                self.correlator.mark_sent(seq, False)
                self._count("sent_failures")
                self._fail(exc)
            finally:
                self.tx.task_done()
        while True:
            try:
                _, seq = self.tx.get_nowait()
                self.correlator.mark_sent(seq, False)
                self.tx.task_done()
            except queue.Empty:
                break

    def _reader(self):
        try:
            while not self.stop.is_set():
                data = self.serial.read(512)
                self.correlator.expire()
                if (
                    not self.stop.is_set()
                    and not self.ready
                    and not self.fault
                    and time.monotonic() - self._heartbeat_at > 1
                ):
                    self._send_heartbeat()
                    self._heartbeat_at = time.monotonic()
                if not data:
                    time.sleep(0.001)
                    continue
                try:
                    self.raw_chunks.put_nowait(data)
                except queue.Full:
                    self._count("overflows")
                    self._fail("raw logging queue overflow")
                for record in self.decoder.feed(data):
                    try:
                        self.logs.put_nowait(record)
                    except queue.Full:
                        self._count("overflows")
                        self._fail(
                            "log queue overflow: accepted evidence may be missing"
                        )
        except Exception as exc:  # noqa: BLE001 - worker boundary must publish every failure
            if not self.stop.is_set():
                self._fail(exc)

    def _drain_raw(self, raw):
        while True:
            try:
                raw.write(self.raw_chunks.get_nowait())
                self.raw_chunks.task_done()
            except queue.Empty:
                break
        raw.flush()

    def _process_record(self, writer, record):
        # RX can precede write() returning. Resolve send state off inference.
        deadline = time.monotonic() + 0.5
        pending = False
        while not self.stop.is_set():
            with self.correlator.lock:
                pending = any(
                    s.command.obj_id == record.header.obj_id and s.state == "pending"
                    for s in self.correlator.sent.values()
                )
            if not pending or time.monotonic() >= deadline:
                break
            time.sleep(0.001)
        context = self.correlator.match(record)
        if pending:
            self._fail("reply arrived but serial write state unresolved")
        if context["match_status"] == "unmatched" and self.correlator.counts["reset"]:
            self._set_ready(False)
        with self._state_lock:
            self.last_status_bits = record.header.status_bits
        if isinstance(record, CommandResult):
            bits = record.header.status_bits
            is_latching = bool(bits & _COMMAND_LATCHING_FAULT_BITS) or (
                bool(bits & StatusBits.LIMIT_FAULT)
                and not bool(bits & StatusBits.REJECTED)
            )
            if is_latching:
                self._set_ready(False)
        elif isinstance(record, Status):
            with self._state_lock:
                self.last_firmware_state = record.status.state
                self.last_homed_mask = record.status.homed_mask
            healthy = (
                record.status.state == _FIRMWARE_STATE_READY
                and host_ready(record.status.homed_mask, record.header.status_bits)
            )
            if not healthy:
                self._set_ready(False)
            elif context["match_status"] == "matched":
                self._set_ready(True)
        elif isinstance(record, HomeResult):
            healthy = command_succeeded(record.header.status_bits) and all(
                axis.result == 1 for axis in record.axes
            )
            with self._state_lock:
                self.last_homed_mask = 3 if healthy else 0
                self.last_firmware_state = _FIRMWARE_STATE_READY if healthy else 5
            if not healthy:
                self._set_ready(False)
            elif context["match_status"] in ("matched", "unsolicited"):
                self._set_ready(True)
        writer.write(record_rows(record, context, self.config))
        self.logs.task_done()

    def _logger(self):
        try:
            self.csv_path.parent.mkdir(parents=True, exist_ok=True)
            with (
                self.writer_factory(self.csv_path) as writer,
                self.csv_path.with_suffix(".bin").open("wb") as raw,
            ):
                while (
                    not self.stop.is_set()
                    or not self.logs.empty()
                    or not self.raw_chunks.empty()
                    or any(t.is_alive() for t in self.threads[:2])
                ):
                    self._drain_raw(raw)
                    try:
                        record = self.logs.get(timeout=0.05)
                    except queue.Empty:
                        continue
                    self._process_record(writer, record)
                # Reader and writer have exited: flush anything queued after the last check.
                while True:
                    try:
                        record = self.logs.get_nowait()
                    except queue.Empty:
                        break
                    self._process_record(writer, record)
                self._drain_raw(raw)
        except Exception as exc:  # noqa: BLE001 - worker boundary must publish every failure
            self._fail(exc)

    def _cancel_serial_io(self):
        for name in ("cancel_read", "cancel_write"):
            cancel = getattr(self.serial, name, None)
            if cancel:
                try:
                    cancel()
                except (OSError, RuntimeError) as exc:
                    self._fail(f"serial cancellation failed: {exc}")

    def close(self, timeout=1.0):
        deadline = time.monotonic() + timeout
        with self._submit_lock:
            self.ready = False
            self.stop.set()
        self._cancel_serial_io()
        for thread in self.threads:
            remaining = max(0.0, deadline - time.monotonic())
            thread.join(min(0.05, remaining))
            if thread.is_alive() and time.monotonic() < deadline:
                # Re-cancel once if worker entered serial I/O just before stop took effect
                self._cancel_serial_io()
                thread.join(max(0.0, deadline - time.monotonic()))
        if any(t.is_alive() for t in self.threads):
            self._fail("shutdown timeout: I/O worker did not terminate")
        self.correlator.expire(float("inf"))
        try:
            self.csv_path.with_suffix(".health.json").write_text(
                json.dumps(self.health, indent=2), encoding="utf-8"
            )
        except OSError as exc:
            self._fail(exc)

    @property
    def health(self):
        with self._state_lock:
            fw_state = self.last_firmware_state
            homed_mask = self.last_homed_mask
            status_bits = self.last_status_bits
        return {
            "ready": self.ready,
            "fault": self.fault,
            "inflight_pick": self.has_inflight_pick,
            "firmware_state": fw_state,
            "homed_mask": homed_mask,
            "status_bits": status_bits,
            "queue_overflows": self.overflows,
            "send_failures": self.sent_failures,
            "admission_failures": self.admission_failures,
            "decoder_errors": self.decoder.errors,
            "record_gaps": self.decoder.record_gaps,
            **self.correlator.counts,
        }
