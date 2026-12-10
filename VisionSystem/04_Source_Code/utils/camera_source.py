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

import ctypes
import importlib
import logging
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
_SDK_REFCOUNTS: dict[Any, int] = {}


@dataclass(frozen=True)
class HikrobotDeviceInfo:
    """Metadata perangkat kamera Hikrobot yang terdeteksi oleh MVS SDK."""

    index: int
    transport: str
    model_name: str
    serial_number: str
    user_defined_name: str = ""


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
                p / "Development" / "Samples" / "Python" / "MvImport",
                p / "Samples" / "64" / "Python" / "MvImport",
                p / "MvImport",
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


def _load_mvs_modules(sdk_path: str | None = None) -> dict[str, Any]:
    """Muat modul MvImport dari MVS SDK (atau mock yang sudah terpasang)."""
    if "MvCameraControl_class" not in sys.modules:
        mv_import_dir = resolve_mvs_import_dir(sdk_path)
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


def _acquire_sdk(mv_camera_cls: Any) -> None:
    """Inisialisasi runtime MVS SDK v4.x sekali per kelas MvCamera aktif."""
    with _SDK_LOCK:
        count = _SDK_REFCOUNTS.get(mv_camera_cls, 0)
        if count == 0 and hasattr(mv_camera_cls, "MV_CC_Initialize"):
            ret = mv_camera_cls.MV_CC_Initialize()
            if ret not in (0, None):
                raise RuntimeError(
                    f"MV_CC_Initialize gagal (kode: 0x{ret & 0xFFFFFFFF:08X})."
                )
        _SDK_REFCOUNTS[mv_camera_cls] = count + 1


def _release_sdk(mv_camera_cls: Any) -> None:
    """Finalisasi runtime MVS SDK v4.x saat pemakai terakhir melepaskan SDK."""
    with _SDK_LOCK:
        count = _SDK_REFCOUNTS.get(mv_camera_cls, 0)
        if count <= 1:
            _SDK_REFCOUNTS.pop(mv_camera_cls, None)
            if count == 1 and hasattr(mv_camera_cls, "MV_CC_Finalize"):
                ret = mv_camera_cls.MV_CC_Finalize()
                if ret not in (0, None):
                    logger.warning(
                        "MV_CC_Finalize mengembalikan kode non-zero: 0x%08X",
                        ret & 0xFFFFFFFF,
                    )
        else:
            _SDK_REFCOUNTS[mv_camera_cls] = count - 1


def list_hikrobot_devices(sdk_path: str | None = None) -> list[HikrobotDeviceInfo]:
    """Deteksi seluruh kamera Hikrobot USB3/GigE yang aktif melalui MVS SDK."""
    mvs = _load_mvs_modules(sdk_path)
    MvCamera = mvs["MvCamera"]
    const_mod = mvs["const"]
    header_mod = mvs["header"]

    _acquire_sdk(MvCamera)
    try:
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
    finally:
        _release_sdk(MvCamera)


class BaseCameraSource:
    """Antarmuka seragam pembacaan frame BGR untuk OpenCV dan kamera SDK."""

    backend_name: str = "base"
    device_label: str = "Camera"

    def is_opened(self) -> bool:
        raise NotImplementedError

    def read(self) -> tuple[bool, np.ndarray | None]:
        raise NotImplementedError

    def release(self) -> None:
        raise NotImplementedError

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
        fps: float | None = None,
        exposure_us: float | None = None,
        gain_db: float | None = None,
        pixel_format: str | None = None,
        timeout_ms: int = 1000,
        sdk_path: str | None = None,
    ):
        self.timeout_ms = timeout_ms
        self._mvs = _load_mvs_modules(sdk_path)
        self._cam: Any = None
        self._sdk_cls: Any = None
        self._opened = False
        self._grabbing = False
        self.device_info: HikrobotDeviceInfo | None = None

        self._bayer_to_bgr = self._build_bayer_map()
        _acquire_sdk(self._mvs["MvCamera"])
        self._sdk_cls = self._mvs["MvCamera"]
        try:
            self._open_and_configure(
                device_index=device_index,
                serial_number=serial_number,
                width=width,
                height=height,
                fps=fps,
                exposure_us=exposure_us,
                gain_db=gain_db,
                pixel_format=pixel_format,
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
        fps: float | None,
        exposure_us: float | None,
        gain_db: float | None,
        pixel_format: str | None,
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
            raise RuntimeError(f"EnumDevices gagal (kode: 0x{ret:08X}).")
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
            raise RuntimeError(f"MV_CC_CreateHandle gagal (kode: 0x{ret:08X}).")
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

        # Pastikan mode free-run (Trigger Off)
        trig_off = getattr(const_mod, "MV_TRIGGER_MODE_OFF", 0)
        self._check_set(
            cam.MV_CC_SetEnumValue("TriggerMode", trig_off),
            "TriggerMode",
            trig_off,
        )

        # Pilih PixelFormat jika diminta atau usahakan BGR8Packed terlebih dahulu
        if pixel_format:
            if not self._try_set_enum_by_string("PixelFormat", pixel_format):
                logger.warning(
                    "Gagal mengatur parameter MVS PixelFormat=%r.", pixel_format
                )
        else:
            for fmt in ("BGR8Packed", "RGB8Packed", "BayerGR8", "BayerRG8"):
                if self._try_set_enum_by_string("PixelFormat", fmt):
                    break

        if width is not None:
            self._check_set(
                cam.MV_CC_SetIntValue("Width", int(width)), "Width", int(width)
            )
        if height is not None:
            self._check_set(
                cam.MV_CC_SetIntValue("Height", int(height)), "Height", int(height)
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
            return (bgr is not None), bgr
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

        if bgr8 is not None and pix_type == bgr8 and n_len >= w * h * 3:
            return raw_1d[: w * h * 3].reshape((h, w, 3)).copy()

        if rgb8 is not None and pix_type == rgb8 and n_len >= w * h * 3:
            rgb = raw_1d[: w * h * 3].reshape((h, w, 3))
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

        if mono8 is not None and pix_type == mono8 and n_len >= w * h:
            gray = raw_1d[: w * h].reshape((h, w))
            return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

        if pix_type in self._bayer_to_bgr and n_len >= w * h:
            bayer = raw_1d[: w * h].reshape((h, w))
            return cv2.cvtColor(bayer, self._bayer_to_bgr[pix_type])

        # Fallback: konversi format lain (mis. Bayer 10/12-bit, YUV) via MVS SDK
        return self._convert_via_sdk(buf_ptr, n_len, w, h, pix_type)

    def _convert_via_sdk(
        self, buf_ptr: Any, n_len: int, w: int, h: int, pix_type: int
    ) -> np.ndarray | None:
        header_mod = self._mvs["header"]
        px = self._mvs["pixel"]
        bgr8 = getattr(px, "PixelType_Gvsp_BGR8_Packed", None)
        param_cls = getattr(header_mod, "MV_CC_PIXEL_CONVERT_PARAM", None)
        if (
            bgr8 is None
            or param_cls is None
            or not hasattr(self._cam, "MV_CC_ConvertPixelType")
        ):
            return None

        dst_size = w * h * 3
        dst_buf = (ctypes.c_ubyte * dst_size)()
        param = param_cls()
        ctypes.memset(ctypes.byref(param), 0, ctypes.sizeof(param))
        param.nWidth = w
        param.nHeight = h
        param.pSrcData = buf_ptr
        param.nSrcDataLen = n_len
        param.enSrcPixelType = pix_type
        param.enDstPixelType = bgr8
        param.pDstBuffer = ctypes.cast(dst_buf, ctypes.POINTER(ctypes.c_ubyte))
        param.nDstBufferSize = dst_size

        if self._cam.MV_CC_ConvertPixelType(param) != 0:
            return None

        return (
            np.frombuffer(dst_buf, dtype=np.uint8, count=dst_size)
            .reshape((h, w, 3))
            .copy()
        )

    def release(self) -> None:
        cam = self._cam
        sdk_cls = self._sdk_cls
        self._cam = None
        self._sdk_cls = None
        try:
            if cam is not None:
                if self._grabbing:
                    cam.MV_CC_StopGrabbing()
                    self._grabbing = False
                if self._opened:
                    cam.MV_CC_CloseDevice()
                    self._opened = False
                cam.MV_CC_DestroyHandle()
        finally:
            if sdk_cls is not None:
                _release_sdk(sdk_cls)


def create_camera_source(
    backend: str = "opencv",
    source: str | int = "0",
    serial_number: str | None = None,
    width: int | None = None,
    height: int | None = None,
    fps: float | None = None,
    exposure_us: float | None = None,
    gain_db: float | None = None,
    pixel_format: str | None = None,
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
        idx = int(source) if isinstance(source, int) or str(source).isdigit() else 0
        return HikrobotMVSCameraSource(
            device_index=idx,
            serial_number=serial_number,
            width=width,
            height=height,
            fps=fps,
            exposure_us=exposure_us,
            gain_db=gain_db,
            pixel_format=pixel_format,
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
                fps=fps,
                exposure_us=exposure_us,
                gain_db=gain_db,
                pixel_format=pixel_format,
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
                fps=fps,
                exposure_us=exposure_us,
                gain_db=gain_db,
                pixel_format=pixel_format,
                sdk_path=sdk_path,
            )

        return OpenCVCameraSource(source=source, width=width, height=height, fps=fps)

    raise ValueError(
        f"Backend kamera tidak dikenal: '{backend}'. Gunakan 'opencv', 'sdk', atau 'auto'."
    )
