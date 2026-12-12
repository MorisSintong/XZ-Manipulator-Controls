# VisionSystem 8-Orientation 360° Live Hardware Qualification — Hikrobot MV-CE050-30UC (2026-12-12)

Empirical, multi-orientation hardware bench characterization of the **`VisionSystem/`** perception pipeline running on the live **Hikrobot `MV-CE050-30UC`** (5 MP USB3 Vision industrial color camera, serial `00DA4619026`) via the official **MVS SDK (`BayerGR8`, `MV_GrabStrategy_LatestImagesOnly`)**, Ultralytics YOLO (`VisionSystem/03_Models/best.pt`), two-sided background-deviation continuous orientation estimation (`BG_DIFF + taper_mass`, commit `5e7980d`), and 18-byte CRC16-CCITT binary packet serialization.

All **8 orientations (`0°, 45°, 90°, 135°, 180°, 225°, 270°, 315°`)** were captured live (`50` frames per pose = **`400` total live frames**, **`16,400` scalar telemetry fields** across 41 CSV columns) with **`0` lost USB3 packets**, **`400/400` (`100.0%`) detections**, **`400/400` valid 18-byte CRC16 frames**, and **`0` polarity flips** across the full $360^\circ$ sweep.

- **Quantitative Summary:** [`summary.json`](summary.json) (full hardware config, per-pose statistics, pure vs. end-to-end breakdown)
- **Raw Per-Pose 41-Column Datasets (`50` frames each):**
  - [`poses/P01_000deg.csv`](poses/P01_000deg.csv) (`0°` — Kaki Bawah)
  - [`poses/P02_045deg.csv`](poses/P02_045deg.csv) (`45°` — Kaki Bawah-Kanan)
  - [`poses/P03_090deg.csv`](poses/P03_090deg.csv) (`90°` — Kaki Kanan)
  - [`poses/P04_135deg.csv`](poses/P04_135deg.csv) (`135°` — Kaki Atas-Kanan)
  - [`poses/P05_180deg.csv`](poses/P05_180deg.csv) (`180°` — Kaki Atas / Terbalik)
  - [`poses/P06_225deg.csv`](poses/P06_225deg.csv) (`225°` — Kaki Atas-Kiri)
  - [`poses/P07_270deg.csv`](poses/P07_270deg.csv) (`270°` — Kaki Kiri)
  - [`poses/P08_315deg.csv`](poses/P08_315deg.csv) (`315°` — Kaki Bawah-Kiri)
- **Visual Evidence per Pose:** [`snapshots/`](snapshots/) (`*_raw.png`, `*_annotated.png`, and 2×3 `*_roi_debug.png` montages)

---

## Executive Overview

![VisionSystem 8-Orientation 360° Live Hardware Qualification Overview](fig_v0_vision_overview.png)

### Hardware Setup & Transport Audit (MVS SDK Camera Characterization)

Before the 8-orientation sweep, the **Hikrobot `MV-CE050-30UC`** was qualified across pixel formats, hardware ROI offsets, exposure/gain, white-balance lock, and grab strategies:

| Setup Profile | Resolution (`OffsetX,Y`) | Pixel Format | Exposure / Gain / WB | Measured FPS | Drop / Lost | Mean Brightness | Laplacian Sharpness |
| :--- | :---: | :---: | :---: | ---: | :---: | ---: | ---: |
| Full 5 MP Default | `2592×1944` (`0, 0`) | `BayerGR8` (`0x01080008`) | Auto / Auto / Auto | `11.16 FPS` | `8 / 0` | `26.4` | `23.1` |
| Full 5 MP `BGR8Packed` | `2592×1944` (`0, 0`) | `BGR8Packed` (`0x02180015`) | Auto / Auto / Auto | `8.46 FPS` | `7 / 0` | `26.1` | `77.7` |
| Full 5 MP Tuned | `2592×1944` (`0, 0`) | `BayerGR8` (`0x01080008`) | `25 ms` / `8 dB` / `Off` | `11.62 FPS` | `10 / 0` | `51.2` | `73.7` |
| Conveyor ROI `1280×960` | `1280×960` (`800, 100`) | `BayerGR8` (`0x01080008`) | `25 ms` / `8 dB` / `Off` | **`26.57 FPS`** (`24.85` w/ YOLO) | **`0 / 0`** | `55.9` | **`118.1`** (`5.1×`) |
| Fast ROI `1280×720` | `1280×720` (`800, 200`) | `BayerGR8` (`0x01080008`) | `15 ms` / `12 dB` / `Off` | **`30.59 FPS`** | **`0 / 0`** | `52.9` | **`124.5`** (`5.4×`) |
| **8-Pose Full-Circle ROI** | **`1600×1400` (`640, 150`)** | **`BayerGR8` (`0x01080008`)** | **`25 ms` / `8 dB` / `Off`** | **`14.23 FPS`** *(w/ GUI + Laplacian + CSV)* | **`0` lost** | `~55` | `~118` |

- **Bayer Color Fidelity Confirmed on Hardware:** Comparing 8-bit `BayerGR8` OpenCV 4-letter demosaicing against native 24-bit `BGR8Packed` yielded `|ΔB| = 0.13`, `|ΔR| = 0.87` out of `255` — proving zero R/B channel swap while achieving **+32% higher frame rate** at 1/3 USB3 bandwidth.
- **SDK Lifecycle Stability:** Passed consecutive open/read/release cycles across both `backend="auto"` and explicit `serial_number="00DA4619026"` with zero handle leaks (`MV_CC_Initialize` / `MV_CC_Finalize` once per process).

---

## Live Hardware Discoveries & Remediations

### Discovery #1 (Remediated in `5e7980d`): Dark-on-Dark Otsu/PCA Failure
During initial live testing of a black electrolytic capacitor on the black matte conveyor belt (`mean_brightness = 26.2`), the legacy one-sided Otsu segmentation rejected both masks (`BINARY_INV` `99.34% > 90%`, `BINARY` `1.37% < 5%`) and fell back to unsegmented grayscale PCA without polarity resolution, reporting **`358.92°` (`BENAR / PASS`)** for an upside-down `~167°` `Elco_Salah` capacitor.

Replacing it with **two-sided MAD-trimmed border-plane deviation (`BG_DIFF`) + binary-moment PCA + hybrid `taper_mass`/brightness polarity** (`5e7980d`) eliminated the failure completely:

| Metric on Live Dark Capacitor over Dark Belt | Legacy Otsu + Raw PCA (`e269024`) | Remediated `BG_DIFF + taper_mass` (`5e7980d`) |
| :--- | ---: | ---: |
| **Segmentation Success Rate (400 Live Frames)** | `0%` (fell back to raw-gray PCA) | **`100.0%` (`400 / 400`)** |
| **Measured Angle on Upside-Down `~167°` Capacitor** | `358.92°` (**false `PASS`**, `~192°` error) | **`165.22° – 167.33°`** (`SALAH`, `1σ = 0.096°`) |
| **Polarity Flips Across Full 360° Sweep (8 Poses)** | Deterministic flip on `(90°, 270°)` | **`0 / 400` (`0.0%`)** |
| **Per-ROI Compute Latency (CPU)** | `17.34 ms` | **`2.50 – 3.75 ms`** (**4.6–6.9× faster**) |

### Discovery #2 (Uncovered by 8-Orientation Sweep): YOLO Diagonal-Class Collapse
While **`angle_calculator.py` (`BG_DIFF + taper_mass`)** successfully segmented and resolved continuous orientation across **all 8/8 orientations (`400/400` frames, `0` polarity flips)**, the deployed YOLO weights (`best.pt`, trained on `Kapasitor_Labeling_1500`) exhibited a **100% diagonal misclassification**:

- **Orthogonal poses (`0°, 90°, 180°, 270°`):** **`199 / 200` frames (`99.5%`)** classified correctly as `Elco_Benar` (`0°`) or `Elco_Salah` (`90°, 180°, 270°`).
- **Diagonal poses (`45°, 135°, 225°, 315°`):** **`200 / 200` frames (`100.0%`)** misclassified as **`Bukan_Elco`** (`86.6% – 91.1%` confidence), causing `evaluasi_qc_dan_servo()` to reject the capacitor and output `0.0°` (`BUKAN ELCO (REJECT)`).
- **Single-Frame Glitch Rejection Verified (`P05_180deg`):** On frame #14 of `P05_180deg`, YOLO momentarily misclassified the upright `180°` capacitor as `Bukan_Elco` (1/50 frames, driving raw angle to `0.0°` / `+177.5°` jump), while `ConveyorTracker`'s **5-frame `circular_median_deg` window completely rejected the glitch** (keeping `angle_cmed5_deg` locked within `±0.5°` of `182.5°`).
- **Actionable Root Cause & Next Step:** Because `angle_calculator.py` already resolves all 8 orientations cleanly with `0` polarity flips, fixing full-$360^\circ$ end-to-end sorting requires **retraining `best.pt` with diagonal capacitor samples and full-rotation augmentation** (e.g. `degrees=180` / rotated `Elco_Salah` crops at `45°, 135°, 225°, 315°` captured directly via `tools/capture_dataset.py --camera-backend sdk`).

---

## 1. Per-Orientation Accuracy & Repeatability Matrix (`400` Live Frames)

> *Note: Capacitor placement at each 45° protractor guide was performed manually by hand without a mechanical indexing jig; therefore `Pure Angle vs. Nominal Mark` includes manual placement offset (`±0.3°` to `±10.7°` visually verified in Figure 5), whereas `Elco-Only 1σ` and `p2p` measure pure sensor + algorithm repeatability.*

| Pose ID | Target Mark | YOLO Class (`n/50`) | Mean Conf | End-to-End `cmed` | Elco-Only `1σ` / `p2p` | **Pure `angle_calculator`** | Pure Err vs. Manual Mark | Flips | CRC16 |
| :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| **`P01_000deg`** | `0.0°` (Bawah) | `Elco_Benar` (`50/50`) | `81.6%` | **`359.38°`** | **`0.277°`** / `1.15°` | **`359.67°`** | `-0.33°` | `0` | `50/50` |
| **`P02_045deg`** | `45.0°` (Bawah-Kanan) | `Bukan_Elco` (`50/50`)* | `91.1%` | `0.00°`* | — | **`38.86°`** | `-6.14°` | `0` | `50/50` |
| **`P03_090deg`** | `90.0°` (Kanan) | `Elco_Salah` (`50/50`) | `92.6%` | **`88.29°`** | **`0.430°`** / `1.66°` | **`87.25°`** | `-2.75°` | `0` | `50/50` |
| **`P04_135deg`** | `135.0°` (Atas-Kanan) | `Bukan_Elco` (`50/50`)* | `87.1%` | `0.00°`* | — | **`124.28°`** | `-10.72°` | `0` | `50/50` |
| **`P05_180deg`** | `180.0°` (Atas) | `Elco_Salah` (`49/50`), `Bukan_Elco` (`1`) | `68.4%` | **`182.52°`** | **`0.286°`** / `1.55°` | **`182.57°`** | `+2.57°` | `0` | `50/50` |
| **`P06_225deg`** | `225.0°` (Atas-Kiri) | `Bukan_Elco` (`50/50`)* | `86.6%` | `0.00°`* | — | **`227.70°`** | `+2.70°` | `0` | `50/50` |
| **`P07_270deg`** | `270.0°` (Kiri) | `Elco_Salah` (`50/50`) | `74.5%` | **`267.30°`** | **`0.557°`** / `2.36°` | **`267.36°`** | `-2.64°` | `0` | `50/50` |
| **`P08_315deg`** | `315.0°` (Bawah-Kiri) | `Bukan_Elco` (`50/50`)* | `91.0%` | `0.00°`* | — | **`319.46°`** | `+4.46°` | `0` | `50/50` |
| **Summary** | **8× 45° Full 360°** | **Ortho `199/200` Elco; Diag `0/200`*** | **`84.1%`** | **4/4 Ortho OK** | **Mean `0.388°` (`1σ`)** | **8/8 Continuous OK** | **MAE `4.04°` (hand)** | **`0/400`** | **`400/400`** |

*\*Diagonal poses were rejected as `Bukan_Elco` by YOLO (`best.pt`), bypassing angle output in `evaluasi_qc_dan_servo()`. The **Pure `angle_calculator`** column evaluates `analisis_sudut_kontur()` directly on the identical recorded YOLO ROI crop.*

![Figure 1: 360° Continuous Angle Accuracy](fig_v1_orientation_360_accuracy.png)

---

## 2. Frame-by-Frame Repeatability & Circular-Median Glitch Rejection

Across all stationary orthogonal poses (`0°, 90°, 180°, 270°`), frame-to-frame angular jitter stayed between **`0.277°` and `0.557°` (`1σ`)** with peak-to-peak spreads of `1.15° – 2.36°` (well within the `±2.5°` thesis requirement). On `P05_180deg`, the single-frame YOLO `Bukan_Elco` misclassification (raw `-177.5°` jump) was **100% suppressed** by `circular_median_deg` (`angle_window = 5`).

![Figure 2: Frame-by-Frame Repeatability & Circular-Median Glitch Rejection](fig_v2_repeatability_and_stability.png)

---

## 3. Two-Sided `BG_DIFF` Segmentation & `taper_mass` Polarity Margins

Every single frame across all 8 poses (**`400 / 400` frames**) segmented cleanly via **`BG_DIFF + taper_mass`** with **zero Otsu or PCA fallbacks** and **`mass_ratio` strictly above the `1.45×` threshold** (`min = 1.529×` at `90°`, up to `12.72×` mean at `135°`):

| Pose ID | Method (`50/50`) | `b_lead` Mean | `b_body` Mean | Luminance Contrast | `mass_ratio` Mean | `mass_ratio` Min (`> 1.45×`) | Centroid `1σ` (`cx` / `cy` px) |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `P01_000deg` | `BG_DIFF+taper_mass` | `118.45` | `63.29` | `55.16` | `4.79×` | `3.98×` | `0.30` / `0.37` |
| `P02_045deg` | `BG_DIFF+taper_mass` | `104.53` | `53.95` | `50.58` | `7.56×` | `7.31×` | `0.34` / `5.30` |
| `P03_090deg` | `BG_DIFF+taper_mass` | `45.28` | `55.34` | `10.06` | `1.63×` | **`1.53×`** | `0.32` / `0.37` |
| `P04_135deg` | `BG_DIFF+taper_mass` | `100.55` | `52.17` | `48.37` | **`12.72×`** | `11.96×` | `0.40` / `1.21` |
| `P05_180deg` | `BG_DIFF+taper_mass` | `108.79` | `68.48` | `40.31` | `5.68×` | `1.88×` | `1.66` / `23.59`* |
| `P06_225deg` | `BG_DIFF+taper_mass` | `91.71` | `51.62` | `40.09` | `5.63×` | `4.87×` | `1.75` / `43.71` |
| `P07_270deg` | `BG_DIFF+taper_mass` | `122.28` | `57.63` | `64.66` | `6.08×` | `4.18×` | `9.28` / `0.37` |
| `P08_315deg` | `BG_DIFF+taper_mass` | `121.57` | `52.68` | `68.90` | `7.39×` | `5.89×` | `0.96` / `32.70` |

*\*Note on `P03_090deg`: `b_lead = 45.28 < b_body = 55.34` because specular glare on the horizontal black body exceeded the thin wire mean brightness — yet **`taper_mass` (`1.63× > 1.45×`) still resolved polarity 50/50 with 0 flips**, proving why hybrid `taper_mass` is essential over pure brightness comparison.*

![Figure 3: Segmentation & Polarity Margins](fig_v3_segmentation_polarity_margins.png)

---

## 4. Pipeline Latency, Inter-Frame Timing & USB3 Transport Audit

- **USB3 Vision Transport:** **`0` lost packets** across all 400 frames (`BayerGR8`, `LatestImagesOnly`).
- **Core Vision Compute Budget (CPU, `1600×1400` ROI):**
  - SDK Capture (`BayerGR8` demosaic): **`3.10 ms`** mean
  - Ultralytics YOLO inference (CPU): **`25.65 ms`** mean
  - `angle_calculator.py` (`BG_DIFF + PCA`): **`3.09 ms`** mean
  - **Core compute sum = `31.84 ms` (~`31.4 Hz` headroom)**; on headless `1280×960` conveyor ROI (without per-frame 5 MP Laplacian/CSV recording overhead), verified live end-to-end throughput reached **`24.85 FPS`**.

![Figure 4: Pipeline Latency & Timing Audit](fig_v4_timing_latency_and_transport.png)

---

## 5. Visual Evidence — Cropped Contact Sheet & Operator UI (`4_detect_realtime.py`)

### 5A. Cropped Multi-Orientation Contact Sheet (YOLO vs. Pure `angle_calculator`)
![Figure 5: Live Visual Evidence Contact Sheet Across All 8 Orientations](fig_v5_visual_evidence_contact_sheet.png)

### 5B. Full Operator UI Evidence (`4_detect_realtime.py` HUD + Inspection Line + QC Overlay)
![Figure 7: Live 4_detect_realtime.py Operator UI Evidence Across All 8 Orientations](fig_v7_realtime_ui_sheet.png)

---

## 6. Visual Evidence — `debug_angle_roi.py` 2×3 Diagnostic UI (All 8 Poses)

Each 2×3 panel below shows the exact internal pipeline state of `angle_calculator.py` (`BG_DIFF + taper_mass` vs. legacy Otsu) on the live ROI crop of every orientation:
- `(1) ROI asli`: original crop with yellow `body` marker, red `lead` marker, and green polarity vector
- `(2) Gray + Blur 5×5`: smoothed luminance channel
- `(3) Mask BG_DIFF *`: two-sided MAD border-plane foreground silhouette (solid body + thin splayed leads)
- `(4) Otsu BINARY_INV`: legacy Otsu mask (failing `>90%` white on dark-on-dark belt)
- `(5) Kontur + sumbu mayor`: extracted silhouette contour (green) and binary-moment PCA major axis (red)
- `(6) Metrik`: live QC class, angle, deviation, servo CW correction, luminance contrast, and active method

![Figure 6: debug_angle_roi.py 2×3 Diagnostic UI Evidence Across All 8 Orientations](fig_v6_roi_debug_ui_sheet.png)

---

## 7. Per-Pose Full-Resolution UI Evidence Gallery (`P01`–`P08`)

| Pose | Live Operator UI (`4_detect_realtime.py`) | Diagnostic UI (`debug_angle_roi.py` 2×3) | Raw & CSV |
| :---: | :---: | :---: | :--- |
| **`P01_000deg`**<br>`0°` (Bawah)<br>`Elco_Benar`<br>`359.38°` | ![P01 UI](snapshots/P01_000deg_ui_realtime.png) | ![P01 ROI Debug](snapshots/P01_000deg_roi_debug.png) | [CSV](poses/P01_000deg.csv)<br>[Raw](snapshots/P01_000deg_raw.png)<br>[UI](snapshots/P01_000deg_ui_realtime.png)<br>[Debug](snapshots/P01_000deg_roi_debug.png) |
| **`P02_045deg`**<br>`45°` (Bawah-Kanan)<br>`Bukan_Elco`*<br>Pure `38.86°` | ![P02 UI](snapshots/P02_045deg_ui_realtime.png) | ![P02 ROI Debug](snapshots/P02_045deg_roi_debug.png) | [CSV](poses/P02_045deg.csv)<br>[Raw](snapshots/P02_045deg_raw.png)<br>[UI](snapshots/P02_045deg_ui_realtime.png)<br>[Debug](snapshots/P02_045deg_roi_debug.png) |
| **`P03_090deg`**<br>`90°` (Kanan)<br>`Elco_Salah`<br>`88.29°` | ![P03 UI](snapshots/P03_090deg_ui_realtime.png) | ![P03 ROI Debug](snapshots/P03_090deg_roi_debug.png) | [CSV](poses/P03_090deg.csv)<br>[Raw](snapshots/P03_090deg_raw.png)<br>[UI](snapshots/P03_090deg_ui_realtime.png)<br>[Debug](snapshots/P03_090deg_roi_debug.png) |
| **`P04_135deg`**<br>`135°` (Atas-Kanan)<br>`Bukan_Elco`*<br>Pure `124.28°` | ![P04 UI](snapshots/P04_135deg_ui_realtime.png) | ![P04 ROI Debug](snapshots/P04_135deg_roi_debug.png) | [CSV](poses/P04_135deg.csv)<br>[Raw](snapshots/P04_135deg_raw.png)<br>[UI](snapshots/P04_135deg_ui_realtime.png)<br>[Debug](snapshots/P04_135deg_roi_debug.png) |
| **`P05_180deg`**<br>`180°` (Atas)<br>`Elco_Salah`<br>`182.52°` | ![P05 UI](snapshots/P05_180deg_ui_realtime.png) | ![P05 ROI Debug](snapshots/P05_180deg_roi_debug.png) | [CSV](poses/P05_180deg.csv)<br>[Raw](snapshots/P05_180deg_raw.png)<br>[UI](snapshots/P05_180deg_ui_realtime.png)<br>[Debug](snapshots/P05_180deg_roi_debug.png) |
| **`P06_225deg`**<br>`225°` (Atas-Kiri)<br>`Bukan_Elco`*<br>Pure `227.70°` | ![P06 UI](snapshots/P06_225deg_ui_realtime.png) | ![P06 ROI Debug](snapshots/P06_225deg_roi_debug.png) | [CSV](poses/P06_225deg.csv)<br>[Raw](snapshots/P06_225deg_raw.png)<br>[UI](snapshots/P06_225deg_ui_realtime.png)<br>[Debug](snapshots/P06_225deg_roi_debug.png) |
| **`P07_270deg`**<br>`270°` (Kiri)<br>`Elco_Salah`<br>`267.30°` | ![P07 UI](snapshots/P07_270deg_ui_realtime.png) | ![P07 ROI Debug](snapshots/P07_270deg_roi_debug.png) | [CSV](poses/P07_270deg.csv)<br>[Raw](snapshots/P07_270deg_raw.png)<br>[UI](snapshots/P07_270deg_ui_realtime.png)<br>[Debug](snapshots/P07_270deg_roi_debug.png) |
| **`P08_315deg`**<br>`315°` (Bawah-Kiri)<br>`Bukan_Elco`*<br>Pure `319.46°` | ![P08 UI](snapshots/P08_315deg_ui_realtime.png) | ![P08 ROI Debug](snapshots/P08_315deg_roi_debug.png) | [CSV](poses/P08_315deg.csv)<br>[Raw](snapshots/P08_315deg_raw.png)<br>[UI](snapshots/P08_315deg_ui_realtime.png)<br>[Debug](snapshots/P08_315deg_roi_debug.png) |

---

## Reproduction & Recommended Live Camera Command

Run `4_detect_realtime.py` on the live **Hikrobot `MV-CE050-30UC`** using the qualified MVS SDK profile:

```powershell
cd D:\XZ-Manipulator-Controls
uv run --project VisionSystem python VisionSystem\04_Source_Code\4_detect_realtime.py `
  --camera-backend sdk --camera-serial 00DA4619026 `
  --width 1280 --height 960 --offset-x 800 --offset-y 100 `
  --exposure 25000 --gain 8 --wb-auto Off --grab-strategy latest `
  --no-uart
```
