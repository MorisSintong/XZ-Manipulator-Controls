<#
.SYNOPSIS
    Skrip kompilasi LaTeX multi-anggota untuk Logbook Tugas Akhir Politeknik Negeri Batam.
.DESCRIPTION
    Mengompilasi PDF gabungan, satu minggu tertentu, atau seluruh minggu secara terpisah
    untuk anggota tim tertentu di docs\logbook\<Member>\ menggunakan kelas bersama
    docs\logbook\polibatam-logbook.cls.
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File docs\logbook\build.ps1 -Member moris
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File docs\logbook\build.ps1 -Member moris -Week 10
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File docs\logbook\build.ps1 -Member moris -AllWeeks
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File docs\logbook\build.ps1 -Member husein -AllWeeks
#>
[CmdletBinding()]
param(
    [string]$Member = 'moris',
    [int]$Week = 0,
    [switch]$AllWeeks
)

$ErrorActionPreference = 'Stop'

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$MemberDir = Join-Path $RootDir $Member
$MetadataFile = Join-Path $MemberDir 'metadata.tex'
$WeeksDir = Join-Path $MemberDir 'weeks'
$BuildDir = Join-Path $MemberDir 'build'
$OutDir = Join-Path $MemberDir 'output'

if (-not (Test-Path $MemberDir -PathType Container)) {
    Write-Error "Folder anggota tidak ditemukan: $MemberDir"
    exit 1
}
if (-not (Test-Path $MetadataFile)) {
    Write-Error "File metadata tidak ditemukan: $MetadataFile"
    exit 1
}
if (-not (Test-Path $WeeksDir -PathType Container)) {
    Write-Error "Folder weeks tidak ditemukan: $WeeksDir"
    exit 1
}

# Ekstrak NIM otomatis dari metadata.tex
$MetaText = Get-Content -Path $MetadataFile -Raw -Encoding UTF8
$Nim = 'NIM'
if ($MetaText -match '\\setnim\{([^}]+)\}') {
    $Nim = $Matches[1].Trim()
}

# Slug nama berhuruf kapital awal dari nama folder anggota
$NamaSlug = (Get-Culture).TextInfo.ToTitleCase($Member.ToLower())

# Tentukan rentang minggu otomatis dari file minggu_*.tex
$WeekFiles = Get-ChildItem -Path $WeeksDir -Filter 'minggu_*.tex' | Sort-Object Name
$WeekNums = @()
foreach ($wf in $WeekFiles) {
    if ($wf.BaseName -match '^minggu_(\d+)$') {
        $WeekNums += [int]$Matches[1]
    }
}
if ($WeekNums.Count -gt 0) {
    $MinW = '{0:D2}' -f [int](($WeekNums | Measure-Object -Minimum).Minimum)
    $MaxW = '{0:D2}' -f [int](($WeekNums | Measure-Object -Maximum).Maximum)
    $RangeLabel = if ($MinW -eq $MaxW) { $MinW } else { "$MinW-$MaxW" }
} else {
    $RangeLabel = 'All'
}

New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$PdfLatex = Get-Command pdflatex -ErrorAction SilentlyContinue
if (-not $PdfLatex) {
    Write-Error "pdflatex tidak ditemukan di PATH. Pastikan TeX Live atau MiKTeX terpasang."
    exit 1
}

# Konfigurasi TEXINPUTS agar pdflatex menemukan polibatam-logbook.cls di docs/logbook/
$OrigTexInputs = $env:TEXINPUTS
$RootTex = $RootDir.Replace('\', '/')
$MemberTex = $MemberDir.Replace('\', '/')
$env:TEXINPUTS = "$MemberTex//;$RootTex;$OrigTexInputs"

function Invoke-CompileStandalone {
    param([int]$WeekNum)
    $Padded = '{0:D2}' -f $WeekNum
    $WeekRel = "weeks/minggu_$Padded.tex"
    $WeekAbs = Join-Path $WeeksDir "minggu_$Padded.tex"
    if (-not (Test-Path $WeekAbs)) {
        Write-Error "File tidak ditemukan: $WeekAbs"
        exit 1
    }
    $JobName = "minggu_$Padded"
    $ArgInput = "\def\WeekFile{$WeekRel}\input{standalone_week.tex}"
    Write-Host "[BUILD] [$Member] Minggu $WeekNum -> $JobName.pdf ..." -ForegroundColor Cyan

    Push-Location $MemberDir
    try {
        for ($pass = 1; $pass -le 2; $pass++) {
            & pdflatex -interaction=nonstopmode -halt-on-error "-jobname=$JobName" -output-directory=build $ArgInput | Out-Null
            if ($LASTEXITCODE -ne 0) {
                Write-Error "Kompilasi gagal pada [$Member] Minggu $WeekNum (pass $pass). Periksa $BuildDir\$JobName.log"
                exit $LASTEXITCODE
            }
        }
    } finally {
        Pop-Location
    }

    $Dest = Join-Path $OutDir "Logbook_Minggu_${Padded}_${NamaSlug}_${Nim}.pdf"
    Copy-Item -Force (Join-Path $BuildDir "$JobName.pdf") $Dest
    Write-Host "[OK]    $Dest" -ForegroundColor Green
}

try {
    if ($AllWeeks) {
        foreach ($num in $WeekNums) {
            Invoke-CompileStandalone -WeekNum $num
        }
        exit 0
    }

    if ($Week -gt 0) {
        Invoke-CompileStandalone -WeekNum $Week
        exit 0
    }

    # Default: kompilasi dokumen gabungan main.tex (2 pass untuk TOC & LastPage)
    $MainFile = Join-Path $MemberDir 'main.tex'
    if (-not (Test-Path $MainFile)) {
        Write-Error "File main.tex tidak ditemukan: $MainFile"
        exit 1
    }
    Write-Host "[BUILD] [$Member] Kompilasi gabungan Minggu $RangeLabel (main.tex) ..." -ForegroundColor Cyan
    Push-Location $MemberDir
    try {
        for ($pass = 1; $pass -le 2; $pass++) {
            & pdflatex -interaction=nonstopmode -halt-on-error "-jobname=main" -output-directory=build 'main.tex' | Out-Null
            if ($LASTEXITCODE -ne 0) {
                Write-Error "Kompilasi [$Member] main.tex gagal pada pass $pass. Periksa $BuildDir\main.log"
                exit $LASTEXITCODE
            }
        }
    } finally {
        Pop-Location
    }

    $CombinedDest = Join-Path $OutDir "Logbook_Minggu_${RangeLabel}_${NamaSlug}_${Nim}.pdf"
    Copy-Item -Force (Join-Path $BuildDir 'main.pdf') $CombinedDest
    Write-Host "[OK]    $CombinedDest" -ForegroundColor Green
} finally {
    $env:TEXINPUTS = $OrigTexInputs
}
