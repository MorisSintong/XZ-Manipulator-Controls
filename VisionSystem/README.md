# Subsistem VisionSystem

Pipeline *machine vision* untuk inspeksi kualitas (*Quality Control*) kapasitor elektrolit secara *real-time*, estimasi sudut orientasi polaritas kontinu $[0^\circ, 360^\circ)$, pelacakan objek konveyor (*one-shot debounce* dengan *circular-median angle smoothing*), kalibrasi homography piksel-ke-milimeter, dan pengiriman telemetri UART biner ber-CRC16 ke pengendali gerak **STM32H723ZET6** (`BIGTREETECH SKR Octopus Pro V1.1`).

---

## 1. Ringkasan & Arsitektur Pipeline

**VisionSystem** menjalankan inspeksi optik otomatis (*Automated Optical Inspection*) dari kamera *overhead* di atas ban berjalan (*conveyor*):

1. **Akuisisi Kamera (`camera_source.py`):** Mendukung kamera industri **Hikrobot `MV-CE050-30UC`** melalui MVS SDK (preset produksi tersimpan di `camera_config.json` & flash `UserSet1`: `BayerGR8`, Hardware Binning 2×2 `1296×972`, `ExposureTime = 8 ms`, `Gain = 0 dB`, `LatestImagesOnly`, `28.86 FPS` live) maupun *fallback* kamera OpenCV (`--camera-backend auto|sdk|opencv`).
2. **Deteksi Objek (`yolo26n` + CUDA Graph):** Mendeteksi kapasitor elektrolit (`Kapasitor_Elco_Orientas_Benar`, `Kapasitor_Orientasi_Salah`) dan `Bukan_Kapasitor` (`03_Models/best.pt`, `--conf 0.55` default) dengan akselerasi **FP32 `torch.cuda.CUDAGraph`** (`10.30 ms` mean pada GTX 1660 Ti, paritas bit-identik terhadap eager FP32).
3. **Estimasi Sudut, Polaritas & Diameter Kontinu (`angle_calculator.py`):** Menggunakan `extract_padded_roi` + segmentasi dua-sisi `BG_DIFF` (*fallback* Otsu) + PCA + polaritas hibrida `taper_mass`/kecerahan untuk sudut $[0^\circ, 360^\circ)$ (**`DEFAULT_SUDUT_REF = 0.0°`** kompas: kaki ATAS = `BENAR`; lulus 7-fase kualifikasi `2026-12-19`: **`99.80%`** akurasi 4-kelas pada 500 frame live, **`0/400`** flip, `1σ = 0.11°–0.43°`). Juga mengestimasi **diameter bodi kapasitor (mm)** untuk *size bucket* diskrit (`SMALL ≤ 8.5 mm`, `MEDIUM ≤ 12.5 mm`, `LARGE > 12.5 mm`) yang dapat dikirim di `class_id` bits `4..5` (`--enable-size-buckets`).
4. **Pelacakan Spasial, Pass-Through QC & Antrean FIFO (`conveyor_tracker.py`, `4_detect_realtime.py`):** Pelacakan *centroid* aliran konveyor (`--flow-dir down` default) dengan *latch one-shot*, **circular-median angle smoothing (`--angle-window 5`)**, **pass-through QC** (*default* membiarkan `Elco_Benar` lewat tanpa di-pick kecuali `--pick-pass`), antrean FIFO 16-entri perintah *pick* saat STM32 sibuk, serta pencatatan sesi otomatis (`vision_events.csv`, `stm32_diag.csv`, `session_meta.json`).
5. **Transformasi Koordinat Piksel $\to$ Milimeter (`uart_protocol.py`):** Memuat otomatis matriks **homography $3\times 3$ terkalibrasi di konveyor** ([`homography.json`](homography.json), **`RMS = 0.116 mm`** pada `2026-12-23` memakai [`calibration_grid_a4.pdf`](calibration_grid_a4.pdf) + `tools/interactive_homography.py`; lihat [`05_Hasil_Pengujian/HOMOGRAPHY_CALIBRATION_NOTES.md`](05_Hasil_Pengujian/HOMOGRAPHY_CALIBRATION_NOTES.md)), atau *fallback* linear (`--px-per-mm-x`/`--px-per-mm-y`).
6. **Pengiriman Telemetri Biner (`uart_handler.py`, `diag_receiver.py`):** Membungkus target ke dalam frame biner **18 byte + CRC16-CCITT** dan mengirimkannya ke **STM32H723ZET6** (`XZ-Firmware` / `motion_diagnostics`) melalui **USB-C CDC** atau `USART2` (`PD5`/`PD6` pada `J26`).

```mermaid
flowchart LR
    A[Kamera Overhead] --> B[Deteksi YOLO<br/>ROI Bounding Box]
    B --> C[angle_calculator.py<br/>minAreaRect/PCA + Polaritas]
    C --> D[ConveyorTracker<br/>One-Shot + Circular Median]
    D --> E[PixelToConveyorMapper<br/>Linear / Homography 3x3]
    E --> F[UART Biner 18B + CRC16<br/>STM32H723ZET6 SKR]
```

---

## 2. Struktur Direktori

```text
VisionSystem/
├── README.md                      # Panduan subsistem ini (Bahasa Indonesia)
├── REMEDIATION_PLAN_AI.md         # Baseline remediasi & aturan regresi (selesai)
├── pyproject.toml                 # Manifes dependensi Python & paket lokal motion-diagnostics
├── TEST_OFFLINE.bat               # Pintasan cepat pengujian offline
├── 01_Dokumen_TA/                 # Dokumen proposal & spesifikasi Tugas Akhir
├── 04_Source_Code/                # Kode sumber utama Python
│   ├── 1_train.py                 # Pelatihan model YOLO
│   ├── 2_evaluate.py              # Evaluasi Precision, Recall, dan mAP
│   ├── 3_test_offline.py          # Validasi batch offline pada gambar uji
│   ├── 4_detect_realtime.py       # Deteksi real-time, tracking, homography, & streaming UART biner
│   ├── 5_test_single_image.py     # Uji satu gambar + anotasi & opsi kirim UART 18B (--send-uart)
│   ├── 6_test_video.py            # Simulasi stream dari file video (--no-uart untuk mode offline)
│   ├── 7_test_frame_read.py       # Uji keterbacaan frame video (deteksi misread + seek-retry)
│   ├── calibrate_homography.py    # CLI kalibrasi matriks homography 3x3 (px -> mm) ke JSON
│   ├── diagnostik_uart.py         # Probe legacy ASCII ESP32 (bukan protokol biner STM32)
│   ├── test_uart_esp32.py         # Utilitas uji UART (18B biner default; --esp32-ascii untuk legacy)
│   ├── firmware_esp32/            # Sketch jembatan serial ESP32 non-blocking (ACK ASCII saja)
│   └── utils/                     # Modul inti visi & transportasi
│       ├── __init__.py            # Ekspor publik paket utils
│       ├── angle_calculator.py    # Sudut kontinu [0°, 360°), BG_DIFF/Otsu + PCA + polaritas hibrida
│       ├── camera_source.py       # Abstraksi kamera OpenCV & Hikrobot MVS SDK (MV-CE050-30UC)
│       ├── conveyor_tracker.py    # Tracker centroid one-shot + circular-median angle smoothing
│       ├── uart_protocol.py       # Encoder/decoder frame 18B, CRC16, & PixelToConveyorMapper
│       ├── vision_command.py      # Kuantisasi sudut (0.1°), wrapping, & konversi tanda servo
│       ├── uart_handler.py        # Pemilik port serial non-blocking berantrian (KoneksiUART)
│       └── diag_receiver.py       # Decoder balasan biner STM32 & pencatat log CSV/raw
│   └── tools/                     # Alat bantu pengumpulan data & debugging bench
│       ├── capture_dataset.py     # Rekam frame/video dataset + log kecerahan & ketajaman (metadata.csv)
│       ├── debug_angle_roi.py     # Visualisasi step-by-step sudut & polaritas ROI (montase 2x3 + CSV)
│       ├── generate_calibration_grid.py # Generator grid kalibrasi A4 1:1 mm (`calibration_grid_a4.pdf`)
│       └── interactive_homography.py # Kalibrasi homography 3x3 otomatis/klik titik + verifikasi grid mm
├── camera_config.json             # Preset kamera MVS SDK (Binning 2x2 1296x972, exp 8 ms, gain 0 dB)
├── calibration_grid_a4.pdf        # Target cetak 1:1 mm (200x140 mm, 9 titik P1..P9)
├── homography.json                # Matriks homography konveyor terkalibrasi (2026-12-23, RMS 0.116 mm)
├── 05_Hasil_Pengujian/            # Catatan & bukti kalibrasi (`HOMOGRAPHY_CALIBRATION_NOTES.md`, png)
├── 06_Launchers/                  # Launcher .bat Windows portabel (tanpa path hardcoded)
│   ├── 1_UJI_OFFLINE.bat          # Jalankan 3_test_offline.py
│   ├── 2_UJI_SINGLE_IMAGE.bat     # Jalankan 5_test_single_image.py
│   ├── 3_UJI_REALTIME.bat         # Jalankan 4_detect_realtime.py
│   ├── 4_EVALUASI_MODEL.bat       # Jalankan 2_evaluate.py
│   ├── 5_TEST_UART_ESP32.bat      # Jalankan test_uart_esp32.py
│   ├── 6_UJI_VIDEO.bat            # Jalankan 6_test_video.py
│   ├── 7_KUMPUL_DATASET.bat       # Jalankan tools/capture_dataset.py (pengumpul dataset)
│   ├── 8_DEBUG_SUDUT_ROI.bat      # Jalankan tools/debug_angle_roi.py (debugger sudut ROI)
│   └── 9_KALIBRASI_HOMOGRAPHY.bat # Jalankan tools/interactive_homography.py (kalibrasi klik titik)
├── SERVO/                         # Sketch servo ESP32 legacy (lihat peringatan di bawah)
└── tests/                         # Pengujian otomatis offline (58 verify + 42 pytest, tanpa kamera/MCU)
    ├── verify_vision_system.py    # Uji sudut kontinu, circular median, homography, CRC16, tracker, MVS SDK, launcher
    ├── test_diag_transport.py     # Uji transport biner, korelasi, bitmask fault & thread worker
    ├── test_diameter_and_size_buckets.py # Uji estimasi diameter mm & packing size bucket (class_id bits 4..5)
    └── test_debug_tools.py        # Uji otomatis headless untuk alat bantu di 04_Source_Code/tools/
```

> [!CAUTION]
> - `VisionSystem/SERVO/SERVO.ino` adalah sketch *bench* lama yang masih memakai format ASCII `K<id>,S<angle>,R<corr>`, pemanggilan `delay()` yang memblokir, dan penulisan flash NVS di setiap paket.
> - `04_Source_Code/firmware_esp32/firmware_esp32.ino` sudah menghapus `delay()` serta penulisan NVS dan menerima frame biner 18 byte, tetapi hanya membalas dalam format **ASCII** (`ACK:...`), sehingga hanya untuk uji mandiri ESP32 dan **tidak** memenuhi gerbang kesiapan biner (`STATUS`/`HOME_RESULT`) pada `4_detect_realtime.py`.

---

## 3. Instalasi Lingkungan (`uv`)

`VisionSystem/pyproject.toml` mendukung **Python 3.10+** (contoh di bawah memakai Python 3.12) dan secara otomatis memasang paket bersama [`packages/motion_diagnostics`](../packages/motion_diagnostics/README.md) dalam mode *editable*.

Jalankan dari **root repositori**:

```powershell
# 1. Buat VisionSystem\.venv dan pasang dependensi utama (numpy, opencv-python, pyserial, motion-diagnostics, pytest, ruff)
uv sync --project VisionSystem --python 3.12

# 2. Pasang Ultralytics untuk inferensi YOLO (kamera/gambar/video)
#    Catatan: `ultralytics` tidak dideklarasikan di pyproject.toml; jalankan ulang langkah ini setelah `uv sync` biasa
uv pip install --python VisionSystem\.venv\Scripts\python.exe ultralytics

# 3. Verifikasi seluruh pengujian otomatis offline
uv run --project VisionSystem python VisionSystem\tests\verify_vision_system.py
uv run --project VisionSystem pytest VisionSystem\tests
```

> **Prasyarat File Lokal (diabaikan oleh git):**
> - Bobot model YOLO terlatih: `VisionSystem/03_Models/best.pt`
> - Dataset gambar uji (untuk `2_evaluate.py` & `3_test_offline.py`): `VisionSystem/02_Dataset/`

---

## 4. Kalibrasi Homography ($3 \times 3$, Piksel $\to$ mm)

Kalibrasi bidang konveyor telah diselesaikan pada **`2026-12-23`** dan tersimpan di **[`VisionSystem/homography.json`](homography.json)** (`9` titik `P1..P9` dari cetak 1:1 [`calibration_grid_a4.pdf`](calibration_grid_a4.pdf) `200×140 mm`, deteksi otomatis `HoughCircles + fitEllipse`, **`RMS = 0.116 mm`**; catatan lengkap di [`05_Hasil_Pengujian/HOMOGRAPHY_CALIBRATION_NOTES.md`](05_Hasil_Pengujian/HOMOGRAPHY_CALIBRATION_NOTES.md)). `4_detect_realtime.py` **memuat otomatis `VisionSystem/homography.json`** jika ada (isi `--homography none` untuk menonaktifkan).

> **Next To-Do Kalibrasi Bench:** Koordinat `homography.json` masih relatif terhadap titik asal grid `P1 (0,0)` pada bidang sabuk. Sebelum uji pick fisik Stage 4, ukur satu offset datum mesin **`X0`** (posisi nozzle X tepat di `P1`, sehingga `X_machine = X0 + X_grid`), serta evaluasi apakah koreksi paralaks tinggi kapasitor ($h_{\text{cap}}$) diperlukan.

Untuk mengulang kalibrasi jika posisi/fokus kamera bergeser (cetak ulang [`calibration_grid_a4.pdf`](calibration_grid_a4.pdf) pada skala 100%, atau buat ulang lewat `tools/generate_calibration_grid.py`):

```powershell
# Rekomendasi: kalibrasi interaktif langsung dari kamera (simpan ke file kandidat dulu agar tidak menimpa homography.json yang aktif)
uv run --project VisionSystem python VisionSystem\04_Source_Code\tools\interactive_homography.py `
  --camera-backend auto --source 0 --output VisionSystem\homography_candidate.json

# Atau via CLI titik manual (--px dan --mm dipisah ';')
uv run --project VisionSystem python VisionSystem\04_Source_Code\calibrate_homography.py `
  --px "100,100;540,110;560,400;90,390" `
  --mm "0,0;100,0;100,60;0,60" `
  --output VisionSystem\homography_candidate.json
```

---

## 5. Menjalankan Pipeline Vision

### A. Deteksi Real-Time & Pengiriman UART ke STM32

```powershell
# Jalankan deteksi real-time dengan port UART STM32 eksplisit
uv run --project VisionSystem python VisionSystem\04_Source_Code\4_detect_realtime.py --uart-port COM9

# Mode uji kamera + tracking tanpa perangkat keras UART
uv run --project VisionSystem python VisionSystem\04_Source_Code\4_detect_realtime.py --no-uart

# Dengan kalibrasi homography 3x3 & jendela circular-median 5 frame
uv run --project VisionSystem python VisionSystem\04_Source_Code\4_detect_realtime.py `
  --uart-port COM9 --source 0 --inspection-line 0.5 --angle-window 5 --homography VisionSystem\homography.json

# Atau gunakan launcher Windows portabel:
.\VisionSystem\06_Launchers\3_UJI_REALTIME.bat
```

#### Parameter CLI Utama `4_detect_realtime.py`

| Flag | Default | Keterangan |
| :--- | :--- | :--- |
| `--camera-backend` | `auto` | Backend kamera: `auto` (Hikrobot MVS SDK jika terdeteksi, *fallback* OpenCV), `sdk`, atau `opencv` |
| `--source` | `0` | Indeks kamera (`0`, `1`, dst.), URL RTSP, atau path file video |
| `--camera-serial` / `--sdk-path` | `None` | Serial number kamera Hikrobot & path kustom MVS SDK / `MvImport` (`MVCAM_SDK_PATH`) |
| `--width` / `--height` / `--offset-x` / `--offset-y` | `None` | Resolusi & offset ROI hardware kamera SDK (piksel) |
| `--camera-config` | auto (`camera_config.json`) | Path preset JSON kamera SDK (otomatis memuat `camera_config.json` jika ada; isi `none` untuk menonaktifkan) |
| `--binning-x` / `--binning-y` | `None` | Faktor hardware `BinningHorizontal` / `BinningVertical` kamera SDK (mis. `2`) |
| `--fps` / `--exposure` / `--gain` | `None` | Target FPS, *ExposureTime* ($\mu\text{s}$), & *Gain* (dB) manual kamera SDK |
| `--pixel-format` / `--grab-strategy` | `None` / `latest` | Format piksel SDK (default Bayer 8-bit) & strategi buffer (`latest`, `one_by_one`, `latest_images`, `upcoming`) |
| `--wb-auto` / `--user-set` / `--list-cameras` | `None` / `False` | Kunci *BalanceWhiteAuto* (`Off`/`Once`/`Continuous`), muat `UserSet`, atau tampilkan kamera SDK aktif |
| `--weights` / `--imgsz` | `03_Models/best.pt` / `640` | Path bobot model YOLO (`.pt`) & ukuran input inferensi |
| `--conf` / `--iou` | **`0.55`** / `0.45` | Ambang *confidence* deteksi (hasil kualifikasi `2026-12-19`) & *class-agnostic + IoS NMS* |
| `--uart-port` / `--baudrate` | `AUTO` / `115200` | Port serial STM32 (`AUTO` hanya berhasil jika tepat 1 port aktif) |
| `--no-uart` / `--auto-home` | `False` / `False` | Nonaktifkan serial, atau kirim `HOME` (`0x04`) otomatis saat STM32 `UNHOMED` |
| `--pick-pass` | `False` | Ikut kirim `PICK` untuk `Elco_Benar` (class `1`); *default* dibiarkan lewat (*pass-through QC*) |
| `--enable-size-buckets` | `False` | Kirim *size bucket* diameter di `class_id` bits `4..5` (`--size-small-max-mm 8.5`, `--size-medium-max-mm 12.5`) untuk `xz_firmware` |
| `--steps-per-rev` / `--corr-timeout` | `25600` / `25.0` | Microsteps/rev untuk metrik CSV (`25600` = `xz_firmware` 128 µstep) & timeout korelasi balasan STM32 (detik) |
| `--flow-dir` / `--inspection-line` | **`down`** (`up` di launcher) / `0.5` | Arah aliran sabuk (`right`, `left`, `down`, `up`) & posisi garis inspeksi (`0.0..1.0`) |
| `--max-disappeared` / `--max-distance` | `15` / `80.0` | Batas frame hilang & jarak maksimum pencocokan *centroid* antar frame (piksel) |
| `--angle-window` | `5` | Jumlah frame terakhir untuk *circular-median smoothing* sudut saat pemicu |
| `--px-per-mm-x` / `--px-per-mm-y` | `5.0` / `5.0` | Skala linear piksel per mm (dipakai jika `--homography none`) |
| `--homography` | auto (`homography.json`) | Path file homography $3\times 3$ (`.json`/`.npy`; otomatis memuat `VisionSystem/homography.json` bila ada, isi `none` untuk menonaktifkan) |
| `--x-offset-mm` / `--belt-x-min-mm` / `--belt-x-max-mm` / `--belt-margin-mm` | dari `homography.json` | Pengaman batas X (`XSafetyGuard`) untuk sabuk 190 mm + offset `X0` (`X_machine = X0 + X_grid`) |
| `--x-machine-min-mm` / `--x-machine-max-mm` / `--no-x-guard` | `10.0` / `213.5` / `False` | Soft-limit X manipulator (selaras `xz_config.h`, hard span `223.5 mm`) |
| `--window-pos` / `--window-size` | `None` | Posisi `'X,Y'` & ukuran `'W,H'` jendela preview (mis. untuk layar *extend*) |
| `--session-dir` / `--no-log` / `--record-video` | auto / `False` / `False` | Folder log sesi (`vision_events.csv`, `stm32_diag.csv`, `session_meta.json`), matikan log, atau rekam `recording.mp4` |

**Kontrol Keyboard saat Jendela Aktif:** `H` = Home STM32 (`0x04`), `N` = Home+Ack R-Neutral (`0x04 'RN'/'OK'` setelah memutar nozzle R ke netral secara manual), `A` = Abort (`0x03`), `S` = simpan *screenshot* ke `05_Hasil_Pengujian/`, `Q` = keluar.

### B. Pengujian Offline, Video, & Evaluasi Model

```powershell
# Validasi batch pada gambar uji statis
uv run --project VisionSystem python VisionSystem\04_Source_Code\3_test_offline.py

# Evaluasi metrik Precision, Recall, dan mAP
uv run --project VisionSystem python VisionSystem\04_Source_Code\2_evaluate.py

# Simulasi pada file video tanpa perangkat UART
uv run --project VisionSystem python VisionSystem\04_Source_Code\6_test_video.py --video jalur\ke\video.mp4 --no-uart

# Uji satu gambar tunggal
uv run --project VisionSystem python VisionSystem\04_Source_Code\5_test_single_image.py --image jalur\ke\gambar.jpg
```


### C. Alat Bantu Pengumpulan Data & Debugging Bench (`04_Source_Code/tools/`)

Tersedia 3 skrip khusus (beserta *launcher* `.bat` di `06_Launchers/`) untuk mempercepat pengambilan dataset, diagnosis sudut/pencahayaan, dan kalibrasi homography:

| Alat / Launcher | Fungsi Utama | Contoh Perintah CLI |
| :--- | :--- | :--- |
| `tools/capture_dataset.py`<br>(`7_KUMPUL_DATASET.bat`) | Rekam foto/video dataset dari kamera **Hikrobot MVS SDK / OpenCV** (`--camera-backend auto\|sdk\|opencv`, `SPACE`/`S` simpan, `A` *auto-capture*, `R` rekam MP4, `G` grid & garis inspeksi) + tulis `metadata.csv` berisi `mean_brightness` & `sharpness_laplacian_var` | `uv run --project VisionSystem python VisionSystem\04_Source_Code\tools\capture_dataset.py --camera-backend auto --source 0 --interval 1.0` |
| `tools/debug_angle_roi.py`<br>(`8_DEBUG_SUDUT_ROI.bat`) | Diagnosa *step-by-step* `angle_calculator.py` pada 1 gambar atau 1 folder ROI: simpan montase 2×3 (ROI + panah polaritas `lead`/`body`, *grayscale blur*, masker `BG_DIFF`, Otsu, kontur + sumbu mayor PCA, panel metrik) + `angle_debug_summary.csv` | `uv run --project VisionSystem python VisionSystem\04_Source_Code\tools\debug_angle_roi.py --input VisionSystem\02_Dataset\test\images --no-gui` |
| `tools/interactive_homography.py`<br>(`9_KALIBRASI_HOMOGRAPHY.bat`) | Kalibrasi homography 3×3 interaktif dengan **klik titik** langsung di frame kamera **Hikrobot MVS SDK / OpenCV** (`SPACE` bekukan frame, klik 4+ titik kalibrasi, `Z` undo, `C` pratinjau grid mm & error per titik, `S` simpan ke path `--output` + `*_check.png`) | `uv run --project VisionSystem python VisionSystem\04_Source_Code\tools\interactive_homography.py --camera-backend auto --source 0 --mm "0,0;100,0;100,60;0,60" --output VisionSystem\homography_candidate.json` |

---

## 6. Kontrak Transportasi UART, Kesiapan (*Readiness*), & Sudut

### A. Kepemilikan Port Serial & Antrian Non-Blocking
- **Pemilik Serial Tunggal:** Gunakan port eksplisit seperti `--uart-port COM9`. Jangan menjalankan CLI diagnostik [`motion-diag`](../MotorControls/MotionFirmware/tools/diag/README.md) dan `4_detect_realtime.py` secara bersamaan pada port yang sama.
- **Validasi Frame & Antrian Terbatas:** `KoneksiUART.kirim` hanya menerima `bytes` (string teks memicu `TypeError`). Panjang frame (18 byte) dan CRC16 divalidasi di `DiagnosticReceiver.submit` sebelum masuk antrian TX. Nilai balik `kirim` menyatakan frame berhasil masuk antrian TX, **bukan** konfirmasi gerakan fisik telah selesai.
- **Thread Terpisah:** Thread latar belakang RX, TX, dan penulis CSV (`DiagnosticReceiver`) menangani seluruh I/O serial dan disk agar loop inferensi YOLO tidak pernah terblokir.
- **Penanganan Fault & Log Telemetri:** Overflow antrian atau kegagalan I/O serial/disk menahan perintah *pick* baru tanpa menjatuhkan proses kamera; perintah *pick* yang tidak pasti **tidak pernah** diulang otomatis. Secara default, sesi menulis `vision_events.csv`, `stm32_diag.csv`, dan `session_meta.json` (beserta file pendamping `.health.json` dan tangkapan biner `.bin`).

### B. Kebijakan Kesiapan & Bitmask Fault (`v1`)
- **Gerbang Kesiapan:** Perintah *pick* baru diizinkan setelah STM32 melaporkan status `READY` dengan kedua sumbu sudah *homed* melalui paket `STATUS` (`0x83`) atau `HOME_RESULT` (`0x82`).
- **Bitmask Fault (`0x0007E7E2`):** Seluruh bit fault pada mask `0x0007E7E2` (termasuk `TX_BACKPRESSURE` bit 13 dan `R_NEUTRAL_REQUIRED` bit 18 pada `xz_firmware`) harus bernilai `0` agar status dianggap siap.
  - `RX_OVERFLOW` (bit 12) adalah bit kejadian per rekaman dan tidak mengunci status kesiapan menjadi mati.
  - `MSCNT_UNQUALIFIED` (bit 11) bersifat informasional dan tidak mendiskualifikasi metrik encoder AS5600 yang sehat.

### C. Konvensi Sudut, Smoothing, & Kuantisasi Koreksi
- **Konvensi Sudut Sistem & Referensi Terbaru:** Koordinat sudut kompas: $0^\circ$ = kaki di atas (polaritas BENAR), $90^\circ$ = kaki di kanan, $180^\circ$ = kaki di bawah (terbalik), $270^\circ$ = kaki di kiri. Mengikuti hasil training model terbaru (`Kapasitor_Elco_Orientas_Benar`), sudut referensi default adalah **`DEFAULT_SUDUT_REF = 0.0°` (kaki di atas = polaritas BENAR)**, sedangkan $180^\circ$ (kaki di bawah) terhitung terbalik ($180^\circ$).
- **Circular-Median Smoothing:** Diterapkan pada riwayat sudut *track* (`--angle-window`) saat kapasitor melintasi garis inspeksi; tampilan *overlay* per-frame tetap menampilkan sudut mentah frame tersebut. Jika kunci `sudut_ref` tidak ada pada *dict* deteksi, referensi default adalah `0.0°` (`DEFAULT_SUDUT_REF`).
- **Kuantisasi & Koreksi Terpendek:** Sudut dikuantisasi ke resolusi $0.1^\circ$ dalam rentang `0…3599` (sehingga $359.95^\circ \to 0.0^\circ$). Koreksi putaran searah jarum jam $0^\circ\text{–}360^\circ$ dikonversi ke rentang bertanda $[-180^\circ, +180^\circ]$ untuk pengiriman perintah (mis. $270^\circ \to -90^\circ$, dengan titik seri setengah putaran tetap `+180°`).
- **Penjaga ROI Tidak Valid & Retry Terbatas:** ROI kosong atau `< 5×5 px` mengembalikan `status_qc = "UKUR GAGAL"` (`angle = None`) dan tidak pernah dikirim sebagai `0.0°` PASS; *tracker* tetap siaga menunggu sampel sudut valid pertama. Antrean FIFO host menampung hingga 16 entri; jika pengiriman ditolak sementara (STM32 belum `READY` atau antrian penuh), `ConveyorTracker.untrigger()` mengaktifkan ulang *track* hingga maksimal 20 kali percobaan (`max_retries = 20`). *Track* yang baru lahir di bawah garis inspeksi diabaikan untuk mencegah duplikasi *pick* akibat *re-ID*.

---

## 7. Verifikasi & Pengujian Otomatis

Kedua rangkaian pengujian berikut berjalan sepenuhnya **offline** (tanpa kamera maupun papan STM32):

```powershell
# 1. Suite verifikasi utama (sudut kontinu, circular median, homography 3x3, framing 18B CRC16, tracker debounce, portabilitas launcher)
uv run --project VisionSystem python VisionSystem\tests\verify_vision_system.py

# 2. Suite pytest transport diagnostik biner (korelasi, bitmask fault, thread worker)
uv run --project VisionSystem pytest VisionSystem\tests
```

---

## 8. Pemecahan Masalah Singkat (*Troubleshooting*)

| Gejala | Penyebab Umum | Solusi |
| :--- | :--- | :--- |
| `ModuleNotFoundError: No module named 'ultralytics'` | `ultralytics` belum terpasang di `VisionSystem\.venv` | Jalankan `uv pip install --python VisionSystem\.venv\Scripts\python.exe ultralytics` |
| `Tidak dapat membuka sumber kamera` | Indeks `--source` salah atau kamera dipakai aplikasi lain | Coba `--source 1` / tutup aplikasi kamera lain |
| Port `AUTO` gagal memilih COM | Terdeteksi lebih dari 1 port serial aktif (atau 0 port) | Tentukan port secara eksplisit, mis. `--uart-port COM9` |
| Sudut sesekali terbalik $180^\circ$ | Pantulan spekular pada bodi aluminium kapasitor | Gunakan pencahayaan ring-LED difus & naikkan `--angle-window` (mis. `5` atau `7`) |
| Koordinat $(X, Y)$ meleset di tepi frame | Kamera agak miring / kesalahan perspektif | Kalibrasi homography 4+ titik dengan `calibrate_homography.py` lalu jalankan dengan `--homography` |

---

## 9. Referensi Protokol & Subsistem Terkait

- **Protokol Perintah Host $\to$ STM32 (18 Byte + CRC16):** [`docs/architecture/communication_protocol.md`](../docs/architecture/communication_protocol.md)
- **Desain Rekaman Diagnostik Biner STM32 $\to$ Host:** [`docs/architecture/motion_diagnostics_design.md`](../docs/architecture/motion_diagnostics_design.md)
- **Paket Codec & Metrologi Python Bersama:** [`packages/motion_diagnostics/README.md`](../packages/motion_diagnostics/README.md)
- **CLI Diagnostik Bench (`motion-diag`):** [`MotorControls/MotionFirmware/tools/diag/README.md`](../MotorControls/MotionFirmware/tools/diag/README.md)
- **Catatan Remediasi Historis VisionSystem:** [`VisionSystem/REMEDIATION_PLAN_AI.md`](REMEDIATION_PLAN_AI.md)
