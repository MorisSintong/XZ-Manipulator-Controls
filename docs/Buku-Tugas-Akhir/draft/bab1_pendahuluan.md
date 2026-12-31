---
title: "Integrasi Computer Vision dan Sistem Sortasi Konveyor untuk Pengendalian Kualitas (Quality Control) Komponen Kapasitor Berdasarkan Polaritas"
subtitle: "Tugas Akhir"
lang: id-ID
---

<!-- ===================== BAGIAN AWAL (halaman i, ii, iii, ...) ===================== -->

# Halaman Judul {.unnumbered}

**INTEGRASI *COMPUTER VISION* DAN SISTEM SORTASI KONVEYOR UNTUK PENGENDALIAN KUALITAS (*QUALITY CONTROL*) KOMPONEN KAPASITOR BERDASARKAN POLARITAS**

**TUGAS AKHIR**

Oleh:

| | |
|:--|:--|
| Husein Alhamid | 4212301035 |
| Moris Sintong HL | 4212301036 |
| Audi Aulia Ikhsan | 4212301058 |

**PROGRAM STUDI TEKNIK MEKATRONIKA**\
**JURUSAN TEKNIK ELEKTRO**\
**POLITEKNIK NEGERI BATAM**\
**2026**

# Lembar Pengesahan {.unnumbered}

Tugas Akhir berjudul *Integrasi Computer Vision dan Sistem Sortasi Konveyor untuk Pengendalian Kualitas (Quality Control) Komponen Kapasitor Berdasarkan Polaritas* disusun oleh:

| | |
|:--|:--|
| Husein Alhamid | 4212301035 |
| Moris Sintong HL | 4212301036 |
| Audi Aulia Ikhsan | 4212301058 |

Tanggal sidang: `[diisi sesuai jadwal sidang Tugas Akhir]`

| Disetujui oleh: | |
|:--|:--|
| 1. Ir. Daniel Sutopo Pamungkas, S.T., M.T., Ph.D.<br>NIK 197511282012121002 | 1. Diono, S.Tr.T., M.Sc.<br>NIK 120243 |
| 2. Dr. Ir. Budi Sugandi, S.T., M.Eng.<br>NIK 197303212021211005 | 2. Adlian Jefiza, S.Pd., M.T.<br>NIK 199112022019031016 |

`[Halaman Pernyataan Keaslian: disisipkan sesuai Pedoman Penulisan Tugas Akhir Politeknik Negeri Batam.]`

# Abstrak {.unnumbered}

Inspeksi orientasi kapasitor polar pada proses perakitan elektronika masih banyak dilakukan secara manual sehingga rentan terhadap kesalahan operator, sedangkan sistem inspeksi otomatis umumnya berhenti pada tahap deteksi tanpa koreksi orientasi. Penelitian ini merancang dan mengimplementasikan sistem pengendalian kualitas kapasitor berbasis *computer vision* yang terintegrasi dengan konveyor, manipulator kartesian tiga sumbu (X, Z, dan rotasi R), serta PLC Panasonic FP0H-C32T. Kamera industri Hikrobot MV-CE050-30UC dan model *yolo26n* mendeteksi kapasitor, sedangkan sudut orientasi kontinu dihitung dengan analisis komponen utama (PCA) dan dipetakan ke koordinat meja melalui homografi 3×3. Hasilnya dikirim melalui UART berbingkai 18 *byte* ber-CRC16 ke mikrokontroler STM32H723ZET6 pada papan SKR Octopus Pro V1.1 yang menggerakkan tiga motor *stepper* melalui driver TMC2240. Pengujian per subsistem menunjukkan *error* reproyeksi homografi 0,119 mm RMS, laju 28,86 FPS dengan percepatan inferensi 5,49 kali melalui *CUDA Graph*, pemulihan orientasi 8 dari 8 pose nyata, serta komunikasi 18 *byte* tanpa kegagalan CRC. Kalibrasi tabel koreksi encoder AS5600 menurunkan *error* posisi sumbu X hingga ±0,0117 mm. Kualifikasi fisik sistem terintegrasi pada sel perakitan (Tahap 4), meliputi uji sortasi *end-to-end*, belum selesai sehingga akurasi sortasi dan waktu siklus belum dilaporkan sebagai hasil terukur.

**Kata kunci:** *computer vision*, YOLO26, kapasitor, konveyor, manipulator kartesian

# Abstract {.unnumbered}

Orientation inspection of polarized capacitors in electronics assembly is still largely performed manually and is therefore prone to operator error, while most automated inspection systems stop at detection without correcting orientation. This study designs and implements a computer-vision-based capacitor quality-control system integrated with a conveyor, a three-axis Cartesian manipulator (X, Z, and rotation R), and a Panasonic FP0H-C32T PLC. A Hikrobot MV-CE050-30UC industrial camera and a *yolo26n* model detect the capacitors, while the continuous orientation angle is computed by principal component analysis (PCA) and mapped to table coordinates through a 3×3 homography. The result is sent over an 18-byte UART frame protected by CRC16 to an STM32H723ZET6 microcontroller on an SKR Octopus Pro V1.1 board, which drives three stepper motors through TMC2240 drivers. Subsystem tests show a homography reprojection error of 0.119 mm RMS, a throughput of 28.86 FPS with a 5.49-fold inference speedup from CUDA Graph, recovery of 8 out of 8 real orientation poses, and 18-byte communication without CRC failures. Calibrating the AS5600 encoder lookup table reduced the X-axis position error to ±0.0117 mm. Physical qualification of the integrated system on the assembled cell (Stage 4), including end-to-end sorting tests, is not yet complete; therefore sorting accuracy and cycle time are not reported as measured results.

**Keywords:** computer vision, YOLO26, capacitor, conveyor, Cartesian manipulator

# Kata Pengantar {.unnumbered}

`[Diisi oleh penulis pada tahap akhir penyusunan buku.]`

# Daftar Isi {.unnumbered}

`[Dihasilkan otomatis di Microsoft Word: References → Table of Contents, lalu Ctrl+A → F9.]`

# Daftar Gambar {.unnumbered}

`[Dihasilkan otomatis dari caption "Gambar X.Y".]`

# Daftar Tabel {.unnumbered}

`[Dihasilkan otomatis dari caption "Tabel X.Y".]`

# Daftar Lampiran, Simbol, dan Singkatan {.unnumbered}

`[Diisi setelah Bab I sampai Bab V dan Lampiran final.]`

<!-- ===================== BAGIAN UTAMA (halaman 1, 2, 3, ...) ===================== -->

# BAB I PENDAHULUAN

## 1.1 Latar Belakang

Perkembangan otomasi industri pada era Revolusi Industri 4.0 meningkatkan efisiensi, produktivitas, dan akurasi proses manufaktur. Salah satu aspek yang paling menentukan adalah pengendalian kualitas (*quality control*), yaitu upaya memastikan setiap produk memenuhi standar yang ditetapkan. Menurut Islam et al. [1], adopsi kecerdasan buatan dan *computer vision* untuk pengendalian kualitas pada sektor manufaktur terus meningkat dalam beberapa tahun terakhir.

Pada manufaktur elektronika, kapasitor merupakan salah satu komponen pasif yang paling banyak digunakan dan terbagi menjadi kapasitor polar dan non-polar. Kapasitor polar, misalnya kapasitor elektrolit (*elco*), memiliki terminal positif dan negatif yang harus dipasang sesuai orientasi. Kesalahan orientasi dapat menyebabkan kegagalan fungsi rangkaian dan kerusakan permanen pada produk akhir [34], [42]. Inspeksi orientasi tersebut pada banyak lini masih dilakukan oleh operator. Pendekatan manual ini memiliki empat keterbatasan: (1) hasil inspeksi bergantung pada ketelitian dan kondisi fisik operator sehingga rentan terhadap kesalahan manusia (*human error*); (2) konsistensi hasil menurun akibat kelelahan; (3) kecepatan inspeksi sulit mengimbangi laju produksi; dan (4) tenaga inspeksi manual membutuhkan biaya operasional jangka panjang [2], [3], [42].

Kesalahan orientasi dan peletakan komponen elektronika merupakan salah satu jenis cacat penting dalam inspeksi visual industri [42], sejalan dengan tantangan deteksi cacat visual industri secara umum [3], [4]. Sistem *machine vision* berbasis *deep learning* dilaporkan mampu bekerja kontinu tanpa dipengaruhi kelelahan serta meningkatkan akurasi dan kecepatan deteksi dibandingkan inspeksi manual [3]–[5]. Di antara metode yang tersedia, keluarga algoritma YOLO (*You Only Look Once*) [46] banyak digunakan untuk deteksi objek *real-time* karena mendeteksi dan mengklasifikasikan objek dalam satu kali *forward pass* (*single-stage detection*). Ultralytics YOLO26 merupakan generasi terbaru keluarga tersebut yang dideskripsikan sebagai model penglihatan terpadu *end-to-end* [6].

Meskipun demikian, sejauh tinjauan pustaka pada penelitian ini, sebagian besar sistem inspeksi yang dilaporkan berfokus pada deteksi dan klasifikasi, yaitu mengidentifikasi produk yang tidak sesuai tanpa melakukan koreksi orientasi secara fisik [3], [4], [43], [44]. Dalam praktik manufaktur, identifikasi saja belum cukup; diperlukan tindakan korektif otomatis untuk menekan laju produk terbuang (*scrap rate*). Terdapat kesenjangan antara kemampuan deteksi yang sudah ada dan kebutuhan sistem inspeksi yang juga mampu mengoreksi orientasi komponen [1], [4].

Penelitian ini mengusulkan perancangan dan implementasi sistem pengendalian kualitas berbasis *computer vision* yang terintegrasi dengan konveyor dan manipulator kartesian tiga sumbu, yaitu sumbu X (horizontal), sumbu Z (vertikal), dan sumbu rotasi R (θ) pada *end effector*. Kamera industri Hikrobot MV-CE050-30UC, yang dioperasikan dengan *binning* perangkat keras 2×2 pada resolusi 1296×972 piksel, mengakuisisi citra kapasitor pada konveyor di bawah pencahayaan terkendali. Model *yolo26n* mendeteksi kapasitor dan menentukan kelasnya, sedangkan sudut orientasi kontinu dihitung dari *horizontal bounding box* melalui ekstraksi ROI, *background difference*, dan analisis komponen utama (*principal component analysis*, PCA). Koordinat piksel dikonversi ke milimeter dengan homografi 3×3, dan *conveyor tracker* menjaga agar setiap kapasitor hanya memicu satu siklus pengambilan.

Hasil deteksi dikemas dalam *frame* UART 18 *byte* berpelindung CRC16-CCITT (115200 baud, 8N1) dan dikirim dari PC ke mikrokontroler STM32H723ZET6 pada papan BIGTREETECH SKR Octopus Pro V1.1. Perangkat lunak tertanam (*firmware*) berbasis bahasa C yang dijalankan sebagai *superloop* tanpa sistem operasi *real-time* menjalankan urutan gerak, mengendalikan tiga driver TMC2240 melalui SPI untuk motor *stepper* sumbu X, Z, dan R, serta memantau dua encoder magnetik AS5600 pada sumbu X dan Z. Pembangkitan gerak pada seluruh sumbu bersifat *open-loop* melalui sinyal STEP/DIR; encoder AS5600 pada sumbu X dan Z membentuk umpan balik pengawasan (*monitored open-loop* / *supervisory feedback*) melalui *follow-check* yang menghentikan sumbu dan mengunci *fault* bila terjadi kehilangan langkah, tanpa koreksi posisi *closed-loop* kontinu (PID/FOC). Sumbu R menggunakan motor *stepper* NEMA 11 yang dihubungkan melalui roda gigi lurus 36T:36T dengan rasio 1:1 dan mengoreksi sudut kontinu dalam rentang ±180°. Koordinasi dengan sistem konveyor dilakukan melalui *handshake* sinyal diskrit 24 V yang terisolasi secara galvanik antara STM32 dan PLC Panasonic FP0H-C32T: STM32 menyampaikan sinyal klasifikasi (`X0`/`X2`), status siap (`X3`), dan permintaan vakum (`X4`), sedangkan PLC mengembalikan sinyal pemicu melalui kontak kering relai (`Y004` ke `PG11`).

Hingga buku ini disusun, setiap subsistem telah diuji secara terpisah, yaitu kamera dan perangkat lunak penglihatan, protokol UART, *driver* dan *encoder*, serta rancangan mekanik. Kualifikasi fisik sistem terintegrasi pada sel perakitan (Tahap 4) belum selesai. Oleh karena itu, kinerja sortasi *end-to-end* pada penelitian ini diposisikan sebagai target perancangan yang diverifikasi secara bertahap, bukan sebagai hasil yang telah terbukti.

Dengan pendekatan tersebut, penelitian ini diharapkan memberikan manfaat berupa: (1) inspeksi orientasi kapasitor yang lebih konsisten dibandingkan metode manual; (2) berkurangnya ketergantungan pada tenaga inspeksi manusia; (3) kemampuan koreksi orientasi secara otomatis pada prototipe skala laboratorium; dan (4) landasan teknis yang terdokumentasi bagi pengembangan sistem otomasi berbasis *computer vision* di industri elektronika.

## 1.2 Rumusan Masalah

Berdasarkan latar belakang tersebut, rumusan masalah penelitian ini adalah sebagai berikut.

1. Bagaimana merancang sistem *computer vision* berbasis kamera Hikrobot MV-CE050-30UC dan model *yolo26n* untuk mendeteksi kapasitor berdasarkan polaritas dan menghitung sudut orientasi kontinunya menggunakan PCA?
2. Bagaimana mengintegrasikan sistem *computer vision* dengan konveyor melalui pelacakan objek, pemetaan koordinat piksel ke milimeter, dan komunikasi UART berbingkai CRC16 ke pengendali gerak STM32H723ZET6?
3. Bagaimana merancang manipulator kartesian tiga sumbu (X, Z, dan rotasi R) yang digerakkan motor *stepper* secara *open-loop* melalui driver TMC2240 dengan pengawasan encoder AS5600, serta *end effector* vakum untuk mengambil, merotasi, dan menempatkan kapasitor sesuai hasil deteksi?
4. Bagaimana merancang *handshake* sinyal diskrit 24 V yang terisolasi antara STM32 dan PLC Panasonic FP0H-C32T untuk mengoordinasikan konveyor, klasifikasi, dan permintaan vakum?
5. Bagaimana kinerja setiap subsistem (penglihatan, komunikasi, driver dan encoder, serta mekanik) berdasarkan pengujian yang dilakukan, dan sejauh mana sistem terintegrasi telah terverifikasi pada sel perakitan?

## 1.3 Tujuan Penelitian

Tujuan penelitian ini adalah sebagai berikut.

1. Merancang dan mengimplementasikan sistem *computer vision* berbasis kamera Hikrobot MV-CE050-30UC dan model *yolo26n* untuk mendeteksi kapasitor berdasarkan polaritas serta menghitung sudut orientasi kontinu dengan PCA.
2. Mengintegrasikan sistem penglihatan dengan konveyor melalui *tracker* 4 arah, homografi 3×3, dan protokol UART 18 *byte* ber-CRC16 ke STM32H723ZET6 pada papan SKR Octopus Pro V1.1.
3. Merancang dan mengimplementasikan manipulator kartesian tiga sumbu (X, Z, R) dengan motor *stepper* *open-loop* STEP/DIR, tiga driver TMC2240, pengawasan encoder AS5600, dan *end effector* vakum, beserta *firmware* urutan geraknya.
4. Merancang *handshake* sinyal diskrit 24 V terisolasi antara STM32 dan PLC Panasonic FP0H-C32T.
5. Menguji kinerja setiap subsistem dan melaporkan secara jujur status kualifikasi sistem terintegrasi pada sel perakitan.

Target kuantitatif perancangan yang digunakan sebagai acuan pengujian diringkas pada Tabel 1.1. Nilai pada tabel merupakan **target perancangan** (*planning target*) yang disusun pada matriks perencanaan pengujian, bukan kriteria penerimaan yang telah diverifikasi pada perangkat keras terintegrasi. Hasil pengukuran aktual dibahas pada Bab IV.

Tabel 1.1 Target kuantitatif perancangan pengujian.

| No | Aspek pengujian | Parameter | Target perancangan |
|:--:|:--|:--|:--|
| 1 | Komunikasi UART | Integritas *frame* 18 *byte*, CRC16, *buffer overrun* | Laju paket hilang 0 % pada 115200 baud |
| 2 | Sudut penglihatan | Orientasi kapasitor dengan PCA pada rentang [0°, 360°) | *Error* sudut ≤ ±2,5° |
| 3 | Pelacakan konveyor | *Debounce* deteksi dan *queue* FIFO target | Satu pemicu per kapasitor yang melintas |
| 4 | *Driver* TMC2240 | StallGuard4, *homing sensorless*, arus termal | *Homing* konsisten tanpa benturan mekanis keras |
| 5 | *Encoder* AS5600 | Pembacaan 12-bit dan *jitter* pada posisi diam | *Jitter* ≤ 2 LSB |
| 6 | Kinematika *gantry* | Repeatabilitas dan akurasi translasi sumbu X dan Z | *Error* posisi ≤ ±0,2 mm |
| 7 | *End effector* vakum | Keandalan fungsional siklus hisap–tahan–lepas pada waktu tahan (*dwell*) *firmware* 150 ms / 100 ms | Keberhasilan pegang–lepas ≥ 95 % tanpa terlepas saat pemindahan |
| 8 | Sortasi *end-to-end* | Siklus ambil–inspeksi–putar–tempatkan pada 100 sampel acak | Akurasi sortasi ≥ 95 % dan waktu siklus ≤ 2,5 detik |

## 1.4 Manfaat Penelitian

Manfaat yang diharapkan dari penelitian ini adalah sebagai berikut.

1. Bagi pengembang dan industri, menyediakan rancangan sistem inspeksi dan koreksi orientasi kapasitor yang terintegrasi dari deteksi, pelacakan, hingga penggerakan manipulator, sehingga dapat membantu meningkatkan konsistensi sortasi dan mengurangi ketergantungan pada inspeksi manual.
2. Bagi operator lini produksi, mengurangi beban kerja inspeksi berulang dan kesalahan akibat kelelahan.
3. Bagi pengembangan keilmuan, menyajikan metode penghitungan sudut orientasi kontinu berbasis PCA pada hasil deteksi YOLO, kalibrasi homografi, serta strategi pengawasan encoder pada gerak *open-loop* yang dapat dijadikan rujukan penelitian lanjutan.
4. Bagi Program Studi Teknik Mekatronika Politeknik Negeri Batam, menyediakan prototipe dan dokumentasi pengujian bertahap (arsitektur, perangkat keras, dan catatan uji) sebagai bahan ajar dan landasan pengembangan lanjutan.

## 1.5 Batasan Masalah

Penelitian ini dibatasi pada hal-hal berikut.

1. Sistem hanya mendeteksi dan mengklasifikasikan kapasitor sesuai kelas yang ada pada *dataset* pelatihan (termasuk kelas kapasitor elektrolit yang dilewatkan apabila berorientasi benar, `Elco_Benar`); komponen di luar *dataset* tidak menjadi cakupan.
2. Konveyor berskala prototipe (miniatur), bukan skala industri, dengan arah standar pelacakan dari kiri ke kanan.
3. Manipulator memiliki tiga sumbu: sumbu X (motor NEMA 17, sabuk GT2 20T), sumbu Z (motor NEMA 17, *leadscrew* T8×8), dan sumbu rotasi R (motor *stepper* NEMA 11 melalui roda gigi lurus 36T:36T rasio 1:1).
4. Pembangkitan gerak ketiga sumbu bersifat *open-loop* melalui sinyal STEP/DIR pada driver TMC2240 (tanpa pengendali posisi *closed-loop* kontinu/PID). Encoder AS5600 pada sumbu X dan Z berperan sebagai umpan balik pengawasan (*monitored open-loop* / *follow-check*) yang menghentikan pembangkit langkah, menonaktifkan driver, dan mengunci *fault* bila terdeteksi kehilangan langkah; sumbu R tidak dilengkapi encoder.
5. Koreksi sudut pada sumbu R berada pada rentang kontinu ±180° dan bergantung pada ketelitian pemetaan sudut dari sistem penglihatan.
6. Koordinasi dengan PLC Panasonic FP0H-C32T hanya melalui sinyal diskrit 24 V terisolasi; tidak ada pertukaran data melalui jaringan industri.
7. Sistem penglihatan hanya bekerja dengan baik pada pencahayaan terkendali dengan kamera Hikrobot MV-CE050-30UC dan kalibrasi homografi yang valid untuk posisi kamera tertentu.
8. Penelitian ini tidak membandingkan kinerja antarmodel deteksi objek lain.
9. Status kualifikasi: pengujian subsistem (penglihatan, UART, driver, encoder, dan analisis mekanik) telah dilaksanakan, sedangkan kualifikasi fisik sistem terintegrasi pada sel perakitan (Tahap 4) belum selesai. Konfirmasi arah gerak sumbu Z dan R, verifikasi batas mekanik, kalibrasi kamera di lapangan, serta uji sortasi *end-to-end* masih menjadi tahap lanjutan. Oleh karena itu, klaim akurasi sortasi dan waktu siklus pada buku ini terbatas pada data yang telah terukur.
10. Tombol henti darurat (*emergency stop*) dan *interlock* PLC pada penelitian ini berupa rancangan dan implementasi tingkat prototipe, belum disertifikasi menurut standar keselamatan mesin.

## 1.6 Work Breakdown Structure

Pembagian tanggung jawab anggota tim disajikan pada Tabel 1.2. Cakupan pekerjaan dibagi menjadi empat area, yaitu *machine vision*, *firmware* dan kendali gerak, mekanikal dan elektrikal, serta data, validasi, dan pengujian, sehingga setiap bagian utama basis kode dan perangkat keras memiliki penanggung jawab.

Tabel 1.2 *Work Breakdown Structure*.

| No | Nama | Area tanggung jawab | Uraian tugas |
|:--:|:--|:--|:--|
| 1 | Husein Alhamid | *Machine Vision* | Akuisisi kamera Hikrobot MV-CE050-30UC (MVS SDK), pelatihan dan inferensi model *yolo26n*, penghitungan sudut PCA, kalibrasi homografi 3×3, *conveyor tracker*, serta pengemasan *frame* UART 18 *byte* ber-CRC16 di sisi PC. |
| 2 | Moris Sintong HL | ***Firmware*** **dan Kendali Gerak** | *Firmware* STM32H723ZET6 pada SKR Octopus Pro V1.1 (*superloop*, ISR pulsa langkah, penerimaan UART dan validasi CRC16, urutan gerak), konfigurasi driver TMC2240 melalui SPI, pembacaan dan kalibrasi encoder AS5600, *follow-check*, *watchdog*, serta sinyal *handshake* diskrit dengan PLC. |
| | | Mekanikal dan Elektrikal | Perancangan dan produksi komponen mekanik (rangka, sumbu X, Z, dan R), pemilihan motor dan transmisi, *wiring* elektrikal, serta integrasi PLC Panasonic FP0H-C32T. |
| 3 | Audi Aulia Ikhsan | Dataset, Validasi Data, dan Pengujian Sistem | Perancangan akuisisi dan pelabelan *dataset*, validasi data, penyusunan skenario serta pelaksanaan pengujian subsistem maupun sistem terintegrasi, dan analisis hasil. |

Antarmuka antaranggota tim adalah kontrak komunikasi UART 18 *byte* (Husein dan Moris), titik koordinat dan sudut hasil kalibrasi homografi yang menjadi masukan gerak (Husein dan Moris), serta sinyal diskrit 24 V dengan PLC dan pemasangan mekanik (Moris). Audi menggunakan seluruh antarmuka tersebut sebagai dasar skenario pengujian.

## 1.7 Sistematika Penulisan

Buku Tugas Akhir ini terdiri atas lima bab. Bab I menguraikan latar belakang, rumusan masalah, tujuan, manfaat, batasan masalah, dan pembagian kerja. Bab II memuat tinjauan pustaka dan dasar teori. Bab III menjelaskan metodologi penelitian dan perancangan sistem. Bab IV menyajikan hasil dan pembahasan pengujian. Bab V memuat kesimpulan dan saran.
