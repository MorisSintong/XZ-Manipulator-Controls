# Kalibrasi Homography (px -> mm konveyor)

File: `VisionSystem/homography.json` (dipakai via `--homography VisionSystem/homography.json`).

- Tanggal: 2026-12-23
- Kamera: Hikrobot MV-CE050-30UC (SDK), profil `camera_config.json` (binning 2x2, 1296x972, FOV penuh)
- Override saat kalibrasi saja: eksposur 25000 us, gain 3 dB (tidak mengubah `camera_config.json`)
- Target: `calibration_grid_a4.pdf` 200x140 mm, dicetak 100%, kertas diratakan di permukaan sabuk
- Titik: 9 target P1..P9, world mm = (0,0) (100,0) (200,0) (0,70) (100,70) (200,70) (0,140) (100,140) (200,140)
- Orientasi gambar: tegak, P1 (0,0) kiri bawah, +X ke kanan, +Y ke atas
- Deteksi titik: otomatis (HoughCircles + fitEllipse), bukan klik manual
- RMS error: 0.116 mm (error per titik ~0.03-0.20 mm)
- Bukti: `homography_calib_frame.png` (frame sumber), `homography_check.png` (overlay verifikasi)

Catatan penggunaan:
- Valid hanya selama posisi/fokus kamera dan tinggi bidang kerja tidak berubah; ulangi kalibrasi bila bergeser.
- Bidang kalibrasi = permukaan sabuk. Koreksi tinggi kapasitor (h_cap) belum diterapkan.
- Koordinat grid relatif terhadap P1; mesin: `X_machine = X0 + X_grid` (X0 = posisi nozzle X di P1, diukur di bench).
