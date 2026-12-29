# Thesis Writing & Formatting Style Guide (`TA-2026`)

> **Ground truth:** Measured programmatically from `docs/Buku-Tugas-Akhir/TA-2026.docx` (1,261 non-empty paragraphs). Any agent drafting, editing, or reviewing `docs/Buku-Tugas-Akhir/draft/bab*.md` **must** read this file first.
> **Source-of-truth split:** Use `TA-2026.docx` and this guide for **writing style & formatting only**. Use `docs/Buku-Tugas-Akhir/draft/bab*.md` and repo code/test records for **current technical facts** (`TA-2026.docx` reflects an earlier planning phase).

---

## 1. Voice, Person & Sentence Structure

- **Person:** Impersonal third-person Indonesian academic voice (`penelitian ini` 19×, `sistem` / passive `dilakukan`, `digunakan`, `dirancang`; `penulis` 1×; `kita` 0×).
- **Register:** Direct, practical Indonesian engineering prose (Polibatam Tugas Akhir style). Explain mechanisms step by step (input → processing → interface → output/effect) without stiff literary language or obscure KBBI calques.
- **First-mention pattern:** Either use the standard English engineering term directly, or give the plain Indonesian phrase + English term in parentheses once:
  - `diagram alir (*flowchart*)`
  - `proses inferensi (*inference*)`
  - `nilai keyakinan (*confidence score*)`
  - `suplai daya eksternal (*power supply*)`
- **Honest scope:** Separate **measured subsystem results** (with exact values and record paths under `docs/testing/records/`) from **untested integrated items** (mark `[TBD]`; never fabricate numbers).

---

## 2. Terminology Rules (Evidence-Backed Counts)

### 2.1 Observed in `TA-2026.docx` (Author's Actual Usage)
Counts are `(total | italicized)` extracted directly from `word/document.xml`:

| Domain | Term Used in `TA-2026.docx` (total \| italic) | Avoid / Banned Calque (count in docx) |
|---|---|---|
| Vision / ML | `dataset` (88 \| 87), `frame` (51 \| 2), `real-time` (40 \| 30), `computer vision` (38 \| 28), `deep learning` (10 \| 2), `bounding box` (9 \| 2), `machine vision` (8 \| 6), `confidence` (6 \| 0), `post-processing` (5 \| 0), `pipeline` (2 \| 0), `exposure` (2 \| 1), `frame rate` (2 \| 2), `machine learning` (2 \| 2), `forward pass` (1 \| 1) | `set data` (0), `bingkai` (0), `waktu nyata` (0), `penglihatan mesin` (0), `pembelajaran mendalam` (0), `kotak pembatas` (3), `kepercayaan` (1), `paparan` (0), `lintasan maju` (0) |
| Metrics / Data | `file` (13 \| 0), `rata-rata` (10 \| 0), `error` (8 \| 0), `noise` (2 \| 0), `standar deviasi` (1 \| 0), `buffer` (1 \| 1) | `berkas` (2), `rerata` (0), `galat` (0), `derau` (0), `simpangan baku` (0) |
| Motion / Control | `encoder` (33 \| 1), `stepper` (33 \| 0), `driver` (27 \| 0), `closed-loop` (6 \| 2), `hardware` (4 \| 1), `homing` (4 \| 2), `sensorless homing` (3 \| 2), `open-loop` (2 \| 1), `wiring` (2 \| 0), `firmware` (2 \| 1) | `enkoder` (0), `penggerak` (for TMC2240), `pengawatan` (0) |
| Mechanics | `belt` (16 \| 16), `vacuum suction cup` (16 \| 16), `end effector` (12 \| 2), `pulley` (9 \| 0) | `efektor akhir` (0) |
| General | `flowchart` (16 \| 16), `et al.` (15 \| 1) | `dkk.` (0) |

*(Note on italics: `TA-2026.docx` consistently italicizes multi-word English concepts like `*dataset*`, `*real-time*`, `*computer vision*`, `*belt*`, `*vacuum suction cup*`, `*flowchart*`, while frequently leaving short embedded nouns like `driver`, `encoder`, `stepper`, `error`, `file`, `pulley`, `wiring` upright or italicized. In Markdown drafts, italicizing foreign terms in prose is fine per Pedoman EYD V, as long as the English word itself is preserved instead of translated into an obscure calque.)*

### 2.2 Extensions Adopted in `draft/bab1..bab5` (0× in Original `TA-2026.docx`)
These topics were added after the planning-phase `TA-2026.docx` (new hardware/tests); keep them in English rather than inventing KBBI calques:
- Vision/ML: `*gain*`, `*offline*`, `*binning*`, `*soak test*`, `*false positive*`, `*overfitting*`, `*throughput*`, `*end-to-end*` (avoid `penguatan`, `luring`, `deteksi semu`, `ujung ke ujung`).
- Firmware/PLC: `*superloop*`, `*hardware timer*`, `*soft limit*`, `*handshake*`, `*queue*`, `*follow-check*`, `*tracking error*` (avoid `pewaktu perangkat keras`, `batas lunak`, `jabat tangan`, `antrean`).
- Mechanics/CAD: `*leadscrew*`, `*gantry*`, `*carriage*`, `*pick-and-place*`, `*air gap*`, `*support*` (3D print), `*infill*`, `*creep*`, `*preload*`, `*routing*`, `*dial indicator*` (avoid `batang berulir`, `gantri`, `ambil-taruh`, `celah udara`, `rayapan`, `pratekan`, `perutean`, `jam ukur`).
- General: `rangkaian pengujian`, `kondisi`, `*sweep*`, `*plateau*` (avoid `kampanye pengujian`, `rezim`, `plato`).

### 2.3 Keep Upright & Context-Sensitive Words
- **Keep upright:** Proper nouns, hardware, protocols, acronyms (`YOLO26`, `yolo26n`, `Hikrobot MV-CE050-30UC`, `STM32H723ZET6`, `SKR Octopus Pro V1.1`, `TMC2240`, `AS5600`, `PLC Panasonic FP0H-C32T`, `UART`, `SPI`, `I2C`, `DMA`, `CRC16`, `NMS`, `PCA`, `ROI`, `GPU`, `CPU`, `HAL`, `SEGGER RTT`, `PLA+`, `GT2`). Wrap code identifiers, filenames, pins, and CLI flags in backticks `` ` ``.
- **Do not blindly find-and-replace:**
  - `penyangga` / `penopang`: use `penopang` / `penahan mekanis` for structural support, `*support*` for 3D-printing supports, and `*buffer*` **only** for RAM/UART/RTT ring buffers.
  - `selubung`: keep `selubung` for the physical sleeve of an electrolytic capacitor; use `*envelope*` for speed-acceleration envelopes.

---

## 3. Citations, Numbers, and Math

- **Citations:** IEEE numeric style in square brackets (`[6]`, `[6], [7]`). Use `et al.` for 3+ authors (`0×` `dkk.` in `TA-2026.docx`).
- **Numbers:** Indonesian decimal comma (`0,55`, `10,30 ms`, `40,9–57,5`) and dot thousands separator (`442.900`, `1.000`). Keep decimal dots inside backtick code/CLI tokens (`` `--conf 0.55` ``).
- **Math:** Write all formulas in LaTeX (`$...$` inline, `$$...$$` display with `(X.Y)` numbering).

---

## 4. Verbatim Style Anchors from `TA-2026.docx`

> **Tone reference only — do NOT copy technical facts from these excerpts.** They are extracted verbatim (with original `*italic*` runs preserved) from the planning-phase `TA-2026.docx`, which still references older plans (`STM32F446RE`, `micro-servo`, `YOLOv26` typo). Current hardware facts live in `draft/bab*.md` and the repo.

**Bab I (`p190`):**
> Pada industri manufaktur elektronika, proses pengendalian kualitas komponen memiliki peran yang sangat vital mengingat kompleksitas dan variasi komponen yang dihasilkan. Kapasitor sebagai salah satu komponen elektronika pasif yang paling banyak digunakan, terbagi dalam dua jenis utama yaitu kapasitor polar dan non-polar. Kapasitor polar memiliki polaritas tertentu dengan terminal positif dan negatif yang harus dipasang sesuai orientasi yang benar. Kesalahan orientasi kapasitor polar dapat mengakibatkan kegagalan fungsi pada rangkaian elektronik, bahkan menyebabkan kerusakan permanen pada produk akhir [3].

**Bab I (`p194`):**
> Di antara berbagai metode deep learning yang tersedia, algoritma YOLO (You Only Look Once) telah menjadi salah satu pendekatan yang paling populer untuk deteksi objek real-time. YOLO menggunakan pendekatan single-stage detection yang memungkinkan deteksi dan klasifikasi objek dilakukan secara simultan dalam satu proses *forward pass*. Ultralytics YOLO26, sebagai generasi terbaru dari keluarga YOLO yang dirilis pada Januari 2026, menawarkan peningkatan signifikan dalam hal akurasi dan efisiensi komputasi, dengan mAP (mean Average Precision) mencapai 40,9–57,5 pada *dataset* COCO *benchmark* [6], [7].

**Bab II (`p253`):**
> *Native End-to-End Inference* (NMS-Free) *YOLO*26 menggunakan desain *dual-head* yang memungkinkan inferensi tanpa post-processing *Non-Maximum Suppression* (NMS). Pada versi *YOLO* sebelumnya, NMS merupakan operasi pasca-inferensi yang membatasi kecepatan dan sulit dioptimasi pada hardware khusus. Dengan eliminasi NMS, *YOLO*26 mencapai latensi yang lebih rendah dan pipeline inferensi yang lebih sederhana [6].

**Bab III (`p873`):**
> Tahap pertama dalam sistem pergerakan manipulator adalah akuisisi citra menggunakan kamera yang dipasang di atas konveyor. Kamera menangkap gambar secara *real-time* dan mengirimkan frame ke PC untuk diproses oleh model *YOLO*v26 [6]. Model ini melakukan inferensi pada citra untuk mendeteksi keberadaan kapasitor, menentukan posisinya pada konveyor, menghitung deviasi orientasi dalam derajat, serta mengklasifikasikan jenis kapasitor (polar atau non-polar).

---

## 5. Measured Document Layout & Build Workflow

- **Page geometry (`word/document.xml` `sectPr` in `TA-2026.docx`):** A5 (`148,0 × 210,0 mm`), margins Top `20,0 mm`, Bottom `27,0 mm`, Left `23,8–25,0 mm`, Right `18,0 mm`.
- **Body style (`word/styles.xml` `Normal`):** `9 pt` (`sz=18` half-points), `1,0` line spacing (`line=240`, `after=0`). `Tabel X.Y` caption above table; `Gambar X.Y` caption below figure.
- **Single source of truth:** Edit `docs/Buku-Tugas-Akhir/draft/bab1_pendahuluan.md` through `bab5_kesimpulan_daftar_pustaka.md`.
- **LaTeX PDF build:**
  ```bash
  python docs/Buku-Tugas-Akhir/latex/build_latex.py
  cd docs/Buku-Tugas-Akhir/latex && tectonic -X compile main.tex
  ```
- **Word `.docx` export:** `pandoc` is installed (`C:\Users\limbongmoris\Tools\bin\pandoc.EXE`); for future `.docx` generation, compile `draft/bab*.md` with `pandoc --reference-doc=docs/Buku-Tugas-Akhir/TA-2026.docx` (converts `$math$` to native Word OMML and inherits template styles) rather than hand-patching OOXML runs.
