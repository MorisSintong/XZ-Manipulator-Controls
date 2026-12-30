# Kalibrasi Homography (px -> mm konveyor)

File: `VisionSystem/homography.json` (dipakai via `--homography VisionSystem/homography.json`).

- Tanggal: 2026-12-23
- Kamera: Hikrobot MV-CE050-30UC (SDK), profil `camera_config.json` (binning 2x2, 1296x972, FOV penuh)
- Override saat kalibrasi saja: eksposur 25000 us, gain 3 dB (tidak mengubah `camera_config.json`)
- Target: `calibration_grid_a4.pdf` 200x140 mm, dicetak 100%, kertas diratakan di permukaan sabuk
- Titik: 9 target P1..P9, world mm = (0,0) (100,0) (200,0) (0,70) (100,70) (200,70) (0,140) (100,140) (200,140)
- Orientasi gambar: tegak, P1 (0,0) kiri bawah, +X ke kanan, +Y ke atas
- Deteksi titik: otomatis (HoughCircles + fitEllipse), bukan klik manual
- RMS error: 0.116 mm (error per titik ~0.03-0.21 mm, maks P8 = 0.212 mm; LOO-CV RMS = 0.269 mm)
- Validasi sabuk 190 mm live: tepi kiri `X_grid = 2.43 ± 0.60 mm`, tepi kanan `X_grid = 191.90 ± 0.49 mm`, lebar terukur `189.47 ± 0.23 mm` (selisih `-0.53 mm` / `0.28%` terhadap sabuk fisik 190 mm)
- Bukti: `homography_calib_frame.png` (frame sumber), `homography_check.png` (overlay verifikasi)

Catatan penggunaan:
- Valid hanya selama posisi/fokus kamera dan tinggi bidang kerja tidak berubah; ulangi kalibrasi bila bergeser.
- Bidang kalibrasi = permukaan sabuk. Koreksi tinggi kapasitor (h_cap) belum diterapkan.
- Koordinat grid relatif terhadap P1; mesin: `X_machine = X0 + X_grid` (atur `X0` lewat `--x-offset-mm` atau `conveyor_belt_mm.x_offset_mm` setelah diukur di bench).
- Pengaman batas X sisi host (`XSafetyGuard`) aktif otomatis saat homography dimuat: menolak target di luar zona aman sabuk `[x_min + margin, x_max - margin]` (`[7.4, 186.9] mm`) dan di luar soft-limit mesin `[10.0, 213.5] mm` (hard span `223.5 mm`) sebelum dikirim ke STM32.
