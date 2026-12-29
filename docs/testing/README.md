# Dokumentasi Testing & Verifikasi Sistem

Direktori ini berisi matriks perencanaan, skenario uji, lembar data pengukuran, dan dokumentasi verifikasi empiris untuk sistem **XZ Manipulator Controls & Vision Sorting**.

---

## 1. Berkas Utama

- **[`Perencanaan_Test_Realcase_XZ_Manipulator_Lengkap.xlsx`](Perencanaan_Test_Realcase_XZ_Manipulator_Lengkap.xlsx)**:  
  Workbook pengujian terperinci yang mencakup seluruh skenario validasi fungsional, pengujian presisi, dan uji performa sortasi real-time.
- **[`records/stage1_stallguard_bringup_20261114/README.md`](records/stage1_stallguard_bringup_20261114/README.md)**:  
  Rekaman empiris Stage 1 (`stallguard_cli`: homing repeatability 2x, validasi soft-limit, `mode soft` cycle, plot perbandingan Z `ema_shift`, serta replay Rerun `.rrd`).
- **[`records/stage2_three_motor_bringup_20261119/README.md`](records/stage2_three_motor_bringup_20261119/README.md)**:  
  Rekaman empiris Stage 2 (3-motor 24 V bring-up X, Z, $\theta$, validasi StallGuard4 & presisi, serta replay Rerun `.rrd`).
- **[`records/as5600_weak_magnet_baseline_20261206/README.md`](records/as5600_weak_magnet_baseline_20261206/README.md)**:  
  Baseline diagnostik AS5600 Tahap 1 (airgap X terlalu jauh, `AGC=128`, `ML=1`, dibandingkan terhadap Z nominal `AGC=71`).
- **[`records/as5600_x_marginal_gap_20261208/README.md`](records/as5600_x_marginal_gap_20261208/README.md)**:  
  Studi diagnostik AS5600 Tahap 2 (penyesuaian airgap manual sumbu X, `AGC=121–123`, `ML=0`, margin termal rendah).
- **[`records/as5600_x_fixed_enclosure_20261208/README.md`](records/as5600_x_fixed_enclosure_20261208/README.md)**:  
  Studi diagnostik AS5600 Tahap 3 (enclosure 3D-print baru sumbu X, `AGC=36–38`, `ML=0`, 4/4 PASS, serta perbandingan 3 tahap airgap + analisis FFT/PSD MATLAB R2025b).
- **[`records/as5600_post_lut_verified_20261208/README.md`](records/as5600_post_lut_verified_20261208/README.md)**:  
  Verifikasi empiris pasca-kalibrasi LUT Flash Sektor 3 (`0x52123795` pada X → `±0.0117 mm`, `0x9ED869BB` pada Z → `±0.0019 mm`), tracking kecepatan PLL 20 Hz (`−900..+900 deg/s`), benchmark I²C konkuren Mode D (`304 µs`), serta dashboard Rerun empiris 2-act.
- **[`records/rtt_full_diagnostics_20261208/README.md`](records/rtt_full_diagnostics_20261208/README.md)**:  
  Diagnostik menyeluruh 5-fase berbasis **SEGGER RTT Channel 1** (`75.477` sampel @ `500–992 Hz`, `0` drop) pasca-kalibrasi ulang `cal_lut x 6` (`X LUT 0.076° RMS`, bullseye `< ±0.02 mm`, koordinasi simultan 3-sumbu `X+Z+R` `TIM23`, serta repeatability 17-siklus) lengkap dengan 8 figur dan replay Rerun `.rrd`.
- **[`records/rtt_bench_extended_20261208/README.md`](records/rtt_bench_extended_20261208/README.md)**:  
  Karakterisasi bangku pra-perakitan 5-fase (`149.416` sampel @ `500 Hz`, `0` drop): persistensi `CAL_FLASH` lintas cold-reset, peta 2D `SG4` arus × kecepatan (`400..1200 mA`), amplop kecepatan/akselerasi hingga `1800 deg/s` & `21.6 kdeg/s²` (resonansi Z `~540 deg/s`), sweep sumbu R `TIM23` (`TPWMTHRS = 120 deg/s`), thermal soak 3-menit, serta replay Rerun `.rrd` dengan **3D Workbench Digital Twin**, **3D SG4 Landscape**, dan **2D Rotor Cockpit HUD**.
- **[`records/rtt_assembled_full_diagnostics_20261210/README.md`](records/rtt_assembled_full_diagnostics_20261210/README.md)**:  
  Diagnostik penuh pasca-perakitan (2026-12-10) berbasis SEGGER RTT pada rangka mekanik terpasang.
- **[`records/vision_camera_orientation_20261212/README.md`](records/vision_camera_orientation_20261212/README.md)**:  
  Kualifikasi perangkat keras live `VisionSystem` pada kamera industri **Hikrobot `MV-CE050-30UC`** (`MVS SDK`, `BayerGR8`, sweep 8 orientasi $0^\circ\text{–}315^\circ$, `400` frame live, `0` *lost packets*, `400/400` CRC16, `0` *polarity flip*, repeatabilitas `1σ = 0.28°–0.56°`, lengkap dengan 8 figur grafik & *visual evidence* UI `4_detect_realtime.py` + `debug_angle_roi.py`, `summary.json`, CSV 41 kolom, dan temuan empiris misklasifikasi diagonal YOLO `best.pt`).
- **[`records/vision_system_full_qualification_20261219/README.md`](records/vision_system_full_qualification_20261219/README.md)**:  
  Kualifikasi menyeluruh 7-fase `VisionSystem` pasca-optimasi pada **Hikrobot `MV-CE050-30UC`** (`00DA4430036`, MVS SDK **Hardware Binning 2×2 `1296×972`**, `exp=8 ms`, `gain=0 dB`, `UserSet1` + `camera_config.json` + `.mfs`), model baru **`yolo26n best.pt`** (`DEFAULT_SUDUT_REF=0.0°`), dan akselerasi **FP32 `torch.cuda.CUDAGraph`** pada GTX 1660 Ti: soak live `300` frame @ **`28.86 FPS`** (`0` *lost packets*, `active compute 20.05 ms`), speedup GPU **`5.49×`** (`10.30 ms`, bit-identik), pemulihan penuh **`8/8` (`100%`)** pose nyata termasuk **`4/4` diagonal**, sweep 144 sudut (`MAE 0.038°` / `0.330°`, `0` flip), `100/100` tracker *one-shot + glitch rejection*, Homography 3×3 (`0.119 mm RMS`), dan `1.000/1.000` UART 18B CRC16 + `500/500` penolakan paket korup (7 CSV, `summary.json`, 8 figur 300-DPI).
- **[`records/cad_redesign_comparison_20261221/README.md`](records/cad_redesign_comparison_20261221/README.md)**:  
  Studi diagnostik & perbandingan performa CAD **Prior (desain awal) vs. After (Production 16-bagian + head `X_Carriage_Optimal` rasio 1:1 `36T:36T`)** secara *apples-to-apples*: audit B-rep/interferensi (`build123d`, 3 benturan COTS `83.218 mm³` → `0 mm³`), DFM/printability (`trimesh`/`manifold3d`), **36 simulasi FEA CalculiX C3D10 (PLA+, 2-level mesh refinement)** untuk 8 pasangan + 7 bagian baru + kontrol KFL08, lengkap dengan `run_comparison_study.py`, `results.json`, `comparison_summary.csv`, 10 render `f3d`, dan 2 grafik ringkasan.
- **[`VisionSystem/05_Hasil_Pengujian/HOMOGRAPHY_CALIBRATION_NOTES.md`](../../VisionSystem/05_Hasil_Pengujian/HOMOGRAPHY_CALIBRATION_NOTES.md)**:  
  Kalibrasi fisik homography $3\times 3$ pada permukaan konveyor (`2026-12-23`, kamera **Hikrobot `MV-CE050-30UC`** Binning 2×2 `1296×972`, grid cetak 1:1 `calibration_grid_a4.pdf` 9 titik `P1..P9`, deteksi otomatis `HoughCircles + fitEllipse`, **`RMS = 0.116 mm`**, galat per titik `0.03–0.20 mm`), tersimpan di `VisionSystem/homography.json` beserta frame bukti (`homography_calib_frame.png`, `homography_check.png`).
- **[`test_methodology.md`](test_methodology.md)**: Hierarki pengujian V-model (Level 1–4), kebijakan transport akuisisi data **SEGGER RTT vs. UART**, serta perintah verifikasi otomatis; prosedur verifikasi firmware dan rencana uji bangku juga dirangkum pada [bagian 7 desain motion diagnostics](../architecture/motion_diagnostics_design.md#7-verification-and-bench-plan).

---

## 2. Struktur Matriks Pengujian

Workbook pengujian mencakup lembar kerja (sheets) berikut:

Nilai pada tabel berikut adalah target perencanaan, bukan kriteria penerimaan tesis yang sudah diverifikasi. Konfirmasikan toleransi dengan pemilik sistem sebelum menggunakannya untuk menerima perangkat keras.

| Kategori Pengujian | Parameter yang Diuji | Target Perencanaan |
| :--- | :--- | :--- |
| **Uji Komunikasi UART** | Integritas paket 18-byte, CRC16, frame rate, buffer overrun | $0\%$ packet drop rate @ 115200 baud |
| **Uji Sudut Vision** | Principal Component Analysis (PCA) orientitas polaritas kapasitor | Error sudut $\le \pm 2.5^\circ$ pada rentang $[0^\circ, 360^\circ)$ |
| **Uji Tracking Konveyor** | Debounce deteksi objek, antrean FIFO target | 1 kali trigger per kapasitor yang melintas |
| **Uji Driver TMC2240** | Deteksi StallGuard4, homing sensorless, arus termal | Homing konsisten tanpa benturan mekanis keras |
| **Uji Encoder AS5600** | Pembacaan register magnetik 12-bit, noise jitter pada posisi diam | Jitter $\le 2\ \text{LSB}$ |
| **Uji Kinematika Gantry** | Repeatability posisi sumbu $X$ dan $Z$, akurasi translasi | Error posisi $\le \pm 0.2\ \text{mm}$ |
| **Uji End-Effector Vakum** | Waktu pembentukan vakum, holding force, waktu rilis | Waktu respons hisap $< 150\ \text{ms}$ |
| **Uji Sortasi End-to-End** | Siklus pick-inspect-rotate-place pada 100 sampel acak | Akurasi sortasi $\ge 95\%$, cycle time $\le 2.5\ \text{detik}$ |

---

## 3. Referensi Verifikasi & Kebijakan Transport Data

- Untuk prosedur verifikasi firmware dan rencana uji perangkat keras, lihat [desain motion diagnostics, bagian 7](../architecture/motion_diagnostics_design.md#7-verification-and-bench-plan). Matriks pengujian kasus nyata dan lembar pengukurannya tetap berada di workbook di atas.
- **Pemisahan Transport (SEGGER RTT vs. UART):** Seluruh akuisisi data berkecepatan tinggi / *near-real-time* (500 Hz+ kurva encoder bergerak, kecepatan PLL, trace StallGuard4, error *closed-loop*, FFT noise) **wajib menggunakan SEGGER RTT Channel 1 biner (`rtt-bridge`)** atau Scrutiny RTT agar tidak terbatasi oleh baudrate UART. **UART (`COM11`)** dan cerminan ASCII-nya (**RTT Channel 0**) hanya digunakan untuk CLI diagnostik yang terbaca manusia serta protokol biner 18-byte `VisionSystem` (`0xAA 0x55`) — lihat [`test_methodology.md` §3](test_methodology.md#3-data-capture--telemetry-transport-policy-segger-rtt-vs-uart).

---

## 4. Pelaksanaan Pengujian Otomatis (Offline / Host)

Sebelum melakukan uji perangkat keras nyata di konveyor, jalankan seluruh rangkaian verifikasi terprogram dari direktori *root* repositori:

```powershell
# 1. Host CTest + kompilasi objek ARM Cortex-M7 untuk profil motion_diagnostics (21 pengujian)
.\MotorControls\MotionFirmware\Apps\motion_diagnostics\Tests\run_tests.ps1

# 2. Host CTest untuk profil stallguard_cli (4 suite: motion_profile, units, axis_ctrl, test_lut_cal; mendukung clang atau gcc)
cmake -S MotorControls\MotionFirmware\Apps\stallguard_cli\tests -B MotorControls\MotionFirmware\Apps\stallguard_cli\tests\build-host -G Ninja -DCMAKE_C_COMPILER=clang
cmake --build MotorControls\MotionFirmware\Apps\stallguard_cli\tests\build-host
ctest --test-dir MotorControls\MotionFirmware\Apps\stallguard_cli\tests\build-host --output-on-failure

# 3. Pustaka bersama motion_diagnostics (649 pytest) & CLI host motion-diag (19 pytest)
uv run --project packages\motion_diagnostics --with numpy pytest packages\motion_diagnostics\tests
uv run --project MotorControls\MotionFirmware\tools\diag pytest MotorControls\MotionFirmware\tools\diag\tests

# 4. Verifikasi pipeline VisionSystem (58 uji di verify_vision_system.py + 42 pytest: transport biner, size buckets, tools headless)
uv run --project VisionSystem python VisionSystem\tests\verify_vision_system.py
uv run --project VisionSystem pytest VisionSystem\tests

# 4b. Host CTest untuk firmware produksi Stage 4 (xz_firmware: 6/6 suite) & seluruh suite repo
just test-host-xz
just verify

# 5. Verifikasi protokol UART STM32 & Emulasi Mock (11 test cases)
uv run --project VisionSystem python MotorControls\tests\emulation\run_tests.py --mode mock

# 6. Verifikasi driver encoder AS5600 (6 suite Host CTest: core, lut, lut_store, observer, ports, concurrency)
cmake -S MotorControls\Drivers\AS5600 -B MotorControls\Drivers\AS5600\build-host -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++
cmake --build MotorControls\Drivers\AS5600\build-host
ctest --test-dir MotorControls\Drivers\AS5600\build-host --output-on-failure

# 7. Verifikasi driver TMC2240 (13 suite Host CTest)
cmake -S MotorControls\Drivers\TMC2240-Driver\Tests -B MotorControls\Drivers\TMC2240-Driver\Tests\build-host -G Ninja -DCMAKE_C_COMPILER=clang
cmake --build MotorControls\Drivers\TMC2240-Driver\Tests\build-host
ctest --test-dir MotorControls\Drivers\TMC2240-Driver\Tests\build-host --output-on-failure
```

> **Next Steps (Stage 4 Physical Bench Testing & Data Gathering):**
> Seluruh komponen individual telah diverifikasi secara empiris: **SEGGER RTT Channel 1 (`500–992 Hz`, `0` drop)**, AS5600 LUT Flash Sektor 3 (`±0.0117 mm` X / `±0.0019 mm` Z), CAD Production 16-bagian + 36 simulasi FEA (`2026-12-21`), kualifikasi 7-fase `VisionSystem` (`2026-12-19`: `28.86 FPS`, `99.80%` 4-kelas, `0/400` flip), kalibrasi homography konveyor fisik (`2026-12-23`: `VisionSystem/homography.json`, **`0.116 mm RMS`**), serta `Apps/xz_firmware/` (18-state sequencer, pre-positioning X sebelum `WAIT_PLC`, handshake `PG11`/`PA0`, vakum `PA3`, *size-bucketed pick depth*, pengerasan E-Stop/fault/R-neutral, lulus `6/6` CTest; `VisionSystem` lulus `58` `verify_vision_system.py` + `42` `pytest`).
>
> **Agenda Pengujian Fisik & Pengumpulan Data Berikutnya:**
> 1. **Arah Z/R & Beban 128 µstep (`M0`/`M2`):** Jog arus rendah untuk memastikan `XZ_BOARD_Z_INVERT_DIR` (homing ke atas menjauh dari sabuk) & arah R, lalu verifikasi threshold StallGuard4 dan margin ISR timer pada 128 µstep.
> 2. **Waktu Transit & Jarak Berhenti Konveyor ($d_{\text{coast}}$):** Ukur waktu tempuh `Sensor 1 → Sensor 2` (memastikan budget pre-positioning X; evaluasi `standby_x_01mm ≈ 1120` di tengah sabuk agar jarak terburuk X turun dari `2.14 s` → `1.12 s`) dan $d_{\text{coast}}$ untuk kalibrasi `TIMH 0000` / `TIMH 0001` PLC.
> 3. **Datum Mesin (`X0`), Probe Induktif Z (`PC5`), & Kedalaman per Ukuran:** Ukur offset `X0` nozzle pada titik `P1` grid homography (`X_machine = X0 + X_grid`), kualifikasi probe NPN NO `J40/PC5` (`LJ12A3-4-Z/BX`, `J38=12V`, `J84` terpasang), ukur `SAFE_Z`, `pick_depth_by_size_01mm` (`SMALL`/`MEDIUM`/`LARGE`), serta `place_pass_x`/`place_reject_x`.
> 4. **Dwell Vakum & Uji Termal Enclosure:** Ukur waktu hisap/lepas nyata (`150 ms` / `100 ms` default) pada kapasitor asli dan verifikasi suhu TMC2240 di dalam `SKR_Enclosure` tertutup.
> 5. **Uji Sortasi Tertutup *End-to-End* (`N = 100`):** Jalankan integrasi penuh `VisionSystem` + `XZ-Firmware` (`bounds_confirmed=true`, `dry_run=false`) + Panasonic `FP0H-C32T` PLC (`Program_Ladder/FP0H_Conveyor_Fixed.ldt`) dan catat akurasi sortasi, repeatabilitas, serta *cycle time* ke `docs/testing/records/`.
