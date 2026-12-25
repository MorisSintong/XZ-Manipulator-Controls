% =============================================================================
% polibatam-logbook.cls
% Templat Kelas LaTeX Logbook Mingguan Tugas Akhir
% Politeknik Negeri Batam — Jurusan Teknik Elektro — Teknik Mekatronika
% Kompatibel penuh dengan pdflatex (TeX Live & Overleaf)
% =============================================================================
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{polibatam-logbook}[2026/12/22 v2.0 Logbook Mingguan TA Polibatam]

% Opsi kelas: standalone untuk kompilasi 1 minggu terpisah
\newif\if@lbstandalone
\@lbstandalonefalse
\DeclareOption{standalone}{\@lbstandalonetrue}
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{article}}
\ProcessOptions\relax

\LoadClass[10pt,a4paper]{article}

% --- Geometri Halaman A4 ---
\RequirePackage[
  a4paper,
  top=20mm,
  bottom=19mm,
  left=16mm,
  right=16mm,
  headheight=15pt,
  headsep=6.5mm,
  footskip=9.5mm
]{geometry}

% --- Encoding, Bahasa, Font & Tipografi ---
\RequirePackage[utf8]{inputenc}
\RequirePackage[T1]{fontenc}
\RequirePackage{textcomp}
\RequirePackage{amsmath,amssymb}
\RequirePackage[sfdefault,lf]{carlito}
\renewcommand{\ttdefault}{lmtt}
\RequirePackage[english,indonesian]{babel}
\RequirePackage{microtype}
\RequirePackage[skip=4pt,indent=0pt]{parskip}
\RequirePackage{enumitem}
\setlist{nosep, leftmargin=1.4em, itemsep=1.8pt, topsep=2pt}

% --- Palet Warna Resmi TA-2026 Polibatam ---
\RequirePackage[table]{xcolor}
\definecolor{PolibatamMaroon}{HTML}{7C1D2E}
\definecolor{PolibatamNavy}{HTML}{1B365D}
\definecolor{TableHeaderBg}{HTML}{EEF2F7}
\definecolor{TableBorder}{HTML}{9AA7B8}
\definecolor{SubtleGray}{HTML}{555555}
\definecolor{SoftBg}{HTML}{F7F9FC}
\definecolor{RoseBg}{HTML}{FDF7F8}
\definecolor{NeutralBg}{HTML}{FAFAFA}
\definecolor{StatusDone}{HTML}{1B6E3D}
\definecolor{StatusDoneBg}{HTML}{E8F5EE}
\definecolor{StatusVerify}{HTML}{1B365D}
\definecolor{StatusVerifyBg}{HTML}{E9EFF7}
\definecolor{StatusWip}{HTML}{8A5A00}
\definecolor{StatusWipBg}{HTML}{FFF4DB}
\definecolor{StatusNote}{HTML}{8B2635}
\definecolor{StatusNoteBg}{HTML}{FDECEF}
\definecolor{FigBadgeBg}{HTML}{E9EFF7}

% --- Grafis, Kotak, Caption, & Tabel ---
\RequirePackage{tikz}
\usetikzlibrary{calc,positioning,arrows.meta,fit,backgrounds}
\RequirePackage{graphicx}
\RequirePackage[font={footnotesize},labelfont={bf,color=PolibatamNavy},labelsep=colon,skip=4pt]{caption}
\RequirePackage{tcolorbox}
\tcbuselibrary{skins,breakable}
\RequirePackage{booktabs}
\RequirePackage{array}
\RequirePackage{xltabular}
\RequirePackage{multirow}
\RequirePackage{makecell}
\RequirePackage{lastpage}
\RequirePackage{fancyhdr}
\RequirePackage{hyperref}

\hypersetup{
  colorlinks=true,
  linkcolor=PolibatamNavy,
  urlcolor=PolibatamNavy,
  citecolor=PolibatamNavy,
  pdfborder={0 0 0},
  bookmarksnumbered=true
}

\arrayrulecolor{TableBorder}
\renewcommand{\arraystretch}{1.22}
\setlength{\tabcolsep}{4.5pt}

% --- Penyimpanan Metadata ---
\newcommand{\@lbjudul}{Judul Tugas Akhir}
\newcommand{\@lbnama}{Nama Mahasiswa}
\newcommand{\@lbnim}{NIM}
\newcommand{\@lbprodi}{Program Studi}
\newcommand{\@lbjurusan}{Jurusan}
\newcommand{\@lbinstitusi}{Politeknik Negeri Batam}
\newcommand{\@lbperan}{Peran Proyek}
\newcommand{\@lbanggota}{}
\newcommand{\@lblokasi}{Laboratorium Mekatronika, Politeknik Negeri Batam}
\newcommand{\@lbpembimbingsatunama}{Dosen Pembimbing 1}
\newcommand{\@lbpembimbingsatunik}{NIK}
\newcommand{\@lbpembimbingduanama}{Dosen Pembimbing 2}
\newcommand{\@lbpembimbingduanik}{NIK}
\newcommand{\@lbtahun}{2026}
\newcommand{\@lbperiodeglobal}{Minggu 1 -- 10}
\newcommand{\@lbcurrentweek}{Ringkasan}
\newcommand{\@lbcurrentperiod}{}

% --- Setter Metadata Publik ---
\newcommand{\setjudul}[1]{\renewcommand{\@lbjudul}{#1}}
\newcommand{\setnama}[1]{\renewcommand{\@lbnama}{#1}}
\newcommand{\setnim}[1]{\renewcommand{\@lbnim}{#1}}
\newcommand{\setprodi}[1]{\renewcommand{\@lbprodi}{#1}}
\newcommand{\setjurusan}[1]{\renewcommand{\@lbjurusan}{#1}}
\newcommand{\setinstitusi}[1]{\renewcommand{\@lbinstitusi}{#1}}
\newcommand{\setperan}[1]{\renewcommand{\@lbperan}{#1}}
\newcommand{\setanggota}[1]{\renewcommand{\@lbanggota}{#1}}
\newcommand{\setlokasi}[1]{\renewcommand{\@lblokasi}{#1}}
\newcommand{\setpembimbingsatu}[2]{%
  \renewcommand{\@lbpembimbingsatunama}{#1}%
  \renewcommand{\@lbpembimbingsatunik}{#2}%
}
\newcommand{\setpembimbingdua}[2]{%
  \renewcommand{\@lbpembimbingduanama}{#1}%
  \renewcommand{\@lbpembimbingduanik}{#2}%
}
\newcommand{\settahun}[1]{\renewcommand{\@lbtahun}{#1}}
\newcommand{\setperiodeglobal}[1]{\renewcommand{\@lbperiodeglobal}{#1}}
\newcommand{\CurrentWeekLabel}[1]{\renewcommand{\@lbcurrentweek}{#1}}

% --- Header & Footer Halaman Isi ---
\pagestyle{fancy}
\fancyhf{}
\fancyhead[L]{\fontsize{8}{10}\selectfont\color{SubtleGray}\textbf{\@lbinstitusi} \textbar{} Logbook Tugas Akhir}
\fancyhead[R]{\fontsize{8}{10}\selectfont\color{PolibatamMaroon}\textbf{\@lbcurrentweek}}
\fancyfoot[L]{\fontsize{7.5}{9}\selectfont\color{SubtleGray}\@lbnama{} (\@lbnim)}
\fancyfoot[C]{\fontsize{7.5}{9}\selectfont\color{SubtleGray}\@lbprodi{} --- \@lbtahun}
\fancyfoot[R]{\fontsize{7.5}{9}\selectfont\color{SubtleGray}Halaman \thepage{} dari \pageref*{LastPage}}
\renewcommand{\headrulewidth}{0.5pt}
\renewcommand{\headrule}{\hbox to\headwidth{\color{TableBorder}\leaders\hrule height \headrulewidth\hfill}}
\renewcommand{\footrulewidth}{0.4pt}
\renewcommand{\footrule}{\hbox to\headwidth{\color{TableBorder}\leaders\hrule height \footrulewidth\hfill}}

% Penanda halaman pertama pada mode standalone
\newif\if@lbfirstweek
\@lbfirstweektrue

% --- Styling Judul Daftar Isi ---
\renewcommand{\contentsname}{Daftar Isi Logbook}
\renewcommand{\tableofcontents}{%
  \clearpage
  \CurrentWeekLabel{Daftar Isi}%
  \phantomsection
  \addcontentsline{toc}{section}{Daftar Isi}%
  \noindent\begin{tcolorbox}[
    enhanced,
    colback=PolibatamMaroon,
    colframe=PolibatamMaroon,
    arc=1.5pt,
    boxrule=0pt,
    left=10pt, right=10pt, top=7pt, bottom=7pt
  ]
    {\fontsize{13}{16}\selectfont\bfseries\color{white}DAFTAR ISI LOGBOOK}
    \hfill
    {\fontsize{9.5}{12}\selectfont\color{white!90}\@lbperiodeglobal{} \textbar{} \@lbtahun}
  \end{tcolorbox}
  \vspace{6pt}
  \@starttoc{toc}%
}

% --- Halaman Sampul Kompilasi ---
\newcommand{\makelogbookcover}{%
  \begin{titlepage}
  \thispagestyle{empty}
  \begin{tikzpicture}[remember picture, overlay]
    % Banner geometris atas PolibatamMaroon (selaras TA-2026.docx)
    \fill[PolibatamMaroon]
      (current page.north west) --
      (current page.north east) --
      ([yshift=-74mm]current page.north east) --
      ([yshift=-52mm]current page.north west) -- cycle;
    % Garis aksen diagonal
    \fill[PolibatamMaroon!22]
      ([yshift=-52mm]current page.north west) --
      ([yshift=-74mm]current page.north east) --
      ([yshift=-79mm]current page.north east) --
      ([yshift=-57mm]current page.north west) -- cycle;
    % Label kiri atas
    \node[anchor=north west, text=white, align=left] at ([xshift=18mm, yshift=-20mm]current page.north west) {%
      {\fontsize{9.5}{12}\selectfont\bfseries\color{white!85}\MakeUppercase{\@lbinstitusi}}\\[4pt]
      {\fontsize{21}{25}\selectfont\bfseries LOGBOOK MINGGUAN}\\[2pt]
      {\fontsize{21}{25}\selectfont\bfseries TUGAS AKHIR}%
    };
    % Label kanan atas
    \node[anchor=north east, text=white, align=right] at ([xshift=-18mm, yshift=-22mm]current page.north east) {%
      {\fontsize{12.5}{16}\selectfont\bfseries \@lbperiodeglobal}\\[3pt]
      {\fontsize{11}{14}\selectfont Tahun \@lbtahun}%
    };
    % Garis aksen vertikal dekoratif di margin kiri area tengah
    \fill[PolibatamNavy]
      ([xshift=18mm, yshift=-96mm]current page.north west) rectangle
      ([xshift=20.2mm, yshift=-142mm]current page.north west);
    % Footer bar bawah PolibatamMaroon
    \fill[PolibatamMaroon]
      (current page.south west) rectangle ([yshift=13mm]current page.south east);
    \node[anchor=center, text=white] at ([yshift=6.5mm]current page.south) {%
      {\fontsize{8.5}{11}\selectfont\bfseries
      \MakeUppercase{\@lbinstitusi} \textbullet{}
      \MakeUppercase{\@lbjurusan} \textbullet{}
      \MakeUppercase{\@lbprodi}}%
    };
  \end{tikzpicture}

  \vspace*{68mm}

  \hspace*{7mm}%
  \begin{minipage}{0.92\textwidth}
    {\fontsize{9.5}{12}\selectfont\bfseries\color{PolibatamNavy}JUDUL TUGAS AKHIR\par}
    \vspace{4pt}
    {\fontsize{18}{23.5}\selectfont\bfseries\color{PolibatamMaroon}\@lbjudul\par}
    \vspace{8pt}
    {\fontsize{9.5}{13}\selectfont\color{SubtleGray}%
      Dokumentasi Mingguan Kontribusi Teknis Individu (\textit{Firmware}, Perangkat Keras, Diagnostik, dan CAD/FEA)\par}
  \end{minipage}

  \vspace{20mm}

  % Kartu Identitas Mahasiswa & Tim
  \begin{tcolorbox}[
    enhanced,
    colback=SoftBg,
    colframe=TableBorder,
    borderline west={3.2pt}{0pt}{PolibatamNavy},
    arc=2pt,
    boxrule=0.6pt,
    left=13pt, right=13pt, top=11pt, bottom=11pt
  ]
    {\fontsize{9.5}{12}\selectfont\bfseries\color{PolibatamNavy}IDENTITAS MAHASISWA \& PROYEK\par}
    \vspace{6pt}
    \begin{tabular}{@{}p{3.9cm}@{\hspace{6pt}}c@{\hspace{8pt}}p{11.9cm}@{}}
      \textbf{Nama Lengkap} & : & \textbf{\@lbnama} \\[3pt]
      \textbf{NIM} & : & \@lbnim \\[3pt]
      \textbf{Program Studi} & : & \@lbprodi \\[3pt]
      \textbf{Jurusan / Institusi} & : & \@lbjurusan, \@lbinstitusi \\[3pt]
      \textbf{Fokus / Peran Kerja} & : & \@lbperan \\[3pt]
      \textbf{Anggota Tim} & : & \@lbanggota \\[3pt]
      \textbf{Periode Logbook} & : & \@lbperiodeglobal{} (18 September -- 22 Desember \@lbtahun) \\[3pt]
      \textbf{Lokasi Pelaksanaan} & : & \@lblokasi \\
    \end{tabular}
  \end{tcolorbox}

  \vspace{12mm}

  % Kartu Dosen Pembimbing
  \noindent
  \begin{minipage}[t]{0.48\textwidth}
    \begin{tcolorbox}[
      enhanced,
      colback=white,
      colframe=TableBorder,
      borderline north={2.2pt}{0pt}{PolibatamMaroon},
      arc=1.5pt,
      boxrule=0.5pt,
      left=10pt, right=10pt, top=8pt, bottom=8pt,
      equal height group=pembimbingcover
    ]
      {\fontsize{8}{10}\selectfont\bfseries\color{SubtleGray}DOSEN PEMBIMBING 1\par}
      \vspace{4pt}
      {\fontsize{9.5}{12}\selectfont\bfseries\color{PolibatamNavy}\@lbpembimbingsatunama\par}
      \vspace{2pt}
      {\fontsize{8.5}{10.5}\selectfont\color{SubtleGray}NIK: \@lbpembimbingsatunik\par}
    \end{tcolorbox}
  \end{minipage}%
  \hfill
  \begin{minipage}[t]{0.48\textwidth}
    \begin{tcolorbox}[
      enhanced,
      colback=white,
      colframe=TableBorder,
      borderline north={2.2pt}{0pt}{PolibatamMaroon},
      arc=1.5pt,
      boxrule=0.5pt,
      left=10pt, right=10pt, top=8pt, bottom=8pt,
      equal height group=pembimbingcover
    ]
      {\fontsize{8}{10}\selectfont\bfseries\color{SubtleGray}DOSEN PEMBIMBING 2\par}
      \vspace{4pt}
      {\fontsize{9.5}{12}\selectfont\bfseries\color{PolibatamNavy}\@lbpembimbingduanama\par}
      \vspace{2pt}
      {\fontsize{8.5}{10.5}\selectfont\color{SubtleGray}NIK: \@lbpembimbingduanik\par}
    \end{tcolorbox}
  \end{minipage}

  \vfill
  \begin{center}
    {\fontsize{9}{12}\selectfont\color{SubtleGray}Batam, Desember \@lbtahun}
  \end{center}
  \vspace{14mm}
  \end{titlepage}
}

% --- Helper Inline: Referensi Gambar, Kode & Badge Status ---
\newtcbox{\@figpill}{
  on line,
  arc=1.6pt,
  colback=FigBadgeBg,
  colframe=PolibatamNavy!45,
  boxrule=0.35pt,
  left=2.6pt, right=2.6pt, top=1.0pt, bottom=1.0pt,
  boxsep=0pt,
  fontupper=\fontsize{7}{8.3}\selectfont\bfseries\color{PolibatamNavy}
}

\newcommand{\reffig}[1]{\hyperref[#1]{\@figpill{Gambar~\ref*{#1}}}}

\newcommand{\kode}[1]{{\footnotesize\ttfamily\color{PolibatamNavy!90!black}#1}}

\newtcbox{\@statuspill}[2]{
  on line,
  arc=2pt,
  colback=#1,
  colframe=#2!55,
  boxrule=0.45pt,
  left=3.5pt, right=3.5pt, top=1.6pt, bottom=1.6pt,
  boxsep=0pt,
  fontupper=\fontsize{7}{8.5}\selectfont\bfseries\color{#2}
}

\newcommand{\statusselesai}{\@statuspill{StatusDoneBg}{StatusDone}{Selesai}}
\newcommand{\statusverifikasi}{\@statuspill{StatusVerifyBg}{StatusVerify}{Terverifikasi}}
\newcommand{\statusproses}{\@statuspill{StatusWipBg}{StatusWip}{Berlanjut}}
\newcommand{\statuscatatan}{\@statuspill{StatusNoteBg}{StatusNote}{Catatan}}

% --- Header Mingguan Standar ---
% Argumen: {No}{Periode Tanggal}{Topik Utama}{Fokus Kerja}{Target Mingguan}
\newcommand{\logbookweekheader}[5]{%
  \if@lbstandalone
    \if@lbfirstweek
      \@lbfirstweekfalse
    \else
      \clearpage
    \fi
  \else
    \clearpage
  \fi
  \CurrentWeekLabel{Minggu ke-#1}%
  \renewcommand{\@lbcurrentperiod}{#2}%
  \setcounter{figure}{0}%
  \renewcommand{\thefigure}{#1.\arabic{figure}}%
  \renewcommand{\theHfigure}{#1.\arabic{figure}}%
  \phantomsection
  \addcontentsline{toc}{section}{Minggu ke-#1: #3}%
  % Strip judul PolibatamMaroon
  \noindent\begin{tcolorbox}[
    enhanced,
    colback=PolibatamMaroon,
    colframe=PolibatamMaroon,
    arc=1.5pt,
    boxrule=0pt,
    left=10pt, right=10pt, top=6pt, bottom=6pt,
    after skip=3.5pt
  ]
    \begin{tabular}{@{}p{0.62\linewidth}@{}p{0.38\linewidth}@{}}
      {\fontsize{12.5}{15}\selectfont\bfseries\color{white}LOGBOOK MINGGU KE-#1}
      & \raggedleft\arraybackslash{\fontsize{9.2}{12}\selectfont\bfseries\color{white!92}#2}
    \end{tabular}
  \end{tcolorbox}
  % Kartu metadata mingguan 2 kolom
  \noindent\begin{tcolorbox}[
    enhanced,
    colback=SoftBg,
    colframe=TableBorder,
    boxrule=0.5pt,
    arc=1.5pt,
    left=8pt, right=8pt, top=5pt, bottom=5pt,
    after skip=6pt
  ]
    \fontsize{8.2}{10.6}\selectfont
    \renewcommand{\arraystretch}{1.16}%
    \begin{tabular}{@{}>{\raggedright\arraybackslash}p{2.35cm}@{\hspace{3pt}}c@{\hspace{4pt}}>{\raggedright\arraybackslash}p{5.7cm}@{\hspace{8pt}}>{\raggedright\arraybackslash}p{1.95cm}@{\hspace{3pt}}c@{\hspace{4pt}}>{\raggedright\arraybackslash}p{5.6cm}@{}}
      \textbf{Mahasiswa} & : & \@lbnama & \textbf{NIM} & : & \@lbnim \\
      \textbf{Program Studi} & : & \@lbprodi & \textbf{Fokus Kerja} & : & #4 \\
      \textbf{Topik Utama} & : & \multicolumn{4}{@{}>{\raggedright\arraybackslash}p{13.85cm}@{}}{\textbf{\color{PolibatamNavy}#3}} \\
      \textbf{Target Mingguan} & : & \multicolumn{4}{@{}>{\raggedright\arraybackslash}p{13.85cm}@{}}{#5} \\
    \end{tabular}
  \end{tcolorbox}
  \vspace{1pt}
  {\fontsize{9.2}{11.8}\selectfont\bfseries\color{PolibatamNavy}A. Daftar Aktivitas dan Luaran Teknis\par}
  \vspace{1.5pt}
}

% --- Tabel Kegiatan (xltabular multi-halaman) ---
\newenvironment{tabelkegiatan}{%
  \fontsize{8.0}{10.45}\selectfont
  \setlength{\tabcolsep}{4pt}%
  \renewcommand{\arraystretch}{1.25}%
  \setlength{\LTpre}{2pt}%
  \setlength{\LTpost}{5pt}%
  \xltabular{\textwidth}{%
    >{\raggedright\arraybackslash}p{2.05cm}|
    >{\raggedright\arraybackslash}X|
    >{\raggedright\arraybackslash}p{4.35cm}|
    >{\centering\arraybackslash}p{1.95cm}
  }%
  \rowcolor{PolibatamNavy}%
  \textcolor{white}{\textbf{Tanggal}} &
  \textcolor{white}{\textbf{Aktivitas \& Uraian Teknis}} &
  \textcolor{white}{\textbf{Luaran \& Bukti Gambar}} &
  \textcolor{white}{\textbf{Status}} \\
  \endfirsthead
  \rowcolor{PolibatamNavy}%
  \textcolor{white}{\textbf{Tanggal}} &
  \textcolor{white}{\textbf{Aktivitas \& Uraian Teknis (lanjutan)}} &
  \textcolor{white}{\textbf{Luaran \& Bukti Gambar}} &
  \textcolor{white}{\textbf{Status}} \\
  \endhead
  \hline
  \endfoot
  \hline
  \endlastfoot
}{%
  \endxltabular
  \normalsize
}

\newcommand{\kegiatan}[4]{%
  \textbf{\color{PolibatamNavy}#1} & #2 & #3 & #4 \\
  \hline
}

% --- Kotak Ringkasan Hasil & Metrik Terukur ---
\newtcolorbox{ringkasanhasil}[1][B. Ringkasan Hasil dan Metrik Terukur]{
  enhanced,
  breakable,
  colback=SoftBg,
  colframe=TableBorder,
  borderline west={3pt}{0pt}{PolibatamNavy},
  boxrule=0.5pt,
  arc=1.5pt,
  left=8.5pt, right=8.5pt, top=5.5pt, bottom=5.5pt,
  before skip=5pt, after skip=5pt,
  fonttitle=\fontsize{8.9}{11.2}\selectfont\bfseries\color{PolibatamNavy},
  colbacktitle=SoftBg,
  titlerule=0.4pt,
  titlerule style=TableBorder!70,
  toptitle=3pt, bottomtitle=2pt,
  title={#1},
  fontupper=\fontsize{8.2}{10.9}\selectfont
}

% --- Kotak Kendala & Solusi ---
\newtcolorbox{kendalasolusi}[1][C. Kendala Teknis dan Penyelesaian]{
  enhanced,
  breakable,
  colback=RoseBg,
  colframe=PolibatamMaroon!35,
  borderline west={3pt}{0pt}{PolibatamMaroon},
  boxrule=0.5pt,
  arc=1.5pt,
  left=8.5pt, right=8.5pt, top=5.5pt, bottom=5.5pt,
  before skip=3.5pt, after skip=5pt,
  fonttitle=\fontsize{8.9}{11.2}\selectfont\bfseries\color{PolibatamMaroon},
  colbacktitle=RoseBg,
  titlerule=0.4pt,
  titlerule style=PolibatamMaroon!30,
  toptitle=3pt, bottomtitle=2pt,
  title={#1},
  fontupper=\fontsize{8.2}{10.9}\selectfont
}

\newcommand{\itemkendala}[2]{%
  \par\noindent\begin{minipage}{\linewidth}
    \textbf{\color{PolibatamMaroon}Kendala:} #1 \par\vspace{0.8pt}
    \textbf{\color{PolibatamNavy}Solusi:} #2 \par
  \end{minipage}\par\vspace{3.5pt}%
}

% --- Kotak Rencana Minggu Berikutnya ---
\newtcolorbox{rencanaberikutnya}[1][D. Rencana Kerja Minggu Berikutnya]{
  enhanced,
  breakable,
  colback=NeutralBg,
  colframe=TableBorder,
  borderline west={3pt}{0pt}{SubtleGray},
  boxrule=0.5pt,
  arc=1.5pt,
  left=8.5pt, right=8.5pt, top=5.5pt, bottom=5.5pt,
  before skip=3.5pt, after skip=6pt,
  fonttitle=\fontsize{8.9}{11.2}\selectfont\bfseries\color{SubtleGray!80!black},
  colbacktitle=NeutralBg,
  titlerule=0.4pt,
  titlerule style=TableBorder!70,
  toptitle=3pt, bottomtitle=2pt,
  title={#1},
  fontupper=\fontsize{8.2}{10.9}\selectfont
}

% --- Bagian Dokumentasi Visual & Bukti Teknis ---
\newcommand{\judulbuktivisual}[1][E. Dokumentasi Visual dan Bukti Teknis]{%
  \par\vspace{4pt}%
  \noindent{\fontsize{9.2}{11.8}\selectfont\bfseries\color{PolibatamNavy}#1\par}%
  \vspace{2pt}%
}

% 1 gambar tunggal non-floating
% Argumen: [tinggi maks]{path}{caption}{label}
\newcommand{\logbookfig}[4][7.6cm]{%
  \par\vspace{3pt}\noindent
  \begin{minipage}{\linewidth}
    \begin{tcolorbox}[
      enhanced,
      colback=white,
      colframe=TableBorder,
      boxrule=0.45pt,
      arc=1.5pt,
      left=6pt, right=6pt, top=6pt, bottom=5pt,
      before skip=0pt, after skip=2pt
    ]
      \centering
      \includegraphics[width=0.96\linewidth, height=#1, keepaspectratio]{#2}\par
      \vspace{2pt}
      \captionsetup{type=figure}%
      \captionof{figure}{#3}\label{#4}
    \end{tcolorbox}
  \end{minipage}\par\vspace{4pt}%
}

% 2 gambar berdampingan non-floating
% Argumen: [tinggi maks]{path1}{subcap1}{path2}{subcap2}{caption}{label}
\newcommand{\logbookfigpair}[7][5.4cm]{%
  \par\vspace{3pt}\noindent
  \begin{minipage}{\linewidth}
    \begin{tcolorbox}[
      enhanced,
      colback=white,
      colframe=TableBorder,
      boxrule=0.45pt,
      arc=1.5pt,
      left=6pt, right=6pt, top=6pt, bottom=5pt,
      before skip=0pt, after skip=2pt
    ]
      \begin{minipage}[t]{0.485\linewidth}
        \centering
        \includegraphics[width=\linewidth, height=#1, keepaspectratio]{#2}\par
        \vspace{2pt}
        {\scriptsize\color{SubtleGray}\textbf{(a)} #3}
      \end{minipage}%
      \hfill
      \begin{minipage}[t]{0.485\linewidth}
        \centering
        \includegraphics[width=\linewidth, height=#1, keepaspectratio]{#4}\par
        \vspace{2pt}
        {\scriptsize\color{SubtleGray}\textbf{(b)} #5}
      \end{minipage}\par
      \vspace{3pt}
      \captionsetup{type=figure}%
      \captionof{figure}{#6}\label{#7}
    \end{tcolorbox}
  \end{minipage}\par\vspace{4pt}%
}

% 3 gambar berdampingan non-floating
% Argumen: [tinggi maks]{path1}{subcap1}{path2}{subcap2}{path3}{subcap3}{caption}{label}
\newcommand{\logbookfigtriple}[9][4.4cm]{%
  \par\vspace{3pt}\noindent
  \begin{minipage}{\linewidth}
    \begin{tcolorbox}[
      enhanced,
      colback=white,
      colframe=TableBorder,
      boxrule=0.45pt,
      arc=1.5pt,
      left=5pt, right=5pt, top=6pt, bottom=5pt,
      before skip=0pt, after skip=2pt
    ]
      \begin{minipage}[t]{0.32\linewidth}
        \centering
        \includegraphics[width=\linewidth, height=#1, keepaspectratio]{#2}\par
        \vspace{2pt}
        {\scriptsize\color{SubtleGray}\textbf{(a)} #3}
      \end{minipage}%
      \hfill
      \begin{minipage}[t]{0.32\linewidth}
        \centering
        \includegraphics[width=\linewidth, height=#1, keepaspectratio]{#4}\par
        \vspace{2pt}
        {\scriptsize\color{SubtleGray}\textbf{(b)} #5}
      \end{minipage}%
      \hfill
      \begin{minipage}[t]{0.32\linewidth}
        \centering
        \includegraphics[width=\linewidth, height=#1, keepaspectratio]{#6}\par
        \vspace{2pt}
        {\scriptsize\color{SubtleGray}\textbf{(c)} #7}
      \end{minipage}\par
      \vspace{3pt}
      \captionsetup{type=figure}%
      \captionof{figure}{#8}\label{#9}
    \end{tcolorbox}
  \end{minipage}\par\vspace{4pt}%
}

% Diagram vektor TikZ dalam kartu gambar seragam
% Argumen: {kode_tikz}{caption}{label}
\newcommand{\logbooktikzfig}[3]{%
  \par\vspace{3pt}\noindent
  \begin{minipage}{\linewidth}
    \begin{tcolorbox}[
      enhanced,
      colback=white,
      colframe=TableBorder,
      boxrule=0.45pt,
      arc=1.5pt,
      left=6pt, right=6pt, top=7pt, bottom=5pt,
      before skip=0pt, after skip=2pt
    ]
      \centering
      #1\par
      \vspace{3pt}
      \captionsetup{type=figure}%
      \captionof{figure}{#2}\label{#3}
    \end{tcolorbox}
  \end{minipage}\par\vspace{4pt}%
}

% --- Bagian Ringkasan Eksekutif ---
\newcommand{\logbooksectiontitle}[2]{%
  \clearpage
  \CurrentWeekLabel{#1}%
  \phantomsection
  \addcontentsline{toc}{section}{#1}%
  \noindent\begin{tcolorbox}[
    enhanced,
    colback=PolibatamMaroon,
    colframe=PolibatamMaroon,
    arc=1.5pt,
    boxrule=0pt,
    left=10pt, right=10pt, top=6.5pt, bottom=6.5pt,
    after skip=6pt
  ]
    \begin{tabular}{@{}p{0.68\linewidth}@{}p{0.32\linewidth}@{}}
      {\fontsize{12.5}{15}\selectfont\bfseries\color{white}\MakeUppercase{#1}}
      & \raggedleft\arraybackslash{\fontsize{9}{12}\selectfont\color{white!90}#2}
    \end{tabular}
  \end{tcolorbox}
}

\endinput
