# Audit Report: `origin/vision` Branch (`a4a5332`) vs `main` (`da36958`)

**Verdict:** **DO NOT MERGE `origin/vision` directly into `main`.**

The new OpenCV + Hikrobot MVS SDK camera abstraction (`utils/camera_source.py` in commit `a4a5332`) is cleanly structured and a great addition. However, the `vision` branch diverged from `main` at an old commit (`f2cf13a`), re-implemented remediation in parallel (`52730f8`), and currently causes **15 merge conflicts**, **breaks STM32H723 firmware compatibility**, **crashes 3 existing scripts at runtime**, **fails `ruff` with 111 lint errors**, and has a **Red/Blue color-swap bug** in Bayer demosaicing.

This document lists every issue found and the exact steps needed to bring the camera update cleanly into `main`.

---

## 1. Git History & Architecture Divergence

`origin/vision` branched off `f2cf13a` and never synced with `main`. In the meantime, `main` completed the VisionSystem remediation, integrated the **STM32H723 (`SKR Octopus Pro V1.1`) binary diagnostics transport**, added `uv` project management, and resolved all `ruff` / `ty` diagnostics.

Merging `origin/vision` into `main` fails immediately with **15 merge conflicts**:

- **Content conflicts (11):** `1_train.py`, `4_detect_realtime.py`, `firmware_esp32.ino`, `utils/__init__.py`, `utils/angle_calculator.py`, `utils/uart_handler.py`, `06_Launchers/1_UJI_OFFLINE.bat` through `5_TEST_UART_ESP32.bat`
- **Add/Add conflicts (4):** `utils/conveyor_tracker.py`, `utils/uart_protocol.py`, `TEST_OFFLINE.bat`, `tests/verify_vision_system.py`
- **Deleted-file resurrection:** Re-adds duplicate top-level `SERVO/SERVO.ino` (removed on `main` in `5fc171a`).
- **Missing `main` infrastructure:** `origin/vision` does not have:
  - `VisionSystem/pyproject.toml` and `VisionSystem/uv.lock`
  - `VisionSystem/04_Source_Code/utils/diag_receiver.py` (async `0xD3` STM32 binary telemetry receiver & `READY` heartbeat handshake)
  - `VisionSystem/04_Source_Code/utils/vision_command.py` (signed correction folding & runtime input validation)
  - `VisionSystem/tests/test_diag_transport.py` (14 STM32 transport regression tests)
  - `VisionSystem/README.md` and `VisionSystem/REMEDIATION_PLAN_AI.md`

---

## 2. Critical Blockers (STM32H723 Hardware & Protocol)

### 2.1 Servo Correction Out of Range — 50% of Commands Rejected by STM32
Both STM32H723 firmware profiles strictly enforce signed shortest-turn correction in **`[-180.0°, +180.0°]`**:

- `MotorControls/MotionFirmware/Apps/motion_diagnostics/Src/motion_executor.c` (lines 183–184):
  ```c
  if (c->class_id > 2U || c->angle_01deg >= 3600U ||
      c->corr_01deg < -1800 || c->corr_01deg > 1800) { rejection |= DIAG_CONFIG_INVALID; }
  ```
- `MotorControls/MotionFirmware/Apps/xz_firmware/Inc/xz_protocol.h` (lines 52–54):
  ```c
  #define XZ_FRAME_ANGLE_LIMIT 3600U  /* exclusive */
  #define XZ_FRAME_CORR_MIN    (-1800)
  #define XZ_FRAME_CORR_MAX    1800
  ```

**Problem on `origin/vision`:** `4_detect_realtime.py` passes unsigned CW `correction_deg` (`0.0°..360.0°`) directly to `encode_detection_packet()`. Whenever a capacitor needs `> 180°` CW (e.g., `270°` → `2700`), STM32 rejects the packet as `DIAG_CONFIG_INVALID`.

**Required on `main`:** Always send detections through `main`'s `uart.kirim_deteksi(...)`, which routes through `utils/vision_command.py:encode_runtime_detection_packet()` (validates `class_id in (0, 1, 2)`, rejects `NaN`/`Inf`, and folds `> 180°` into `(-180°, +180°]`).

### 2.2 Incompatible `uart_handler.py` & On-Wire ASCII Fallback
`origin/vision`'s `utils/uart_handler.py` and `4_detect_realtime.py`:
- Drop `DiagnosticReceiver`, so the host cannot parse STM32 `0xD3` binary telemetry frames or wait for the `READY` heartbeat.
- Try to read STM32's binary TX channel as ASCII via `self.ser.readline().decode('ascii', errors='ignore')`.
- Reintroduce `--ascii-uart` on the wire (STM32 `motion_diagnostics` and `xz_firmware` only accept 18-byte `0xAA 0x55` binary frames).
- Fall back to `"COM3"` or grab the first arbitrary COM port when `--uart-port AUTO` sees multiple serial ports (`main` intentionally refuses ambiguous multi-port `AUTO` to avoid opening the wrong device).
- Block the vision loop for `0.3 s` inside `_connect()` on write error.

**Required:** Keep `main`'s `utils/uart_handler.py`, `utils/diag_receiver.py`, and `utils/vision_command.py` untouched.

---

## 3. Runtime Crash Bugs on `origin/vision` (from `52730f8`)

In commit `52730f8`, `evaluasi_qc_dan_servo()` changed its 8th return value from `str` to `dict` (`{'class_id': ..., 'angle_deg': ..., 'correction_deg': ...}`), but three scripts were never updated and now **crash at runtime**:

| File | Failing Lines | Crash / Defect |
| :--- | :--- | :--- |
| `04_Source_Code/3_test_offline.py` | L112 | Calls `uart_msg.strip()` on a `dict` → `AttributeError` |
| `04_Source_Code/5_test_single_image.py` | L86, L97, L98 | Calls `uart_msg.strip()` and `uart.kirim(uart_msg)` on a `dict` → `AttributeError` |
| `04_Source_Code/5_test_single_image.py` | L99 | Calls `time.sleep(0.3)` without `import time` → `NameError` (`ruff F821`) |
| `04_Source_Code/6_test_video.py` | L215, L217, L235, L246 | Calls `uart.kirim(uart_msg)` and `uart_msg.strip()` on a `dict` → `AttributeError`; also missing `ConveyorTracker` (floods UART every frame) |

All three scripts are already fixed and working on `main` (commits `371f266`, `857cdd4`, `763ab73`).

---

## 4. Bugs & Improvements Needed in the New Camera Feature (`a4a5332`)

`VisionSystem/04_Source_Code/utils/camera_source.py` itself is well-designed (passes `ruff` and `ty` cleanly), **except for the following bugs that must be fixed before merging into `main`**:

### 4.1 Critical Bug — Red & Blue Channels Swapped on All 4 Bayer Formats
In `HikrobotMVSCameraSource._build_bayer_map()`, GenICam/PFNC Bayer pixel formats are mapped to OpenCV's inverted 2-letter constants. Because OpenCV's legacy 2-letter Bayer names refer to the 2nd row/column (opposite of PFNC), **Red and Blue are swapped on every single Bayer format**.

Verified directly with OpenCV on a pure-red synthetic PFNC Bayer image (expected BGR `[0, 0, 255]`):

| MVS / PFNC Pixel Format | Current `camera_source.py` Constant | Output BGR (Broken) | Correct OpenCV 4-Letter Constant | Output BGR (Fixed) |
| :--- | :--- | :--- | :--- | :--- |
| `PixelType_Gvsp_BayerRG8` | `cv2.COLOR_BAYER_RG2BGR` | `[255, 0, 0]` (Blue) | `cv2.COLOR_BAYER_RGGB2BGR` | `[0, 0, 255]` (Red) |
| `PixelType_Gvsp_BayerGR8` | `cv2.COLOR_BAYER_GR2BGR` | `[255, 0, 0]` (Blue) | `cv2.COLOR_BAYER_GRBG2BGR` | `[0, 0, 255]` (Red) |
| `PixelType_Gvsp_BayerGB8` | `cv2.COLOR_BAYER_GB2BGR` | `[255, 0, 0]` (Blue) | `cv2.COLOR_BAYER_GBRG2BGR` | `[0, 0, 255]` (Red) |
| `PixelType_Gvsp_BayerBG8` | `cv2.COLOR_BAYER_BG2BGR` | `[255, 0, 0]` (Blue) | `cv2.COLOR_BAYER_BGGR2BGR` | `[0, 0, 255]` (Red) |

> **Why unit tests missed it:** `test_hikrobot_sdk_mock_bgr_rgb_bayer_and_auto` tested `bayer_gr8 = np.full((16, 20), 128, dtype=np.uint8)` — uniform gray where `R == G == B == 128`, masking the R/B channel swap.
>
> **Impact:** The Hikrobot **MV-CE050-30UC** color sensor natively outputs Bayer (`BayerRG8`/`BayerGR8`), so swapped R/B channels will degrade YOLO classification accuracy on real hardware.

### 4.2 Critical Bug — Single Frame Timeout Terminates `4_detect_realtime.py`
In `4_detect_realtime.py`, the capture loop does:
```python
ret, frame = cap.read()
if not ret:
    break
```
For an industrial USB3/GigE SDK camera, `MV_CC_GetImageBuffer(st_out, timeout_ms)` returns `0x80000007` (`MV_E_NODATA`) on any single transient timeout. Breaking immediately kills the entire production QC loop.

**Fix:** For live camera sources (especially `backend_name == "sdk"`), retry on transient empty reads and only exit after a bounded number of consecutive timeouts (e.g., 10), logging a warning instead of exiting on the first dropped frame.

### 4.3 Critical Bug — Hardcoded Pixel Inspection Line Breaks 5MP Camera
`origin/vision`'s `ConveyorTracker` defaults to `inspection_line_y: int = 240` (assuming 480p). On a 5MP Hikrobot **MV-CE050-30UC** (`2448 × 2048`), `y = 240` sits at the top 11.7% of the frame instead of the center.

**Fix:** Keep `main`'s normalized fractional `inspection_line_y: float = 0.5` (`int(args.inspection_line * frame_h)`), which scales cleanly across 480p webcams, 1080p cameras, and 5MP Hikrobot cameras.

### 4.4 Recommended MVS SDK Hardening
1. **Explicit `--camera-serial` in `auto` mode:** If a user specifies `--camera-backend auto --camera-serial DA0000002` and no MVS camera/SDK is detected, `create_camera_source` silently falls back to `OpenCVCameraSource(source="0")` (the laptop webcam). When `serial_number` is explicitly provided, raise an error instead of silently opening the wrong camera.
2. **Check `MV_CC_Set*` return codes:** `Width`, `Height`, `AcquisitionFrameRate`, `ExposureTime`, `Gain`, and `TriggerMode` currently ignore non-zero return codes. On Hikrobot cameras, `Width`/`Height` often fail silently if not aligned to sensor increments or if `OffsetX`/`OffsetY != 0`. Log a clear warning when any parameter call returns non-zero.
3. **GigE Optimal Packet Size:** Since `MV_GIGE_DEVICE` is explicitly supported, call `MV_CC_GetOptimalPacketSize()` and `MV_CC_SetIntValue("GevSCPSPacketSize", pkt_size)` when `device_info.transport == "GigE"` to avoid frame drops over Ethernet.
4. **MVS SDK v4.x Initialization:** Newer MVS v4.x bindings expect `MvCamera.MV_CC_Initialize()` before enumerating devices (and `MV_CC_Finalize()` on exit). Guard with `hasattr(MvCamera, "MV_CC_Initialize")` for backward compatibility with MVS v3.x and mocks.
5. **`ctypes` Pointer Safety in `_convert_via_sdk`:** Use `ctypes.cast(dst_buf, ctypes.POINTER(ctypes.c_ubyte))` when assigning `param.pDstBuffer`.

---

## 5. Regressions Against Repository Guardrails & Tooling

### 5.1 ESP32 Firmware (`firmware_esp32/firmware_esp32.ino`)
- Reintroduces blocking `delay(500)` in `setup()` — fails `main`'s `test_firmware_no_blocking_delay`.
- Retains `Preferences` / `preferences.putString` (`simpanEntryNVS`) — violates `AGENTS.md` & `REMEDIATION_PLAN_AI.md` and fails `main`'s `test_firmware_no_nvs_writes_in_loop`.
- Missing `main`'s negative-angle handling fix (`857cdd4`).

### 5.2 Windows Batch Launchers (`06_Launchers/*.bat` & `TEST_OFFLINE.bat`)
- In `1_UJI_OFFLINE.bat` through `5_TEST_UART_ESP32.bat` and `TEST_OFFLINE.bat`:
  ```bat
  if exist "%~dp0..\.venv\Scripts\python.exe" set PYTHON_CMD=%~dp0..\.venv\Scripts\python.exe
  if defined CONDA_PREFIX if exist "%CONDA_PREFIX%\python.exe" set PYTHON_CMD=%CONDA_PREFIX%\python.exe
  ```
  `CONDA_PREFIX` runs *after* `.venv`, so an active Conda environment overrides the local `.venv` (the opposite of the comment and `main`'s `b05fbfb` fix).
- `6_UJI_VIDEO.bat` was not updated to resolve `.venv`.
- `3_UJI_REALTIME.bat` still says `UART ESP32` instead of `UART STM32 (MOTION DIAGNOSTICS)`.

### 5.3 Linter Compliance (`ruff check --config ruff.toml`)
`main` passes with **0 errors**. `origin/vision` fails with **111 errors** across `VisionSystem/`:
- `1 × F821` (undefined `time` in `5_test_single_image.py`)
- `12 × BLE001` (blind `except Exception`)
- `1 × S110` (`try`-`except`-`pass`)
- `23 × F541` (f-strings without placeholders)
- `17 × UP006`, `3 × UP035`, `1 × UP045` (legacy `List`/`Dict`/`Tuple`/`Optional` typing instead of Python 3.10+ syntax)
- `17 × I001` (unsorted imports), `15 × F401` (unused imports), `6 × RUF059`, `4 × RUF046`, `3 × FURB122`, `3 × F841`, `2 × RUF002`, `1 × RUF013`, `1 × RUF012`, `1 × C414`.

*(Note: `utils/camera_source.py` alone has **0 `ruff` errors** and **0 `ty` errors** — nice job on that file!)*

---

## 6. How to Fix `vision` Branch Cleanly (Recommended Workflow)

Do **not** try to resolve the 15 conflicts from `52730f8`. Instead, start cleanly from `main` and bring over only the camera feature from `a4a5332`:

```powershell
# 1. Fetch latest main and create a clean branch from origin/main
git fetch origin
git checkout -b vision-camera-sdk origin/main

# 2. Bring over only the new camera_source.py from a4a5332
git checkout a4a5332 -- VisionSystem/04_Source_Code/utils/camera_source.py
```

Then apply these targeted edits on top of `main`:

1. **`VisionSystem/04_Source_Code/utils/camera_source.py`**:
   - Fix `_build_bayer_map()` to use `COLOR_BAYER_{RGGB,GRBG,GBRG,BGGR}2BGR`.
   - Raise `RuntimeError` if `serial_number` is given in `auto` mode and no MVS camera is found.
   - Warn on non-zero `MV_CC_Set*` return codes, add GigE `MV_CC_GetOptimalPacketSize`, guard optional `MV_CC_Initialize`/`MV_CC_Finalize`, and cast `dst_buf` via `ctypes.cast`.
2. **`VisionSystem/04_Source_Code/utils/__init__.py`**:
   - Export `BaseCameraSource`, `HikrobotDeviceInfo`, `HikrobotMVSCameraSource`, `OpenCVCameraSource`, `create_camera_source`, and `list_hikrobot_devices` alongside `main`'s existing exports.
3. **`VisionSystem/04_Source_Code/4_detect_realtime.py`**:
   - Keep `main`'s `KoneksiUART`, `uart.kirim_deteksi(...)`, `PixelToConveyorMapper`, and fractional `ConveyorTracker`.
   - Replace `cv2.VideoCapture` with `create_camera_source(...)` and add the new CLI flags (`--camera-backend`, `--camera-serial`, `--sdk-path`, `--width`, `--height`, `--fps`, `--exposure`, `--gain`, `--pixel-format`, `--list-cameras`).
   - Handle transient `cap.read()` timeouts gracefully for SDK cameras instead of exiting on the first timeout.
   - *(Optional)* If you want to port the `min_frames_before_eval` / best-confidence / IoU matching heuristics from your `ConveyorTracker`, port them onto `main`'s fraction-based `ConveyorTracker` without breaking its API or tests.
4. **`VisionSystem/06_Launchers/3_UJI_REALTIME.bat`**:
   - Add your `[1] Auto / [2] OpenCV / [3] Hikrobot MVS SDK` menu onto `main`'s existing `.venv`-first launcher template (keep the `STM32 (MOTION DIAGNOSTICS)` title).
5. **`VisionSystem/tests/verify_vision_system.py`**:
   - Port `TestCameraSource` into `main`'s `verify_vision_system.py`.
   - Add a **non-uniform color Bayer test** (e.g., pure-red / pure-blue 2×2 Bayer tiles for all 4 formats) asserting `BGR == [0, 0, 255]` for red so R/B swaps can never regress.
6. **Reset the old `vision` branch** once verified (or open a PR from `vision-camera-sdk`).

---

## 7. Pre-Merge Verification Checklist

All commands below must pass with exit code `0` from the repository root before merging to `main`:

- [ ] `uv run --project VisionSystem python VisionSystem\tests\verify_vision_system.py` (all existing 30 tests + new `TestCameraSource` + color Bayer checks pass)
- [ ] `uv run --project VisionSystem pytest VisionSystem\tests` (all 14 `test_diag_transport.py` STM32 binary transport tests pass)
- [ ] `ruff check VisionSystem` (0 lint errors against root `ruff.toml`)
- [ ] `git diff main -- MotorControls/ VisionSystem/04_Source_Code/firmware_esp32/ VisionSystem/04_Source_Code/utils/uart_handler.py VisionSystem/04_Source_Code/utils/diag_receiver.py VisionSystem/04_Source_Code/utils/vision_command.py` is empty (no unintended protocol/firmware regressions)
- [ ] No duplicate top-level `SERVO/` directory re-added
- [ ] Clean fast-forward / conflict-free merge into `main`
