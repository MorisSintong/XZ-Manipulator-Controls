# BAB IV HASIL DAN PEMBAHASAN

Bab ini menyajikan hasil pengujian yang telah dilaksanakan beserta pembahasannya. Seluruh angka pada bab ini bersumber dari catatan pengujian terarsip dan dilaporkan apa adanya, termasuk hasil yang belum memenuhi target perancangan pada Tabel 1.1. Pemisahan antara hasil yang telah terukur dan hasil yang masih menunggu pengujian dijaga secara ketat: bagian yang belum dikerjakan ditandai `[TBD]` dan tidak diisi dengan nilai perkiraan.

Ketentuan penulisan angka pada bab ini mengikuti kaidah Bahasa Indonesia, yaitu koma sebagai pemisah desimal (misalnya 0,1192 mm) dan titik sebagai pemisah ribuan (misalnya 442.900 sampel). Nama kelas model, nama *file*, dan identitas pin ditulis dalam huruf monospasi sesuai bentuk aslinya pada kode sumber.

Seluruh rangkaian pengujian dirangkum pada Tabel 4.1. Satu hal perlu dipahami sejak awal: kecuali pada subbab 4.4 (analisis CAD/FEA) dan subbab 4.5 (simulasi *Software-in-the-Loop*), seluruh hasil merupakan pengukuran pada tingkat subsistem. Pengujian terintegrasi fisik pada sel perakitan (kamera, konveyor, STM32, PLC, dan vakum bekerja bersamaan) belum dilaksanakan dan dibahas sebagai agenda pengujian pada subbab 4.6.

Tabel 4.1 Ringkasan rangkaian pengujian dan statusnya.

| No | Rangkaian pengujian | Tanggal | Platform dan cakupan data | Status |
|:--:|:--|:--|:--|:--|
| 1 | Kualifikasi sistem *machine vision* | 2026-12-19 | Hikrobot MV-CE050-30UC, MVS SDK, `yolo26n`, GPU GTX 1660 Ti; 7 fase, termasuk 500 *frame* langsung pada 10 skenario | Selesai |
| 2 | Kalibrasi encoder AS5600, LUT Flash, dan konkurensi I²C | 2026-12-06 sampai 2026-12-08 | SKR Octopus Pro V1.1 (STM32H723ZET6, 400 MHz) di meja uji, motor tanpa beban | Selesai |
| 3 | Diagnostik gerak dan termal SEGGER RTT, tanpa beban | 2026-12-08 | 75.477 sampel (5 fase) dan 149.416 sampel (5 fase) | Selesai |
| 4 | Diagnostik gerak dan termal SEGGER RTT, rakitan penuh sebelum redesain | 2026-12-10 | 218.007 sampel (6 fase) pada *gantry* terpasang | Selesai |
| 5 | Perbandingan redesain CAD dan analisis elemen hingga | 2026-12-21 | 16 komponen cetak PLA+; 36 solusi CalculiX; analisis geometri (bukan pengukuran fisik) | Selesai (simulasi) |
| 6 | Simulasi *Software-in-the-Loop* (SIL) | 2026-12-29 | *Unit test* firmware C11 (6/6), simulator *ladder* FP0H-C32T (6/6), pengujian *vision* & SIL E2E (59/59), serta visualisasi 3D Rerun.io | Selesai (simulasi SIL) |
| 7 | Pengujian ulang rakitan redesain dan integrasi fisik *end-to-end* | — | Sel perakitan lengkap | `[TBD]` |

## 4.1 Hasil Kualifikasi Sistem *Machine Vision* (2026-12-19)

Kualifikasi sistem penglihatan dilaksanakan dalam tujuh fase pada kamera Hikrobot MV-CE050-30UC (USB3 Vision, MVS SDK), model `yolo26n` (dilatih pada 15 Desember 2026), dan inferensi FP32 `torch.cuda.CUDAGraph` pada GPU NVIDIA GeForce GTX 1660 Ti. Konfigurasi desain final kamera adalah format `BayerGR8`, *binning* perangkat keras 2×2 pada resolusi 1296×972 piksel (100 % bidang pandang), waktu *exposure* 8 ms, dan *gain* 0 dB, yang tersimpan pada *file* konfigurasi kamera dan memori internal `UserSet1` kamera. Ambang *confidence* desain final adalah 0,55 dan ambang IoU adalah 0,45. Orientasi kontinu dihitung dengan konvensi kompas searah jarum jam, yaitu 0° apabila kaki kapasitor menghadap ke atas (orientasi benar), 90° ke kanan, 180° ke bawah, dan 270° ke kiri (`DEFAULT_SUDUT_REF = 0,0°`).

Kelas pada model yang dipakai bernama `Kapasitor_Elco_Orientas_Benar` (selanjutnya disebut `Elco_Benar`), `Kapasitor_Orientasi_Salah` (`Elco_Salah`), dan `Bukan_Kapasitor`. Sabuk kosong ditangani sebagai kondisi tanpa deteksi (`Null`) dan dibedakan dari objek asing `Bukan_Kapasitor`.

### 4.1.1 Karakterisasi Kamera dan *Throughput* Sistem

Kamera menegosiasikan tautan USB 2.0 *High-Speed* dengan laju maksimum 37,5 MB/s sehingga resolusi penuh 5 MP (2592×1944) hanya mencapai 7,44 FPS pada `BayerGR8`. *Binning* perangkat keras 2×2 menurunkan muatan data empat kali lipat (5,04 MB menjadi 1,26 MB per *frame*) tanpa mengurangi bidang pandang, sekaligus meningkatkan sensitivitas sehingga *gain* dapat dikunci pada 0 dB. Hasil audit enam profil sensor disajikan pada Tabel 4.2.

Tabel 4.2 Hasil audit profil sensor kamera pada MVS SDK.

| Profil | Resolusi | Format | Muatan | *Exposure* / *gain* | FPS terukur | *Drop* / *lost* |
|:--|:--:|:--:|--:|:--:|--:|:--:|
| `M1_5MP_BayerGR8` | 2592×1944 | `BayerGR8` | 5,04 MB | 10 ms / 0 dB | 7,44 | 0 / 0 |
| `M2_5MP_BGR8` | 2592×1944 | `BGR8Packed` | 15,12 MB | 10 ms / 0 dB | 2,48 | 0 / 0 |
| `M3_Decim2x2` | 1296×972 | `BayerGR8` | 1,26 MB | 8 ms / 0 dB | 29,74 | 0 / 0 |
| `M4_ROI_1280x960` | 1280×960 | `BayerGR8` | 1,23 MB | 8 ms / 0 dB | 30,50 | 0 / 0 |
| `M5_Bin2_720p` | 1280×720 | `BayerGR8` | 0,92 MB | 8 ms / 0 dB | 39,80 | 0 / 0 |
| **`M6_Prod_Bin2x2` (desain final)** | **1296×972** | **`BayerGR8`** | **1,26 MB** | **8 ms / 0 dB** | **29,68** | **0 / 0** |

![Gambar 4.1 Perbandingan *frame rate* (FPS) enam profil sensor kamera MV-CE050-30UC pada tautan USB 2.0 *High-Speed* (Tabel 4.2).](figures/g4_cam_profiles.png){width=13cm}

*Sweep* waktu *exposure* dari 2 ms hingga 10 ms mempertahankan laju *frame* penuh (29,55 sampai 29,64 FPS). Pada 15 ms laju turun menjadi 26,69 FPS dan sabuk mulai silau (rata-rata kecerahan 146,2). *Exposure* 8 ms dipilih karena memberikan kecerahan rata-rata 82,0, ketajaman tinggi, saturasi 3,20 % (hanya pada rel baja tahan karat di tepi kanan), dan cukup singkat untuk mencegah *motion blur* saat sabuk bergerak (Gambar 4.2). Uji fidelitas warna `BayerGR8` terhadap `BGR8Packed` menghasilkan selisih kanal |ΔB| = 0,735, |ΔG| = 0,096, dan |ΔR| = 2,297 dari skala 255 sehingga tidak terjadi pertukaran kanal merah dan biru, dengan penghematan *bandwidth* USB sebesar 67 %. Lima siklus pembukaan, pembacaan, dan pelepasan MVS SDK lolos seluruhnya tanpa kebocoran *handle*.

![Gambar 4.2 Hasil *sweep* waktu *exposure* 2–15 ms pada *binning* 2×2: kestabilan FPS terhadap kecerahan rata-rata dan pemilihan titik kerja 8 ms.](figures/g4_exposure_sweep.png){width=12.5cm}

Uji *soak* 300 *frame* langsung dijalankan pada seluruh *pipeline* desain final: pengambilan *frame* terbaru, deteksi *CUDA Graph*, perhitungan sudut, *conveyor tracker*, pengemasan 18 *byte* CRC16, dan jendela pratinjau OpenCV 960×720. Hasilnya disajikan pada Tabel 4.3.

Tabel 4.3 Statistik uji *soak* 300 *frame* langsung (durasi 10,396 detik).

| Metrik | Rata-rata | Standar deviasi | Median (P50) | P95 | P99 | Maksimum |
|:--|--:|--:|--:|--:|--:|--:|
| Selang antar-*frame* (`dt_ms`) | 34,19 ms | 9,95 ms | 33,56 ms | 36,49 ms | 45,74 ms | 158,63 ms |
| Inferensi YOLO (`yolo_ms`) | 13,09 ms | 10,09 ms | 9,11 ms | 20,05 ms | 23,46 ms | 130,93 ms |
| Anotasi dan tampilan (`disp_ms`) | 6,91 ms | 6,90 ms | 6,16 ms | 9,98 ms | 14,04 ms | 121,45 ms |
| Total komputasi aktif | 20,05 ms | 15,97 ms | 16,18 ms | 27,46 ms | 32,81 ms | 253,17 ms |

*Throughput* *end-to-end* terukur 28,86 FPS (97 % dari batas sensor 29,77 FPS) dengan nol paket USB hilang dan 300 dari 300 paket 18 *byte* CRC16 valid pada tingkat pengemasan. Dibandingkan dengan konfigurasi dasar pada 2026-12-12 (14,23 FPS pada CPU, ROI 1600×1400, *exposure* 25 ms, *gain* 8 dB), laju meningkat 2,03 kali. Distribusi waktu eksekusi dan selang antar-*frame* pada 300 *frame* langsung disajikan pada Gambar 4.3. Nilai ini memenuhi acuan operasi ≥ 25 FPS, tetapi perlu dicatat bahwa pengemasan 18 *byte* pada uji ini diperiksa tanpa tautan serial ke STM32 (opsi `--no-uart` pada perintah reproduksi yang dicatat); verifikasi tautan serial langsung dijadwalkan pada pengujian INT-01 (subbab 4.6).

![Gambar 4.3 Distribusi *raincloud* waktu pemrosesan dan selang antar-*frame* pada uji *soak* 300 *frame* langsung terhadap batas 25 FPS / 40 ms (Tabel 4.3).](figures/g4_soak_latency.png){width=13.5cm}

Pada sabuk kosong dengan rel logam mengilap di sisi kanan, ambang bawaan `--conf 0,40` menghasilkan 9 dari 300 *frame* (3,0 %) berisi deteksi sesaat `Bukan_Kapasitor` dengan *confidence* rendah (0,406 sampai 0,500), tanpa deteksi palsu `Elco` dan tanpa pemicu *tracker* palsu. Seluruh deteksi kapasitor nyata berada pada *confidence* 76,4 % sampai 89,6 %, sehingga ambang desain final dinaikkan menjadi 0,55. Dampak kenaikan ambang ini pada uji langsung dibahas pada subbab 4.1.4.

### 4.1.2 Akselerasi Inferensi GPU

Mesin inferensi dibandingkan pada 100 iterasi per mode menggunakan citra kamera nyata 1296×972 yang di-*letterbox* menjadi 640×480, dengan `torch.cuda.synchronize()` pada setiap iterasi. Hasilnya disajikan pada Tabel 4.4.

Tabel 4.4 Perbandingan mode eksekusi inferensi pada GPU GTX 1660 Ti.

| Mode eksekusi | Rata-rata (ms) | Standar deviasi (ms) | P50 (ms) | P95 (ms) | P99 (ms) | *Throughput* | Percepatan | Selisih maks. kotak | Selisih maks. *conf* |
|:--|--:|--:|--:|--:|--:|--:|:--:|--:|--:|
| `PyTorch_Eager_FP32` | 56,53 | 10,14 | 56,36 | 70,90 | 77,17 | 17,69 FPS | 1,00× | 0,000 px | 0,000000 |
| `PyTorch_Eager_FP16` | 53,34 | 10,60 | 51,38 | 71,46 | 76,94 | 18,75 FPS | 1,06× | 0,417 px | 0,000174 |
| **`CUDA_Graph_FP32`** | **10,30** | **0,71** | **10,23** | **11,38** | **12,09** | **97,06 FPS** | **5,49×** | **0,000 px** | **0,000000** |

Percepatan didefinisikan sebagai perbandingan waktu inferensi rata-rata,

$$S = \frac{t_{\mathrm{eager}}}{t_{\mathrm{graph}}} = \frac{56{,}53\ \mathrm{ms}}{10{,}30\ \mathrm{ms}} \approx 5{,}49 \qquad (4.1)$$

dengan $t_{\mathrm{eager}}$ adalah waktu inferensi rata-rata pada mode *eager* FP32 (ms) dan $t_{\mathrm{graph}}$ adalah waktu inferensi rata-rata pada mode *CUDA Graph* FP32 (ms).

![Gambar 4.4 Perbandingan latensi inferensi mode *eager* dan *CUDA Graph* FP32 pada GPU GTX 1660 Ti (Tabel 4.4).](../../testing/records/vision_system_full_qualification_20261219/fig_v3_inference_eager_vs_cudagraph.png)

Pada Windows dengan model driver WDDM, eksekusi mode *eager* didominasi oleh biaya *queue* peluncuran ratusan kernel CUDA berukuran kecil. Penangkapan seluruh *forward pass* beserta *preprocessing* tensor ke dalam satu `CUDAGraph` menghilangkan biaya tersebut [50] sehingga latensi turun dari 56,53 ms menjadi 10,30 ms. Standar deviasi turun 14 kali (10,14 ms menjadi 0,71 ms) dan hasil identik bit terhadap `model.predict()` FP32 (selisih maksimum kotak 0,000 px dan *confidence* 0,000000). Kestabilan latensi ini sama pentingnya dengan kecepatannya karena menentukan batas atas keterlambatan antara deteksi dan perintah gerak pada *conveyor tracker*. Pada kode, pascapemrosesan tetap memanggil `non_max_suppression` dengan parameter `--iou 0,45`; jalur *end-to-end* tanpa NMS hanya aktif apabila *checkpoint* yang dimuat mengekspos `end2end=True`.

### 4.1.3 Re-kualifikasi Delapan Pose Kamera Nyata

Model baru `yolo26n` diuji ulang pada delapan citra mentah kamera yang sama dengan uji 2026-12-12, yaitu pose 0° sampai 315° dengan kelipatan 45°. Pada uji 2026-12-12, model lama mengklasifikasikan seluruh pose diagonal (45°, 135°, 225°, 315°) sebagai `Bukan_Elco` pada 200 dari 200 *frame*, sehingga keputusan QC menolak kapasitor dan sudut keluaran 0,0°. Hasil perbandingan disajikan pada Tabel 4.5.

Tabel 4.5 Hasil re-kualifikasi delapan pose kamera nyata (baseline 2026-12-12 dibanding model `yolo26n` 2026-12-19).

| Pose | Jenis | Target kompas | Baseline 2026-12-12 | Kelas model baru | *Conf* | Sudut *end-to-end* | Keputusan QC |
|:--|:--:|--:|:--|:--|--:|--:|:--|
| `P01_000deg` | Ortogonal | 180,0° | `Elco_Benar` (81,6 %) | `Kapasitor_Orientasi_Salah` | 86,1 % | 183,05° | SALAH (sesuai) |
| `P02_045deg` | Diagonal | 135,0° | `Bukan_Elco` (91,1 %, gagal) | `Kapasitor_Orientasi_Salah` | 88,1 % | 141,30° | SALAH (sesuai) |
| `P03_090deg` | Ortogonal | 90,0° | `Elco_Salah` (92,6 %) | `Kapasitor_Orientasi_Salah` | 84,4 % | 91,00° | SALAH (sesuai) |
| `P04_135deg` | Diagonal | 45,0° | `Bukan_Elco` (87,1 %, gagal) | `Kapasitor_Orientasi_Salah` | 89,2 % | 55,68° | SALAH (sesuai) |
| `P05_180deg` | Ortogonal | 0,0° | `Elco_Salah` (68,4 %) | `Kapasitor_Elco_Orientas_Benar` | 76,4 % | 356,20° | BENAR (sesuai) |
| `P06_225deg` | Diagonal | 315,0° | `Bukan_Elco` (86,6 %, gagal) | `Kapasitor_Orientasi_Salah` | 87,0 % | 312,66° | SALAH (sesuai) |
| `P07_270deg` | Ortogonal | 270,0° | `Elco_Salah` (74,5 %) | `Kapasitor_Orientasi_Salah` | 89,6 % | 274,58° | SALAH (sesuai) |
| `P08_315deg` | Diagonal | 225,0° | `Bukan_Elco` (91,0 %, gagal) | `Kapasitor_Orientasi_Salah` | 82,5 % | 220,21° | SALAH (sesuai) |
| **Total** | **8 pose** | | **Ortogonal 4/4; diagonal 0/4** | **Ortogonal 4/4; diagonal 4/4 (8/8)** | **rata-rata 85,4 %** | | **8/8 (100 %)** |

Kegagalan diagonal pada baseline kini teratasi sepenuhnya (Gambar 4.5): empat pose diagonal terdeteksi dengan *confidence* 82,5 % sampai 89,2 %, delapan dari delapan pose lolos segmentasi `BG_DIFF` dengan `taper_mass` (rasio massa minimum 3,07 kali terhadap ambang 1,45 kali), dan seluruh keputusan QC serta koreksi putar searah jarum jam konsisten dengan `DEFAULT_SUDUT_REF = 0,0°`.

![Gambar 4.5 Diagram kompas re-kualifikasi delapan pose kamera nyata: kegagalan pose diagonal pada baseline 2026-12-12 dibanding kelulusan 8/8 pada model `yolo26n` 2026-12-19 (Tabel 4.5).](figures/g4_8pose_compass.png){width=10.5cm}

Pada enam citra sintetis dua dimensi sederhana (`tc01` sampai `tc06`), lima citra terklasifikasi sesuai, sedangkan `tc01` (gambar grafis polos) terklasifikasi `Bukan_Kapasitor`. Hal ini konsisten dengan data pelatihan yang seluruhnya berupa foto kamera industri nyata, dan bukan merupakan temuan negatif untuk kasus penggunaan sebenarnya.

### 4.1.4 Uji Langsung 10 Skenario *Real-Case* (500 *Frame*)

Sepuluh skenario fisik diambil langsung di bawah kamera desain final sebanyak 50 *frame* per skenario, sehingga total 500 *frame* (kode `RC-04` sampai `RC-07` pada matriks perencanaan). Hasilnya disajikan pada Tabel 4.6. Kolom selisih terhadap nominal dihitung dari median sirkular sudut terhadap sudut nominal penempatan.

Tabel 4.6 Hasil uji langsung 10 skenario *real-case* (konfigurasi desain final, `--conf 0,55`).

| Skenario | Kode | Kelas dan target kompas | Akurasi kelas | *Conf* rata-rata | Median sirkular | Selisih terhadap nominal | Repeatabilitas 1σ | *Flip* polaritas | Rasio massa min. |
|:--|:--:|:--|:--:|--:|--:|--:|--:|:--:|--:|
| `S01_Null_Belt` | RC-07 | `Null` (sabuk kosong) | 49/50 (98,0 %) | 55,1 % (1 *blip*) | — | — | — | 0 | — |
| `S02_Benar_180deg` | RC-04 | `Elco_Benar` (0°) | 50/50 (100 %) | 77,6 % | 359,87° | −0,13° | 0,108° | 0 | 8,24× |
| `S03_Salah_000deg` | RC-05 | `Elco_Salah` (180°) | 50/50 (100 %) | 94,4 % | 179,18° | −0,82° | 0,207° | 0 | 7,41× |
| `S04_Salah_045deg` | RC-05 | `Elco_Salah` (135°) | 50/50 (100 %) | 95,1 % | 131,88° | −3,12° | 0,300° | 0 | 5,36× |
| `S05_Salah_090deg` | RC-05 | `Elco_Salah` (90°) | 50/50 (100 %) | 91,8 % | 87,01° | −2,99° | 0,110° | 0 | 7,07× |
| `S06_Salah_135deg` | RC-05 | `Elco_Salah` (45°) | 50/50 (100 %) | 94,4 % | 45,38° | +0,38° | 0,427° | 0 | 5,03× |
| `S07_Salah_225deg` | RC-05 | `Elco_Salah` (315°) | 50/50 (100 %) | 95,3 % | 304,54° | −10,46° | 0,135° | 0 | 6,66× |
| `S08_Salah_270deg` | RC-05 | `Elco_Salah` (270°) | 50/50 (100 %) | 93,0 % | 264,41° | −5,59° | 0,308° | 0 | 5,32× |
| `S09_Salah_315deg` | RC-05 | `Elco_Salah` (225°) | 50/50 (100 %) | 94,9 % | 220,46° | −4,54° | 0,340° | 0 | 6,02× |
| `S10_Bukan_Kapasitor` | RC-06 | `Bukan_Kapasitor` (kapasitor film kuning) | 50/50 (100 %) | 90,4 % | — | — | — | 0 | — |
| **Total** | | **4 kelas** | **499/500 (99,80 %)** | **92,0 %** | | | **0,11° sampai 0,43°** | **0/400** | **min. 5,03×** |

Matriks konfusi empat kelas pada 500 *frame* adalah sebagai berikut: `Null` 49/50 (satu *blip* `Bukan_Kapasitor` pada *confidence* 55,1 %), `Elco_Benar` 50/50, `Elco_Salah` 350/350, dan `Bukan_Kapasitor` 50/50. Tidak terdapat pertukaran kelas kritis antara `Elco_Benar`, `Elco_Salah`, dan `Bukan_Kapasitor`. Laju *frame* terukur 16,24 sampai 27,66 FPS (rata-rata 23,55 FPS), dengan nol paket hilang dan 500 dari 500 paket CRC16 valid.

![Gambar 4.6 Matriks konfusi empat kelas dan akurasi per skenario pada uji langsung.](../../testing/records/vision_system_full_qualification_20261219/fig_v9_live_confusion_matrix_and_rc.png)

Ada empat hal yang perlu dicermati secara jujur pada hasil ini.

1. Akurasi 99,80 % dihitung pada 500 *frame* yang berasal dari sepuluh penempatan objek (satu penempatan per skenario). *Frame* dalam satu skenario sangat berkorelasi, sehingga angka ini tidak setara dengan akurasi pada 500 objek independen. Angka ini adalah bukti bahwa model dan estimator stabil terhadap *noise* antar-*frame* pada pose yang diuji, bukan estimasi kinerja pada populasi kapasitor di lini produksi.
2. Satu *blip* pada skenario `S01` menunjukkan bahwa kenaikan ambang ke 0,55 belum mengeliminasi seluruh deteksi palsu pada sabuk kosong. Pada uji *soak* dengan ambang 0,40 diperoleh 9 dari 300 *frame* berisi *blip*; pada uji langsung dengan ambang 0,55 diperoleh 1 dari 50 *frame* (*confidence* 55,1 %, hanya sedikit di atas ambang). Jumlah ini sangat kecil, tetapi masih mungkin memicu *tracker* apabila terjadi pada beberapa *frame* berurutan; peredaman pada tingkat *tracker* (*debounce*) tetap diperlukan.
3. Pada pose non-vertikal, selisih median sudut terhadap nominal mencapai −10,46° (`S07`). Selisih ini belum dapat dipisahkan dari *error* penempatan manual karena tidak ada referensi sudut eksternal (misalnya *jig* putar) pada pengujian langsung. Repeatabilitas antar-*frame* yang sempit (1σ 0,11° sampai 0,43°) hanya membuktikan estimator stabil, bukan akurat terhadap sudut absolut. Akurasi absolut estimator diverifikasi pada uji *angle sweep* terkendali pada subbab 4.1.6.
4. Kelas `Elco_Benar` pada `S02` memiliki *confidence* rata-rata terendah (77,6 %) di antara skenario berkelas kapasitor, tetapi masih berada di atas ambang desain final 0,55; margin ini perlu dipantau apabila *dataset* diperluas.

### 4.1.5 Temuan Empiris: *Flip* Polaritas 180° pada ROI Vertikal Ketat

Uji langsung mengungkap cacat halus pada modul estimasi orientasi yang tidak muncul pada pose miring atau horizontal. Pada enam pose lain (45° sampai 315°) repeatabilitas sangat baik (1σ 0,111° sampai 0,432°, tanpa *flip* pada 300 *frame*). Namun pada dua pose vertikal ketat (`S02` dan `S03`, *bounding box* YOLO sekitar 88×291 piksel) terjadi *flip* polaritas tepat 180° pada 4 dari 50 *frame* (`S02`) dan 24 dari 50 *frame* (`S03`).

Akar penyebabnya ditelusuri pada 22 *bounding box* unik. Pada kotak vertikal ketat, bodi kapasitor yang gelap menyentuh tiga sisi tepi ROI sehingga fraksi sentuhan tepi pada topeng latar (`_border_touch_fraction(bg_mask)`) berada tepat di sekitar ambang 0,55 (0,525 sampai 0,603). Pergeseran kotak YOLO sebesar satu piksel sudah cukup untuk melampaui ambang sehingga topeng `BG_DIFF` yang benar dibuang dan program jatuh ke cadangan binarisasi Otsu. Otsu justru mensegmentasi sabuk abu-abu di sekitar kaki sebagai latar depan sehingga polaritas `taper_mass` terbalik tepat 180° (kontras 1,4 dibanding 105,4 pada segmentasi yang benar).

Remediasi yang diterapkan terdiri atas empat langkah: (1) fungsi `extract_padded_roi(frame, bbox, min_pad=8)` agar tepi ROI selalu memuat margin sabuk murni, (2) pelonggaran ambang menjadi `bg_border_frac < 0,72` untuk melindungi pemanggil tanpa *padding*, (3) penyelarasan koordinat ke konvensi kompas searah jarum jam melalui proyeksi `atan2(ux, -uy)`, dan (4) penambahan kasus uji regresi otomatis khusus untuk pose vertikal ketat berlatar gelap. Hasil verifikasi disajikan pada Tabel 4.7.

Tabel 4.7 Jumlah *flip* polaritas sebelum dan sesudah perbaikan ROI berpadding.

| Skenario | Orientasi | *Flip* sebelum perbaikan | *Flip* sesudah perbaikan | Median sirkular sesudah | Repeatabilitas 1σ |
|:--|:--|:--:|:--:|--:|--:|
| `S02` | Kaki ATAS (0°) | 4/50 | 0/50 | 359,87° (−0,13°) | 0,108° |
| `S03` | Kaki BAWAH (180°) | 24/50 | 0/50 | 179,18° (−0,82°) | 0,207° |
| **Total** | | **28/100** | **0/100** | | |

Temuan ini penting secara metodologis karena kegagalan hanya muncul pada kombinasi geometri *bounding box* dan kontras sabuk tertentu, dan tidak terdeteksi oleh uji sintetis. Penurunan tingkat *flip* polaritas 180° dari 28/100 menjadi 0/100 sesudah perbaikan *padded ROI* ditunjukkan pada Gambar 4.7. Rangkaian uji regresi otomatis subsistem visi komputer kini berstatus 55/55 lulus dan rangkaian `pytest` 19/19 lulus.

![Gambar 4.7 Eliminasi *flip* polaritas 180° pada pose vertikal ketat (`S02` dan `S03`) sebelum dan sesudah penerapan `extract_padded_roi` (Tabel 4.7).](figures/g4_polarity_flip_fix.png){width=12cm}

### 4.1.6 Akurasi Sudut Kontinu 360°

Akurasi estimator sudut diuji dengan *sweep* 72 sudut (0° sampai 355°, langkah 5°) pada dua kondisi kontras, sehingga total 144 sampel. *Error* rata-rata absolut (MAE) dihitung sebagai

$$\mathrm{MAE} = \frac{1}{N}\sum_{i=1}^{N}\left|\mathrm{wrap}_{180}\!\left(\hat{\theta}_i-\theta_i\right)\right| \qquad (4.2)$$

dengan $N$ jumlah sudut uji, $\hat{\theta}_i$ sudut hasil estimasi (derajat), $\theta_i$ sudut acuan uji (derajat), dan $\mathrm{wrap}_{180}(\cdot)$ operator yang memetakan selisih sudut ke rentang $[-180°, 180°)$.

Tabel 4.8 Hasil *angle sweep* kontinu 360° (144 sampel).

| Kondisi uji | Jumlah sudut | MAE | RMSE | *Error* absolut maks. | Lulus ≤ ±2,5° | *Flip* polaritas | Rasio massa min. | Latensi rata-rata (P99) |
|:--|:--:|--:|--:|--:|:--:|:--:|--:|--:|
| Kontras standar | 72 | 0,038° | 0,044° | 0,070° | 72/72 (100 %) | 0 | 1,02× (cadangan kecerahan) | 3,25 ms (5,35 ms) |
| Sabuk gelap di atas gelap | 72 | 0,149° | 0,184° | 0,370° | 72/72 (100 %) | 0 | 1,94× | 2,3 ms |

Seluruh 144 sampel berada jauh di dalam target ±2,5° pada Tabel 1.1 (*error* maksimum 0,370°, yaitu sekitar 15 % dari batas). Pada kondisi kontras standar, rasio massa minimum 1,02 kali menunjukkan bahwa estimator beralih ke cadangan kecerahan, bukan polaritas berbasis massa; kasus ini tetap lulus tanpa *flip*, tetapi kualitas polaritasnya lebih bergantung pada kontras.

![Gambar 4.8 Akurasi sudut 360° dan perbandingan delapan pose sebelum dan sesudah model baru.](../../testing/records/vision_system_full_qualification_20261219/fig_v4_360_accuracy_and_8pose_before_after.png)

### 4.1.7 *Tracker* Konveyor, Homografi, dan Protokol UART 18 *Byte*

Ketiga komponen penghubung penglihatan ke gerak diuji pada Fase 6 dan hasilnya disajikan pada Tabel 4.9.

Tabel 4.9 Hasil uji *conveyor tracker*, kalibrasi homografi 3×3, dan protokol UART 18 *byte* CRC16.

| Komponen | Skenario uji | Hasil |
|:--|:--|:--|
| `ConveyorTracker` (pemicu *one-shot*) | 100 objek × 40 *frame* (4.000 *frame*) melintasi garis inspeksi | 100/100 memicu tepat satu kali; 0 duplikat; 0 terlewat |
| `ConveyorTracker` (penolakan *glitch*) | *Flip* polaritas 180° satu *frame* dan batas 359,5°/0,5° pada 100 objek, median sirkular jendela 5 | 100/100 ditolak; *error* rata-rata pasca-*glitch* 0,294° (maks. 0,830°) |
| Homografi 3×3 | Grid perspektif 25 titik, bidang 200×120 mm, *noise* piksel σ = 0,35 px | RMS 0,1192 mm; rata-rata 0,1016 mm; maksimum 0,2310 mm |
| UART 18 *byte* CRC16-CCITT | 1.000 paket valid, *round-trip encode–decode* | 1.000/1.000 valid; *error* kuantisasi maks. 0,0499 mm dan 0,0500°; waktu *codec* rata-rata 11,3 µs |
| UART 18 *byte* CRC16-CCITT | Injeksi korupsi satu *byte* pada seluruh posisi 0 sampai 17 | 500/500 ditolak oleh verifikator CRC16 dan *framing* |

*Error* reproyeksi homografi 0,1192 mm (RMS) dan 0,2310 mm (maksimum) jauh lebih kecil daripada target *error* posisi ±0,2 mm pada tingkat RMS, tetapi *error* maksimum 0,2310 mm sedikit di atas ±0,2 mm. Selain itu, pengujian ini menggunakan grid 25 titik dengan *noise* yang disimulasikan (σ = 0,35 px), sehingga *error* kalibrasi pada kamera terpasang di atas konveyor sebenarnya harus diverifikasi ulang pada tahap integrasi (subbab 4.6). Catatan mutakhir: matriks kalibrasi homografi yang tersimpan saat ini masih berasal dari grid 200×140 mm (*error* RMS `0,1156` mm) dilengkapi metadata tepi sabuk (lebar nominal `190,0` mm, terukur `189,47` mm, rentang `2,4`–`191,9` mm), sedangkan hasil re-kalibrasi fisik menggunakan prosedur satu langkah grid 160×100 mm belum dilaksanakan (`[TBD]`). Pada pengujian kualifikasi 2026-12-19, *tracker* konveyor diuji dengan arah aliran kiri ke kanan (sedangkan arah aliran baku konfigurasi desain final saat ini adalah atas ke bawah), melewatkan kelas `Elco_Benar` tanpa diambil secara baku, dan menyimpan target pengambilan pada *queue* FIFO sisi PC (kapasitas maksimum 16 perintah).

![Gambar 4.9 Audit *tracker*, homografi, dan protokol UART 18 *byte*.](../../testing/records/vision_system_full_qualification_20261219/fig_v5_tracker_homography_uart_audit.png)

### 4.1.8 Evaluasi Offline Model dan Audit *Dataset*

Evaluasi *offline* model `yolo26n` hasil pelatihan 2026-12-15 pada set validasi (*val*, 165 objek *ground truth*) dan set uji (*test*, 163 objek *ground truth*) pada ambang `conf = 0,50` dan `IoU = 0,50` disajikan pada Tabel 4.10.

Tabel 4.10 Metrik evaluasi *offline* `yolo26n` pada set validasi (*val*) dan set uji (*test*) (`conf = 0,50`, `IoU = 0,50`).

| *Split* | Kelas | TP | FP | FN | Akurasi (%) | Presisi (%) | *Recall* (%) | `mAP@0.5` (%) | `mAP@0.5:0.95` (%) |
|:--|:--|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| *Val* | `Bukan_Kapasitor` | 39 | 0 | 0 | 100,00 | 100,00 | 99,97 | 99,50 | 92,71 |
| *Val* | `Kapasitor_Elco_Orientas_Benar` | 36 | 5 | 9 | 72,00 | 87,27 | 80,00 | 91,00 | 77,29 |
| *Val* | `Kapasitor_Orientasi_Salah` | 79 | 0 | 2 | 97,53 | 99,53 | 97,53 | 97,50 | 95,49 |
| *Val* | **Semua kelas** | **154** | **5** | **11** | **90,59** | **95,60** | **92,50** | **96,00** | **88,50** |
| *Test* | `Bukan_Kapasitor` | 45 | 0 | 6 | 88,24 | 100,00 | 88,71 | 96,50 | 87,08 |
| *Test* | `Kapasitor_Elco_Orientas_Benar` | 34 | 4 | 1 | 87,18 | 89,22 | 97,14 | 96,19 | 88,32 |
| *Test* | `Kapasitor_Orientasi_Salah` | 72 | 3 | 5 | 90,00 | 95,65 | 93,51 | 91,98 | 90,95 |
| *Test* | **Semua kelas** | **151** | **7** | **12** | **91,52** | **94,96** | **93,12** | **94,89** | **88,78** |

Pada set validasi, seluruh kesalahan berasal dari deteksi terhadap *background* (5 *false positive* pada `Kapasitor_Elco_Orientas_Benar` dan 11 *false negative* ke *background*) dengan nol pertukaran antar-kelas objek. Pada set uji, model mencapai `mAP@0.5` sebesar 94,89 % dan `mAP@0.5:0.95` sebesar 88,78 % (presisi 94,96 %, *recall* 93,12 %); *confusion matrix* menunjukkan empat objek `Bukan_Kapasitor` terprediksi sebagai `Kapasitor_Elco_Orientas_Benar`, satu `Kapasitor_Elco_Orientas_Benar` terprediksi sebagai `Kapasitor_Orientasi_Salah`, dua *false positive* *background*, dan tujuh *false negative* ke *background*.

Kualitas *dataset* direncanakan diaudit melalui tiga pemeriksaan ketertelusuran (`AQ-01` sampai `AQ-03`). Karena log akuisisi mentah dan metadata sesi tidak tersimpan dalam arsip pengujian saat ini, ketiganya dirangkum pada Tabel 4.11 dan tetap berstatus `[TBD]`.

Tabel 4.11 `[TBD]` Matriks status audit kualitas *dataset* (`AQ-01` sampai `AQ-03`).

| ID | Aspek Audit | Kriteria Verifikasi | Status |
|:--|:--|:--|:--:|
| `AQ-01` | Kualitas citra per sesi (`S01`–`S03`) | Rasio lulus/tolak ketajaman, paparan, dan resolusi per citra | `[TBD]` |
| `AQ-02` | Kelengkapan metadata | Kelengkapan delapan bidang wajib (nama *file*, ID objek, sudut, pencahayaan, sesi/*frame*, *split*, kelas, hasil QA) | `[TBD]` |
| `AQ-03` | Pembagian *split* & kebocoran sesi | Rasio *train/val/test* 80/10/10 dan nol tumpang tindih sesi antar-*split* | `[TBD]` |

Pengujian `AQ-03` bernilai khusus karena *dataset* kapasitor yang diambil per sesi rentan terhadap kebocoran: citra dari sesi yang sama dengan latar dan posisi hampir identik yang jatuh ke *train* dan *test* sekaligus akan menggelembungkan `mAP`. Hingga `AQ-03` dikerjakan, angka akurasi pada subbab 4.1.3 dan 4.1.4 hanya merupakan bukti kinerja pada pengambilan kamera langsung dan bukan pengganti `mAP` pada set uji yang telah divalidasi kebocorannya.

Sebagai catatan tambahan, orientasi polar merupakan kriteria penerimaan yang diakui pada perakitan elektronik [34], sehingga kesalahan klasifikasi `Elco_Benar` terhadap `Elco_Salah` lebih berat konsekuensinya dibandingkan kesalahan antar-kelas lain. Hasil pada Tabel 4.6 menunjukkan nol pertukaran kelas kritis tersebut, tetapi jumlah kejadian yang sangat kecil membuat batas kepercayaannya lebar.

## 4.2 Hasil Kalibrasi Encoder AS5600, LUT Flash, dan Konkurensi I²C (2026-12-08)

Dua encoder magnetik AS5600 (12-bit, 4096 hitungan per putaran, alamat `0x36`) dipasang pada sumbu X (`I2C1`, `PB8/PB9`, `J73`) dan sumbu Z (`I2C4`, `PB6/PB7`, `J43`). Resolusi satu LSB setara 360°/4096 = 0,0879°, yang setara 9,77 µm pada sumbu X (40 mm/putaran) dan 1,95 µm pada sumbu Z (8 mm/putaran). Karena pembangkitan gerak ketiga sumbu bersifat *open-loop* melalui STEP/DIR tanpa pengendali posisi kontinu (PID), encoder berfungsi sebagai umpan balik pengawasan (*monitored open-loop* / *follow-check*) yang menghentikan sumbu dan mengunci *fault* saat terjadi kehilangan langkah, sekaligus sebagai pemantau diagnostik; kategori perangkat umpan balik posisi seperti ini dibahas pada standar NEMA ICS 16 [33].

### 4.2.1 Studi *Air Gap* Tiga Tahap

Pada motor, magnet, dan sensor yang sama, sumbu X diuji pada tiga *air gap*. Hasilnya disajikan pada Tabel 4.12.

Tabel 4.12 Perbandingan tiga tahap *air gap* pada sumbu X dan acuan sumbu Z.

| Metrik (360°) | Tahap 1: terlalu jauh | Tahap 2: marginal | Tahap 3: *enclosure* cetak 3D | Acuan Z |
|:--|:--:|:--:|:--:|:--:|
| `STATUS` | `0x33` (`ML=1`, gagal) | `0x27` (`ML=0`) | `0x67` (`ML=0`) | `0x67` (`ML=0`) |
| `AGC` (rentang 0–128) | 128 (margin 0) | 121–123 (margin 5–7) | 36–38 (margin 90–92) | 73 (margin 55) |
| Rata-rata `MAGNITUDE` | 1667,5 | 2115,2 | 2109,5 | 2121,7 |
| INL 360° (puncak ke puncak) | 0,580° | 0,580° | 1,807° | 1,006° |
| Ekuivalen linear | ±0,032 mm | ±0,032 mm | ±0,100 mm | ±0,011 mm |
| Harmonik `H1` / `H2` / `H4` | 0,144° / 0,174° / 0,068° | 0,089° / 0,149° / 0,097° | 0,288° / 0,414° / 0,396° | 0,347° / 0,178° / 0,030° |
| *Error* kembali ke nol (17 siklus) | 0,000° | 0,000° | 0,000° | 0,176° |
| *Qualification gate* `enc_noise` | Gagal (`ML=1`) | 4/4 lulus | 4/4 lulus | 4/4 lulus |

Tahap 1 (`AGC` = 128) menunjukkan medan magnet jauh yang halus dengan distorsi harmonik rendah, tetapi AGC jenuh pada batas keras, magnitudo 21,5 % lebih rendah, dan firmware menolak kualifikasi (`bad_magnet_status`, `status=51`). Tahap 3 menghapus kondisi `ML=1` dan memberikan margin AGC 90 sampai 92 hitungan terhadap pelemahan fluks magnet NdFeB akibat kenaikan suhu motor (sekitar −0,12 %/°C), tetapi gradien fluks medan dekat yang lebih curam memperbesar distorsi eksentrisitas (`H1`), kemiringan (`H2`), dan susunan sensor Hall (`H4`), sehingga INL naik dari 0,58° menjadi 1,81° (±0,100 mm pada sumbu X). Dengan demikian, pertukaran antara margin AGC dan linearitas medan dekat terbukti nyata. Titik optimal berada pada `AGC` sekitar 60 sampai 75 (seperti sumbu Z pada `AGC` = 73), yang dapat dicapai pada sumbu X dengan *shim* sekitar 0,5 sampai 0,8 mm; solusi ini tidak diterapkan karena LUT Flash pada subbab 4.2.2 sudah menekan *error* linear ke tingkat yang memadai (Gambar 4.10).

![Gambar 4.10 *Trade-off* tiga tahap *air gap* AS5600 antara margin termal AGC dan INL 360° puncak-ke-puncak serta perbaikan setelah LUT Flash (Tabel 4.12–4.13).](figures/g4_airgap_tradeoff.png){width=13cm}

### 4.2.2 LUT Flash 256-Bin pada MCU

Tabel linearisasi 256-bin dengan pemulusan Fourier (`H = 6`) dibangkitkan langsung pada target (`cal_lut x 6` dan `cal_lut z 6`) dan disimpan pada Sektor 3 `CAL_FLASH` (`0x08060000`, 128 KB, 120 slot 1 KB), mengikuti pendekatan kompensasi harmonik dan LUT langsung pada mikrokontroler [51], [52]. Isi LUT bertahan melewati reset keras (`AIRCR.SYSRESETREQ`) maupun pergantian profil firmware (`stallguard_cli` dan `motion_diagnostics`), dengan CRC `0x52123795` (X) dan `0x9ED869BB` (Z) pada sesi pengujian ini. Faktor reduksi INL didefinisikan

$$R_{\mathrm{INL}} = \frac{\mathrm{INL}_{\mathrm{pra\text{-}LUT}}}{\mathrm{INL}_{\mathrm{pasca\text{-}LUT}}} \qquad (4.3)$$

dengan $\mathrm{INL}_{\mathrm{pra\text{-}LUT}}$ dan $\mathrm{INL}_{\mathrm{pasca\text{-}LUT}}$ berturut-turut *error* linearitas integral puncak ke puncak sebelum dan sesudah LUT (derajat).

Tabel 4.13 Perbandingan INL sebelum dan sesudah LUT Flash langsung pada MCU.

| Metrik | Sumbu X (`I2C1`, 40 mm/putaran) | Sumbu Z (`I2C4`, 8 mm/putaran) |
|:--|:--:|:--:|
| INL pra-LUT tahap 3 (P2P / RMS) | 1,8070° / 0,4601° (±0,1004 mm) | 1,0055° / 0,2773° (±0,0112 mm) |
| Prediksi simulasi LUT *offline* (P2P) | 0,2039° (±0,0113 mm) | 0,2074° (±0,0023 mm) |
| **INL pasca-LUT langsung (P2P / RMS)** | **0,2109° (2,40 cnt) / 0,0398°** | **0,1723° (1,96 cnt) / 0,0388°** |
| **Ekuivalen linear pasca-LUT** | **±0,0117 mm** (0,0234 mm P2P) | **±0,0019 mm** (0,0038 mm P2P) |
| **Faktor reduksi $R_{\mathrm{INL}}$ (P2P / RMS)** | **8,57× / 11,56×** | **5,84× / 7,15×** |
| Harmonik `H1` / `H2` / `H4` (pra → pasca) | 0,288° / 0,414° / 0,396° → 0,0161° / 0,0163° / 0,0090° | 0,347° / 0,178° / 0,030° → 0,0141° / 0,0028° / 0,0170° |
| Lantai histeresis CW/CCW (RMS / maks.) | 0,1470° / 0,1758° (2,0 cnt) | 0,0841° / 0,1758° (2,0 cnt) |
| *Error* `i2c_errors_max` | 0 | 0 |

Seluruh harmonik `H1` sampai `H8` turun di bawah 0,02° (Gambar 4.11), dan *error* residual berada pada lantai kuantisasi 12-bit dan detent *stepper* sekitar 2 hitungan (0,17° sampai 0,21°). *Error* linear sumbu X turun dari ±0,100 mm menjadi ±0,0117 mm, hampir sepuluh kali lebih kecil, dengan margin AGC 90 sampai 92 hitungan tetap terjaga. *Error* sumbu Z turun dari ±0,011 mm menjadi ±0,0019 mm, bahkan lebih baik daripada prediksi simulasi *offline* (0,207°), sebagaimana diperlihatkan pada profil INL 360° Gambar 4.12.

![Gambar 4.11 Spektrum amplitudo harmonik `H1`, `H2`, dan `H4` (skala logaritmik) sebelum dan sesudah kalibrasi LUT Flash 256-bin pada sumbu X dan Z (Tabel 4.12–4.13).](figures/g4_harmonic_spectrum.png){width=13cm}

![Gambar 4.12 Perbandingan INL 360° sumbu X dan Z sebelum dan sesudah LUT Flash.](../../testing/records/as5600_post_lut_verified_20261208/fig_before_vs_after_lut_xz.png)

Repeatabilitas multi-kecepatan diuji pada 17 siklus dua arah (lambat 0,25 putaran/detik 5 siklus, menengah 1,0 putaran/detik 5 siklus, cepat 2,5 putaran/detik 5 siklus, dan jauh ±5 putaran pada 1,5 putaran/detik 2 siklus). *Error* kembali ke nol identik 0,0000° (0 hitungan) pada seluruh 16 dari 16 siklus berenergi di kedua sumbu, dengan nol *error* I²C. Dua *error* non-nol (X −1 hitungan, Z −5 hitungan) hanya muncul pada siklus pertama profil lambat, yang mencerminkan tarikan awal rotor dari kondisi tidak teraliri arus. Pada keadaan diam, *noise* encoder pada PWM penahan 24 V justru lebih rendah daripada saat driver mati pada sumbu X (0,2898 hitungan RMS dibanding 0,4839 hitungan RMS) dan nol pada sumbu Z, dengan tingkat `ML=1` 0,0 %.

Kekurangan yang perlu dicatat: LUT bersifat spesifik terhadap posisi magnet dan PCB. Pemasangan ulang header I²C sumbu X mengubah `AGC` dari 38 menjadi 40 dan memunculkan komponen 1×/putaran (*error* dinamis bahu-terhadap-*stepgen* 0,333° std), sehingga LUT perlu dibangkitkan ulang setelah encoder terpasang permanen pada rangka. Hal ini terbukti pada rakitan: LUT Z hasil pengukuran meja uji (`0x9ED869BB`) berubah fase setelah perakitan mekanik dan menimbulkan `STEP_LOSS` palsu (dibahas pada subbab 4.3.2 dan 4.6.3).

### 4.2.3 Konkurensi I²C Ganda

Latensi pembacaan dua sumbu pada `I2C1` dan `I2C4` (100 kHz, `Timing = 0x10C0ECFF`, 100 pembacaan ganda per mode) diukur dengan penghitung siklus DWT `CYCCNT` pada 400 MHz. Hasilnya disajikan pada Tabel 4.14.

Tabel 4.14 Latensi pembacaan encoder dua sumbu menurut mode akses I²C.

| Mode pembacaan | Latensi rata-rata | Rentang | Percepatan terhadap mode A | Reduksi |
|:--|--:|--:|:--:|--:|
| A: `Mem_Read(0x0C)` blocking berurutan | 1006 µs | 1005–1007 µs | 1,00× | dasar |
| B: `Master_Receive` blocking dengan *cache* | 604 µs | 603–604 µs | 1,67× | −40,0 % |
| C: `Mem_Read_IT(0x0C)` konkuren, tidak dipersenjatai | 507 µs | 507–508 µs | 1,98× | −49,6 % |
| **D: `Master_Receive_IT` konkuren, dipersenjatai** | **304 µs** | **304–305 µs** | **3,31×** | **−69,8 %** |

Mode D memangkas latensi dari 1006 µs menjadi 304 µs (percepatan 3,31 kali) karena kedua transaksi I²C berjalan bersamaan melalui interupsi dan tidak saling menunggu. Pengurangan ini relevan bagi *superloop* tanpa sistem operasi karena waktu tunggu pembacaan encoder dua sumbu berkurang dari sekitar 1 ms menjadi sekitar 0,3 ms per siklus pembacaan (Gambar 4.13).

![Gambar 4.13 Waktu baca I²C dua sumbu (`I2C1` + `I2C4`, 100 kHz, DWT `CYCCNT` 400 MHz) dan porsinya terhadap periode *superloop* 2 ms pada empat mode akses (Tabel 4.14).](figures/g4_i2c_latency.png){width=13.5cm}

### 4.2.4 Observer Kecepatan PLL 20 Hz

Kecepatan sudut diestimasi oleh observer PLL orde dua teredam kritis dengan frekuensi 20 Hz untuk meredam amplifikasi *noise* diferensiasi diskrit pada sudut encoder terkuantisasi [54]. Pada keadaan diam, turunan selisih satu sampel mentah memiliki *noise* 35,64°/detik RMS (sumbu X) dan 3,42°/detik RMS (sumbu Z), sedangkan keluaran PLL hanya 0,617°/detik RMS dan 0,053°/detik RMS, yaitu penekanan 57,8 kali (X) dan 64,1 kali (Z). *Error* rata-rata pelacakan kecepatan pada sembilan titik setel dari −900 sampai +900°/detik (±2,5 putaran/detik) berada pada kisaran sempit berikut.

Tabel 4.15 Akurasi pelacakan kecepatan observer PLL 20 Hz.

| Jalur telemetri | Sumbu | *Error* rata-rata maksimum | Akurasi rentang penuh | Standar deviasi |
|:--|:--:|--:|--:|--:|
| UART, polling sekitar 20 Hz (180 sampel) | X | 0,66°/detik | ≤ 0,18 % | 1,40–2,88°/detik |
| UART, polling sekitar 20 Hz (180 sampel) | Z | 1,28°/detik | ≤ 0,37 % | 1,29–2,36°/detik |
| RTT kanal 1, 500 Hz (11.286 *frame*) | X | 0,328°/detik | ≤ 0,181 % | — |
| RTT kanal 1, 500 Hz (11.286 *frame*) | Z | 0,133°/detik | ≤ 0,074 % | — |

Pengambilan ulang *sweep* yang sama melalui SEGGER RTT kanal 1 (*buffer* 16 KB, mode `NO_BLOCK_SKIP`) memberikan 11.286 dari 11.286 *frame* terkirim tanpa *drop* firmware selama 22,858 detik (493,7 Hz efektif, median `dt` 2,000 ms), yaitu 25 kali lebih cepat daripada polling UART sekitar 20 Hz. Pada 900°/detik, laju ini memberikan 200 sampel per putaran (1,80° per sampel) tanpa celah rotasi.

![Gambar 4.14 *Sweep* kecepatan dinamis 500 Hz melalui SEGGER RTT kanal 1.](../../testing/records/as5600_post_lut_verified_20261208/fig6_rtt_500hz_dynamic_sweep.png)

## 4.3 Hasil Diagnostik Gerak dan Termal Berbasis SEGGER RTT (2026-12-08 dan 2026-12-10)

Tiga sesi pengujian diagnostik dijalankan melalui SEGGER RTT kanal 1 (mode `NO_BLOCK_SKIP`, 32 KB, telemetri 500 Hz sampai 992 Hz) [40] sehingga telemetri tidak lagi dibatasi polling UART sekitar 20 Hz. Kampanye 2026-12-08 dilaksanakan pada motor tanpa beban di meja uji, sedangkan sesi pengujian 2026-12-10 dilaksanakan pada *gantry* terpasang penuh (konfigurasi sebelum redesain CAD 2026-12-21). Ketiganya menghasilkan total 442.900 sampel dengan nol *drop* firmware (Tabel 4.16).

Tabel 4.16 Audit transport telemetri RTT pada tiga sesi pengujian.

| Kampanye | Fase | Sampel | *Drop* firmware | Laju efektif | Durasi |
|:--|:--:|--:|:--:|--:|--:|
| 2026-12-08, diagnostik mesin penuh | 5 | 75.477 | 0 | 500–992 Hz | 129,64 detik |
| 2026-12-08, bangku uji diperluas (tanpa beban) | 5 | 149.416 | 0 | 499,98 Hz | 298,82 detik |
| 2026-12-10, rakitan penuh | 6 | 218.007 | 0 | 499,78 Hz | 436,20 detik |
| **Total** | | **442.900** | **0** | | **864,66 detik** |

Kampanye rakitan 2026-12-10 menghasilkan 5.232.168 nilai skalar telemetri. Persistensi LUT terbukti pada dua reset dingin berurutan melalui J-Link: Sektor 3 tetap `VALID` (`slot=2/120`, CRC X `0x6EBE8142`, CRC Z `0x9ED869BB`), waktu menuju siap 1,83 sampai 1,84 detik, dan tidak ada loncatan langkah saat *boot* (selisih mentah X dan Z +0 hitungan).

### 4.3.1 *Homing* *Sensorless* dan Repeatabilitas Rentang Mekanik

Tiga siklus *homing* dua ujung dengan StallGuard4 dijalankan pada rakitan (Z: maksimum ke minimum pada 12 mm/detik dan 600 mA; X: minimum ke maksimum pada 60 mm/detik dan 500 mA). Hasilnya disajikan pada Tabel 4.17.

Tabel 4.17 Repeatabilitas rentang mekanik hasil tiga siklus *homing* dua ujung.

| Sumbu | Rentang siklus 1 / 2 / 3 (encoder) | Rata-rata | Repeatabilitas 1σ (rentang) | *Soft limit* | `enc_ratio` terkalibrasi (nominal 1,2800) |
|:--|:--:|--:|--:|:--:|--:|
| Z (T8×8) | 93,64 / 93,64 / 93,67 mm | 93,65 mm | **14,1 µm** (30,0 µm) | 5,00–88,67 mm | 1,2795 (99,96 %) |
| X (GT2) | 223,76 / 224,29 / 223,99 mm | 224,01 mm | **217,0 µm** (530,0 µm) | 10,00–213,99 mm | 1,2789 (99,91 %) |

Penurunan StallGuard4 pada seluruh ujung berada pada margin deteksi yang jelas: Z naik 328 → 147–162 (−51 % sampai −55 %) dan Z turun 342 → 210–223 (−35 % sampai −38 %), X minimum 341–347 → 98–159 (−54 % sampai −71 %), dan X maksimum 350–355 → 160–248 (−29 % sampai −55 %).

**Pembahasan jujur.** Sumbu Z menunjukkan konsistensi sangat baik (1σ 14,1 µm, rentang 30 µm), jauh di bawah kriteria konsistensi *homing* 0,1 mm pada perencanaan pengujian. Sumbu X **tidak memenuhi** kriteria tersebut: standar deviasi 0,217 mm dan rentang 0,530 mm melampaui 0,1 mm, dan rentang 0,530 mm bahkan melampaui target *error* posisi ±0,2 mm pada Tabel 1.1. Hasil ini tidak boleh disamarkan dengan repeatabilitas satu arah pada titik tengah (0,0 µm pada tiga dari tiga kunjungan, subbab 4.3.2), karena ukuran tersebut dijalankan dalam satu sesi setelah *homing* sehingga tidak mengandung variasi titik acuan *homing* antar-sesi.

Konsekuensinya bersifat praktis. *Soft limit* dan koordinat mutlak sumbu X ditetapkan dari hasil *homing*; apabila *homing* diulang, posisi mutlak sumbu X dapat bergeser hingga sekitar 0,5 mm terhadap sesi sebelumnya. Pergeseran ini jauh lebih besar daripada *error* homografi (RMS 0,1192 mm) dan akan langsung menurunkan akurasi penempatan jika koordinat konveyor dipetakan ke koordinat meja tanpa kompensasi. Penyebab dugaan (belum diverifikasi, tanpa pengukuran pembanding): titik pemicu StallGuard4 bergantung pada ambang `SG4_THRS` dan kelenturan non-linear sabuk GT2 [59] yang mengubah titik deteksi benturan; sumbu Z memakai *leadscrew* kaku sehingga tidak mengalami variasi ini. Tindak lanjut yang diajukan adalah pengetatan `SG4_THRS` dan kecepatan pendekatan sumbu X, penambahan sensor batas atau *home offset* berbasis encoder, serta pengulangan pengukuran pada rakitan redesain dengan lebih dari tiga siklus (subbab 4.6.1).

![Gambar 4.15 Repeatabilitas *homing* dua ujung StallGuard4 dan rentang mekanik pada rakitan.](../../testing/records/rtt_assembled_full_diagnostics_20261210/fig_a1_homing_repeatability.png)

### 4.3.2 Pelacakan, Gravitasi, dan *Backlash*

Pada gerakan rentang penuh (Z 10↔80 mm pada 20 mm/detik; X 30↔194 mm pada 150 mm/detik) dan tiga pendekatan dua arah ke titik tengah (Z = 46,87 mm; X = 111,86 mm), diperoleh hasil pada Tabel 4.18. "*Tracking error*" di sini adalah selisih antara posisi encoder dan posisi yang diperintahkan generator langkah pada gerak *open-loop* (yang diawasi *follow-check* untuk deteksi *step loss*, bukan dikoreksi secara kontinu oleh pengendali posisi *closed-loop*).

Tabel 4.18 *Tracking error*, histeresis, dan repeatabilitas satu arah pada rakitan.

| Sumbu dan arah | `SG4` (rata-rata ± 1σ) | *Tracking error* mantap 1σ | *Tracking error* P2P | *Lag* transien puncak | Repeatabilitas satu arah di titik tengah | Histeresis dua arah |
|:--|:--:|--:|--:|--:|:--:|--:|
| Z NAIK (melawan gravitasi) | 374,68 ± 2,49 | 1,86 µm (0,0837°) | 10,78 µm | 1,666° (0,037 mm) | 0,0 µm (3/3 pada 46,87) | **1,95 µm** (1 LSB) |
| Z TURUN (searah gravitasi) | 383,95 ± 2,47 | 1,37 µm (0,0617°) | 8,75 µm | 1,773° (0,039 mm) | 0,0 µm (3/3) | |
| X +POS (menjauhi tiang) | 404,80 ± 4,07 | 10,56 µm (0,0950°) | 58,98 µm | 1,857° (0,206 mm) | 0,0 µm (3/3 pada 111,86) | **9,77 µm** (1 LSB) |
| X −NEG (menuju tiang) | 404,04 ± 3,74 | 9,95 µm (0,0895°) | 57,81 µm | 1,633° (0,181 mm) | 0,0 µm (3/3) | |

Kedua sumbu memperoleh repeatabilitas satu arah 0,0 µm dan histeresis dua arah tepat sebesar satu LSB encoder (1,95 µm pada Z dan 9,77 µm pada X, sama dengan resolusi pada subbab 4.2). Artinya, *backlash* yang tampak pada pengukuran dibatasi oleh resolusi kuantisasi encoder dan belum dapat diuraikan lebih halus oleh instrumen ini. Selisih `SG4` Z antara arah turun dan naik (+9,27) merupakan tanda tangan gravitasi yang stabil, konsisten pada +8,6 sampai +9,0 untuk 12 sampai 30 mm/detik. Karena seluruh pengukuran dilakukan melalui encoder internal AS5600 dan bukan metrologi eksternal, hasil ini belum merupakan uji repeatabilitas dan akurasi menurut ISO 9283 [31], yang prosedurnya memuat 30 pengulangan pengukuran dengan alat ukur pembanding. Pada rakitan ini hanya tiga pengulangan yang tersedia, dan alat ukur eksternal (*dial indicator* atau sensor perpindahan laser) belum digunakan.

![Gambar 4.16 Pelacakan rentang penuh, asimetri gravitasi, dan *backlash* pada rakitan.](../../testing/records/rtt_assembled_full_diagnostics_20261210/fig_a2_closed_loop_tracking.png)

Pada pengujian awal rakitan, sumbu Z sempat memicu `STEP_LOSS` (32 µstep = 0,080 mm) berulang kali pada sekitar 73,15 sampai 73,19 mm saat bergerak turun, padahal tidak ada kehilangan langkah aktual (`SG4` tetap datar pada 375,5 naik dan 384,4 turun). Telemetri 500 Hz (`z_raw` terhadap `z_uncal`) menunjukkan LUT Z dari meja uji bergeser fase setelah perakitan, menguatkan harmonik kedua (0,423° menjadi 0,582°) dan menghasilkan INL 0,505° RMS (2,000° P2P). Kalibrasi ulang dalam rakitan (`cal_lut z 8`, `slot=3/120`, CRC `0x42CEDC00`) mengatasinya secara permanen, seperti ditunjukkan pada Tabel 4.19.

Tabel 4.19 Metrik AS5600 sumbu Z sebelum dan sesudah kalibrasi LUT ulang pada rakitan.

| Metrik | LUT lama (`0x9ED869BB`) | Tanpa kalibrasi (rakitan) | Setelah `cal_lut z 8` (`0x42CEDC00`) | Perbaikan |
|:--|--:|--:|--:|--:|
| INL 360° P2P | 2,000° (44,4 µm) | 1,526° (33,9 µm) | **0,106° (2,35 µm)** | 14,4× (vs. tanpa kalibrasi) / 18,9× (vs. LUT lama) |
| INL 360° RMS | 0,505° (11,2 µm) | 0,422° (9,4 µm) | **0,044° (0,98 µm)** | 9,6× / 11,5× |
| Histeresis CW/CCW | — | — | 0,104° (2,3 µm) | — |
| Kesalahan pada seluruh enam fase | `STEP_LOSS` palsu pada 73,2 mm | — | **0 kesalahan** | terselesaikan |

![Gambar 4.17 Penurunan INL 360° sumbu Z (skala logaritmik) setelah kalibrasi ulang `cal_lut z 8` dalam rakitan untuk mengatasi `STEP_LOSS` palsu (Tabel 4.19).](figures/g4_zlut_reassembly.png){width=11.5cm}

### 4.3.3 *Speed-Acceleration Envelope*

*Speed-acceleration envelope* diuji pada *soft limit* terkalibrasi, yaitu enam kondisi sumbu X (30 sampai 250 mm/detik, 45 sampai 375 RPM, 400 sampai 3.000 mm/detik²) dan lima kondisi sumbu Z (6 sampai 30 mm/detik, 45 sampai 225 RPM, 100 sampai 450 mm/detik²), masing-masing pada dua arah sehingga total 22 *leg*. Seluruh 22 dari 22 *leg* lulus tanpa `STEP_LOSS` (Tabel 4.20).

Tabel 4.20 *Speed-acceleration envelope* pada rakitan (*tracking error* 1σ dan *lag* puncak).

| Sumbu | Kecepatan | RPM motor | Akselerasi | Arah 1: *error* 1σ / *lag* puncak | Arah 2: *error* 1σ / *lag* puncak | *Error* kecepatan |
|:--|--:|--:|--:|:--:|:--:|--:|
| X | 30 mm/detik | 45 | 400 mm/detik² | 9,43 µm / 1,36° | 9,30 µm / 1,28° | −0,009 % |
| X | 60 mm/detik | 90 | 800 mm/detik² | 9,91 µm / 1,77° | 11,82 µm / 1,81° | −0,009 % |
| X | 100 mm/detik | 150 | 1.200 mm/detik² | 8,32 µm / 1,90° | 8,54 µm / 1,87° | −0,015 % |
| X | 150 mm/detik | 225 | 1.500 mm/detik² | 10,85 µm / 1,90° | 10,26 µm / 2,05° | −0,032 % |
| X | 200 mm/detik | 300 | 2.200 mm/detik² | 14,59 µm / 1,92° | 17,68 µm / 1,92° | −0,047 % |
| **X** | **250 mm/detik** | **375** | **3.000 mm/detik²** | **15,75 µm / 2,05°** | **13,94 µm / 1,80°** | −0,055 % |
| Z | 6 mm/detik | 45 | 100 mm/detik² | 1,73 µm / 1,17° | 1,64 µm / 1,23° | +0,001 % |
| Z | 12 mm/detik | 90 | 160 mm/detik² | 1,77 µm / 1,58° | 1,47 µm / 1,60° | −0,004 % |
| Z | 18 mm/detik | 135 | 240 mm/detik² | 2,09 µm / 1,87° | 1,83 µm / 1,98° | +0,000 % |
| Z | 24 mm/detik | 180 | 320 mm/detik² | 1,96 µm / 1,88° | 1,79 µm / 1,87° | −0,009 % |
| **Z** | **30 mm/detik** | **225** | **450 mm/detik²** | **2,13 µm / 1,94°** | **1,87 µm / 1,84°** | −0,010 % |

*Lag* transien puncak pada seluruh 22 gerakan adalah 2,05° (X pada 250 mm/detik dan 3.000 mm/detik²) dan 1,98° (Z pada 18 mm/detik), sehingga tersisa margin sekitar 43 % (1,55°) di bawah ambang `STEP_LOSS` firmware 3,6° (dua *fullstep*). Akselerasi sumbu X yang teruji (3.000 mm/detik²) enam kali lipat target perancangan 500 mm/detik² (dengan margin 20 %). Pada uji bangku tanpa beban, dilaporkan pula kecepatan hingga 1.800°/detik dan reversal hingga 21.600°/detik² tanpa kehilangan langkah, serta kantong resonansi tengah-pita di sekitar 540°/detik (90 RPM) yang pada sumbu Z menaikkan *error* dinamis hingga 0,199° std. Pada rakitan, kantong ini teredam: *error* dinamis Z pada 90 RPM turun menjadi 0,080° (naik) dan 0,066° (turun), karena beban mur *leadscrew* dan kereta menambah redaman. Resonansi pada 90 RPM masih layak dihindari dalam profil gerak, tetapi bukan penghambat pada selubung teruji.

Batasan yang perlu ditulis eksplisit: kecepatan tertinggi Z teruji hanya 30 mm/detik. Selubung yang lebih tinggi belum diuji, padahal Z memiliki langkah 93,6 mm dan berpengaruh langsung terhadap waktu siklus (subbab 4.3.6).

![Gambar 4.18 *Speed-acceleration envelope* pada rakitan.](../../testing/records/rtt_assembled_full_diagnostics_20261210/fig_a3_loaded_speed_envelope.png)

### 4.3.4 Perilaku saat Daya Hilang

Pengujian daya hilang pada rakitan dilakukan pada pertengahan langkah: arus tahan (`CS_ACTUAL` = 15) selama 5 detik, kemudian seluruh koil dimatikan serentak (`CS_ACTUAL` = 0) selama 5 detik. Beban yang diuji adalah bobot bawaan rakitan (kereta sumbu X dan kepala dalam posisi menjulur), bukan beban uji 2 kg sebagaimana rancangan pengujian (Tabel 4.21).

Tabel 4.21 Hasil uji perilaku saat daya hilang (`HOLD` ke `OFF`) pada rakitan sebelum redesain.

| Kondisi | *Jitter* X 1σ | *Jitter* Z 1σ | Pergeseran linear `HOLD` → `OFF` | Kriteria *self-locking* (< 250 µm) |
|:--|--:|--:|--:|:--:|
| `HOLD` (`CS` = 15) | 0,0043° (0,48 µm) | 0,0439° (0,98 µm) | — | — |
| `OFF` (`CS` = 0) | 0,0077° (0,85 µm) | 0,0000° (0,00 µm) | Z: −11,72 µm (−0,527°, −6 cnt); X: −29,30 µm (−0,264°, −3 cnt) | Lulus (−11,7 µm ≪ 250 µm) |

Pemadaman seluruh koil pada pertengahan langkah hanya menghasilkan pergeseran penyesuaian elastis −11,72 µm pada Z (tanpa *creep* lanjutan selama jendela `OFF` 5 detik; *jitter* 0,00 µm setelah mantap). Pada bobot bawaan tanpa beban uji tambahan ini, sumbu Z bertahan diam berkat kombinasi gesekan mur kuningan, tahanan rel linear, dan torsi *detent* motor—bukan jaminan penguncian diri geometris murni, sebab ulir trapesium T8×8 empat-*start* (ISO 2901–2904 / DIN 103 [25]–[29]) memiliki sudut *lead* besar ($\lambda \approx 20{,}0^\circ$) sehingga secara teoritis dapat mengalami *back-driving* di bawah beban aksial besar (Subbab 2.13 [58]). Arus penahan PWM *StealthChop2* hanya menambah *noise* di bawah 1,0 µm (0,044°) pada Z dan di bawah 0,5 µm (0,004°) pada X tanpa lonjakan nada sempit pada PSD Welch 0 sampai 250 Hz.

Hasil ini perlu dibaca dengan batasan yang sama jujurnya dengan hasilnya: pengamatan hanya 5 detik, tanpa beban uji 2 kg, dan pada rakitan sebelum redesain. Rencana pengujian pada Bab III, yang mengacu pada ISO 10218-1 [32], menetapkan uji daya hilang dengan beban 2 kg selama 30 detik (batas pergeseran Z ≤ 0,5 mm); pengujian tersebut belum dilakukan dan dirangkum pada Subbab 4.6 (Tabel 4.28). Pergeseran X sebesar −29,30 µm pada pemadaman juga perlu dicatat: sumbu X digerakkan sabuk GT2 tanpa mekanisme penguncian diri, sehingga pada rakitan redesain dengan massa kepala berbeda perilaku ini harus diukur ulang. Rekaman RTT 500 Hz pada transisi pemadaman daya `HOLD → OFF` disajikan pada Gambar 4.19.

![Gambar 4.19 Rekaman RTT 500 Hz (`n = 5.091` sampel) pergeseran linear sumbu Z dan X pada transisi pemutusan arus koil `HOLD (CS = 15)` menuju `OFF (CS = 0)` (Tabel 4.21).](figures/g4_powerloss_hold.png){width=13.5cm}

### 4.3.5 *Thermal Soak*

Dua uji *thermal soak* dijalankan: tiga menit tanpa beban di meja uji (208 putaran per sumbu) dan dua menit berbeban pada rakitan (124,6 detik, 19 siklus tiga sumbu penuh, total perjalanan berbeban X = 5,42 m dan Z = 2,23 m). Seluruh telemetri tanpa *drop*. Hasilnya disajikan pada Tabel 4.22.

Tabel 4.22 Hasil *soak* termal driver TMC2240.

| Metrik | X tanpa beban (800 mA) | X berbeban (150 mm/detik) | Z tanpa beban (1000 mA) | Z berbeban (20 mm/detik) |
|:--|--:|--:|--:|--:|
| Suhu die awal → akhir | 41,1 → 61,8 °C | 55,3 → 56,8 °C | 42,9 → 72,9 °C | 59,7 → 72,9 °C |
| *Plateau* proyeksi $T_{\infty}$ | 67,2 °C (τ = 210 detik) | **60,1 °C** (τ = 120 detik) | 80,1 °C (τ = 190 detik) | **78,2 °C** (τ = 175 detik, RMSE 0,19 °C) |
| Margin terhadap OTPW 120 °C | 52,8 °C | 59,9 °C | 39,9 °C | **41,8 °C** |
| Drift `SG4` per siklus | −2,1 (−0,6 %) | −0,9 (−0,22 %) | −3,3 (−0,9 %) | −2,3 (naik) / −2,1 (turun) |
| *Error* kembali bersih | −1 cnt (−0,088°) | 0 cnt (0,0 µm) | 0 cnt | +3 cnt (+5,86 µm) |

Sumbu Z merupakan yang terpanas: *plateau* 78,2 °C pada kondisi berbeban dengan margin 41,8 °C terhadap peringatan suhu berlebih (OTPW) 120 °C. Pada rentang kenaikan suhu die hingga 30 °C, drift `SG4` tetap di bawah 1 % dan `AGC` terkunci pada satu kode (41 pada X, 68 pada Z) sehingga *homing* berbasis StallGuard tidak terancam oleh drift termal. Margin ini diperoleh pada rakitan tanpa pendingin tambahan terukur; perubahan arus atau siklus kerja pada rakitan redesain memerlukan pengukuran ulang. Sumbu R (`MOTOR2_1`, `TIM23`) mencapai 53,3 → 60,3 °C (puncak) pada soak berbeban dengan proyeksi *plateau* sekitar 65 °C dan margin sekitar 55 °C. Rel 24 V tetap stabil pada 23,765 sampai 23,862 V (rata-rata 23,821 V, selisih puncak-ke-puncak 97 mV).

![Gambar 4.20 Soak termal berbeban dua menit pada tiga sumbu.](../../testing/records/rtt_assembled_full_diagnostics_20261210/fig_a5_loaded_thermal_soak.png)

### 4.3.6 Siklus *Pick-and-Place* Tiga Sumbu Tersimulasi

Enam siklus *pick-and-place* tersimulasi melibatkan gerak terkoordinasi X, Z, dan orientasi kontinu R (45,0° → 135,0° → 213,3° → 317,5° → 180,0° → 0,0°). Waktu siklus terukur 14,91; 14,94; 15,01; 15,01; 15,00; dan 15,02 detik, dengan rata-rata **14,98 detik** (4,0 pengambilan per menit; jitter siklus < 0,11 detik). Seluruh enam gerak sumbu R berakhir dengan *error* `MSCNT` +0 (0,0000°) sehingga tidak ada langkah hilang pada generator `TIM23`; suhu die R naik dari 37,4 menjadi 48,5 °C. *Stationary encoder RMS* pada Z saat X bergerak hanya 0,0352° (0,78 µm) dan pada X saat Z bergerak hanya 0,0020° (0,22 µm), yang menunjukkan kopling silang antarsumbu sangat rendah.

Tabel 4.23 Waktu siklus tiga sumbu tersimulasi dibandingkan target perancangan.

| Siklus | Waktu (detik) |
|:--:|--:|
| 1 | 14,91 |
| 2 | 14,94 |
| 3 | 15,01 |
| 4 | 15,01 |
| 5 | 15,00 |
| 6 | 15,02 |
| **Rata-rata** | **14,98** |
| **Target perancangan** | **≤ 2,5** |

**Target waktu siklus tidak tercapai.** Waktu siklus terukur sekitar 6 kali target 2,5 detik pada Tabel 1.1. Perlu ditegaskan bahwa angka ini adalah waktu gerak murni suatu siklus tersimulasi yang dijalankan dalam rangkaian karakterisasi (profil gerak dan jarak tempuh dipilih untuk pengukuran, bukan untuk optimasi waktu), tanpa konveyor, penglihatan, maupun vakum. Dengan demikian, waktu siklus terintegrasi akan lebih lama, bukan lebih singkat, dari angka ini kecuali profil gerak dioptimalkan. Perhitungan sederhana menunjukkan target 2,5 detik tidak dapat dicapai hanya dengan memperbaiki profil gerak pada kecepatan Z yang diuji: pada Z = 30 mm/detik (kecepatan tertinggi teruji), seluruh langkah 93,6 mm memerlukan sekitar 3,1 detik (93,6 / 30), sehingga target hanya realistis bila langkah Z efektif per siklus jauh lebih pendek daripada langkah penuh dan/atau kecepatan Z dinaikkan melampaui selubung teruji. Opsi lain adalah meninjau ulang target 2,5 detik terhadap langkah *pick-and-place* sebenarnya. Hal ini menjadi agenda optimasi pada Bab V.

![Gambar 4.21 Siklus *pick-and-place* tiga sumbu tersimulasi pada rakitan.](../../testing/records/rtt_assembled_full_diagnostics_20261210/fig_a4_3axis_pick_place.png)

## 4.4 Hasil Redesain CAD dan Studi Performa *Prior* vs. *After* (2026-12-21)

Redesain mekanik dievaluasi melalui perbandingan berpasangan antara konfigurasi *prior* (sembilan kemunculan komponen cetak pada rakitan arsip) dan *after* (16 komponen desain final: sembilan komponen rangka dan tujuh komponen kepala `X_Carriage_Optimal` dengan rasio 1:1 roda gigi 36T:36T). Evaluasi mencakup massa, kecocokan geometri (interferensi), dan analisis elemen hingga (FEA) CalculiX. Seluruh hasil pada subbab ini bersumber dari model CAD dan simulasi, bukan pengukuran pada komponen cetak yang telah dirakit; hasilnya merupakan *screening* desain, **bukan pengesahan struktural**. Statusnya dijaga pada tingkat itu sepanjang subbab ini.

![Gambar 4.22 Perbandingan rakitan penuh konfigurasi *prior* dan *after*.](../../testing/records/cad_redesign_comparison_20261221/renders/compare_full_assembly.png)

### 4.4.1 Kartu Skor Redesain

Tabel 4.24 Kartu skor perbandingan *prior* dan *after*.

| Ukuran | *Prior* | *After* |
|:--|--:|--:|
| Massa PLA+ padat, delapan fungsi berpasangan | 171,60 g | 210,69 g (+22,8 %) |
| Inventaris cetak termasuk fungsi baru | 9 kemunculan | 16 komponen, 286,63 g |
| Solid valid; *mesh* kedap, *winding* konsisten, *manifold* | 9/9 solid; 8/8 *file* *mesh* | 16/16; 16/16 |
| Interferensi cetak-cetak pada pose terpasang | 0 dari 36; 0 mm³ | 0 dari 120; 0 mm³ |
| Enam pemeriksaan cetak-ke-COTS yang sama | 3 *interference*; 83,218 mm³ | 0 *interference*; 0 mm³ |
| Puncak halus di bawah 50 / 25 MPa, delapan fungsi | 7 / 6 | 6 / 5 |
| Defleksi maksimum berpasangan terburuk | 2,695 mm, dudukan atas | 1,893 mm, dudukan motor X |

Tiga *interference* cetak-ke-COTS pada konfigurasi *prior* adalah tumpang tindih rumah encoder Z dengan PCB (1,418 mm³), rumah encoder Z dengan motor (78,786 mm³), dan tutup dengan rel pemandu (3,014 mm³), totalnya 83,218 mm³. Konfigurasi *after* menghapus seluruhnya (0 mm³) pada enam pemeriksaan yang sama. Empat dari delapan fungsi berpasangan melentur lebih kecil dan tiga fungsi lebih ringan. Total berpasangan menghitung *Bridge + Yoke* satu kali dan kedua tab lama. Tujuh komponen tambahan berbobot 75,94 g (`X-Idler-Housing` 23,40 g, `X-Idler-Slider` 7,60 g, `Z-Limit` 26,11 g, `Wheel` 9,77 g, `Pinion` 4,09 g, `Keeper` 1,69 g, dan `Collet` 3,29 g), sehingga total 286,63 g. Angka massa merupakan massa cetak padat ekuivalen, bukan estimasi *slicer*, massa bergerak, maupun bobot mesin lengkap.

Perlu dicatat bahwa jumlah fungsi dengan puncak tegangan halus di bawah *screen* 50 MPa dan 25 MPa justru **berkurang** (dari 7 menjadi 6 dan dari 6 menjadi 5), yaitu redesain tidak memperbaiki margin tegangan secara menyeluruh.

![Gambar 4.23 Peta panas performa berdampingan *prior* dan *after*.](../../testing/records/cad_redesign_comparison_20261221/charts/performance_heatmap_side_by_side.png)

### 4.4.2 Hasil Analisis Elemen Hingga

Analisis dijalankan dengan CalculiX (elemen tetrahedral kuadratik C3D10, *mesh* Gmsh) pada 36 solusi, yaitu 18 model (delapan fungsi *prior*, delapan fungsi *after*, serta *Bridge* dan *Yoke* terisolasi) masing-masing pada dua tingkat kerapatan *mesh*. Seluruh 36 *mesh* memiliki volume dalam 0,46 % terhadap volume STEP; residu gaya dan momen di bawah 0,000015 N dan 0,0017 N·mm. Material diasumsikan PLA+ isotropik linear dengan $E = 3.200$ MPa, $\nu = 0{,}36$, dan densitas 1,24 g/cm³. Beban merupakan percepatan tripel (3 m/s², termasuk gravitasi 10,25665 N/kg vertikal; 62,83 rad/s²). Bobot motor adalah **asumsi**, bukan data vendor: 0,64 / 0,80 / 0,22 kg. Faktor keamanan dihitung terhadap *screen* konservatif

$$\mathrm{SF}_{XY/Z} = \frac{\sigma_{\mathrm{ref}}}{\sigma_{\mathrm{puncak}}},\quad \sigma_{\mathrm{ref}}=50\ \mathrm{MPa}\ (XY),\ 25\ \mathrm{MPa}\ (Z) \qquad (4.4)$$

dengan $\sigma_{\mathrm{puncak}}$ tegangan von Mises puncak pada titik integrasi (MPa), serta $\sigma_{\mathrm{ref}}$ batas *screen* untuk bidang cetak (XY) dan arah antarlapisan (Z). Skalar ini tidak menangkap anisotropi antar-lapisan FDM yang dipengaruhi parameter cetak [60], [61], serta tidak memodelkan kerapatan isian (*infill*), *creep*, pelunakan termal, gaya *preload*, gesekan, maupun kelelahan. Di atas titik luluh, solusi elastis hanya menandai risiko, bukan deformasi atau beban kegagalan sebenarnya.

Tabel 4.25 Hasil FEA tingkat halus berpasangan (*prior* → *after*).

| Fungsi | Massa (g) | Perpindahan maks. (µm) | Puncak (MPa) | P99 (MPa) | SF XY / Z *after* | Perubahan penghalusan *mesh* (%) (perpindahan / puncak / P99) |
|:--|--:|--:|--:|--:|:--:|:--:|
| `ZGantry` | 33,74 → 27,74 | 376 → 226 | 11,99 → 27,85 | 5,95 → 6,87 | 1,80 / 0,90 | 2,7 / 6,6 / 4,7 |
| `Z-StepperMount` | 25,08 → 54,58 | 1.664 → 1.364 | 57,85 → 74,09 | 40,90 → 25,27 | 0,67 / 0,34 | 1,5 / 27,5 / 2,1 |
| `ZaxisTopMount` | 17,93 → 37,20 | 2.695 → 156 | 13,00 → 10,24 | 9,99 → 2,61 | 4,88 / 2,44 | 2,5 / 3,8 / 20,9 |
| `X-StepperMount` | 22,37 → 17,86 | 1.676 → 1.893 | 41,17 → 53,79 | 13,09 → 14,30 | 0,93 / 0,46 | 3,0 / 11,9 / 10,0 |
| Rumah encoder X | 10,98 → 17,12 | 1,85 → 18,56 | 0,57 → 2,44 | 0,24 → 0,82 | 20,47 / 10,24 | 3,5 / 2,2 / 5,9 |
| Rumah encoder Z | 11,15 → 17,17 | 1,83 → 26,42 | 0,49 → 3,58 | 0,23 → 1,22 | 13,95 / 6,98 | 2,9 / 6,0 / 0,3 |
| `X-Carriage` → pelana (*Bridge + Yoke*) | 49,79 → 36,77 | 93,75 → 18,19 | 1,43 → 1,68 | 0,68 → 0,76 | 29,85 / 14,92 | 0,9 / 1,2 / 3,7 |
| Dua tab → `Rack` | 0,56 → 2,25 | 7,62 → 7,73 | 7,97 → 4,80 | 5,17 → 1,70 | 10,41 / 5,20 | 9,6 / 15,3 / 6,6 |

Temuan utama yang terukur sebagai berikut.

1. **`ZaxisTopMount`:** sekitar 17 kali lebih kaku (defleksi 2.695 µm menjadi 156 µm, rasio 17,3) dengan massa 2,07 kali lebih besar.
2. **Pelana (*Bridge + Yoke*):** massa 26 % lebih ringan (49,79 g menjadi 36,77 g) dan kekakuan 5,15 kali lebih besar (93,75 µm menjadi 18,19 µm), dengan tegangan sedikit lebih tinggi. Pengikatan (*bonding*) pada model mengabaikan slip sambungan.
3. **`ZGantry`:** massa 18 % lebih ringan (33,74 g menjadi 27,74 g, tepatnya −17,8 %) dan defleksi 40 % lebih kecil (376 µm menjadi 226 µm), tetapi muncul puncak lokal 27,85 MPa pada daerah T8 yang ditinggikan.
4. **`Rack`:** puncak turun 40 % (7,97 MPa menjadi 4,80 MPa); selisih perpindahan 1,5 % lebih kecil daripada sensitivitas penghalusan, dan hasil ini tidak membuktikan retensi *insert* maupun umur gigi.
5. **Rumah encoder:** sekitar 56 % dan 54 % lebih berat dan lebih lentur pada dudukan *rim* motor bersama, meskipun pemusatan membaik. Nilai ini adalah maksimum rumah, bukan prediksi posisi IC.

Perbandingan berpasangan perpindahan maksimum FEA (*prior* terhadap *after*) untuk seluruh delapan fungsi (Tabel 4.25) dirangkum pada Gambar 4.24, diikuti kontur FEA komponen utama pada Gambar 4.25 hingga Gambar 4.27.

![Gambar 4.24 Perbandingan berpasangan perpindahan maksimum FEA (*prior* terhadap *after*, skala logaritmik) pada delapan fungsi komponen cetak PLA+ (Tabel 4.25).](figures/g4_fea_displacement.png){width=13.5cm}

![Gambar 4.25 Kontur tegangan dan perpindahan `ZGantry` (*prior* dan *after*).](../../testing/records/cad_redesign_comparison_20261221/fea_plates/fea_zgantry.png)

![Gambar 4.26 Kontur tegangan dan perpindahan `ZaxisTopMount` (*prior* dan *after*).](../../testing/records/cad_redesign_comparison_20261221/fea_plates/fea_zaxistopmount.png)

![Gambar 4.27 Kontur tegangan dan perpindahan pelana `X-Carriage` (Bridge + Yoke terikat).](../../testing/records/cad_redesign_comparison_20261221/fea_plates/fea_x_carriage_saddle.png)

### 4.4.3 Titik Kritis Struktural

Tiga komponen melampaui *screen* konservatif sehingga redesain **tidak dapat dinyatakan sah secara struktural**. Rinciannya disajikan pada Tabel 4.26.

Tabel 4.26 Komponen yang melampaui *screen* tegangan konservatif pada konfigurasi *after*.

| Komponen | Tegangan puncak (MPa) | SF arah Z | Catatan |
|:--|--:|--:|:--|
| `Z-StepperMount` | 74,09 | 0,34 | Puncak pada lubang penjepit turun dari 94,47 menjadi 74,09 MPa seiring penghalusan *mesh*; P99 turun menjadi 25,27 MPa (mendekati 25 MPa). Kontak dan *preload* penjepit belum dimodelkan. |
| `X-StepperMount` | 53,79 | 0,46 | Puncak tinggi pada akar garpu (*fork*); defleksi 13 % lebih besar (1.676 µm menjadi 1.893 µm) meski 20 % lebih ringan. |
| `ZGantry` | 27,85 | 0,90 | Puncak lokal pada daerah T8 yang ditinggikan; perlu inspeksi akar jembatan. |

Dudukan motor Z 118 % lebih berat; tegangan nominal turun, tetapi P99 masih di sekitar 25 MPa, dan kekakuan spesifik turun dari 0,73 menjadi 0,41 N/mm/g. Untuk dudukan motor X, kekakuan spesifik membaik dari 1,61 menjadi 1,79 N/mm/g, tetapi bukan kekakuan absolut. Dengan SF arah Z di bawah 1,0 pada tiga komponen tersebut, kegagalan antarlapisan cetak merupakan risiko nyata pada pembebanan lapisan-normal (beban lapisan-normal langsung tinggi pada kedua dudukan Z dan tutup encoder). Hasil ini adalah penapisan elastis linear dengan dua tingkat kerapatan *mesh*: 17 dari 18 perubahan perpindahan di bawah 5 %, tetapi `Rack` 9,62 %, dan puncak serta P99 kurang stabil sehingga dua tingkat *mesh* tidak membuktikan konvergensi. Posisi tegangan P99 dan puncak seluruh delapan komponen *after* terhadap *screen* 25 MPa dan 50 MPa disajikan pada Gambar 4.28, diikuti kontur kedua dudukan motor pada Gambar 4.29 dan Gambar 4.30.

![Gambar 4.28 Rentang tegangan von Mises P99 hingga puncak konfigurasi *after* pada delapan fungsi cetak PLA+ terhadap *screen* 25 MPa (arah Z) dan 50 MPa (bidang XY) (Tabel 4.26).](figures/g4_fea_stress_screen.png){width=13.5cm}

![Gambar 4.29 Kontur tegangan dan perpindahan `Z-StepperMount` (*prior* dan *after*).](../../testing/records/cad_redesign_comparison_20261221/fea_plates/fea_z_steppermount.png)

![Gambar 4.30 Kontur tegangan dan perpindahan `X-StepperMount` (*prior* dan *after*).](../../testing/records/cad_redesign_comparison_20261221/fea_plates/fea_x_steppermount.png)

### 4.4.4 Kecocokan Pemasangan dan Aspek Pencetakan

Beberapa temuan geometri perlu dicatat karena memengaruhi pengujian ulang pada subbab 4.6.

1. **Sudut tangen sabuk.** Studi *routing* kepala menempatkan titik tengah punggung sabuk 9,22 mm di atas tangen, dengan sudut acuan hingga 8,89° (motor) dan 11,27° (*idler*), serta 12,59° pada penyetelan. Tangen berada di bawah puncak lengan (*boom*). Rute sabuk di bawah tegangan perlu diperiksa dan dialihkan sepanjang langkah. Angka 7,57 mm pada catatan lama berasal dari *Yoke* versi sebelumnya, bukan kereta arsip.
2. **Celah encoder X.** Celah aksial encoder sumbu X tetap **0 mm** (nominal), sedangkan sumbu Z memiliki celah 0,70 mm. Celah positif sumbu X harus diverifikasi; kepala sekrup Z setebal 0,8 mm berada pada ruang tersedia 0,6 mm sehingga perlu diselesaikan. Offset radial magnet terhadap paket membaik dari 0,071 mm menjadi 0,001 mm (X) dan dari 0,056 mm menjadi hampir nol (Z).
3. **Pencetakan.** Fraksi luas *overhang* dudukan X membaik dari 8,01 % menjadi 0,08 %, sedangkan dudukan atas naik dari 0 menjadi 0,35 %. Angka ini bukan sertifikasi cetak tanpa *support*. Arah lapisan tetap kritis: beban sabuk X berada dalam bidang tetapi bobot motor melintasi lapisan.
4. **Keterbatasan model geometri.** Pemeriksaan `check(True)` FreeCAD menandai persilangan diri pada tiga *file* *prior* yang mengandung kurva konstruksi dan `InvalidCurveOnSurface` pada enam pertukaran rangka *after*. Hasil ini bukan lulus diagnostik Boolean yang bersih dan perlu ditinjau sebelum operasi CAD lanjutan; tidak ada geometri sumber yang diperbaiki.

Pada tingkat sistem, redesain berhasil menghilangkan tiga *interference* geometri dan memperbaiki kekakuan dua fungsi utama (dudukan atas dan pelana), tetapi menggeser risiko ke dudukan motor X dan Z serta `ZGantry`. Tahap berikutnya adalah verifikasi fisik (pembebanan statis dan pengulangan pengukuran RTT pada rakitan redesain) sebelum rancangan dinyatakan siap.

## 4.5 Simulasi *Software-in-the-Loop* (SIL)

Sebelum pengujian integrasi fisik (`INT-01`–`INT-03`) dilakukan pada sel terpasang, seluruh antarmuka antara *host* `VisionSystem`, firmware C11 `xz_firmware`, dan *ladder* PLC Panasonic FP0H-C32T diverifikasi melalui simulasi *Software-in-the-Loop* (SIL) otomatis pada komputer *host*. Hasil pada subbab ini merupakan **bukti simulasi perangkat lunak** dan tidak menggantikan pengukuran fisik pada sel terpasang (Subbab 4.6). Ringkasan rangkaian simulasi SIL disajikan pada Tabel 4.27.

Tabel 4.27 Ringkasan hasil simulasi *Software-in-the-Loop* (SIL).

| No | Rangkaian uji SIL | Metode | Hasil | Cakupan utama yang diverifikasi |
|:--:|:--|:--|:--|:--|
| 1 | *Unit test* & *sequencer* firmware C11 | CTest | **6/6 lulus** (100 %) | Konfigurasi, protokol, *boot-high hygiene* & *debounce* `PG11` (5–10 ms), kinematika, *watchdog*, dan *sequencer* (`NON_ELCO` `HE2`, *break-before-make*, *re-arm latch*) |
| 2 | Simulator *ladder* PLC FP0H-C32T | Python + `rungkit` | **6/6 lulus** (100 %) | *Continuous feed*, siklus kapasitor (`O_PG11`→`M_VacSeen`→`M_PickDone`→Silinder B), non-kapasitor (Silinder A), proteksi *false ACK*, vakum `X4→Y000`, dan penolakan `M_PickDone` palsu pra-hisap |
| 3 | Regresi *vision*, `XSafetyGuard`, & SIL E2E | `pytest` | **59/59 lulus** (100 %) | Penolakan *fail-closed* `XSafetyGuard` di luar `[10,0; 186,9]` mm, anti-*flicker* `NON_ELCO`, *deadband* PASS, penutupan serial deterministik, dan E2E Python ↔ simulator firmware C11 (TCP lokal) |

Pada pengujian SIL *end-to-end*, perangkat lunak *vision* sisi *host* berkomunikasi langsung dengan simulator firmware C11 melalui soket TCP lokal untuk memverifikasi enam skenario utama: (1) *boot* `UNHOMED` → `HOME` → `READY`; (2) alur *tracker* menuju firmware untuk tiga kelas (`Elco_Benar` PASS, `Elco_Salah` koreksi $180^\circ$, dan `NON_ELCO` *pass-through* `HE2`); (3) penolakan koordinat di luar batas ($X = 213{,}6$ mm ditolak *safety guard* *host* maupun firmware dengan bit `REJECTED` sambil mempertahankan `READY`, sedangkan $213{,}5$ mm diterima); (4) *timeout* `WAIT_PLC` (350 ms) yang membatalkan siklus menjadi `CANCELLED` dan pulih bersih; (5) injeksi *fault* sumbu R (`R_NEUTRAL_REQUIRED`) di mana perintah `HOME` biasa ditolak (`0x83`) dan pemulihan berhasil setelah konfirmasi posisi netral R; serta (6) *frame resync* setelah 1 *byte* RX hilang.

Untuk visualisasi 3D pada level sistem, simulasi SIL diintegrasikan dengan Rerun.io yang menggabungkan rekaman pose kamera nyata dari sesi kualifikasi 2026-12-19, simulator firmware C11, simulator *ladder* FP0H-C32T, profil dinamika RTT 2026-12-10, dan delapan komponen gerak dari model CAD rakitan penuh (rangka statis, *boom* Z, ulir Z, *carriage* X, roda gigi R, nosel R, serta piston Silinder A dan Silinder B). Tampilan utama simulasi SIL pada Rerun.io disajikan pada Gambar 4.31, memperlihatkan *digital twin* 3D CAD sistem lengkap secara sinkron bersama *replay* citra kamera nyata kualifikasi 2026-12-19 (`conf = 0,93`, garis inspeksi), gelombang I/O PLC FP0H-C32T (`I_Sens2`, `O_Conv`, `O_PG11`, `O_SilA`, `O_SilB`), lintasan posisi sumbu X/Z/R dari simulator firmware C11, transisi *state* FSM `xz_sequencer`, serta pulsa relai `J64` dan `PG11`.

![Gambar 4.31 Tampilan simulasi *Software-in-the-Loop* (SIL) berbasis Rerun.io: *digital twin* 3D CAD sistem lengkap, *replay* citra kamera nyata kualifikasi 2026-12-19, sinyal I/O PLC FP0H-C32T, lintasan posisi sumbu X/Z/R firmware C11, transisi *state* FSM, dan pulsa relai `J64`/`PG11`.](figures/g4_31_rerun_sil_overview.png){width=13.5cm}

Detail simulasi sortasi pneumatik dan *event timeline* UART–PLC–FSM ditunjukkan pada Gambar 4.32. Grafik *stroke* silinder pneumatik mengonfirmasi aktuasi penuh 180 mm pada Silinder B (`Y002`, kapasitor menuju `Bin B`) diikuti Silinder A (`Y001`, non-kapasitor menuju `Bin A`), sedangkan *event timeline* dan panel relai `J64` membuktikan bahwa objek non-kapasitor (`obj=909`) diproses sebagai *pass-through* melalui pulsa `HE2` (`X2`) ke Silinder A tanpa pergerakan sumbu manipulator dan tanpa *handshake* `PG11`.

![Gambar 4.32 Simulasi aktuasi silinder pneumatik sortasi (Silinder A `Y001` dan Silinder B `Y002`, *stroke* 180 mm), profil kecepatan referensi RTT 2026-12-10, pulsa *pass-through* `HE2` non-kapasitor, dan *event timeline* UART–PLC–FSM pada Rerun.io.](figures/g4_32_rerun_sil_pneumatic_timeline.png){width=13.5cm}

Dua catatan keterbatasan tetap dipertahankan untuk fase fisik: (a) *timeout* `WAIT_PLC` pada firmware belum mengirimkan sinyal batal ke *ladder* FP0H sehingga pelepasan `M_HoldBoom` memerlukan reset PLC; dan (b) hasil kalibrasi homografi fisik pada grid baru $160 \times 100$ mm belum direkam (`[TBD]`).

## 4.6 `[TBD]` Matriks Kualifikasi Fisik Tahap 4, Estimasi Analitis, dan Log Remediasi

Pengujian fisik pada rakitan redesain 16 komponen dan integrasi *end-to-end* pada sel perakitan lengkap belum dilaksanakan sampai penulisan draf ini; tidak ada klaim kinerja terukur pada tingkat sistem sebelum pengukuran fisik dilakukan. Untuk memberikan acuan kuantitatif yang dapat ditelusuri sebelum uji fisik dijalankan, Tabel 4.28 menyandingkan setiap item kualifikasi Tahap 4 dengan **Estimasi Analitis Berbasis Spesifikasi & Data Subsistem** (diturunkan dari data terukur Bab IV dan spesifikasi komponen Bab II–III), sementara status verifikasi fisiknya tetap dipertahankan sebagai `[TBD]` (belum diuji fisik).

Tabel 4.28 `[TBD]` Matriks rencana kualifikasi fisik Tahap 4 dan estimasi analitis berbasis spesifikasi serta data subsistem.

| ID / Item | Cakupan Pengujian Fisik | Estimasi Analitis Berbasis Spesifikasi & Data Subsistem *(Bukan Hasil Uji Fisik)* | Kriteria Penerimaan | Status Uji Fisik |
|:--|:--|:--|:--|:--:|
| `RTT-Redesign` | Pengulangan 6 fase diagnostik RTT (`A1`–`A6`) + metrologi eksternal ≥ 30 ulangan (ISO 9283 [31]) pada rakitan redesain | Kekakuan statis FEA membaik pada `ZaxisTopMount` (`17,3×`), *carriage* `X` (`5,15×`), dan `ZGantry` (`−40 %` defleksi); *tracking* dan *homing* diperkirakan setara *baseline* 2026-12-10 (`Z 1σ 14,1 µm`, `X 1σ 217 µm`) setelah penguatan 3 komponen kritis (Tabel 4.26) dan `cal_lut` ulang | Lulus 6 fase RTT tanpa `STEP_LOSS`; *homing* X membaik menuju `≤ 0,1 mm` | `[TBD]` |
| `PWR-2KG` | Uji daya hilang (`CS = 15 → 0`) dengan beban uji 2 kg selama 30 detik (3 ulangan) | Ulir T8×8 ($\ell = 8$ mm, $d_m = 7{,}0$ mm) memiliki sudut *lead* $\lambda = 20{,}0^\circ > \phi \approx 8{,}5^\circ\text{–}11{,}3^\circ$ (asumsi gesekan baja–kuningan $\mu = 0{,}15\text{–}0{,}20$ [58]), sehingga tidak memenuhi syarat penguncian diri geometris; beban 2 kg ($19{,}62$ N) menimbulkan torsi *back-driving* bersih $\approx 10{,}5\text{–}13{,}9$ mN·m (ideal $25{,}0$ mN·m) sehingga hasil tanpa beban (`−11,72 µm`) tidak dapat diekstrapolasi | Pergeseran sumbu Z ≤ `0,5 mm` selama 30 detik | `[TBD]` |
| `INT-01` | Komunikasi langsung PC–STM32 (`COM11`, 18 *byte* CRC16) dan *handshake* 24 V STM32–PLC (`J64 HE0–HE3` → `X0/X2/X3/X4`, `Y004` → `PG11`) | Anggaran latensi: transmisi UART 18 *byte* @ `115200` baud 8N1 = `1,56 ms` + *codec* `11,3 µs` + asumsi *scan* PLC & perpindahan relai `10–25 ms` $\approx \mathbf{15\text{–}35\text{ ms}}$; galat bingkai terprediksi `0 %` (*codec* `1.000/1.000` & SIL *ladder* `6/6` lulus) | 10/10 ulangan valid per kanal; `ABORT` memotong gerak & vakum (`PG15` tidak terpasang) | `[TBD]` |
| `INT-02` | Alur sortasi terintegrasi (`Elco_Benar`, `Elco_Salah` 8 pose, `Bukan_Kapasitor`, `Null`; 100 sampel acak) | Batas atas teoritis dari kombinasi subsistem terukur independen: *recall*/*presisi* set uji *offline* `93,12 %` / `94,96 %` (Tabel 4.10) hingga akurasi statis 4 kelas `99,80 %` (`499/500`) $\times 100\ \%$ *tracker* $\times 100\ \%$ PCA — merupakan **batas atas** karena galat mekanis ambil/lepas dan slip sabuk belum diukur | Akurasi sortasi fisik ≥ `95 %` pada 100 sampel acak (Tabel 1.1) | `[TBD]` |
| `VAC-01` | Uji fungsional pegang–lepas vakum pada kapasitor nyata (*dwell* firmware `150 ms` / `100 ms`; 10–20 ulangan; tanpa sensor tekanan/gaya) | Cangkir FESTO `VASB-15-1/8-PUR-B` ($\varnothing 15$ mm, $A_c = 176{,}7\text{ mm}^2$, Bab III) dengan asumsi $\Delta p = 30\text{–}60$ kPa dan $SF = 2$ (Pers. Bab II) memberi gaya tahan statis teoritis $F_h = \mathbf{2{,}65\text{–}5{,}30\text{ N}}$ ($> 25\times$ asumsi bobot kapasitor Elco `1–10 g` / `0,01–0,10 N`), namun kebocoran segel dinamis tetap memerlukan uji fisik | Keberhasilan pegang–lepas ≥ `95 %` tanpa jatuh di udara | `[TBD]` |
| `INT-03` | Waktu siklus terintegrasi (10 ulangan per skenario: tanpa koreksi, koreksi orientasi, objek asing) | Anggaran waktu siklus: gerak 3 sumbu terukur `14,98 s` (Fase A4) + akuisisi/inferensi visi `34,65 ms` (`28,86 FPS`) + UART `1,56 ms` + *dwell* vakum `250 ms` + asumsi *scan* PLC & relai `10–25 ms` $\approx \mathbf{15{,}28\text{–}15{,}29\text{ s}}$ (gerak menyumbang `98,1 %`, mengonfirmasi target ≤ `2,5 s` belum dapat tercapai tanpa optimasi gerak) | Target awal ≤ `2,5 detik` (perlu optimasi profil gerak X/Z/R) | `[TBD]` |

### 4.6.1 Log Kegagalan, Remediasi, dan Uji Ulang

Berbeda dengan item Tahap 4 di atas, catatan pengujian subsistem telah merekam enam siklus kegagalan, perbaikan, dan uji ulang yang nyata. Hasil terdokumentasi disajikan pada Tabel 4.29.

Tabel 4.29 Log kegagalan, remediasi, dan uji ulang yang telah terdokumentasi.

| No | Tahap | Gejala kegagalan | Penyebab | Tindakan perbaikan | Hasil uji ulang |
|:--:|:--|:--|:--|:--|:--|
| 1 | Encoder AS5600 sumbu X | `AGC` = 128 dan `ML` = 1; firmware menolak magnet (`bad_magnet_status`) | *Air gap* terlalu jauh, medan magnet lemah (magnitudo 1667,5) | Pengaturan celah manual, kemudian *enclosure* cetak 3D yang lebih dekat | Tahap 2 lulus (`AGC` 121–123); tahap 3 lulus 4/4 (`AGC` 36–38, margin 90–92) |
| 2 | Linearitas encoder X (setelah tahap 3) | INL naik dari 0,58° menjadi 1,81° (±0,100 mm) | Distorsi medan dekat (`H1`, `H2`, `H4`) | LUT Flash 256-bin langsung pada MCU | INL 0,2109° (±0,0117 mm); reduksi 8,57× |
| 3 | Rakitan, sumbu Z | `STEP_LOSS` palsu (0,080 mm) pada 73,15–73,19 mm saat bergerak turun | LUT Z dari meja uji bergeser fase setelah perakitan | `cal_lut z 8` langsung pada rakitan | 0 kesalahan pada seluruh enam fase; INL 2,000° menjadi 0,106° |
| 4 | Penglihatan, klasifikasi pose diagonal | Pose diagonal salah klasifikasi `Bukan_Elco`: 0/4 pose (0/200 *frame*) | Model lama tidak dilatih pada pose diagonal | Pelatihan ulang `yolo26n` (2026-12-15) | 4/4 pose diagonal; 8/8 pose total |
| 5 | Penglihatan, estimasi sudut | *Flip* polaritas 180° pada ROI vertikal ketat: 4/50 (`S02`) dan 24/50 (`S03`) | ROI menyentuh tepi; ambang `bg_border_frac` terlampaui sehingga jatuh ke Otsu | `extract_padded_roi` dan `bg_border_frac < 0,72` | 0/100 *flip* |
| 6 | Penglihatan, sabuk kosong | *Blip* `Bukan_Kapasitor` 9/300 *frame* pada `--conf 0,40` | Rel logam mengilap dan *confidence* rendah | Ambang desain final 0,55 | 1/50 *frame* pada uji langsung `S01` (belum nol) |

Kegagalan tambahan yang mungkin muncul pada kualifikasi fisik Tahap 4 (misalnya respons vakum atau *handshake* PLC pada Tabel 4.28) dicatat pada log yang sama beserta uji ulangnya menggunakan kasus uji identik agar perubahan kinerja dapat dibandingkan secara objektif.

## 4.7 Rekapitulasi Status terhadap Target Perancangan

Status setiap target pada Tabel 1.1 disimpulkan pada Tabel 4.30 berdasarkan seluruh bukti pada bab ini. Kolom status membedakan tegas antara terpenuhi pada tingkat subsistem/SIL dan terverifikasi pada sistem fisik terintegrasi.

Tabel 4.30 Rekapitulasi status pencapaian target perancangan.

| No | Aspek | Target perancangan | Hasil terukur | Status |
|:--:|:--|:--|:--|:--|
| 1 | Komunikasi UART | Laju paket hilang 0 % pada 115200 baud | Codec: 1.000/1.000 valid; 500/500 korup ditolak; tautan serial langsung dengan STM32 belum diuji | Terpenuhi (tingkat codec); tautan langsung `[TBD]` |
| 2 | Sudut penglihatan | *Error* ≤ ±2,5° | *Sweep* terkendali: maks. 0,370°, 144/144 lulus; sudut absolut pada kamera langsung belum diverifikasi terhadap referensi eksternal | Terpenuhi (*sweep* terkendali) |
| 3 | Pelacakan konveyor | Satu pemicu per kapasitor | 100/100 *one-shot*, 0 duplikat; 100/100 *glitch* ditolak | Terpenuhi |
| 4 | Driver TMC2240 | *Homing* konsisten | Z: 1σ 14,1 µm (lulus); X: 1σ 217 µm, rentang 530 µm (di atas kriteria 0,1 mm) | Sebagian: X belum memenuhi |
| 5 | Encoder AS5600 | *Jitter* ≤ 2 LSB | Pada keadaan diam: P2P 1 hitungan (X) dan 0 hitungan (Z); 0 *error* I²C | Terpenuhi |
| 6 | Kinematika *gantry* | *Error* posisi ≤ ±0,2 mm | *Tracking error* 1σ 10,56 µm (X) dan 1,86 µm (Z); histeresis 1 LSB; repeatabilitas satu arah 0,0 µm; akurasi mutlak terhadap metrologi eksternal belum diukur; rentang *homing* X 0,53 mm | Sebagian: terukur lewat encoder internal; metrologi eksternal `[TBD]` |
| 7 | *End effector* vakum | Keberhasilan pegang–lepas ≥ 95 % pada *dwell* 150 ms / 100 ms | Belum diuji (tanpa sensor tekanan vakum/gaya pada *rig*) | `[TBD]` |
| 8 | Sortasi *end-to-end* | Akurasi ≥ 95 % dan waktu siklus ≤ 2,5 detik | Subsistem: penglihatan 499/500 (99,80 %; penempatan statis); waktu siklus gerak tersimulasi 14,98 detik | Akurasi terintegrasi `[TBD]`; waktu siklus belum memenuhi pada subsistem gerak |

Tiga kesimpulan pembahasan yang menjadi pegangan Bab V: (1) subsistem penglihatan, protokol, encoder, dan telemetri berkinerja sesuai atau lebih baik daripada target pada tingkat subsistem; (2) tiga temuan jujur yang belum memenuhi target adalah repeatabilitas *homing* sumbu X, waktu siklus gerak 14,98 detik, dan tiga titik kritis struktural pada redesain; dan (3) seluruh klaim sistem terintegrasi (INT-01 sampai INT-03, vakum, dan beban 2 kg) tetap `[TBD]` dan tidak boleh dinyatakan tercapai sebelum diuji.
