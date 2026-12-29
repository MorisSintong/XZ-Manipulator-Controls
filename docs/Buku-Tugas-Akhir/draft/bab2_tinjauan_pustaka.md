# BAB II TINJAUAN PUSTAKA

Bab ini menguraikan landasan teori dan penelitian terdahulu yang menopang perancangan sistem sortasi orientasi kapasitor polar (Elco) berbasis *computer vision* dan manipulator kartesian tiga sumbu. Uraian disusun mengikuti aliran data sistem: komponen yang menjadi objek pengamatan (Subbab 2.1), pengolahan citra dan deteksi (Subbab 2.2–2.3), transportasi benda (Subbab 2.4), pengendali gerak beserta firmware-nya (Subbab 2.5–2.6), sinkronisasi dengan PLC (Subbab 2.7), umpan balik posisi dan komunikasi (Subbab 2.8–2.9), driver dan struktur manipulator (Subbab 2.10–2.11), standar acuan (Subbab 2.12), serta penelitian terdahulu dan celah penelitian (Subbab 2.13–2.14). Subbab 2.15 memetakan setiap landasan teori ke modul rancangan, dan Subbab 2.16 menegaskan batas klaim berdasarkan status verifikasinya.

Konvensi penulisan: pemisah desimal berupa koma dan pemisah ribuan berupa titik; nilai parameter yang dikutip persis dari kode atau *file* konfigurasi (misalnya `conf=0.55`) ditulis dengan huruf monospasi mengikuti sintaks aslinya.

## 2.1 Kapasitor Polar (Elco)

Kapasitor merupakan komponen elektronika pasif yang menyimpan dan melepaskan muatan listrik untuk sementara waktu. Kapasitor polar adalah kapasitor yang memiliki polaritas: kedua terminalnya, positif (+) dan negatif (−), harus dipasang sesuai polaritas tegangan kerja [34], [43]. Pada kapasitor elektrolitik aluminium, dielektrik berupa lapisan oksida aluminium tipis yang dibentuk secara elektrokimia pada anoda, sedangkan elektrolit berperan sebagai katoda. Lapisan oksida inilah yang hanya stabil pada polaritas tertentu sehingga pemasangan terbalik dapat merusak komponen dan membahayakan rakitan [34], [42]. Kapasitansi kapasitor jenis ini besar, mulai dari 1 µF hingga puluhan ribu µF, dengan tegangan kerja yang beragam.

Secara visual, kapasitor polar bersilinder memiliki strip negatif (−) pada selubungnya dan panjang kaki yang berbeda: kaki yang lebih panjang menandakan terminal positif, dengan warna selubung umum biru, hitam, atau abu-abu [2], [43], seperti ditunjukkan pada Gambar 2.1. Pada citra yang diambil dari atas konveyor, kaki dan badan kapasitor membentuk bentuk asimetris sepanjang satu sumbu. Asimetri ini dimanfaatkan sistem sebagai petunjuk orientasi: arah dari badan menuju kaki menentukan sudut orientasi kapasitor pada bidang citra. Dalam penelitian ini, orientasi dinyatakan *benar* apabila kaki menghadap ke atas citra (sudut kompas referensi $0{,}0^\circ$), sedangkan orientasi lain dikategorikan memerlukan reorientasi.

![Gambar 2.1 Kapasitor Elco.](figures/orig/g2_1_kapasitor_elco.png){width=10cm}

Dalam perakitan elektronik, orientasi komponen berpolaritas merupakan salah satu kriteria penerimaan yang diatur dalam standar IPC-A-610 [34], sebagaimana dibahas pada Subbab 2.12. Karena itu, penentuan orientasi kapasitor secara otomatis dan koreksinya sebelum tahap perakitan relevan sebagai bagian dari pengendalian kualitas.

## 2.2 *Computer Vision* dalam Inspeksi Industri

*Computer vision* adalah bidang kecerdasan buatan yang memungkinkan sistem komputer menganalisis, memproses, dan memperoleh informasi dari citra digital. Dalam otomasi industri, teknologi ini banyak diterapkan pada pengendalian kualitas dan inspeksi karena sistem dapat bekerja berkelanjutan tanpa dipengaruhi kelelahan manusia. Kajian komprehensif melaporkan bahwa sistem inspeksi berbasis *computer vision* dapat mencapai akurasi deteksi cacat di atas 95% dengan kecepatan inspeksi melampaui kemampuan manusia pada umumnya [3], [4], [42].

Sistem inspeksi berbasis pengolahan citra pada umumnya terdiri atas beberapa tahap: (1) akuisisi citra menggunakan kamera, (2) *preprocessing* untuk mengubah format, membersihkan, dan menyiapkan data, (3) segmentasi dan ekstraksi fitur, (4) klasifikasi berbasis *machine learning*, dan (5) pengambilan keputusan berdasarkan hasil klasifikasi; setiap tahap memengaruhi akurasi dan kecepatan sistem secara keseluruhan [3], [4], [42]. Pada sistem ini, akuisisi dilakukan oleh kamera industri Hikrobot `MV-CE050-30UC` [39] melalui MVS SDK dengan format `BayerGR8` dan *binning* perangkat keras 2×2 sehingga resolusi efektif menjadi 1296×972 piksel, waktu *exposure* 8 ms, dan *gain* 0 dB (lihat Subbab 3.2.2 dan Subbab 4.1.1). Deteksi dilakukan oleh YOLO26 (Subbab 2.3). Sudut orientasi tidak diperoleh langsung dari jaringan saraf, tetapi dari estimator geometri berbasis analisis komponen utama (*principal component analysis*, PCA) yang diterapkan pada ROI hasil deteksi, sebagaimana diuraikan pada Subbab 2.2.2 dan sejalan dengan pendekatan deteksi hibrida dua tahap pada inspeksi kapasitor [44].

### 2.2.1 Pemetaan Piksel ke Koordinat Konveyor dengan *Homography* 3×3

Posisi benda pada citra dinyatakan dalam koordinat piksel $(u, v)$, sedangkan manipulator memerlukan koordinat metrik pada bidang konveyor. Apabila permukaan konveyor berupa bidang datar dan kamera memandangnya secara miring, hubungan kedua koordinat itu berupa transformasi proyektif (*homography*) yang direpresentasikan oleh matriks $3 \times 3$ bernilai homogen [37]:

$$
\lambda
\begin{bmatrix} X \\ Y \\ 1 \end{bmatrix}
=
\begin{bmatrix}
h_{11} & h_{12} & h_{13} \\
h_{21} & h_{22} & h_{23} \\
h_{31} & h_{32} & h_{33}
\end{bmatrix}
\begin{bmatrix} u \\ v \\ 1 \end{bmatrix},
\qquad
X = \frac{h_{11}u + h_{12}v + h_{13}}{h_{31}u + h_{32}v + h_{33}},
\quad
Y = \frac{h_{21}u + h_{22}v + h_{23}}{h_{31}u + h_{32}v + h_{33}}
\qquad \text{(2.1)}
$$

dengan $(u, v)$ adalah koordinat pusat massa objek pada citra (piksel), $(X, Y)$ adalah koordinat pada bidang konveyor (mm), $\lambda$ adalah faktor skala homogen (tanpa satuan), dan $h_{ij}$ adalah elemen matriks $\mathbf{H}$ (tanpa satuan, ditentukan hingga faktor skala sehingga memiliki delapan derajat kebebasan). Delapan derajat kebebasan tersebut dapat ditentukan dari empat pasangan titik non-kolinear atau lebih; pada kasus lebih dari empat pasangan, solusi dicari secara kuadrat terkecil dan *error* residunya dilaporkan sebagai *error* akar rata-rata kuadrat (RMS) dalam milimeter [37]. Pada sistem ini, kalibrasi menggunakan titik acuan piksel–milimeter dan menghasilkan *error* RMS sebesar 0,1192 mm (Subbab 4.1.7). Apabila kamera tegak lurus terhadap bidang konveyor, matriks tereduksi menjadi skala per sumbu ditambah *offset*, yang tersedia pula sebagai mode alternatif pada perangkat lunak. Perhitungan pemetaan dilakukan pada komputer *host*, bukan pada mikrokontroler; paket perintah yang dikirim ke mikrokontroler telah memuat koordinat dalam satuan 0,1 mm (Subbab 2.9). Hubungan geometri antara bidang citra miring dan bidang konveyor metrik melalui matriks homografi $\mathbf{H}$ diilustrasikan pada Gambar 2.2.

![Gambar 2.2 Ilustrasi pemetaan proyektif (*homography*) $3 \times 3$ dari koordinat piksel $(u, v)$ ke koordinat bidang konveyor $(X, Y)$ dalam milimeter.](figures/g2_1_homography_plane.png){width=13cm}

### 2.2.2 Estimasi Sudut Orientasi dengan PCA

Estimasi orientasi dilakukan pada ROI berpenyangga (`extract_padded_roi`) di sekeliling *bounding box* horizontal (HBB) hasil deteksi. Bidang latar diestimasi dari piksel tepi ROI sehingga selisih terhadap latar (`BG_DIFF`) memisahkan badan kapasitor dari permukaan konveyor tanpa terganggu variasi iluminasi linear. Dari citra selisih diperoleh momen citra $m_{pq}$ dan momen pusat $\mu_{pq}$, dengan pusat massa $\bar{x} = m_{10}/m_{00}$ dan $\bar{y} = m_{01}/m_{00}$. Sumbu utama (komponen utama pertama) distribusi massa membentuk sudut terhadap sumbu $x$ citra sebesar [38], [48]:

$$
\theta = \frac{1}{2}\,\operatorname{atan2}\!\left(2\mu_{11},\; \mu_{20} - \mu_{02}\right)
\qquad \text{(2.2)}
$$

dengan $\mu_{11}$, $\mu_{20}$, dan $\mu_{02}$ adalah momen pusat orde dua (piksel$^2$), dan $\theta$ adalah sudut sumbu utama (rad) pada sistem koordinat citra dengan sumbu $y$ ke bawah. Vektor satuan sumbu utama ialah $\mathbf{u} = (\cos\theta, \sin\theta)$. Karena PCA hanya menentukan sumbu tak berarah, ambiguitas $180^\circ$ diselesaikan dengan membandingkan massa piksel pada kedua sisi pusat. Setiap piksel diproyeksikan ke sumbu utama, $s_i = (x_i - \bar{x})u_x + (y_i - \bar{y})u_y$, dan kedua ujung sumbu (di luar zona tengah selebar 15% dari rentang proyeksi) dibandingkan. Sisi yang bermassa lebih kecil, yakni sisi kaki yang meruncing (`taper_mass`), ditetapkan sebagai ujung depan (*lead*) apabila rasio massa sedikit-dikitnya 1,45; apabila rasio lebih kecil, kecerahan rata-rata kedua sisi digunakan sebagai penentu cadangan. Bila ujung depan berada pada sisi negatif, $\mathbf{u}$ dibalik tanda. Tahapan ekstraksi sumbu utama PCA pada ROI berpenyangga dan disambiguasi arah $180^\circ$ menggunakan rasio massa ujung ditunjukkan pada Gambar 2.3.

![Gambar 2.3 Prinsip estimasi sudut orientasi kapasitor polar berbasis PCA pada ROI berpenyangga dan disambiguasi $180^\circ$ menggunakan rasio massa ujung (`taper_mass`).](figures/g2_2_elco_orientation_pca.png){width=13cm}

Sudut dinyatakan dengan konvensi kompas searah jarum jam (CW), yaitu $0^\circ$ menunjuk ke atas citra, $90^\circ$ ke kanan, $180^\circ$ ke bawah, dan $270^\circ$ ke kiri. Koreksi yang diperlukan adalah putaran searah jarum jam dari sudut aktual menuju sudut referensi:

$$
\psi = \left[\operatorname{atan2}(u_x, -u_y)\cdot\tfrac{180^\circ}{\pi}\right] \bmod 360^\circ,
\qquad
\kappa = (\psi_{\mathrm{ref}} - \psi) \bmod 360^\circ
\qquad \text{(2.3)}
$$

dengan $\psi$ adalah sudut orientasi kompas kapasitor (derajat), $\psi_{\mathrm{ref}} = 0{,}0^\circ$ adalah sudut referensi orientasi benar (kaki menghadap ke atas), dan $\kappa$ adalah koreksi CW (derajat) dengan $0^\circ \le \kappa < 360^\circ$. Sebelum dikirim ke mikrokontroler, koreksi dilipat ke rentang bertanda $[-180^\circ, +180^\circ]$, sehingga sumbu $R$ selalu memutar melalui jalur terpendek dan koreksi tidak terbatas pada kelipatan $90^\circ$ maupun $180^\circ$ (Subbab 2.9 dan 2.11). Karena PCA menghasilkan sudut kontinu, estimator dapat menangani orientasi diagonal; ketahanannya terhadap pembalikan $180^\circ$ antarbingkai diperkuat oleh median sirkular [49] pada *tracker*, yaitu nilai kandidat sudut yang meminimalkan $\sum_j \min\!\left(|a-b_j|,\, 360^\circ - |a-b_j|\right)$ terhadap sampel $b_j$ (Subbab 2.4.2). Perbandingan resolusi estimasi sudut kontinu berbasis PCA terhadap pendekatan diskret empat kelas ditunjukkan pada Gambar 2.4.

![Gambar 2.4 Perbandingan estimasi sudut orientasi diskret empat kelas terhadap estimasi sudut kontinu berbasis PCA pada orientasi diagonal.](figures/g2_3_angle_discretization_vs_pca.png){width=13cm}

## 2.3 YOLO26 dan Strategi Optimasi Inferensi

*You Only Look Once* (YOLO) adalah algoritma deteksi berbasis *deep learning* dengan pendekatan *single-stage*, yaitu memprediksi lokasi dan kelas objek dalam satu lintasan jaringan sehingga deteksi *real-time* berkecepatan tinggi dapat dicapai [6], [7], [45], [46]. Setiap deteksi pada keluaran akhir dapat dinyatakan sebagai satu baris:

$$
\mathbf{d}_i = \left(x_{1,i},\, y_{1,i},\, x_{2,i},\, y_{2,i},\, s_i,\, c_i\right)
\qquad \text{(2.4)}
$$

dengan $(x_{1,i}, y_{1,i})$ dan $(x_{2,i}, y_{2,i})$ adalah sudut kiri-atas dan kanan-bawah HBB (piksel), $s_i \in [0,1]$ adalah skor *confidence* (tanpa satuan), dan $c_i$ adalah indeks kelas. Susunan enam kolom ini identik dengan baris keluaran fungsi *post-processing* yang digunakan pada program deteksi sistem ini. Sistem memakai tiga kelas, yaitu bukan Elco, Elco berorientasi benar, dan Elco yang memerlukan reorientasi.

### 2.3.1 Arsitektur dan Inovasi YOLO26

YOLO26 adalah generasi terbaru keluarga YOLO yang dikembangkan oleh Ultralytics dan dipublikasikan dalam makalah "Ultralytics YOLO26: Unified Real-Time End-to-End Vision Models" [6]. Model ini memperkenalkan empat inovasi utama.

1. **Inferensi *end-to-end* bebas NMS.** Desain *dual-head* yang berkembang dari pendekatan *consistent dual label assignments* pada YOLOv10 [47] memungkinkan inferensi tanpa *post-processing* *Non-Maximum Suppression* (NMS). Pada versi YOLO terdahulu, NMS merupakan operasi pasca-inferensi yang membatasi kecepatan dan sulit dioptimalkan pada perangkat keras khusus. Eliminasinya menurunkan latensi dan menyederhanakan *pipeline* inferensi [6], [47].
2. **Kepala deteksi tanpa DFL.** *Distribution Focal Loss* (DFL) dihilangkan sehingga kepala deteksi lebih ringan dengan rentang regresi yang tidak dibatasi, tanpa mengorbankan akurasi regresi *bounding box* [6].
3. **Pengoptimal MuSGD.** MuSGD merupakan pengoptimal hibrida yang menggabungkan SGD dengan pembaruan bergaya Muon, diadaptasi dari pelatihan model bahasa besar, untuk mempercepat konvergensi dan menstabilkan pelatihan [6].
4. **STAL (*Small-Target Aware Label Assignment*).** Strategi penugasan label ini menjamin setiap objek kecil memperoleh sedikitnya satu penugasan label positif selama pelatihan [6].

Arsitektur terdiri atas tiga komponen: *backbone* yang mengekstraksi peta fitur pada tiga tingkat resolusi (P3, P4, P5) untuk objek kecil, sedang, dan besar; *neck* PAN-FPN yang menggabungkan informasi antar-skala secara dua arah (*top-down* dan *bottom-up*); dan *dual head* yang terdiri atas *training head* (penugasan label penuh saat pelatihan) serta *inference head* yang dioptimalkan untuk keluaran langsung tanpa NMS [6] (Gambar 2.5). Varian yang dipakai pada penelitian ini adalah `yolo26n` (*nano*), varian terkecil yang dipilih agar inferensi tetap cepat pada GPU kelas konsumen. Bobot terlatih yang digunakan dilatih pada 15 Desember 2026 (Subbab 3.3.3).

![Gambar 2.5 Arsitektur jaringan deteksi objek YOLO26 beserta jalur inferensi *end-to-end* tanpa NMS (*backbone*, *neck* PAN-FPN, dan *dual head*).](figures/g2_4_yolo26_architecture.png){width=13.5cm}

### 2.3.2 Parameter Pelatihan dan Inferensi

Tabel 2.1 merangkum parameter yang memengaruhi akurasi dan kecepatan YOLO26 beserta nilai yang benar-benar digunakan pada sistem ini. Parameter pelatihan bersumber dari skrip pelatihan sistem; parameter yang tidak diatur secara eksplisit mengikuti nilai bawaan pustaka Ultralytics.

Tabel 2.1 Parameter pelatihan dan inferensi YOLO26 beserta nilai yang digunakan pada sistem.

| Aspek | Parameter | Nilai pada sistem | Pengaruh terhadap akurasi dan kecepatan |
|---|---|---|---|
| Model | `model` | `yolo26n` | Bobot awal *pretrained* (*transfer learning*) meningkatkan akurasi pada dataset kecil; varian *nano* menekan latensi |
| Pelatihan | `epochs`, `patience` | 100, 30 | Lebih banyak *epoch* mematangkan model; *early stopping* mencegah pelatihan berlebih |
| Pelatihan | `optimizer`, `lr0` | AdamW, 0,001 | Konvergensi lebih stabil pada dataset kecil; *learning rate* awal terlalu besar menyebabkan tidak konvergen, terlalu kecil memperlambat pelatihan |
| Pelatihan | `batch` | 16 | Gradien lebih stabil; disesuaikan dengan kapasitas VRAM |
| Pelatihan | `imgsz` | 640 | Resolusi lebih tinggi meningkatkan deteksi objek kecil dengan biaya latensi |
| Pelatihan | `weight_decay` | 0,0005 | Regularisasi L2 mencegah *overfitting* pada dataset terbatas |
| Augmentasi | `mosaic`, `close_mosaic` | 1,0; 10 | Menggabungkan empat citra; efektif untuk variasi skala dan posisi, dimatikan pada 10 *epoch* terakhir agar distribusi mendekati citra nyata |
| Augmentasi | `mixup` | 0,1 | Pencampuran citra ringan sebagai regularisasi |
| Augmentasi | `fliplr`, `hsv_s`, `hsv_v` | 0,5; 0,7; 0,4 (bawaan pustaka) | Pembalikan horizontal serta variasi saturasi dan kecerahan meningkatkan ketahanan terhadap pencahayaan |
| Inferensi | `imgsz` | 640 | Ukuran masukan *letterbox* ke jaringan |
| Inferensi | `conf` | 0,55 | Ambang skor; dinaikkan untuk menekan *false positive* |
| Inferensi | `iou` | 0,45 | Ambang tumpang tindih pada jalur *post-processing* konvensional; pengaruhnya bergantung pada mode *end2end* |
| Inferensi | `end2end` | Dinamis (dibaca dari *backend* model) | Mode keluaran satu-ke-satu tanpa NMS bila *backend* mendukungnya |
| Akselerasi | `torch.cuda.CUDAGraph` | FP32 | Menghilangkan *overhead* peluncuran kernel; kecepatan 5,49× pada GPU yang diuji |

Pemilihan `conf=0.55` didasarkan pada kualifikasi: pada konveyor kosong dengan `conf=0.40` ditemukan 9 dari 300 *frame* berisi *false positive*, sehingga ambang dinaikkan menjadi 0,55 (Subbab 4.1.1). Nilai ini merupakan nilai operasional terpilih, bukan rentang eksplorasi.

### 2.3.3 Optimasi Inferensi dengan *CUDA Graph*

Pada sistem operasi Windows dengan *driver* WDDM, eksekusi PyTorch dalam mode *eager* didominasi oleh biaya peluncuran ratusan kernel CUDA kecil, sehingga latensi menjadi tinggi dan berfluktuasi. *CUDA Graph* merekam urutan operasi GPU satu kali, lalu menjalankannya ulang (*replay*) sebagai satu unit sehingga biaya peluncuran kernel hilang [50]. Pada program deteksi sistem ini, seluruh *forward pass* beserta konversi tensor (BGR ke RGB, normalisasi) pada presisi FP32 (`torch.cuda.CUDAGraph`) direkam satu kali untuk setiap bentuk masukan *letterbox*; jika bentuk berubah, perekaman diulang. *Post-processing* memanggil fungsi `non_max_suppression` dengan *flag* `end2end` yang dibaca secara dinamis dari *backend* model, sehingga jalur yang sama bekerja baik untuk keluaran *end-to-end* maupun keluaran yang memerlukan NMS. Apabila perekaman atau *replay* gagal, program kembali ke `model.predict()` standar.

Pada GPU NVIDIA GeForce GTX 1660 Ti, latensi inferensi turun dari 56,53 ms (mode *eager*) menjadi 10,30 ms (rata-rata; P99 = 12,09 ms; 97,1 FPS), yaitu percepatan 5,49×, dengan standar deviasi turun dari 10,14 ms menjadi 0,71 ms dan keluaran identik secara bit terhadap `model.predict()` FP32 (selisih skor $0{,}000000$) (Subbab 4.1.2). Pada uji *soak* langsung 300 *frame*, sistem mencapai 28,86 FPS dengan waktu komputasi aktif 20,05 ms per *frame* tanpa paket hilang pada kamera (Subbab 4.1.1); laju ini dibatasi oleh akuisisi, bukan oleh inferensi.

## 2.4 Sistem Konveyor Industri

Konveyor adalah sistem mekanik yang memindahkan objek dari satu tempat ke tempat lain secara otomatis dan berkelanjutan. Konveyor banyak digunakan pada industri manufaktur untuk meningkatkan efisiensi produksi dan mengurangi keterlibatan manusia. Integrasi sensor dan kendali memungkinkan sortasi otomatis berbasis data secara *real-time* [11], [12], [62].

Pada tugas akhir ini, konveyor mengangkut kapasitor dari area masukan menuju area deteksi dan berakhir di area keluaran atau jig. Motor konveyor dikendalikan sepenuhnya oleh PLC (Subbab 2.7) dan berada di luar lingkar kendali mikrokontroler STM32: PLC menghidupkan dan menghentikan sabuk berdasarkan sensor, perintah *start*/*stop*, rangkaian *emergency stop*, dan status siap dari manipulator. Jenis dan model motor konveyor ditetapkan berdasarkan perangkat terpasang pada sel kerja dan tidak dirinci pada dokumen spesifikasi mekanik manipulator. Pemisahan ini penting: dua sensor magnetik AS5600 pada sistem ini hanya dipasang pada sumbu translasi manipulator, yaitu $X$ dan $Z$, serta tidak digunakan untuk mengukur kecepatan sabuk atau posisi konveyor (Subbab 2.8). Posisi longitudinal benda pada konveyor tidak dikoreksi oleh sumbu manipulator tersendiri, tetapi dikendalikan dengan menghentikan sabuk pada posisi ambil (Subbab 2.7 dan 2.11).

Manipulator tidak menggunakan pengendali posisi *closed-loop* kontinu (PID/FOC) untuk mengoreksi posisi selama bergerak. Gerak dibangkitkan secara *open-loop* melalui pulsa STEP/DIR ke *driver* motor langkah, sedangkan encoder AS5600 menutup lingkar pengawasan (*supervisory / fault-detection loop*) yang membandingkan gerak aktual terhadap langkah perintah dan menghentikan sumbu sambil mengunci *fault* bila terdeteksi kehilangan langkah (Subbab 2.8).

### 2.4.1 Alur Kerja Sel Sortasi

Alur sel kerja yang dirancang adalah sebagai berikut: benda masuk pada konveyor, kamera mendeteksinya dan menghitung koordinat serta sudut orientasi, sistem membuat keputusan per kelas, dan manipulator mengambil benda yang memerlukan tindakan. Kelas Elco berorientasi benar dilewatkan tanpa pengambilan secara bawaan (*pass-through*); Elco yang memerlukan reorientasi diambil, diputar, lalu ditempatkan sebagai benda lulus; dan benda bukan Elco diambil lalu ditempatkan pada tempat penolakan. Opsi pengambilan benda yang lulus tetap tersedia melalui opsi perangkat lunak.

### 2.4.2 Pelacakan Objek (*Tracker*)

Satu benda tampil pada banyak *frame* sehingga diperlukan *tracker* yang menetapkan identitas yang sama selama benda melintas, mengurangi pengiriman ganda, dan meredam deteksi sesaat yang keliru. `ConveyorTracker` pada sistem ini mendukung empat arah gerak benda (bawaan: kiri ke kanan), menetapkan ID objek per lintasan, dan menggabungkan estimasi sudut antarbingkai dengan median sirkular [49] agar tahan terhadap pembalikan $180^\circ$ pada satu *frame* dan *wrap-around* $359^\circ/1^\circ$. Klasifikasi akhir benar atau perlu reorientasi diputuskan pada tracker dengan toleransi deviasi $|\Delta\psi| < 15^\circ$ terhadap referensi (Subbab 3.3.6). Perintah yang perlu dikirim dimasukkan ke *queue* FIFO sisi *host* berkapasitas 16 dan dikirim satu per satu ketika mikrokontroler siap serta tidak ada perintah yang sedang diproses. *Confidence* deteksi digunakan di sisi *host* dan tidak dikirim dalam paket protokol.

## 2.5 Mikrokontroler STM32H723ZET6 dan Papan SKR Octopus Pro V1.1

Pengendali gerak sistem ini adalah mikrokontroler **STM32H723ZET6** dari STMicroelectronics yang terpasang pada papan **BIGTREETECH SKR Octopus Pro V1.1** [36] (Gambar 2.6). STM32H723 termasuk seri STM32H7 berinti Arm Cortex-M7 32-bit dengan unit titik mengambang dan memori terintegrasi yang besar [9], [35]. Kombinasi ini menggantikan konfigurasi awal berbasis papan NUCLEO-F446RE (Cortex-M4); perangkat keras dan contoh F446RE kini diarsipkan, dan modul NUCLEO hanya dapat dipakai sebagai probe SWD (bagian ST-LINK) dengan target F446RE dipisahkan (Subbab 3.4.1). Perlu dicatat bahwa varian yang digunakan adalah STM32H723**ZE**T6 (Flash fisik 512 KB), bukan varian dengan Flash 1 MB [9].

![Gambar 2.6 Papan pengendali BIGTREETECH SKR Octopus Pro V1.1 berbasis STM32H723ZET6.](figures/orig/g2_3_skr_octopus_pro.jpg){width=10cm}

Dengan konfigurasi CubeMX proyek (`MotionFirmware.ioc`), osilator eksternal (HSE) berfrekuensi 25 MHz digunakan untuk menghasilkan frekuensi sistem (SYSCLK) **400 MHz**, dengan HCLK 200 MHz serta APB1 dan APB2 masing-masing 100 MHz. Frekuensi ini adalah nilai konfigurasi aktual, bukan frekuensi maksimum yang diizinkan keluarga perangkat [9], [35]. Tabel 2.2 merangkum peta memori yang digunakan oleh *linker script* proyek.

Tabel 2.2 Peta memori STM32H723ZET6 pada *linker script* proyek.

| Wilayah | Kapasitas | Penggunaan |
|---|---|---|
| Flash aplikasi | 384 KB | Kode dan data konstan firmware |
| `CAL_FLASH` | 128 KB | Kalibrasi, termasuk tabel linearisasi encoder (Sektor 3) |
| DTCM | 128 KB | Data waktu-kritis berlatensi rendah |
| RAM D1 | 320 KB | Memori utama aplikasi |
| RAM D2 | 32 KB | Cadangan periferal |
| RAM D3 | 16 KB | Domain daya rendah |
| ITCM | 64 KB | Kode waktu-kritis |

Sumber: konfigurasi peta memori *linker* STM32H723ZET6 (Subbab 3.4.1).

Pada papan SKR Octopus Pro V1.1 [36], mikrokontroler terhubung ke tiga modul driver TMC2240 melalui satu bus SPI bersama dan jalur STEP/DIR/EN tersendiri, serta mengeluarkan konektor untuk dua bus I²C encoder, port *emergency stop* dan sensor, keluaran pemanas (*heater*) yang dipakai sebagai keluaran sinyal diskret, serta antarmuka komunikasi UART dan USB (Subbab 3.4). Antarmuka komunikasi *host* adalah USART2 (J26: PD5 sebagai TX dan PD6 sebagai RX, tingkat logika 3,3 V, 115200 bit/s, 8N1) atau USB-C CDC (PA11/PA12). Log diagnostik berformat NDJSON dikirim melalui SEGGER RTT [40] sehingga data biner protokol dan log manusia terpisah. Diagram blok arsitektur perangkat keras STM32H723ZET6 pada papan SKR Octopus Pro V1.1 beserta antarmuka periferalnya disajikan pada Gambar 2.7.

![Gambar 2.7 Diagram blok arsitektur perangkat keras STM32H723ZET6 pada papan BIGTREETECH SKR Octopus Pro V1.1 beserta antarmuka *driver* TMC2240, *encoder* AS5600, *interlock* PLC, dan tautan komunikasi.](figures/g2_5_stm32_octopus_system.png){width=13.5cm}

Perangkat lunak dikembangkan dengan STM32CubeMX untuk pembangkitan konfigurasi periferal dan *Hardware Abstraction Layer* (HAL) STM32H7, bahasa C11, serta sistem *build* CMake dengan kompilator GCC `arm-none-eabi-gcc`. Dua profil aplikasi tersedia pada proyek: `xz_firmware` sebagai profil desain final yang dipilih eksplisit, dan `motion_diagnostics` sebagai profil bawaan untuk diagnostik dan kualifikasi gerak (Subbab 3.6.1).

## 2.6 Arsitektur Firmware *Bare-Metal*, ISR, DMA, dan *Watchdog*

### 2.6.1 *Superloop* Kooperatif

Firmware desain final (`xz_firmware`) tidak memakai *real-time operating system* (RTOS). Struktur programnya adalah *superloop* kooperatif: fungsi `main()` menginisialisasi periferal, lalu berulang kali memanggil `fw_app_poll()`. Fungsi ini secara bergiliran melayani subsistem komunikasi, pembacaan encoder, pembacaan masukan PLC, dan *sequencer* gerak berbasis mesin keadaan hingga (*finite-state machine*, FSM). Pekerjaan yang terikat waktu secara keras tidak dilakukan di dalam *superloop*, tetapi pada rutinitas layanan interupsi (*interrupt service routine*, ISR) yang pendek [56]. Pendekatan kooperatif hibrida ini dipilih karena seluruh tugas bersifat periodik dan berdurasi pendek, waktu respons terburuk dapat dianalisis dari urutan pemanggilan, serta tidak ada kebutuhan *preemption* antar-tugas [56]; *real-time operating system* (RTOS) seperti FreeRTOS hanya dicatat sebagai opsi pengembangan lanjutan dan tidak dipakai pada firmware ini.

Layanan periodik di dalam *superloop* dijalankan dengan periode tertentu: pengambilan sampel encoder setiap 2 ms, pemeriksaan kesehatan sensor setiap 100 ms, dan data encoder dianggap *stale* bila lebih tua dari 50 ms (Subbab 3.4.3).

### 2.6.2 ISR Pembangkit Pulsa dan Penerimaan UART

Tabel 2.3 merangkum sumber interupsi dan pembagian kerja antara ISR dan *foreground*.

Tabel 2.3 Sumber interupsi dan pembagian kerja pada firmware `xz_firmware`.

| Sumber | Fungsi | Pekerjaan pada ISR | Pekerjaan pada *foreground* |
|---|---|---|---|
| `TIM5` | Pulsa STEP sumbu $X$ (`MOTOR0`) | Membangkitkan pulsa langkah sesuai profil trapesium | Menetapkan target, kecepatan, dan percepatan |
| `TIM2` | Pulsa STEP sumbu $Z$ (`MOTOR1`) | Idem | Idem |
| `TIM23` | Pulsa STEP sumbu $R$ (`MOTOR2_1`) | Idem | Idem |
| `USART2` (RXNE) | Penerimaan paket dari *host* | Menyimpan setiap byte ke *ring buffer* RX 256 byte; melayani *queue* TX empat slot | Mengurai paket, memeriksa CRC dan rentang, menjalankan perintah |

Sumber: arsitektur firmware kendali manipulator (Subbab 3.6.1).

Setiap driver sumbu memiliki *hardware timer* sendiri [35] sehingga ketiga sumbu dapat bergerak serentak tanpa saling mengganggu. ISR pembangkit pulsa hanya memperbarui keadaan langkah; pemilihan perintah, validasi batas, dan penanganan kesalahan dilakukan di *foreground*. Pada jalur UART, setiap byte yang tiba memicu interupsi RXNE dan disalin ke *ring buffer* 256 byte; *foreground* mengosongkan *buffer* tersebut dan menyusun paket 18 byte. *Buffer overflow* dan byte yang terbuang dihitung oleh penghitung kesalahan sehingga tidak terjadi kehilangan data tersembunyi.

### 2.6.3 DMA pada Profil Diagnostik

*Direct Memory Access* (DMA) adalah fitur perangkat keras yang memindahkan data antara periferal dan memori tanpa keterlibatan CPU per byte [35]. Pada profil `motion_diagnostics`, jalur UART memakai DMA: `DMA1_Stream0` untuk penerimaan dan `DMA1_Stream1` untuk pengiriman, sehingga CPU tidak menangani setiap byte pada aliran data diagnostik yang deras (Subbab 3.4.4). Pada profil desain final `xz_firmware`, DMA tidak dipakai untuk jalur UART aplikasi karena paket perintah hanya 18 byte dengan laju rendah: pada 115200 bit/s, satu paket memerlukan sekitar 1,56 ms (Persamaan 2.7), sehingga ISR RXNE dan *buffer* 256 byte sudah memadai dan lebih sederhana untuk dianalisis. Perbedaan kedua profil ini perlu dijelaskan secara eksplisit karena keduanya hidup berdampingan pada satu proyek.

### 2.6.4 *Watchdog* Empat Subsistem

Untuk mencegah kegagalan senyap (*hang*), firmware menerapkan pengawasan keaktifan (*liveness*) pada empat subsistem: `SEQ` (*sequencer*), `ENCODER`, `PLC`, dan `COMMS` [56]. Setiap subsistem harus melapor ke pengawas dalam tenggat 250 ms. Penyegaran *watchdog* perangkat keras `IWDG1` (periode sekitar 1 s) [35] dilakukan oleh *foreground* hanya apabila keempat subsistem telah melapor; apabila salah satu berhenti melapor, penyegaran dihentikan sehingga *watchdog* mereset mikrokontroler [56]. Pengawas keaktifan tidak menggantikan fungsi keselamatan perangkat keras: pengawas hanya mendeteksi *firmware* yang macet, bukan kondisi bahaya fisik.

## 2.7 PLC Panasonic FP0H-C32T dan *Interlock* Digital Diskret

### 2.7.1 PLC Panasonic FP0H-C32T

*Programmable Logic Controller* (PLC) adalah perangkat komputasi industri untuk mengendalikan proses otomasi secara *real-time* [10], [62]. Sistem ini menggunakan PLC Panasonic seri **FP0H-C32T** (Gambar 2.8) sebagai pengendali subsistem konveyor; program *ladder* IEC 61131-3 disusun untuk lingkungan **Control FPWIN Pro7** [10]. FP0H-C32T merupakan *compact* PLC 24 V DC dengan 16 masukan digital (`X0`–`XF`) dan 16 keluaran transistor tipe *sinking* (`Y000`–`Y00F`) yang menjalankan logika berulang melalui siklus *scan* (penyegaran masukan, eksekusi program, penyegaran keluaran) dan diprogram dengan *Ladder Diagram* (LD) [10].

![Gambar 2.8 PLC Panasonic FP0H-C32T (foto unit fisik menyusul menggantikan ilustrasi arsip).](figures/orig/g2_4_plc_omron_cp2e.png){width=9cm}

### 2.7.2 *Interlock* Diskret antara STM32 dan PLC

PLC dan STM32 dihubungkan melalui sinyal I/O diskret 24 V yang terisolasi galvanik, tanpa jaringan data. Pemisahan tingkat tegangan diperlukan karena PLC bekerja pada 24 V, sedangkan I/O mikrokontroler bertegangan 3,3 V. Isolasi galvanik dicapai melalui modul relai 24 V 4-kanal (*sinking* dengan `COM1`–`COM4` = 0 V lapangan dan `COM` masukan PLC = +24 V lapangan) serta kontak kering relai panel. Tabel 2.4 merangkum jalur sinyal sistem desain final.

Tabel 2.4 Jalur sinyal *interlock* antara STM32 dan PLC Panasonic FP0H-C32T.

| Sinyal | Arah | Sisi STM32 | Sisi PLC (`FP0H-C32T`) | Polaritas dan isolasi |
|---|---|---|---|---|
| Klasifikasi Kapasitor (`I_Cap`) | STM32 → PLC | `PA0` melalui keluaran `HE0−` (J64, CH1) | Masukan `X0` | Pulsa 1 s; relai 24 V aktif rendah (`H/L = L`) |
| Permintaan vakum (`I_Vac`) | STM32 → PLC | `PA3` melalui keluaran `HE1−` (J64, CH2) | Masukan `X4` → `Y000` | Relai 24 V; batas ON keras 15 s di firmware |
| Klasifikasi Non-Kapasitor (`I_NonCap`) | STM32 → PLC | `PB0` melalui keluaran `HE2−` (J64, CH3) | Masukan `X2` | Pulsa 1 s; relai 24 V aktif rendah |
| *Ready* / Safe-Z (`I_MCU_Rdy`) | STM32 → PLC | `PB11` melalui keluaran `HE3−` (J64, CH4) | Masukan `X3` | HIGH saat siap (`XZ_BOARD_PLC_READY_ON_HE3=1`); relai 24 V |
| *Trigger* (benda berhenti dan stabil) | PLC → STM32 | `PG11` (J33/`STOP3`) | Keluaran `Y004` (`O_PG11`), kontak kering relai panel | Aktif rendah; terisolasi melalui kontak kering relai |
| *Emergency stop* firmware | Eksternal → STM32 | `PG15` (J34/`STOP7`) | – | Pemasukan ke firmware untuk menghentikan gerak |
| Batas $Z$ (sensor induktif PNP) | Sensor → STM32 | `PC5` (J40/`PROBE`) | – | PNP 24 V diisolasi optokopler `EL357C` ke 3,3 V |

Sumber: spesifikasi perkabelan dan *interlock* PLC sistem (Subbab 3.4.5).

Urutan serah-terima (*handshake*) pada saat manipulator melayani satu benda kapasitor adalah sebagai berikut. (1) Konveyor berjalan secara umpan kontinu (*continuous feed*) segera setelah PLC berada pada mode `RUN` (tanpa tombol *Start*/*Stop*/*E-Stop* panel; pemutusan daya dilakukan melalui sakelar utama). Apabila manipulator sudah menyelesaikan *homing* dan dalam keadaan sehat, `PB11` (`HE3−` → `X3`) bernilai tinggi pada keadaan `READY`, `MOVE_X_PICK`, dan `WAIT_PLC` bila *trigger* wajib. (2) Saat penglihatan mendeteksi kapasitor, STM32 mengirim pulsa 1 s pada `PA0` (`HE0−` → `X0`) sehingga PLC mengunci siklus kapasitor. Ketika Sensor 2 (`X1`) mendeteksi benda di bawah *boom*, PLC menghentikan konveyor (`Y003` OFF), menunggu stabilisasi `T_Settle = 80 ms`, lalu mengaktifkan `Y004` (`O_PG11`) hanya bila `X3` (`I_MCU_Rdy`) sedang ON sehingga `PG11` turun ke tingkat rendah. (3) Setelah *debounce* 8 ms, *sequencer* menurunkan sumbu $Z$ dan menurunkan `PB11` (`X3` OFF), yang mengunci sinyal pengakuan (*ACK*) di PLC dan menahan konveyor sampai urutan `RETURN_STANDBY` selesai. (4) Setelah manipulator kembali ke posisi siaga, `PB11` (`X3`) dinaikkan kembali, konveyor berjalan selama `3,5 s` (`T_GoSilB`) menuju Silinder B (`Y002`, dorong `4 s` + tarik `0,5 s`), lalu konveyor kembali ke umpan kontinu. Untuk benda non-kapasitor (`PB0`/`HE2−` → `X2`), konveyor berjalan `2,5 s` (`T_GoSilA`) lalu berhenti untuk Silinder A (`Y001`, dorong `5 s` + tarik `0,5 s`). Apabila *trigger* tidak datang dalam 10 detik, perintah dibatalkan dengan status `CANCELLED`, ID objek dilupakan, dan manipulator parkir kembali (Subbab 3.6.3).

Parameter *timer* IEC 61131-3 `TON` pada *ladder* (`T_Settle` 80 ms, `T_GoSilA` 2,5 s, `T_SilA` 5 s, `T_RetSilA` 0,5 s, `T_GoSilB` 3,5 s, `T_SilB` 4 s, dan `T_RetSilB` 0,5 s) telah diverifikasi melalui 5 skenario simulasi otomatis `rungkit` dan dapat disetel ulang sesuai kecepatan sabuk aktual di lapangan (Subbab 3.6.4).

### 2.7.3 Alasan Pemakaian I/O Diskret dan Bukan Modbus TCP/IP

Modbus adalah protokol komunikasi *master-slave* yang pertama kali dikembangkan oleh Modicon pada 1979; Modbus TCP/IP membungkusnya dalam paket TCP/IP pada jaringan Ethernet dengan porta bawaan 502 dan akses ke register *holding*, *coil*, dan register masukan [41]. Pada tahap perencanaan awal tesis, Modbus TCP/IP diusulkan sebagai jalur komputer–PLC. Namun, jalur tersebut tidak diimplementasikan pada sistem akhir, dan tidak ada SCADA yang dipakai. Jalur data aktual adalah *host* ke STM32 melalui UART (Subbab 2.9), sedangkan sinkronisasi fisik STM32 dan PLC dilakukan melalui I/O diskret. Pertimbangan perancangannya adalah:

1. sinyal serah-terima bersifat biner dan menuntut latensi yang dapat diprediksi, sehingga kabel langsung lebih sederhana daripada jaringan beserta tumpukan protokolnya;
2. tidak ada ketergantungan terhadap komputer *host* pada rantai penghentian dan pengaktifan sabuk, sehingga sel tetap dapat berada pada keadaan aman bila perangkat lunak *host* berhenti;
3. isolasi galvanik antara 24 V dan 3,3 V dapat dicapai dengan komponen murah (relay dan kontak kering); dan
4. mikrokontroler tidak perlu menjalankan tumpukan Ethernet sehingga ruang kode dan beban pemrosesan terpusat pada kendali gerak.

PLC tidak dihubungkan ke jaringan sebagai perantara PC–aktuator; perannya terbatas pada konveyor, sensor, dan sinyal *start*/*stop*/*emergency stop*.

## 2.8 Encoder Magnetik AS5600 dan Kalibrasi LUT

AS5600 adalah encoder magnetik rotari absolut 12-bit yang dikembangkan oleh ams-OSRAM (kini bagian dari Infineon) [14] (Gambar 2.9). Sensor bekerja berdasarkan efek Hall untuk membaca sudut medan magnet diametral dari magnet yang diletakkan di atas chip tanpa kontak, dan mengukur putaran penuh $360^\circ$ dengan resolusi 12-bit, yaitu 4096 cacahan per putaran. Antarmuka I²C-nya menggunakan alamat 7-bit tetap `0x36`, sehingga dua sensor tidak dapat berbagi satu bus. Sensor ini tahan terhadap debu sehingga cocok untuk lingkungan industri [14]. Resolusi sudut dan resolusi linearnya adalah:

![Gambar 2.9 Encoder magnetik AS5600.](figures/orig/g2_5_encoder_as5600.jpg){width=8cm}

$$
\Delta\varphi = \frac{360^\circ}{4096} = 0{,}08789^\circ/\text{cacahan},
\qquad
\Delta d = \frac{L_{\text{rev}}}{4096}
\qquad \text{(2.5)}
$$

dengan $L_{\text{rev}}$ adalah perpindahan linear per putaran poros encoder (mm/putaran): 40 mm untuk sumbu $X$ ($\Delta d = 0{,}00977$ mm) dan 8 mm untuk sumbu $Z$ ($\Delta d = 0{,}00195$ mm).

Pada sistem ini terdapat dua encoder: satu untuk sumbu $X$ pada bus **I²C1** (`PB8`/`PB9`, konektor J73) dan satu untuk sumbu $Z$ pada bus **I²C4** (`PB6`/`PB7`, konektor J43) (Subbab 3.4.3). Sumbu $R$ tidak dilengkapi encoder dan beroperasi *open-loop*. Encoder bukan sensor kecepatan sabuk konveyor. Kekuatan medan magnet dan *air gap* diawasi melalui kontrol *gain* otomatis (AGC): kondisi nominal sumbu $Z$ memiliki AGC = 71, sedangkan celah sumbu $X$ yang semula terlalu jauh diperbaiki dengan *enclosure* cetak 3D baru sehingga AGC turun menjadi 36–38 (Subbab 4.2.1).

### 2.8.1 Linearisasi dengan *Lookup Table* (LUT)

Pembacaan mentah AS5600 memiliki nonlinearitas integral akibat ketidaksempurnaan sentrasi dan homogenitas magnet [51]. Nonlinearitas ini dikoreksi dengan tabel linearisasi (*lookup table*, LUT) harmonik langsung pada mikrokontroler [51], [52] yang disimpan pada Sektor 3 Flash kalibrasi (`CAL_FLASH`, 128 KB). Saat *boot*, firmware memuat LUT dari Flash dan memeriksa kemonotonan tabel; jika tabel tidak valid, firmware memakai LUT identitas. Pembacaan terkoreksi kemudian diteruskan ke *multi-turn unwrap* untuk melacak jumlah putaran dan dirujuk terhadap titik acuan *homing*. Posisi relatif terhadap referensi adalah:

$$
d = \sigma \,\bigl(E_{\text{unwrap}} - E_{\text{ref}}\bigr)\,\frac{L_{\text{rev}}}{4096}
$$

dengan $d$ adalah posisi (mm), $\sigma = \pm 1$ adalah tanda arah, $E_{\text{unwrap}}$ adalah cacahan terkoreksi hasil *unwrap*, dan $E_{\text{ref}}$ adalah cacahan pada titik acuan *homing*. Pembacaan sudut tunggal bukan posisi multi-putaran; posisi absolut sepanjang lintasan hanya sahih setelah *homing* dan *unwrap* (Subbab 3.4.3). Verifikasi pasca-kalibrasi LUT yang terdokumentasi menunjukkan *error* posisi $\pm 0{,}0117$ mm pada sumbu $X$ dan $\pm 0{,}0019$ mm pada sumbu $Z$ (Subbab 4.2.2).

### 2.8.2 Pengawasan *Error* Pengikutan (*Following Error*)

Motor *stepper* dapat kehilangan langkah bila beban melebihi torsi atau percepatan terlalu tinggi, dan firmware tidak mengetahuinya bila hanya mengandalkan hitungan pulsa [53]. Encoder dipakai untuk mengawasi hal ini. Untuk perpindahan $\Delta S$ mikrolangkah, pertambahan cacahan encoder yang diharapkan adalah:

$$
\Delta E_{\text{exp}} = \sigma\, \Delta S \cdot \frac{4096}{200\,M},
\qquad
e = \Delta E_{\text{aktual}} - \Delta E_{\text{exp}}
\qquad \text{(2.6)}
$$

dengan $M$ adalah jumlah mikrolangkah per langkah penuh ($M = 128$ pada desain final sehingga $200\,M = 25.600$ mikrolangkah/putaran; Subbab 2.10), $\Delta E_{\text{aktual}}$ adalah selisih cacahan terukur, dan $e$ adalah *error* pengikutan (cacahan). Dengan $M = 128$, $\Delta E_{\text{exp}} = 0{,}16\,\Delta S$ cacahan. Fungsi `follow_check()` menghitung $e$ dan membandingkannya dengan batas yang memperhitungkan toleransi, kecepatan, dan *lag* sensor; apabila batas dilampaui tiga sampel berturut-turut, sumbu dihentikan dan *fault* ditahan (*latched*) (Subbab 3.4.3). Mekanisme ini adalah verifikasi dan proteksi, bukan *servo loop*: tidak ada pengendali PID yang mengoreksi posisi berdasarkan encoder, dan apabila validasi rasio cacahan terhadap langkah pada saat *homing* gagal, sumbu beroperasi tanpa umpan balik. Karena itu, keberadaan encoder tidak menjamin presisi posisi mutlak, tetapi memberi kemampuan deteksi kehilangan langkah.

## 2.9 Protokol Komunikasi Serial UART 18-Byte dan CRC16-CCITT

*Universal Asynchronous Receiver Transmitter* (UART) adalah protokol serial asinkron dengan dua jalur utama, TX dan RX, dan tidak memerlukan sinyal *clock* terpisah. Konfigurasi baud, jumlah bit data, dan bit berhenti harus sama pada kedua sisi. Pada sistem ini, komputer *host* dan STM32 berkomunikasi melalui `USART2` pada 115200 bit/s, 8N1 (atau USB-C CDC), dengan paket perintah biner tetap 18 byte (Subbab 3.3.6). Dengan satu bit mulai, 8 bit data, dan satu bit berhenti, setiap byte memakan 10 bit sehingga waktu satu paket adalah:

$$
T_{\text{paket}} = \frac{18 \times 10}{115200} \approx 1{,}56\ \text{ms}
\qquad \text{(2.7)}
$$

dengan $T_{\text{paket}}$ adalah waktu transmisi satu paket (ms). Nilai ini jauh lebih kecil daripada periode pembaruan benda pada konveyor sehingga jalur UART tidak menjadi *bottleneck*.

### 2.9.1 Format Paket Perintah

Tabel 2.5 menyajikan susunan byte paket perintah (*host* ke STM32). Seluruh bidang multibyte berformat *little-endian*.

Tabel 2.5 Susunan byte paket perintah 18 byte.

| Byte | Bidang | Tipe | Isi dan satuan |
|---|---|---|---|
| 0–1 | Pembuka (*preamble*) | 2×`u8` | `0xAA 0x55` |
| 2 | Perintah | `u8` | `PICK = 0x01`, `STATUS = 0x02`, `ABORT = 0x03`, `HOME = 0x04` |
| 3–4 | ID objek | `u16` | Pengenal benda (ID *tracker* modulo 65.536) |
| 5 | ID kelas | `u8` | 0 = bukan Elco, 1 = Elco benar, 2 = Elco perlu reorientasi |
| 6–7 | Koordinat $X$ | `i16` | 0,1 mm, posisi pada bidang konveyor |
| 8–9 | Koordinat $Y$ | `i16` | 0,1 mm, posisi longitudinal pada konveyor |
| 10–11 | Sudut orientasi | `u16` | 0,1°, rentang 0–3599 |
| 12–13 | Koreksi sudut | `i16` | 0,1°, rentang −1800 hingga 1800 |
| 14–15 | CRC16 | `u16` | CRC-16/CCITT-FALSE atas byte 0–13 |
| 16–17 | Penutup | 2×`u8` | `0x0D 0x0A` |

Sumber: spesifikasi protokol komunikasi serial sistem (Subbab 3.3.6).

Sebagai contoh, *frame* `AA 55 01 01 00 01 DC 05 E8 03 00 00 00 00 9A 74 0D 0A` merepresentasikan perintah `PICK` untuk objek 1, kelas 1, $X = 150{,}0$ mm, $Y = 100{,}0$ mm, sudut $0{,}0^\circ$, dan koreksi $0{,}0^\circ$, dengan CRC `0x749A`. Karena koordinat dan sudut dikirim sebagai bilangan bulat dalam satuan 0,1, *error* kuantisasi maksimum adalah 0,05 mm dan 0,05°. *Confidence* deteksi tidak menjadi bidang paket. Tata letak bidang paket biner 18 *byte* beserta contoh *frame* tersebut diilustrasikan pada Gambar 2.10.

![Gambar 2.10 Struktur *frame* biner protokol komunikasi UART 18 *byte* (*host* ke STM32) beserta pemetaan bidang *little-endian* dan CRC-16/CCITT-FALSE.](figures/g2_6_uart18_frame.png){width=13.5cm}

Bidang $Y$ merupakan posisi longitudinal pada konveyor, bukan koordinat sumbu $Z$ manipulator. Ketinggian aman, kedalaman pengambilan, dan ketinggian pelepasan sumbu $Z$ ditetapkan melalui konfigurasi firmware, dan sistem tidak mengestimasi ketinggian benda dari data citra dua dimensi (Subbab 3.3.6).

### 2.9.2 Pemeriksaan CRC16-CCITT-FALSE dan Validasi Paket

*Cyclic Redundancy Check* (CRC) adalah kode pendeteksi kesalahan yang dihitung sebagai sisa pembagian polinomial dari aliran bit data terhadap polinomial pembangkit [55]. Varian CRC-16/CCITT-FALSE yang dipakai menggunakan polinomial $G(x)$, nilai awal `0xFFFF`, tanpa pencerminan bit masukan atau keluaran, dan nilai XOR akhir nol [55]:

$$
G(x) = x^{16} + x^{12} + x^{5} + 1 \;\; (\text{0x1021})
\qquad \text{(2.8)}
$$

Pada paket perintah, CRC dihitung atas byte 0–13 (termasuk *preamble*) dan disimpan pada byte 14–15. Penerima membuang paket yang CRC, *frame* penutup, atau rentang nilainya tidak valid; bila paket terpotong, penerima melakukan sinkronisasi ulang dengan mencari *preamble* berikutnya dan menerapkan batas waktu antarbyte bawaan 20 ms. Untuk mencegah pemrosesan ganda, penerima menyimpan 16 ID objek terakhir selama 2.000 ms dan menolak paket dengan ID yang sama (Subbab 3.6.1). Validitas paket (kerangka, CRC, rentang) dinilai terlebih dahulu; setelah itu keputusan diterima atau ditolak diambil berdasarkan keadaan mesin (misalnya menolak `PICK` saat manipulator sibuk, belum di-*home*, atau dalam *fault*).

### 2.9.3 Perintah dan Respons

Empat perintah tersedia. `PICK` meminta pengambilan benda; `STATUS` meminta status; `ABORT` membatalkan siklus dan menahan keadaan *FAULT* yang memerlukan `HOME` sehat untuk pemulihan; dan `HOME` memulai urutan *homing*. Setiap perintah dijawab dengan paket biner berpembuka `D3 7E` dan versi protokol 1. Tabel 2.6 menyajikan jenis respons.

Tabel 2.6 Jenis respons biner STM32 ke *host*.

| Tipe | Kode | Ukuran | Fungsi |
|---|---|---|---|
| `COMMAND_RESULT` | `0x81` | 356 byte | Hasil pemrosesan perintah (diterima, ditolak, dibatalkan, atau selesai) beserta gema perintah |
| `HOME_RESULT` | `0x82` | 124 byte | Hasil urutan *homing* tiap sumbu |
| `STATUS` | `0x83` | 116 byte | Keadaan FSM, mask sumbu ter-*home*, dan penghitung kesalahan |

Sumber: spesifikasi protokol komunikasi serial sistem (Subbab 3.3.6).

CRC respons dihitung dengan algoritme yang sama tetapi tidak mencakup *preamble*. Pengujian perangkat lunak (bukan bukti pengiriman fisik) menunjukkan 1.000 dari 1.000 paket valid berhasil di-*encode* dan di-*decode*, 500 dari 500 paket rusak ditolak, *error* kuantisasi maksimum 0,0499 mm dan 0,0500°, dan waktu rata-rata *codec* 11,3 µs (Subbab 4.1.7).

## 2.10 Driver Motor Stepper TMC2240 dan StallGuard4

TMC2240 adalah driver motor langkah (*stepper*) cerdas yang dikembangkan oleh Trinamic Motion Control GmbH (kini bagian dari Analog Devices) dengan tegangan suplai 4,5–36 V [16] (Gambar 2.11). Chip mendukung *microstepping* hingga 256 mikrolangkah per langkah penuh, mode SpreadCycle dan StealthChop untuk operasi senyap, antarmuka SPI untuk konfigurasi dan diagnostik, serta deteksi beban StallGuard4 [16]. Modul TMC2240 yang dipakai (BTT/MKS dengan $R_{\text{REF}} = 12$ kΩ) berspesifikasi **3,0 A puncak / 2,1 A RMS** dan 4,5–36 V DC; perhatikan bahwa 3,0 A adalah arus puncak, bukan arus RMS, dan nilai ini merupakan kemampuan modul, bukan arus operasi yang dikonfigurasi (Subbab 3.4.2). Terdapat tiga modul, satu untuk setiap sumbu.

![Gambar 2.11 Driver motor *stepper* TMC2240.](figures/orig/g2_6_driver_tmc2240.jpg){width=8cm}

### 2.10.1 Dua Jalur: SPI dan STEP/DIR

Penting dibedakan dua jalur pengendalian. **SPI1** (`PA5`/`PA6`/`PA7`, mode 3, 3,125 MHz) digunakan hanya untuk mengonfigurasi arus, mode *chopper*, dan membaca status diagnosis. **Gerakan** dihasilkan melalui jalur **STEP/DIR**: *hardware timer* STM32H723 (`TIM5` untuk $X$, `TIM2` untuk $Z$, `TIM23` untuk $R$) [35] membangkitkan pulsa langkah dan driver menerjemahkan setiap pulsa menjadi satu mikrolangkah [16] (Subbab 3.4.2). Perintah gerak tidak dikirim melalui SPI. Pada desain final, 128 mikrolangkah per langkah penuh digunakan sehingga satu putaran motor 1,8° (200 langkah penuh) setara 25.600 mikrolangkah. Konversi mikrolangkah per satuan perpindahan adalah:

$$
k_{\mu} = \frac{200\,M}{L_{\text{rev}}}
\qquad \text{(2.9)}
$$

dengan $k_\mu$ adalah mikrolangkah per milimeter (µstep/mm) pada sumbu linear dan $L_{\text{rev}}$ adalah perpindahan per putaran motor (mm/putaran). Untuk sumbu $X$ (sabuk GT2 20T, $L_{\text{rev}} = 40$ mm) diperoleh $k_\mu = 640$ µstep/mm, dan untuk sumbu $Z$ (*lead screw* T8×8, $L_{\text{rev}} = 8$ mm) diperoleh $k_\mu = 3.200$ µstep/mm. Untuk sumbu $R$ dengan rasio roda gigi 1:1, 25.600 mikrolangkah/putaran sama dengan 71,11 mikrolangkah per derajat.

### 2.10.2 Homing Tanpa Sensor dengan StallGuard4

StallGuard4 mengukur beban motor melalui gaya gerak listrik balik (*back-EMF*) sehingga penurunan nilai menandakan beban meningkat [16]; prinsip deteksi kehilangan langkah dan *stall* berbasis *back-EMF* pada motor *stepper* juga dianalisis melalui estimasi sudut beban [53]. Firmware menggunakannya untuk *homing* tanpa sensor (*sensorless*): sumbu $Z$ mencari satu ujung (MIN), sumbu $X$ mencari kedua ujung (MIN dan MAX) untuk mengukur rentang, dan pada tiap sumbu encoder diberi referensi setelah ditarik mundur (*retract*) dari ujung. Urutan *homing* adalah `BOOT → UNHOMED → HOME → HOMING_Z → HOMING_X → RETURN_STANDBY → READY`, dan *homing* $Z$ dilakukan sebelum $X$ agar kepala tidak bergeser horizontal pada posisi rendah (Subbab 3.6.2). Sensor induktif PNP pada `PC5` (J40/`PROBE`) tersedia sebagai batas tambahan sumbu $Z$. Perlu dicatat bahwa kalibrasi ambang StallGuard4 dan beban ISR pada 128 mikrolangkah belum dikualifikasi secara penuh (Subbab 3.8.2).

## 2.11 Manipulator Kartesian 3-Sumbu (XZ + R)

Manipulator kartesian adalah robot industri yang bergerak sepanjang sumbu koordinat linear tegak lurus. Konfigurasi XZ menggerakkan sumbu $Z$ (vertikal) yang membawa *carriage* sumbu $X$ (horizontal) sehingga *gripper* dapat menjangkau setiap titik pada bidang XZ [8], [17], [18]. Karena posisi longitudinal benda diatur melalui penghentian konveyor oleh PLC pada posisi ambil, sumbu $Y$ tidak diwujudkan sebagai sumbu manipulator. Derajat kebebasan yang diperlukan, yaitu orientasi sudut kapasitor, diwujudkan oleh satu sumbu rotasi $R$ pada ujung *end-effector*. Konfigurasi ini disebut XZ + R.

### 2.11.1 Parameter Sumbu

Tabel 2.7 merangkum konfigurasi tiap sumbu.

Tabel 2.7 Parameter sumbu manipulator XZ + R.

| Sumbu | Motor (kanal) | Transmisi | $L_{\text{rev}}$ | Resolusi perintah | Panduan | Rentang terukur |
|---|---|---|---|---|---|---|
| $X$ | NEMA 17 `6627T91` (`MOTOR0`), nominal 52 N·cm | Sabuk GT2, puli 20T | 40 mm/putaran | 640 µstep/mm | `MGN12H` | 224,0 mm |
| $Z$ | NEMA 17 `6627T92` (`MOTOR1`), nominal 73 N·cm | *Lead screw* T8×8 | 8 mm/putaran | 3.200 µstep/mm | `HGH15` | 93,6 mm |
| $R$ | NEMA 11 28×28×34 mm (`MOTOR2_1`) | Roda gigi lurus 36T:36T (1:1) | 360°/putaran | 71,11 µstep/° | – | Koreksi kontinu ±180° |

Sumber: spesifikasi perangkat keras dan konfigurasi parameter firmware (Subbab 3.5.2).

Sumbu $R$ adalah motor langkah NEMA 11 yang beroperasi *open-loop* dengan rasio 1:1. Sumbu ini tidak memakai servo mikro PWM. Koreksi sudut yang diterima dari *host* dalam satuan 0,1° (bertanda dan terlipat ke ±180°) dikonversi menjadi mikrolangkah:

$$
N_R = \operatorname{round}\!\left(\kappa_{0{,}1} \cdot \frac{64}{9}\right)
\qquad \text{(2.10)}
$$

dengan $N_R$ adalah jumlah mikrolangkah dan $\kappa_{0{,}1}$ adalah koreksi dalam satuan 0,1°. Sebagai contoh, $90^\circ$ ($\kappa_{0{,}1} = 900$) menghasilkan 6.400 mikrolangkah dan $180^\circ$ ($\kappa_{0{,}1} = 1800$) menghasilkan 12.800 mikrolangkah (Subbab 3.5.2). Koreksi $180^\circ$ merupakan kasus khusus, bukan besaran tetap. Arah fisik putaran sumbu $R$ dan sumbu $Z$ merupakan butir yang masih memerlukan kualifikasi pada sel terpasang (Subbab 3.8.2).

### 2.11.2 *End-effector* Vakum

*End-effector* berupa cangkir hisap vakum (*vacuum suction cup*) yang terhubung ke pompa, dengan katup dikendalikan melalui keluaran diskret mikrokontroler. Cangkir hisap memungkinkan pengambilan kapasitor secara halus dari sabuk karena gaya angkat tersebar pada seluruh permukaan kontak sehingga komponen tidak rusak saat diangkat [19]–[22]. Gaya penahan harus melampaui bobot komponen dengan faktor keamanan:

$$
F_h = \Delta p \cdot A_c \;\ge\; SF \cdot m\,g
\qquad \text{(2.11)}
$$

dengan $F_h$ adalah gaya penahan (N), $\Delta p$ adalah beda tekanan antara udara luar dan ruang cangkir (Pa), $A_c$ adalah luas efektif cangkir (m²), $SF$ adalah faktor keamanan (tanpa satuan), $m$ adalah massa komponen (kg), dan $g$ adalah percepatan gravitasi (m/s²) [20]. Firmware menyalakan vakum setelah sumbu $Z$ mencapai kedalaman ambil, menunggu waktu tahan (*dwell*) 150 ms, baru kemudian mengangkat sumbu $Z$; pelepasan memerlukan 100 ms, dan batas waktu vakum menyala secara kontinu adalah 15 detik. Status keluaran vakum tidak membuktikan bahwa benda terpegang; verifikasi pengambilan harus dilakukan secara terpisah.

### 2.11.3 Gerak, Urutan, dan Keselamatan

Profil kecepatan sumbu berbentuk trapesium (percepatan, kecepatan konstan, perlambatan). Parameter bawaan adalah sumbu $X$ 100 mm/s dan 1.000 mm/s², sumbu $Z$ 15 mm/s dan 150 mm/s², dan sumbu $R$ 360°/s dan 1.200°/s² (Subbab 3.5.2). Urutan satu siklus pengambilan adalah sebagai berikut. Sumbu $X$ bergerak ke posisi pengambilan pada ketinggian aman $Z$; kemudian *sequencer* menunggu *trigger* PLC; sumbu $Z$ turun, vakum dinyalakan, sumbu $Z$ naik; sumbu $R$ memutar benda sesuai koreksi; sumbu $X$ bergerak ke tempat penempatan yang ditetapkan (PASS atau REJECT), sumbu $Z$ turun, vakum dilepas, sumbu $Z$ naik; sistem kembali ke posisi siaga (sumbu $R$ dikembalikan ke nol agar selang vakum tidak terpuntir) dan *READY* dinaikkan kembali. Gerak sumbu $X$ dan $Z$ tidak dilakukan serentak dalam siklus operasi desain final, sehingga benturan dihindari dan sabuk dapat tetap berjalan selama pra-penempatan $X$.

Konfigurasi bawaan firmware bersifat aman: batas gerak belum dikonfirmasi (`bounds_confirmed=false`), mode uji kering aktif (`dry_run=true`), dan *trigger* PLC wajib (`require_plc_trigger=true`); batas gerak yang dikonfigurasi adalah 10,0–213,9 mm untuk sumbu $X$ dan 5,0–88,6 mm untuk sumbu $Z$. Pada konfigurasi bawaan, perintah `PICK` ditolak; setelah batas dikonfirmasi tetapi `dry_run` tetap aktif, sumbu $Z$ tidak turun dan vakum tidak menyala (Subbab 3.6.1).

Pada sumbu $Z$, beban gravitasi ditopang oleh *lead screw*. *Lead screw* T8×8 berlead 8 mm per putaran memiliki sudut ulir yang besar sehingga menurut kriteria penguncian diri ulir daya (*power screw*) pada umumnya tidak dapat diandalkan sebagai penahan beban tanpa daya [58]. Oleh sebab itu, firmware tidak boleh memutus torsi sumbu $Z$ secara otomatis di bawah beban gravitasi tanpa rem atau penahan mekanis, dan ketentuan pengaman fisik terhadap jatuhnya sumbu $Z$ (*anti-drop*) serta interlock daya independen tetap menjadi butir terbuka (Subbab 4.3.4).

Rangka struktur dibuat dari 16 komponen PLA+ cetak 3D: 9 komponen rangka dan 7 komponen kepala `X_Carriage_Optimal` dengan rasio 1:1 36T:36T. Massa kepala sebesar 286,63 g sebagai PLA+ solid (Subbab 3.5.3).

## 2.12 Standar Industri Acuan

Beberapa standar industri digunakan sebagai acuan perancangan dan evaluasi. Penggunaannya dibatasi pada pengacuan (*reference*), bukan sertifikasi kesesuaian. Tabel 2.8 merangkum standar tersebut beserta cakupan dan batas klaimnya.

Tabel 2.8 Standar industri acuan beserta batas klaim.

| Standar | Cakupan | Relevansi pada sistem | Batas klaim |
|---|---|---|---|
| DIN 103 / ISO 2901–2904 [25]–[29] | Profil, dimensi, dan toleransi ulir trapesium | *Lead screw* T8×8 sumbu $Z$ (Tr8, 4-*start*, pitch 2 mm, lead 8 mm) | Penamaan dan geometri ulir; bukan jaminan kelas ketelitian |
| ISO 13050:2022 [30] / profil GT2 [59] | Sabuk timing sinkron metrik berprofil kurvilinear (sistem G, H, R, S) [30]; GT2 adalah profil gigi kurvilinear milik produsen dengan kekakuan non-linear [59] (pitch 2 mm, lebar 6 mm) | Sabuk GT2 pada sumbu $X$ | ISO 13050:2022 dipakai sebagai acuan umum sabuk sinkron kurvilinear metrik; profil GT2 milik produsen dan bukan sertifikasi standar |
| ISO 9283:1998 [31] | Kriteria kinerja manipulator: akurasi dan keterulangan posisi | Evaluasi sumbu $X$ dan $Z$ | **Analogi 1D, bukan sertifikasi**: pengujian meniru konsep akurasi dan keterulangan sepanjang satu sumbu, tidak mengikuti rangkaian lima pose standar |
| ISO 10218-1:2025 [32] | Persyaratan keselamatan robot industri | Acuan desain *emergency stop* dan interlock | Tidak ada klaim kesesuaian; *E-stop* berbasis perangkat lunak belum bersertifikat, dan interlock PLC belum dikualifikasi sebagai perangkat keras keselamatan |
| NEMA ICS 16-2001 [33] | Motor dan kendali gerak/posisi, termasuk ukuran rangka | Motor NEMA 17 (sumbu $X$, $Z$) dan NEMA 11 (sumbu $R$) | Ukuran rangka; torsi nominal mengikuti lembar data motor |
| IPC-A-610J [34] | Kriteria penerimaan rakitan elektronik, termasuk orientasi komponen berpolaritas (Sec. 7.1.1 & Sec. 8.2) | Dasar kriteria keberhasilan sortasi orientasi | Acuan konseptual untuk kriteria penerimaan; bukan inspeksi rakitan bersertifikat |

### 2.12.1 Standar Mekanis

DIN 103 menetapkan profil ulir trapesium metrik dan ISO 2901–2904 merupakan padanan internasionalnya: ISO 2901:2016 (profil dasar), ISO 2902:2016 (rencana umum), ISO 2903:2016 (toleransi), dan ISO 2904:2020 (dimensi dasar) [25]–[29]. Sumbu $Z$ memakai ulir Tr8 empat *start* dengan pitch 2 mm per *start* sehingga lead 8 mm per putaran. Sabuk GT2 pada sumbu $X$ berpitch 2 mm dengan lebar 6 mm; GT2 merupakan profil gigi kurvilinear milik produsen sabuk dengan kekakuan non-linear yang bergantung pada bentang [59], sedangkan ISO 13050:2022 mengatur sabuk sinkron metrik berprofil kurvilinear secara umum [30].

ISO 9283:1998 mendefinisikan akurasi pose, keterulangan pose, dan kecepatan untuk manipulator industri. Pengujian pada penelitian ini hanya merupakan analogi satu dimensi dari konsep akurasi dan keterulangan pada masing-masing sumbu; teks normatif standar tidak diikuti sepenuhnya dan pengujian tidak mengikuti urutan lima pose standar, sehingga hasilnya tidak boleh dinyatakan sebagai sertifikasi ISO 9283 [31].

### 2.12.2 Standar Keselamatan

ISO 10218-1:2025 menetapkan persyaratan keselamatan bagi robot industri [32]. Standar ini dijadikan acuan desain fungsi pengaman umum; ia bukan standar sifat *self-locking* ulir. Sistem ini tidak mengklaim kesesuaian terhadap ISO 10218-1: *emergency stop* pada firmware adalah pemutusan melalui perangkat lunak, dan *interlock* PLC belum dikualifikasi sebagai perangkat keras keselamatan. Pencegahan jatuhnya sumbu $Z$ saat daya putus memerlukan penopang atau rem fisik tersendiri (Subbab 2.11.3).

### 2.12.3 Standar Motor dan Aktuator

NEMA ICS 16-2001 mengatur motor serta kendali gerak dan posisi, termasuk dimensi rangka dan karakteristik, yang menjadi acuan penamaan NEMA 17 dan NEMA 11 [33]. Motor NEMA 17 pada sumbu $X$ dan $Z$ memiliki torsi nominal 52 N·cm dan 73 N·cm menurut parameter konfigurasi, sedangkan sumbu $R$ memakai motor NEMA 11 berukuran 28×28×34 mm (Subbab 3.5.2).

### 2.12.4 Standar Elektronik dan Perakitan

IPC-A-610J menetapkan kriteria penerimaan visual rakitan elektronik, termasuk kriteria orientasi komponen berpolaritas seperti kapasitor elektrolitik dan dioda pada Section 7.1.1 (*through-hole*) dan Section 8.2 (SMT) yang harus sesuai penanda pada papan atau dokumentasi perakitan [34]. Oleh sebab itu, standar ini relevan sebagai dasar konseptual untuk mendefinisikan kriteria keberhasilan sistem sortasi orientasi kapasitor pada penelitian ini; klausul dan edisi yang dirujuk tercantum pada Daftar Pustaka.

Dengan mengacu pada standar-standar tersebut, perancangan sistem dilakukan dengan memperhatikan praktik manufaktur yang berlaku. Kesesuaian formal terhadap masing-masing standar tidak diklaim dan memerlukan pengujian atau sertifikasi tersendiri.

## 2.13 Studi Literatur dan Analisis Penelitian Terdahulu

Tabel 2.9 merangkum penelitian terdahulu yang relevan beserta keterbatasannya terhadap permasalahan penelitian ini. Keterbatasan yang tercantum merupakan keterbatasan terhadap konteks penelitian ini, bukan penilaian terhadap kualitas penelitian aslinya.

Tabel 2.9 Studi literatur dan analisis penelitian terdahulu.

| No | Tahun | Penulis | Sumber | Metode | Keterbatasan terhadap penelitian ini |
|---|---|---|---|---|---|
| 1 | 2024 | Islam et al. [1] | *IEEE Access* | Tinjauan sistematis teknik *deep learning* dan *computer vision* untuk deteksi cacat otomatis pada proses manufaktur | Berupa tinjauan pustaka tanpa implementasi sistem nyata; belum membahas koreksi fisik atas objek yang terdeteksi keliru |
| 2 | 2020 | Susa et al. [2] | Prosiding IEEE ICETAS | Deteksi kapasitor berbasis *machine vision* untuk inspeksi optik otomatis (AOI) PCB | Berfokus pada deteksi keberadaan/posisi kapasitor pada PCB tanpa reorientasi mekanis pada konveyor |
| 3 | 2022 | Ren et al. [3] | *International Journal of Precision Engineering and Manufacturing-Green Technology* | Tinjauan sistematis pencahayaan optik, akuisisi citra, pengolahan citra, dan penerapan *deep learning* pada *machine vision* untuk deteksi cacat | Berfokus pada tahap deteksi cacat; tidak menjangkau tindak lanjut atau koreksi otomatis |
| 4 | 2024 | Hütten et al. [4] | *Applied System Innovation* | Survei sistematis 196 publikasi *open-access* tentang *deep learning* untuk inspeksi visual otomatis pada manufaktur dan pemeliharaan | Sebagian besar penelitian yang disurvei berhenti pada deteksi atau klasifikasi; koreksi posisi atau orientasi otomatis belum menjadi fokus |
| 5 | 2026 | Jocher et al. [6] | *Preprint* arXiv (Ultralytics) | Arsitektur YOLO26: *dual-head* bebas NMS, *optimizer* MuSGD, dan penugasan label STAL | Model umum; belum divalidasi khusus pada objek kecil dan simetris seperti kapasitor elektrolitik dengan variasi orientasi halus |
| 6 | 2023 | Hussain [7] | *Machines* (MDPI) | Tinjauan perkembangan arsitektur YOLO versi 1–8 dan penerapannya pada deteksi cacat permukaan | Berupa tinjauan; penerapan YOLO terbatas pada cacat permukaan, belum menyentuh orientasi atau polaritas komponen elektronik kecil |
| 7 | 2023 | Vu et al. [24] | *Procedia Computer Science* | Model deteksi objek berbasis YOLO untuk mendeteksi cacat kemasan secara *real-time* pada lini produksi | Berhenti pada deteksi dan pelaporan cacat tanpa mekanisme koreksi otomatis |
| 8 | 2023 | He et al. [43] | *Signal, Image and Video Processing* | Deteksi polaritas kapasitor *plug-in* menggunakan fusi fitur morfologi dan SVM pada sistem AOI | Berhenti pada inspeksi polaritas optik tanpa integrasi manipulator koreksi orientasi kontinu |
| 9 | 2021 | Fang et al. [44] | Prosiding ACM ICFEICT | Algoritme deteksi optik hibrida dua tahap (YOLO dan analisis fitur) untuk kapasitor *plug-in* | Berfokus pada deteksi dan klasifikasi polaritas tanpa aktuasi koreksi fisik pada konveyor |
| 10 | 2021 | Guo et al. [45] | *Scientific Reports* | Jaringan YOLOv4-tiny yang ditingkatkan untuk deteksi *real-time* komponen elektronik kecil pada konveyor | Menangani deteksi dan lokasi komponen elektronik, belum mencakup estimasi sudut polaritas kontinu dan koreksi rotasi |
| 11 | 2023 | Yevsieiev et al. [11] | *Applied Mathematics & Information Sciences* | Identifikasi objek berbasis *computer vision* dengan Raspberry Pi 4 dan pengolahan citra kode QR pada konveyor sortasi | Hanya identifikasi dan pembacaan kode; tidak mencakup deteksi orientasi fisik maupun koreksi posisi |
| 12 | 2024 | Citlak dan Pillay [12] | *Automation* (MDPI) | Deteksi dan klasifikasi objek *real-time* dengan Mask R-CNN dari citra video pada lini pelapisan enamel | Hanya mengklasifikasikan jenis komponen logam yang lewat untuk pelaporan produksi, tanpa aksi korektif |
| 13 | 2025 | Almtireen et al. [62] | *Applied Sciences* (MDPI) | Sistem konveyor cerdas terkendali PLC yang terintegrasi dengan visi komputer berbasis YOLO untuk sortasi | Memisahkan objek berdasarkan kelas pada konveyor, belum melakukan koreksi orientasi sudut kontinu pada komponen elektronik |
| 14 | 2023 | Muntashir et al. [13] | *Jurnal Integrasi* | Kendali motor langkah NEMA 17 dengan PLC Omron CP1L-M30DT-D, encoder E6B2-CWZ6C, dan HMI Omron NB7W-TW00B untuk pengaturan *fast shot* dan *slow shot* katup mesin *die casting* | Hanya untuk pengaturan katup mesin; belum terintegrasi dengan *computer vision* maupun sortasi |
| 15 | 2022 | Peng dan Bi [15] | *Energies* (MDPI) | Kendali *closed-loop* tanpa sensor dengan pengamat *Extended Kalman Filter* untuk mengestimasi posisi rotor motor langkah hibrida tiga fase | Berfokus pada kinerja motor secara internal (torsi, *noise*, rugi-rugi); belum membahas penerapannya pada manipulator pengendali kualitas |
| 16 | 2024 | Jiang et al. [21] | *Robotics* (MDPI) | Perencana penggenggaman berbasis konvolusi 3D dan jaringan saraf untuk *gripper* vakum multi-cangkir pada adegan berantakan | Berfokus pada pengambilan banyak objek pada *bin picking*, bukan koreksi orientasi objek tunggal berpolaritas |
| 17 | 2023 | Fontana et al. [22] | *Micromachines* (MDPI) | Desain *micro-gripper* hibrida dua jari yang menggabungkan vakum dan gesekan untuk perakitan komponen SMT kecil | Berfokus pada desain mekanis *gripper*; belum terintegrasi dengan *computer vision* untuk deteksi posisi dan orientasi |
| 18 | 2022 | Zhao dan Hua [23] | Prosiding IEEE ICCBE | Kendali kecepatan motor DC berbasis PID dengan mikrokontroler STM32F103C8T6 dan driver H-bridge MX1508 | Berfokus pada kendali kecepatan motor DC secara umum; belum pada kendali motor langkah untuk manipulator sortasi berbasis hasil *computer vision* |

## 2.14 Analisis Gap Penelitian

Berdasarkan studi literatur pada Subbab 2.13 dan sejauh cakupan tinjauan ini, dapat disimpulkan beberapa hal berikut.

1. Sebagian besar penelitian terdahulu berfokus pada deteksi dan klasifikasi objek atau cacat [1]–[4], [6], [7], [12], [24], [43]–[45], dan berhenti pada pelaporan hasil tanpa tindak lanjut fisik.
2. Penelitian yang membahas sistem aktuasi dan *end effector* berfokus pada aspek terpisah, yaitu kendali motor [13], [15], [23], desain mekanis *micro-gripper* tanpa integrasi visi [22], atau perencana penggenggaman vakum multi-objek berbasis visi 3D untuk *bin picking* [21], dan belum mengaitkannya dengan koreksi orientasi objek tunggal berpolaritas.
3. Analisis orientasi yang dihitung sebagai sudut kontinu pada komponen elektronik kecil seperti kapasitor belum banyak dibahas; pada literatur yang ditinjau, deteksi dibatasi pada kehadiran, jenis, polaritas biner, atau cacat permukaan [2], [43]–[45].
4. Integrasi antara *computer vision*, konveyor, dan manipulator koreksi pada literatur yang ditinjau masih terbatas pada fungsi dasar sortasi berdasarkan kelas tanpa koreksi orientasi otomatis [11], [62].
5. Sejauh tinjauan ini, belum ditemukan penelitian yang secara spesifik menangani koreksi orientasi kontinu kapasitor polar pada sistem pengendalian kualitas terpadu; pernyataan ini terbatas pada sumber yang ditinjau dan tidak dimaksudkan sebagai klaim kebaruan mutlak.

Berdasarkan celah tersebut, penelitian ini merancang dan mengimplementasikan sistem dengan karakteristik berikut:

- **Deteksi dan estimasi orientasi.** YOLO26 (`yolo26n`) mendeteksi kapasitor dengan HBB; orientasi sudut kontinu dihitung terpisah oleh estimator PCA dengan petunjuk massa runcing (`BG_DIFF` + `taper_mass`) sehingga sudut tidak dibatasi pada beberapa kelas diskret.
- **Koreksi fisik.** Manipulator kartesian XZ + R: sumbu $X$ dan $Z$ memindahkan *end-effector* vakum, dan sumbu $R$ (motor langkah NEMA 11, rasio 1:1) memutar kapasitor sesuai koreksi kontinu ±180°. Sistem ini menggantikan rancangan awal berupa mikro-servo PWM.
- **Pengendali gerak.** STM32H723ZET6 pada SKR Octopus Pro V1.1, firmware *bare-metal* dengan tiga driver TMC2240 (STEP/DIR), pengawasan *error* pengikutan oleh dua encoder AS5600 pada sumbu $X$ dan $Z$, serta *watchdog* empat subsistem.
- **Integrasi industri.** Serah-terima dengan PLC Panasonic FP0H-C32T melalui *interlock* diskret 24 V terisolasi (`X0`–`X4`, `Y000`–`Y004`), tanpa Modbus TCP/IP; komunikasi *host* melalui paket UART 18 byte ber-CRC16 dan respons biner.

Pernyataan pada daftar di atas adalah pernyataan tentang perancangan dan implementasi firmware dan perangkat lunak. Pembuktian kinerja sel terpasang secara menyeluruh (siklus ambil–putar–tempatkan–kembali dengan konveyor) dinilai pada Bab IV sesuai bukti yang tersedia, dan status kualifikasinya dirangkum pada Subbab 2.16.

## 2.15 Pemetaan Landasan Teori terhadap Rancangan Sistem

Tabel 2.10 memetakan setiap subbab landasan teori ke modul rancangan yang menggunakannya, sehingga pembaca dapat menelusuri hubungan teori dengan implementasi pada Bab III dan hasil pada Bab IV.

Tabel 2.10 Pemetaan landasan teori terhadap modul rancangan.

| Subbab | Landasan teori | Modul rancangan | Keluaran utama |
|---|---|---|---|
| 2.1 | Kapasitor polar | Objek QC dan definisi orientasi benar | Sudut referensi $0{,}0^\circ$ (kaki ke atas) |
| 2.2 | *Homography*, PCA | Pemetaan piksel–mm dan estimator sudut | $(X, Y)$ dalam mm; $\psi$ dan $\kappa$ |
| 2.3 | YOLO26, *CUDA Graph* | Detektor HBB | Kelas dan HBB; latensi 10,30 ms |
| 2.4 | Konveyor dan pelacakan | Konveyor PLC dan `ConveyorTracker` | ID objek, kelas final, *queue* FIFO |
| 2.5–2.6 | STM32H723, *superloop*, ISR, *watchdog* | Firmware pengendali gerak | Pembangkit pulsa tiga sumbu, penerimaan UART |
| 2.7 | PLC Panasonic FP0H-C32T, I/O diskret | *Interlock* STM32–PLC | Klasifikasi (`X0`/`X2`), *Ready* (`X3`), vakum (`X4`), *Trigger* (`Y004`→`PG11`) |
| 2.8 | AS5600, LUT | Umpan balik posisi dan proteksi | Pengawasan *error* pengikutan |
| 2.9 | UART 18 byte, CRC16 | Protokol *host*–STM32 | Paket `PICK`/`STATUS`/`ABORT`/`HOME` dan respons |
| 2.10 | TMC2240, StallGuard4 | Driver sumbu dan *homing* | µstep/mm, *homing* sensorless |
| 2.11 | Manipulator XZ + R | Mekanika dan urutan pengambilan | Siklus ambil–putar–tempatkan–kembali |
| 2.12 | Standar acuan | Pembatasan klaim | Kerangka acuan non-sertifikasi |

## 2.16 Batas Klaim dan Status Verifikasi Landasan Teori

Beberapa uraian pada bab ini bersumber dari dokumentasi rancangan, sedangkan lainnya dari hasil pengujian. Agar pembaca dapat membedakannya, Tabel 2.11 menyatakan status bukti tiap kelompok klaim.

Tabel 2.11 Status bukti kelompok klaim pada Bab II.

| Kelompok klaim | Status bukti | Sumber |
|---|---|---|
| Latensi, FPS, dan paritas bit *CUDA Graph*; *error* RMS *homography* 0,1192 mm; *angle sweep*; *tracker* | Terukur pada kualifikasi 19 Desember 2026 | Subbab 4.1 (`vision_system_full_qualification_20261219`) |
| *Codec* paket UART (1.000/1.000 valid, 500/500 ditolak) | Terukur sebagai pengujian perangkat lunak; bukan bukti pengiriman fisik ke MCU | Subbab 4.1.7 (`vision_system_full_qualification_20261219`) |
| *Error* posisi pasca-LUT AS5600 ($\pm 0{,}0117$ mm pada $X$, $\pm 0{,}0019$ mm pada $Z$) | Terukur pada verifikasi 8 Desember 2026 | Subbab 4.2.2 (`as5600_post_lut_verified_20261208`) |
| Arsitektur firmware, urutan FSM, konfigurasi ISR, *watchdog* | Terdokumentasi dan diuji pada host (CTest) | Subbab 3.6 dan 3.7.4 (`xz_firmware`) |
| Kalibrasi StallGuard4 dan beban ISR pada 128 mikrolangkah; arah fisik $Z$ dan $R$ | Belum dikualifikasi sepenuhnya | Subbab 3.8.2 (`xz_firmware`) |
| Jalur sinyal I/O diskret dan spesifikasi *interlock* desain final | Terdokumentasi sebagai spesifikasi; **berbeda** dari program *ladder* tersimpan | Subbab 3.4.5 |
| Program *ladder* PLC tersimpan | Tersimpan sebagai proyek lama dengan pemetaan I/O dan *timer* yang berbeda dari spesifikasi desain final | Subbab 3.6.4 |
| Kesesuaian terhadap ISO 9283, ISO 10218-1 | Tidak diklaim | Subbab 2.12 |
| Siklus fisik terpadu ambil–putar–tempatkan dengan konveyor dan PLC yang diselaraskan | Belum terbukti pada sel terpasang; kualifikasi lapangan diperlukan | Subbab 3.8.2 dan Subbab 4.5 |
| Perilaku PLC terhadap benda kelas Elco benar yang dilewatkan tanpa `PICK` | Belum terselesaikan pada tingkat integrasi: benda tersebut tidak memicu siklus mikrokontroler, sedangkan rancangan *ladder* menahan benda pada sensor kedua sampai `PA0` turun dan naik kembali; risiko *deadlock* ini [INFERENSI] perlu diselaraskan dan diuji pada sel terpasang | Subbab 3.6.4 (firmware dan spesifikasi *interlock* PLC) |

Program *ladder* yang tersimpan dan spesifikasi *interlock* desain final merupakan dua keadaan yang berbeda. Proyek yang tersimpan memakai pemetaan seperti `0.02` sebagai sensor A, `0.03` sebagai sensor B, `0.04` sebagai manipulator selesai, keluaran `100.00`–`100.04` sebagai keadaan siklus, dan *timer* `TIM 000 #100` serta `TIM 001 #100`, sedangkan spesifikasi desain final memakai `0.05` untuk *Ready*, `100.01` untuk *trigger*, dan *timer* `TIMH`. Selama keduanya belum diselaraskan, `0.05`, `100.01`, `TIMH`, dan siklus otomatis tidak boleh disebut sebagai implementasi program *ladder* yang tersimpan (Subbab 3.6.4).
