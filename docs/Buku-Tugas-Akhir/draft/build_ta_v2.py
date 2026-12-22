"""Build clean and diff-highlighted copies of TA-2026.docx (1:1 clone).

Leaves docs/Buku-Tugas-Akhir/TA-2026.docx completely untouched and produces:
  1. docs/Buku-Tugas-Akhir/TA-2026-revised-clean.docx (and synced draft/TA-2026-v2.docx)
  2. docs/Buku-Tugas-Akhir/TA-2026-revised-highlighted.docx (3-tier semantic diff
     highlighting + native Word margin comments + Executive Change Summary box)

Preserves Polibatam A5 (14.8 x 21.0 cm) page geometry, margins, cover page,
Lembar Pengesahan, Roman/Arabic section breaks, headers/footers, TOC/TOF/LOT
fields, Lampiran, and native Word styles while replacing Abstrak/Abstract and
BAB I-V + Daftar Pustaka from the verified Markdown drafts.
"""

from __future__ import annotations

import copy
import difflib
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Iterable

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt
from lxml import etree
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[3]
THESIS_DIR = REPO_ROOT / "docs" / "Buku-Tugas-Akhir"
DRAFT_DIR = THESIS_DIR / "draft"
ORIG_DOCX = THESIS_DIR / "TA-2026.docx"
OUT_CLEAN_DOCX = THESIS_DIR / "TA-2026-revised-clean.docx"
OUT_V2_DOCX = DRAFT_DIR / "TA-2026-v2.docx"
OUT_HL_DOCX = THESIS_DIR / "TA-2026-revised-highlighted.docx"

# Polibatam A5 printable width: 14.8 - (2.5 + 1.8) = 10.5 cm
TEXT_WIDTH_CM = 10.4
MAX_IMG_WIDTH_CM = 10.0
MAX_IMG_HEIGHT_CM = 11.8

CHAPTER_FILES = [
    DRAFT_DIR / "bab1_pendahuluan.md",
    DRAFT_DIR / "bab2_tinjauan_pustaka.md",
    DRAFT_DIR / "bab3_metodologi.md",
    DRAFT_DIR / "bab4_hasil_pembahasan.md",
    DRAFT_DIR / "bab5_kesimpulan_daftar_pustaka.md",
]

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
COMMENTS_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"
COMMENTS_CT = "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"

# Subtle, readable semantic colors for TA-2026-revised-highlighted.docx
HL_MOD_BG = "FFF9C4"       # Soft yellow fill for heavily rewritten paragraphs
HL_MOD_BORDER = "F9A825"   # Amber left accent border
HL_MOD_HDR = "FFF3CD"      # Warm yellow table header tint
HL_MOD_CELL = "FFFDE7"     # Subtle yellow table data tint
HL_NEW_BG = "EDF7ED"       # Very light green fill for newly added sections/content
HL_NEW_BORDER = "2E7D32"   # Clean green left accent border
HL_NEW_HDR = "DCEDC8"      # Light green table header tint
HL_NEW_CELL = "F4FBF4"     # Very light green table data tint

OMML_CACHE: dict[str, etree._Element] = {}

# Exact sections added after the original proposal TA-2026.docx (Tier 2: new)
NEW_H2_PREFIXES = (
    "1.7",
    "2.5",
    "2.6",
    "2.9",
    "2.15",
    "2.16",
    "3.6",
    "3.7",
)

NEW_H3_PREFIXES = (
    "2.2.1",
    "2.2.2",
    "2.3.3",
    "2.4.2",
    "2.7.3",
    "2.8.1",
    "2.8.2",
    "3.1.2",
    "3.1.3",
    "3.1.4",
    "3.2.3",
    "3.2.9",
    "3.3.5",
    "3.3.6",
    "3.4.5",
    "3.5.3",
    "3.5.4",
    "3.5.5",
    "3.7.1",
    "3.7.2",
    "3.7.3",
    "3.7.4",
    "3.7.5",
    "3.7.6",
)

# Native Word margin comments explaining major diffs vs TA-2026.docx
SECTION_COMMENTS: dict[str, str] = {
    "BAB I": "Diperbarui dari proposal awal: menambahkan arsitektur aktual (STM32H723ZET6 SKR Octopus Pro V1.1, NEMA 11 R-axis, bare-metal superloop, 24V discrete PLC handshake, YOLO26n + CUDA Graph + PCA + homografi 3×3), target kuantitatif Tabel 1.1, status jujur kualifikasi subsistem vs Tahap 4 [TBD], serta perbaikan ketepatan sitasi [3], [4], [42].",
    "1.7": "Subbab baru: menambahkan Sistematika Penulisan buku Tugas Akhir (tidak ada pada proposal awal TA-2026.docx).",
    "BAB II": "Diperbarui menyeluruh dari proposal awal: STM32F446RE → STM32H723ZET6, FreeRTOS → bare-metal superloop + IWDG1, Modbus TCP/IP → I/O diskret 24 V terisolasi, micro-servo → NEMA 11 36T:36T, I2C3 → I2C4, serta tambahan teori homografi, PCA, CUDA Graph, CRC16, AS5600 LUT, dan standar acuan + audit sitasi ([16], [21], [30], [35], [53], [59]).",
    "2.5": "Mengganti subbab lama '2.5 STM32F446RE' dengan platform aktual STM32H723ZET6 pada papan BIGTREETECH SKR Octopus Pro V1.1.",
    "2.6": "Mengganti subbab lama '2.6 DMA' dan '2.7 RTOS (FreeRTOS)' dengan arsitektur firmware aktual bare-metal superloop, ISR hardware timer, DMA profil diagnostik, dan watchdog 4 subsistem.",
    "2.7.3": "Subbab baru: menjelaskan mengapa Modbus TCP/IP (yang direncanakan di proposal awal) tidak dipakai dan diganti I/O diskret 24 V terisolasi.",
    "2.8": "Diperbarui: bus encoder sumbu Z berubah dari I2C3 ke I2C4 (PB6/PB7, J43), ditambahkan kalibrasi LUT Flash 256-bin dan pengawasan following error.",
    "2.9": "Subbab baru/diperluas: spesifikasi lengkap protokol biner UART 18 byte ber-CRC16-CCITT-FALSE dan respons biner D3 7E.",
    "2.10": "Diperbarui: membedakan jalur konfigurasi SPI1 vs pembangkit pulsa STEP/DIR (hardware timer STM32H723 [35]) serta StallGuard4 [16] vs estimasi sudut beban back-EMF [53].",
    "2.11": "Diperbarui: konfigurasi XZ + R aktual (NEMA 11 36T:36T 1:1 menggantikan rencana awal micro-servo PWM) dan catatan self-locking T8×8.",
    "2.14": "Diperbarui dari audit sitasi: membedakan riset grip/bin-picking berbasis visi 3D (Jiang et al. [21]) dari desain micro-gripper tanpa visi (Fontana et al. [22]).",
    "2.15": "Subbab baru: Tabel 2.10 memetakan setiap subbab teori ke modul implementasi aktual.",
    "2.16": "Subbab baru: Tabel 2.11 menegaskan status bukti tiap kelompok klaim (desain vs pengukuran).",
    "BAB III": "Diperbarui menyeluruh: alur penelitian Model-V, konfigurasi kamera aktual (binning 2×2 1296×972, BayerGR8, exposure 8 ms, gain 0 dB), pipeline YOLO26n + CUDA Graph + PCA + tracker 4 arah, elektrikal SKR Octopus Pro V1.1, mekanik redesain 16 bagian PLA+ 36T:36T, FEA CalculiX, firmware xz_firmware, serta protokol uji subsistem aktual.",
    "3.4": "Diperbarui: mengganti wiring NUCLEO-F446RE dengan SKR Octopus Pro V1.1 (TMC2240 SPI1, AS5600 I2C1/I2C4, SEGGER RTT ch.1 500 Hz, dan handshake relai diskret 24 V ke PLC).",
    "3.5": "Diperbarui & diperluas: redesain CAD produksi 16 bagian PLA+ (36T:36T), dimensi torsi statik, dan metodologi FEA CalculiX Prior vs After (anisotropi FDM [60], [61]).",
    "3.6": "Bagian baru/ditulis ulang: arsitektur firmware C11 xz_firmware, urutan homing StallGuard4, diagram FSM PICK, dan interlock PLC.",
    "3.7": "Bagian baru/diperluas: mengganti protokol uji rencana awal dengan protokol aktual kualifikasi vision 7 fase, LUT AS5600, diagnostik SEGGER RTT A1–A6, dan uji unit host.",
    "BAB IV": "BAB BARU (menggantikan 'Bab 4. Jadwal Pelaksanaan' pada proposal awal): berisi seluruh hasil pengukuran aktual subsistem Vision (2026-12-19), AS5600 + LUT Flash + I2C (2026-12-08), SEGGER RTT gerak/termal (2026-12-08 & 2026-12-10), studi CAD/FEA Prior vs After (2026-12-21), serta slot [TBD] untuk uji integrasi live Tahap 4.",
    "BAB V": "BAB BARU (tidak ada pada proposal awal): menyajikan Kesimpulan yang menjawab 5 rumusan masalah berdasarkan data terukur + status [TBD] yang jujur, serta 9 Saran prioritas.",
    "DAFTAR PUSTAKA": "Diperluas dari 23 referensi (TA-2026.docx awal) menjadi 62 referensi terverifikasi (citation audit selesai): [1]–[23] diperbarui/dirapikan (termasuk penghapusan tanggal 'Dec. 2026' yang belum terkonfirmasi pada [10]) dan [24]–[62] ditambahkan untuk standar, datasheet, PCA, homografi, CUDA Graph, AS5600 LUT, CRC16, FEA/FDM, dan literatur tambahan.",
}

# LaTeX symbol replacements fallback (only used if pandoc OMML cache misses)
LATEX_SUBS = [
    (r"\times", "×"), (r"\cdot", "·"), (r"\pm", "±"), (r"\leq", "≤"),
    (r"\le", "≤"), (r"\geq", "≥"), (r"\ge", "≥"), (r"\approx", "≈"),
    (r"\neq", "≠"), (r"\rightarrow", "→"), (r"\to", "→"), (r"\leftrightarrow", "↔"),
    (r"\degree", "°"), (r"^\circ", "°"), (r"\circ", "°"), (r"\mu", "µ"),
    (r"\sigma", "σ"), (r"\theta", "θ"), (r"\Delta", "Δ"), (r"\delta", "δ"),
    (r"\omega", "ω"), (r"\alpha", "α"), (r"\beta", "β"), (r"\gamma", "γ"),
    (r"\eta", "η"), (r"\nu", "ν"), (r"\rho", "ρ"), (r"\pi", "π"),
    (r"\tau", "τ"), (r"\phi", "φ"), (r"\sum", "Σ"), (r"\sqrt", "√"),
    (r"\infty", "∞"), (r"\,", " "), (r"\;", " "), (r"\qquad", "   "),
    (r"\quad", "  "), (r"\left", ""), (r"\right", ""), (r"\bigl", ""),
    (r"\bigr", ""), (r"\Bigl", ""), (r"\Bigr", ""), (r"\big", ""),
    (r"\Big", ""), (r"\dots", "…"), (r"\ldots", "…"), (r"\in", "∈"),
    (r"\equiv", "≡"), (r"\bar", ""), (r"\hat", ""), (r"\vec", ""), (r"\!", ""),
]


# ---------------------------------------------------------------------------
# Comment Manager (writes valid OOXML word/comments.xml)
# ---------------------------------------------------------------------------

class CommentManager:
    def __init__(self, enabled: bool = False) -> None:
        self.enabled = enabled
        self._items: list[tuple[int, str]] = []
        self._next_id = 0

    def attach(self, paragraph, text: str) -> None:
        if not self.enabled or not text:
            return
        cid = self._next_id
        self._next_id += 1
        self._items.append((cid, text))

        p_el = paragraph._p
        pPr = p_el.find(qn("w:pPr"))
        insert_pos = (list(p_el).index(pPr) + 1) if pPr is not None else 0

        start = OxmlElement("w:commentRangeStart")
        start.set(qn("w:id"), str(cid))
        p_el.insert(insert_pos, start)

        end = OxmlElement("w:commentRangeEnd")
        end.set(qn("w:id"), str(cid))
        p_el.append(end)

        r = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")
        rStyle = OxmlElement("w:rStyle")
        rStyle.set(qn("w:val"), "CommentReference")
        rPr.append(rStyle)
        r.append(rPr)
        ref = OxmlElement("w:commentReference")
        ref.set(qn("w:id"), str(cid))
        r.append(ref)
        p_el.append(r)

    def build_xml_bytes(self) -> bytes:
        root = etree.Element(f"{{{W_NS}}}comments", nsmap={"w": W_NS})
        for cid, msg in self._items:
            c = etree.SubElement(
                root,
                f"{{{W_NS}}}comment",
                {
                    f"{{{W_NS}}}id": str(cid),
                    f"{{{W_NS}}}author": "Revisi TA-2026",
                    f"{{{W_NS}}}date": "2026-12-22T00:00:00Z",
                    f"{{{W_NS}}}initials": "REV",
                },
            )
            p = etree.SubElement(c, f"{{{W_NS}}}p")
            r = etree.SubElement(p, f"{{{W_NS}}}r")
            rPr = etree.SubElement(r, f"{{{W_NS}}}rPr")
            sz = etree.SubElement(rPr, f"{{{W_NS}}}sz")
            sz.set(f"{{{W_NS}}}val", "18")
            t = etree.SubElement(r, f"{{{W_NS}}}t")
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            t.text = msg
        return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone="yes")

    @property
    def count(self) -> int:
        return len(self._items)


# ---------------------------------------------------------------------------
# Original TA-2026.docx Baseline Index (for clean semantic diff comparison)
# ---------------------------------------------------------------------------

def norm_text(s: str) -> str:
    s = re.sub(r"\*|`|\$|\[([^\]]+)\]\([^)]+\)", lambda m: m.group(1) if m.group(1) else "", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def load_orig_baseline(docx_path: Path) -> dict[str, list[str]]:
    """Extract normalized text paragraphs per zone from original TA-2026.docx."""
    zones: dict[str, list[str]] = {
        "ABSTRAK": [],
        "ABSTRACT": [],
        "BAB I": [],
        "BAB II": [],
        "BAB III": [],
        "DAFTAR PUSTAKA": [],
    }
    with zipfile.ZipFile(docx_path) as z:
        root = etree.fromstring(z.read("word/document.xml"))
    body = root.find(f"{{{W_NS}}}body")
    if body is None:
        return zones

    cur_zone = ""
    for el in list(body):
        if el.tag != f"{{{W_NS}}}p":
            continue
        pStyle = el.find(f"{{{W_NS}}}pPr/{{{W_NS}}}pStyle")
        st = pStyle.attrib.get(f"{{{W_NS}}}val", "") if pStyle is not None else ""
        txt = "".join(t.text or "" for t in el.iter(f"{{{W_NS}}}t")).strip()
        if not txt:
            continue
        if st == "Heading1":
            low = txt.lower()
            if low == "abstrak":
                cur_zone = "ABSTRAK"
                continue
            if low == "abstract":
                cur_zone = "ABSTRACT"
                continue
            if low == "pendahuluan":
                cur_zone = "BAB I"
                continue
            if low == "tinjauan pustaka":
                cur_zone = "BAB II"
                continue
            if "metodologi" in low:
                cur_zone = "BAB III"
                continue
            if "jadwal pelaksanaan" in low:
                cur_zone = "JADWAL"
                continue
            if low == "daftar pustaka":
                cur_zone = "DAFTAR PUSTAKA"
                continue
            cur_zone = ""
            continue
        if cur_zone in zones:
            zones[cur_zone].append(txt)
    return zones


def best_orig_match(cand_plain: str, zone_paras: list[str]) -> tuple[str | None, float]:
    if not zone_paras or len(cand_plain) < 12:
        return None, 0.0
    nc = norm_text(cand_plain)
    best_txt = None
    best_ratio = 0.0
    for op in zone_paras:
        no = norm_text(op)
        if not no:
            continue
        # Fast length guard
        len_ratio = min(len(nc), len(no)) / max(len(nc), len(no))
        if len_ratio < 0.25:
            continue
        r = difflib.SequenceMatcher(None, nc, no).ratio()
        if r > best_ratio:
            best_ratio = r
            best_txt = op
    return best_txt, best_ratio


def compute_changed_word_indices(new_plain: str, old_plain: str) -> set[int]:
    """Return 0-based word indices in new_plain that were inserted or replaced."""
    new_words = new_plain.split()
    old_words = old_plain.split()
    new_norm = [w.lower().strip(".,;:()[]{}\"'`*") for w in new_words]
    old_norm = [w.lower().strip(".,;:()[]{}\"'`*") for w in old_words]
    sm = difflib.SequenceMatcher(None, old_norm, new_norm, autojunk=False)
    changed: set[int] = set()
    for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "insert"):
            for j in range(j1, j2):
                changed.add(j)
    # Smooth tiny 1-word unchanged islands between changed words for clean visual spans
    for j in range(1, len(new_words) - 1):
        if j not in changed and (j - 1) in changed and (j + 1) in changed:
            changed.add(j)
    return changed


# ---------------------------------------------------------------------------
# OOXML Formatting Helpers (strict child element order in <w:pPr>)
# ---------------------------------------------------------------------------

_PPR_ORDER = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr",
    "widowControl", "numPr", "suppressLineNumbers", "pBdr", "shd",
    "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct",
    "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
    "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents",
    "suppressOverlap", "jc", "textDirection", "textAlignment",
    "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr",
    "pPrChange",
]


def _ppr_insert_ordered(pPr, elem) -> None:
    tag_local = etree.QName(elem.tag).localname
    target_rank = _PPR_ORDER.index(tag_local) if tag_local in _PPR_ORDER else 999
    # Remove any existing child with same tag to prevent duplicates
    for old in list(pPr.findall(elem.tag)):
        pPr.remove(old)
    for idx, child in enumerate(list(pPr)):
        child_local = etree.QName(child.tag).localname
        child_rank = _PPR_ORDER.index(child_local) if child_local in _PPR_ORDER else 999
        if child_rank > target_rank:
            pPr.insert(idx, elem)
            return
    pPr.append(elem)


def style_paragraph_box(paragraph, fill_hex: str, left_border_hex: str, left_sz: str = "18", space_px: str = "4") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:left w:val="single" w:sz="{left_sz}" w:space="{space_px}" w:color="{left_border_hex}"/>'
        f"</w:pBdr>"
    )
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>')
    _ppr_insert_ordered(pPr, pBdr)
    _ppr_insert_ordered(pPr, shd)


def set_run_highlight(run, color_name: str) -> None:
    rPr = run._r.get_or_add_rPr()
    for old in list(rPr.findall(qn("w:highlight"))):
        rPr.remove(old)
    hl = OxmlElement("w:highlight")
    hl.set(qn("w:val"), color_name)
    rPr.append(hl)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in list(tcPr.findall(qn("w:shd"))):
        tcPr.remove(old)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top: int = 45, bottom: int = 45, left: int = 65, right: int = 65) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in list(tcPr.findall(qn("w:tcMar"))):
        tcPr.remove(old)
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color: str = "666666", sz: str = "4", left_color: str | None = None, left_sz: str = "18") -> None:
    tblPr = table._tbl.tblPr
    for old in list(tblPr.findall(qn("w:tblBorders"))):
        tblPr.remove(old)
    lc = left_color or color
    lsz = left_sz if left_color else sz
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="CCCCCC"/>'
        f'  <w:left w:val="single" w:sz="{lsz}" w:space="0" w:color="{lc}"/>'
        f'  <w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="CCCCCC"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


# ---------------------------------------------------------------------------
# Math / OMML Helpers
# ---------------------------------------------------------------------------

def _extract_braced(s: str, start: int) -> tuple[str, int] | None:
    if start >= len(s) or s[start] != "{":
        return None
    depth = 0
    for idx in range(start, len(s)):
        if s[idx] == "{":
            depth += 1
        elif s[idx] == "}":
            depth -= 1
            if depth == 0:
                return s[start + 1 : idx], idx + 1
    return None


def _replace_fracs(s: str) -> str:
    while r"\frac" in s:
        pos = s.find(r"\frac")
        i = pos + 5
        while i < len(s) and s[i].isspace():
            i += 1
        num = _extract_braced(s, i)
        if not num:
            break
        num_txt, nxt = num
        while nxt < len(s) and s[nxt].isspace():
            nxt += 1
        den = _extract_braced(s, nxt)
        if not den:
            break
        den_txt, end = den
        s = s[:pos] + f"({num_txt}) / ({den_txt})" + s[end:]
    return s


def clean_latex_expr(expr: str) -> str:
    s = expr.strip()
    for _ in range(3):
        for cmd in ("text", "mathrm", "mathbf", "mathit", "operatorname", "textbf", "underline"):
            s = re.sub(rf"\\{cmd}\{{([^{{}}]*)\}}", r"\1", s)
    s = _replace_fracs(s)
    s = re.sub(r"\\sqrt\{([^{}]+)\}", r"√(\1)", s)
    for old, new in LATEX_SUBS:
        s = s.replace(old, new)
    s = re.sub(r"\\([a-zA-Z]+)", r"\1", s)
    s = s.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", s).strip()


def strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def split_equation_number(expr: str) -> tuple[str, str]:
    s = expr.strip()
    m = re.search(r"\\tag\{([^}]+)\}\s*$", s)
    if m:
        return s[: m.start()].strip(), f"({m.group(1)})"
    m = re.search(r"(?:\\qquad|\\quad|\s)*\\text\{\((\d+\.\d+)\)\}\s*$", s)
    if m:
        return s[: m.start()].strip(), f"({m.group(1)})"
    m = re.search(r"(?:\\qquad|\\quad|\s)+\((\d+\.\d+)\)\s*$", s)
    if m:
        return s[: m.start()].strip(), f"({m.group(1)})"
    return s, ""


def build_omml_cache(chapter_texts: list[str]) -> None:
    OMML_CACHE.clear()
    unique_exprs: list[str] = []
    seen: set[str] = set()

    def register(expr: str) -> None:
        key = " ".join(expr.split())
        if key and key not in seen:
            seen.add(key)
            unique_exprs.append(key)

    for raw in chapter_texts:
        t = strip_html_comments(raw)
        t = re.sub(r"```.*?```", "", t, flags=re.DOTALL)
        for m in re.finditer(r"\$\$(.*?)\$\$", t, flags=re.DOTALL):
            body, _ = split_equation_number(m.group(1))
            register(body)
        t_nodisp = re.sub(r"\$\$.*?\$\$", "", t, flags=re.DOTALL)
        for m in re.finditer(r"(?<!\$)\$(?!\$)([^$\n]+?)(?<!\$)\$(?!\$)", t_nodisp):
            register(m.group(1))

    if not unique_exprs:
        return

    md_lines = [f"EQMARKER{idx} ${' '.join(expr.splitlines()).strip()}$" for idx, expr in enumerate(unique_exprs)]
    with tempfile.TemporaryDirectory(prefix="omml-batch-") as tmpdir:
        md_path = Path(tmpdir) / "eqs.md"
        docx_path = Path(tmpdir) / "eqs.docx"
        md_path.write_text("\n\n".join(md_lines) + "\n", encoding="utf-8")
        subprocess.run(
            ["pandoc", "-f", "markdown+tex_math_dollars", "-t", "docx", str(md_path), "-o", str(docx_path)],
            check=True,
            capture_output=True,
        )
        with zipfile.ZipFile(docx_path) as z:
            root = etree.fromstring(z.read("word/document.xml"))

    body_el = root.find(f"{{{W_NS}}}body")
    if body_el is None:
        return
    for p in body_el.findall(f"{{{W_NS}}}p"):
        txt = "".join(t.text or "" for t in p.iter(f"{{{W_NS}}}t"))
        m = re.search(r"EQMARKER(\d+)", txt)
        if not m:
            continue
        idx = int(m.group(1))
        omath = p.find(f".//{{{OMML_NS}}}oMath")
        if omath is not None:
            OMML_CACHE[unique_exprs[idx]] = omath


def clone_omath(expr: str, font_pt: float) -> etree._Element | None:
    src = OMML_CACHE.get(" ".join(expr.split()))
    if src is None:
        return None
    el = copy.deepcopy(src)
    half_pts = str(round(font_pt * 2))
    for mr in el.iter(f"{{{OMML_NS}}}r"):
        rPr = mr.find(f"{{{W_NS}}}rPr")
        if rPr is None:
            rPr = etree.Element(f"{{{W_NS}}}rPr")
            mr_pr = mr.find(f"{{{OMML_NS}}}rPr")
            insert_idx = (list(mr).index(mr_pr) + 1) if mr_pr is not None else 0
            mr.insert(insert_idx, rPr)
        sz = rPr.find(f"{{{W_NS}}}sz")
        if sz is None:
            sz = etree.SubElement(rPr, f"{{{W_NS}}}sz")
        sz.set(f"{{{W_NS}}}val", half_pts)
        szCs = rPr.find(f"{{{W_NS}}}szCs")
        if szCs is None:
            szCs = etree.SubElement(rPr, f"{{{W_NS}}}szCs")
        szCs.set(f"{{{W_NS}}}val", half_pts)
    return el


# ---------------------------------------------------------------------------
# Nested Markdown Inline Tokenizer (zero leaked *, **, or ` markers)
# ---------------------------------------------------------------------------

def tokenize_inline(text: str, bold: bool = False, italic: bool = False) -> list[tuple[str, str, bool, bool]]:
    """Return list of (kind, content, bold, italic) where kind in {'text', 'code', 'math'}."""
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    tokens: list[tuple[str, str, bool, bool]] = []
    i = 0
    n = len(text)
    buf: list[str] = []

    def flush() -> None:
        if buf:
            tokens.append(("text", "".join(buf), bold, italic))
            buf.clear()

    while i < n:
        ch = text[i]
        # Inline math $...$
        if ch == "$" and (i + 1 < n and text[i + 1] != "$"):
            end = text.find("$", i + 1)
            if end != -1 and "\n" not in text[i + 1 : end]:
                flush()
                tokens.append(("math", text[i + 1 : end].strip(), bold, italic))
                i = end + 1
                continue
        # Inline code `...`
        if ch == "`":
            end = text.find("`", i + 1)
            if end != -1 and "\n" not in text[i + 1 : end]:
                flush()
                tokens.append(("code", text[i + 1 : end], bold, italic))
                i = end + 1
                continue
        # Bold+italic ***...***
        if text.startswith("***", i):
            end = text.find("***", i + 3)
            if end != -1:
                flush()
                tokens.extend(tokenize_inline(text[i + 3 : end], bold=True, italic=True))
                i = end + 3
                continue
        # Bold **...** (can contain nested *italic*)
        if text.startswith("**", i):
            end = text.find("**", i + 2)
            if end != -1:
                flush()
                tokens.extend(tokenize_inline(text[i + 2 : end], bold=True, italic=italic))
                i = end + 2
                continue
        # Italic *...*
        if ch == "*" and (i + 1 < n and not text[i + 1].isspace()):
            end = text.find("*", i + 1)
            if end != -1 and "\n" not in text[i + 1 : end] and not text[end - 1].isspace():
                flush()
                tokens.extend(tokenize_inline(text[i + 1 : end], bold=bold, italic=True))
                i = end + 1
                continue
        buf.append(ch)
        i += 1

    flush()
    return tokens


def md_plain_text(text: str) -> str:
    """Convert inline markdown to plain text for diff similarity comparison."""
    parts = []
    for kind, content, _b, _it in tokenize_inline(text):
        if kind == "math":
            parts.append(clean_latex_expr(content))
        else:
            parts.append(content)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def _emit_text_run(paragraph, s: str, base_pt: float | None, bold: bool, italic: bool, hl_color: str | None) -> None:
    if not s:
        return
    r = paragraph.add_run(s)
    if base_pt:
        r.font.size = Pt(base_pt)
    if bold:
        r.bold = True
    if italic:
        r.italic = True
    if hl_color:
        set_run_highlight(r, hl_color)


def add_inline_runs(
    paragraph,
    text: str,
    base_pt: float | None = None,
    force_bold: bool = False,
    highlight_all: str | None = None,
    changed_word_indices: set[int] | None = None,
) -> None:
    """Render inline markdown with optional whole-span or word-level highlighting."""
    math_pt = base_pt if base_pt is not None else 9.0
    tokens = tokenize_inline(text, bold=force_bold, italic=False)

    if changed_word_indices is None:
        for kind, content, b, it in tokens:
            if kind == "math":
                omath = clone_omath(content, font_pt=math_pt)
                if omath is not None:
                    paragraph._p.append(omath)
                else:
                    _emit_text_run(paragraph, clean_latex_expr(content), base_pt, b, True, highlight_all)
            elif kind == "code":
                r = paragraph.add_run(content)
                r.font.name = "Consolas"
                r.font.size = Pt((base_pt - 0.5) if base_pt else 8.0)
                if b:
                    r.bold = True
                if it:
                    r.italic = True
                if highlight_all:
                    set_run_highlight(r, highlight_all)
            else:
                _emit_text_run(paragraph, content, base_pt, b, it, highlight_all)
        return

    # Word-level diff highlighting aligned to md_plain_text(text).split()
    word_idx = -1
    in_word = False
    for kind, content, b, it in tokens:
        if kind == "math":
            if not in_word:
                word_idx += 1
                in_word = True
            omath = clone_omath(content, font_pt=math_pt)
            if omath is not None:
                paragraph._p.append(omath)
            else:
                hl = "yellow" if word_idx in changed_word_indices else None
                _emit_text_run(paragraph, clean_latex_expr(content), base_pt, b, True, hl)
            continue

        # Split preserving whitespace tokens
        for piece in re.split(r"(\s+)", content):
            if not piece:
                continue
            if piece.isspace():
                in_word = False
                hl = "yellow" if (word_idx in changed_word_indices and (word_idx + 1) in changed_word_indices) else None
                _emit_text_run(paragraph, piece, base_pt, b, it, hl)
            else:
                if not in_word:
                    word_idx += 1
                    in_word = True
                hl = "yellow" if word_idx in changed_word_indices else None
                if kind == "code":
                    r = paragraph.add_run(piece)
                    r.font.name = "Consolas"
                    r.font.size = Pt((base_pt - 0.5) if base_pt else 8.0)
                    if b:
                        r.bold = True
                    if it:
                        r.italic = True
                    if hl:
                        set_run_highlight(r, hl)
                else:
                    _emit_text_run(paragraph, piece, base_pt, b, it, hl)


# ---------------------------------------------------------------------------
# Block Renderers (Tables, Figures, SEQ Captions, Code, Equations)
# ---------------------------------------------------------------------------

def compute_col_widths_cm(rows: list[list[str]], total_cm: float = TEXT_WIDTH_CM) -> list[float]:
    ncols = max(len(r) for r in rows)
    scores = []
    for c in range(ncols):
        lengths = []
        for r_idx, r in enumerate(rows):
            cell = r[c] if c < len(r) else ""
            plain = re.sub(r"[*`$]", "", cell).strip()
            w = len(plain)
            if r_idx == 0:
                w = max(w, 4)
            lengths.append(w)
        lengths.sort()
        p75 = lengths[int(0.75 * (len(lengths) - 1))]
        hdr = lengths[0]
        score = max(p75, hdr * 0.9, 3.0)
        if max(lengths) <= 4:
            score = 2.5
        scores.append(score**0.72)

    s_sum = sum(scores) or 1.0
    raw = [total_cm * (sc / s_sum) for sc in scores]
    min_w = 0.65 if ncols >= 6 else 0.85
    widths = [max(w, min_w) for w in raw]
    scale = total_cm / sum(widths)
    return [w * scale for w in widths]


def add_styled_table(doc: Document, rows: list[list[str]], diff_tier: int = 0, highlight_mode: bool = False) -> None:
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    norm_rows = [r + [""] * (ncols - len(r)) for r in rows]
    col_widths = compute_col_widths_cm(norm_rows, TEXT_WIDTH_CM)
    cell_pt = 7.0 if ncols >= 6 else 7.5 if ncols >= 4 else 8.0

    table = doc.add_table(rows=len(norm_rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    try:
        table.style = "Table Grid"
    except KeyError:
        pass

    if highlight_mode and diff_tier == 2:
        set_table_borders(table, color="666666", sz="4", left_color=HL_NEW_BORDER, left_sz="18")
        hdr_bg, odd_bg, even_bg = HL_NEW_HDR, HL_NEW_CELL, HL_NEW_BG
    elif highlight_mode and diff_tier == 1:
        set_table_borders(table, color="666666", sz="4", left_color=HL_MOD_BORDER, left_sz="18")
        hdr_bg, odd_bg, even_bg = HL_MOD_HDR, HL_MOD_CELL, "FFF9C4"
    else:
        set_table_borders(table)
        hdr_bg, odd_bg, even_bg = "E6EEF6", None, "F9FBFD"

    tblPr = table._tbl.tblPr
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))

    for r_idx, row_data in enumerate(norm_rows):
        row = table.rows[r_idx]
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if r_idx == 0:
            trPr.append(OxmlElement("w:tblHeader"))

        for c_idx, cell_text in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.width = Cm(col_widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            tcPr = cell._tc.get_or_add_tcPr()
            tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(col_widths[c_idx] * 567)}" w:type="dxa"/>'))
            set_cell_margins(cell, top=35, bottom=35, left=55, right=55)
            if r_idx == 0:
                set_cell_shading(cell, hdr_bg)
            elif r_idx % 2 == 0:
                set_cell_shading(cell, even_bg)
            elif odd_bg:
                set_cell_shading(cell, odd_bg)

            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.left_indent = Cm(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            add_inline_runs(p, cell_text.strip(), base_pt=cell_pt, force_bold=(r_idx == 0))

    sp = doc.add_paragraph()
    sp.paragraph_format.first_line_indent = Cm(0)
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_seq_caption(
    doc: Document,
    label: str,
    caption_text: str,
    keep_next: bool,
    diff_tier: int = 0,
    highlight_mode: bool = False,
):
    p = doc.add_paragraph(style="Caption")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(5 if keep_next else 2)
    p.paragraph_format.space_after = Pt(2 if keep_next else 5)
    p.paragraph_format.keep_with_next = keep_next

    if highlight_mode and diff_tier == 2:
        style_paragraph_box(p, HL_NEW_BG, HL_NEW_BORDER)
    elif highlight_mode and diff_tier == 1:
        style_paragraph_box(p, HL_MOD_CELL, HL_MOD_BORDER)

    m = re.match(rf"^{label}\s+(\d+)\.(\d+)[.:]?\s*(.*)$", caption_text.strip(), flags=re.IGNORECASE)
    if m:
        chap, item_num, rest = m.group(1), m.group(2), m.group(3).strip()
        seq_name = f"{label}_{chap}."
        prefix_txt = f"{label} {chap}."
    else:
        item_num = "1"
        rest = re.sub(rf"^{label}\s*", "", caption_text.strip(), flags=re.IGNORECASE).strip()
        seq_name = label
        prefix_txt = f"{label} "

    r_lbl = p.add_run(prefix_txt)
    r_lbl.bold = True
    r_lbl.font.size = Pt(8.5)

    r1 = p.add_run()
    r1._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))
    r2 = p.add_run()
    r2._r.append(parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> SEQ {seq_name} \\* ARABIC </w:instrText>'))
    r3 = p.add_run()
    r3._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))
    r_num = p.add_run(item_num)
    r_num.bold = True
    r_num.font.size = Pt(8.5)
    r4 = p.add_run()
    r4._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))

    if rest:
        r_sp = p.add_run(" ")
        r_sp.font.size = Pt(8.5)
        add_inline_runs(p, rest, base_pt=8.5, force_bold=keep_next)
    return p


def add_figure(
    doc: Document,
    img_path: Path,
    caption: str,
    diff_tier: int = 0,
    highlight_mode: bool = False,
    preferred_width_cm: float | None = None,
    comment_text: str | None = None,
    comments: CommentManager | None = None,
) -> None:
    if not img_path.exists():
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.add_run(f"[Gambar tidak ditemukan: {img_path.name}]").italic = True
        return

    with Image.open(img_path) as im:
        w_px, h_px = im.size
    aspect = h_px / max(w_px, 1)
    width_cm = min(preferred_width_cm, MAX_IMG_WIDTH_CM) if preferred_width_cm else MAX_IMG_WIDTH_CM
    height_cm = width_cm * aspect
    if height_cm > MAX_IMG_HEIGHT_CM:
        height_cm = MAX_IMG_HEIGHT_CM
        width_cm = height_cm / aspect

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.first_line_indent = Cm(0)
    p_img.paragraph_format.space_before = Pt(5)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    if highlight_mode and diff_tier == 2:
        style_paragraph_box(p_img, HL_NEW_BG, HL_NEW_BORDER)
    elif highlight_mode and diff_tier == 1:
        style_paragraph_box(p_img, HL_MOD_CELL, HL_MOD_BORDER)
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Cm(width_cm))

    if caption:
        cap_p = add_seq_caption(doc, "Gambar", caption, keep_next=False, diff_tier=diff_tier, highlight_mode=highlight_mode)
        if comments is not None and comment_text:
            comments.attach(cap_p, comment_text)


def add_code_block(doc: Document, code_lines: list[str], diff_tier: int = 0, highlight_mode: bool = False) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.rows[0].cells[0]
    cell.width = Cm(TEXT_WIDTH_CM)
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))
    fill = HL_NEW_CELL if (highlight_mode and diff_tier == 2) else (HL_MOD_CELL if (highlight_mode and diff_tier == 1) else "F5F7FA")
    left_c = HL_NEW_BORDER if (highlight_mode and diff_tier == 2) else (HL_MOD_BORDER if (highlight_mode and diff_tier == 1) else None)
    set_cell_shading(cell, fill)
    set_cell_margins(cell, top=55, bottom=55, left=80, right=80)
    set_table_borders(tbl, color="CBD5E1", sz="4", left_color=left_c, left_sz="18")
    tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    p = cell.paragraphs[0]
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run("\n".join(code_lines))
    r.font.name = "Consolas"
    r.font.size = Pt(7.0)

    sp = doc.add_paragraph()
    sp.paragraph_format.first_line_indent = Cm(0)
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_equation(doc: Document, expr: str, diff_tier: int = 0, highlight_mode: bool = False) -> None:
    body_expr, eq_num = split_equation_number(expr)
    omath = clone_omath(body_expr, font_pt=9.0)

    if eq_num:
        tbl = doc.add_table(rows=1, cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        tblPr = tbl._tbl.tblPr
        tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
        tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))
        left_b = (
            f'<w:left w:val="single" w:sz="18" w:space="0" w:color="{HL_NEW_BORDER}"/>'
            if (highlight_mode and diff_tier == 2)
            else (
                f'<w:left w:val="single" w:sz="18" w:space="0" w:color="{HL_MOD_BORDER}"/>'
                if (highlight_mode and diff_tier == 1)
                else '<w:left w:val="none"/>'
            )
        )
        tblPr.append(
            parse_xml(
                f'<w:tblBorders {nsdecls("w")}>'
                f'  <w:top w:val="none"/><w:bottom w:val="none"/>'
                f'  {left_b}<w:right w:val="none"/>'
                f'  <w:insideH w:val="none"/><w:insideV w:val="none"/>'
                f"</w:tblBorders>"
            )
        )
        tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

        eq_w, num_w = TEXT_WIDTH_CM - 1.25, 1.25
        c_eq, c_num = tbl.rows[0].cells[0], tbl.rows[0].cells[1]
        bg = HL_NEW_BG if (highlight_mode and diff_tier == 2) else (HL_MOD_CELL if (highlight_mode and diff_tier == 1) else None)
        for cell, w_cm in ((c_eq, eq_w), (c_num, num_w)):
            cell.width = Cm(w_cm)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(w_cm * 567)}" w:type="dxa"/>'))
            set_cell_margins(cell, top=30, bottom=30, left=20, right=20)
            if bg:
                set_cell_shading(cell, bg)

        p_eq = c_eq.paragraphs[0]
        p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_eq.paragraph_format.first_line_indent = Cm(0)
        p_eq.paragraph_format.space_before = Pt(2)
        p_eq.paragraph_format.space_after = Pt(2)
        p_eq.paragraph_format.line_spacing = 1.0
        if omath is not None:
            omath_para = etree.Element(f"{{{OMML_NS}}}oMathPara")
            omath_para.append(omath)
            p_eq._p.append(omath_para)
        else:
            r = p_eq.add_run(clean_latex_expr(body_expr))
            r.italic = True
            r.font.size = Pt(9.0)

        p_num = c_num.paragraphs[0]
        p_num.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_num.paragraph_format.first_line_indent = Cm(0)
        p_num.paragraph_format.space_before = Pt(2)
        p_num.paragraph_format.space_after = Pt(2)
        rn = p_num.add_run(eq_num)
        rn.font.size = Pt(9.0)
        return

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.0
    if highlight_mode and diff_tier == 2:
        style_paragraph_box(p, HL_NEW_BG, HL_NEW_BORDER)
    elif highlight_mode and diff_tier == 1:
        style_paragraph_box(p, HL_MOD_CELL, HL_MOD_BORDER)
    if omath is not None:
        omath_para = etree.Element(f"{{{OMML_NS}}}oMathPara")
        omath_para.append(omath)
        p._p.append(omath_para)
    else:
        r = p.add_run(clean_latex_expr(body_expr))
        r.italic = True
        r.font.size = Pt(9.0)


# ---------------------------------------------------------------------------
# Markdown Parsing & Semantic Diff Renderer
# ---------------------------------------------------------------------------

def parse_md_table(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = []
    i = start
    while i < len(lines):
        ln = lines[i].strip()
        if not ln.startswith("|"):
            break
        parts = [c.strip() for c in ln.strip("|").split("|")]
        if all(re.fullmatch(r":?-{1,}:?", c.replace(" ", "")) for c in parts if c):
            i += 1
            continue
        rows.append(parts)
        i += 1
    return rows, i


def clean_chapter_h1(title: str) -> tuple[str, bool, str]:
    """Return (clean_title, disable_numbering, zone_key)."""
    t = re.sub(r"\s*\{\.unnumbered\}\s*$", "", title.strip())
    m = re.match(r"^BAB\s+([IVX0-9]+)\s*[:.\-]?\s*(.+)$", t, flags=re.IGNORECASE)
    if m:
        roman = m.group(1).upper()
        inner = m.group(2).strip()
        if inner.isupper():
            inner = inner.title()
            for small in ("Dan", "Untuk", "Pada", "Di", "Ke", "Dari", "Yang", "Dengan", "Dalam"):
                inner = re.sub(rf"\b{small}\b", small.lower(), inner)
        return inner, False, f"BAB {roman}"
    if "DAFTAR PUSTAKA" in t.upper():
        return "Daftar Pustaka", True, "DAFTAR PUSTAKA"
    return t, True, t.upper()


def extract_front_abstracts(bab1_text: str) -> tuple[str, str, str, str, str]:
    text = strip_html_comments(bab1_text)
    m_bab1 = re.search(r"^#\s+BAB\s+I\b.*$", text, flags=re.MULTILINE | re.IGNORECASE)
    body_from_bab1 = text[m_bab1.start() :] if m_bab1 else text
    front = text[: m_bab1.start()] if m_bab1 else ""

    def grab_section(src: str, header: str) -> tuple[str, str]:
        m = re.search(
            rf"^#+\s+{header}(?:\s*\{{\.unnumbered\}})?\s*$(.*?)(?=^#+\s+|\Z)",
            src,
            flags=re.MULTILINE | re.DOTALL | re.IGNORECASE,
        )
        if not m:
            return "", ""
        blk = m.group(1).strip()
        kw = ""
        paras = []
        for ln in blk.splitlines():
            s = ln.strip()
            if not s or s == "---":
                continue
            if re.match(r"^\*?\*?(Kata Kunci|Keywords)\*?\*?:", s, flags=re.IGNORECASE):
                kw = re.sub(r"^\*?\*?(Kata Kunci|Keywords)\*?\*?:\s*", "", s, flags=re.IGNORECASE).strip()
            else:
                paras.append(s)
        return " ".join(paras), kw

    abs_id, kw_id = grab_section(front, "ABSTRAK")
    abs_en, kw_en = grab_section(front, "ABSTRACT")
    return abs_id, kw_id, abs_en, kw_en, body_from_bab1


def _heading_sec_num(txt: str) -> str:
    m = re.match(r"^(\d+\.\d+(?:\.\d+)?)\b", txt.strip())
    return m.group(1) if m else ""


def _apply_diff_text_para(
    p,
    md_text: str,
    base_pt: float,
    diff_tier: int,
    highlight_mode: bool,
    zone_paras: list[str],
    stats: dict[str, int],
) -> None:
    if not highlight_mode:
        add_inline_runs(p, md_text, base_pt=base_pt)
        return

    if diff_tier == 2:
        style_paragraph_box(p, HL_NEW_BG, HL_NEW_BORDER)
        add_inline_runs(p, md_text, base_pt=base_pt)
        stats["green_paras"] += 1
        return

    plain = md_plain_text(md_text)
    best_old, ratio = best_orig_match(plain, zone_paras)
    if best_old is not None and ratio >= 0.96:
        add_inline_runs(p, md_text, base_pt=base_pt)
        stats["unchanged_paras"] += 1
    elif best_old is not None and ratio >= 0.42:
        changed = compute_changed_word_indices(plain, best_old)
        add_inline_runs(p, md_text, base_pt=base_pt, changed_word_indices=changed)
        stats["yellow_word_paras"] += 1
    else:
        style_paragraph_box(p, HL_MOD_BG, HL_MOD_BORDER)
        add_inline_runs(p, md_text, base_pt=base_pt)
        stats["yellow_box_paras"] += 1


def render_markdown_into_doc(
    doc: Document,
    md_text: str,
    base_dir: Path,
    orig_zones: dict[str, list[str]],
    highlight_mode: bool,
    comments: CommentManager,
    stats: dict[str, int],
) -> None:
    text = strip_html_comments(md_text)
    lines = text.splitlines()
    i = 0
    cur_zone = ""
    cur_h2_tier = 0
    cur_h3_tier = 0

    def cur_tier() -> int:
        if cur_zone in ("BAB IV", "BAB V"):
            return 2
        if cur_h3_tier == 2 or cur_h2_tier == 2:
            return 2
        return 1

    while i < len(lines):
        s = lines[i].strip()
        if not s or s == "---":
            i += 1
            continue

        # Fenced code block
        if s.startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            add_code_block(doc, code_lines, diff_tier=cur_tier(), highlight_mode=highlight_mode)
            continue

        # Display equation $$ ... $$
        if s.startswith("$$"):
            eq_lines = []
            if s.endswith("$$") and len(s) > 4:
                eq_lines.append(s[2:-2])
                i += 1
            else:
                eq_lines.append(s[2:])
                i += 1
                while i < len(lines) and not lines[i].strip().endswith("$$"):
                    eq_lines.append(lines[i])
                    i += 1
                if i < len(lines):
                    eq_lines.append(lines[i].strip()[:-2])
                    i += 1
            add_equation(doc, " ".join(eq_lines), diff_tier=cur_tier(), highlight_mode=highlight_mode)
            stats["equations"] += 1
            continue

        # Headings
        if s.startswith("# "):
            title, disable_num, zone_key = clean_chapter_h1(s[2:])
            cur_zone = zone_key
            cur_h2_tier = 2 if zone_key in ("BAB IV", "BAB V") else 1
            cur_h3_tier = 0
            p = doc.add_paragraph(style="Heading 1")
            p.paragraph_format.page_break_before = True
            p.paragraph_format.keep_with_next = True
            if disable_num:
                pPr = p._p.get_or_add_pPr()
                _ppr_insert_ordered(pPr, parse_xml(f'<w:numPr {nsdecls("w")}><w:numId w:val="0"/></w:numPr>'))
            hl = "cyan" if (highlight_mode and zone_key in ("BAB IV", "BAB V")) else ("yellow" if highlight_mode else None)
            _emit_text_run(p, title, None, False, False, hl)
            if zone_key in SECTION_COMMENTS:
                comments.attach(p, SECTION_COMMENTS[zone_key])
            i += 1
            continue

        if s.startswith("## "):
            hdr_txt = s[3:].strip()
            sec_num = _heading_sec_num(hdr_txt)
            is_new = cur_zone in ("BAB IV", "BAB V") or sec_num in NEW_H2_PREFIXES
            cur_h2_tier = 2 if is_new else 1
            cur_h3_tier = 0
            p = doc.add_paragraph(style="Heading 2")
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Cm(0)
            hl = "cyan" if (highlight_mode and is_new) else None
            add_inline_runs(p, hdr_txt, highlight_all=hl)
            if sec_num in SECTION_COMMENTS:
                comments.attach(p, SECTION_COMMENTS[sec_num])
            i += 1
            continue

        if s.startswith("### "):
            hdr_txt = s[4:].strip()
            sec_num = _heading_sec_num(hdr_txt)
            is_new = cur_zone in ("BAB IV", "BAB V") or cur_h2_tier == 2 or sec_num in NEW_H3_PREFIXES
            cur_h3_tier = 2 if is_new else 1
            p = doc.add_paragraph(style="Heading 3")
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Cm(0)
            hl = "cyan" if (highlight_mode and is_new) else None
            add_inline_runs(p, hdr_txt, highlight_all=hl)
            if sec_num in SECTION_COMMENTS:
                comments.attach(p, SECTION_COMMENTS[sec_num])
            i += 1
            continue

        if s.startswith("#### "):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            hl = "cyan" if (highlight_mode and cur_tier() == 2) else None
            add_inline_runs(p, s[5:].strip(), base_pt=9.0, force_bold=True, highlight_all=hl)
            i += 1
            continue

        # Markdown image ![alt](path) with optional {width=...}
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)(?:\{([^}]*)\})?$", s)
        if m_img:
            alt, rel, attrs = m_img.group(1).strip(), m_img.group(2).strip(), (m_img.group(3) or "")
            pref_w = None
            mw = re.search(r"width\s*=\s*(\d+(?:\.\d+)?)\s*cm", attrs, flags=re.IGNORECASE)
            if mw:
                pref_w = float(mw.group(1))
            if rel.startswith("figures/orig/g2_3_skr_octopus_pro"):
                img_tier = 1
                img_comment = "Gambar diperbarui: menggantikan Gambar 2.3 lama (Modul Nucleo-STM32F446RE) dengan papan aktual BIGTREETECH SKR Octopus Pro V1.1 (STM32H723ZET6)."
            elif rel.startswith("figures/orig/"):
                img_tier = 0
                img_comment = None
            else:
                img_tier = 2
                img_comment = None

            cap = alt
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and re.match(r"^\*?\*?Gambar\s+\d", lines[j].strip(), flags=re.IGNORECASE):
                cap = re.sub(r"^\*+|\*+$", "", lines[j].strip()).strip()
                i = j + 1
            else:
                i += 1
            add_figure(
                doc,
                (base_dir / rel).resolve(),
                cap,
                diff_tier=img_tier,
                highlight_mode=highlight_mode,
                preferred_width_cm=pref_w,
                comment_text=img_comment,
                comments=comments,
            )
            stats["figures"] += 1
            continue

        # Markdown table
        if s.startswith("|"):
            rows, next_i = parse_md_table(lines, i)
            add_styled_table(doc, rows, diff_tier=cur_tier(), highlight_mode=highlight_mode)
            stats["tables"] += 1
            i = next_i
            continue

        # Table caption line
        s_tbl = re.sub(r"^Table:\s*", "", s, flags=re.IGNORECASE)
        is_explicit_tbl_cap = s.lower().startswith("table:") or bool(re.match(r"^(\*\*|\*)Tabel\s+\d+\.\d+", s_tbl, flags=re.IGNORECASE))
        if not is_explicit_tbl_cap and re.match(r"^Tabel\s+\d+\.\d+", s_tbl, flags=re.IGNORECASE):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            is_explicit_tbl_cap = j < len(lines) and lines[j].strip().startswith("|")
        if is_explicit_tbl_cap:
            cap_text = re.sub(r"^\*+|\*+$", "", s_tbl).strip()
            t_tier = 2 if (cur_tier() == 2 or cap_text.startswith(("Tabel 1.1", "Tabel 2.10", "Tabel 2.11"))) else 1
            add_seq_caption(doc, "Tabel", cap_text, keep_next=True, diff_tier=t_tier, highlight_mode=highlight_mode)
            i += 1
            continue

        # Blockquote > ...
        if s.startswith(">"):
            q_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.left_indent = Cm(0.5)
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            _apply_diff_text_para(p, " ".join(q_lines), 8.5, cur_tier(), highlight_mode, orig_zones.get(cur_zone, []), stats)
            continue

        # Daftar Pustaka entry [N] ...
        if cur_zone == "DAFTAR PUSTAKA":
            m_ref = re.match(r"^\[(\d+)\]", s)
            if m_ref:
                ref_num = int(m_ref.group(1))
                try:
                    p = doc.add_paragraph(style="Bibliography")
                except KeyError:
                    p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.7)
                p.paragraph_format.first_line_indent = Cm(-0.7)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1.0
                ref_tier = 2 if ref_num >= 24 else 1
                _apply_diff_text_para(p, s, 8.5, ref_tier, highlight_mode, orig_zones.get("DAFTAR PUSTAKA", []), stats)
                stats["refs"] += 1
                i += 1
                continue

        # Bullet / numbered list
        m_ul = re.match(r"^[-*]\s+(.+)$", s)
        m_ol = re.match(r"^(\d+\.)\s+(.+)$", s)
        if m_ul or m_ol:
            try:
                p = doc.add_paragraph(style="List Paragraph")
            except KeyError:
                p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.60)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            if m_ul is not None:
                prefix, body = "•  ", m_ul.group(1)
            else:
                assert m_ol is not None
                prefix, body = f"{m_ol.group(1)} ", m_ol.group(2)
            _apply_diff_text_para(p, prefix + body, 9.0, cur_tier(), highlight_mode, orig_zones.get(cur_zone, []), stats)
            i += 1
            continue

        # Regular paragraph
        para_lines = [s]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt == "---"
                or nxt.startswith(("#", "|", "```", "$$", ">", "![", "- ", "* "))
                or re.match(r"^\d+\.\s+", nxt)
                or nxt.lower().startswith("table:")
                or re.match(r"^(\*\*|\*)(Tabel|Gambar)\s+\d", nxt, flags=re.IGNORECASE)
                or (cur_zone == "DAFTAR PUSTAKA" and re.match(r"^\[\d+\]", nxt))
            ):
                break
            para_lines.append(nxt)
            i += 1

        p = doc.add_paragraph()
        # Inherit Normal style (9 pt, justified, single-spaced) + TA-2026.docx 0.50 cm indent (284 dxa)
        p.paragraph_format.first_line_indent = Cm(0.50)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        _apply_diff_text_para(p, " ".join(para_lines), 9.0, cur_tier(), highlight_mode, orig_zones.get(cur_zone, []), stats)


# ---------------------------------------------------------------------------
# Executive Change Summary & Color Legend (highlighted copy only)
# ---------------------------------------------------------------------------

def insert_change_summary_before(doc: Document, target_el) -> None:
    """Insert a clean 1-page Executive Change Summary & Color Legend before Abstrak."""
    def _make_p(text: str = "", bold: bool = False, size_pt: float = 8.5, space_after: float = 3.0, page_break_before: bool = False, align: str = "left", hl: str | None = None, fill: str | None = None, left_b: str | None = None):
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(2 if bold else 0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.page_break_before = page_break_before
        p.alignment = {"center": WD_ALIGN_PARAGRAPH.CENTER, "left": WD_ALIGN_PARAGRAPH.LEFT, "both": WD_ALIGN_PARAGRAPH.JUSTIFY}[align]
        if fill and left_b:
            style_paragraph_box(p, fill, left_b)
        if text:
            _emit_text_run(p, text, size_pt, bold, False, hl)
        return p

    inserted: list = []
    p_title = _make_p(
        "RINGKASAN PERUBAHAN VS TA-2026.docx",
        bold=True, size_pt=11.0, space_after=2.0, page_break_before=True, align="center",
    )
    inserted.append(p_title._p)

    p_sub = _make_p(
        "Dokumen ini dibuat sebagai salinan perbandingan terhadap proposal awal TA-2026.docx (file asli tidak diubah). Hapus halaman ini sebelum cetak/pengumpulan final, atau gunakan TA-2026-revised-clean.docx.",
        bold=False, size_pt=7.5, space_after=4.0, align="center",
    )
    inserted.append(p_sub._p)

    p_leg_hdr = _make_p("Legenda Sorotan Warna:", bold=True, size_pt=8.5, space_after=2.0)
    inserted.append(p_leg_hdr._p)

    p_l0 = _make_p("• Tanpa sorotan (putih): Teks identik / tidak berubah dari TA-2026.docx awal.", size_pt=7.8, space_after=1.5)
    inserted.append(p_l0._p)

    p_l1 = _make_p(
        "• Sorotan kuning (teks) / latar kuning muda + garis kiri kuning: Bagian yang diubah atau diperbarui dari TA-2026.docx awal (perubahan hardware, spesifikasi, metode, angka, atau perbaikan sitasi).",
        size_pt=7.8, space_after=1.5, fill=HL_MOD_BG, left_b=HL_MOD_BORDER,
    )
    inserted.append(p_l1._p)

    p_l2 = _make_p(
        "• Judul sorotan biru muda (cyan) + latar hijau muda + garis kiri hijau: Bagian/bab/hasil/referensi BARU yang ditambahkan setelah implementasi dan pengujian proyek.",
        size_pt=7.8, space_after=1.5, fill=HL_NEW_BG, left_b=HL_NEW_BORDER,
    )
    inserted.append(p_l2._p)

    p_l3 = _make_p(
        "• Komentar margin Word (panel Review): Penjelasan ringkas alasan perubahan pada setiap bab/subbab utama.",
        size_pt=7.8, space_after=4.0,
    )
    inserted.append(p_l3._p)

    summary_rows = [
        ["Bagian / Aspek", "TA-2026.docx (Awal)", "Revisi Aktual (Proyek & Audit)"],
        ["Status Dokumen", "Proposal Tugas Akhir (20..)", "Tugas Akhir (2026), dipisah subsistem vs [TBD]"],
        ["Mikrokontroler & Papan", "NUCLEO-STM32F446RE", "STM32H723ZET6 (SKR Octopus Pro V1.1)"],
        ["Aktuator Sumbu R", "Micro-servo PWM (MG90S/SG90)", "Motor stepper NEMA 11 + roda gigi 36T:36T (1:1)"],
        ["Arsitektur Firmware", "FreeRTOS + Modbus TCP/IP", "Bare-metal C11 superloop + IWDG1 + relai diskret 24 V"],
        ["Bus Encoder AS5600", "I2C1 & I2C3 (tanpa LUT)", "I2C1 & I2C4 + LUT Flash 256-bin + follow-check"],
        ["Sistem Vision", "Rencana YOLOv26 (typo)", "yolo26n + CUDA Graph FP32 (5,49×) + PCA + homografi 3×3"],
        ["Mekanika & CAD", "Blok MGN15, estimasi awal", "16 bagian PLA+ redesain + FEA CalculiX (Prior vs After)"],
        ["Telemetri Gerak", "Belum dirancang", "SEGGER RTT kanal 1 (500 Hz, 442.900 sampel, 0 drop)"],
        ["Bab IV", "Jadwal Pelaksanaan", "Hasil & Pembahasan terukur + slot [TBD] Tahap 4"],
        ["Bab V", "Tidak ada", "Kesimpulan (5 RM) & 9 Saran prioritas"],
        ["Daftar Pustaka", "23 entri (belum diaudit)", "62 entri terverifikasi; sitasi & [10] dirapikan"],
        ["Gambar / Figur", "26 gambar awal (proposal)", "32 gambar: 8 asli dipulihkan, 1 diganti (2.3 SKR), 23 baru"],
        ["Gaya Bahasa", "Beberapa istilah campuran", "100% sesuai STYLE_GUIDE.md (0 istilah terlarang)"],
    ]

    tbl = doc.add_table(rows=len(summary_rows), cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, color="888888", sz="4")
    tblPr = tbl._tbl.tblPr
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))
    widths = [2.4, 3.2, 4.8]
    for r_idx, row_data in enumerate(summary_rows):
        row = tbl.rows[r_idx]
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for c_idx, txt in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.width = Cm(widths[c_idx])
            cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(widths[c_idx] * 567)}" w:type="dxa"/>'))
            set_cell_margins(cell, top=28, bottom=28, left=45, right=45)
            if r_idx == 0:
                set_cell_shading(cell, "E6EEF6")
            elif r_idx % 2 == 0:
                set_cell_shading(cell, "F9FBFD")
            cp = cell.paragraphs[0]
            cp.paragraph_format.first_line_indent = Cm(0)
            cp.paragraph_format.space_before = Pt(0)
            cp.paragraph_format.space_after = Pt(0)
            cp.paragraph_format.line_spacing = 1.0
            _emit_text_run(cp, txt, 6.8, r_idx == 0 or c_idx == 0, False, None)
    inserted.append(tbl._tbl)

    # Move inserted elements right before target_el (Abstrak heading)
    for el in inserted:
        target_el.addprevious(el)


# ---------------------------------------------------------------------------
# Front Matter, Lampiran, and settings.xml Update
# ---------------------------------------------------------------------------

def update_front_matter(
    doc: Document,
    abs_id: str,
    kw_id: str,
    abs_en: str,
    kw_en: str,
    orig_zones: dict[str, list[str]],
    highlight_mode: bool,
    comments: CommentManager,
    stats: dict[str, int],
) -> None:
    body = doc.element.body
    children = list(body)

    pend_idx = abs_id_idx = abs_en_idx = di_idx = None
    for idx, el in enumerate(children):
        if el.tag != qn("w:p"):
            continue
        txt = "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()
        pStyle = el.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        st = pStyle.attrib.get(qn("w:val"), "") if pStyle is not None else ""
        if st == "Heading1":
            low = txt.lower()
            if low == "abstrak" and abs_id_idx is None:
                abs_id_idx = idx
            elif low == "abstract" and abs_en_idx is None:
                abs_en_idx = idx
            elif low == "daftar isi" and di_idx is None:
                di_idx = idx
            elif low == "pendahuluan" and pend_idx is None:
                pend_idx = idx
                break

    # Update Cover & Lembar Pengesahan
    cover_changed_marked = False
    for el in children[: (pend_idx or 100)]:
        for p_el in el.iter(qn("w:p")):
            full_txt = "".join(t.text or "" for t in p_el.iter(qn("w:t")))
            if "Proposal Tugas Akhir" in full_txt:
                for t in p_el.iter(qn("w:t")):
                    if not t.text:
                        continue
                    if "Proposal Tugas Akhir" in t.text:
                        t.text = t.text.replace("Proposal Tugas Akhir", "Tugas Akhir")
                        if highlight_mode:
                            r_el = t.getparent()
                            if r_el is not None and r_el.tag == qn("w:r"):
                                rPr = r_el.find(qn("w:rPr"))
                                if rPr is None:
                                    rPr = OxmlElement("w:rPr")
                                    r_el.insert(0, rPr)
                                hl = OxmlElement("w:highlight")
                                hl.set(qn("w:val"), "yellow")
                                rPr.append(hl)
                        cover_changed_marked = True
                    elif t.text.strip() == "Proposal":
                        t.text = ""
            if "20.. (tahun)" in full_txt:
                for t in p_el.iter(qn("w:t")):
                    if t.text and "20.. (tahun)" in t.text:
                        t.text = t.text.replace("20.. (tahun)", "2026")
                        if highlight_mode:
                            r_el = t.getparent()
                            if r_el is not None and r_el.tag == qn("w:r"):
                                rPr = r_el.find(qn("w:rPr"))
                                if rPr is None:
                                    rPr = OxmlElement("w:rPr")
                                    r_el.insert(0, rPr)
                                hl = OxmlElement("w:highlight")
                                hl.set(qn("w:val"), "yellow")
                                rPr.append(hl)
        # Keep original Daftar Gambar TOF fields ("Gambar 2." and "Gambar 3.") intact!
        # A third TOF field for "Gambar 4." is appended right before Daftar Tabel below.

    if highlight_mode and cover_changed_marked and abs_id_idx is not None:
        # Attach comment on Lembar Pengesahan heading if present
        for el in children[:abs_id_idx]:
            if el.tag == qn("w:p"):
                txt = "".join(t.text or "" for t in el.iter(qn("w:t"))).strip().lower()
                if "lembar pengesahan" in txt:
                    p_wrap = [p for p in doc.paragraphs if p._p is el]
                    if p_wrap:
                        comments.attach(p_wrap[0], "Sampul & Lembar Pengesahan: 'Proposal Tugas Akhir' → 'Tugas Akhir' dan '20.. (tahun)' → '2026'.")
                    break

    if pend_idx is None:
        raise RuntimeError("Could not locate Heading1 'Pendahuluan' in TA-2026.docx")

    # Append a valid TableofFigures field for "Gambar 4." inside Daftar Gambar (before Daftar Tabel)
    dt_idx = None
    for idx, el in enumerate(children[:pend_idx]):
        if el.tag == qn("w:p"):
            txt = "".join(t.text or "" for t in el.iter(qn("w:t"))).strip().lower()
            pStyle = el.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
            st = pStyle.attrib.get(qn("w:val"), "") if pStyle is not None else ""
            if st == "Heading1" and txt == "daftar tabel":
                dt_idx = idx
                break
    if dt_idx is not None:
        p_g4 = parse_xml(
            f'<w:p {nsdecls("w")}>'
            f'  <w:pPr><w:pStyle w:val="TableofFigures"/></w:pPr>'
            f'  <w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            f'  <w:r><w:instrText xml:space="preserve"> TOC \\h \\z \\c "Gambar 4." </w:instrText></w:r>'
            f'  <w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            f'  <w:r><w:t>Perbarui field (Ctrl+A → F9) untuk memuat Gambar 4.1–4.18</w:t></w:r>'
            f'  <w:r><w:fldChar w:fldCharType="end"/></w:r>'
            f'</w:p>'
        )
        children[dt_idx].addprevious(p_g4)

    # Remove old body from Pendahuluan through just before final <w:sectPr>
    for el in [el for el in children[pend_idx:] if el.tag != qn("w:sectPr")]:
        body.remove(el)

    # Replace Abstrak / Abstract cleanly with inline formatting + optional word-level diff
    def replace_abstract_block(start_idx: int | None, end_idx: int | None, body_txt: str, kw_label: str, kw_txt: str, zone_key: str) -> None:
        if start_idx is None or end_idx is None or not body_txt:
            return
        heading_el = children[start_idx]
        block = children[start_idx + 1 : end_idx]
        first_p_el = None
        for el in block:
            if el.tag == qn("w:p") and first_p_el is None:
                first_p_el = el
            elif el.getparent() is body:
                body.remove(el)
        if first_p_el is None:
            return
        for r in list(first_p_el.findall(qn("w:r"))):
            first_p_el.remove(r)

        p_obj = next((p for p in doc.paragraphs if p._p is first_p_el), None)
        if p_obj is not None:
            _apply_diff_text_para(p_obj, body_txt, 9.0, 1, highlight_mode, orig_zones.get(zone_key, []), stats)
            if kw_txt:
                p_kw = doc.add_paragraph()
                p_kw.paragraph_format.first_line_indent = Cm(0)
                p_kw.paragraph_format.space_before = Pt(4)
                p_kw.paragraph_format.space_after = Pt(0)
                p_kw.paragraph_format.line_spacing = 1.0
                _emit_text_run(p_kw, f"{kw_label}: ", 9.0, True, False, None)
                _apply_diff_text_para(p_kw, kw_txt, 9.0, 1, highlight_mode, orig_zones.get(zone_key, []), stats)
                # Move p_kw immediately after first_p_el
                first_p_el.addnext(p_kw._p)
        if highlight_mode:
            h_obj = next((p for p in doc.paragraphs if p._p is heading_el), None)
            if h_obj is not None:
                comments.attach(h_obj, f"{zone_key.title()} diperbarui sesuai hasil implementasi aktual, subsistem terukur, dan status Tahap 4 [TBD].")

    replace_abstract_block(abs_id_idx, abs_en_idx, abs_id, "Kata Kunci", kw_id, "ABSTRAK")
    replace_abstract_block(abs_en_idx, di_idx, abs_en, "Keywords", kw_en, "ABSTRACT")

    # Insert Executive Change Summary box right before Abstrak in highlighted copy
    if highlight_mode and abs_id_idx is not None:
        insert_change_summary_before(doc, children[abs_id_idx])


def append_lampiran(doc: Document) -> None:
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.page_break_before = True
    p.paragraph_format.keep_with_next = True
    pPr = p._p.get_or_add_pPr()
    _ppr_insert_ordered(pPr, parse_xml(f'<w:numPr {nsdecls("w")}><w:numId w:val="0"/></w:numPr>'))
    p.add_run("Lampiran")


# ---------------------------------------------------------------------------
# Post-save ZIP Patcher: updateFields=true + optional word/comments.xml
# ---------------------------------------------------------------------------

def patch_docx_zip(docx_path: Path, comments: CommentManager) -> None:
    tmp_path = docx_path.with_suffix(".tmp.docx")
    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zout:
        names = zin.namelist()
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/settings.xml":
                sroot = etree.fromstring(data)
                uf = sroot.find(f"{{{W_NS}}}updateFields")
                if uf is None:
                    uf = etree.SubElement(sroot, f"{{{W_NS}}}updateFields")
                uf.set(f"{{{W_NS}}}val", "true")
                data = etree.tostring(sroot, xml_declaration=True, encoding="UTF-8", standalone="yes")
            elif item.filename == "[Content_Types].xml" and comments.count > 0:
                ct_root = etree.fromstring(data)
                has_comments = any(
                    el.attrib.get("PartName") == "/word/comments.xml"
                    for el in ct_root.findall(f"{{{CT_NS}}}Override")
                )
                if not has_comments:
                    ov = etree.SubElement(ct_root, f"{{{CT_NS}}}Override")
                    ov.set("PartName", "/word/comments.xml")
                    ov.set("ContentType", COMMENTS_CT)
                data = etree.tostring(ct_root, xml_declaration=True, encoding="UTF-8", standalone="yes")
            elif item.filename == "word/_rels/document.xml.rels" and comments.count > 0:
                rels_root = etree.fromstring(data)
                has_rel = any(
                    el.attrib.get("Type") == COMMENTS_REL_TYPE
                    for el in rels_root.findall(f"{{{REL_NS}}}Relationship")
                )
                if not has_rel:
                    used = {el.attrib.get("Id", "") for el in rels_root.findall(f"{{{REL_NS}}}Relationship")}
                    rid_num = 1
                    while f"rId{rid_num}" in used:
                        rid_num += 1
                    rel = etree.SubElement(rels_root, f"{{{REL_NS}}}Relationship")
                    rel.set("Id", f"rId{rid_num}")
                    rel.set("Type", COMMENTS_REL_TYPE)
                    rel.set("Target", "comments.xml")
                data = etree.tostring(rels_root, xml_declaration=True, encoding="UTF-8", standalone="yes")
            elif item.filename == "word/comments.xml" and comments.count > 0:
                continue  # will be written below
            zout.writestr(item, data)

        if comments.count > 0:
            zout.writestr("word/comments.xml", comments.build_xml_bytes())

    tmp_path.replace(docx_path)


# ---------------------------------------------------------------------------
# Build Entrypoint
# ---------------------------------------------------------------------------

def build_variant(out_path: Path, chapter_texts: list[str], orig_zones: dict[str, list[str]], highlight_mode: bool) -> dict[str, int]:
    stats = {
        "unchanged_paras": 0,
        "yellow_word_paras": 0,
        "yellow_box_paras": 0,
        "green_paras": 0,
        "tables": 0,
        "figures": 0,
        "equations": 0,
        "refs": 0,
        "comments": 0,
    }
    shutil.copy2(ORIG_DOCX, out_path)
    doc = Document(str(out_path))
    comments = CommentManager(enabled=highlight_mode)

    abs_id, kw_id, abs_en, kw_en, bab1_body = extract_front_abstracts(chapter_texts[0])
    update_front_matter(doc, abs_id, kw_id, abs_en, kw_en, orig_zones, highlight_mode, comments, stats)

    render_markdown_into_doc(doc, bab1_body, DRAFT_DIR, orig_zones, highlight_mode, comments, stats)
    for chap_text in chapter_texts[1:]:
        render_markdown_into_doc(doc, chap_text, DRAFT_DIR, orig_zones, highlight_mode, comments, stats)

    append_lampiran(doc)
    doc.save(str(out_path))
    patch_docx_zip(out_path, comments)
    stats["comments"] = comments.count
    return stats


def main() -> None:
    chapter_texts = [p.read_text(encoding="utf-8") for p in CHAPTER_FILES]
    orig_zones = load_orig_baseline(ORIG_DOCX)
    print(f"Loaded original TA-2026.docx baseline: " + ", ".join(f"{k}={len(v)}" for k, v in orig_zones.items()))

    build_omml_cache(chapter_texts)
    print(f"Compiled {len(OMML_CACHE)} native Word OMML equations via pandoc")

    clean_stats = build_variant(OUT_CLEAN_DOCX, chapter_texts, orig_zones, highlight_mode=False)
    shutil.copy2(OUT_CLEAN_DOCX, OUT_V2_DOCX)
    print(f"Built CLEAN:       {OUT_CLEAN_DOCX} ({OUT_CLEAN_DOCX.stat().st_size / 1e6:.2f} MB) | {clean_stats}")
    print(f"Synced V2 copy:    {OUT_V2_DOCX}")

    hl_stats = build_variant(OUT_HL_DOCX, chapter_texts, orig_zones, highlight_mode=True)
    print(f"Built HIGHLIGHTED: {OUT_HL_DOCX} ({OUT_HL_DOCX.stat().st_size / 1e6:.2f} MB) | {hl_stats}")


if __name__ == "__main__":
    main()
