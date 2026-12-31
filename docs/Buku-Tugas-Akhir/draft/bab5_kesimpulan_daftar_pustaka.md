# BAB V KESIMPULAN DAN SARAN

## 5.1 Kesimpulan

Kesimpulan berikut menjawab kelima rumusan masalah pada Subbab 1.2 dan hanya memuat angka yang telah terukur pada Bab IV. Hasil yang bergantung pada pengujian terintegrasi pada sel perakitan belum tersedia dan ditandai `[TBD: Hasil Uji Integrasi Live]`; hasil tersebut tidak dinyatakan tercapai.

1. **Perancangan sistem *computer vision* (rumusan masalah 1).** Sistem penglihatan berbasis kamera Hikrobot MV-CE050-30UC (MVS SDK, `BayerGR8`, *binning* perangkat keras 2×2 pada 1296×972 piksel, *exposure* 8 ms, *gain* 0 dB) dan model `yolo26n` (`imgsz` 640, `conf` 0,55, `iou` 0,45) telah dirancang dan dikualifikasi. Inferensi FP32 `torch.cuda.CUDAGraph` mempercepat inferensi GPU dari 56,53 ms menjadi 10,30 ms (5,49 kali) dengan keluaran identik bit, dan uji *soak* 300 *frame* langsung memberikan 28,86 FPS *end-to-end* tanpa paket hilang. Model baru memulihkan klasifikasi pose diagonal dari 4/8 menjadi 8/8 pose. Pada uji langsung 10 skenario (500 *frame*, satu penempatan per skenario), akurasi empat kelas mencapai 499/500 (99,80 %). Estimasi sudut kontinu berbasis ROI berpadding, `BG_DIFF`, PCA, dan `taper_mass` menghasilkan MAE 0,038° (kontras standar) dan 0,149° (objek gelap pada latar sabuk gelap) pada 144 sudut uji, dengan *error* maksimum 0,370° (target ±2,5°) dan tanpa *flip* polaritas. Cacat *flip* polaritas 180° pada ROI vertikal ketat (28 dari 100 *frame*) telah diperbaiki menjadi 0 dari 100 *frame*. Evaluasi *offline* model (`conf = 0,50`, `IoU = 0,50`) menghasilkan `mAP@0.5` sebesar 94,89 % (*test*) dan 96,00 % (*val*), `mAP@0.5:0.95` sebesar 88,78 % (*test*) dan 88,50 % (*val*), dengan presisi 94,96 % dan *recall* 93,12 % pada set uji. Audit ketertelusuran *dataset* `AQ-01` sampai `AQ-03` masih berstatus `[TBD]`, sehingga ketiadaan kebocoran data antar-sesi pada *split* *dataset* belum diverifikasi secara formal.

2. **Integrasi penglihatan dengan konveyor dan pengendali gerak (rumusan masalah 2).** *Conveyor tracker* empat arah memicu tepat satu kali per objek pada 100 dari 100 objek (nol duplikat) dan menolak 100 dari 100 *glitch* polaritas 180°. Homografi 3×3 memberikan *error* reproyeksi 0,1192 mm (RMS) dan 0,2310 mm (maksimum) pada grid 25 titik tersimulasi dengan *noise*. Protokol UART 18 *byte* CRC16-CCITT lolos 1.000 dari 1.000 uji *round-trip* dan menolak 500 dari 500 paket korup, dengan waktu *codec* rata-rata 11,3 µs. Seluruhnya telah terbukti pada tingkat subsistem; kinerja tautan serial langsung PC–STM32 `[TBD: Hasil Uji Integrasi Live]` dan akurasi homografi pada kamera terpasang di atas konveyor `[TBD: Hasil Uji Integrasi Live]`.

3. **Perancangan manipulator kartesian tiga sumbu (rumusan masalah 3).** *Gantry* tiga sumbu (X, Z, R) dengan motor *stepper* *open-loop* melalui tiga driver TMC2240, dua encoder AS5600 sebagai pengawas, dan kepala redesain 16 komponen PLA+ telah dirancang dan dikarakterisasi. Pada rakitan sebelum redesain, rentang *homing* sumbu Z konsisten (1σ 14,1 µm), sedangkan sumbu X belum memenuhi kriteria konsistensi 0,1 mm (1σ 217 µm, rentang 530 µm). Seluruh 22 gerakan *envelope* lulus tanpa langkah hilang, dengan X hingga 3.000 mm/detik² dan Z hingga 450 mm/detik² (*lag* puncak 2,05° terhadap ambang 3,6°). *Plateau* termal hasil proyeksi mencapai 60,1 °C (X) dan 78,2 °C (Z) dengan margin 41,8 °C terhadap peringatan suhu berlebih 120 °C. Waktu siklus gerak tiga sumbu tersimulasi 14,98 detik, sekitar enam kali target ≤ 2,5 detik, sehingga target tersebut belum tercapai. Redesain CAD menghilangkan tiga *interference* cetak-ke-COTS (83,218 mm³ menjadi 0 mm³), membuat `ZaxisTopMount` sekitar 17 kali lebih kaku, *carriage* *Bridge + Yoke* 26 % lebih ringan dan 5,15 kali lebih kaku, dan `ZGantry` 18 % lebih ringan dengan defleksi 40 % lebih kecil. Namun tiga komponen masih melampaui *screen* tegangan (`Z-StepperMount` 74,09 MPa, `X-StepperMount` 53,79 MPa, `ZGantry` 27,85 MPa), sehingga redesain belum merupakan validasi struktural. Kinerja rakitan redesain, beban 2 kg pada uji daya hilang, dan uji fungsional pegang–lepas vakum `[TBD: Hasil Uji Integrasi Live]` (pengukuran kuantitatif tekanan dan gaya tahan vakum berada di luar instrumentasi *rig* saat ini).

4. **Perancangan *handshake* diskrit STM32–PLC (rumusan masalah 4).** Antarmuka berupa sinyal diskrit 24 V terisolasi galvanis antara STM32 dan PLC Panasonic FP0H-C32T (relai empat kanal `J64 HE0–HE3` aktif-LOW untuk `X0` klasifikasi kapasitor, `X4` permintaan vakum → `Y000`, `X2` klasifikasi non-kapasitor *pass-through* pulsa 1 s tanpa gerak sumbu, dan `X3` *Ready* `PB11`; keluaran `Y004` PLC melalui kontak kering relai panel ke `J33/STOP3/PG11`), dengan pembatas Z induktif `LJ12A3` NPN NO pada `J40/PROBE/PC5` (tombol *E-Stop* `PG15` tidak terpasang pada *rig* saat ini). Program *ladder* 17 *rung* dengan *interlock* `M_VacSeen` telah diverifikasi melalui simulasi (6/6 skenario), didukung simulasi SIL (6/6 *unit test* firmware dan 59/59 uji *vision*/SIL), tetapi uji *handshake* fisik langsung (`INT-01`) belum dilaksanakan: `[TBD: Hasil Uji Integrasi Live]`.

5. **Kinerja subsistem dan status sistem terintegrasi (rumusan masalah 5).** Pada tingkat subsistem, kinerja subsistem penglihatan, komunikasi, dan encoder memenuhi atau melampaui target perancangan. Encoder AS5600 sumbu X dan Z, setelah LUT Flash 256-bin langsung pada MCU, mencapai *error* linear ±0,0117 mm (reduksi 8,57 kali) dan ±0,0019 mm (reduksi 5,84 kali) dengan *jitter* kondisi diam 1 hitungan puncak-ke-puncak; konkurensi `I2C1` dan `I2C4` menurunkan latensi pembacaan dari 1006 µs menjadi 304 µs; dan observer PLL 20 Hz menekan *noise* kecepatan diam 57,8 kali (X) dan 64,1 kali (Z). Telemetri SEGGER RTT merekam 442.900 sampel tanpa *drop* firmware. Tiga hasil yang belum memenuhi target dilaporkan secara terbuka: konsistensi *homing* sumbu X, waktu siklus gerak 14,98 detik, dan tiga titik kritis struktural redesain. Kualifikasi terintegrasi pada sel perakitan, yaitu akurasi sortasi *end-to-end* (target ≥ 95 %), waktu siklus terintegrasi, dan uji fungsional pegang–lepas vakum, `[TBD: Hasil Uji Integrasi Live]`. Dengan demikian, penelitian ini membuktikan kelayakan subsistem, tetapi belum membuktikan kinerja sortasi *end-to-end*.

## 5.2 Saran

Saran berikut disusun menurut urutan prioritas berdasarkan temuan pada Bab IV.

1. **Perkuat dudukan motor.** Tambahkan *fillet* dan rusuk (*rib*) pada `Z-StepperMount` (74,09 MPa, SF arah Z 0,34) dan `X-StepperMount` (53,79 MPa, SF arah Z 0,46), tinjau akar jembatan `ZGantry` (27,85 MPa), dan ubah arah cetak agar beban utama berada dalam bidang lapisan. Model ulang kontak dan *preload* penjepit, kemudian validasi dengan uji pembebanan statis pada komponen cetak sebelum rancangan dinyatakan layak secara struktural.
2. **Verifikasi celah encoder.** Pastikan celah aksial positif pada encoder sumbu X (nominal 0 mm pada model) dan selesaikan kepala sekrup Z setebal 0,8 mm pada ruang 0,6 mm. Bangkitkan ulang LUT Flash (`cal_lut x` dan `cal_lut z`) setelah encoder terpasang permanen pada rangka redesain, karena LUT bergantung pada posisi magnet dan PCB.
3. **Perbaiki konsistensi *homing* sumbu X.** Kencangkan `SG4_THRS` dan kecepatan pendekatan, pertimbangkan sensor batas atau *home offset* berbasis encoder, dan ulangi pengukuran dengan lebih dari tiga siklus pada rakitan redesain.
4. **Optimalkan waktu siklus menuju ≤ 2,5 detik.** Optimalkan profil gerak dan langkah efektif, uji *speed envelope* Z di atas 30 mm/detik, dan periksa *routing* sabuk pada sudut tangen 11,27° (hingga 12,59° pada penyetelan). Jika target tidak realistis terhadap langkah *pick-and-place* sebenarnya, tinjau ulang target tersebut berdasarkan data pengukuran.
5. **Lengkapi kualifikasi terintegrasi (*live*).** Jalankan `INT-01` (UART PC–STM32 dan *handshake* PLC Panasonic FP0H-C32T, termasuk `Y004`→`PG11` dan `PB11`→`X3`), `INT-02` (alur sortasi *end-to-end*), `INT-03` (waktu siklus), uji fungsional pegang–lepas vakum (`VAC-01`, dengan penambahan sensor tekanan vakum di penelitian lanjutan bila diperlukan umpan balik konfirmasi pegang dan karakterisasi waktu hisap/gaya tahan), serta ulangi uji daya hilang dengan beban 2 kg selama 30 detik pada rakitan redesain.
6. **Kalibrasi *timer* konveyor di lapangan.** Setel ulang nilai `TON` pada *ladder* Panasonic FP0H-C32T (`T_GoSilA`, `T_GoSilB`, `T_Settle`) terhadap kecepatan sabuk aktual pada rakitan terintegrasi.
7. **Lengkapi audit *dataset* dan re-kalibrasi homografi.** Jalankan audit `AQ-01` sampai `AQ-03` (termasuk pemeriksaan kebocoran antar-*split* berbasis sesi untuk menguatkan hasil evaluasi *offline* Tabel 4.10), rekam hasil re-kalibrasi fisik homografi menggunakan prosedur satu langkah grid $160 \times 100$ mm, dan dokumentasikan konsistensi parameter ambang *confidence* 0,55 serta arah aliran baku atas ke bawah.
8. **Tambahkan metrologi eksternal.** Ukur repeatabilitas dan akurasi posisi dengan *dial indicator* atau sensor perpindahan laser pada sekurang-kurangnya 30 pengulangan menurut prosedur ISO 9283 [31], dan verifikasi akurasi sudut absolut pada kamera langsung dengan *jig* putar beracuan.
9. **Kuatkan pengamanan dan sinkronisasi pembatalan.** Pasang tombol *E-Stop* perangkat keras yang sesungguhnya (karena `PG15` belum terpasang pada *rig* saat ini), tambahkan jalur sinyal pembatalan `WAIT_PLC` dari firmware ke *ladder* FP0H agar `M_HoldBoom` dapat dilepas otomatis tanpa reset PLC, dan tinjau rancangan keselamatan terhadap ISO 10218-1 [32].

# DAFTAR PUSTAKA {.unnumbered}

[1] M. R. Islam *et al.*, "Deep learning and computer vision techniques for enhanced quality control in manufacturing processes," *IEEE Access*, vol. 12, pp. 121449–121479, 2024, doi: 10.1109/ACCESS.2024.3453664.

[2] J. A. B. Susa, E. Mariquina, M. L. Tria, C. M. Adolfo, and J. C. Castro, "Cap-Eye-citor: A machine vision inference approach of capacitor detection for PCB automatic optical inspection," in *Proc. 2020 IEEE 7th Int. Conf. Eng. Technol. Appl. Sci. (ICETAS)*, Kuala Lumpur, Malaysia, Dec. 2020, pp. 1–5, doi: 10.1109/ICETAS51660.2020.9484182.

[3] Z. Ren, F. Fang, N. Yan, and Y. Wu, "State of the art in defect detection based on machine vision," *Int. J. Precis. Eng. Manuf.-Green Technol.*, vol. 9, no. 2, pp. 661–691, Mar. 2022, doi: 10.1007/s40684-021-00343-6.

[4] N. Hütten, M. Alves Gomes, F. Hölken, K. Andricevic, R. Meyes, and T. Meisen, "Deep learning for automated visual inspection in manufacturing and maintenance: A survey of open-access papers," *Appl. Syst. Innov.*, vol. 7, no. 1, Art. no. 11, Jan. 2024, doi: 10.3390/asi7010011.

[5] M. Mazzetto, M. Teixeira, É. O. Rodrigues, and D. Casanova, "Deep learning models for visual inspection on automotive assembling line," *Int. J. Adv. Eng. Res. Sci.*, vol. 7, no. 4, pp. 473–494, Apr. 2020, doi: 10.22161/ijaers.74.56.

[6] G. Jocher, J. Qiu, M. Liu, S. Lyu, F. C. Akyon, and M. E. Kalfaoglu, "Ultralytics YOLO26: Unified real-time end-to-end vision models," arXiv:2606.03748, Jun. 2026, doi: 10.48550/arXiv.2606.03748.

[7] M. Hussain, "YOLO-v1 to YOLO-v8, the rise of YOLO and its complementary nature toward digital manufacturing and industrial defect detection," *Machines*, vol. 11, no. 7, Art. no. 677, Jun. 2023, doi: 10.3390/machines11070677.

[8] H. N. Dera, E. Kapuya, P. Mlambo, K. Chihota, E. Chiweshe, and I. Chipuri, "Design and development of a Cartesian robot for PCB drilling: A systematic mechatronic approach," in *Proc. EAI Int. Conf. Res., Innov. Develop. Africa (ACRID)*, Victoria Falls, Zimbabwe, Jun. 2017, pub. 2018, doi: 10.4108/eai.20-6-2017.2270836.

[9] STMicroelectronics, "STM32H723VE STM32H723VG STM32H723ZE STM32H723ZG: Arm® Cortex®-M7 32-bit 550 MHz MCU, up to 1 MB flash, 564 KB RAM, Ethernet, USB, 3x FDCAN, graphics, 2x 16-bit ADCs," Datasheet DS13313, Rev. 5, May 2025. [Online]. Available: https://www.st.com/resource/en/datasheet/stm32h723ve.pdf

[10] Panasonic Industry Co., Ltd., "Programmable Controller FP0H Control Unit User's Manual (Basic)," Doc. No. WUME-FP0HBAS-15, Apr. 2024. [Online]. Available: https://industry.panasonic.eu/storage/download-files/import/mn_fp0h_cpu_basic_pid_en.pdf

[11] V. V. Yevsieiev, I. S. Nevliudov, S. S. Maksymova, M. A. O. Omarov, and O. M. Klymenko, "Conveyor belt object identification: Mathematical, algorithmic, and software support," *Appl. Math. Inf. Sci.*, vol. 17, no. 6, pp. 1073–1088, Nov. 2023, doi: 10.18576/amis/170615.

[12] T. Citlak and N. Pillay, "Real-time object classification on an enamel paint coating conveyor line using Mask R-CNN," *Automation*, vol. 5, no. 3, pp. 213–229, Jun. 2024, doi: 10.3390/automation5030013.

[13] A. A. Muntashir, M. A. Rizky, and M. S. Nugroho, "Kendali motor stepper pada fast shot & slow shot valve die casting machine menggunakan PLC Omron," *J. Integrasi*, vol. 15, no. 2, pp. 163–170, Oct. 2023, doi: 10.30871/ji.v15i2.6506.

[14] ams OSRAM / Infineon Technologies, "AS5600: 12-bit programmable contactless potentiometer," Datasheet DS000365, Rev. v1-06, Jun. 2018. [Online]. Available: https://www.infineon.com/part/AS5600

[15] Z. Peng and C. Bi, "A position sensorless closed-loop control mode of a three-phase hybrid stepper motor," *Energies*, vol. 15, no. 3, Art. no. 804, Jan. 2022, doi: 10.3390/en15030804.

[16] Analog Devices, "TMC2240: 36 V 2 A RMS+ smart integrated stepper driver with S/D and SPI," Datasheet 19-101548, Rev. 2, Nov. 2023. [Online]. Available: https://www.analog.com/media/en/technical-documentation/data-sheets/tmc2240_datasheet.pdf

[17] M. Duan, D. Yoon, and C. E. Okwudire, "A limited-preview filtered B-spline approach to tracking control – With application to vibration-induced error compensation of a 3D printer," *Mechatronics*, vol. 56, pp. 287–296, Dec. 2018, doi: 10.1016/j.mechatronics.2017.09.002.

[18] E. M. Fiestas Sorogastúa and R. S. Prado Gardini, "Modeling and simulation of kinematics and trajectory planning of a Farmbot Cartesian robot," in *Proc. 2018 IEEE XXV Int. Conf. Electron., Elect. Eng. Comput. (INTERCON)*, Lima, Peru, Aug. 2018, pp. 1–4, doi: 10.1109/INTERCON.2018.8526399.

[19] M. Marconi, G. Palmieri, M. Callegari, and M. Germani, "Feasibility study and design of an automatic system for electronic components disassembly," *J. Manuf. Sci. Eng.*, vol. 141, no. 2, Art. no. 021011, Feb. 2019, doi: 10.1115/1.4042006.

[20] F. Gabriel, M. Fahning, J. Meiners, F. Dietrich, and K. Dröder, "Modeling of vacuum grippers for the design of energy efficient vacuum-based handling processes," *Prod. Eng.*, vol. 14, no. 5–6, pp. 545–554, Dec. 2020, doi: 10.1007/s11740-020-00990-9.

[21] P. Jiang, J. Oaki, Y. Ishihara, and J. Ooga, "Multiple-object grasping using a multiple-suction-cup vacuum gripper in cluttered scenes," *Robotics*, vol. 13, no. 6, Art. no. 85, May 2024, doi: 10.3390/robotics13060085.

[22] G. Fontana, N. Iacono, S. P. Negri, and G. Papadia, "Design of a multi-mode hybrid micro-gripper for surface mount technology component assembly," *Micromachines*, vol. 14, no. 7, Art. no. 1464, Jul. 2023, doi: 10.3390/mi14071464.

[23] C. Zhao and Z. Hua, "Design of motor speed control system based on STM32 microcontroller," in *Proc. 2022 Int. Conf. Comput., Big-Data and Eng. (ICCBE)*, Yunlin, Taiwan, May 2022, pp. 274–276, doi: 10.1109/ICCBE56101.2022.9888225.

[24] T.-T.-H. Vu, D.-L. Pham, and T.-W. Chang, "A YOLO-based real-time packaging defect detection system," *Procedia Comput. Sci.*, vol. 217, pp. 886–894, 2023, doi: 10.1016/j.procs.2022.12.285.

[25] *ISO Metric Trapezoidal Screw Thread — Parts 1–4*, DIN 103-1:1977–DIN 103-4:1977, Deutsches Institut für Normung, Berlin, Germany, Apr. 1977.

[26] *ISO Metric Trapezoidal Screw Threads — Basic and Design Profiles*, ISO 2901:2016, 3rd ed., International Organization for Standardization, Geneva, Switzerland, Sep. 2016.

[27] *ISO Metric Trapezoidal Screw Threads — General Plan*, ISO 2902:2016, 2nd ed., International Organization for Standardization, Geneva, Switzerland, Sep. 2016.

[28] *ISO Metric Trapezoidal Screw Threads — Tolerances*, ISO 2903:2016, 3rd ed., International Organization for Standardization, Geneva, Switzerland, Sep. 2016.

[29] *ISO Metric Trapezoidal Screw Threads — Basic Dimensions*, ISO 2904:2020, 2nd ed., International Organization for Standardization, Geneva, Switzerland, Jan. 2020.

[30] *Synchronous Belt Drives — Metric Pitch, Curvilinear Profile Systems G, H, R and S, Belts and Pulleys*, ISO 13050:2022, International Organization for Standardization, Geneva, Switzerland, 2022.

[31] *Manipulating Industrial Robots — Performance Criteria and Related Test Methods*, ISO 9283:1998, International Organization for Standardization, Geneva, Switzerland, Apr. 1998.

[32] *Robotics — Safety Requirements — Part 1: Industrial Robots*, ISO 10218-1:2025, 3rd ed., International Organization for Standardization, Geneva, Switzerland, Feb. 2025.

[33] *Industrial Control and Systems: Motion/Position Control Motors, Controls, and Feedback Devices*, NEMA ICS 16-2001, National Electrical Manufacturers Association, Rosslyn, VA, USA, 2001.

[34] *Acceptability of Electronic Assemblies*, IPC-A-610J (Rev. J), IPC, Bannockburn, IL, USA, Mar. 2024, Sec. 7.1.1 and Sec. 8.2.

[35] STMicroelectronics, *RM0468: STM32H723/733, STM32H725/735 and STM32H730 Value Line Advanced Arm®-Based 32-Bit MCUs — Reference Manual*, Rev. 3, Dec. 2021. [Online]. Available: https://www.st.com/resource/en/reference_manual/rm0468-stm32h723733-stm32h725735-and-stm32h730-value-line-advanced-armbased-32bit-mcus-stmicroelectronics.pdf

[36] BIGTREETECH, *BIGTREETECH Octopus Pro V1.1 Hardware Schematics, Pinout, and User Manual*, GitHub Repository. [Online]. Available: https://github.com/bigtreetech/BIGTREETECH-OCTOPUS-Pro

[37] R. Hartley and A. Zisserman, *Multiple View Geometry in Computer Vision*, 2nd ed. Cambridge, U.K.: Cambridge Univ. Press, 2004, ISBN 978-0-521-54051-3, doi: 10.1017/CBO9780511811685.

[38] I. T. Jolliffe and J. Cadima, "Principal component analysis: A review and recent developments," *Philos. Trans. R. Soc. A*, vol. 374, no. 2065, Art. no. 20150202, Apr. 2016, doi: 10.1098/rsta.2015.0202.

[39] Hangzhou Hikrobot Co., Ltd., *MV-CE050-30UC: 5.0 MP 1/2.5" CMOS USB3.0 Area Scan Camera — Product Specification Datasheet*. [Online]. Available: https://www.maxxvision.com/downloads/Cameras/USB30/Hikrobot/Hikrobot_MV-CE050-30UC.pdf

[40] SEGGER Microcontroller GmbH, *UM08001: J-Link / J-Trace User Guide* (Chapter: Real-Time Transfer — RTT). [Online]. Available: https://www.segger.com/downloads/jlink/UM08001

[41] Modbus Organization, *MODBUS Messaging on TCP/IP Implementation Guide V1.0b*, Hopkinton, MA, USA: Modbus-IDA, Oct. 2006. [Online]. Available: https://www.modbus.org/file/secure/messagingimplementationguide.pdf

[42] A. A. R. M. Abu Ebayyeh and A. Mousavi, "A review and analysis of automatic optical inspection and quality monitoring methods in electronics industry," *IEEE Access*, vol. 8, pp. 183192–183271, 2020, doi: 10.1109/ACCESS.2020.3029127.

[43] J. He, L. Jiang, S. Zhang, R. Li, C. Xu, X. Liu, and Y. Shen, "Fast plug-in capacitors polarity detection with morphology and SVM fusion method in automatic optical inspection system," *Signal, Image Video Process.*, vol. 17, no. 5, pp. 2555–2563, Jul. 2023, doi: 10.1007/s11760-022-02472-0.

[44] J. Fang, K. Xiong, C. Zhang, L. Shang, and G. Gao, "A hybrid optical detection algorithm for plug-in capacitor," in *Proc. Int. Conf. Frontiers Electron., Inf. Comput. Technol. (ICFEICT)*, Yangzhou, China, May 2021, pp. 1–4, doi: 10.1145/3474198.3478251.

[45] C. Guo, X.-L. Lv, Y. Zhang, and M.-L. Zhang, "Improved YOLOv4-tiny network for real-time electronic component detection," *Sci. Rep.*, vol. 11, no. 1, Art. no. 22744, Nov. 2021, doi: 10.1038/s41598-021-02225-y.

[46] J. Redmon, S. Divvala, R. Girshick, and A. Farhadi, "You only look once: Unified, real-time object detection," in *Proc. IEEE Conf. Comput. Vis. Pattern Recognit. (CVPR)*, Las Vegas, NV, USA, Jun. 2016, pp. 779–788, doi: 10.1109/CVPR.2016.91.

[47] A. Wang, H. Chen, L. Liu, K. Chen, Z. Lin, J. Han, and G. Ding, "YOLOv10: Real-time end-to-end object detection," in *Adv. Neural Inf. Process. Syst. (NeurIPS)*, vol. 37, pp. 107984–108011, 2024, doi: 10.52202/079017-3429.

[48] R. J. Prokop and A. P. Reeves, "A survey of moment-based techniques for unoccluded object representation and recognition," *CVGIP: Graph. Models Image Process.*, vol. 54, no. 5, pp. 438–460, Sep. 1992, doi: 10.1016/1049-9652(92)90027-U.

[49] K. V. Mardia and P. E. Jupp, *Directional Statistics*. Chichester, U.K.: John Wiley & Sons, 1999, ISBN 978-0-471-95333-3, doi: 10.1002/9780470316979.

[50] V. Nguyen, M. Carilli, S. B. Eryilmaz, V. Singh, M. Lin, N. Gimelshein, A. Desmaison, and E. Yang, "Accelerating PyTorch with CUDA graphs," *PyTorch Official Blog*, Oct. 26, 2021. [Online]. Available: https://pytorch.org/blog/accelerating-pytorch-with-cuda-graphs/

[51] H.-C. Chuang, C.-W. Kung, L.-W. Chen, and S.-B. Jiang, "Nonlinear error correction for magnetic encoders," *IEEE Sensors J.*, vol. 23, no. 9, pp. 9129–9135, May 2023, doi: 10.1109/JSEN.2022.3214575.

[52] H. X. Nguyen, T. N.-C. Tran, J. W. Park, N. V. P. Tran, and J. W. Jeon, "Improving the accuracy of battery-free multiturn absolute magnetic encoders by using a self-referencing lookup table algorithm," *IEEE Trans. Instrum. Meas.*, vol. 69, no. 8, pp. 5468–5477, Aug. 2020, doi: 10.1109/TIM.2019.2958006.

[53] S. Derammelaere, F. Verbelen, and K. Stockman, "Open loop control of a stepping motor with step loss detection and stall detection using back-EMF based load angle estimation," in *Proc. IEEE/ASME Int. Conf. Adv. Intell. Mechatronics (AIM)*, Jul. 2014, pp. 788–793, doi: 10.1109/AIM.2014.6878175.

[54] T. Emura and L. Wang, "A high-resolution interpolator for incremental encoders based on the quadrature PLL method," *IEEE Trans. Ind. Electron.*, vol. 47, no. 1, pp. 84–90, Feb. 2000, doi: 10.1109/41.824129.

[55] P. Koopman and T. Chakravarty, "Cyclic redundancy code (CRC) polynomial selection for embedded networks," in *Proc. Int. Conf. Dependable Syst. Netw. (DSN)*, Florence, Italy, Jun.–Jul. 2004, pp. 145–154, doi: 10.1109/DSN.2004.1311885.

[56] Z. M. Hughes and M. J. Pont, "Reducing the impact of task overruns in resource-constrained embedded systems in which a time-triggered software architecture is employed," *Trans. Inst. Meas. Control*, vol. 30, no. 5, pp. 427–450, Dec. 2008, doi: 10.1177/0142331207086183.

[57] *Development of Mechatronic and Cyber-Physical Systems*, VDI/VDE Guideline 2206, Verein Deutscher Ingenieure (VDI), Berlin, Germany: Beuth Verlag, Nov. 2021. [Online]. Available: https://www.vdi.de/en/home/vdi-standards/details/vdivde-2206-development-of-mechatronic-and-cyber-physical-systems

[58] R. G. Budynas and J. K. Nisbett, *Shigley's Mechanical Engineering Design*, 11th ed. New York, NY, USA: McGraw-Hill Education, 2020, ch. 8, sec. 8–2, ISBN 978-0-07-339821-1.

[59] B. Wang, Y. Si, C. Chadha, J. T. Allison, and A. E. Patterson, "Nominal stiffness of GT-2 rubber-fiberglass timing belts for dynamic system modeling and design," *Robotics*, vol. 7, no. 4, Art. no. 75, Nov. 2018, doi: 10.3390/robotics7040075.

[60] J. M. Chacón, M. A. Caminero, E. García-Plaza, and P. J. Núñez, "Additive manufacturing of PLA structures using fused deposition modelling: Effect of process parameters on mechanical properties and their optimal selection," *Mater. Des.*, vol. 124, pp. 143–157, Jun. 2017, doi: 10.1016/j.matdes.2017.03.065.

[61] R. Torre and S. Brischetto, "Experimental characterization and finite element validation of orthotropic 3D-printed polymeric parts," *Int. J. Mech. Sci.*, vol. 219, Art. no. 107095, Apr. 2022, doi: 10.1016/j.ijmecsci.2022.107095.

[62] N. Almtireen *et al.*, "PLC-controlled intelligent conveyor system with AI-enhanced vision for efficient waste sorting," *Appl. Sci.*, vol. 15, no. 3, Art. no. 1550, Feb. 2025, doi: 10.3390/app15031550.
