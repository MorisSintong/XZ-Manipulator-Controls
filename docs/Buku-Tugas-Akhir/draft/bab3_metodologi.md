# BAB III METODOLOGI PENELITIAN DAN PERANCANGAN SISTEM

Bab ini menguraikan metodologi penelitian dan rancangan teknis sistem koreksi orientasi kapasitor elektrolit (*Elco*) berbasis *machine vision* dan manipulator kartesian XZ dengan sumbu rotasi R. Rancangan dijabarkan menurut urutan alur penelitian (Subbab 3.1), akuisisi dan pengelolaan dataset (Subbab 3.2), arsitektur *pipeline* *machine vision* (Subbab 3.3), perancangan elektrikal (Subbab 3.4), perancangan mekanikal dan redesain CAD (Subbab 3.5), perancangan sistem pergerakan dan sekuens manipulator (Subbab 3.6), serta metodologi pengujian subsistem dan sistem terintegrasi (Subbab 3.7 dan 3.8). Seluruh spesifikasi dalam bab ini mengacu pada konfigurasi terpasang pada rancangan final: pengendali gerak BIGTREETECH SKR Octopus Pro V1.1 (STM32H723ZET6), tiga *driver* TMC2240, dua *encoder* AS5600, kamera industri Hikrobot MV-CE050-30UC, dan PLC Panasonic FP0H-C32T sebagai pengendali konveyor.

## 3.1 Perancangan Penelitian

### 3.1.1 Studi Literatur dan Penetapan Spesifikasi

Studi literatur dilakukan untuk membangun landasan teori pada bidang *computer vision* untuk inspeksi komponen elektronik, deteksi objek satu tahap keluarga YOLO, estimasi orientasi objek, kendali motor *stepper* dengan umpan balik *encoder* magnetik, dan integrasi PLC pada lini konveyor. Hasil telaah pada Bab II menunjukkan bahwa sebagian besar penelitian terdahulu berhenti pada deteksi dan klasifikasi kapasitor, sedangkan koreksi orientasi secara otomatis oleh manipulator belum menjadi bagian dari alur kerja yang sama. Celah tersebut menjadi dasar kontribusi penelitian ini.

Telaah komponen dilakukan terhadap model YOLO26, kamera Hikrobot MV-CE050-30UC beserta MVS SDK, mikrokontroler STM32H723ZET6 pada papan SKR Octopus Pro V1.1, *driver* motor TMC2240 (antarmuka SPI, mode StallGuard4), *encoder* magnetik AS5600 (12-bit, alamat I²C 7-bit `0x36`), PLC Panasonic FP0H-C32T, serta protokol komunikasi biner UART berbingkai tetap 18 byte dengan CRC16-CCITT. Spesifikasi yang dihasilkan pada tahap ini dikunci menjadi arsitektur acuan pada Subbab 3.1.3.

### 3.1.2 Alur Penelitian Model-V

Penelitian disusun mengikuti model-V mekatronika yang mengacu pada pedoman VDI/VDE 2206 [57], yaitu setiap tingkat perancangan dipasangkan dengan tingkat verifikasi yang memiliki cakupan setara (Gambar 3.1). Sisi kiri V memuat kebutuhan, perancangan arsitektur, perancangan subsistem, dan implementasi (termasuk redesain CAD dan simulasi elemen hingga); sisi kanan V memuat kualifikasi subsistem pada meja uji (*bench*), pengujian antarmuka, dan kualifikasi sel terintegrasi.

![Gambar 3.1 Alur penelitian berbasis model-V: tingkat perancangan (kiri) dipasangkan dengan tingkat verifikasi (kanan).](figures/g3_1_vmodel.png){width=13cm}

Tahapan, keluaran, dan jenis bukti yang dihasilkan pada tiap tingkat dirangkum pada Tabel 3.1. Pembedaan jenis bukti dilakukan secara eksplisit agar hasil uji perangkat lunak di komputer *host* dan hasil simulasi tidak diperlakukan sebagai pengganti pengujian perangkat keras terpasang.

Table: Tabel 3.1 Tahapan alur penelitian model-V dan jenis bukti yang dihasilkan.

| Tahap | Kegiatan utama | Subbab | Jenis bukti |
|:--|:--|:--|:--|
| Perancangan | Penetapan kebutuhan, arsitektur sistem, dan antarmuka antar-perangkat | 3.1, 3.4 | Dokumen rancangan, tabel pin, skema |
| Pengembangan model dan data | Akuisisi dataset, anotasi, pelatihan YOLO26n, kalibrasi homografi | 3.2, 3.3 | Dataset berversi, *file* bobot, *file* kalibrasi |
| Redesain CAD dan FEA | Redesain bagian cetak 3D, studi interferensi, simulasi CalculiX *Prior* dan *After* | 3.5, 3.7.5 | Model CAD, hasil simulasi (bukan pengukuran fisik) |
| Kualifikasi subsistem | Kualifikasi 7 fase *vision*, 6 fase diagnostik RTT, kalibrasi LUT AS5600 | 3.7 | Pengukuran pada perangkat keras terpasang |
| Pengujian antarmuka | Codec *frame* UART, transport USART2/USB CDC, *handshake* PLC | 3.6, 3.8 | Uji unit (*host*) dan uji perangkat keras |
| Kualifikasi sel terintegrasi | Siklus lengkap deteksi hingga penempatan pada konveyor (INT-01 sampai INT-03) | 3.8 | Pengukuran sel terpasang (lihat Subbab 3.8.4) |

### 3.1.3 Arsitektur Sistem dan Pembagian Tanggung Jawab

Sistem terdiri atas tiga domain pengendali dengan tanggung jawab yang dipisahkan secara tegas.

1. **PC *host* (subsistem visi komputer, Python).** Mengakuisisi citra, menjalankan deteksi YOLO26n, mengestimasi sudut dan polaritas, melacak objek pada konveyor, mengonversi koordinat piksel menjadi milimeter melalui homografi 3×3, mengambil keputusan kendali mutu (QC), dan mengirim perintah ke STM32.
2. **Pengendali gerak STM32H723ZET6 (SKR Octopus Pro V1.1).** Menjalankan firmware *bare-metal* C11 berarsitektur *superloop* (`fw_app_poll()`) tanpa sistem operasi *real-time*. Menjalankan *sequencer* manipulator, pembangkitan pulsa STEP melalui interupsi *timer* `TIM2`/`TIM5`/`TIM23`, supervisi *encoder*, dan *handshake* diskret dengan PLC.
3. **PLC Panasonic FP0H-C32T.** Mengendalikan konveyor *continuous feed* (`Y003`), katup vakum (`Y000`), silinder sortasi A/B (`Y001`/`Y002`), dan pemicu *boom* (`Y004` → relai panel → `PG11`) melalui Sensor 2 (`X1`) dan empat saluran relai 24 V. PLC tidak menerima perintah dari PC; sinkronisasi PLC dan STM32 dilakukan melalui sinyal diskret 24 V yang terisolasi secara galvanik (Subbab 3.4.5). Dengan demikian, jalur Modbus TCP/IP yang semula dipertimbangkan pada tahap perencanaan tidak digunakan pada sistem final.

Alur operasi satu objek adalah sebagai berikut. Konveyor membawa kapasitor melewati area deteksi kamera. Pada kamera, YOLO26n menentukan *bounding box* dan kelas, estimator geometri menghitung sudut dan polaritas, dan *tracker* memicu keputusan satu kali (*one-shot*) ketika objek melintasi garis inspeksi. Kapasitor kelas *Elco_Benar* (orientasi sudah benar) secara baku dilewatkan tanpa diambil. Kapasitor kelas *Elco_Salah* dan benda asing masuk ke *queue* FIFO *host* dan dikirim sebagai perintah `PICK` satu per satu ketika STM32 melaporkan status `READY`. Setelah objek terdeteksi pada sensor penghenti konveyor dan stabil, PLC memicu STM32 melalui kontak kering; manipulator menurunkan sumbu Z, mengaktifkan vakum, mengangkat objek, memutar sumbu R sebesar koreksi sudut, menempatkan objek pada bin yang dikonfigurasi, dan kembali ke posisi siaga.

### 3.1.4 Level Bukti dan Analisis Data

Setiap hasil yang dilaporkan pada Bab IV dikelompokkan ke dalam empat level bukti berikut: (i) pengukuran pada perangkat keras terpasang (kamera, SKR, motor, *encoder*); (ii) *unit test* pada komputer *host* (CTest untuk firmware serta pengujian otomatis berbasis `pytest` untuk subsistem *vision*); (iii) simulasi (FEA CalculiX dan simulasi SIL berbasis Rerun.io); dan (iv) rancangan yang belum diverifikasi secara fisik. Analisis data meliputi statistik deskriptif (rata-rata, standar deviasi $1\sigma$, nilai P50/P95/P99, nilai maksimum), *error* sudut (MAE, RMSE, *error* maksimum), akurasi kelas, serta pembandingan hasil terhadap kriteria lulus yang ditetapkan pada Subbab 3.7 dan 3.8. Pembahasan membandingkan hasil dengan penelitian terdahulu pada Bab II dan menyatakan keterbatasan jenjang bukti pada setiap kesimpulan.

## 3.2 Perancangan Akuisisi dan Pengelolaan Dataset

### 3.2.1 Perencanaan Dataset dan Definisi Kelas

Dataset dirancang untuk melatih detektor yang membedakan kapasitor elektrolit berorientasi benar, kapasitor elektrolit berorientasi salah, dan benda lain yang tidak boleh diproses sebagai kapasitor elektrolit (Gambar 3.2). Model terpasang menggunakan tiga kelas deteksi. Kondisi sabuk konveyor kosong tidak didefinisikan sebagai kelas, melainkan sebagai keadaan *Null* (tidak ada deteksi di atas ambang *confidence*). Citra sabuk kosong tetap dimasukkan ke dataset sebagai citra negatif tanpa anotasi agar detektor belajar menolak tekstur sabuk, pantulan rel logam, dan bayangan.

![Gambar 3.2 *Flowchart* perancangan akuisisi *dataset* dan pengelolaan *dataset*.](figures/orig/g3_orig_dataset_flowchart.png){width=10cm}

Table: Tabel 3.2 Pemetaan kelas deteksi, kode kelas protokol, dan aksi sistem.

| Label pada naskah | Nama kelas pada model | Kode kelas protokol | Aksi sistem |
|:--|:--|:-:|:--|
| *Elco_Benar* | `Kapasitor_Elco_Orientas_Benar` | 1 | Lewat tanpa `PICK` (baku); ke bin PASS bila `--pick-pass` aktif |
| *Elco_Salah* | `Kapasitor_Orientasi_Salah` | 2 | `PICK_REORIENT`: ambil, putar sumbu R, tempatkan di bin PASS |
| *Bukan_Kapasitor* | `Bukan_Kapasitor` | 0 | `PICK_REJECT`: ambil dan tempatkan di bin REJECT |
| *Null* | (tidak ada deteksi) | — | Tidak ada aksi |

Catatan: ejaan `Orientas` pada nama kelas model dipertahankan sebagaimana tertanam pada *file* bobot terlatih agar sesuai dengan label pada dataset. Kode kelas protokol adalah keputusan QC pada sisi *host* dan tidak identik dengan indeks kelas internal model.

### 3.2.2 Konfigurasi Kamera dan Area Akuisisi

Citra diakuisisi menggunakan kamera industri Hikrobot MV-CE050-30UC (sensor 5 MP, USB3 Vision) [39] melalui MVS SDK. Pada instalasi terpasang, tautan USB dinegosiasikan pada USB 2.0 *High-Speed* dengan `DeviceMaxThroughput` sebesar 37,5 MB/s. Pada tautan ini, resolusi penuh 5 MP (2592×1944) hanya mencapai 7,44 FPS (`BayerGR8`) atau 2,48 FPS (`BGR8Packed`), sehingga tidak memenuhi kebutuhan laju *frame*. Karena itu digunakan *binning* piksel perangkat keras 2×2 (`BinningHorizontal=2`, `BinningVertical=2`) yang menurunkan muatan data empat kali (5,04 MB menjadi 1,26 MB per *frame*) dengan medan pandang (*field of view*) tetap utuh pada resolusi 1296×972, sekaligus meningkatkan sensitivitas sensor sehingga *gain* dapat dikunci pada 0 dB.

Table: Tabel 3.3 Konfigurasi akuisisi citra yang dipakai untuk dataset dan operasi.

| Parameter | Nilai | Keterangan |
|:--|:--|:--|
| Kamera, SDK | Hikrobot MV-CE050-30UC, MVS SDK | Antarmuka akuisisi kamera MVS SDK |
| Resolusi, *binning* | 1296×972, 2×2 perangkat keras | Medan pandang 100% |
| Format piksel | `BayerGR8` | Fidelitas warna setara `BGR8Packed` (diverifikasi pada Fase 1) |
| Waktu pencahayaan | 8000 µs (8 ms) | Titik kerja hasil *sweep* 2–15 ms |
| *Gain* | 0,0 dB | Dikunci |
| Keseimbangan putih | `Once` | Ditetapkan sekali saat inisialisasi |
| Strategi *grab* | `LatestImagesOnly` (`grab_strategy="latest"`) | Hanya *frame* terbaru yang diproses |
| Penyimpanan preset | *File* konfigurasi kamera dan memori internal `UserSet1` (`UserSetDefault = UserSet1`) | Dipakai identik oleh akuisisi dataset dan operasi |
| Jarak kamera–sabuk | ±78 cm, kamera tegak lurus | Dibuat tetap pada *bracket* |

Waktu pencahayaan 8 ms dipilih dari *sweep* 2 ms hingga 15 ms pada *binning* 2×2 dan *gain* 0 dB: pada rentang 2–10 ms laju *frame* bertahan penuh (±29,6 FPS), sedangkan pada 15 ms laju turun dan sabuk mulai silau. Waktu 8 ms memberikan kecerahan sedang, ketajaman tinggi, saturasi rendah, serta mencegah *motion blur* saat konveyor bergerak. Seluruh sesi akuisisi dataset menggunakan preset yang sama dengan operasi agar distribusi citra latih sama dengan distribusi citra saat sistem berjalan. Pencahayaan area akuisisi dipertahankan tetap dalam satu sesi; kondisi normal menjadi kondisi utama, dengan variasi sedikit redup dan sedikit terang yang masih realistis. Sabuk yang dipakai saat akuisisi sama dengan sabuk operasi.

### 3.2.3 Konvensi Sudut Kompas dan Orientasi Referensi

Orientasi kapasitor dinyatakan sebagai sudut kompas searah jarum jam (CW) terhadap sumbu vertikal citra. Misalkan $\mathbf{u} = (u_x, u_y)$ adalah vektor satuan pada bidang citra yang menunjuk dari pusat massa bodi kapasitor ke arah kaki (*lead*) kapasitor, dengan sumbu $y$ citra positif ke bawah. Sudut orientasi didefinisikan sebagai

$$\theta = \operatorname{atan2}(u_x,\,-u_y) \bmod 360^\circ \qquad (3.1)$$

dengan $\theta$ adalah sudut orientasi (derajat). Orientasi referensi $\theta_{ref}$ (`DEFAULT_SUDUT_REF`) bernilai $0{,}0^\circ$, yaitu kaki kapasitor menghadap ke atas citra. Keadaan ini didefinisikan sebagai orientasi benar (*PASS*) sekaligus target keluaran sistem.

Table: Tabel 3.4 Konvensi sudut kompas CW pada citra.

| Sudut $\theta$ | Arah kaki kapasitor pada citra | Status |
|:-:|:--|:--|
| $0^\circ$ | Atas | Benar (referensi) |
| $90^\circ$ | Kanan | Salah |
| $180^\circ$ | Bawah | Salah |
| $270^\circ$ | Kiri | Salah |
| $45^\circ$, $135^\circ$, $225^\circ$, $315^\circ$ | Diagonal (atas-kanan, bawah-kanan, bawah-kiri, atas-kiri) | Salah |

Orientasi referensi lama (kaki menghadap bawah sebagai referensi) telah digantikan oleh konvensi ini setelah kualifikasi 12 Desember 2026. Seluruh dataset, *file* bobot, dan hasil pengujian pada bab ini mengacu pada konvensi kompas CW dengan $0^\circ$ pada kaki menghadap ke atas.

### 3.2.4 Matriks Variasi dan Distribusi Dataset

Matriks variasi dirancang agar dataset merepresentasikan kondisi operasional dan tidak sekadar banyak secara jumlah. Variasi sudut mencakup pose ortogonal ($0^\circ$, $90^\circ$, $180^\circ$, $270^\circ$) dan pose diagonal ($45^\circ$, $135^\circ$, $225^\circ$, $315^\circ$), dengan contoh variasi orientasi kapasitor ditunjukkan pada Gambar 3.3. Pose diagonal dimasukkan secara khusus karena kualifikasi awal 12 Desember 2026 mengungkap kegagalan deteksi pada seluruh pose diagonal (0 dari 4) pada model sebelumnya. Sudut antara (misalnya $30^\circ$, $60^\circ$, $120^\circ$, $150^\circ$) ditambahkan sebagai variasi pelengkap. Setiap objek fisik diberi kode identitas agar penggunaannya pada *training*, *validation*, dan *testing* dapat ditelusuri.

![Gambar 3.3 Contoh variasi orientasi kapasitor pada akuisisi *dataset*: (a) orientasi 90°, (b) orientasi 0°, dan (c) orientasi 60°.](figures/orig/g3_orig_capacitor_orientations.png){width=10cm}

Table: Tabel 3.5 Variasi parameter dataset.

| Parameter | Variasi yang direncanakan |
|:--|:--|
| Kelas objek | *Elco_Benar*, *Elco_Salah*, *Bukan_Kapasitor*, sabuk kosong (citra negatif) |
| Sudut orientasi | Ortogonal dan diagonal (kelipatan $45^\circ$) serta sudut antara |
| Posisi objek | Kiri, tengah, kanan pada lebar sabuk, termasuk dekat tepi area deteksi |
| Pencahayaan | Normal, sedikit redup, sedikit terang |
| Kondisi objek | Diam dan bergerak mengikuti konveyor |
| Identitas fisik | Beberapa unit kapasitor berbeda ukuran dan warna; kode identitas per unit |
| Benda asing | Antara lain kapasitor film kuning (kelas *Bukan_Kapasitor*) |
| Latar belakang | Sabuk konveyor, termasuk pantulan rel logam di sisi kanan |
| Sumber data | Video atau citra per sesi |

Jumlah citra per kelas dijaga relatif seimbang. Jumlah video, *frame* terpilih, dan anotasi per kelas dicatat pada rekapitulasi dataset.

### 3.2.5 Prosedur Pengambilan Data dan Pengendalian Duplikasi

Data diambil dalam beberapa sesi; setiap sesi mewakili satu kombinasi kelas, sudut, posisi, pencahayaan, dan kondisi gerak. Modul akuisisi dataset menyimpan foto beserta metadata kecerahan dan ketajaman; metadata ini hanya menggambarkan kualitas citra dan tidak menggantikan verifikasi anotasi maupun pembagian dataset.

Video diekstraksi menjadi *frame* pada laju 3–5 *frame* per detik, tergantung kecepatan konveyor dan perubahan posisi objek. Sebagai contoh, video 5 detik pada 5 *frame* per detik menghasilkan sekitar 25 citra terpilih, lebih representatif daripada seluruh 150 *frame* pada 30 FPS yang hampir identik. *Frame* dengan posisi, sudut, pencahayaan, dan latar yang hampir identik tidak seluruhnya dipakai; hanya *frame* yang paling jelas dipertahankan, dan sisanya dipindahkan ke folder data ditolak. Pengendalian duplikasi bertujuan mencegah dataset tampak besar tetapi miskin variasi, serta mencegah hasil evaluasi tampak tinggi karena citra uji sangat mirip dengan citra latih. Seluruh *frame* dari satu video mewarisi identitas sesi yang sama sehingga dapat ditelusuri kembali ke video sumbernya.

### 3.2.6 Kriteria Kelayakan, Penamaan, dan Metadata

Citra hasil ekstraksi dinilai dengan sistem biner (1 = kriteria terpenuhi, 0 = tidak terpenuhi) berdasarkan kriteria pada Tabel 3.6. Satu citra dinyatakan layak bila seluruh kriteria terpenuhi.

Table: Tabel 3.6 Kriteria kelayakan citra dataset.

| No | Parameter | Kriteria layak | Kriteria tidak layak | Tindakan |
|:-:|:--|:--|:--|:--|
| 1 | Blur | Bodi, kaki, dan tanda polaritas terlihat jelas | Batas objek, kaki, atau tanda polaritas tidak dapat dikenali | Hapus dan ambil ulang |
| 2 | Pencahayaan | Bentuk objek dan polaritas terbaca | Objek tertutup pantulan atau terlalu gelap | Ambil ulang dengan pencahayaan stabil |
| 3 | Posisi terhadap ROI | Objek dalam area deteksi dan jangkauan manipulator | Objek di luar ROI | Hapus atau ambil ulang |
| 4 | Objek terpotong | Seluruh bagian penting terlihat | Bodi atau kaki terpotong tepi citra | Hapus dan ambil ulang |
| 5 | Gangguan visual | Gangguan ringan tidak menutupi bentuk utama | Objek tertutup benda lain atau bayangan tajam | Hapus atau ambil ulang |
| 6 | Duplikasi *frame* | Variasi posisi, sudut, atau pencahayaan memadai | Hampir identik dengan citra lain | Simpan satu *frame* terbaik |
| 7 | Metadata | Kelas, sesi, sudut, posisi, pencahayaan lengkap | Kosong atau salah | Perbaiki metadata |
| 8 | Anotasi | Kelas benar, *bounding box* rapat dan sesuai objek | Kelas tertukar atau kotak longgar/memotong | Perbaiki anotasi |

Citra blur ringan dan gangguan ringan yang realistis pada kondisi operasi tetap dipertahankan sebagai variasi. Citra blur berat tidak diperbaiki dengan penajaman digital karena penajaman menghasilkan artefak yang mengubah kondisi asli.

Setiap citra layak diberi nama berdasarkan kelas, identitas objek, sudut, posisi, pencahayaan, nomor sesi, dan nomor *frame*, misalnya `Polar-P01-A090-Tengah-Normal-S01-F001.jpg`. Metadata dicatat dalam *file* CSV yang memuat nama *file*, kelas, identitas objek, sudut, posisi, pencahayaan, jarak kamera, sesi, *frame*, kondisi gerak, status kelayakan, dan kelompok *training*/*validation*/*testing*. Metadata memungkinkan penelusuran kegagalan deteksi terhadap kondisi akuisisi (sudut, posisi, pencahayaan, atau sesi tertentu).

### 3.2.7 Anotasi dan Validasi Anotasi

Anotasi menggunakan *bounding box* sejajar sumbu (*horizontal bounding box*, HBB) dalam format YOLO. Pada perencanaan awal penelitian ini dipertimbangkan *bounding box* berorientasi (*oriented bounding box*, OBB); namun implementasi final memisahkan dua tugas: detektor YOLO26n hanya menentukan lokasi dan kelas melalui HBB, sedangkan sudut kontinu dan polaritas diestimasi secara terpisah dari piksel ROI oleh modul kalkulasi orientasi berbasis PCA (Subbab 3.3.5). Pemisahan ini membuat label anotasi tidak perlu memuat sudut sehingga kesalahan anotasi sudut tidak merambat ke detektor, dan sudut dapat diukur kontinu (resolusi sub-derajat) alih-alih dikuantisasi menjadi kelas.

Setiap kapasitor diberi kotak yang rapat mengikuti bodi dan kaki: tidak terlalu longgar (memasukkan latar yang tidak perlu) dan tidak memotong bagian penting. Penentuan kelas orientasi mengacu pada Tabel 3.4: bila arah kaki sesuai orientasi referensi (kaki menghadap atas, toleransi pada Subbab 3.3.6), kelas *Elco_Benar* diberikan; bila tidak, kelas *Elco_Salah*. Benda asing diberi kelas *Bukan_Kapasitor*. Citra sabuk kosong dipakai sebagai citra negatif tanpa anotasi.

Validasi anotasi dilakukan pada sampel dari setiap kelas dengan membandingkan anotasi terhadap citra asli. Kesalahan yang diperiksa meliputi kelas tertukar, kotak terlalu longgar, kotak memotong objek, anotasi pada citra negatif, dan inkonsistensi polaritas. Citra yang salah dikembalikan ke tahap perbaikan sebelum pembagian dataset.

### 3.2.8 Pembagian Dataset, Pencegahan *Data Leakage*, dan Pengelolaan Versi

Dataset dibagi dengan rasio 80% *training*, 10% *validation*, dan 10% *testing*. Pembagian dilakukan **berdasarkan sesi**, bukan secara acak per *frame*: seluruh *frame* dari satu sesi hanya masuk satu kelompok. Pembagian acak per *frame* menimbulkan *data leakage*, yaitu *frame* yang hampir identik muncul pada *training* dan *testing* sehingga hasil evaluasi tampak tinggi tanpa menunjukkan kemampuan generalisasi. Bila memungkinkan, objek fisik pada *test set* juga dipisahkan dari objek pada *training set*. Distribusi sudut, posisi, dan pencahayaan pada setiap kelas diperiksa agar satu kelas tidak hanya berisi kondisi yang lebih mudah.

Dataset kerja dikelola dalam struktur terpisah dengan pengendalian versi berbasis penomoran (misalnya `Dataset-v1.0`, `v1.1`, `v2.0`) yang dicatat pada rekapitulasi dataset, mencakup pengelompokan terpisah untuk video mentah, *frame* hasil ekstraksi, anotasi format YOLO, *training*, *validation*, *testing*, metadata, dan data ditolak, serta salinan cadangan.

Dataset uji generalisasi dirancang tersendiri menggunakan kapasitor fisik yang tidak pernah muncul pada *training*, dengan variasi ukuran, warna, sudut, posisi, dan pencahayaan dalam batasan penelitian, untuk menguji apakah model mengenali karakteristik kapasitor dan bukan menghafal data latih.

### 3.2.9 Kalibrasi Homografi Piksel ke Milimeter

Konversi koordinat piksel $(u, v)$ menjadi koordinat bidang konveyor $(X, Y)$ dalam milimeter dilakukan di sisi PC oleh modul pemetaan koordinat menggunakan matriks homografi $3\times3$ hasil kalibrasi [37], bukan oleh mikrokontroler:

$$\begin{bmatrix} x' \\ y' \\ w \end{bmatrix} = \mathbf{H} \begin{bmatrix} u \\ v \\ 1 \end{bmatrix}, \qquad X = \frac{x'}{w}, \quad Y = \frac{y'}{w} \qquad (3.2)$$

dengan $\mathbf{H}$ adalah matriks homografi $3\times3$ hasil kalibrasi. Kalibrasi homografi dilakukan melalui pencocokan titik acuan: titik acuan pada bidang sabuk dengan koordinat fisik yang diukur dipasangkan dengan titik piksel pada citra, kemudian $\mathbf{H}$ diestimasi. Kualitas kalibrasi divalidasi menggunakan grid perspektif 25 titik pada bidang $200 \times 120$ mm; *error* reproyeksi dinyatakan sebagai nilai RMS, rata-rata, dan maksimum jarak antara titik terproyeksi dan titik acuan (Subbab 3.7.1, Fase 6). Penggunaan homografi, bukan asumsi kamera tegak lurus ideal, mengoreksi distorsi perspektif residual akibat pemasangan kamera.

## 3.3 Arsitektur *Pipeline* *Machine Vision*

### 3.3.1 Gambaran Umum

*Pipeline* *machine vision* (Gambar 3.4) berjalan di PC dan berurutan sebagai: akuisisi kamera, deteksi YOLO26n, ekstraksi orientasi dan polaritas dari ROI, pelacakan pada konveyor, keputusan QC, konversi koordinat dengan homografi, *queue* FIFO, dan pengiriman *frame* biner ke STM32.

![Gambar 3.4 Arsitektur *pipeline* *machine vision* dari akuisisi kamera hingga pengiriman *frame* ke STM32.](figures/g3_2_vision_pipeline.png){width=14cm}

### 3.3.2 Akuisisi *Frame*

Kamera dioperasikan melalui MVS SDK pada konfigurasi Tabel 3.3. Penangkap *frame* terbaru (`_LatestFrameGrabber`) membuang *frame* lama sehingga latensi tidak terakumulasi saat pemrosesan lebih lambat daripada laju sensor (29,77 FPS pada profil terpasang). *Frame* berwarna `BayerGR8` dikonversi ke BGR untuk pemrosesan.

### 3.3.3 Pelatihan Model

Model deteksi yang dipakai adalah `yolo26n` (varian *nano*), dilatih pada 15 Desember 2026 mengikuti alur pelatihan pada Gambar 3.5. Pelatihan memakai *transfer learning* dari bobot pralatih, optimizer AdamW dengan laju belajar awal `lr0 = 0,001`, peluruhan bobot `5×10⁻⁴`, augmentasi *mosaic* 1,0 dan *mixup* 0,1 dengan `close_mosaic = 10`, *epoch* baku 100 dengan *early stopping* (`patience = 30`), ukuran masukan 640 piksel, dan ukuran *batch* baku 16 pada GPU. Hiperparameter ini dipilih untuk mengurangi *overfitting* pada dataset berukuran terbatas. Evaluasi *offline* dilakukan pada *test split* (Subbab 3.7.1).

![Gambar 3.5 *Flowchart* pelatihan model YOLO26.](figures/orig/g3_orig_yolo26_training.png){width=10cm}

### 3.3.4 Inferensi, Ambang *Confidence*, dan Akselerasi CUDA Graph

Inferensi memakai kelas `_FastYOLODetector` yang menangkap seluruh *forward pass* beserta *preprocess* tensor ke dalam `torch.cuda.CUDAGraph` [50] pada presisi FP32 di GPU NVIDIA GeForce GTX 1660 Ti. Pada Windows (WDDM), mode *eager* PyTorch didominasi *overhead* peluncuran ratusan kernel CUDA kecil; penangkapan graf menghilangkan *overhead* tersebut [50]. Pada pengukuran 100 iterasi per mode, latensi turun dari 56,53 ms (*eager* FP32) menjadi 10,30 ms (rata-rata; P99 12,09 ms), atau percepatan $5{,}49\times$, dengan keluaran bit-identik terhadap `model.predict()` FP32 (selisih kotak 0,000 piksel dan selisih *confidence* 0,000000). Presisi FP16 tidak dipakai karena hanya mempercepat $1{,}06\times$ dan mengubah keluaran.

Table: Tabel 3.7 Parameter deteksi YOLO26n pada operasi.

| Parameter | Nilai | Alasan |
|:--|:--|:--|
| Model | `yolo26n` | Varian terkecil, memenuhi target laju *frame* |
| `imgsz` | 640 | Sama dengan ukuran latih |
| `--conf` | 0,55 | Menekan *blip* *Bukan_Kapasitor* pada sabuk kosong |
| `--iou` | 0,45 | Ambang IoU untuk jalur *non-maximum suppression* |
| Presisi, mesin | FP32, `torch.cuda.CUDAGraph` | Paritas bit-identik dengan mode *eager* |
| Keluaran | Kotak HBB (`xyxy`), kelas, *confidence* | Sudut tidak berasal dari detektor |

Ambang *confidence* dinaikkan dari 0,40 menjadi 0,55 berdasarkan *soak* 300 *frame* pada sabuk kosong: pada 0,40 terdapat 9 dari 300 *frame* (3,0%) dengan *blip* kelas *Bukan_Kapasitor* dengan *confidence* 0,406–0,500 yang berasal dari pantulan rel logam mengilap, tanpa deteksi Elco palsu dan tanpa pemicu *tracker* palsu. Seluruh deteksi kapasitor nyata pada pengujian tersebut dengan *confidence* 76,4% hingga 89,6%, sehingga ambang 0,55 menghilangkan *blip* tanpa mengurangi *recall* kapasitor.

Untuk mencegah deteksi ganda, arsitektur YOLO26 mendukung inferensi *end-to-end* tanpa *non-maximum suppression* (NMS) terpisah. Pada modul deteksi *real-time*, inferensi mengaktifkan `agnostic_nms=True` disertai *overlap suppression* pasca-deteksi (`iou_threshold = 0,45`, `containment_threshold = 0,65`), penyaringan deteksi di luar batas sabuk (`2,4` mm hingga `191,9` mm), verifikasi ulang objek `NON_ELCO` pada area ramai (hingga 2 kali *re-check*), serta *cooldown* pengiriman `NON_ELCO` sebesar 1,05 s agar selaras dengan pulsa `HE2` 1.000 ms pada firmware.

### 3.3.5 Estimasi Orientasi dan Polaritas

Sudut kontinu dan polaritas dihitung dari ROI di dalam kotak HBB, melalui langkah-langkah berikut.

1. **ROI berpadding (`extract_padded_roi`).** ROI diperluas dengan margin minimum `min_pad = 8` piksel (atau rasio terhadap sisi pendek kotak, mana yang lebih besar) sehingga tepi ROI selalu memuat sabuk murni. Langkah ini ditambahkan setelah pengujian fisik mengungkap bahwa pada kotak vertikal ketat (88×291 piksel) bodi gelap menyentuh tiga sisi ROI dan pergeseran kotak sebesar satu piksel dapat membalik polaritas $180^\circ$.
2. **Segmentasi.** Mask latar-beda (`BG_DIFF`) dihitung terhadap warna sabuk di tepi ROI. Mask diterima bila fraksi sentuh tepi `bg_border_frac < 0,72`; bila tidak, digunakan *fallback* ambang Otsu.
3. **Sumbu utama (PCA).** Dari momen pusat mask [38], [48], sudut sumbu utama bodi adalah
$$\varphi = \tfrac{1}{2}\operatorname{atan2}\!\left(2\mu_{11},\ \mu_{20}-\mu_{02}\right) \qquad (3.3)$$
dengan $\mu_{pq}$ adalah momen pusat orde $(p,q)$ dari mask dan $\varphi$ adalah sudut sumbu utama (radian).
4. **Polaritas (`taper_mass`).** Mask dibagi dua pada pusat massa sepanjang sumbu utama; kaki yang tipis menghasilkan massa lebih kecil pada satu ujung. Rasio massa $r_m = m_{\max}/m_{\min}$ antara dua ujung dipakai: bila $r_m \ge 1{,}45$ (bodi lebar dengan kaki tipis), arah kaki ditetapkan dari ujung bermassa lebih kecil dan sudut dihitung melalui Persamaan (3.1); bila $r_m < 1{,}45$ (misalnya ROI sintetis atau kaki terpotong), digunakan isyarat kecerahan sebagai cadangan.
5. **Sudut kompas.** Arah kaki diubah menjadi $\theta$ melalui Persamaan (3.1).

### 3.3.6 *Conveyor Tracker*, Keputusan QC, *XSafetyGuard*, *Queue* FIFO, dan Protokol

Modul pelacak konveyor (*conveyor tracker*) adalah *tracker* sentroid empat arah (`down`, `up`, `right`, `left`) dengan arah aliran baku *atas ke bawah* (`--flow-dir down`, batas korelasi `--corr-timeout 45.0` s). *Tracker* memicu keputusan **satu kali** (*one-shot*) ketika sentroid melintasi garis inspeksi yang tegak lurus arah aliran, dengan mekanisme `untrigger(max_retries=5)` agar objek yang gagal dikirim dapat dicoba ulang tanpa duplikasi. Selain **median sirkular** (`circular_median_deg`) [49] atas riwayat sudut berjendela `--angle-window 5`, *tracker* mencatat riwayat kelas (`class_history`) dengan *majority voting* sehingga *flicker* kelas `NON_ELCO` satu *frame* ditolak sebelum memicu kiriman.

Deviasi $\delta$ dan koreksi CW $\kappa$ terhadap referensi dihitung sebagai

$$\delta = \big((\theta-\theta_{ref}+180^\circ) \bmod 360^\circ\big)-180^\circ,\qquad \kappa = (\theta_{ref}-\theta) \bmod 360^\circ \qquad (3.4)$$

dengan $\delta \in [-180^\circ, 180^\circ)$ adalah deviasi sudut dan $\kappa \in [0^\circ, 360^\circ)$ adalah putaran CW yang diperlukan agar kaki menghadap ke atas. Keputusan QC ditetapkan sebagai berikut:

- $|\delta| < 15^\circ$ (`DEFAULT_PASS_TOLERANCE_DEG`): kelas 1 (*Elco_Benar*, PASS) dengan *deadband* koreksi $\kappa = 0{,}0^\circ$. Secara baku objek ini **dilewatkan tanpa `PICK`** (`PASS_SKIP_PICK`); opsi `--pick-pass` mengaktifkan pengambilan ke bin PASS.
- $|\delta| \ge 15^\circ$: kelas 2 (*Elco_Salah*), `PICK_REORIENT` dengan koreksi $\kappa$.
- Kelas detektor *Bukan_Kapasitor*: kelas 0 (`NON_ELCO`), diproses firmware sebagai *pass-through* pulsa `HE2` 1.000 ms tanpa gerak sumbu dan tanpa vakum (diarahkan PLC ke Silinder A `Y001`).

Sebelum perintah `PICK` dikirim, koordinat $X$ diperiksa oleh *safety guard* sisi *host* (`XSafetyGuard`) yang bersifat *fail-closed* (menolak pengiriman, tidak pernah melakukan *clamping*). Mekanisme ini mengambil irisan (*intersection*) antara zona aman sabuk $[x_{\text{sabuk,min}} + 5{,}0,\; x_{\text{sabuk,maks}} - 5{,}0]$ mm dan *soft limit* mesin $[10{,}0,\; 213{,}5]$ mm, menghasilkan rentang kerja efektif baku $[10{,}0,\; 186{,}9]$ mm. Untuk mempermudah re-kalibrasi lapangan, tersedia prosedur kalibrasi homografi satu langkah bergrid $160 \times 100$ mm (pola cetak skala 1:1 ukuran A4 dengan penangkapan dua titik tepi sabuk) yang sekaligus merekam metadata batas sabuk; matriks kalibrasi yang tersimpan saat ini masih berasal dari grid $200 \times 140$ mm (*error* RMS `0,1156` mm) dengan metadata lebar sabuk `190,0` mm (terukur `189,47` mm, rentang `2,4`–`191,9` mm), sedangkan hasil re-kalibrasi fisik grid $160 \times 100$ mm berstatus `[TBD]`.

Perintah yang memerlukan manipulator dimasukkan ke *queue* FIFO *host* (kapasitas maksimum 16 perintah), dibersihkan otomatis bila STM32 melaporkan `FAULT`, `HOMING`, atau `R_NEUTRAL_REQUIRED`, dan dikirim **satu per satu** melalui modul penerima diagnostik serial yang diamankan dengan *thread lock* serta penutupan I/O serial secara deterministik. Nilai $\kappa$ dikuantisasi dalam satuan $0{,}1^\circ$ dan dilipat ke rentang $\pm180^\circ$ pada batas protokol (koreksi lebih dari $180^\circ$ dikirim sebagai nilai negatif ekuivalennya; tepat $180^\circ$ dipertahankan positif).

Table: Tabel 3.8 Parameter *tracker*, QC, dan protokol UART *host* ke STM32.

| Parameter | Nilai |
|:--|:--|
| Arah aliran baku | Kiri ke kanan (`--flow-dir right`) |
| Jendela median sirkular | 5 *frame* (`--angle-window 5`) |
| Toleransi PASS | $15{,}0^\circ$ (`DEFAULT_PASS_TOLERANCE_DEG`) |
| *Queue* FIFO *host* | `maxlen = 16` |
| Pengiriman | Satu `PICK` pada satu waktu, hanya saat `READY` |
| *Frame* | 18 byte, header `0xAA 0x55`, CRC16-CCITT, 115200 8N1 |
| Perintah | `PICK`, `STATUS`, `ABORT`, `HOME` |
| Balasan | *Frame* biner berawalan `D3 7E` |
| Isi `PICK` | ID objek (modulo 65.536), kelas final (0/1/2), $X$ dan $Y$ (mm), sudut ($0{,}1^\circ$), koreksi ($0{,}1^\circ$) |
| Kuantisasi | $0{,}1$ mm dan $0{,}1^\circ$ (*error* kuantisasi maksimum $0{,}05$) |

Nilai *confidence* deteksi tidak termasuk dalam isi *frame*; *confidence* hanya dipakai pada sisi *host*. Koordinat $Y$ pada *frame* adalah posisi longitudinal pada konveyor dan bukan sumbu gerak manipulator, sebab manipulator hanya memiliki sumbu X, Z, dan R; posisi longitudinal diatur melalui pengindeksan konveyor oleh PLC (Subbab 3.6.2). Nilai *confidence*, ID, dan kelas dicatat pada log sesi untuk analisis.

## 3.4 Perancangan Elektrikal (SKR Octopus Pro V1.1)

### 3.4.1 Arsitektur Elektrikal

Pengendali gerak adalah papan BIGTREETECH SKR Octopus Pro V1.1 [36] bermikrokontroler STM32H723ZET6 (inti Cortex-M7, 400 MHz; Flash aplikasi 384 KB dan `CAL_FLASH` 128 KB; RAM 128 KB DTCM dan 320 KB D1) [9], [35]. Papan NUCLEO-F446RE yang digunakan pada tahap perencanaan awal telah diarsipkan; Nucleo hanya dapat dipakai sebagai probe SWD J-Link OB eksternal untuk pemrograman dan RTT. Papan ini menyediakan soket driver, konektor motor, konektor sensor, dan keluaran MOSFET daya, sehingga pengabelan SPI ke driver dilakukan di dalam papan dan tidak memerlukan kabel SPI antarmodul. Gambar 3.6 merangkum interkoneksi antar-perangkat.

![Gambar 3.6 Arsitektur elektrikal sistem: STM32H723 pada SKR Octopus Pro V1.1 dengan *driver* TMC2240, *encoder* AS5600, sensor, relai terisolasi ke PLC, dan tautan serial ke PC.](figures/g3_3_electrical.png){width=14cm}

Catu daya sistem adalah 24 V DC yang masuk melalui `MAIN POWER` pada papan SKR (batas masukan papan 28 V). Pemilih suplai motor untuk setiap soket driver yang dipakai ditetapkan pada `MAIN POWER`; rel `MOTOR_POWER` terpisah tidak digunakan. Driver tidak boleh disuplai dari dua sumber sekaligus. Catu daya dirujuk pada model visual LRS-350-24; peringkat unit fisik terpasang diverifikasi pada saat komisioning. Referensi 0 V catu daya, papan SKR, sensor, dan sisi pemicu relai dihubungkan pada satu referensi bersama (*common*), sedangkan domain lapangan PLC dipisahkan melalui relai (Subbab 3.4.5). Rel logika 3,3 V untuk *encoder* disuplai dari regulator papan.

### 3.4.2 Driver Motor TMC2240 (SPI1)

Tiga *driver* TMC2240 modul BTT/MKS dipasang pada soket driver papan dan dikonfigurasi pada mode SPI melalui jumper di bawah soket. Ketiga driver berbagi satu bus `SPI1` (Tabel 3.9) dengan *chip-select* terpisah. Laju SPI 3,125 MHz berada di bawah batas 10 MHz pada lembar data TMC2240.

Table: Tabel 3.9 Konfigurasi bus `SPI1` ke *driver* TMC2240.

| Sinyal | Pin STM32 | Keterangan |
|:--|:-:|:--|
| SCK | PA5 | Bus bersama tiga driver |
| MISO | PA6 | Bus bersama tiga driver |
| MOSI | PA7 | Bus bersama tiga driver |
| Mode, laju | Mode 3, 3,125 MHz | Di bawah batas 10 MHz |
| CS | Per sumbu (Tabel 3.10) | Aktif-rendah, dijaga HIGH saat *boot* |

Table: Tabel 3.10 Pemetaan driver, soket, dan pin tiap sumbu. Indeks firmware berbeda dari nomor soket fisik.

| Sumbu | Motor | Soket | Indeks firmware / *timer* | STEP | DIR | ENN (aktif-rendah) | CS | DIAG |
|:--|:--|:--|:-:|:-:|:-:|:-:|:-:|:--|
| X | NEMA 17 6627T91 | `MOTOR0` | 1 / `TIM5` | PF13 | PF12 | PF14 | PC4 | PG6 (`STOP0`) |
| Z | NEMA 17 6627T92 | `MOTOR1` | 0 / `TIM2` | PG0 | PG1 | PF15 | PD11 | PG9 (`STOP1`) |
| R ($\theta$) | NEMA 11 28×28×34 mm | `MOTOR2_1` | 2 / `TIM23` | PF11 | PG3 | PG5 | PC6 | PG10 (`STOP2`) |

Pin kontrol motor tersebar pada port C, D, F, dan G. Pin `ENN` bersifat aktif-rendah dan dikendalikan oleh perangkat lunak: pada saat *boot* ketiga driver dalam keadaan nonaktif (`ENN` HIGH dan CS HIGH), driver diaktifkan oleh firmware setelah inisialisasi, dan driver dinonaktifkan kembali pada penanganan kegagalan (`Error_Handler`/`fault_safe_shutdown`). Rancangan awal yang mengikat `EN` ke GND (driver selalu aktif) tidak dipakai. Motor R adalah NEMA 11 sumbu rotasi *open-loop* tanpa *encoder*; sumbu ini bukan servo PWM.

### 3.4.3 *Encoder* Magnetik AS5600

Dua *encoder* AS5600 (12-bit, 4096 hitungan per putaran, alamat I²C 7-bit `0x36`) dipakai untuk sumbu X dan Z. Karena alamat tetap, kedua modul ditempatkan pada dua periferal I²C perangkat keras yang berbeda (Tabel 3.11).

Table: Tabel 3.11 Pemetaan *encoder* AS5600 pada konektor SKR Octopus Pro V1.1.

| Sumbu | Periferal | SCL | SDA | Konektor | Suplai | Keterangan |
|:--|:-:|:-:|:-:|:-:|:--|:--|
| X | `I2C1` (AF4) | PB8 | PB9 | `J73` (pin 3 dan 4; pin 1 dan 2 suplai/GND) | 3,3 V dan GND pada `J73` | *Pull-up* bawaan papan 4,7 kΩ (R164, R165) ke 3,3 V |
| Z | `I2C4` (AF6) | PB6 | PB7 | `J43` (SCL pin 3, SDA pin 1) | 3,3 V dari `J35` pin 3; GND dari `J43` pin 2/5 atau `J35` pin 2 | Mengandalkan *pull-up* 3,3 V pada modul; pin 4 `J43` (5 V) dikosongkan |

Pin `DIR` AS5600 dikunci ke GND pada modul (arah CW menaikkan `RAW ANGLE` dipandang dari atas IC); pin `OUT` dan `PGO` tidak dihubungkan. Tanda arah per sumbu ditangani firmware melalui `enc_sign` dan rasio terkalibrasi. Resolusi linear *encoder* adalah $40/4096 = 9{,}77$ µm per hitungan (sumbu X, sabuk GT2 40 mm per putaran) dan $8/4096 = 1{,}95$ µm per hitungan (sumbu Z, ulir T8×8). *Encoder* membentuk lingkar umpan balik pengawasan (*monitored open-loop* / *supervisory feedback*), bukan pengendali posisi kontinu: pergerakan dibangkitkan secara *open-loop* melalui STEP/DIR tanpa koreksi langkah aktif, sedangkan fungsi `follow_check()` membandingkan penyimpangan *encoder* terhadap pulsa yang dikeluarkan:

$$e = \Delta c - s\,\Delta n\, c_{ps}, \qquad |e| \le e_{f}\,c_{ps} + |v|\,c_{ps}\,t_{lag} \qquad (3.5)$$

dengan $\Delta c$ adalah perubahan hitungan *encoder* sejak referensi, $s=\pm1$ adalah tanda arah (`enc_sign`), $\Delta n$ adalah perubahan jumlah mikrolangkah terbangkit, $c_{ps}$ adalah hitungan *encoder* per mikrolangkah ($4096/25.600 = 0{,}16$), $e_f$ adalah batas *error* pengikutan statik (langkah), $v$ adalah kecepatan pembangkit langkah (langkah/s), dan $t_{lag}$ adalah jumlah latensi sampling dan toleransinya. Bila $|e|$ melampaui batas selama `FOLLOW_HITS` (3) pembacaan berturut-turut, `axis_stop_unsafe()` menghentikan pembangkit langkah (`stepgen_halt`), menonaktifkan *driver* (`ENN` HIGH), membatalkan status *homed*/kalibrasi, dan mengunci *fault* *step loss* (`fault_latched = true`) agar sekuenser masuk ke keadaan `FAULT` (henti pengaman, bukan koreksi posisi). Pemeriksaan hanya aktif setelah sumbu *homed* dan kalibrasi *encoder* valid. Penjadwalan: sampling *encoder* di *foreground* periodik 2 ms, pemeriksaan kesehatan 100 ms, dan data dianggap basi setelah 50 ms.

Nonlinearitas AS5600 dikoreksi dengan tabel pencarian (*lookup table*, LUT) harmonik per sumbu yang disimpan pada Sektor 3 Flash (`CAL_FLASH`, dilindungi CRC) dan diterapkan pada hitungan mentah sebelum pelacakan (`as5600_lut_apply`). Prosedur kalibrasi pada Subbab 3.7.2.

### 3.4.4 Antarmuka Host dan Debug

PC berkomunikasi dengan STM32 melalui salah satu dari dua transport pada *frame* yang sama (Tabel 3.8). Penerima `USART2` memakai interupsi RXNE ke *buffer* melingkar 256 byte; DMA tidak digunakan pada jalur ini (DMA1 Stream0/1 hanya dipakai pada profil `motion_diagnostics`). Pemrograman dan telemetri memakai SWD dengan SEGGER RTT [40].

Table: Tabel 3.12 Antarmuka host dan debug.

| Fungsi | Periferal / pin | Konektor | Parameter |
|:--|:--|:--|:--|
| UART host (baku) | `USART2`: PD5 (TX), PD6 (RX) | `J26` pin 8 dan 10 | 115200 8N1; silang TX/RX dan GND; pin 5 V tidak dihubungkan |
| USB-C CDC | `USB_OTG_HS` (TinyUSB): PA11 (D−), PA12 (D+) | USB-C papan | *Virtual COM*; jumper `J68` terpasang untuk daya USB saat *bench* dan dilepas saat 24 V |
| SWD dan RTT | PA13 (SWDIO), PA14 (SWCLK), `NRST` | `J72` (SWD, 5 pin) | SEGGER J-Link atau probe-rs; RTT melalui SWDIO/SWCLK; SWO tidak tersedia |
| LED status | `LD2`: PD15 | Indikator papan | *Heartbeat*; PA13 sengaja dibebaskan untuk SWD |

RTT kanal 1 dikonfigurasi 32 KB pada mode `SEGGER_RTT_MODE_NO_BLOCK_SKIP` untuk telemetri 500 Hz tanpa memblokir *loop* gerak. Soket `MOTOR7` tidak boleh dipasangi driver selama SWD dipakai karena PA14 juga menggerakkan DIR driver 7.

### 3.4.5 *Handshake* Diskret PLC, Sensor, dan Batas Isolasi

Sinkronisasi dengan PLC Panasonic FP0H-C32T dilakukan melalui sinyal diskret. Arah STM32 ke PLC menggunakan modul relai 4 kanal 24 V yang dipicu aktif-LOW (jumper H/L pada posisi L) dari terminal negatif keluaran MOSFET `J64` `HE0` sampai `HE3`. Terminal `+` tiap kanal terpasang permanen ke `V_FUSED` (24 V `MAIN POWER`), sehingga bahaya *back-feed* jumper `J58`–`J61` pada keluaran `FAN0`–`FAN3` tidak ada. Hanya terminal `HE−` yang disambung ke `IN1`–`IN4`; terminal `HE+` dan kontak NC relai dibiarkan kosong. Resistor *pull-down* 10 kΩ pada masukan *gate* MOSFET menjamin keadaan awal OFF saat *boot*. Keluaran GPIO HIGH menyalakan MOSFET sehingga masukan relai ditarik rendah (relai aktif).

Table: Tabel 3.13 Fungsi saluran diskret SKR dan PLC Panasonic FP0H-C32T.

| Saluran | Fungsi | Pin / konektor | Terhubung ke (`FP0H-C32T`) | Status firmware |
|:--|:--|:--|:--|:--|
| CH1 | Klasifikasi Kapasitor (`I_Cap`) | PA0, `J64` `HE0−` | Masukan PLC `X0` | Aktif; pulsa 1 s saat `PICK` valid |
| CH2 | Permintaan vakum (`I_Vac`) | PA3, `J64` `HE1−` | Masukan PLC `X4` → `Y000` | Aktif; batas ON keras 15 s |
| CH3 | Klasifikasi Non-Kapasitor (`I_NonCap`) | PB0, `J64` `HE2−` | Masukan PLC `X2` | Aktif; pulsa 1 s untuk Silinder A |
| CH4 | *Ready* / Safe-Z (`I_MCU_Rdy`) | PB11, `J64` `HE3−` | Masukan PLC `X3` | Aktif (`XZ_BOARD_PLC_READY_ON_HE3=1`) |
| Pemicu PLC | Objek siap dikoreksi (kontak kering) | PG11, `J33` (`STOP3`) pin 3 | Relai panel (COM pada pin 2, NO pada pin 3) dari keluaran PLC `Y004` (`O_PG11`) | Aktif-LOW, *debounce* 8 ms |
| *E-Stop* firmware (tidak terpasang) | – | PG15, `J34` (`STOP7`) | Tidak terpasang pada *rig* saat ini | `B1_EXTI_IRQn` dinonaktifkan pada `fw_app_init`, `estop_input=false`; pemutusan darurat memakai sakelar daya utama fisik |
| Batas bawah Z | Sensor induktif `LJ12A3` NPN NO | PC5, `J40` (`PROBE`) | Sensor pada kolom Z (suplai 12 V via `J38`, `J84` terpasang) | Aktif-LOW melalui optokopler `EL357C` (U16) dan `R51` 100 kΩ; *debounce* 2 *tick* ($\approx 2$ ms), memblokir gerak turun Z |

Arah PLC ke STM32 memakai kontak kering relai panel yang diisolasi dari 24 V dan tegangan jala: kontak COM dihubungkan ke GND (`J33` pin 2) dan NO ke `PG11` (`J33` pin 3), sedangkan pin 5 V (`J33` pin 1) tidak dipakai. Masukan `STOP3` memiliki *pull-up* 10 kΩ (R27) ke 3,3 V dan filter RC 100 Ω/0,1 µF (R31/C15); tegangan 5 V atau 24 V tidak boleh dialirkan ke `PG11`. Relai terbuka menghasilkan `PG11` HIGH (idle); relai tertutup menghasilkan LOW (aktif). Jumper `J19` (`DIAG3`) dilepas dan soket `MOTOR3` dikosongkan. Sensor induktif Z memakai `R46` (1 kΩ, 0,6 W) dan optokopler `EL357C` pada papan; sensor mendeteksi sisi blok Z yang bergerak melalui dudukan tetap `Z-Limit`.

Pada *rig* saat ini, tombol *E-Stop* perangkat keras pada `PG15` (`J34`/`STOP7`) **tidak terpasang**, sehingga `fw_app_init` menonaktifkan interupsi `B1_EXTI_IRQn` dan `tick_service` memasok `estop_input = false`. Keterbatasan perangkat keras ini dicatat secara terbuka: pemutusan darurat sistem dilakukan melalui sakelar daya utama fisik, sedangkan penghentian lunak melalui perintah UART `ABORT`. Perintah vakum pada `PA3` adalah **permintaan** yang diteruskan PLC FP0H-C32T secara langsung dari `X4` ke keluaran katup solenoid `Y000` (`O_Vac`), sehingga katup solenoid tidak pernah disambung langsung ke keluaran `HE`/`FAN` papan SKR.

Table: Tabel 3.14 Batas isolasi galvanik dan domain referensi.

| Batas | Sisi A | Sisi B | Mekanisme |
|:--|:--|:--|:--|
| STM32 ke PLC | Referensi 0 V SKR dan DC− modul relai | Domain lapangan PLC (`COM` masukan FP0H = +24 V lapangan) | Kontak relai 4 kanal (`COM1`–`COM4` ke 0 V lapangan, `NO1`–`NO4` menenggelamkan masukan `X0`/`X4`/`X2`/`X3`) |
| PLC ke STM32 | Keluaran PLC `Y004` (`O_PG11`) dan kumparan relai panel | `PG11` (3,3 V) | Kontak kering COM/NO relai panel; tanpa tegangan lapangan pada `J33` |
| Sensor Z ke STM32 | Sensor `LJ12A3` NPN NO 12 V (`J38`, `J84` terpasang) | `PC5` (3,3 V) | Optokopler `EL357C` (U16) pada papan |
| Keselamatan | Sakelar daya utama fisik (memutus suplai sistem) | Perintah lunak `ABORT` (`PG15` tidak terpasang) | Pemutusan daya utama terpisah; *E-Stop* perangkat keras belum terpasang |

## 3.5 Perancangan Mekanikal dan Redesain CAD (Desain Final 36T:36T)

### 3.5.1 Konsep Struktur dan Transmisi

Manipulator dirancang bertipe T (*T-gantry*). Kolom sumbu Z menggunakan profil aluminium 4040 sepanjang 450 mm sebagai rangka dan penopang utama; lengan sumbu X (*boom*) adalah profil V-slot 2020 sepanjang 300 mm yang ditumpu pada satu ujung (kantilever) pada kolom Z melalui dua siku aluminium 90°. Rakitan acuan yang digunakan adalah model CAD terpadu desain final dengan kepala `X_Carriage_Optimal`, sedangkan model rakitan antara sebelum integrasi kepala baru tidak digunakan sebagai acuan. Konfigurasi kinematika tiga sumbu ($X$, $Z$, dan $R$), jalur transmisi sabuk GT2 dan ulir T8×8, rincian rakitan kepala `X_Carriage_Optimal` dengan roda gigi lurus 36T:36T, serta ujung vakum ditunjukkan pada Gambar 3.8; perbandingan visual rakitan penuh sebelum (*Prior*) dan sesudah (*After*) redesain disajikan pada Bab IV (Gambar 4.22).

![Gambar 3.8 Konfigurasi mekanikal dan sumbu kinematika manipulator XZ + R desain final: sumbu translasi X (sabuk GT2) dan Z (ulir T8×8), inset kepala `X_Carriage_Optimal` roda gigi lurus 36T:36T (rasio 1:1) dengan ujung vakum, serta ringkasan spesifikasi sumbu.](figures/g3_4_kinematics_axes.png){width=14cm}

Pada tingkat sel perakitan lengkap, model CAD memadukan rangka konveyor, *gantry* kamera, manipulator XZ + R, dua stasiun silinder pneumatik sortasi (*bore* 20 mm, *stroke* 180 mm, *pusher paddle* 45 mm; Silinder A `Y001` non-kapasitor pada $X = -850$ mm dan Silinder B `Y002` kapasitor pada $X = -1.010$ mm; referensi katalog spesifik `[TBD]`), serta dua *sorting bin* berdinding penuh berukuran $108 \times 150$ mm dengan tebal dinding 4 mm (`Bin A` untuk objek non-kapasitor dan `Bin B` untuk kapasitor tersortasi), sebagaimana ditunjukkan pada Gambar 3.9.

![Gambar 3.9 Model CAD rakitan sistem lengkap: *gantry* kamera, sabuk konveyor, manipulator XZ + R, dua silinder pneumatik sortasi (*stroke* 180 mm, `Y001`/`Y002`), dan dua *sorting bin* berdinding penuh.](figures/g3_full_system_cad.png){width=13.5cm}

Table: Tabel 3.15 Komponen struktur dan transmisi terpasang.

| Subsistem | Komponen | Spesifikasi |
|:--|:--|:--|
| Kolom Z | Profil 4040 | 450 mm; empat *tap* M6 pola 30×30 mm |
| Boom X | Profil V-slot 2020 | 300 mm; dua siku aluminium 90° |
| Pemandu Z | Rel `HGR15` dan blok `HGH15` | Pola baut blok 26×26 mm |
| Pemandu X | Rel `MGN12` 300 mm dan blok `MGN12H` | Blok 45,4×27×10 mm; pola M3 20×20 mm (`MGN12C` hanya arsip) |
| Transmisi Z | Ulir T8×8 dan tumpuan KFL08 | Ø8×300 mm, *pitch* 2 mm, empat *start*, *lead* 8 mm/putaran; mur flens kuningan dibalik; KFL08 Ø8, jarak lubang 36 mm (komponen beli, tidak didesain ulang) |
| Transmisi X | Sabuk GT2, *pulley* utama dan *idler* 20T | Lebar 6 mm, *pitch* 2 mm, 40 mm/putaran; langkah penegang 10 mm; ujung sabuk dijepit `Yoke`–`Rack` sepanjang tujuh *pitch* per ujung |
| Rotasi R | NEMA 11 dan roda gigi lurus 36T:36T | Modul 1, jarak pusat 36 mm, rasio 1:1; bantalan 6804-2RS (20×32×7 mm) × 2; poros motor Ø5×15 mm |
| Vakum | Fitting `MPCF 06-01` (G1/8), cangkir FESTO `VASB-15-1/8-PUR-B` (1395671), selang PU Ø6 mm OD | Cangkir Ø15 mm; selang berbentuk *loop* untuk rotasi $\pm180^\circ$ |
| Batas Z | Sensor induktif LJ12A3 pada dudukan `Z-Limit` | Dua sekrup M5×35, jarak vertikal 32 mm, celah lateral nominal 2 mm, indeks nominal Z −35 mm; titik picu aktual diverifikasi |

Pada rancangan awal, pemandu dan mekanisme rotasi didasarkan pada blok `MGN15` dan servo mikro MG90S/SG90; komponen tersebut tidak digunakan pada rakitan desain final dan tidak menjadi dasar perhitungan pada bab ini. Perubahan blok X dari `MGN12C` menjadi `MGN12H` mengubah pola baut dan diakomodasi pada `Bridge`.

Boom sumbu X ditumpu kantilever sehingga ujung bebasnya mengalami defleksi. Sebagai estimasi awal pada tahap perancangan, defleksi ujung kantilever dengan beban ujung $F$ dihitung sebagai

$$\delta = \frac{F L^{3}}{3 E I} \qquad (3.6)$$

dengan $\delta$ adalah defleksi ujung (m), $F$ adalah gaya beban ujung (N), $L$ adalah panjang bebas (m), $E$ adalah modulus Young aluminium ekstrusi (sekitar 69 GPa), dan $I$ adalah momen inersia area penampang (m⁴). Persamaan ini hanya dipakai sebagai estimasi orde-besaran dengan $I$ yang diambil langsung dari penampang geometri CAD profil V-slot 2020 terpasang ($I_{xx} = 7.084{,}1\text{ mm}^4$, luas $170{,}71\text{ mm}^2$); profil V-slot tidak disamakan dengan tabung persegi berdinding 1,5 mm. Untuk memverifikasi estimasi analitik tersebut pada geometri V-slot sebenarnya, dilakukan simulasi FEA statik CalculiX 2.23 ber-elemen tetrahedral kuadratik lurus-sisi C3D10 (`163.889` elemen halus, selisih volume $0{,}068\%$, perubahan penghalusan perpindahan $\varepsilon_{\text{disp}} = 0{,}08\%$ terhadap mesh kasar `106.051` elemen). Hasil perbandingan kurva analitik dan titik FEA disajikan pada Gambar 3.10: pada beban operasi Tabel 3.18 ($F = 6{,}87\text{ N}$ dari massa kereta $0{,}67\text{ kg}$ dengan percepatan vertikal efektif $10{,}257\text{ m/s}^2$) di batas *soft limit* terjauh ($L = 213{,}9\text{ mm}$), defleksi vertikal FEA hanya $0{,}048\text{ mm}$ dengan tegangan puncak von Mises $3{,}44\text{ MPa}$ ($SF = 42{,}2$ terhadap luluh Al 6063-T5 $145\text{ MPa}$), dan pada ujung bebas penuh ($L = 300\text{ mm}$) sebesar $0{,}127\text{ mm}$ ($SF = 31{,}2$). Penggunaan pemandu linear meningkatkan kekakuan tetapi tidak meniadakan deformasi, sehingga klaim kekakuan mutlak tidak digunakan.

![Gambar 3.10 Perbandingan defleksi kantilever profil aluminium V-slot 2020 antara analitik Euler-Bernoulli ($I_{xx} = 7.084{,}1\text{ mm}^4$) dan verifikasi FEA CalculiX 2.23 C3D10 (`163.889` elemen) beserta titik kerja Tabel 3.18.](figures/g3_5_boom2020_deflection_fea.png){width=13.5cm}

### 3.5.2 Kinematika dan Konversi Langkah

Resolusi perintah ditentukan oleh 200 langkah penuh per putaran dan mikrostep 128 pada TMC2240, yaitu $200 \times 128 = 25.600$ mikrolangkah per putaran motor. Konstanta konfigurasi firmware dan batas gerak disajikan pada Tabel 3.16.

Table: Tabel 3.16 Kinematika, bentang gerak, dan parameter gerak baku tiap sumbu.

| Parameter | X | Z | R ($\theta$) |
|:--|:--|:--|:--|
| Transmisi | GT2, 20T, 40 mm/putaran | T8×8, 8 mm/putaran | Roda gigi 36T:36T, rasio 1:1 |
| Mikrolangkah per satuan | 640 µlangkah/mm | 3.200 µlangkah/mm | 71,11 µlangkah/° ($64/9$ per $0{,}1^\circ$) |
| Resolusi perintah satu mikrolangkah | 1,5625 µm | 0,3125 µm | $0{,}01406^\circ$ |
| Resolusi *encoder* (satu hitungan) | 9,77 µm | 1,95 µm | Tidak ada (*open-loop*) |
| Bentang mekanis terukur (uji 2026-12-10, 3 siklus) | 224,01 mm | 93,65 mm (sebelum sensor `PC5` diturunkan) | Kontinu $\pm180^\circ$ |
| Konstanta firmware terbaru | 223,5 mm | 144,6 mm (henti atas hingga sensor `PC5`) | — |
| *Soft limit* baku firmware | 10,0 sampai 213,5 mm | 5,0 sampai 143,6 mm | — |
| Kecepatan, percepatan baku | 100 mm/s, 1.000 mm/s² | 15 mm/s, 150 mm/s² | 360°/s, 1.200°/s², $V_{min}$ 15°/s |
| Motor | NEMA 17 6627T91 | NEMA 17 6627T92 | NEMA 11 28×28×34 mm, arus 1.000 mA |

Koordinat dalam firmware dinyatakan dalam satuan $0{,}1$ mm dan $0{,}1^\circ$ dari titik asal *homing*; sumbu Z bertambah ke bawah (sakelar *home* Z di bagian atas). Konversi ke mikrolangkah adalah

$$N_X = 64\,x_{0{,}1\text{mm}},\qquad N_Z = 320\,z_{0{,}1\text{mm}},\qquad N_R = \operatorname{round}\!\left(\tfrac{64}{9}\,\kappa_{0{,}1^\circ}\right) \qquad (3.7)$$

dengan $x_{0{,}1\text{mm}}$ dan $z_{0{,}1\text{mm}}$ adalah posisi dalam satuan 0,1 mm, $\kappa_{0{,}1^\circ}$ adalah koreksi sudut dalam satuan 0,1°, dan $N$ adalah jumlah mikrolangkah. Contoh: koreksi $90^\circ$ setara 6.400 mikrolangkah dan $180^\circ$ setara 12.800 mikrolangkah. Resolusi perintah ini tidak sama dengan akurasi posisi. Rasio transmisi sumbu R pada perangkat desain final tetap 1:1 dengan pasangan roda gigi lurus 36T:36T. Hubungan ekspektasi *count* *encoder* AS5600 terhadap jumlah pulsa *step* pada skala *microstepping* ($M = 16$ pada profil diagnostik RTT hingga $M = 128$ pada firmware desain final `xz_firmware`) ditunjukkan pada Gambar 3.11, sedangkan pemetaan posisi linear multi-putaran sumbu Z dan X beserta data RTT Fase A2 disajikan pada Gambar 3.12.

![Gambar 3.11 Hubungan pulsa *step* terhadap ekspektasi *count* *encoder* AS5600 pada skala *microstepping* $M = 16$ hingga $M = 128$ (desain final: 25.600 µstep = 4.096 *count*).](figures/g3_8_encoder_vs_steps_m128.png){width=13cm}

![Gambar 3.12 Pemetaan posisi linear sumbu Z (ulir T8×8, 1,95 µm/*count*) dan sumbu X (sabuk GT2 20T, 9,77 µm/*count*) terhadap *count* multi-putaran AS5600 beserta data RTT Fase A2.](figures/g3_9_axis_position_mapping.png){width=14cm}

### 3.5.3 Inventaris Bagian Cetak 3D Desain Final (16 Bagian)

Set komponen cetak 3D desain final terdiri atas 16 bagian terfabrikasi, satu unit per rancangan: 9 bagian rangka dan 7 bagian kepala `X_Carriage_Optimal` varian `ratio_1_to_1` (36T:36T). Lima bagian referensi bersama, *enclosure*, model pengabelan, dan komponen beli (COTS) tidak dihitung. Geometri CAD dibangkitkan secara parametrik menggunakan Python/build123d. Massa pada Tabel 3.17 adalah massa padat-ekuivalen PLA+ (bukan taksiran *slicer*, massa bergerak, maupun massa mesin utuh).

Table: Tabel 3.17 Daftar 16 bagian cetak desain final, fungsi, dan massa padat-ekuivalen PLA+.

| No | Kelompok | Bagian | Fungsi | Massa (g) |
|:-:|:--|:--|:--|--:|
| 1 | Rangka | `ZGantry` | Rangka penghubung kolom Z dan boom | 27,74 |
| 2 | Rangka | `Z-StepperMount` | Dudukan motor Z | 54,58 |
| 3 | Rangka | `ZaxisTopMount` | Dudukan atas ulir Z (KFL08) | 37,20 |
| 4 | Rangka | `X-StepperMount` | Dudukan motor X | 17,86 |
| 5 | Rangka | `X-Idler-Housing` | Rumah *idler* sabuk X | 23,40 |
| 6 | Rangka | `X-Idler-Slider` | Penggeser penegang sabuk X | 7,60 |
| 7 | Rangka | `Encoder-Housing-x` | Rumah *encoder* X | 17,12 |
| 8 | Rangka | `Encoder-Housing-z` | Rumah *encoder* Z | 17,17 |
| 9 | Rangka | `Z-Limit` | Dudukan sensor induktif batas Z | 26,11 |
| 10 | Kepala | `Bridge` | Badan kereta, tumpuan MGN12H dan bantalan 6804 | 23,08 |
| 11 | Kepala | `Yoke` | Penjepit sabuk dan jangkar selang | 13,69 |
| 12 | Kepala | `Rack` | Penjepit gigi sabuk GT2 (insert M3) | 2,25 |
| 13 | Kepala | `Keeper` | Penahan bantalan | 1,69 |
| 14 | Kepala | `Collet` | Penjepit poros spindel | 3,29 |
| 15 | Kepala | `Wheel` (36T) | Roda gigi spindel, dudukan fitting | 9,77 |
| 16 | Kepala | `Pinion` (36T) | Roda gigi motor | 4,09 |
| | | **Total 16 bagian** | | **286,63** |

Massa tujuh bagian kepala adalah 57,85 g dan sembilan bagian rangka 228,78 g. Kepala memerlukan 17 sekrup (5×M3×8, 2×M3×10 kepala tombol, 6×M3×12, 4×M2,5×8), tujuh *insert* kuningan M3 (tiga pada `Bridge`, empat pada `Rack`), dan dua mur M3. Delapan fungsi yang berpasangan antara kondisi *Prior* dan *After* bermassa 171,60 g menjadi 210,69 g (+22,8%); tujuh fungsi tambahan (`X-Idler-Housing`, `X-Idler-Slider`, `Z-Limit`, `Wheel`, `Pinion`, `Keeper`, `Collet`) bermassa 75,94 g. Bahan yang direkomendasikan pada BOM kepala adalah PLA atau PETG (nozel 0,4 mm, lapisan 0,2 mm, minimal 4 *perimeter*, hub dan gigi padat, tanpa *support*, *perimeter* lebar-variabel); simulasi memodelkan PLA+. Bahan cetak yang benar-benar digunakan dicatat terpisah dan tidak diasumsikan identik dengan bahan simulasi.

### 3.5.4 Pembebanan Statik dan Dimensi Torsi Motor

Verifikasi torsi disusun sebagai dimensi statik (*static sizing*) pada kasus beban yang dipakai juga pada studi FEA, bukan sebagai pengukuran torsi dinamis atau torsi *stall*. Pada sumbu Z, torsi minimum motor untuk mengangkat gaya aksial $F$ melalui ulir dengan *lead* $p$ dan efisiensi $\eta$ mengikuti mekanika ulir daya (*power screw*) [58]:

$$T_Z = \frac{F\,p}{2\pi\,\eta} \qquad (3.8)$$

dengan $T_Z$ adalah torsi poros (N·m), $F = m\,a_{eff}$ adalah gaya aksial (N), $p = 0{,}008$ m adalah *lead*, dan $\eta$ adalah efisiensi ulir trapesium (diasumsikan 0,30). Kasus studi memakai massa terangkat $m = 2{,}21$ kg dan percepatan vertikal efektif $a_{eff} = 10{,}25665$ N/kg (gravitasi $9{,}80665$ ditambah $0{,}45$ m/s², yaitu tiga kali percepatan baku Z 150 mm/s²), sehingga $F = 22{,}67$ N dan $T_Z = 96{,}20$ N·mm $= 0{,}0962$ N·m. Terhadap torsi nominal motor 6627T92 sebesar 73 N·cm ($0{,}73$ N·m), torsi perlu ini setara sekitar 13% dari nilai nominal (cadangan sekitar 86,8%). Nilai torsi nominal tersebut tidak diverifikasi oleh BOM atau studi FEA dan harus dikonfirmasi dengan kurva torsi–kecepatan dan arus driver terpasang. Kurva torsi poros ulir daya T8×8 terhadap gaya aksial pada rentang efisiensi tipikal $\eta = 0{,}25$–$0{,}40$ beserta titik kerja Tabel 3.18 ($F = 22{,}67\text{ N}$, $T_Z = 9{,}62\text{ N·cm}$) ditunjukkan pada Gambar 3.13.

![Gambar 3.13 Kurva torsi poros ulir daya T8×8 terhadap gaya aksial pada efisiensi $\eta = 0{,}25$–$0{,}40$ beserta titik kerja Tabel 3.18 ($F = 22{,}67\text{ N}$, $T_Z = 9{,}62\text{ N·cm}$) dan batas torsi nominal motor NEMA 17 `6627T92`.](figures/g3_7_leadscrew_torque_curve.png){width=13cm}

Pada sumbu X dengan sabuk GT2, kebutuhan torsi inersia ditentukan oleh massa translasi yang dipercepat $m$, percepatan $a$, dan jari-jari *pitch* puli $r_p = 40/(2\pi) = 6{,}366$ mm:

$$T_{X} = m\,a\,r_p \qquad (3.9)$$

dengan $T_X$ adalah torsi inersia pada poros (N·m). Kasus studi memakai $m = 0{,}67$ kg dan $a = 3$ m/s² (tiga kali percepatan baku X 1.000 mm/s²), sehingga gaya inersia $2{,}01$ N dan $T_X \approx 0{,}0128$ N·m sebelum rugi transmisi, gesekan pemandu, dan tegangan awal sabuk. Nilai ini bukan torsi total motor.

Table: Tabel 3.18 Dimensi torsi statik pada kasus beban studi (bukan pengukuran).

| Sumbu | Massa $m$ | Percepatan efektif | Gaya | Torsi perlu | Torsi nominal motor (acuan) |
|:--|:-:|:-:|:-:|:-:|:-:|
| Z (T8×8, $\eta = 0{,}30$) | 2,21 kg | 10,25665 m/s² | 22,67 N | 0,0962 N·m | 0,73 N·m (6627T92) |
| X (GT2, $r_p = 6{,}366$ mm) | 0,67 kg | 3 m/s² | 2,01 N | 0,0128 N·m (inersia saja) | 0,52 N·m (6627T91) |

Pada draf awal, perbandingan cadangan torsi memakai definisi berbeda untuk X dan Z (terhadap kebutuhan pada X, terhadap kapasitas pada Z). Pada rancangan final, cadangan dinyatakan dengan definisi tunggal, yaitu rasio torsi perlu terhadap torsi nominal, dan hanya sebagai acuan awal; klaim efisiensi sabuk GT2 lebih dari 95% tidak dipakai tanpa data. Perilaku penguncian-diri ulir T8 saat daya putus diverifikasi secara eksperimental pada Subbab 3.7.3 (fase A6), bukan diasumsikan dari efisiensi. Perbandingan dimensi torsi statik Tabel 3.18 terhadap torsi nominal motor NEMA 17 (`6627T91` dan `6627T92`) disajikan pada Gambar 3.14.

![Gambar 3.14 Perbandingan kebutuhan torsi statik Tabel 3.18 terhadap torsi nominal motor NEMA 17 pada sumbu X (`6627T91`, inersia saja) dan sumbu Z (`6627T92`, $\eta = 0{,}30$).](figures/g3_6_motor_torque_margin.png){width=13cm}

### 3.5.5 Metodologi FEA PLA+ *Prior* terhadap *After* (CalculiX)

Studi perbandingan dilakukan pada delapan fungsi berpasangan (`ZGantry`, `Z-StepperMount`, `ZaxisTopMount`, `X-StepperMount`, rumah *encoder* X, rumah *encoder* Z, sadel `Bridge`+`Yoke`, serta tab lama terhadap `Rack`) dengan 36 mesh dan hasil penyelesai (dua kondisi, dua tingkat ukuran mesh, ditambah model pembanding terisolasi `Bridge` dan `Yoke`) untuk mengevaluasi manfaat kekakuan dan konsekuensi massa/tegangan dari redesain. Parameter utama disajikan pada Tabel 3.19.

Table: Tabel 3.19 Parameter studi FEA CalculiX untuk bagian cetak PLA+.

| Parameter | Nilai |
|:--|:--|
| Penyelesai, mesher | CalculiX 2.23 (FreeCAD 26.3), Gmsh |
| Elemen, mesh | Tetrahedral kuadratik lurus-sisi C3D10; dua tingkat ukuran mesh independen per model (halus dan kasar) |
| Material | PLA+ isotropik linear: $E = 3200$ MPa, $\nu = 0{,}36$, $\rho = 1{,}24$ g/cm³ |
| Percepatan beban | Tiga kali percepatan baku: translasi X 3 m/s²; vertikal 10,25665 N/kg termasuk gravitasi; rotasi 62,83 rad/s² |
| Massa asumsi motor | Dari volume CAD dikalikan massa jenis ekuivalen baja, dibulatkan ke atas ke 10 g: 0,64 / 0,80 / 0,22 kg (X, Z, R); bukan data vendor |
| Beban kepala | Tambahan 0,25 kg *fitting*/muatan; alokasi perangkat keras sadel 0,20 kg |
| Metrik tegangan | Tegangan von Mises pada titik integrasi Gauss: puncak dan P99 tak-berbobot (empat titik Gauss per tetrahedron) |
| Layar tegangan | 50 MPa (sumbu bidang cetak XY) dan 25 MPa (sumbu Z, arah antar-lapisan) |
| Validasi mesh | Selisih volume mesh terhadap STEP $\le$ 0,46%; residu gaya $<1{,}5\times10^{-5}$ N dan momen $<1{,}7\times10^{-3}$ N·mm |

Enam kasus pembebanan dan tumpuan diterapkan secara serupa pada kondisi *Prior* dan *After* (translasi dikunci pada permukaan baut): (1) empat lubang HGH terkunci dengan beban boom dan kereta jarak jauh serta gaya dorong ulir pada lubang mur; (2) dua lubang klem kolom terkunci dengan bobot motor Z, gaya dorong, dan torsi ulir; (3) empat lubang kolom terkunci dengan gaya dorong aksial dan beban lateral konservatif sama dengan inersia X (kasus 2 dan 3 adalah batas reaksi terpisah); (4) lubang pengikat garpu terkunci dengan 60 N sepanjang +Y pada puli dan bobot motor X; (5) rumah *encoder* dengan pita rim motor, tarikan keluar 10 N dan PCB 10 g; (6) kereta/`Bridge` dikunci pada jejak blok, dua tarikan sabuk berlawanan masing-masing 30 N pada dudukan sabuk (sadel `Bridge`+`Yoke` dimodelkan terikat sempurna), serta `Rack` dan tab terkunci pada lubang sekrup/*insert* dengan geser $\pm30$ N.

Metrik pembanding yang dihitung adalah indeks kekakuan $k = F_{ref}/\delta_{max}$ (N/mm) dengan $F_{ref}$ gaya acuan dan $\delta_{max}$ perpindahan nodal maksimum, kekakuan spesifik $k_m = k/m$ (N/mm/g), faktor keamanan penyaringan $SF = \sigma_{lim}/\sigma_{puncak}$ dengan $\sigma_{lim}$ = 50 MPa ($SF_{XY}$) atau 25 MPa ($SF_Z$), serta perubahan akibat penghalusan mesh

$$\varepsilon_{mesh} = 100\,\frac{\left|q_{halus}-q_{kasar}\right|}{q_{halus}}\;(\%) \qquad (3.10)$$

dengan $q$ adalah besaran yang ditinjau (perpindahan, tegangan puncak, atau P99). Hasil dibandingkan **per baris** (per fungsi), bukan sebagai konstanta pegas terarah. Studi juga memeriksa interferensi: perpotongan padat eksak di atas 0,001 mm³ dihitung antara bagian cetak dan antara bagian cetak dengan COTS pada pose terpasang (enam pasangan cetak–COTS: tiap rumah *encoder* terhadap motor dan PCB-nya, serta tutup terhadap rel pemandu dan KFL08), validitas dan kekedapan padat/mesh (padat valid, mesh kedap, konsisten, *manifold*), serta indikator geometri FDM (fraksi luas *overhang* dan fraksi normal beban terhadap lapisan).

Keterbatasan metodologis dinyatakan secara eksplisit: dua tingkat mesh tidak membuktikan konvergensi, terutama untuk tegangan puncak dan P99; sambungan baut, kontak, *preload*, dan slip sambungan tidak dimodelkan (sadel dianggap terikat sempurna); material dimodelkan isotropik sehingga anisotropi antar-lapisan FDM tidak tertangkap [60], [61], dan efek parameter proses maupun *creep*, kelelahan, suhu, *infill*, dan kerusakan juga tidak dimodelkan; dan ambang 50/25 MPa adalah layar penyaringan, bukan kriteria kekuatan. Hasil studi **bukan persetujuan kekuatan struktural** maupun bukti kebebasan benturan sepanjang lintasan penuh. Pemeriksaan lanjutan sebelum operasi mencakup jalur *backing* sabuk (titik tengah 9,22 mm di atas garis singgung nominal) yang diverifikasi sepanjang lintasan, celah aksial magnet *encoder* (X 0 mm, Z 0,70 mm), tonjolan kepala sekrup Z (0,8 mm pada ruang 0,6 mm), panjang poros, dan kecocokan kopling.

## 3.6 Perancangan Sistem Pergerakan dan Sekuens Manipulator (`xz_firmware`)

### 3.6.1 Arsitektur Firmware dan Protokol

Profil firmware desain final (`xz_firmware`) adalah perangkat lunak C11 *bare-metal* berarsitektur *superloop* tanpa FreeRTOS [56]. Pulsa STEP dibangkitkan oleh interupsi *timer* (`TIM2` untuk Z, `TIM5` untuk X, `TIM23` untuk R) dengan profil percepatan trapesium per langkah; SPI hanya dipakai untuk konfigurasi dan diagnostik TMC2240 [16], [35]. Pengawas empat subsistem (`SEQ`, `ENCODER`, `PLC`, `COMMS`; periode 250 ms) memberi makan pengawas independen `IWDG1` (sekitar 1 s) [35], [56]. Penerima `USART2` berbasis interupsi RXNE dengan *buffer* melingkar 256 byte; *frame* parsial dibuang bila jeda antarbyte melebihi 20 ms, dan integritas paket diverifikasi dengan CRC16-CCITT [55].

Paket `PICK` divalidasi secara berlapis: *framing*, CRC16-CCITT, rentang nilai, lalu keadaan mesin (ditolak bila sibuk, terkunci gagal, belum *homed*, atau `obj_id` duplikat pada jendela dedupe 2.000 ms). Keputusan penerimaan dan balasan dilakukan terpisah dari validitas *frame*. Balasan `STATUS` memuat keadaan, topeng *homed*, dan penghitung *error*; `ABORT` mengunci keadaan FAULT dan pemulihannya memerlukan `HOME` yang sehat.

Konfigurasi baku firmware sengaja inert: `bounds_confirmed=false` (seluruh `PICK` ditolak), `dry_run=true` (vakum tidak dinyalakan dan Z tidak turun di bawah `safe_z`), `require_plc_trigger=true`, serta posisi ambil/tempat Z sama dengan `safe_z` (5,0 mm) dan posisi bin X sama dengan posisi siaga hingga dikalibrasi. Spesifikasi operasi setelah kalibrasi dibedakan dari konfigurasi aman baku ini.

### 3.6.2 Homing dan Keadaan Awal

Urutan keadaan setelah daya dinyalakan adalah

`BOOT → UNHOMED → HOME → HOMING_Z → HOMING_X → RETURN_STANDBY → READY`.

Homing menggunakan StallGuard4 pada TMC2240 dengan referensi *encoder* setelah penarikan (*retract*): sumbu Z di-*home* pada satu ujung (MIN, sisi atas) dan sumbu X pada kedua ujung (MIN dan MAX) untuk mengukur bentang. *Soft limit*, validasi batas, dan penolakan paket saat sibuk, gagal, atau duplikat berlaku setelah *homed*. Koordinat awal ditentukan oleh *homing*, pencacah langkah menjadi acuan perintah, dan *encoder* berperan sebagai supervisi periodik (bukan pembacaan *blocking* pada setiap paket). Sumbu R tidak di-*home* secara keras; offset rotasi dicatat dan dikembalikan (*unwind*) pada `RETURN_STANDBY` agar selang vakum tidak terpuntir.

### 3.6.3 Sekuens `PICK`

Setelah `PICK` valid diterima pada keadaan `READY`, FSM menjalankan urutan **sekuensial** pada Gambar 3.15, bukan gerak X dan Z simultan:

`MOVE_X_PICK → WAIT_PLC → MOVE_Z_PICK_DOWN → VACUUM_GRIP → MOVE_Z_PICK_UP → ROTATE_R → MOVE_X_PLACE → MOVE_Z_PLACE_DOWN → VACUUM_RELEASE → MOVE_Z_PLACE_UP → RETURN_STANDBY → READY`.

![Gambar 3.15 Diagram keadaan sekuens PICK pada xz_firmware dan status saluran Ready (PB11 / HE3− → X3).](figures/g3_4_fsm.png){width=14cm}

Penjelasan urutan:

Untuk kelas 0 (`NON_ELCO`), `submit_pick` tidak mengaktifkan gerak sumbu maupun vakum: firmware langsung memicu pulsa 1.000 ms pada `PB0` (`HE2−` → `X2`) secara *break-before-make*, membuang tepi `PG11` tertunda, membalas `XZ_DIAG_SUCCESS`, dan memblokir `PICK` baru hanya selama pulsa `HE2` aktif (pulsa `HE0` untuk kapasitor tidak memblokir `PICK`). Untuk kapasitor (kelas 1 atau 2), urutan sekuensialnya adalah:

1. **`MOVE_X_PICK`** — firmware memicu pulsa 1.000 ms pada `PA0` (`HE0−` → `X0`), membersihkan tepi `PG11` lama bila bendera `plc_cancel_rearm_required` aktif, lalu menggerakkan sumbu X ke koordinat `x` pada `safe_z` agar konveyor tetap mengumpan selama pra-posisi.
2. **`WAIT_PLC`** — manipulator menunggu pemicu segar `PG11` (aktif-LOW, *debounce* 8 ms dengan *boot-high hygiene* yang mensyaratkan saluran stabil-rendah sebelum tepi naik pertama dapat dikunci). Saluran *Ready* `PB11` (`HE3−` → `X3`) tetap HIGH pada keadaan `READY`, `MOVE_X_PICK`, dan `WAIT_PLC`; `PB11` tidak turun segera setelah menerima `PICK` agar konveyor tidak berhenti sebelum benda mencapai titik ambil. Sensor 2 (`X1`) menghentikan sabuk; setelah waktu stabilisasi `T_Settle = 80 ms`, PLC mengaktifkan `Y004` sehingga relai panel menutup dan `PG11` menjadi LOW. Batas waktu menunggu 10 s menghasilkan status `XZ_DIAG_CANCELLED` tanpa *fault* terkunci, `obj_id` dilupakan dari *dedupe*, bendera `plc_cancel_rearm_required = true` disetel agar pemicu `PG11` terlambat tidak memicu siklus berikutnya, dan manipulator kembali ke `RETURN_STANDBY`.
3. **`MOVE_Z_PICK_DOWN`** — setelah pemicu, `PB11` (`X3`) turun menjadi LOW (sibuk/*hold*) dan Z turun ke kedalaman ambil (gerak turun diblokir otomatis bila sensor `PC5` aktif).
4. **`VACUUM_GRIP`** — `PA3` aktif, dwell 150 ms; status GPIO bukan bukti bahwa benda telah terpegang.
5. **`MOVE_Z_PICK_UP`**, **`ROTATE_R`** — Z naik ke `safe_z`; sumbu R berputar sebesar koreksi $\kappa$ (Persamaan 3.7) bila tidak nol. Kelas 1 (*pass*, bila dikirim) tidak memerlukan rotasi.
6. **`MOVE_X_PLACE`**, **`MOVE_Z_PLACE_DOWN`**, **`VACUUM_RELEASE`**, **`MOVE_Z_PLACE_UP`** — X menuju posisi penempatan yang dikonfigurasi, Z turun, vakum dilepas (dwell 100 ms), Z naik.
7. **`RETURN_STANDBY`** — Z ke posisi aman, R di-*unwind* sebesar $-r_{offset}$, X ke posisi siaga, lalu kembali `READY` dan `PB11` (`X3`) HIGH. Siaga berbeda dari *homing*; *homing* adalah perintah terpisah.

Setiap gerakan menunggu `axis_busy=false` dengan batas waktu 10 s per gerakan dan pemeriksaan kegagalan; toleransi posisi akhir $\le 0{,}1$ mm bukan syarat transisi runtime, melainkan kriteria verifikasi eksperimen (Subbab 3.7). Batas ON vakum keras adalah 15.000 ms; perintah `ABORT` dan `latch_fault` mematikan vakum, menurunkan `HE3`, dan memutus pulsa `HE0`/`HE2`.

Table: Tabel 3.20 Parameter waktu dan keselamatan *sequencer* firmware.

| Parameter | Nilai | Sumber |
|:--|:--|:--|
| *Debounce* pemicu PLC (`PG11`) | 8 ms (rentang 5–10 ms) | `XZ_DEFAULT_PLC_DEBOUNCE_MS` |
| Batas waktu `WAIT_PLC` | 10.000 ms | `XZ_DEFAULT_PLC_TRIGGER_TIMEOUT_MS` |
| Diagnostik pemicu tertahan | 5.000 ms | `XZ_DEFAULT_PLC_STUCK_HIGH_MS` |
| Dwell `VACUUM_GRIP` / `VACUUM_RELEASE` | 150 ms / 100 ms | `XZ_DEFAULT_VACUUM_*_DWELL_MS` |
| Batas ON vakum | 15.000 ms (keras) | `XZ_VACUUM_MAX_ON_MS` |
| Batas waktu gerak / *homing* | 10.000 ms / 40.000 ms | `XZ_DEFAULT_MOVE_TIMEOUT_MS`, `XZ_DEFAULT_HOME_TIMEOUT_MS` |
| Jendela dedupe `obj_id` | 2.000 ms | `XZ_DEFAULT_DEDUPE_WINDOW_MS` |
| Jeda antarbyte *frame* | 20 ms | `XZ_DEFAULT_FRAME_TIMEOUT_MS` |

### 3.6.4 Interlock PLC dan Logika *Ladder* Panasonic FP0H-C32T

Program *ladder* IEC 61131-3 (17 *rung*) untuk Panasonic FP0H-C32T beroperasi dalam mode *continuous feed* (`Y003` koil tunggal tanpa tombol *Start*/*Stop*/*E-Stop* panel) dengan jalur vakum *direct mirror* (`X4` → `Y000`) yang selalu aktif paralel. Alur lengkap ketiga cabang pemilahan (*pass-through* `Elco_Benar`, *handshake* kapasitor ke Silinder B, dan *bypass* non-kapasitor ke Silinder A), *false-ACK guard*, *interlock* `M_VacSeen`, serta seluruh *timer* IEC `TON` ditunjukkan pada Gambar 3.16.

![Gambar 3.16 Diagram blok logika sekuens *ladder* 17-*rung* PLC Panasonic FP0H-C32T: mode *continuous feed*, *direct mirror* vakum `X4→Y000`, tiga cabang pemilahan pada Sensor 2 (`X1`), *false-ACK guard*, *interlock* `M_VacSeen`, dan pewaktuan IEC `TON` Silinder A/B.](figures/g3_16_plc_ladder_sequence.png){width=10cm}

Seluruh 6 skenario simulasi *ladder* (termasuk proteksi *false ACK* dan penolakan `M_PickDone` palsu pra-hisap) telah lulus verifikasi pada komputer *host*. Dua keterbatasan *ladder* dicatat secara terbuka: pertama, gangguan pasca-hisap yang diikuti `HOME` tanpa reset PLC tetap dapat memenuhi `M_PickDone`; kedua, *ladder* belum memiliki masukan pembatalan dari firmware sehingga *timeout* `WAIT_PLC` (`XZ_DIAG_CANCELLED`) tidak otomatis melepas `M_HoldBoom` pada PLC. Kualifikasi fisik pada sel terpasang tetap berstatus `[TBD]` (`INT-01` dan `INT-02`, Subbab 3.8).

## 3.7 Metodologi Pengujian Subsistem

### 3.7.1 Kualifikasi *Vision System* Tujuh Fase

Kualifikasi *VisionSystem* dilakukan pada kamera hidup MV-CE050-30UC dengan model `yolo26n` dan akselerasi CUDA Graph FP32. Protokol terdiri atas tujuh fase (Tabel 3.21). Seluruh fase menggunakan konfigurasi kamera Tabel 3.3 dan `--conf 0.55` kecuali dinyatakan lain.

Table: Tabel 3.21 Protokol kualifikasi *vision* tujuh fase dan kriteria penilaian.

| Fase | Objek uji | Prosedur | Metrik dan kriteria |
|:-:|:--|:--|:--|
| 1 | Kamera dan MVS SDK | Audit enam profil sensor (`M1`–`M6`, 123 *frame* hidup); *sweep* waktu pencahayaan 2–15 ms pada *binning* 2×2 (120 *frame*); fidelitas warna `BayerGR8` vs `BGR8Packed`; siklus hidup SDK *open→read→release* lima kali | FPS terukur, *frame* hilang, kecerahan, ketajaman Laplacian, selisih kanal warna, tanpa kebocoran *handle* |
| 2 | *Soak* langsung | 300 *frame* berturut-turut melalui *pipeline* desain final penuh (kamera, CUDA Graph, estimator sudut, *tracker*, *frame* 18 B CRC16, pratinjau 960×720) pada sabuk kosong | FPS *end-to-end* $\ge$ 25; paket hilang = 0; CRC16 valid 300/300; statistik `dt`, `yolo_ms` (mean, P50, P95, P99) |
| 3 | Mesin inferensi GPU | *Eager* FP32, *eager* FP16, dan CUDA Graph FP32; 100 iterasi per mode pada citra nyata 1296×972 menjadi 640×480 dengan `torch.cuda.synchronize()` per iterasi | Latensi mean/P99, percepatan, selisih kotak maksimum (px) dan *confidence*, kecocokan kelas |
| 4 | Re-kualifikasi delapan pose nyata | Delapan pose $0^\circ$–$315^\circ$ (kelipatan $45^\circ$) dari citra kamera; pembanding baseline 12 Desember 2026; enam citra sintetis `tc01`–`tc06` sebagai uji tambahan | Deteksi 8/8; keputusan QC benar 8/8; sudut dan koreksi terhadap referensi $0^\circ$ atas; `mass_ratio` minimum |
| 5 | Akurasi sudut $360^\circ$ | `analisis_sudut_kontur()` pada 72 sudut ($0^\circ$ hingga $355^\circ$, langkah $5^\circ$) pada dua kondisi kontras (standar dan *dark-on-dark*), total 144 sampel | MAE, RMSE, *error* maksimum; kelulusan $\le \pm2{,}5^\circ$ pada 144/144; *polarity flip* = 0 |
| 6 | *Tracker*, homografi, UART | 100 objek × 40 *frame* dengan injeksi *glitch* $180^\circ$ dan batas $359{,}5^\circ/0{,}5^\circ$; grid homografi 25 titik $200\times120$ mm dengan *noise* piksel $\sigma = 0{,}35$ px; 1.000 paket UART valid dan 500 paket korup 1 byte pada posisi 0–17 | Pemicu *one-shot* 100/100 tanpa duplikat; glitch ditolak 100/100; RMS dan *error* maksimum homografi (mm); *round-trip* 1.000/1.000; korup ditolak 500/500; waktu codec |
| 7 | Uji nyata terstruktur | Sepuluh skenario fisik (`RC-04`–`RC-07`; sabuk kosong, *Elco_Benar*, *Elco_Salah* pada delapan pose, *Bukan_Kapasitor*) × 50 *frame* hidup = 500 *frame* | Akurasi empat kelas (*Null*, *Elco_Benar*, *Elco_Salah*, *Bukan_Kapasitor*); *polarity flip*; repeatabilitas sudut ($1\sigma$); `mass_ratio` minimum; FPS; paket hilang dan CRC16 |

Metrik klasifikasi *offline* pada *test split* dihitung dari matriks konfusi (TP, FP, FN, TN):

$$\text{Akurasi} = \frac{TP+TN}{TP+TN+FP+FN},\quad P = \frac{TP}{TP+FP},\quad R = \frac{TP}{TP+FN} \qquad (3.11)$$

$$F_1 = \frac{2PR}{P+R},\qquad \text{mAP} = \frac{1}{N}\sum_{i=1}^{N} AP_i \qquad (3.12)$$

dengan $P$ adalah presisi, $R$ adalah *recall*, $N$ adalah jumlah kelas, dan $AP_i$ adalah luas di bawah kurva *precision–recall* kelas ke-$i$. Dilaporkan dua varian mAP: mAP@0,5 (ambang IoU 0,5) dan mAP@0,5:0,95 (rata-rata ambang IoU 0,5 hingga 0,95). Matriks konfusi dilaporkan untuk tiga kelas deteksi dan, pada Fase 7, diperluas menjadi empat kelas dengan *Null*. Kualifikasi langsung pada kamera nyata melaporkan akurasi, *error* sudut, latensi, dan repeatabilitas; metrik mAP *offline* hanya dilaporkan setelah evaluasi penuh dijalankan pada *test split*. Sebagai pelengkap, uji regresi perangkat lunak dijalankan secara otomatis melalui rangkaian uji verifikasi dan `pytest` (sudut kontinu, pembingkaian UART CRC, dan *debounce* *tracker*).

### 3.7.2 Pengujian AS5600 dan Kalibrasi LUT

Pengujian *encoder* memverifikasi linearitas dan histeresis AS5600 pada sumbu terpasang. Karena orientasi magnet berubah setelah perakitan mekanis, LUT yang dikalibrasi sebelum perakitan harus dikalibrasi ulang pada *gantry* terpasang.

Prosedur: (1) sumbu digerakkan satu putaran penuh pada kecepatan rendah secara searah dan berlawanan arah; (2) perintah `cal_lut <sumbu> 8` (LUT harmonik hingga orde 8) membangun tabel koreksi dari hitungan *encoder* terhadap posisi terbangkit; (3) LUT disimpan pada Sektor 3 `CAL_FLASH` dengan CRC dan syarat monotonik; (4) kinerja dievaluasi dengan membandingkan *error* linearitas integral (INL) sebelum dan sesudah kalibrasi.

Table: Tabel 3.22 Protokol pengujian dan kalibrasi LUT AS5600.

| Metrik | Definisi | Kriteria penilaian |
|:--|:--|:--|
| INL puncak-ke-puncak | Selisih *error* maksimum dan minimum sepanjang $360^\circ$ (derajat dan µm linear) | Menurun setelah `cal_lut`; dilaporkan terhadap LUT lama dan tanpa LUT |
| INL RMS | Akar rata-rata kuadrat *error* INL | Menurun setelah `cal_lut` |
| Histeresis CW/CCW | Selisih pembacaan pendekatan dua arah | Dilaporkan; batas bawah ditentukan kuantisasi 1 hitungan (9,77 µm X; 1,95 µm Z) |
| Kesehatan magnet | `MAG` dan `AGC` selama gerak penuh dan *soak* termal | `AGC` terkunci, tanpa *step loss* palsu |
| Integritas LUT | CRC `CAL_FLASH`, slot dan nomor urut, monotonik | CRC valid dan monotonik = 1 |
| Kegagalan palsu | Kejadian `STEP_LOSS` pada gerak berbeban | 0 kejadian pada seluruh fase diagnostik |

Metrik INL dilaporkan dalam derajat dan µm linear melalui perkalian dengan jarak per putaran (40 mm pada X, 8 mm pada Z).

### 3.7.3 Diagnostik Gerak Terpasang melalui SEGGER RTT (Fase A1–A6)

Diagnostik gerak lengkap dijalankan pada manipulator terpasang berbeban dengan tiga *driver* TMC2240 dan dua AS5600. Telemetri dialirkan melalui SEGGER RTT kanal 1 pada 500 Hz (`SEGGER_RTT_MODE_NO_BLOCK_SKIP`, 32 KB), diorkestrasi oleh skrip pengujian otomatis pada port serial terhubung dan probe J-Link. Kriteria transport adalah nol penjatuhan (*drop*) dari firmware pada seluruh sampel dan laju efektif mendekati 500 Hz.

Table: Tabel 3.23 Protokol diagnostik RTT enam fase.

| Fase | Pengujian | Prosedur | Metrik dan kriteria |
|:-:|:--|:--|:--|
| A1 | *Homing* StallGuard4 dua ujung dan repeatabilitas bentang | Tiga siklus *homing* dua ujung berturut-turut (Z `MAX→MIN` 12 mm/s, 600 mA; X `MIN→MAX` 60 mm/s, 500 mA); kalibrasi otomatis rasio *encoder* terhadap pembangkit langkah | Bentang rata-rata dan $1\sigma$ per sumbu; penurunan margin `SG4` pada batas keras; *soft limit* terhitung; rasio *encoder* terkalibrasi terhadap nominal 1,2800 |
| A2 | Pelacakan simpul penuh berbeban, gravitasi, dan *backlash* | Lintasan penuh Z $10\leftrightarrow80$ mm pada 20 mm/s dan X $30\leftrightarrow194$ mm pada 150 mm/s; tiga pendekatan titik tengah dua arah | *Error* pelacakan tunak ($1\sigma$, p2p); lag transien puncak; repeatabilitas satu arah; histeresis dua arah; asimetri gravitasi `SG4` |
| A3 | *Speed-acceleration envelope* berbeban | 12 kaki X (30–250 mm/s; 400–3.000 mm/s²) dan 10 kaki Z (6–30 mm/s; 100–450 mm/s²) di dalam *soft limit*, naik bertahap hingga ambang | Tanpa `STEP_LOSS`; lag transien puncak lebih kecil daripada ambang pengawas 3,6° (dua langkah penuh) dengan margin; *error* kecepatan |
| A4 | Siklus ambil-dan-tempat tiga sumbu terkoordinasi | Enam siklus X+Z+R dengan orientasi R kontinu sembarang ($45{,}0^\circ$, $135{,}0^\circ$, $213{,}3^\circ$, $317{,}5^\circ$, $180{,}0^\circ$, $0{,}0^\circ$) | Waktu siklus (mean, jitter); *error* fase `MSCNT` sumbu R = 0; RMS *encoder* diam saat sumbu lain bergerak (dekopling struktural); stabilitas rel 24 V |
| A5 | *Soak* termal dan ketahanan berbeban dua menit | 19 siklus resiprokal tiga sumbu kontinu (±124 s) | Suhu die TMC2240 awal-akhir dan $T_\infty$ terproyeksi dengan margin terhadap OTPW 120 °C; drift `SG4`; `MAG`/`AGC`; *error* balik stasioner; tanpa kegagalan |
| A6 | EMI PWM saat diam dan penguncian-diri gravitasi Z | Rekaman diam di tengah langkah: 5 s `HOLD` (energized, `CS_ACTUAL = 15`) lalu 5 s `OFF` (`CS_ACTUAL = 0`) | Jitter $1\sigma$ X dan Z; pergeseran linear `HOLD→OFF`; penguncian-diri lulus bila pergeseran Z $<$ 250 µm tanpa *creep* |

Kriteria lulus keseluruhan: nol kegagalan sepanjang fase, nol penjatuhan telemetri, dan seluruh margin terhadap ambang pengawas dan termal bernilai positif. Uji akurasi dan repeatabilitas posisi mengacu pada prinsip ISO 9283 secara terbatas: pada satu koordinat target, sumbu digerakkan minimal 30 kali dari arah berbeda. Akurasi (rata-rata penyimpangan terhadap target) dan repeatabilitas (standar deviasi pengulangan) dibaca dari *encoder* AS5600 sebagai referensi internal dan diverifikasi dengan *dial indicator* atau sensor perpindahan laser beresolusi mikrometer. Kriteria rancangan adalah akurasi $\le 0{,}1$ mm dan repeatabilitas $\le 0{,}05$ mm; hasil dinilai terhadap resolusi *encoder* (9,77 µm pada X) dan perbedaan antara repeatabilitas bidang kontak *homing* dengan repeatabilitas pendekatan titik tengah. Percepatan operasi ditetapkan dengan margin minimal 20% di bawah batas kritis yang ditemukan pada Fase A3. Pengujian pemutusan daya memverifikasi penguncian-diri ulir T8 dengan beban uji dan pengamatan posisi Z selama 30 detik, dengan kriteria deviasi maksimum $\le 0{,}5$ mm; fase A6 melengkapi dengan pengukuran pergeseran saat arus koil dihilangkan.

### 3.7.4 Pengujian Antarmuka Firmware, Simulasi SIL, dan Perekam RTT

*Unit test* firmware dijalankan di komputer *host* menggunakan CTest pada 6 modul inti (konfigurasi, protokol, I/O keselamatan, kinematika, *watchdog*, dan *sequencer*) serta kompilasi target ARM Cortex-M7. Pengujian mencakup *pass-through* `NON_ELCO` (`HE2`), *break-before-make* pulsa deteksi, *boot-high hygiene* `PG11`, *cancelled-PICK re-arm latch* saat *timeout* `WAIT_PLC`, mode `dry_run`, *deduplication*, pemotongan vakum, dan `ABORT`. Selain *unit test*, simulasi *Software-in-the-Loop* (SIL) menghubungkan perangkat lunak *vision* sisi *host* dengan simulator firmware C11 melalui soket TCP lokal, simulator *ladder* PLC Panasonic FP0H-C32T, serta visualisasi 3D *replay* berbasis Rerun.io menggunakan rekaman pose kamera nyata kualifikasi 2026-12-19 dan profil dinamika RTT 2026-12-10. Untuk mendukung perekaman uji integrasi fisik secara terstruktur, disediakan utilitas perekam SEGGER RTT berbasis `probe-rs` yang menyimpan metadata sesi (beserta *hash* SHA-256 biner firmware), log mentah, dan *event log* berstempel waktu. Seluruh hasil *unit test* dan simulasi SIL merupakan bukti pada level simulasi dan tidak menggantikan pengujian sel fisik terpasang.

### 3.7.5 Pengujian CAD dan FEA

Pengujian CAD terdiri atas pemeriksaan geometri dan simulasi sesuai Subbab 3.5.5. Protokol dijalankan secara otomatis pada stasiun kerja CAD (FreeCAD 26.3, CalculiX 2.23, `f3d` 4.0.1 dengan OSMesa) dengan pengarsipan penuh masukan *mesh*, log *solver*, hasil numerik, hash geometri masukan, dan versi perangkat lunak demi keterulangan. Pemeriksaan yang dilakukan: validitas padat (16/16), kekedapan dan *manifold* mesh, interferensi (ambang 0,001 mm³), kesesuaian volume mesh terhadap STEP (≤ 0,46%), residu gaya dan momen, perubahan akibat penghalusan mesh (Persamaan 3.10), serta rekonstruksi kontur von Mises dan perpindahan pada skala bersama pasangan *Prior* dan *After*. Peringatan pembaca STEP lama dan tanda `check(True)` FreeCAD pada geometri yang memuat kurva konstruksi dicatat dan tidak diperbaiki; hasil ini bukan lolos diagnostik Boolean bersih.

Table: Tabel 3.24 Ringkasan protokol pengujian CAD/FEA dan batas klaim.

| Pemeriksaan | Metode | Batas klaim |
|:--|:--|:--|
| Validitas geometri | Solid valid; mesh kedap, konsisten, *manifold* (16/16) | Tidak menjamin cetakan bebas *support* |
| Interferensi terpasang | Perpotongan padat eksak $> 0{,}001$ mm³ pada pose terpasang | Bukan bukti bebas benturan sepanjang lintasan |
| Kekakuan dan tegangan | CalculiX C3D10, dua ukuran mesh, delapan fungsi berpasangan | Layar 50/25 MPa; bukan persetujuan kekuatan struktural |
| Konvergensi | Perubahan akibat penghalusan (Persamaan 3.10) | Dua tingkat tidak membuktikan konvergensi |
| Keterbatasan material | PLA+ isotropik linear | Anisotropi, *creep*, kelelahan, suhu, *infill*, dan slip sambungan tidak dimodelkan |

### 3.7.6 Pengujian Dataset (AQ-01 sampai AQ-03)

Pengujian akuisisi dan pengelolaan dataset dilakukan sebelum pelatihan. Aspek yang diuji dirangkum pada Tabel 3.25; setiap pemeriksaan dinyatakan lulus bila seluruh kriteria terpenuhi dan gagal bila minimal satu kriteria tidak terpenuhi, dengan alasan penolakan dicatat.

Table: Tabel 3.25 Pengujian dataset.

| ID | Aspek | Parameter yang diperiksa | Jumlah pengujian |
|:--|:--|:--|:--|
| AQ-01 | Kelayakan citra | Layak atau tidak layak (kriteria Tabel 3.6) | Seluruh citra |
| AQ-02 | Metadata | Lengkap atau tidak lengkap | Seluruh citra |
| AQ-03 | Pembagian dataset | Rasio 80/10/10 dan pemisahan sesi | Satu kali setelah pembagian |

Persentase kelayakan, kelengkapan metadata, proporsi tiap kelompok, dan *data leakage* dihitung sebagai

$$\%_{\text{layak}} = \frac{N_{\text{layak}}}{N_{\text{total}}}\times100\%,\quad \%_{g} = \frac{N_g}{N_{\text{total}}}\times100\%,\quad \%_{\text{leak}} = \frac{N_{\text{sesi tercampur}}}{N_{\text{sesi}}}\times100\% \qquad (3.13)$$

dengan $N_g$ adalah jumlah citra pada kelompok $g$ (*training*, *validation*, atau *testing*) dan $N_{\text{sesi tercampur}}$ adalah jumlah sesi yang muncul pada lebih dari satu kelompok. Pembagian dinyatakan benar bila proporsi mendekati 80/10/10 dan $\%_{\text{leak}} = 0$. Metadata dinyatakan lengkap bila seluruh bidang wajib (format nama *file*, kelas, ID objek, sudut, posisi, pencahayaan, sesi, *frame*, status kelayakan, kelompok) tercatat dan sesuai dengan kondisi citra. Pencatatan hasil per sesi (S01, S02, dan seterusnya) dilaporkan pada Bab IV; jumlah per kelompok dan audit per-ID sesi diambil dari dataset asli, bukan diperkirakan.

## 3.8 Metodologi Pengujian Sistem Terintegrasi

### 3.8.1 Metode dan Skenario

Pengujian sistem terintegrasi memverifikasi komunikasi antarperangkat, alur kerja, dan waktu siklus setelah subsistem *vision*, PLC, dan manipulator dihubungkan. Setiap skenario utama dijalankan sepuluh kali dan dinyatakan lulus bila seluruh kriteria pada kasus uji terpenuhi.

Table: Tabel 3.26 Aspek pengujian sistem terintegrasi.

| ID | Aspek | Parameter yang diperiksa | Jumlah pengujian |
|:--|:--|:--|:--|
| INT-01 | Komunikasi data | Codec, transport, dan *handshake* diskret | 10 kali per kasus |
| INT-02 | Sistem terintegrasi | Keberhasilan satu siklus | 10 kali per skenario |
| INT-03 | Waktu siklus | Waktu penyelesaian proses (mean, $1\sigma$, maksimum) | 10 kali per skenario |

**INT-01 Komunikasi.** Pengujian dipisahkan menjadi tiga lapis. (a) *Codec*: pengiriman `PICK`, `STATUS`, `HOME`, `ABORT` dengan *frame* benar, CRC salah, header/ekor salah, data di luar rentang, *frame* parsial/*resync*, `obj_id` duplikat, serta keadaan sibuk dan belum *homed*; validasi *frame*, keputusan penerimaan, dan balasan diukur terpisah. (b) Transport fisik: USART2 (`J26`) dan USB-C CDC pada 115200 8N1 dengan perbandingan data terkirim dan diterima. (c) *Handshake* diskret PLC–STM32: `PB11` (`X3`) *Ready* ON/OFF, pulsa klasifikasi `PA0`/`PB0` (`X0`/`X2`), pemicu `Y004`→`PG11` aktif-LOW, ACK (`PB11`/`X3` turun), *interlock* `M_VacSeen`, waktu stabilisasi `80 ms`, serta penghentian lunak `ABORT` dan pemulihan `HOME` (tombol *E-Stop* `PG15` tidak diuji karena tidak terpasang pada *rig*). Kasus uji tidak memuat perintah PC ke PLC karena jalur tersebut tidak ada. Pengiriman paket tunggal memuat seluruh bidang (ID, kelas, X, Y, sudut, koreksi) sehingga kelas, koordinat, dan sudut tidak diuji sebagai pengiriman terpisah. Hasil uji codec perangkat lunak (1.000 round-trip dan 500 paket korup) tidak menggantikan bukti pengiriman fisik ke MCU, latensi serial, maupun keberhasilan PLC.

**INT-02 Alur sistem.** Satu siklus dinyatakan berhasil bila data deteksi diterima, konveyor berhenti pada waktu yang sesuai, manipulator mengambil dan menempatkan objek sesuai kelas, dan konveyor berjalan kembali tanpa intervensi manual. Karena perilaku berbeda per kelas dan mode, empat skenario minimum dijalankan (sepuluh ulangan masing-masing), dengan tahap yang sengaja dilewati dicatat N/A:

Table: Tabel 3.27 Skenario pengujian alur sistem terintegrasi.

| No | Skenario | Perilaku yang diharapkan | Kriteria utama |
|:-:|:--|:--|:--|
| 1 | *Elco_Benar* (PASS) | Dilewatkan tanpa `PICK` (atau siklus penuh dengan `--pick-pass`); tanpa penurunan Z | Tidak terjadi *deadlock* pada Sensor 2; konveyor berjalan kembali |
| 2 | *Elco_Salah* (reorientasi) | `PICK_REORIENT`: ambil, putar R sebesar $\kappa$, tempatkan pada bin PASS | Orientasi akhir dalam $\pm15^\circ$ terhadap referensi; objek ditempatkan |
| 3 | *Bukan_Kapasitor* (reject) | *Pass-through* pulsa `HE2` (`PB0` → `X2`) 1.000 ms tanpa gerak sumbu/vakum; PLC mengaktifkan Silinder A (`Y001`) | Objek didorong Silinder A ke `Bin A` tanpa mengaktifkan `PG11` atau vakum |
| 4 | Gangguan | *Timeout* `WAIT_PLC` (`CANCELLED` + *re-arm*), `ABORT`, atau pemicu saat pra-posisi X | Tidak ada penurunan Z berbahaya; vakum mati; pemulihan terkontrol |

Skenario 2 dijalankan pada beberapa sudut (ortogonal dan diagonal) dan, bersama skenario 1 dan 3, memakai kapasitor dari dataset uji generalisasi. Sabuk kosong (*Null*) diuji sebagai kasus tanpa aksi.

**INT-03 Waktu siklus.** Waktu dari deteksi hingga `READY` kembali diukur per skenario dan dilaporkan sebagai mean, $1\sigma$, dan maksimum. Sebagai pembanding, siklus tiga sumbu terkoordinasi pada Fase A4 (tanpa *vision* dan PLC) memiliki rata-rata 14,98 s; selisih terhadap INT-03 mencerminkan kontribusi pra-posisi, penantian PLC, dan stabilisasi.

### 3.8.2 Status Kualifikasi Sel Terintegrasi dan *Hardware-in-the-Loop*

Per tanggal penyusunan naskah ini, kualifikasi lapangan pada sel terintegrasi (INT-01 sampai INT-03) belum memiliki rekaman hasil pengujian fisik. Bukti yang tersedia adalah (i) kualifikasi *vision* pada kamera hidup, (ii) diagnostik gerak terpasang berbeban pada perangkat keras SKR tanpa PLC dan konveyor, serta (iii) *unit test* dan simulasi *Software-in-the-Loop* (SIL) yang menghubungkan simulator firmware C11, simulator *ladder* PLC, dan perangkat lunak *vision*. Ketiganya tidak dipakai sebagai pengganti hasil fisik INT-01 sampai INT-03. Penelitian juga mencatat bahwa arah sumbu Z dan R serta kalibrasi StallGuard4 pada 128 mikrostep dengan beban interupsi masih menunggu kualifikasi, dan firmware tetap berada pada mode `dry_run=true`/`bounds_confirmed=false` sampai batas gerak, kedalaman ambil, vakum, bin PASS/REJECT, dan restart konveyor dikalibrasi dan disinkronkan dengan ladder. Pengujian *hardware-in-the-loop* yang menghubungkan *host* *VisionSystem*, STM32H723, dan PLC dengan masukan konveyor nyata menjadi syarat penyelesaian INT-01 sampai INT-03; hasil dan kegagalan yang ditemukan dilaporkan pada Bab IV dengan jenjang bukti yang sesuai.

### 3.8.3 Pencatatan dan Pengolahan Data

Setiap percobaan dicatat sebagai lulus atau gagal beserta penyebab. Data mentah (CSV dan log RTT) disimpan dengan hash SHA-256 sehingga setiap angka pada Bab IV dapat ditelusuri ke *file* sumber. Hasil dikelompokkan per skenario dan dihitung tingkat keberhasilan, waktu siklus, dan standar deviasi; kegagalan dianalisis menurut tahap (deteksi, komunikasi, gerak, vakum, atau penempatan) untuk menentukan perbaikan sebelum pengujian ulang.
