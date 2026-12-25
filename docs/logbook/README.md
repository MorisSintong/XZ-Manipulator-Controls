# Templat LaTeX Logbook Mingguan Tugas Akhir (Multi-Anggota — Polibatam)

Direktori ini menyediakan **templat LaTeX bersama** untuk seluruh anggota tim Tugas Akhir `XZ-Manipulator-Controls`, dengan folder terpisah untuk setiap mahasiswa sehingga setiap anggota dapat menyusun, menyimpan, dan mengompilasi logbook masing-masing tanpa saling menimpa.

Format disusun untuk **pembacaan langsung oleh dosen pembimbing**: tanpa blok tanda tangan berulang, tanpa referensi Git, dan dilengkapi **gambar bukti teknis** di setiap tugas.

---

## 1. Struktur Direktori

```text
docs/logbook/
├── polibatam-logbook.cls              # Kelas LaTeX bersama (kompatibel pdflatex & Overleaf)
├── build.ps1                          # Skrip kompilasi bersama (-Member <nama>)
├── .gitignore                         # Mengabaikan artefak sementara **/build/
├── README.md                          # Panduan ini
├── templates/
│   ├── metadata_template.tex          # Templat identitas anggota baru
│   ├── main_template.tex              # Templat kompilasi gabungan
│   ├── standalone_week_template.tex   # Templat cetak 1 minggu mandiri
│   └── minggu_template.tex            # Templat kosong untuk minggu baru
├── moris/                             # Logbook Moris Sintong H. L. (4212301036)
│   ├── metadata.tex
│   ├── main.tex
│   ├── standalone_week.tex
│   ├── generate_figures.py            # Generator 6 diagram bukti dari data & kode nyata
│   ├── figures/                       # 43 aset gambar bukti milik Moris
│   ├── weeks/                         # minggu_01.tex s.d. minggu_10.tex
│   └── output/                        # 11 PDF (Minggu 1-10 + gabungan)
├── husein/                            # (Contoh slot untuk Husein Alhamid — 4212301035)
└── audi/                              # (Contoh slot untuk Audi Aulia Ikhsan — 4212301058)
```

---

## 2. Cara Kompilasi Lokal (Windows / TeX Live)

Jalankan dari *root* proyek:

```powershell
# Kompilasi PDF gabungan (contoh: moris)
powershell -ExecutionPolicy Bypass -File docs\logbook\build.ps1 -Member moris

# Kompilasi 1 minggu tertentu menjadi PDF mandiri
powershell -ExecutionPolicy Bypass -File docs\logbook\build.ps1 -Member moris -Week 10

# Kompilasi seluruh minggu menjadi PDF terpisah satu per satu
powershell -ExecutionPolicy Bypass -File docs\logbook\build.ps1 -Member moris -AllWeeks

# (Opsional) Buat ulang 6 diagram bukti teknis Moris dari data/kode terbaru
uv run --with matplotlib --with numpy python docs\logbook\moris\generate_figures.py
```

Hasil PDF disimpan di `docs/logbook/<nama>/output/` (NIM dan rentang minggu terdeteksi otomatis dari `metadata.tex` dan folder `weeks/`).

---

## 3. Cara Menambahkan Logbook Anggota Baru (Misalnya `husein` atau `audi`)

1. Buat struktur folder anggota baru:
   ```powershell
   $m = 'husein'
   New-Item -ItemType Directory -Force "docs\logbook\$m\weeks", "docs\logbook\$m\figures" | Out-Null
   Copy-Item docs\logbook\templates\metadata_template.tex "docs\logbook\$m\metadata.tex"
   Copy-Item docs\logbook\templates\main_template.tex "docs\logbook\$m\main.tex"
   Copy-Item docs\logbook\templates\standalone_week_template.tex "docs\logbook\$m\standalone_week.tex"
   Copy-Item docs\logbook\templates\minggu_template.tex "docs\logbook\$m\weeks\minggu_01.tex"
   ```
2. Isi `docs/logbook/<nama>/metadata.tex` (nama, NIM, peran/fokus kerja, periode minggu).
3. Tambahkan file mingguan (`minggu_01.tex`, `minggu_02.tex`, dst.) dan simpan gambar bukti di `docs/logbook/<nama>/figures/`.
4. Daftarkan `\input{weeks/minggu_XX}` pada `docs/logbook/<nama>/main.tex`.
5. Kompilasi dengan:
   ```powershell
   powershell -ExecutionPolicy Bypass -File docs\logbook\build.ps1 -Member husein
   powershell -ExecutionPolicy Bypass -File docs\logbook\build.ps1 -Member husein -AllWeeks
   ```

---

## 4. Penggunaan di Overleaf

1. Kompres isi folder anggota (`docs/logbook/<nama>/`, kecuali `build/` dan `output/`) **ditambah satu salinan `docs/logbook/polibatam-logbook.cls`** ke dalam `.zip`.
2. Unggah ke Overleaf sebagai proyek baru dan atur *compiler* ke **`pdfLaTeX`**.
3. Pilih `main.tex` untuk PDF gabungan atau `standalone_week.tex` untuk 1 minggu saja.

---

## 5. Daftar Makro Pembantu (`polibatam-logbook.cls`)

| Makro | Fungsi |
| :--- | :--- |
| `\reffig{fig:label}` | *Badge* biru navy `Gambar X.Y` yang dapat diklik menuju gambar terkait |
| `\logbookfig[tinggi]{path}{caption}{label}` | Kartu 1 gambar tunggal non-*floating* |
| `\logbookfigpair[tinggi]{p1}{s1}{p2}{s2}{caption}{label}` | Kartu 2 gambar berdampingan `(a)` dan `(b)` |
| `\logbookfigtriple[tinggi]{p1}{s1}{p2}{s2}{p3}{s3}{caption}{label}` | Kartu 3 gambar berdampingan `(a)`, `(b)`, dan `(c)` |
| `\logbooktikzfig{kode_tikz}{caption}{label}` | Kartu diagram vektor TikZ seragam |
| `\kode{path/file.c}` | Menampilkan jalur *file*, nama fungsi, atau perintah kode |
| `\statusselesai` / `\statusverifikasi` / `\statusproses` | *Badge* status kegiatan |
