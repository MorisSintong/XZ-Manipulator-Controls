"""
Abstraksi Sumber Kamera: OpenCV (Webcam/USB/RTSP/Video) & Hikrobot MVS SDK
Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas
Husein Alhamid (4212301035)

Mendukung:
  1. OpenCVCameraSource     : cv2.VideoCapture standar (webcam, USB, RTSP, video)
  2. HikrobotMVSCameraSource: Kamera industri Hikrobot USB3 / GigE (mis. MV-CE050-30UC)
                              melalui official Hikrobot MVS Python bindings (MvImport).
"""

from __future__ import annotations

import argparse
import atexit
import ctypes
import importlib
import json
import logging
import math
import os
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

logger = logging.getLogger(__name__)
_SDK_LOCK = threading.Lock()
_INITIALIZED_SDKS: set[Any] = set()
_atexit_registered = False
_MV_E_NODATA = 0x80000007

_GRAB_STRATEGIES: dict[str, tuple[str, int]] = {
    "one_by_one": ("MV_GrabStrategy_OneByOne", 0),
    "latest": ("MV_GrabStrategy_LatestImagesOnly", 1),
    "latest_only": ("MV_GrabStrategy_LatestImagesOnly", 1),
    "latest_images": ("MV_GrabStrategy_LatestImages", 2),
    "upcoming": ("MV_GrabStrategy_UpcomingImage", 3),
}

_WB_AUTO_MODES: dict[str, tuple[str, int]] = {
    "off": ("Off", 0),
    "continuous": ("Continuous", 1),
    "once": ("Once", 2),
}


@dataclass(frozen=True)
class HikrobotDeviceInfo:
    """Metadata perangkat kamera Hikrobot yang terdeteksi oleh MVS SDK."""

    index: int
    transport: str
    model_name: str
    serial_number: str
    user_defined_name: str = ""


@dataclass(frozen=True)
class FrameMetadata:
    """Metadata hardware frame dari MVS SDK untuk sinkronisasi konveyor & deteksi drop."""

    frame_num: int
    dev_timestamp: int
    host_timestamp_ms: int
    lost_packets: int
    width: int
    height: int
    pixel_type: int
    dropped_frames: int = 0


def _decode_c_char_array(raw_bytes: Any) -> str:
    """Decode fixed-length ctypes c_ubyte/c_char array to clean string."""
    raw = bytes(raw_bytes).split(b"\x00", 1)[0]
    return raw.decode("utf-8", errors="ignore").strip()


def resolve_mvs_import_dir(sdk_path: str | None = None) -> Path:
    """
    Cari direktori `MvImport` milik Hikrobot MVS SDK secara portabel.

    Urutan pencarian:
      1. Parameter `sdk_path` (bisa langsung folder MvImport atau root MVS)
      2. Environment variable `MVCAM_SDK_PATH`
      3. Lokasi instalasi standar Windows & Linux
    """
    candidates: list[Path] = []

    if sdk_path:
        p = Path(sdk_path)
        candidates.extend(
            [
                p,
                p / "MvImport",
                p / "Development" / "Samples" / "Python" / "MvImport",
                p / "Samples" / "64" / "Python" / "MvImport",
            ]
        )

    env_sdk = os.environ.get("MVCAM_SDK_PATH")
    if env_sdk:
        p = Path(env_sdk)
        candidates.extend(
            [
                p,
                p / "MvImport",
                p / "Development" / "Samples" / "Python" / "MvImport",
                p / "Samples" / "64" / "Python" / "MvImport",
            ]
        )

    if sys.platform.startswith("win"):
        for root in (
            Path(r"C:\Program Files (x86)\MVS"),
            Path(r"C:\Program Files\MVS"),
        ):
            candidates.append(root / "Development" / "Samples" / "Python" / "MvImport")
    else:
        candidates.extend(
            [
                Path("/opt/MVS/Samples/64/Python/MvImport"),
                Path("/opt/MVS/Samples/aarch64/Python/MvImport"),
            ]
        )

    for cand in candidates:
        if (cand / "MvCameraControl_class.py").is_file():
            return cand

    searched = ", ".join(str(c) for c in candidates[:6])
    raise RuntimeError(
        "Hikrobot MVS SDK (MvImport / MvCameraControl_class.py) tidak ditemukan. "
        "Pastikan Hikrobot MVS sudah terinstall atau set MVCAM_SDK_PATH / --sdk-path. "
        f"Lokasi yang dicek antara lain: {searched}"
    )


def _configure_mvs_runtime_env(
    mv_import_dir: Path, sdk_path: str | None = None
) -> None:
    """Siapkan pencarian DLL/SO runtime MVS untuk instalasi custom --sdk-path."""
    roots: list[Path] = []
    if sdk_path:
        roots.append(Path(sdk_path))
    roots.extend([mv_import_dir, *mv_import_dir.parents[:4]])

    if sys.platform.startswith("win"):
        sub_dirs = (
            Path("Runtime") / "Win64_x64",
            Path("Runtime") / "Win32_i86",
            Path("."),
        )
        current_path = os.environ.get("PATH", "")
        path_entries = {p.lower() for p in current_path.split(os.pathsep) if p}
        for root in roots:
            for sub in sub_dirs:
                cand = root / sub
                if (cand / "MvCameraControl.dll").is_file():
                    cand_str = str(cand)
                    if cand_str.lower() not in path_entries:
                        os.environ["PATH"] = (
                            f"{cand_str}{os.pathsep}{current_path}"
                            if current_path
                            else cand_str
                        )
                    return
    elif not os.environ.get("MVCAM_COMMON_RUNENV"):
        for root in roots:
            lib_dir = root / "lib"
            if (lib_dir / "64" / "libMvCameraControl.so").is_file() or (
                lib_dir / "aarch64" / "libMvCameraControl.so"
            ).is_file():
                os.environ["MVCAM_COMMON_RUNENV"] = str(lib_dir)
                return


def _load_mvs_modules(sdk_path: str | None = None) -> dict[str, Any]:
    """Muat modul MvImport dari MVS SDK (atau mock yang sudah terpasang)."""
    if "MvCameraControl_class" not in sys.modules:
        mv_import_dir = resolve_mvs_import_dir(sdk_path)
        _configure_mvs_runtime_env(mv_import_dir, sdk_path=sdk_path)
        mv_str = str(mv_import_dir)
        if mv_str not in sys.path:
            sys.path.insert(0, mv_str)

    cam_cls_mod = importlib.import_module("MvCameraControl_class")
    params_const = importlib.import_module("CameraParams_const")
    params_header = importlib.import_module("CameraParams_header")
    pixel_header = importlib.import_module("PixelType_header")

    return {
        "MvCamera": cam_cls_mod.MvCamera,
        "const": params_const,
        "header": params_header,
        "pixel": pixel_header,
    }


def _extract_device_info(
    index: int, st_dev_info: Any, const_mod: Any
) -> HikrobotDeviceInfo:
    """Ekstrak informasi model & serial number dari struct MV_CC_DEVICE_INFO."""
    gige_flag = getattr(const_mod, "MV_GIGE_DEVICE", 0x00000001)
    usb_flag = getattr(const_mod, "MV_USB_DEVICE", 0x00000004)

    if st_dev_info.nTLayerType == gige_flag:
        info = st_dev_info.SpecialInfo.stGigEInfo
        return HikrobotDeviceInfo(
            index=index,
            transport="GigE",
            model_name=_decode_c_char_array(info.chModelName),
            serial_number=_decode_c_char_array(info.chSerialNumber),
            user_defined_name=_decode_c_char_array(
                getattr(info, "chUserDefinedName", b"")
            ),
        )

    if st_dev_info.nTLayerType == usb_flag:
        info = st_dev_info.SpecialInfo.stUsb3VInfo
        return HikrobotDeviceInfo(
            index=index,
            transport="USB3",
            model_name=_decode_c_char_array(info.chModelName),
            serial_number=_decode_c_char_array(info.chSerialNumber),
            user_defined_name=_decode_c_char_array(
                getattr(info, "chUserDefinedName", b"")
            ),
        )

    return HikrobotDeviceInfo(
        index=index,
        transport=f"0x{st_dev_info.nTLayerType:X}",
        model_name="Unknown",
        serial_number="",
    )


def _finalize_all_sdks() -> None:
    """Finalisasi semua runtime MVS SDK v4.x sekali saat proses berakhir."""
    with _SDK_LOCK:
        sdks = list(_INITIALIZED_SDKS)
        _INITIALIZED_SDKS.clear()
    for mv_camera_cls in sdks:
        if hasattr(mv_camera_cls, "MV_CC_Finalize"):
            try:
                ret = mv_camera_cls.MV_CC_Finalize()
            except (RuntimeError, OSError, ctypes.ArgumentError) as exc:
                logger.warning("MV_CC_Finalize gagal dengan exception: %s", exc)
                continue
            if ret not in (0, None):
                logger.warning(
                    "MV_CC_Finalize mengembalikan kode non-zero: 0x%08X",
                    ret & 0xFFFFFFFF,
                )


def _ensure_sdk_initialized(mv_camera_cls: Any) -> None:
    """
    Inisialisasi runtime MVS SDK v4.3+ sekali per proses.

    Dokumentasi resmi MVS v4.3+ mensyaratkan MV_CC_Initialize() dan
    MV_CC_Finalize() masing-masing dipanggil satu kali per proses.
    """
    global _atexit_registered
    with _SDK_LOCK:
        if mv_camera_cls in _INITIALIZED_SDKS:
            return
        if hasattr(mv_camera_cls, "MV_CC_Initialize"):
            ret = mv_camera_cls.MV_CC_Initialize()
            if ret not in (0, None):
                raise RuntimeError(
                    f"MV_CC_Initialize gagal (kode: 0x{ret & 0xFFFFFFFF:08X})."
                )
        _INITIALIZED_SDKS.add(mv_camera_cls)
        if not _atexit_registered:
            atexit.register(_finalize_all_sdks)
            _atexit_registered = True


def list_hikrobot_devices(sdk_path: str | None = None) -> list[HikrobotDeviceInfo]:
    """Deteksi seluruh kamera Hikrobot USB3/GigE yang aktif melalui MVS SDK."""
    mvs = _load_mvs_modules(sdk_path)
    MvCamera = mvs["MvCamera"]
    const_mod = mvs["const"]
    header_mod = mvs["header"]

    _ensure_sdk_initialized(MvCamera)
    device_list = header_mod.MV_CC_DEVICE_INFO_LIST()
    tlayer = getattr(const_mod, "MV_GIGE_DEVICE", 0x00000001) | getattr(
        const_mod, "MV_USB_DEVICE", 0x00000004
    )
    ret = MvCamera.MV_CC_EnumDevices(tlayer, device_list)
    if ret != 0:
        raise RuntimeError(
            f"Gagal enumerasi kamera Hikrobot MVS (kode: 0x{ret & 0xFFFFFFFF:08X})."
        )

    devices: list[HikrobotDeviceInfo] = []
    for idx in range(device_list.nDeviceNum):
        dev_ptr = ctypes.cast(
            device_list.pDeviceInfo[idx],
            ctypes.POINTER(header_mod.MV_CC_DEVICE_INFO),
        )
        devices.append(_extract_device_info(idx, dev_ptr.contents, const_mod))
    return devices

class BaseCameraSource:
    """Antarmuka seragam pembacaan frame BGR untuk OpenCV dan kamera SDK."""

    backend_name: str = "base"
    device_label: str = "Camera"
    last_frame_metadata: FrameMetadata | None = None

    def is_opened(self) -> bool:
        raise NotImplementedError

    def read(self) -> tuple[bool, np.ndarray | None]:
        raise NotImplementedError

    def read_with_metadata(
        self,
    ) -> tuple[bool, np.ndarray | None, FrameMetadata | None]:
        """Baca frame BGR beserta metadata hardware terakhir (None untuk OpenCV)."""
        ok, frame = self.read()
        return ok, frame, (self.last_frame_metadata if ok else None)

    def release(self) -> None:
        raise NotImplementedError

    def get_fps(self, default: float = 30.0) -> float:
        """Kembalikan FPS sumber kamera/video saat ini atau nilai default."""
        return default

    # Alias kompatibilitas dengan cv2.VideoCapture
    def isOpened(self) -> bool:
        return self.is_opened()

    def __enter__(self) -> BaseCameraSource:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.release()


class OpenCVCameraSource(BaseCameraSource):
    """Sumber kamera berbasis cv2.VideoCapture (Webcam, UVC, RTSP, atau file video)."""

    backend_name = "opencv"

    def __init__(
        self,
        source: str | int = 0,
        width: int | None = None,
        height: int | None = None,
        fps: float | None = None,
    ):
        if isinstance(source, str) and source.isdigit():
            cam_src: str | int = int(source)
        else:
            cam_src = source

        self.source = cam_src
        self.device_label = f"OpenCV ({cam_src})"
        self.cap = cv2.VideoCapture(cam_src)

        if self.cap.isOpened():
            if width is not None:
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, float(width))
            if height is not None:
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, float(height))
            if fps is not None:
                self.cap.set(cv2.CAP_PROP_FPS, float(fps))

    def is_opened(self) -> bool:
        return self.cap is not None and self.cap.isOpened()

    def read(self) -> tuple[bool, np.ndarray | None]:
        if self.cap is None or not self.cap.isOpened():
            return False, None
        ret, frame = self.cap.read()
        if not ret or frame is None:
            return False, None
        return True, frame

    def release(self) -> None:
        if self.cap is not None:
            self.cap.release()
            self.cap = None

    def get_fps(self, default: float = 30.0) -> float:
        if self.cap is None or not self.cap.isOpened():
            return default
        fps = float(self.cap.get(cv2.CAP_PROP_FPS))
        return fps if (math.isfinite(fps) and fps > 0.0) else default


class HikrobotMVSCameraSource(BaseCameraSource):
    """
    Sumber kamera industri Hikrobot (mis. MV-CE050-30UC) via MVS SDK.

    Mengonversi otomatis format piksel kamera (BGR8, RGB8, BayerGR8/RG8/GB8/BG8,
    Mono8, atau format packed lainnya via MV_CC_ConvertPixelType) menjadi ndarray BGR8
    yang kompatibel langsung dengan OpenCV dan YOLO.
    """

    backend_name = "sdk"

    def __init__(
        self,
        device_index: int = 0,
        serial_number: str | None = None,
        width: int | None = None,
        height: int | None = None,
        offset_x: int | None = None,
        offset_y: int | None = None,
        binning_x: int | None = None,
        binning_y: int | None = None,
        fps: float | None = None,
        exposure_us: float | None = None,
        gain_db: float | None = None,
        pixel_format: str | None = None,
        grab_strategy: str | None = "latest",
        balance_white_auto: str | None = None,
        user_set: str | None = None,
        timeout_ms: int = 1000,
        sdk_path: str | None = None,
    ):
        if offset_x is not None and offset_x < 0:
            raise ValueError(f"offset_x harus >= 0, diterima: {offset_x}")
        if offset_y is not None and offset_y < 0:
            raise ValueError(f"offset_y harus >= 0, diterima: {offset_y}")
        if binning_x is not None and (isinstance(binning_x, bool) or binning_x < 1):
            raise ValueError(f"binning_x harus integer >= 1, diterima: {binning_x!r}")
        if binning_y is not None and (isinstance(binning_y, bool) or binning_y < 1):
            raise ValueError(f"binning_y harus integer >= 1, diterima: {binning_y!r}")
        if (
            grab_strategy is not None
            and grab_strategy.strip().lower() not in _GRAB_STRATEGIES
        ):
            raise ValueError(
                f"grab_strategy tidak dikenal: {grab_strategy!r}. "
                f"Pilihan: {sorted(_GRAB_STRATEGIES)}"
            )
        if (
            balance_white_auto is not None
            and balance_white_auto.strip().lower() not in _WB_AUTO_MODES
        ):
            raise ValueError(
                f"balance_white_auto tidak dikenal: {balance_white_auto!r}. "
                "Pilihan: 'Off', 'Once', 'Continuous'."
            )

        self.timeout_ms = timeout_ms
        self._configured_fps: float | None = (
            float(fps) if (fps is not None and math.isfinite(fps) and fps > 0.0) else None
        )
        self._mvs = _load_mvs_modules(sdk_path)
        self._cam: Any = None
        self._opened = False
        self._grabbing = False
        self._convert_buf: Any = None
        self._convert_buf_size = 0
        self._last_frame_num: int | None = None
        self.last_frame_metadata: FrameMetadata | None = None
        self.device_info: HikrobotDeviceInfo | None = None

        self._bayer_to_bgr = self._build_bayer_map()
        _ensure_sdk_initialized(self._mvs["MvCamera"])
        try:
            self._open_and_configure(
                device_index=device_index,
                serial_number=serial_number,
                width=width,
                height=height,
                offset_x=offset_x,
                offset_y=offset_y,
                binning_x=binning_x,
                binning_y=binning_y,
                fps=fps,
                exposure_us=exposure_us,
                gain_db=gain_db,
                pixel_format=pixel_format,
                grab_strategy=grab_strategy,
                balance_white_auto=balance_white_auto,
                user_set=user_set,
            )
        except Exception:
            self.release()
            raise

    def _build_bayer_map(self) -> dict[int, int]:
        px = self._mvs["pixel"]
        mapping: dict[int, int] = {}
        # OpenCV 4-letter Bayer constants match PFNC first-two-row order (legacy 2-letter names swap R/B)
        for attr_name, cv_code in (
            ("PixelType_Gvsp_BayerGR8", cv2.COLOR_BAYER_GRBG2BGR),
            ("PixelType_Gvsp_BayerRG8", cv2.COLOR_BAYER_RGGB2BGR),
            ("PixelType_Gvsp_BayerGB8", cv2.COLOR_BAYER_GBRG2BGR),
            ("PixelType_Gvsp_BayerBG8", cv2.COLOR_BAYER_BGGR2BGR),
        ):
            val = getattr(px, attr_name, None)
            if val is not None:
                mapping[val] = cv_code
        return mapping

    def _check_set(self, ret: int, param_name: str, value: Any) -> bool:
        if ret != 0:
            logger.warning(
                "Gagal mengatur parameter MVS %s=%r (kode: 0x%08X).",
                param_name,
                value,
                ret & 0xFFFFFFFF,
            )
            return False
        return True

    def _open_and_configure(
        self,
        device_index: int,
        serial_number: str | None,
        width: int | None,
        height: int | None,
        offset_x: int | None,
        offset_y: int | None,
        binning_x: int | None,
        binning_y: int | None,
        fps: float | None,
        exposure_us: float | None,
        gain_db: float | None,
        pixel_format: str | None,
        grab_strategy: str | None,
        balance_white_auto: str | None,
        user_set: str | None,
    ) -> None:
        MvCamera = self._mvs["MvCamera"]
        const_mod = self._mvs["const"]
        header_mod = self._mvs["header"]

        device_list = header_mod.MV_CC_DEVICE_INFO_LIST()
        tlayer = getattr(const_mod, "MV_GIGE_DEVICE", 0x00000001) | getattr(
            const_mod, "MV_USB_DEVICE", 0x00000004
        )
        ret = MvCamera.MV_CC_EnumDevices(tlayer, device_list)
        if ret != 0:
            raise RuntimeError(
                f"EnumDevices gagal (kode: 0x{ret & 0xFFFFFFFF:08X})."
            )
        if device_list.nDeviceNum == 0:
            raise RuntimeError("Tidak ada kamera Hikrobot MVS yang terdeteksi.")

        selected_idx: int | None = None
        available: list[HikrobotDeviceInfo] = []
        for idx in range(device_list.nDeviceNum):
            dev_ptr = ctypes.cast(
                device_list.pDeviceInfo[idx],
                ctypes.POINTER(header_mod.MV_CC_DEVICE_INFO),
            )
            info = _extract_device_info(idx, dev_ptr.contents, const_mod)
            available.append(info)
            if serial_number and info.serial_number == serial_number:
                selected_idx = idx

        if serial_number:
            if selected_idx is None:
                serials = [d.serial_number for d in available]
                raise RuntimeError(
                    f"Kamera dengan serial '{serial_number}' tidak ditemukan. Tersedia: {serials}"
                )
        else:
            if device_index < 0 or device_index >= device_list.nDeviceNum:
                raise RuntimeError(
                    f"Index kamera {device_index} di luar jangkauan (terdeteksi {device_list.nDeviceNum})."
                )
            selected_idx = device_index

        self.device_info = available[selected_idx]
        model_label = self.device_info.model_name or "Hikrobot MVS"
        self.device_label = f"SDK: {model_label}"

        st_dev = ctypes.cast(
            device_list.pDeviceInfo[selected_idx],
            ctypes.POINTER(header_mod.MV_CC_DEVICE_INFO),
        ).contents

        cam = MvCamera()
        ret = cam.MV_CC_CreateHandle(st_dev)
        if ret != 0:
            raise RuntimeError(
                f"MV_CC_CreateHandle gagal (kode: 0x{ret & 0xFFFFFFFF:08X})."
            )
        self._cam = cam

        ret = cam.MV_CC_OpenDevice(getattr(const_mod, "MV_ACCESS_Exclusive", 1), 0)
        if ret != 0:
            raise RuntimeError(
                f"MV_CC_OpenDevice gagal (kode: 0x{ret & 0xFFFFFFFF:08X})."
            )
        self._opened = True

        # Atur packet size optimal untuk kamera GigE agar bebas frame drop
        if self.device_info.transport == "GigE" and hasattr(
            cam, "MV_CC_GetOptimalPacketSize"
        ):
            pkt_size = cam.MV_CC_GetOptimalPacketSize()
            if pkt_size > 0:
                self._check_set(
                    cam.MV_CC_SetIntValue("GevSCPSPacketSize", int(pkt_size)),
                    "GevSCPSPacketSize",
                    pkt_size,
                )
            else:
                logger.warning(
                    "MV_CC_GetOptimalPacketSize gagal (kode: 0x%08X).",
                    pkt_size & 0xFFFFFFFF,
                )

        # Muat profil kalibrasi UserSet dari flash kamera sebelum override parameter eksplisit
        if user_set:
            if self._try_set_enum_by_string("UserSetSelector", user_set):
                if hasattr(cam, "MV_CC_SetCommandValue"):
                    self._check_set(
                        cam.MV_CC_SetCommandValue("UserSetLoad"),
                        "UserSetLoad",
                        user_set,
                    )
                else:
                    logger.warning(
                        "MV_CC_SetCommandValue tidak tersedia; UserSetLoad=%r dilewati.",
                        user_set,
                    )
            else:
                logger.warning(
                    "Gagal mengatur parameter MVS UserSetSelector=%r.", user_set
                )

        # Pastikan mode free-run (Trigger Off)
        trig_off = getattr(const_mod, "MV_TRIGGER_MODE_OFF", 0)
        self._check_set(
            cam.MV_CC_SetEnumValue("TriggerMode", trig_off),
            "TriggerMode",
            trig_off,
        )

        # Pilih PixelFormat jika diminta; default prioritaskan Bayer 8-bit (1 B/px)
        # agar tidak menyumbat bandwidth USB3/GigE pada sensor resolusi tinggi (mis. 5 MP)
        if pixel_format:
            if not self._try_set_enum_by_string("PixelFormat", pixel_format):
                logger.warning(
                    "Gagal mengatur parameter MVS PixelFormat=%r.", pixel_format
                )
        else:
            for fmt in (
                "BayerGR8",
                "BayerRG8",
                "BayerGB8",
                "BayerBG8",
                "BGR8Packed",
                "RGB8Packed",
            ):
                if self._try_set_enum_by_string("PixelFormat", fmt):
                    break

        # Sesuai panduan GenICam/MVS, reset OffsetX/OffsetY ke 0 sebelum mengubah binning
        # atau Width/Height, lalu terapkan OffsetX/OffsetY target setelah dimensi ROI baru disetel.
        if (
            binning_x is not None
            or binning_y is not None
            or width is not None
            or offset_x is not None
        ):
            self._check_set(cam.MV_CC_SetIntValue("OffsetX", 0), "OffsetX", 0)
        if (
            binning_x is not None
            or binning_y is not None
            or height is not None
            or offset_y is not None
        ):
            self._check_set(cam.MV_CC_SetIntValue("OffsetY", 0), "OffsetY", 0)
        if binning_x is not None:
            self._check_set(
                cam.MV_CC_SetEnumValue("BinningHorizontal", int(binning_x)),
                "BinningHorizontal",
                int(binning_x),
            )
        if binning_y is not None:
            self._check_set(
                cam.MV_CC_SetEnumValue("BinningVertical", int(binning_y)),
                "BinningVertical",
                int(binning_y),
            )
        if width is not None:
            self._check_set(
                cam.MV_CC_SetIntValue("Width", int(width)), "Width", int(width)
            )
        if height is not None:
            self._check_set(
                cam.MV_CC_SetIntValue("Height", int(height)), "Height", int(height)
            )
        if offset_x is not None and offset_x > 0:
            self._check_set(
                cam.MV_CC_SetIntValue("OffsetX", int(offset_x)),
                "OffsetX",
                int(offset_x),
            )
        if offset_y is not None and offset_y > 0:
            self._check_set(
                cam.MV_CC_SetIntValue("OffsetY", int(offset_y)),
                "OffsetY",
                int(offset_y),
            )

        if fps is not None:
            self._check_set(
                cam.MV_CC_SetBoolValue("AcquisitionFrameRateEnable", True),
                "AcquisitionFrameRateEnable",
                True,
            )
            self._check_set(
                cam.MV_CC_SetFloatValue("AcquisitionFrameRate", float(fps)),
                "AcquisitionFrameRate",
                float(fps),
            )

        if exposure_us is not None:
            self._check_set(
                cam.MV_CC_SetEnumValue("ExposureAuto", 0), "ExposureAuto", 0
            )
            self._check_set(
                cam.MV_CC_SetFloatValue("ExposureTime", float(exposure_us)),
                "ExposureTime",
                float(exposure_us),
            )

        if gain_db is not None:
            self._check_set(cam.MV_CC_SetEnumValue("GainAuto", 0), "GainAuto", 0)
            self._check_set(
                cam.MV_CC_SetFloatValue("Gain", float(gain_db)),
                "Gain",
                float(gain_db),
            )

        if balance_white_auto is not None:
            wb_str, wb_int = _WB_AUTO_MODES[balance_white_auto.strip().lower()]
            if not self._try_set_enum_by_string("BalanceWhiteAuto", wb_str):
                self._check_set(
                    cam.MV_CC_SetEnumValue("BalanceWhiteAuto", wb_int),
                    "BalanceWhiteAuto",
                    wb_str,
                )

        # Atur strategi buffer SDK (Windows-only pada MVS SDK; LatestImagesOnly mencegah lag konveyor)
        if grab_strategy is not None and hasattr(cam, "MV_CC_SetGrabStrategy"):
            const_name, default_val = _GRAB_STRATEGIES[grab_strategy.strip().lower()]
            strategy_val = getattr(
                const_mod, const_name, getattr(header_mod, const_name, default_val)
            )
            self._check_set(
                cam.MV_CC_SetGrabStrategy(strategy_val),
                "GrabStrategy",
                grab_strategy,
            )

        ret = cam.MV_CC_StartGrabbing()
        if ret != 0:
            raise RuntimeError(
                f"MV_CC_StartGrabbing gagal (kode: 0x{ret & 0xFFFFFFFF:08X})."
            )
        self._grabbing = True

    def _try_set_enum_by_string(self, key: str, value: str) -> bool:
        if hasattr(self._cam, "MV_CC_SetEnumValueByString"):
            return self._cam.MV_CC_SetEnumValueByString(key, value) == 0
        return False

    def is_opened(self) -> bool:
        return self._opened and self._grabbing and self._cam is not None

    def read(self) -> tuple[bool, np.ndarray | None]:
        if not self.is_opened():
            return False, None

        header_mod = self._mvs["header"]
        st_out = header_mod.MV_FRAME_OUT()
        ctypes.memset(ctypes.byref(st_out), 0, ctypes.sizeof(st_out))

        ret = self._cam.MV_CC_GetImageBuffer(st_out, self.timeout_ms)
        if ret != 0 or not st_out.pBufAddr:
            if ret != 0:
                ret_u32 = ret & 0xFFFFFFFF
                if ret_u32 != _MV_E_NODATA:
                    logger.warning(
                        "MV_CC_GetImageBuffer gagal (kode: 0x%08X).", ret_u32
                    )
                elif hasattr(self._cam, "MV_CC_IsDeviceConnected") and not (
                    self._cam.MV_CC_IsDeviceConnected()
                ):
                    logger.warning(
                        "Kamera %s terputus saat menunggu frame.", self.device_label
                    )
            return False, None
        try:
            frame_info = st_out.stFrameInfo
            w = int(frame_info.nWidth)
            h = int(frame_info.nHeight)
            n_len = int(frame_info.nFrameLen)
            pix_type = int(frame_info.enPixelType)
            if w <= 0 or h <= 0 or n_len <= 0:
                return False, None

            raw_ptr = ctypes.cast(
                st_out.pBufAddr, ctypes.POINTER(ctypes.c_ubyte * n_len)
            )
            raw_1d = np.frombuffer(raw_ptr.contents, dtype=np.uint8, count=n_len)
            bgr = self._decode_frame_to_bgr(
                raw_1d, st_out.pBufAddr, n_len, w, h, pix_type
            )
            if bgr is None:
                return False, None

            frame_num = int(getattr(frame_info, "nFrameNum", 0))
            ts_high = int(getattr(frame_info, "nDevTimeStampHigh", 0))
            ts_low = int(getattr(frame_info, "nDevTimeStampLow", 0))
            host_ts = int(getattr(frame_info, "nHostTimeStamp", 0))
            lost_pkts = int(getattr(frame_info, "nLostPacket", 0))
            dropped = 0
            if (
                self._last_frame_num is not None
                and frame_num > self._last_frame_num + 1
            ):
                dropped = frame_num - self._last_frame_num - 1
            if frame_num > 0 or self._last_frame_num is not None:
                self._last_frame_num = frame_num

            self.last_frame_metadata = FrameMetadata(
                frame_num=frame_num,
                dev_timestamp=(ts_high << 32) | (ts_low & 0xFFFFFFFF),
                host_timestamp_ms=host_ts,
                lost_packets=lost_pkts,
                width=w,
                height=h,
                pixel_type=pix_type,
                dropped_frames=dropped,
            )
            return True, bgr
        finally:
            self._cam.MV_CC_FreeImageBuffer(st_out)

    def _decode_frame_to_bgr(
        self,
        raw_1d: np.ndarray,
        buf_ptr: Any,
        n_len: int,
        w: int,
        h: int,
        pix_type: int,
    ) -> np.ndarray | None:
        px = self._mvs["pixel"]
        bgr8 = getattr(px, "PixelType_Gvsp_BGR8_Packed", None)
        rgb8 = getattr(px, "PixelType_Gvsp_RGB8_Packed", None)
        mono8 = getattr(px, "PixelType_Gvsp_Mono8", None)

        if bgr8 is not None and pix_type == bgr8:
            expected = w * h * 3
            if n_len < expected:
                logger.warning(
                    "Frame BGR8 terpotong: %d < %d byte (%dx%d).", n_len, expected, w, h
                )
                return None
            return raw_1d[:expected].reshape((h, w, 3)).copy()

        if rgb8 is not None and pix_type == rgb8:
            expected = w * h * 3
            if n_len < expected:
                logger.warning(
                    "Frame RGB8 terpotong: %d < %d byte (%dx%d).", n_len, expected, w, h
                )
                return None
            rgb = raw_1d[:expected].reshape((h, w, 3))
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

        if mono8 is not None and pix_type == mono8:
            expected = w * h
            if n_len < expected:
                logger.warning(
                    "Frame Mono8 terpotong: %d < %d byte (%dx%d).", n_len, expected, w, h
                )
                return None
            gray = raw_1d[:expected].reshape((h, w))
            return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

        if pix_type in self._bayer_to_bgr:
            expected = w * h
            if n_len < expected:
                logger.warning(
                    "Frame Bayer8 (0x%08X) terpotong: %d < %d byte (%dx%d).",
                    pix_type & 0xFFFFFFFF,
                    n_len,
                    expected,
                    w,
                    h,
                )
                return None
            bayer = raw_1d[:expected].reshape((h, w))
            return cv2.cvtColor(bayer, self._bayer_to_bgr[pix_type])

        # Fallback: konversi format lain (mis. Bayer 10/12-bit, YUV) via MVS SDK
        return self._convert_via_sdk(buf_ptr, n_len, w, h, pix_type)

    def _convert_via_sdk(
        self, buf_ptr: Any, n_len: int, w: int, h: int, pix_type: int
    ) -> np.ndarray | None:
        header_mod = self._mvs["header"]
        px = self._mvs["pixel"]
        bgr8 = getattr(px, "PixelType_Gvsp_BGR8_Packed", None)
        if bgr8 is None:
            return None

        # Prioritaskan MV_CC_ConvertPixelTypeEx (MVS v4.x), fallback ke MV_CC_ConvertPixelType
        param_cls = getattr(header_mod, "MV_CC_PIXEL_CONVERT_PARAM_EX", None)
        convert_fn = getattr(self._cam, "MV_CC_ConvertPixelTypeEx", None)
        if param_cls is None or convert_fn is None:
            param_cls = getattr(header_mod, "MV_CC_PIXEL_CONVERT_PARAM", None)
            convert_fn = getattr(self._cam, "MV_CC_ConvertPixelType", None)
        if param_cls is None or convert_fn is None:
            return None

        dst_size = w * h * 3
        if self._convert_buf is None or self._convert_buf_size != dst_size:
            self._convert_buf = (ctypes.c_ubyte * dst_size)()
            self._convert_buf_size = dst_size

        param = param_cls()
        ctypes.memset(ctypes.byref(param), 0, ctypes.sizeof(param))
        param.nWidth = w
        param.nHeight = h
        param.pSrcData = buf_ptr
        param.nSrcDataLen = n_len
        param.enSrcPixelType = pix_type
        param.enDstPixelType = bgr8
        param.pDstBuffer = ctypes.cast(
            self._convert_buf, ctypes.POINTER(ctypes.c_ubyte)
        )
        param.nDstBufferSize = dst_size

        ret = convert_fn(param)
        if ret != 0:
            logger.warning(
                "Konversi piksel MVS gagal (kode: 0x%08X).", ret & 0xFFFFFFFF
            )
            return None

        return (
            np.frombuffer(self._convert_buf, dtype=np.uint8, count=dst_size)
            .reshape((h, w, 3))
            .copy()
        )

    def release(self) -> None:
        cam = self._cam
        self._cam = None
        self._convert_buf = None
        self._convert_buf_size = 0
        if cam is None:
            return

        if self._grabbing:
            self._grabbing = False
            try:
                ret = cam.MV_CC_StopGrabbing()
                if ret not in (0, None):
                    logger.warning(
                        "MV_CC_StopGrabbing gagal (kode: 0x%08X).", ret & 0xFFFFFFFF
                    )
            except (RuntimeError, OSError, ctypes.ArgumentError) as exc:
                logger.warning("MV_CC_StopGrabbing gagal dengan exception: %s", exc)

        if self._opened:
            self._opened = False
            try:
                ret = cam.MV_CC_CloseDevice()
                if ret not in (0, None):
                    logger.warning(
                        "MV_CC_CloseDevice gagal (kode: 0x%08X).", ret & 0xFFFFFFFF
                    )
            except (RuntimeError, OSError, ctypes.ArgumentError) as exc:
                logger.warning("MV_CC_CloseDevice gagal dengan exception: %s", exc)

        try:
            ret = cam.MV_CC_DestroyHandle()
            if ret not in (0, None):
                logger.warning(
                    "MV_CC_DestroyHandle gagal (kode: 0x%08X).", ret & 0xFFFFFFFF
                )
        except (RuntimeError, OSError, ctypes.ArgumentError) as exc:
            logger.warning("MV_CC_DestroyHandle gagal dengan exception: %s", exc)

    def get_fps(self, default: float = 30.0) -> float:
        if self._cam is not None and self._opened:
            header_mod = self._mvs.get("header")
            float_cls = getattr(header_mod, "MVCC_FLOATVALUE", None)
            get_float = getattr(self._cam, "MV_CC_GetFloatValue", None)
            if float_cls is not None and get_float is not None:
                for node in (
                    "ResultingFrameRate",
                    "AcquisitionResultingFrameRate",
                    "AcquisitionFrameRate",
                ):
                    try:
                        st_val = float_cls()
                        ctypes.memset(ctypes.byref(st_val), 0, ctypes.sizeof(st_val))
                        ret = get_float(node, st_val)
                        val = float(getattr(st_val, "fCurValue", 0.0))
                        if ret == 0 and math.isfinite(val) and val > 0.0:
                            return val
                    except (RuntimeError, OSError, ctypes.ArgumentError, TypeError, ValueError):
                        continue
        if self._configured_fps is not None:
            return self._configured_fps
        return default


def _parse_sdk_device_index(source: str | int) -> int:
    """Validasi index device MVS agar sumber tidak valid tidak diam-diam jadi 0."""
    if isinstance(source, bool):
        raise ValueError(f"Index kamera SDK tidak valid: {source!r}")
    if isinstance(source, int):
        if source < 0:
            raise ValueError(f"Index kamera SDK harus >= 0, diterima: {source}")
        return source
    src_str = str(source).strip()
    if not src_str.isdigit():
        raise ValueError(
            f"Source '{source}' bukan index device MVS yang valid. "
            "Gunakan index numerik (mis. '0', '1') atau backend 'opencv'."
        )
    return int(src_str)

def create_camera_source(
    backend: str = "opencv",
    source: str | int = "0",
    serial_number: str | None = None,
    width: int | None = None,
    height: int | None = None,
    offset_x: int | None = None,
    offset_y: int | None = None,
    binning_x: int | None = None,
    binning_y: int | None = None,
    fps: float | None = None,
    exposure_us: float | None = None,
    gain_db: float | None = None,
    pixel_format: str | None = None,
    grab_strategy: str | None = "latest",
    balance_white_auto: str | None = None,
    user_set: str | None = None,
    sdk_path: str | None = None,
) -> BaseCameraSource:
    """
    Factory sumber kamera untuk memilih OpenCV atau Hikrobot MVS SDK.

    Args:
        backend: 'opencv', 'sdk' (atau 'mvs'/'hikrobot'), atau 'auto'.
        source : Untuk OpenCV -> index kamera ('0', '1'), RTSP, atau path video.
                 Untuk SDK    -> index device MVS ('0', '1', dst.).
    """
    mode = backend.strip().lower()
    if mode in ("sdk", "mvs", "hikrobot"):
        idx = 0 if serial_number else _parse_sdk_device_index(source)
        return HikrobotMVSCameraSource(
            device_index=idx,
            serial_number=serial_number,
            width=width,
            height=height,
            offset_x=offset_x,
            offset_y=offset_y,
            binning_x=binning_x,
            binning_y=binning_y,
            fps=fps,
            exposure_us=exposure_us,
            gain_db=gain_db,
            pixel_format=pixel_format,
            grab_strategy=grab_strategy,
            balance_white_auto=balance_white_auto,
            user_set=user_set,
            sdk_path=sdk_path,
        )

    if mode == "opencv":
        return OpenCVCameraSource(source=source, width=width, height=height, fps=fps)

    if mode == "auto":
        src_str = str(source)
        # Jika serial_number ditentukan secara eksplisit, wajib gunakan Hikrobot SDK
        if serial_number:
            idx = int(src_str) if src_str.isdigit() else 0
            return HikrobotMVSCameraSource(
                device_index=idx,
                serial_number=serial_number,
                width=width,
                height=height,
                offset_x=offset_x,
                offset_y=offset_y,
                binning_x=binning_x,
                binning_y=binning_y,
                fps=fps,
                exposure_us=exposure_us,
                gain_db=gain_db,
                pixel_format=pixel_format,
                grab_strategy=grab_strategy,
                balance_white_auto=balance_white_auto,
                user_set=user_set,
                sdk_path=sdk_path,
            )

        # Jika sumber berupa file video/RTSP, langsung gunakan OpenCV
        if not src_str.isdigit():
            return OpenCVCameraSource(
                source=source, width=width, height=height, fps=fps
            )

        try:
            devices = list_hikrobot_devices(sdk_path=sdk_path)
        except (RuntimeError, OSError, ImportError):
            devices = []

        if devices:
            return HikrobotMVSCameraSource(
                device_index=int(src_str),
                serial_number=serial_number,
                width=width,
                height=height,
                offset_x=offset_x,
                offset_y=offset_y,
                binning_x=binning_x,
                binning_y=binning_y,
                fps=fps,
                exposure_us=exposure_us,
                gain_db=gain_db,
                pixel_format=pixel_format,
                grab_strategy=grab_strategy,
                balance_white_auto=balance_white_auto,
                user_set=user_set,
                sdk_path=sdk_path,
            )

        return OpenCVCameraSource(source=source, width=width, height=height, fps=fps)

    raise ValueError(
        f"Backend kamera tidak dikenal: '{backend}'. Gunakan 'opencv', 'sdk', atau 'auto'."
    )


def add_camera_args(
    parser: argparse.ArgumentParser,
    *,
    default_backend: str = "auto",
    include_source: bool = False,
    include_res_fps: bool = True,
) -> None:
    """Daftarkan flag CLI kamera OpenCV + Hikrobot MVS SDK secara seragam."""
    parser.add_argument(
        "--camera-backend",
        type=str,
        default=default_backend,
        choices=["auto", "opencv", "sdk"],
        help="Backend kamera: auto (SDK jika terdeteksi, fallback OpenCV), opencv, atau sdk (Hikrobot MVS)",
    )
    if include_source:
        parser.add_argument(
            "--source",
            type=str,
            default="0",
            help="Index kamera (0/1/2) atau RTSP/Video path",
        )
    parser.add_argument(
        "--camera-serial",
        type=str,
        default=None,
        help="Serial number kamera Hikrobot SDK (opsional)",
    )
    parser.add_argument(
        "--sdk-path",
        type=str,
        default=None,
        help="Path instalasi Hikrobot MVS SDK / MvImport (opsional)",
    )
    if include_res_fps:
        parser.add_argument(
            "--width", type=int, default=None, help="Lebar resolusi kamera (opsional)"
        )
        parser.add_argument(
            "--height", type=int, default=None, help="Tinggi resolusi kamera (opsional)"
        )
        parser.add_argument(
            "--fps", type=float, default=None, help="Target FPS kamera (opsional)"
        )
    parser.add_argument(
        "--offset-x",
        type=int,
        default=None,
        help="OffsetX ROI hardware kamera SDK dalam piksel (opsional)",
    )
    parser.add_argument(
        "--offset-y",
        type=int,
        default=None,
        help="OffsetY ROI hardware kamera SDK dalam piksel (opsional)",
    )
    parser.add_argument(
        "--binning-x",
        type=int,
        default=None,
        help="Faktor hardware BinningHorizontal kamera SDK, mis. 1/2/4 (opsional)",
    )
    parser.add_argument(
        "--binning-y",
        type=int,
        default=None,
        help="Faktor hardware BinningVertical kamera SDK, mis. 1/2/4 (opsional)",
    )
    parser.add_argument(
        "--camera-config",
        type=str,
        default=None,
        help="Path file preset JSON konfigurasi kamera SDK (mis. VisionSystem/camera_config.json)",
    )
    parser.add_argument(
        "--exposure",
        type=float,
        default=None,
        help="ExposureTime manual dalam us untuk kamera SDK (opsional)",
    )
    parser.add_argument(
        "--gain",
        type=float,
        default=None,
        help="Gain manual dalam dB untuk kamera SDK (opsional)",
    )
    parser.add_argument(
        "--pixel-format",
        type=str,
        default=None,
        help="PixelFormat SDK, mis. BGR8Packed / BayerGR8 (opsional)",
    )
    parser.add_argument(
        "--grab-strategy",
        type=str,
        default="latest",
        choices=["latest", "one_by_one", "latest_images", "upcoming"],
        help="Strategi antrian buffer MVS SDK (default: latest untuk lag minimum)",
    )
    parser.add_argument(
        "--wb-auto",
        type=str,
        default=None,
        choices=["Off", "Once", "Continuous"],
        help="Mode BalanceWhiteAuto kamera SDK: Off / Once / Continuous (opsional)",
    )
    parser.add_argument(
        "--user-set",
        type=str,
        default=None,
        help="Muat profil UserSet tersimpan di flash kamera SDK, mis. UserSet1 (opsional)",
    )
    parser.add_argument(
        "--list-cameras",
        action="store_true",
        help="Tampilkan daftar kamera Hikrobot MVS yang terdeteksi lalu keluar",
    )


def load_camera_config(config_path: str | Path) -> dict[str, Any]:
    """Muat preset parameter kamera SDK dari file JSON."""
    path = Path(config_path)
    if not path.is_file():
        raise FileNotFoundError(f"File konfigurasi kamera tidak ditemukan: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Format JSON konfigurasi kamera harus berupa object: {path}")
    return data


def _resolve_camera_params(args: argparse.Namespace) -> dict[str, Any]:
    """Gabungkan file --camera-config (default) dengan argumen CLI (override)."""
    cfg: dict[str, Any] = {}
    cfg_path = getattr(args, "camera_config", None)
    if cfg_path and str(cfg_path).strip().lower() != "none":
        cfg = load_camera_config(cfg_path)

    def _pick(arg_name: str, cfg_key: str, default: Any = None) -> Any:
        val = getattr(args, arg_name, None)
        if val is not None:
            return val
        return cfg.get(cfg_key, default)

    source = getattr(args, "source", "0")
    backend = getattr(args, "camera_backend", "auto")
    if backend == "auto" and cfg.get("camera_backend") and str(source).isdigit():
        backend = str(cfg["camera_backend"])

    grab_strategy = getattr(args, "grab_strategy", None)
    if grab_strategy is None:
        grab_strategy = cfg.get("grab_strategy", "latest")

    return {
        "backend": backend,
        "source": source,
        "serial_number": _pick("camera_serial", "camera_serial"),
        "width": _pick("width", "width"),
        "height": _pick("height", "height"),
        "offset_x": _pick("offset_x", "offset_x"),
        "offset_y": _pick("offset_y", "offset_y"),
        "binning_x": _pick("binning_x", "binning_x"),
        "binning_y": _pick("binning_y", "binning_y"),
        "fps": _pick("fps", "fps"),
        "exposure_us": _pick("exposure", "exposure_us"),
        "gain_db": _pick("gain", "gain_db"),
        "pixel_format": _pick("pixel_format", "pixel_format"),
        "grab_strategy": grab_strategy,
        "balance_white_auto": _pick("wb_auto", "balance_white_auto"),
        "user_set": _pick("user_set", "user_set"),
        "sdk_path": _pick("sdk_path", "sdk_path"),
    }


def create_camera_from_args(args: argparse.Namespace) -> BaseCameraSource:
    """Bangun BaseCameraSource dari Namespace argparse yang didaftarkan oleh add_camera_args."""
    return create_camera_source(**_resolve_camera_params(args))


def print_available_cameras(sdk_path: str | None = None) -> None:
    """Tampilkan daftar kamera Hikrobot MVS SDK yang terdeteksi."""
    print("=" * 70)
    print("  DAFTAR KAMERA HIKROBOT MVS SDK")
    print("=" * 70)
    try:
        devices = list_hikrobot_devices(sdk_path=sdk_path)
    except (RuntimeError, OSError, ImportError) as exc:
        print(f"  [!] Tidak dapat mengakses MVS SDK: {exc}")
        print("  [i] Untuk kamera OpenCV biasa, gunakan --camera-backend opencv --source 0")
        return

    if not devices:
        print("  (Tidak ada kamera Hikrobot USB3/GigE yang terdeteksi)")
        return

    for dev in devices:
        print(
            f"  [{dev.index}] {dev.transport:<4} | Model: {dev.model_name:<18} | "
            f"Serial: {dev.serial_number}"
        )


def is_live_camera_source(cap: BaseCameraSource) -> bool:
    """True jika sumber kamera berupa kamera live (SDK, indeks webcam, atau RTSP/HTTP)."""
    if cap.backend_name == "sdk":
        return True
    cam_src = getattr(cap, "source", None)
    return isinstance(cam_src, int) or (
        isinstance(cam_src, str)
        and cam_src.lower().startswith(("rtsp://", "http://", "https://"))
    )
