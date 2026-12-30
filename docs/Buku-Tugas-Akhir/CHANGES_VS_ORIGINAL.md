# Ringkasan Perubahan vs `TA-2026.docx` (Revisi *In-Place*, Template Dipertahankan)

Dokumen asli [`TA-2026.docx`](TA-2026.docx) dan templat resmi [`Raw-Template/F-VI - TEMPLAT DAN PANDUAN  TUGAS AKHIR - MK.docx`](Raw-Template/F-VI%20-%20TEMPLAT%20DAN%20PANDUAN%20%20TUGAS%20AKHIR%20-%20MK.docx) **tidak diubah sama sekali**.

Seluruh revisi dilakukan **in-place di dalam heading dan subheading asli** (`0` subbab `Heading2`/`Heading3` baru ditambahkan):
- **Bab 1:** tepat `6` `Heading2` asli (`1.1`–`1.6`)
- **Bab 2:** tepat `16` `Heading2` asli (`2.1`–`2.16`) & `6` `Heading3` asli (`2.3.1–2.3.2`, `2.14.1–2.14.4`)
- **Bab 3:** tepat `8` `Heading2` asli (`3.1`–`3.8`) & `44` `Heading3` asli (`3.1.1`–`3.8.8`)
- **Bab 4 (`Bab 4. Hasil dan Pembahasan`):** `0` `Heading2`/`Heading3` baru (menggantikan `Bab 4. Jadwal Pelaksanaan`, memakai judul paragraf tebal)
- **Bab 5 (`Bab 5. Kesimpulan dan Saran`):** `0` `Heading2`/`Heading3` baru (memakai judul paragraf tebal `Kesimpulan` dan `Saran`)
- **`Daftar Pustaka`**, **`Biodata`** (mengikuti tata letak templat `F-VI`), dan **`Lampiran`**

## File Hasil

| File | Keterangan |
| :--- | :--- |
| [`TA-2026-revised-highlighted.docx`](TA-2026-revised-highlighted.docx) | Salinan perbandingan dengan **Ringkasan Perubahan & Legenda Warna**, sorotan warna 3 tingkat, dan **komentar margin Word**. |
| [`TA-2026-revised-clean.docx`](TA-2026-revised-clean.docx) | Salinan bersih siap pengumpulan (isi identik tanpa sorotan atau komentar). |
| [`draft/TA-2026-v2.docx`](draft/TA-2026-v2.docx) | Salinan tersinkronisasi dari `TA-2026-revised-clean.docx`. |

## Legenda Warna pada `TA-2026-revised-highlighted.docx`

- **Tanpa sorotan (putih):** Tidak berubah dari `TA-2026.docx` awal (termasuk gambar asli yang dipertahankan).
- **Latar krem lembut + garis kiri amber (judul bertinta kuning hangat):** Diubah/diperbarui *in-place* di dalam subbab asli (hardware, pin, metode, tabel, angka, gambar pengganti, atau ketepatan sitasi).
- **Latar hijau sangat lembut + garis kiri hijau (judul bertinta hijau lembut):** Isi baru pada `Bab 4. Hasil dan Pembahasan` (termasuk `Simulasi Software-in-the-Loop (SIL)`), `Bab 5. Kesimpulan dan Saran`, `Biodata`, dan referensi `[24]`–`[62]`.
- **Komentar margin Word:** Ringkasan alasan perubahan di setiap bab/subbab dan gambar yang diganti/dihapus.

## Perubahan Utama

- **Sampul & Lembar Pengesahan:** `Proposal Tugas Akhir` → `Tugas Akhir`, `20.. (tahun)` → `2026`.
- **Hardware & Arsitektur:** `NUCLEO-STM32F446RE` → `STM32H723ZET6` (`SKR Octopus Pro V1.1`), *micro-servo* PWM → NEMA 11 `36T:36T` (1:1), FreeRTOS + Modbus TCP/IP → *bare-metal superloop* + `IWDG1` + *handshake* diskret 24 V terisolasi ke PLC Panasonic FP0H-C32T (dengan *interlock* `M_VacSeen`, *pass-through* `NON_ELCO` `HE2` 1 s, *boot-high hygiene* `PG11`, *cancelled-PICK re-arm latch*, dan pengungkapan `PG15` belum terpasang), `I2C3` → `I2C4` + LUT Flash 256-bin, `YOLOv26` → `yolo26n` + `CUDA Graph` FP32 (`5,49×`) + PCA kontinu + `XSafetyGuard` *fail-closed* + homografi `3×3`, serta gambar pendamping model CAD rakitan sistem lengkap (konveyor, kamera, manipulator, dua silinder pneumatik *stroke* 180 mm, dan dua *bin* sortasi).
- **Simulasi SIL (Bab 4):** Ditambahkan bagian khusus `Simulasi Software-in-the-Loop (SIL)` (6/6 CTest firmware, 6/6 simulator *ladder* FP0H-C32T, 59/59 `pytest` *vision*/SIL E2E, dan visualisasi 3D Rerun.io) sambil menjaga seluruh pengujian integrasi fisik (`INT-01`–`INT-03`) tetap berstatus `[TBD]`.
- **Gambar:** Foto perangkat keras & *flowchart* asli (`Gambar 2.1, 2.8, 2.9, 2.11` pada Bab 2 serta `Gambar 3.2–3.5` pada Bab 3) dipertahankan; `12` gambar diperbarui *in-place* ke diagram/render/grafik resolusi tinggi (`Gambar 2.5` YOLO26, `Gambar 2.6` SKR Octopus Pro V1.1, `Gambar 3.1` model-V, `Gambar 3.6` *pipeline vision*, `Gambar 3.7` elektrikal, `Gambar 3.8` CAD kinematika 3-sumbu, `Gambar 3.9` model CAD rakitan sistem lengkap (konveyor, kamera, manipulator, dua silinder pneumatik, dan dua *sorting bin*), `Gambar 3.10–3.14` grafik justifikasi mekanikal & kinematika tunggal 600 DPI yang dibuktikan dengan FEA CalculiX 2.23 C3D10 pada profil V-slot 2020 dan data RTT 500 Hz, `Gambar 3.15` FSM `xz_firmware`, serta `Gambar 3.16` diagram blok logika sekuens *ladder* 17-*rung* PLC Panasonic FP0H-C32T); `5` diagram konseptual Bab 2 baru ditambahkan (`Gambar 2.2–2.4` homografi & PCA, `Gambar 2.7` blok sistem STM32/SKR, `Gambar 2.10` struktur *frame* UART 18 *byte*); `6` gambar usang dihapus dengan komentar margin; dan `32` gambar hasil/grafik tunggal 600 DPI, FEA, serta bukti simulasi SIL Rerun.io ditambahkan pada Bab 4 (`Gambar 4.1–4.32`).
- **Daftar Pustaka:** `23` → `62` referensi terverifikasi (audit sitasi selesai; tanggal `"Dec. 2026"` pada `[10]` dihapus).
- **Gaya Bahasa:** `0` istilah terlarang sesuai [`STYLE_GUIDE.md`](STYLE_GUIDE.md).
- **Tipografi & Field Word:** `A5` (`148,0 × 210,0 mm`), indent `0,50 cm`, `updateFields=true`, `Daftar Gambar` mencakup `Gambar 2.`, `Gambar 3.`, dan `Gambar 4.`, `Heading1` kosong pemisah halaman Bab 1–2 telah diperbaiki agar tidak muncul kosong di `Daftar Isi`.
