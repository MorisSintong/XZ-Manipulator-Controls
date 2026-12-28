# AUDIT ULANG: KODE AKTIF vs LEGACY — XZ-Manipulator-Controls
**Tanggal audit:** 10 Desember 2026  
**Snapshot:** `XZ-Manipulator-Controls.zip`, Git HEAD lokal `74aec973f710fea86140bced72f2f48ef1f8571e` (`main`)  
**Lingkup:** File sumber yang terkandung dalam ZIP yang diunggah; *bukan* pemeriksaan firmware yang benar-benar sedang ter-flash pada alat, serta *bukan* jaminan bahwa snapshot ini adalah GitHub remote terbaru.

> **Koreksi eksplisit atas paket sebelumnya:** Paket 267 testcase telah mempercampurkan *arsip historis*, *profil demo/opsional*, *mock kompatibilitas lama*, dan *rencana fungsi sorting* dengan analisis jalur runtime aktif. Angka 17 titik rotasi/3 motor dan Stage 1/2 adalah **rekaman bench historis**, bukan bukti bahwa firmware default kini menjalankan motor rotasi dan vacuum. Laporan ini menghapus asumsi tersebut. Semua testcase baru berstatus *belum dieksekusi di audit ini*, kecuali pengujian otomatis yang laporannya dipisah di file `Bukti_Pengujian_Terverifikasi.csv`.

## 1. Maksud istilah legacy

*Legacy* dalam pengembangan perangkat lunak/firmware adalah **komponen, rancangan, protokol, atau perangkat dari versi sebelumnya** yang masih disimpan untuk dokumentasi, perbandingan, reproduksi, atau kompatibilitas. **Ada di repository tidak berarti sedang dipakai.** `legacy/` adalah direktori arsip resmi; tetapi beberapa berkas legacy juga terdapat di luar direktori tersebut. Profil bench opsional pun tidak boleh otomatis disebut "legacy": ia dapat valid untuk diagnosa khusus, hanya **bukan profil default**.

Contoh dari repo:

| Contoh | Klasifikasi | Makna |
|---|---|---|
| `legacy/Hardware/XZ-Controller/` | ARSIP_LEGACY | KiCad desain NUCLEO-F446RE terdahulu; bukan board aktuasi default |
| `legacy/TMC2240-Driver/examples/` | ARSIP_LEGACY | Demo kode STM32F446RE lama |
| `VisionSystem/SERVO/SERVO.ino` | LEGACY_DI_LUAR_FOLDER | Sketch ESP32 lama, komunikasi ASCII, tulis NVS dan blocking `delay` |
| `VisionSystem/04_Source_Code/firmware_esp32/firmware_esp32.ino` | BENCH_OPSIONAL | Bench ESP32 parsing 18B tetapi mengirim ACK **ASCII**; bukan firmware H723 |
| `MotorControls/Emulation/mock_firmware_server.py` + `MotorControls/tests/emulation/` | MOCK_PROTO_LAMA | Simulasi untuk `z_bounce_emulation`/ACK teks; 11 tes mock **bukan** verifikasi current reply binary |
| `MotorControls/MotionFirmware/Apps/z_bounce_emulation/` | PROFIL_NON_DEFAULT | Demo bounce Z tersendiri; masih tersedia sebagai pilihan build |
| `MotorControls/MotionFirmware/Apps/stallguard_cli/`, `motion_characterization/`, `as5600_tuner/` | PROFIL_NON_DEFAULT | Profil pendamping untuk bring-up / pengukuran; bukan firmware default |
| `docs/testing/records/stage1*`, `stage2*` | BUKTI_HISTORIS | Rekaman eksperimen masa lalu; jangan dicampur dengan trial dari firmware yang sedang berjalan sekarang |
| `MotorControls/MotionFirmware/Apps/motion_diagnostics/` | **AKTIF_DEFAULT** | Firmware default menurut CMake di ZIP |
| `VisionSystem/04_Source_Code/4_detect_realtime.py` | **VISION_RUNTIME** | Jalur kamera + model + tracker + pengirim UART |
| `packages/motion_diagnostics/` | **PUSTAKA_DIAGNOSTIK_AKTIF** | Python binary parser, korelasi perintah dan laporan CSV |

Bukti primer: `legacy/README.md:1–12`, `MotorControls/MotionFirmware/CMakeLists.txt:14–31`, `VisionSystem/README.md:44–70`, `MotorControls/Emulation/README.md:19–27`. Klasifikasi lengkap pada `Klasifikasi_Aktif_vs_Legacy.csv`.

## 2. Jalur aktif yang diaudit sampai ke source code

```text
Kamera → YOLO (4_detect_realtime.py, r.boxes) → ROI angle minAreaRect/PCA
  → ConveyorTracker.update() → x/y pixel→mm → KoneksiUART.kirim_deteksi()
  → vision_command.encode_runtime_detection_packet() → frame 18B AA 55 ... CRC16
  → USB-UART TTL 3.3 V / USART2 115200 8N1 → STM32H723ZET6
  → vision_frame.c parser → motion_executor_submit()
  → (READY+homed+bounds+healthy) → X_MOVE → Z_DOWN → dwell → Z_UP
  → diagnostic response D3 7E 0x81/0x82/0x83 → DiagnosticReceiver → .bin/.csv/.health.json
                         └── SEGGER RTT terminal 0 untuk log manusia
```

**Bukti sumber terpilih:**
- `VisionSystem/04_Source_Code/4_detect_realtime.py:43–87`: input weights, kamera, inisialisasi UART dan mapper.
- `VisionSystem/04_Source_Code/4_detect_realtime.py:100–175`: `results`, `r.boxes`, crop, angle, tracker, semua trigger dikirim sebagai `PICK`.
- `VisionSystem/04_Source_Code/utils/angle_calculator.py:59–201`: orientasi dari contour, brightness kedua ujung; **bukan** pembacaan OBB YOLO atau pengukuran polaritas listrik.
- `VisionSystem/04_Source_Code/utils/conveyor_tracker.py:113–125`: syarat trigger `centroid_y >= inspection_line` tanpa syarat crossing dari atas.
- `VisionSystem/04_Source_Code/utils/vision_command.py:8–22`: class ID 0,1,2, normalisasi angle dan koreksi.
- `VisionSystem/04_Source_Code/utils/uart_handler.py:70–103`: enqueue binary, return `True` berarti diterima antrean host, bukan aktuasinya selesai.
- `MotorControls/MotionFirmware/CMakeLists.txt:14–31`: firmware default `motion_diagnostics`, `SAFE_Z=0`, `PICK_DEPTH=0`, `BOUNDS_CONFIRMED=ON` sebagai **nilai konfigurasi build**, bukan bukti kualifikasi fisik.
- `MotorControls/MotionFirmware/Core/Src/main.c:105–127`: initialize I2C1/I2C4/SPI1/TIM2/TIM5/USART2 kemudian `fw_app_poll()`.
- `MotorControls/MotionFirmware/Apps/motion_diagnostics/Src/motion_executor.c:150–207`: status, abort, re-home, validasi pick, READY/queue gate. **Class 0 juga diterima**.
- `MotorControls/MotionFirmware/Apps/motion_diagnostics/Src/motion_executor.c:322–393`: eksekusi fase X→Z→Z, tidak ada command servo/vacuum.
- `docs/architecture/communication_protocol.md:10–110`: frame 18B, CRC command bytes 0–13, reply binary 356/124/116B.

**Pemisahan koordinat:** Y adalah sumbu longitudinal **konveyor**, BUKAN sumbu Z manipulator; Z ditetapkan lewat konfigurasi firmware. STM32 target H723 Octopus Pro V1.1, bukan Nucleo F446 lama. Default motor2 (theta) adalah slot disediakan dalam hardware tetapi **bukan aktuator sorting yang berjalan pada profil ini**.

## 3. Koreksi atas klaim audit sebelumnya

1. **11/11 lulus mock lama ≠ host↔firmware terbaru lulus.** Simulator `MockFirmwareServer` membalas dengan `ACK:PONG`, `ACK:STATUS,READY`, `ACK:OBJ=...`, `NACK:CRC_ERR`. Current firmware diagnostic mengirim paket binary `D3 7E` (record `0x81`, `0x82`, `0x83`). Mock lama hanya cocok untuk kompatibilitas demo `z_bounce_emulation`.
2. **Rekaman Stage 2 tiga motor/17 titik rotasi ≠ motor theta aktif saat runtime default.** Data tahap lama tetap disimpan sebagai bukti historis, tetapi dikeluarkan dari klaim current default.
3. **Firmware `motion_diagnostics` ≠ sistem sortasi lengkap.** Pada default CMake, `safe_z` dan `pick_depth` adalah nol. CLASS/ANGLE/CORRECTION/Y di-echo, tidak memicu koreksi fisik atau vacuum. Perintah `0x01` adalah X-target dry-run pick sequence.
4. **Script vision menyiarkan semua kelas.** Pada `4_detect_realtime.py`, semua `triggered` dipanggil `kirim_deteksi` dengan `force=True`. `vision_command.py` menerima class `0,1,2`, dan `motion_executor.c` hanya menolak class `>2`. Jadi nonkapasitor atau orientasi sudah benar **masih dapat menyebabkan antrean gerak X/Z** pada jalur yang ada; kebijakan sortir harus diputuskan serta diuji sebelum operasi nyata.
5. **Vision tidak menggunakan OBB model pada runtime ini.** `4_detect_realtime.py` mengakses `r.boxes` dan `box.xyxy` (axis-aligned bounding box), lalu menghitung sudut dari ROI via OpenCV. Jika `best.pt` sebenarnya model OBB, harus diverifikasi hasil `r.obb` dan diperbaiki pemetaan output bila perlu. Weight `best.pt` tidak tersedia dalam ZIP sehingga kecocokan tidak dapat dipastikan.
6. **Syarat trigger hanya bawah garis, bukan crossing dua posisi.** `ConveyorTracker` memicu begitu track ada di/bawah garis, termasuk objek yang *pertama kali terdeteksi* sesudah garis. Hal ini perlu direview apabila kebutuhan mewajibkan deteksi crossing yang sebenarnya.
7. **Tidak ada pengukuran fisik baru yang dilakukan.** Program berhasil di-build/test di host tetapi **hardware aktual, perintah motornya, vacuum/servo, dan nilai mAP belum diverifikasi pada audit ini**.

Rincian isu dan penelusuran ke file sumber ada pada `Temuan_Koreksi.csv`.

## 4. Hasil verifikasi kode yang benar-benar dijalankan dalam audit ini

| Suite | Hasil | Apa yang sah disimpulkan |
|---|---|---|
| CTest host `Apps/motion_diagnostics/Tests/` | **21/21 PASS** | HAL-independent firmware logic lulus tes host; belum membuktikan STM32 board maupun motor fisik |
| Pytest `packages/motion_diagnostics/tests/` | **648/648 PASS** | Binary decoding/metrics/correlation pada Python lulus tes unit |
| Python mock `MotorControls/tests/emulation/run_tests.py --mode mock` | **11/11 PASS—MOCK LAMA SAJA** | ASCII ACK bridge emulator bekerja seperti test-nya; jangan catat sebagai validasi protokol reply binary current |
| `VisionSystem/tests/verify_vision_system.py` | **TIDAK BERJALAN** | Lingkungan auditor tidak mempunyai `pyserial` (`No module named serial`) |
| `pytest VisionSystem/tests` | **COLLECTION ERROR** | Penyebab sama: `pyserial` tidak tersedia di environment auditor; bukan bukti bug pada source |
| `uv run --offline --project VisionSystem ...` | **TIDAK BERJALAN** | Wheel `opencv-python` dari lock file tidak tersedia dalam cache offline. Tidak ada instalasi dependency dari jaringan. |

Log raw terlampir. **Pemisahan output ini wajib:** kode lulus pengujian ≠ komunikasi hardware lulus ≠ komponen bergerak sesuai target ≠ kapasitor tersortir.

## 5. Testcase baru — 274 kasus dengan scope dan kesiapan

`Testcase_Aktif_Revisi.csv` berisi 274 testcase berbeda, semuanya memiliki input, ekspektasi, metrik rekam, metode, kanal diagnostik, status implementasi, prioritas, jumlah pengulangan *rencana*, serta lokasi sumber kode. Total mencakup 17 kelompok pengujian. Jumlah tinggi ini **bukan** jumlah trial aktual; angka diberikan untuk variasi sudut, regresi parser per-byte, gangguan tracker, kondisi READY, respon driver dan integrasi.

| Kesiapan | Jumlah | Arti |
|---|---:|---|
| `KODE_AKTIF_UJI_OFFLINE` | 137 | Source teridentifikasi, secara prinsip bisa diuji mock/unit tanpa mesin (belum seluruhnya di-run) |
| `KODE_AKTIF_BUTUH_HW` | 77 | Code tersedia, tetapi pengukuran nyata memerlukan H723/driver/motor dan pengaman |
| `INTEGRASI_BUTUH_VERIFIKASI` | 22 | Ada jalur antar-file, tetapi perlu pengujian gabungan; beberapa potensi mismatch ditemukan |
| `BUTUH_WEIGHT_DATASET` | 16 | Perlu file best.pt, dataset ber-GT, kamera/video yang tidak ada dalam ZIP |
| `FITUR_BELUM_TERINTEGRASI` | 22 | PLC handshake penuh/vacuum/servo/sorting fisik *tidak terbukti* pada current default; daftar ini adalah **rencana terpisah**, bukan tes siap-run |

**Prioritas pertama:** `VISI_MOTOR_INTEGRASI` class0/class1/class2, `VISION_MODEL` model-OBB dan pemetaan class, `VISION_TRACKER` objek pertama muncul di bawah garis, `UART_SEMANTIK` golden CRC, class 0, queue/backpressure, `FW_EKSEKUTOR` zero Z depth & pick completion. Daftar prioritas dapat difilter pada file.

## 6. Kanal perekaman yang tepat dan aman

### A. Offline Python / C Test (tidak memerlukan hardware)

Dari root repository (setelah toolchain tersedia):

```powershell
# Pengujian unit current firmware yang bisa di-host
cmake -S MotorControls\MotionFirmware\Apps\motion_diagnostics\Tests -B MotorControls\MotionFirmware\Apps\motion_diagnostics\Tests\build-host -G Ninja
cmake --build MotorControls\MotionFirmware\Apps\motion_diagnostics\Tests\build-host
ctest --test-dir MotorControls\MotionFirmware\Apps\motion_diagnostics\Tests\build-host --output-on-failure

# Diagnostik Python aktif
uv sync --project packages\motion_diagnostics
uv run --project packages\motion_diagnostics pytest packages\motion_diagnostics\tests

# Vision tests: memerlukan pyserial, numpy, opencv, dependencies dari pyproject
uv sync --project VisionSystem --python 3.12
uv run --project VisionSystem python VisionSystem\tests\verify_vision_system.py
uv run --project VisionSystem pytest VisionSystem\tests
```

Ketika model `best.pt` dan dataset aktual siap, catat per kelas: GT, prediksi, confidence, IoU, AP/mAP dan latency. **Tidak tersedia dalam snapshot** sehingga tidak ada mAP yang dilaporkan di sini.

### B. Rekam hanya status, tanpa mengeluarkan perintah gerak (setelah wiring aman)

`COM9` sekadar contoh; pada STM32 aktif UART `USART2`, 115200 baud, TTL 3.3V (gunakan USB-UART TTL yang cocok dan ground bersama, **bukan RS232 ±12V**). Hanya satu proses boleh membuka port yang sama.

```powershell
uv sync --project MotorControls\MotionFirmware\tools\diag
uv run --project MotorControls\MotionFirmware\tools\diag motion-diag --help
# Siapkan results\config.json sesuai firmware aktif, metadata tidak otomatis berarti qualified
uv run --project MotorControls\MotionFirmware\tools\diag motion-diag capture --port COM9 --duration 30 --csv results\capture.csv --config results\config.json
uv run --project MotorControls\MotionFirmware\tools\diag motion-diag heartbeat --port COM9 --csv results\status.csv --config results\config.json
```

Hasil dapat mencakup `.csv`, raw `.bin`, `.metadata.json`, `.health.json`. Perintah `capture` dan `heartbeat` dimaksudkan untuk observasi; kehadiran firmware/homing yang aman tetap harus diverifikasi. Jangan otomatis mengirim `send-sequence`, `rehome` atau perintah gerak tanpa pengamanan mekanik Z dan kualifikasi travel.

### C. SEGGER RTT

Gunakan `MotorControls/MotionFirmware/open_rtt_viewer.bat` jika `JLinkRTTViewer.exe` tersedia pada path hardcoded milik pengembang, atau sesuaikan lokasi tool. Alat menggunakan debug probe SEGGER J-Link. RTT pada firmware default adalah **human log**, bukan stream balasan UART binary; rekam output RTT terpisah dan sinkronkan timestamp dengan CSV host.

### D. Vision runtime tanpa aktuator

```powershell
uv run --project VisionSystem python VisionSystem\04_Source_Code\4_detect_realtime.py --no-uart
```

Perlu kamera, `best.pt`, `ultralytics`. `--no-uart` menguji loop vision/overlay tanpa mengirim perintah ke MCU. **Tidak** membuktikan gerak.

## 7. Skema data aktual dan syarat melaporkan hasil

Gunakan `Template_Pengukuran_Aktual_KOSONG.csv`: satu baris tiap trial yang benar-benar dilakukan. Jangan campurkan data **rencana** dari 274 kasus dengan data pengukuran **observasi**. Kolom minimum: `run_id`, git commit, waktu, firmware profile, config_id, kelas GT & prediksi, session video & capacitor ID, serial X/Y/angle/corr, decoded status, homing epoch, raw RTT & UART file, external measured XY, waktu dan `pass/fail` yang didefinisikan terlebih dahulu.

**Kode semata tidak mengukur: posisi mekanik riil, timing vacuum, kualitas koreksi orientasi, error kamera terhadap objek baru, dan keberhasilan sorting.** Alat ukur eksternal dan bukti video/sensor perlu digunakan sebelum mengisi data aktual.

## 8. Kriteria rilis dan diskusi dengan rekan pengembang

1. Cocokkan board, jenis firmware ter-flash, perintah build dan `config_id` aktual dengan snapshot file; CMake default hanya petunjuk, bukan bukti apa yang berjalan di mesin.
2. Konfirmasi apakah `best.pt` menggunakan deteksi biasa atau OBB, dan kelas `0/1/2` sebenarnya.
3. Tentukan keputusan class 0 dan class 1: apakah tidak perlu PICK, atau dikirim untuk tujuan lain (perlu alasan). Kondisi saat ini mengirim semuanya.
4. Konfirmasi apa arti "koreksi" pada sistem aktual dan kode mana yang mengaktifkan servo/vacuum. Tidak ditemukan pada profil diagnostic default, tetapi bisa ada firmware eksternal yang belum ada di ZIP.
5. Kualifikasi interlock PLC, homing, encoder sign, batas X/Z, independen support Z, stop fisik sebelum menjalankan uji gerak.
6. Setelah semua itu jelas, jalankan **offline unit** → **RTT+UART passive** → **hardware dry-run terawasi** → **cross-system HIL** → **full sorting**.

**Simpulan:** Berdasarkan ZIP yang diunggah, jalur yang bisa ditelusuri secara pasti adalah **VisionSystem → binary UART → firmware H723 `motion_diagnostics` → diagnostik gerakan X/Z**, belum fungsi lengkap vacuum/servo/PLC closed-loop sorting. Rencana test tetap luas, tetapi diberi label kesiapan agar tidak mencampur arsip lama dengan implementasi terkini. Tidak ada pengukuran hardware baru yang diciptakan.
