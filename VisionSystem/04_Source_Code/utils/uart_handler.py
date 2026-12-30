"""Binary STM32 transport with one asynchronous serial owner."""

import struct
import time
import uuid
from pathlib import Path

import serial
import serial.tools.list_ports

from .diag_receiver import DiagnosticReceiver
from .vision_command import encode_runtime_detection_packet


def cari_port_esp32() -> str | None:
    """Legacy name retained; prefer an explicit STM32 VCOM port."""
    ports = list(serial.tools.list_ports.comports())
    return ports[0].device if len(ports) == 1 else None


class KoneksiUART:
    def __init__(
        self,
        port="AUTO",
        baudrate=115200,
        cooldown_sec=0.5,
        csv_path=None,
        config=None,
        timeout=25.0,
    ):
        self.port_requested = port
        self.port = port
        self.baudrate = baudrate
        self.cooldown_sec = cooldown_sec
        self.waktu_kirim_terakhir = 0.0
        self.pesan_terakhir = b""
        self.csv_path = csv_path or Path("results") / f"vision_diag_{uuid.uuid4()}.csv"
        self.config = config
        self.timeout = timeout
        self.ser = None
        self.receiver = None
        self._connect()

    def _connect(self):
        self.tutup()
        target = (
            cari_port_esp32()
            if self.port_requested.upper() == "AUTO"
            else self.port_requested
        )
        if not target:
            print("[UART] Specify an unambiguous STM32 port; simulation only.")
            return
        self.port = target
        try:
            if "://" in target:
                # Virtual UART / SIL transport (e.g. socket://127.0.0.1:7777).
                self.ser = serial.serial_for_url(
                    target,
                    baudrate=self.baudrate,
                    timeout=0.05,
                    write_timeout=0.2,
                )
            else:
                self.ser = serial.Serial()
                self.ser.port = target
                self.ser.baudrate = self.baudrate
                self.ser.timeout = 0.05
                self.ser.inter_byte_timeout = 0.005
                self.ser.write_timeout = 0.2
                self.ser.dtr = False
                self.ser.rts = False
                self.ser.open()
            self.receiver = DiagnosticReceiver(
                self.ser, self.csv_path, self.config, timeout=self.timeout
            ).start()
            print(
                f"[UART] Binary diagnostics connected: {target}; awaiting READY heartbeat."
            )
        except (OSError, ValueError, RuntimeError) as exc:
            self.tutup()
            print(f"[UART] Simulation only: {exc}")

    @property
    def is_connected(self):
        return self.ser is not None and self.ser.is_open

    def kirim(self, pesan: bytes, force=False):
        """Return queue admission, not proof of firmware completion or write success."""
        if not isinstance(pesan, bytes):
            raise TypeError("kirim requires the original binary bytes")
        now = time.monotonic()
        if (
            not force
            and now - self.waktu_kirim_terakhir < self.cooldown_sec
            and pesan == self.pesan_terakhir
        ):
            return False

        if self.is_connected and self.receiver and self.receiver.submit(pesan):
            self.waktu_kirim_terakhir = now
            self.pesan_terakhir = pesan
            return True
        return False

    def kirim_deteksi(
        self,
        obj_id,
        class_id,
        x_mm,
        y_mm,
        angle_deg,
        servo_correction_deg,
        force=False,
        size_bucket=0,
    ):
        """Build the signed, normalized runtime command; reject bad model outputs."""
        try:
            packet = encode_runtime_detection_packet(
                obj_id,
                class_id,
                x_mm,
                y_mm,
                angle_deg,
                servo_correction_deg,
                size_bucket=size_bucket,
            )
        except (ValueError, TypeError, OverflowError, struct.error) as exc:
            if self.receiver:
                self.receiver.reject_admission(exc)
            else:
                print(f"[UART] Admission rejected: {exc}")
            return False
        return self.kirim(packet, force=force)

    def kirim_home(self) -> bool:
        """Issue a RE-HOME / fault-recovery command (0x04) to STM32."""
        return bool(self.is_connected and self.receiver and self.receiver.send_home())

    def kirim_home_ack_r_neutral(self) -> bool:
        """Issue operator-acknowledged HOME (0x04) after manually resetting R-axis to neutral."""
        return bool(
            self.is_connected
            and self.receiver
            and self.receiver.send_home_ack_r_neutral()
        )

    def kirim_abort(self) -> bool:
        """Issue a software ABORT command (0x03) to STM32."""
        return bool(self.is_connected and self.receiver and self.receiver.send_abort())

    def kirim_status(self) -> bool:
        """Request a STATUS (0x02) snapshot from STM32."""
        return bool(
            self.is_connected and self.receiver and self.receiver.request_status()
        )

    @property
    def has_inflight_pick(self) -> bool:
        return bool(self.receiver and self.receiver.has_inflight_pick)

    @property
    def diagnostic_health(self):
        return (
            self.receiver.health
            if self.receiver
            else {"ready": False, "fault": "disconnected"}
        )

    @property
    def is_ready(self) -> bool:
        health = self.diagnostic_health
        return bool(health.get("ready") and not health.get("fault"))

    def tutup(self):
        if self.receiver:
            self.receiver.close()
            self.receiver = None
        if self.ser:
            self.ser.close()
            self.ser = None
