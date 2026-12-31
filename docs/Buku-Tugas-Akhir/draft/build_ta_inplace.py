"""Strict template-preserving in-place builder for TA-2026.docx.

Respects the Polibatam raw template (`Raw-Template/F-VI - TEMPLAT DAN PANDUAN
TUGAS AKHIR - MK.docx`) and `TA-2026.docx`:
  - NEVER modifies original `TA-2026.docx` or the raw template.
  - Creates ZERO new Heading2 or Heading3 subheadings anywhere.
  - Edits every existing Heading1/Heading2/Heading3 slot IN-PLACE using the
    verified, STYLE_GUIDE-compliant prose/tables/equations from draft/bab*.md
    (converting any deeper draft headings into bold paragraph lead-ins).
  - Keeps ALL still-valid original figures in-place untouched (Gambar 2.1, 2.2,
    2.4, 2.5, 2.6, 3.2, 3.3, 3.4, 3.5, 3.11-3.15), swaps outdated ones in-place
    (Gambar 2.3, 3.1, 3.6, 3.8, 3.10, 3.17), removes only obsolete figures
    (3.7, 3.9, 3.16, 3.18-3.20) with Word margin comments, and inserts all 18
    Bab 4 measured/FEA figures (Gambar 4.1-4.18).
  - Replaces `Bab 4. Jadwal Pelaksanaan` with `Bab 4. Hasil dan Pembahasan`,
    adds `Bab 5. Kesimpulan dan Saran` and `Biodata` (exact F-VI table layout),
    updates `Daftar Pustaka` (62 verified refs), and preserves `Lampiran`.

Outputs:
  1. docs/Buku-Tugas-Akhir/TA-2026-revised-clean.docx (synced to draft/TA-2026-v2.docx)
  2. docs/Buku-Tugas-Akhir/TA-2026-revised-highlighted.docx (3-tier diff
     highlighting + native Word margin comments + Executive Change Summary box)
"""

from __future__ import annotations

import copy
import difflib
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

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
RAW_TEMPLATE_DOCX = THESIS_DIR / "Raw-Template" / "F-VI - TEMPLAT DAN PANDUAN  TUGAS AKHIR - MK.docx"
_OUT_DIR = Path(os.environ["TA_OUT_DIR"]) if os.environ.get("TA_OUT_DIR") else THESIS_DIR
OUT_CLEAN_DOCX = _OUT_DIR / "TA-2026-revised-clean.docx"
OUT_V2_DOCX = DRAFT_DIR / "TA-2026-v2.docx"
OUT_HL_DOCX = _OUT_DIR / "TA-2026-revised-highlighted.docx"

# Polibatam A5 printable width: 14.8 - (2.5 + 1.8) = 10.5 cm
TEXT_WIDTH_CM = 10.4
MAX_IMG_WIDTH_CM = 9.4
MAX_IMG_HEIGHT_CM = 8.2

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
COMMENTS_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"
COMMENTS_CT = "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"

# Refined clean-diff highlight palette (Option B) for TA-2026-revised-highlighted.docx
HL_MOD_BG = "FFFDF0"       # Ultra-soft cream fill for rewritten paragraphs (high contrast on A5)
HL_MOD_BORDER = "F9A825"   # Amber left border
HL_MOD_HDR = "FFF3CD"      # Warm yellow table/heading tint
HL_MOD_CELL = "FFFDF5"     # Subtle cream table data tint
HL_NEW_BG = "F6FBF6"       # Ultra-soft mint fill for newly added chapters/content
HL_NEW_BORDER = "2E7D32"   # Clean green left border
HL_NEW_HDR = "E8F5E9"      # Soft mint table/heading tint
HL_NEW_CELL = "F9FDF9"     # Very light mint table data tint

CHAPTER_FILES = {
    "bab1": DRAFT_DIR / "bab1_pendahuluan.md",
    "bab2": DRAFT_DIR / "bab2_tinjauan_pustaka.md",
    "bab3": DRAFT_DIR / "bab3_metodologi.md",
    "bab4": DRAFT_DIR / "bab4_hasil_pembahasan.md",
    "bab5": DRAFT_DIR / "bab5_kesimpulan_daftar_pustaka.md",
}

OMML_CACHE: dict[str, etree._Element] = {}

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

# ---------------------------------------------------------------------------
# Comment Manager (valid OOXML word/comments.xml)
# ---------------------------------------------------------------------------

class CommentManager:
    def __init__(self, enabled: bool = False) -> None:
        self.enabled = enabled
        self._items: list[tuple[int, str]] = []
        self._next_id = 0

    def attach(self, p_el, text: str) -> None:
        if not self.enabled or not text or p_el is None:
            return
        cid = self._next_id
        self._next_id += 1
        self._items.append((cid, text))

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
# OOXML Formatting & Diff Helpers
# ---------------------------------------------------------------------------

def p_text(el) -> str:
    return "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()


def p_style(el) -> str:
    if el.tag != qn("w:p"):
        return ""
    ps = el.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
    return ps.attrib.get(qn("w:val"), "") if ps is not None else ""


def _ppr_insert_ordered(pPr, elem) -> None:
    tag_local = etree.QName(elem.tag).localname
    target_rank = _PPR_ORDER.index(tag_local) if tag_local in _PPR_ORDER else 999
    for old in list(pPr.findall(elem.tag)):
        pPr.remove(old)
    for idx, child in enumerate(list(pPr)):
        child_local = etree.QName(child.tag).localname
        child_rank = _PPR_ORDER.index(child_local) if child_local in _PPR_ORDER else 999
        if child_rank > target_rank:
            pPr.insert(idx, elem)
            return
    pPr.append(elem)


def set_p_style(p_el, style_id: str) -> None:
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        p_el.insert(0, pPr)
    ps = OxmlElement("w:pStyle")
    ps.set(qn("w:val"), style_id)
    _ppr_insert_ordered(pPr, ps)


def style_paragraph_box(p_el, fill_hex: str, left_border_hex: str, left_sz: str = "18", space_px: str = "4") -> None:
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        p_el.insert(0, pPr)
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:left w:val="single" w:sz="{left_sz}" w:space="{space_px}" w:color="{left_border_hex}"/>'
        f"</w:pBdr>"
    )
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>')
    _ppr_insert_ordered(pPr, pBdr)
    _ppr_insert_ordered(pPr, shd)


def set_run_highlight(run_el, color_name: str) -> None:
    rPr = run_el.find(qn("w:rPr"))
    if rPr is None:
        rPr = OxmlElement("w:rPr")
        run_el.insert(0, rPr)
    for old in list(rPr.findall(qn("w:highlight"))):
        rPr.remove(old)
    hl = OxmlElement("w:highlight")
    hl.set(qn("w:val"), color_name)
    rPr.append(hl)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in list(tcPr.findall(qn("w:shd"))):
        tcPr.remove(old)
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top: int = 35, bottom: int = 35, left: int = 55, right: int = 55) -> None:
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
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'  <w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'  <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'  <w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="CCCCCC"/>'
            f'  <w:left w:val="single" w:sz="{lsz}" w:space="0" w:color="{lc}"/>'
            f'  <w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'  <w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="CCCCCC"/>'
            f"</w:tblBorders>"
        )
    )


def norm_text(s: str) -> str:
    s = re.sub(r"\*|`|\$|\[([^\]]+)\]\([^)]+\)", lambda m: m.group(1) if m.group(1) else "", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def best_orig_match(cand_plain: str, zone_paras: list[str]) -> tuple[str | None, float]:
    if not zone_paras or len(cand_plain) < 12:
        return None, 0.0
    nc = norm_text(cand_plain)
    best_txt, best_ratio = None, 0.0
    for op in zone_paras:
        no = norm_text(op)
        if not no:
            continue
        if min(len(nc), len(no)) / max(len(nc), len(no)) < 0.25:
            continue
        r = difflib.SequenceMatcher(None, nc, no).ratio()
        if r > best_ratio:
            best_ratio = r
            best_txt = op
    return best_txt, best_ratio


def compute_changed_word_indices(new_plain: str, old_plain: str) -> set[int]:
    nw = new_plain.split()
    ow = old_plain.split()
    nn = [w.lower().strip(".,;:()[]{}\"'`*") for w in nw]
    on = [w.lower().strip(".,;:()[]{}\"'`*") for w in ow]
    sm = difflib.SequenceMatcher(None, on, nn, autojunk=False)
    changed: set[int] = set()
    for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "insert"):
            changed.update(range(j1, j2))
    for j in range(1, len(nw) - 1):
        if j not in changed and (j - 1) in changed and (j + 1) in changed:
            changed.add(j)
    return changed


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
    for pat in (r"\\tag\{([^}]+)\}\s*$", r"(?:\\qquad|\\quad|\s)*\\text\{\((\d+\.\d+)\)\}\s*$", r"(?:\\qquad|\\quad|\s)+\((\d+\.\d+)\)\s*$"):
        m = re.search(pat, s)
        if m:
            return s[: m.start()].strip(), f"({m.group(1)})"
    return s, ""


def build_omml_cache(texts: list[str]) -> None:
    OMML_CACHE.clear()
    unique_exprs: list[str] = []
    seen: set[str] = set()

    def reg(expr: str) -> None:
        key = " ".join(expr.split())
        if key and key not in seen:
            seen.add(key)
            unique_exprs.append(key)

    for raw in texts:
        t = strip_html_comments(raw)
        t = re.sub(r"```.*?```", "", t, flags=re.DOTALL)
        for m in re.finditer(r"\$\$(.*?)\$\$", t, flags=re.DOTALL):
            body, _ = split_equation_number(m.group(1))
            reg(body)
        t_nodisp = re.sub(r"\$\$.*?\$\$", "", t, flags=re.DOTALL)
        for m in re.finditer(r"(?<!\$)\$(?!\$)([^$\n]+?)(?<!\$)\$(?!\$)", t_nodisp):
            reg(m.group(1))

    if not unique_exprs:
        return

    md_lines = [f"EQMARKER{idx} ${' '.join(e.splitlines()).strip()}$" for idx, e in enumerate(unique_exprs)]
    with tempfile.TemporaryDirectory(prefix="omml-inplace-") as tmpdir:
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
        omath = p.find(f".//{{{OMML_NS}}}oMath")
        if omath is not None:
            OMML_CACHE[unique_exprs[int(m.group(1))]] = omath


def clone_omath(expr: str, font_pt: float) -> etree._Element | None:
    src = OMML_CACHE.get(" ".join(expr.split()))
    if src is None:
        return None
    el = copy.deepcopy(src)
    hp = str(round(font_pt * 2))
    for mr in el.iter(f"{{{OMML_NS}}}r"):
        rPr = mr.find(f"{{{W_NS}}}rPr")
        if rPr is None:
            rPr = etree.Element(f"{{{W_NS}}}rPr")
            mr_pr = mr.find(f"{{{OMML_NS}}}rPr")
            mr.insert((list(mr).index(mr_pr) + 1) if mr_pr is not None else 0, rPr)
        for tag in ("sz", "szCs"):
            n = rPr.find(f"{{{W_NS}}}{tag}")
            if n is None:
                n = etree.SubElement(rPr, f"{{{W_NS}}}{tag}")
            n.set(f"{{{W_NS}}}val", hp)
    return el


# ---------------------------------------------------------------------------
# Inline Markdown Tokenizer (zero leaked *, **, ` or $$)
# ---------------------------------------------------------------------------

def tokenize_inline(text: str, bold: bool = False, italic: bool = False) -> list[tuple[str, str, bool, bool]]:
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    tokens: list[tuple[str, str, bool, bool]] = []
    i, n = 0, len(text)
    buf: list[str] = []

    def flush() -> None:
        if buf:
            tokens.append(("text", "".join(buf), bold, italic))
            buf.clear()

    while i < n:
        ch = text[i]
        if ch == "$" and (i + 1 < n and text[i + 1] != "$"):
            end = text.find("$", i + 1)
            if end != -1 and "\n" not in text[i + 1 : end]:
                flush()
                tokens.append(("math", text[i + 1 : end].strip(), bold, italic))
                i = end + 1
                continue
        if ch == "`":
            end = text.find("`", i + 1)
            if end != -1 and "\n" not in text[i + 1 : end]:
                flush()
                tokens.append(("code", text[i + 1 : end], bold, italic))
                i = end + 1
                continue
        if text.startswith("***", i):
            end = text.find("***", i + 3)
            if end != -1:
                flush()
                tokens.extend(tokenize_inline(text[i + 3 : end], bold=True, italic=True))
                i = end + 3
                continue
        if text.startswith("**", i):
            end = text.find("**", i + 2)
            if end != -1:
                flush()
                tokens.extend(tokenize_inline(text[i + 2 : end], bold=True, italic=italic))
                i = end + 2
                continue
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
    return re.sub(r"\s+", " ", "".join(clean_latex_expr(c) if k == "math" else c for k, c, _b, _it in tokenize_inline(text))).strip()


def _emit_run(p, s: str, base_pt: float | None, bold: bool, italic: bool, hl: str | None, font_name: str | None = None):
    if not s:
        return
    r = p.add_run(s)
    if font_name:
        r.font.name = font_name
    if base_pt:
        r.font.size = Pt(base_pt)
    if bold:
        r.bold = True
    if italic:
        r.italic = True
    if hl:
        set_run_highlight(r._r, hl)


def add_inline_runs(p, text: str, base_pt: float | None = 9.0, force_bold: bool = False, hl_all: str | None = None, changed_words: set[int] | None = None) -> None:
    math_pt = base_pt if base_pt is not None else 9.0
    tokens = tokenize_inline(text, bold=force_bold, italic=False)
    if changed_words is None:
        for kind, content, b, it in tokens:
            if kind == "math":
                omath = clone_omath(content, math_pt)
                if omath is not None:
                    p._p.append(omath)
                else:
                    _emit_run(p, clean_latex_expr(content), base_pt, b, True, hl_all)
            elif kind == "code":
                _emit_run(p, content, (base_pt - 0.5) if base_pt else 8.0, b, it, hl_all, font_name="Consolas")
            else:
                _emit_run(p, content, base_pt, b, it, hl_all)
        return

    word_idx, in_word = -1, False
    for kind, content, b, it in tokens:
        if kind == "math":
            if not in_word:
                word_idx += 1
                in_word = True
            omath = clone_omath(content, math_pt)
            if omath is not None:
                p._p.append(omath)
            else:
                _emit_run(p, clean_latex_expr(content), base_pt, b, True, "yellow" if word_idx in changed_words else None)
            continue
        for piece in re.split(r"(\s+)", content):
            if not piece:
                continue
            if piece.isspace():
                in_word = False
                hl = "yellow" if (word_idx in changed_words and (word_idx + 1) in changed_words) else None
                _emit_run(p, piece, base_pt, b, it, hl, font_name="Consolas" if kind == "code" else None)
            else:
                if not in_word:
                    word_idx += 1
                    in_word = True
                hl = "yellow" if word_idx in changed_words else None
                _emit_run(p, piece, (base_pt - 0.5) if (kind == "code" and base_pt) else base_pt, b, it, hl, font_name="Consolas" if kind == "code" else None)


# ---------------------------------------------------------------------------
# Markdown Section Parser (splits bab1..bab5 into keyed section blocks)
# ---------------------------------------------------------------------------

def parse_md_sections(md_path: Path) -> dict[str, list[str]]:
    """Return {heading_key: [lines...]} where heading_key is e.g. '2.2.1', '3.4.3', '4.1.2'."""
    raw = strip_html_comments(md_path.read_text(encoding="utf-8"))
    sections: dict[str, list[str]] = {}
    cur_key = "__PREAMBLE__"
    sections[cur_key] = []
    for ln in raw.splitlines():
        m = re.match(r"^(#{1,3})\s+(.+?)\s*$", ln)
        if m:
            hdr = re.sub(r"\s*\{\.unnumbered\}\s*$", "", m.group(2)).strip()
            mnum = re.match(r"^(\d+\.\d+(?:\.\d+)?)\b", hdr)
            if mnum:
                cur_key = mnum.group(1)
            else:
                cur_key = hdr.upper()
            sections[cur_key] = []
            continue
        sections.setdefault(cur_key, []).append(ln)
    return sections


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


def compute_col_widths_cm(rows: list[list[str]], total_cm: float = TEXT_WIDTH_CM, cell_pt: float = 7.5) -> list[float]:
    ncols = max(len(r) for r in rows)
    # Approximate width per character in cm (Times New Roman bold header is ~0.0195 * pt cm/char)
    char_cm = 0.0195 * cell_pt
    pad_cm = 0.14 if ncols >= 7 else 0.18 if ncols >= 5 else 0.22
    min_widths = []
    scores = []
    for c in range(ncols):
        texts = [re.sub(r"[*`$]", "", (r[c] if c < len(r) else "")).strip() for r in rows]
        hdr_txt = texts[0] if texts else ""
        body_txts = texts[1:] if len(texts) > 1 else texts
        # Longest unbreakable token in header (prevents vertical mid-word breaks)
        hdr_tokens = [tok for tok in re.split(r"[\s/]+", hdr_txt) if tok]
        max_hdr_word = min(max((len(t) for t in hdr_tokens), default=3), 13)
        # Longest short token in numeric/code body cells
        body_tokens = [tok for t in body_txts for tok in re.split(r"[\s/]+", t) if tok]
        max_body_word = min(max((len(t) for t in body_tokens), default=2), 11)
        min_word = max(max_hdr_word, min(max_body_word, 9))
        min_w = max(min_word * char_cm + pad_cm, 0.58 if ncols >= 8 else 0.72 if ncols >= 6 else 0.85)
        min_widths.append(min_w)

        body_lens = sorted(max(len(t), 1) for t in body_txts)
        p75_body = body_lens[int(0.75 * (len(body_lens) - 1))] if body_lens else 1
        eff = max(p75_body, len(hdr_txt) * 0.85, 3.0)
        if max([len(hdr_txt), *body_lens]) <= 4:
            eff = 2.5
        scores.append(eff**0.75)

    # Guarantee every column gets at least its unbreakable-word minimum, then distribute surplus
    if sum(min_widths) >= total_cm:
        scale = total_cm / sum(min_widths)
        return [w * scale for w in min_widths]
    surplus = total_cm - sum(min_widths)
    s_sum = sum(scores) or 1.0
    return [min_widths[i] + surplus * (scores[i] / s_sum) for i in range(ncols)]


# ---------------------------------------------------------------------------
# Element Factory (appends to doc, then caller moves right before anchor)
# ---------------------------------------------------------------------------

class DocBuilder:
    def __init__(self, doc: Document, highlight_mode: bool, comments: CommentManager) -> None:
        self.doc = doc
        self.highlight_mode = highlight_mode
        self.comments = comments
        self.stats = {
            "unchanged_paras": 0,
            "yellow_word_paras": 0,
            "yellow_box_paras": 0,
            "green_paras": 0,
            "tables": 0,
            "figures_added": 0,
            "figures_swapped": 0,
            "figures_kept": 0,
            "figures_removed": 0,
            "equations": 0,
            "refs": 0,
        }

    def make_paragraph(
        self,
        md_text: str,
        tier: int = 1,
        orig_pool: list[str] | None = None,
        base_pt: float = 9.0,
        indent_cm: float = 0.50,
        left_indent_cm: float = 0.0,
        force_bold: bool = False,
        space_before: float = 0.0,
        space_after: float = 2.0,
        keep_with_next: bool = False,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        style_name: str | None = None,
        hl_override: str | None = None,
    ):
        p = self.doc.add_paragraph(style=style_name) if style_name else self.doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Cm(indent_cm)
        if left_indent_cm:
            p.paragraph_format.left_indent = Cm(left_indent_cm)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.keep_with_next = keep_with_next

        if not self.highlight_mode:
            add_inline_runs(p, md_text, base_pt=base_pt, force_bold=force_bold)
            return p

        if hl_override:
            add_inline_runs(p, md_text, base_pt=base_pt, force_bold=force_bold, hl_all=hl_override)
            return p

        if tier == 2:
            style_paragraph_box(p._p, HL_NEW_BG, HL_NEW_BORDER)
            add_inline_runs(p, md_text, base_pt=base_pt, force_bold=force_bold)
            self.stats["green_paras"] += 1
        elif tier == 0:
            add_inline_runs(p, md_text, base_pt=base_pt, force_bold=force_bold)
            self.stats["unchanged_paras"] += 1
        else:
            plain = md_plain_text(md_text)
            old, ratio = best_orig_match(plain, orig_pool or [])
            if old is not None and ratio >= 0.96:
                add_inline_runs(p, md_text, base_pt=base_pt, force_bold=force_bold)
                self.stats["unchanged_paras"] += 1
            elif old is not None and ratio >= 0.42:
                changed = compute_changed_word_indices(plain, old)
                add_inline_runs(p, md_text, base_pt=base_pt, force_bold=force_bold, changed_words=changed)
                self.stats["yellow_word_paras"] += 1
            else:
                style_paragraph_box(p._p, HL_MOD_BG, HL_MOD_BORDER)
                add_inline_runs(p, md_text, base_pt=base_pt, force_bold=force_bold)
                self.stats["yellow_box_paras"] += 1
        return p

    def make_bold_lead(self, title: str, tier: int = 2):
        """Non-heading bold lead-in paragraph (creates ZERO Word Heading2/Heading3!)."""
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.keep_with_next = True
        if self.highlight_mode and tier == 2:
            style_paragraph_box(p._p, HL_NEW_HDR, HL_NEW_BORDER)
        elif self.highlight_mode and tier == 1:
            style_paragraph_box(p._p, HL_MOD_HDR, HL_MOD_BORDER)
        add_inline_runs(p, title, base_pt=9.5, force_bold=True)
        return p

    def make_table(self, rows: list[list[str]], tier: int = 1) -> list:
        if not rows:
            return []
        ncols = max(len(r) for r in rows)
        norm_rows = [r + [""] * (ncols - len(r)) for r in rows]
        cell_pt = 6.5 if ncols >= 8 else 7.0 if ncols >= 6 else 7.5 if ncols >= 4 else 8.0
        h_pad = 28 if ncols >= 7 else 38 if ncols >= 5 else 50
        col_widths = compute_col_widths_cm(norm_rows, TEXT_WIDTH_CM, cell_pt=cell_pt)

        tbl = self.doc.add_table(rows=len(norm_rows), cols=ncols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        try:
            tbl.style = "Table Grid"
        except KeyError:
            pass
        if self.highlight_mode and tier == 2:
            set_table_borders(tbl, color="666666", sz="4", left_color=HL_NEW_BORDER, left_sz="18")
            hdr_bg, odd_bg, even_bg = HL_NEW_HDR, HL_NEW_CELL, HL_NEW_BG
        elif self.highlight_mode and tier == 1:
            set_table_borders(tbl, color="666666", sz="4", left_color=HL_MOD_BORDER, left_sz="18")
            hdr_bg, odd_bg, even_bg = HL_MOD_HDR, HL_MOD_CELL, "FFF9C4"
        else:
            set_table_borders(tbl)
            hdr_bg, odd_bg, even_bg = "E6EEF6", None, "F9FBFD"

        tblPr = tbl._tbl.tblPr
        tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
        tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))
        # Sync <w:tblGrid> explicitly so Word honours exact column widths
        old_grid = tbl._tbl.find(qn("w:tblGrid"))
        if old_grid is not None:
            tbl._tbl.remove(old_grid)
        new_grid = OxmlElement("w:tblGrid")
        for w_cm in col_widths:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(w_cm * 567)))
            new_grid.append(gc)
        tblPr.addnext(new_grid)

        for r_idx, row_data in enumerate(norm_rows):
            row = tbl.rows[r_idx]
            trPr = row._tr.get_or_add_trPr()
            trPr.append(OxmlElement("w:cantSplit"))
            if r_idx == 0:
                trPr.append(OxmlElement("w:tblHeader"))
            for c_idx, cell_text in enumerate(row_data):
                cell = row.cells[c_idx]
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                tcPr = cell._tc.get_or_add_tcPr()
                for old_tcW in tcPr.findall(qn("w:tcW")):
                    tcPr.remove(old_tcW)
                tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(col_widths[c_idx] * 567)}" w:type="dxa"/>'))
                set_cell_margins(cell, top=30, bottom=30, left=h_pad, right=h_pad)
                if r_idx == 0:
                    set_cell_shading(cell, hdr_bg)
                elif r_idx % 2 == 0:
                    set_cell_shading(cell, even_bg)
                elif odd_bg:
                    set_cell_shading(cell, odd_bg)
                cp = cell.paragraphs[0]
                cp.paragraph_format.first_line_indent = Cm(0)
                cp.paragraph_format.left_indent = Cm(0)
                cp.paragraph_format.space_before = Pt(0)
                cp.paragraph_format.space_after = Pt(0)
                cp.paragraph_format.line_spacing = 1.0
                cp.alignment = WD_ALIGN_PARAGRAPH.LEFT
                add_inline_runs(cp, cell_text.strip(), base_pt=cell_pt, force_bold=(r_idx == 0))

        sp = self.doc.add_paragraph()
        sp.paragraph_format.first_line_indent = Cm(0)
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(3)
        self.stats["tables"] += 1
        return [tbl._tbl, sp._p]

    def make_seq_caption(self, label: str, caption_text: str, keep_next: bool, tier: int = 1):
        p = self.doc.add_paragraph(style="Caption")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(5 if keep_next else 2)
        p.paragraph_format.space_after = Pt(2 if keep_next else 5)
        p.paragraph_format.keep_with_next = keep_next
        if self.highlight_mode and tier == 2:
            style_paragraph_box(p._p, HL_NEW_BG, HL_NEW_BORDER)
        elif self.highlight_mode and tier == 1:
            style_paragraph_box(p._p, HL_MOD_CELL, HL_MOD_BORDER)

        m = re.match(rf"^{label}\s+(\d+)\.(\d+)[.:]?\s*(.*)$", caption_text.strip(), flags=re.IGNORECASE)
        if m:
            chap, item_num, rest = m.group(1), m.group(2), m.group(3).strip()
            seq_name, prefix_txt = f"{label}_{chap}.", f"{label} {chap}."
        else:
            item_num, rest = "1", re.sub(rf"^{label}\s*", "", caption_text.strip(), flags=re.IGNORECASE).strip()
            seq_name, prefix_txt = label, f"{label} "

        _emit_run(p, prefix_txt, 8.5, True, False, None)
        p.add_run()._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))
        p.add_run()._r.append(parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> SEQ {seq_name} \\* ARABIC </w:instrText>'))
        p.add_run()._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))
        _emit_run(p, item_num, 8.5, True, False, None)
        p.add_run()._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))
        if rest:
            _emit_run(p, " ", 8.5, False, False, None)
            add_inline_runs(p, rest, base_pt=8.5, force_bold=keep_next)
        return p

    def make_equation(self, expr: str, tier: int = 1) -> list:
        body_expr, eq_num = split_equation_number(expr)
        omath = clone_omath(body_expr, 9.0)
        self.stats["equations"] += 1

        if eq_num:
            tbl = self.doc.add_table(rows=1, cols=2)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            tbl.autofit = False
            tblPr = tbl._tbl.tblPr
            tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
            tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))
            left_b = (
                f'<w:left w:val="single" w:sz="18" w:space="0" w:color="{HL_NEW_BORDER}"/>'
                if (self.highlight_mode and tier == 2)
                else (
                    f'<w:left w:val="single" w:sz="18" w:space="0" w:color="{HL_MOD_BORDER}"/>'
                    if (self.highlight_mode and tier == 1)
                    else '<w:left w:val="none"/>'
                )
            )
            tblPr.append(parse_xml(f'<w:tblBorders {nsdecls("w")}><w:top w:val="none"/><w:bottom w:val="none"/>{left_b}<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/></w:tblBorders>'))
            tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

            bg = HL_NEW_BG if (self.highlight_mode and tier == 2) else (HL_MOD_CELL if (self.highlight_mode and tier == 1) else None)
            for cell, w_cm in ((tbl.rows[0].cells[0], TEXT_WIDTH_CM - 1.25), (tbl.rows[0].cells[1], 1.25)):
                cell.width = Cm(w_cm)
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(w_cm * 567)}" w:type="dxa"/>'))
                set_cell_margins(cell, top=25, bottom=25, left=18, right=18)
                if bg:
                    set_cell_shading(cell, bg)
            p_eq = tbl.rows[0].cells[0].paragraphs[0]
            p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_eq.paragraph_format.first_line_indent = Cm(0)
            p_eq.paragraph_format.space_before = Pt(2)
            p_eq.paragraph_format.space_after = Pt(2)
            p_eq.paragraph_format.line_spacing = 1.0
            if omath is not None:
                op = etree.Element(f"{{{OMML_NS}}}oMathPara")
                op.append(omath)
                p_eq._p.append(op)
            else:
                _emit_run(p_eq, clean_latex_expr(body_expr), 9.0, False, True, None)
            p_num = tbl.rows[0].cells[1].paragraphs[0]
            p_num.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p_num.paragraph_format.first_line_indent = Cm(0)
            p_num.paragraph_format.space_before = Pt(2)
            p_num.paragraph_format.space_after = Pt(2)
            _emit_run(p_num, eq_num, 9.0, False, False, None)
            return [tbl._tbl]

        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        if self.highlight_mode and tier == 2:
            style_paragraph_box(p._p, HL_NEW_BG, HL_NEW_BORDER)
        elif self.highlight_mode and tier == 1:
            style_paragraph_box(p._p, HL_MOD_CELL, HL_MOD_BORDER)
        if omath is not None:
            op = etree.Element(f"{{{OMML_NS}}}oMathPara")
            op.append(omath)
            p._p.append(op)
        else:
            _emit_run(p, clean_latex_expr(body_expr), 9.0, False, True, None)
        return [p._p]

    def make_figure(self, img_path: Path, caption: str, tier: int = 2, pref_w_cm: float | None = None, comment: str | None = None) -> list:
        if not img_path.exists():
            p = self.make_paragraph(f"[Gambar tidak ditemukan: {img_path.name}]", tier=tier, indent_cm=0.0)
            return [p._p]
        with Image.open(img_path) as im:
            w_px, h_px = im.size
        aspect = h_px / max(w_px, 1)
        width_cm = min(pref_w_cm, MAX_IMG_WIDTH_CM) if pref_w_cm else MAX_IMG_WIDTH_CM
        if width_cm * aspect > MAX_IMG_HEIGHT_CM:
            width_cm = MAX_IMG_HEIGHT_CM / aspect

        p_img = self.doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.first_line_indent = Cm(0)
        p_img.paragraph_format.space_before = Pt(4)
        p_img.paragraph_format.space_after = Pt(2)
        p_img.paragraph_format.keep_with_next = True
        if self.highlight_mode and tier == 2:
            style_paragraph_box(p_img._p, HL_NEW_BG, HL_NEW_BORDER)
        elif self.highlight_mode and tier == 1:
            style_paragraph_box(p_img._p, HL_MOD_CELL, HL_MOD_BORDER)
        p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))
        out = [p_img._p]
        if caption:
            cp = self.make_seq_caption("Gambar", caption, keep_next=False, tier=tier)
            if comment:
                self.comments.attach(cp._p, comment)
            out.append(cp._p)
        self.stats["figures_added"] += 1
        return out

    def make_code_block(self, lines: list[str], tier: int = 1) -> list:
        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        cell = tbl.rows[0].cells[0]
        cell.width = Cm(TEXT_WIDTH_CM)
        cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))
        fill = HL_NEW_CELL if (self.highlight_mode and tier == 2) else (HL_MOD_CELL if (self.highlight_mode and tier == 1) else "F5F7FA")
        lc = HL_NEW_BORDER if (self.highlight_mode and tier == 2) else (HL_MOD_BORDER if (self.highlight_mode and tier == 1) else None)
        set_cell_shading(cell, fill)
        set_cell_margins(cell, top=45, bottom=45, left=70, right=70)
        set_table_borders(tbl, color="CBD5E1", sz="4", left_color=lc, left_sz="18")
        tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        p = cell.paragraphs[0]
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        _emit_run(p, "\n".join(lines), 7.0, False, False, None, font_name="Consolas")
        sp = self.doc.add_paragraph()
        sp.paragraph_format.first_line_indent = Cm(0)
        sp.paragraph_format.space_after = Pt(2)
        return [tbl._tbl, sp._p]

    def render_lines(
        self,
        lines: list[str],
        tier: int = 1,
        orig_pool: list[str] | None = None,
        skip_images: bool = False,
        skip_tables: bool = False,
        include_gambar4: bool = False,
        img_tier: int | None = None,
    ) -> list:
        """Render markdown lines to OOXML elements (zero Heading2/Heading3 created)."""
        elems: list = []
        i = 0
        while i < len(lines):
            s = lines[i].strip()
            if not s or s == "---":
                i += 1
                continue
            if s.startswith("```"):
                code = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    code.append(lines[i])
                    i += 1
                i += 1
                elems.extend(self.make_code_block(code, tier=tier))
                continue
            if s.startswith("$$"):
                eq = []
                if s.endswith("$$") and len(s) > 4:
                    eq.append(s[2:-2])
                    i += 1
                else:
                    eq.append(s[2:])
                    i += 1
                    while i < len(lines) and not lines[i].strip().endswith("$$"):
                        eq.append(lines[i])
                        i += 1
                    if i < len(lines):
                        eq.append(lines[i].strip()[:-2])
                        i += 1
                elems.extend(self.make_equation(" ".join(eq), tier=tier))
                continue
            # Convert any #### inside draft into bold lead-in (NEVER Heading2/Heading3)
            if s.startswith("#### "):
                elems.append(self.make_bold_lead(s[5:].strip(), tier=tier)._p)
                i += 1
                continue
            m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)(?:\{([^}]*)\})?$", s)
            if m_img:
                alt, rel, attrs = m_img.group(1).strip(), m_img.group(2).strip(), (m_img.group(3) or "")
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines) and re.match(r"^\*?\*?Gambar\s+\d", lines[j].strip(), flags=re.IGNORECASE):
                    cap = re.sub(r"^\*+|\*+$", "", lines[j].strip()).strip()
                    i = j + 1
                else:
                    cap = alt
                    i += 1
                if skip_images and not (include_gambar4 and cap.lower().startswith("gambar 4")):
                    continue
                mw = re.search(r"width\s*=\s*(\d+(?:\.\d+)?)\s*cm", attrs, flags=re.IGNORECASE)
                elems.extend(self.make_figure((DRAFT_DIR / rel).resolve(), cap, tier=(img_tier if img_tier is not None else tier), pref_w_cm=float(mw.group(1)) if mw else None))
                continue
            if s.startswith("|"):
                rows, next_i = parse_md_table(lines, i)
                i = next_i
                if not skip_tables:
                    elems.extend(self.make_table(rows, tier=tier))
                continue
            s_tbl = re.sub(r"^Table:\s*", "", s, flags=re.IGNORECASE)
            is_tbl_cap = s.lower().startswith("table:") or bool(re.match(r"^(\*\*|\*)Tabel\s+\d+\.\d+", s_tbl, flags=re.IGNORECASE))
            if not is_tbl_cap and re.match(r"^Tabel\s+\d+\.\d+", s_tbl, flags=re.IGNORECASE):
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                is_tbl_cap = j < len(lines) and lines[j].strip().startswith("|")
            if is_tbl_cap:
                if not skip_tables:
                    cap_txt = re.sub(r"^\*+|\*+$", "", s_tbl).strip()
                    elems.append(self.make_seq_caption("Tabel", cap_txt, keep_next=True, tier=tier)._p)
                i += 1
                continue
            if s.startswith(">"):
                q = []
                while i < len(lines) and lines[i].strip().startswith(">"):
                    q.append(lines[i].strip().lstrip(">").strip())
                    i += 1
                elems.append(self.make_paragraph(" ".join(q), tier=tier, orig_pool=orig_pool, base_pt=8.5, indent_cm=0.0, left_indent_cm=0.5)._p)
                continue
            m_ul = re.match(r"^[-*]\s+(.+)$", s)
            m_ol = re.match(r"^(\d+\.)\s+(.+)$", s)
            if m_ul or m_ol:
                prefix = "•  " if m_ul else f"{m_ol.group(1)} "
                body_t = m_ul.group(1) if m_ul else m_ol.group(2)
                elems.append(self.make_paragraph(prefix + body_t, tier=tier, orig_pool=orig_pool, base_pt=9.0, indent_cm=-0.35, left_indent_cm=0.60, style_name="List Paragraph")._p)
                i += 1
                continue
            para_lines = [s]
            i += 1
            while i < len(lines):
                nxt = lines[i].strip()
                if (
                    not nxt or nxt == "---"
                    or nxt.startswith(("#", "|", "```", "$$", ">", "![", "- ", "* "))
                    or re.match(r"^\d+\.\s+", nxt)
                    or nxt.lower().startswith("table:")
                    or re.match(r"^(\*\*|\*)(Tabel|Gambar)\s+\d", nxt, flags=re.IGNORECASE)
                ):
                    break
                para_lines.append(nxt)
                i += 1
            elems.append(self.make_paragraph(" ".join(para_lines), tier=tier, orig_pool=orig_pool)._p)
        return elems


# ---------------------------------------------------------------------------
# In-Place DOM Slot Manipulation Helpers
# ---------------------------------------------------------------------------

def locate_heading_slots(body) -> list[dict]:
    """Return ordered list of heading sections in original TA-2026.docx."""
    els = list(body)
    h_indices = []
    for idx, el in enumerate(els):
        st = p_style(el)
        if st in ("Heading1", "Heading2", "Heading3"):
            txt = p_text(el)
            # Fix blank Heading1 page-break (idx 144 in original TA-2026.docx)
            if st == "Heading1" and not txt:
                set_p_style(el, "Normal")
                continue
            h_indices.append((idx, st, txt, el))

    slots = []
    for k, (start, st, txt, el) in enumerate(h_indices):
        end = h_indices[k + 1][0] if (k + 1 < len(h_indices)) else len(els) - 1  # stop before sectPr
        content = [e for e in els[start + 1 : end] if e.tag != qn("w:sectPr")]
        slots.append({"style": st, "title": txt, "el": el, "content": content})
    return slots


def replace_heading_text(h_el, new_text: str, highlight_mode: bool, hl_color: str = "yellow") -> None:
    """Update text inside an existing Heading element while preserving its exact style & numbering."""
    for child in list(h_el):
        if child.tag in (qn("w:r"), qn("w:hyperlink"), qn("w:bookmarkStart"), qn("w:bookmarkEnd")):
            if child.tag in (qn("w:r"), qn("w:hyperlink")):
                h_el.remove(child)
    r = OxmlElement("w:r")
    if highlight_mode and hl_color:
        if hl_color == "cyan":
            style_paragraph_box(h_el, HL_NEW_HDR, HL_NEW_BORDER)
        else:
            style_paragraph_box(h_el, HL_MOD_HDR, HL_MOD_BORDER)
    t = OxmlElement("w:t")
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = new_text
    r.append(t)
    h_el.append(r)


def insert_after(anchor_el, elems: list) -> None:
    cur = anchor_el
    for el in elems:
        cur.addnext(el)
        cur = el


def clear_and_fill_slot(slot: dict, new_elems: list, keep_orig_figs: bool = False, builder: DocBuilder | None = None) -> None:
    """Replace slot body content with new_elems; optionally preserve existing original figures."""
    preserved_figs: list = []
    if keep_orig_figs:
        content = slot["content"]
        idx = 0
        while idx < len(content):
            el = content[idx]
            has_img = el.tag == qn("w:p") and el.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}blip") is not None
            if has_img:
                # Pair with following Caption paragraph if present
                pair = [el]
                if idx + 1 < len(content) and p_style(content[idx + 1]) == "Caption" and p_text(content[idx + 1]).lower().startswith("gambar"):
                    pair.append(content[idx + 1])
                    idx += 1
                preserved_figs.append(pair)
                if builder:
                    builder.stats["figures_kept"] += 1
            idx += 1

    kept_set = {id(e) for pair in preserved_figs for e in pair}
    for el in slot["content"]:
        if id(el) not in kept_set and el.getparent() is not None:
            el.getparent().remove(el)

    # Detach preserved figs temporarily so ordering is clean (text first, figures after)
    for pair in preserved_figs:
        for e in pair:
            if e.getparent() is not None:
                e.getparent().remove(e)

    tail = list(new_elems)
    for pair in preserved_figs:
        tail.extend(pair)
    insert_after(slot["el"], tail)


def fix_caption_typo(p_el, old: str, new: str, highlight_mode: bool) -> None:
    for t in p_el.iter(qn("w:t")):
        if t.text and old in t.text:
            t.text = t.text.replace(old, new)
            if highlight_mode and t.getparent() is not None and t.getparent().tag == qn("w:r"):
                set_run_highlight(t.getparent(), "yellow")


def refresh_seq_cached_numbers(body) -> None:
    """Keep cached display digits inside Word SEQ fields sequential before F9 refresh."""
    counters: dict[str, int] = {}
    for p in body.iter(qn("w:p")):
        state = None
        instr_buf: list[str] = []
        seq_name: str | None = None
        for r in list(p):
            if r.tag != qn("w:r"):
                continue
            fc = r.find(qn("w:fldChar"))
            if fc is not None:
                ft = fc.get(qn("w:fldCharType"))
                if ft == "begin":
                    state = "instr"
                    instr_buf = []
                    seq_name = None
                elif ft == "separate":
                    m = re.search(r"\bSEQ\s+([^\s\\]+)", "".join(instr_buf))
                    if m:
                        seq_name = m.group(1)
                        counters[seq_name] = counters.get(seq_name, 0) + 1
                        state = "result"
                    else:
                        state = None
                elif ft == "end":
                    state = None
                    seq_name = None
                continue
            if state == "instr":
                for it in r.findall(qn("w:instrText")):
                    if it.text:
                        instr_buf.append(it.text)
            elif state == "result" and seq_name is not None:
                for t in r.findall(qn("w:t")):
                    if t.text and re.fullmatch(r"\s*\d+\s*", t.text):
                        t.text = str(counters[seq_name])
                        state = "done"
                        break


def extract_orig_fig_pair(slot: dict, caption_prefix: str) -> list:
    content = slot["content"]
    for idx, el in enumerate(content):
        if p_style(el) == "Caption" and p_text(el).lower().startswith(caption_prefix.lower()):
            pair = []
            if idx > 0 and content[idx - 1].find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}blip") is not None:
                pair.append(content[idx - 1])
            pair.append(el)
            return pair
    return []


def collect_orig_text_pool(slot: dict) -> list[str]:
    return [p_text(el) for el in slot["content"] if el.tag == qn("w:p") and p_text(el) and p_style(el) != "Caption"]


# ---------------------------------------------------------------------------
# Copy Biodata table layout from Raw Template F-VI
# ---------------------------------------------------------------------------

def build_biodata_section(doc: Document, builder: DocBuilder) -> list:
    authors = [
        ("Husein Alhamid", "4212301035", "Machine Vision (Kamera Hikrobot, YOLO26n, PCA, Homografi, Protokol UART)"),
        ("Moris Sintong HL", "4212301036", "Firmware & Kendali Gerak (STM32H723, TMC2240, AS5600), Mekanikal & Elektrikal, PLC Panasonic FP0H-C32T"),
        ("Audi Aulia Ikhsan", "4212301058", "Dataset, Validasi Data, Pengujian Subsistem & Terintegrasi"),
    ]
    out = []
    for idx, (nama, nim, peran) in enumerate(authors):
        tbl = doc.add_table(rows=1, cols=3)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders(tbl, color="666666", sz="4")
        tblPr = tbl._tbl.tblPr
        tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
        tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))
        widths = [2.2, 2.3, 5.9]
        for c_i, w_cm in enumerate(widths):
            cell = tbl.rows[0].cells[c_i]
            cell.width = Cm(w_cm)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(w_cm * 567)}" w:type="dxa"/>'))
            set_cell_margins(cell, top=40, bottom=40, left=55, right=55)
            if builder.highlight_mode:
                set_cell_shading(cell, HL_NEW_CELL)

        p0 = tbl.rows[0].cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p0.paragraph_format.first_line_indent = Cm(0)
        _emit_run(p0, "Pas Foto\n2 × 3", 8.0, True, False, None)

        labels = ["Nama", "NIM", "TTL", "Agama", "Alamat", "E-mail", "Pendidikan", "Peran TA"]
        vals = [
            f": {nama}",
            f": {nim}",
            ": [diisi]",
            ": [diisi]",
            ": [diisi]",
            f": [diisi]@students.polibatam.ac.id",
            ": SD / SMP / SMA [diisi]",
            f": {peran}",
        ]
        c1, c2 = tbl.rows[0].cells[1], tbl.rows[0].cells[2]
        c1.paragraphs[0].paragraph_format.first_line_indent = Cm(0)
        c2.paragraphs[0].paragraph_format.first_line_indent = Cm(0)
        for j, (lb, vl) in enumerate(zip(labels, vals)):
            pl = c1.paragraphs[0] if j == 0 else c1.add_paragraph()
            pv = c2.paragraphs[0] if j == 0 else c2.add_paragraph()
            for pp in (pl, pv):
                pp.paragraph_format.first_line_indent = Cm(0)
                pp.paragraph_format.space_before = Pt(0)
                pp.paragraph_format.space_after = Pt(1.5)
                pp.paragraph_format.line_spacing = 1.0
                pp.alignment = WD_ALIGN_PARAGRAPH.LEFT
            _emit_run(pl, lb, 7.8, True, False, None)
            _emit_run(pv, vl, 7.8, False, False, None)

        tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        sp = doc.add_paragraph()
        sp.paragraph_format.first_line_indent = Cm(0)
        sp.paragraph_format.space_after = Pt(6)
        out.extend([tbl._tbl, sp._p])
    return out


# ---------------------------------------------------------------------------
# Executive Change Summary & Color Legend (highlighted copy only)
# ---------------------------------------------------------------------------

def insert_change_summary_before(doc: Document, builder: DocBuilder, target_el) -> None:
    inserted = []

    def add_p(txt, bold=False, sz=8.2, after=2.0, pb=False, align=WD_ALIGN_PARAGRAPH.LEFT, fill=None, lb=None):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(2 if bold else 0)
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.page_break_before = pb
        if fill and lb:
            style_paragraph_box(p._p, fill, lb)
        _emit_run(p, txt, sz, bold, False, None)
        inserted.append(p._p)

    add_p("RINGKASAN PERUBAHAN VS TA-2026.docx (TEMPLATE ASLI DIPERTAHANKAN)", bold=True, sz=10.0, after=2.0, pb=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_p("Seluruh struktur Heading1/Heading2/Heading3 asli dari TA-2026.docx & template F-VI dipertahankan (0 subbab baru ditambahkan di Bab 1–5). File asli TA-2026.docx tidak diubah. Hapus halaman ini sebelum cetak final, atau gunakan TA-2026-revised-clean.docx.", sz=7.2, after=3.5, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_p("Legenda Sorotan Warna:", bold=True, sz=8.0, after=1.5)
    add_p("• Tanpa sorotan (putih): Teks / gambar tidak berubah dari TA-2026.docx awal.", sz=7.4, after=1.2)
    add_p("• Latar krem lembut + garis kiri kuning/amber (judul bertinta kuning hangat): Diubah/diperbarui in-place di dalam subbab asli (hardware, pin, spesifikasi, metode, angka, atau sitasi).", sz=7.4, after=1.2, fill=HL_MOD_BG, lb=HL_MOD_BORDER)
    add_p("• Latar hijau sangat lembut + garis kiri hijau (judul bertinta hijau lembut): Isi baru pada Bab 4 (Hasil & Pembahasan, termasuk Simulasi SIL), Bab 5 (Kesimpulan & Saran), Biodata, dan referensi [24]–[62].", sz=7.4, after=1.2, fill=HL_NEW_BG, lb=HL_NEW_BORDER)
    add_p("• Komentar margin Word (panel Review): Penjelasan spesifik perubahan per subbab dan gambar yang diganti/dihapus.", sz=7.4, after=3.5)

    rows = [
        ["Bagian", "TA-2026.docx (Awal)", "Hasil Revisi In-Place"],
        ["Struktur Subbab", "Template F-VI + Bab 1–3 + Bab 4 Jadwal", "0 subbab H2/H3 baru; Bab 4 Hasil, Bab 5 Kesimpulan, Biodata"],
        ["Cover & Pengesahan", "Proposal Tugas Akhir (20..)", "Tugas Akhir (2026)"],
        ["MCU & Papan", "NUCLEO-STM32F446RE", "STM32H723ZET6 (SKR Octopus Pro V1.1)"],
        ["Sumbu R", "Micro-servo PWM (MG90S/SG90)", "NEMA 11 stepper + roda gigi 36T:36T (1:1)"],
        ["Firmware & PLC", "FreeRTOS + Modbus TCP/IP", "Bare-metal superloop + IWDG1 + relai diskret 24 V"],
        ["Encoder AS5600", "I2C1 & I2C3 (tanpa LUT)", "I2C1 & I2C4 + LUT Flash 256-bin + follow-check"],
        ["Vision Pipeline", "Rencana YOLOv26", "yolo26n + CUDA Graph (5,49×) + PCA + homografi 3×3"],
        ["Tabel 3.3–3.20", "Kosong / rencana STM32F446RE", "Diisi hasil aktual & pin SKR Octopus Pro; [TBD] jujur"],
        ["Gambar", "26 gambar proposal", "8 asli dipertahankan, 12 diganti in-place (diagram/CAD/FEA/RTT 600 DPI), 5 diagram Bab 2 baru, 6 usang dihapus, 30 Bab 4 baru"],
        ["Daftar Pustaka", "23 referensi", "62 referensi terverifikasi (sitasi & [10] dirapikan)"],
        ["Gaya Bahasa", "Beberapa istilah campuran", "100% sesuai STYLE_GUIDE.md (0 istilah terlarang)"],
    ]
    tbl_elems = builder.make_table(rows, tier=0)
    # Compact font for summary page so it fits cleanly on 1 A5 page
    tbl_el = tbl_elems[0]
    for sz in tbl_el.iter(qn("w:sz")):
        sz.set(qn("w:val"), "13")
    for mar in tbl_el.iter(qn("w:tcMar")):
        for side in ("top", "bottom"):
            n = mar.find(qn(f"w:{side}"))
            if n is not None:
                n.set(qn("w:w"), "20")
    inserted.extend(tbl_elems)
    for el in inserted:
        target_el.addprevious(el)


# ---------------------------------------------------------------------------
# Post-save ZIP Patcher (updateFields + comments.xml)
# ---------------------------------------------------------------------------

def patch_docx_zip(docx_path: Path, comments: CommentManager) -> None:
    tmp = docx_path.with_suffix(".tmp.docx")
    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/settings.xml":
                sr = etree.fromstring(data)
                uf = sr.find(f"{{{W_NS}}}updateFields")
                if uf is None:
                    uf = etree.SubElement(sr, f"{{{W_NS}}}updateFields")
                uf.set(f"{{{W_NS}}}val", "true")
                data = etree.tostring(sr, xml_declaration=True, encoding="UTF-8", standalone="yes")
            elif item.filename == "[Content_Types].xml" and comments.count > 0:
                cr = etree.fromstring(data)
                if not any(el.attrib.get("PartName") == "/word/comments.xml" for el in cr.findall(f"{{{CT_NS}}}Override")):
                    ov = etree.SubElement(cr, f"{{{CT_NS}}}Override")
                    ov.set("PartName", "/word/comments.xml")
                    ov.set("ContentType", COMMENTS_CT)
                data = etree.tostring(cr, xml_declaration=True, encoding="UTF-8", standalone="yes")
            elif item.filename == "word/_rels/document.xml.rels" and comments.count > 0:
                rr = etree.fromstring(data)
                if not any(el.attrib.get("Type") == COMMENTS_REL_TYPE for el in rr.findall(f"{{{REL_NS}}}Relationship")):
                    used = {el.attrib.get("Id", "") for el in rr.findall(f"{{{REL_NS}}}Relationship")}
                    rn = 1
                    while f"rId{rn}" in used:
                        rn += 1
                    rel = etree.SubElement(rr, f"{{{REL_NS}}}Relationship")
                    rel.set("Id", f"rId{rn}")
                    rel.set("Type", COMMENTS_REL_TYPE)
                    rel.set("Target", "comments.xml")
                data = etree.tostring(rr, xml_declaration=True, encoding="UTF-8", standalone="yes")
            elif item.filename == "word/comments.xml" and comments.count > 0:
                continue
            zout.writestr(item, data)
        if comments.count > 0:
            zout.writestr("word/comments.xml", comments.build_xml_bytes())
    tmp.replace(docx_path)


# ---------------------------------------------------------------------------
# Main Build Routine (Strict In-Place Template Preservation)
# ---------------------------------------------------------------------------

def build_variant(out_path: Path, secs: dict[str, dict[str, list[str]]], highlight_mode: bool) -> dict:
    shutil.copy2(ORIG_DOCX, out_path)
    doc = Document(str(out_path))
    comments = CommentManager(enabled=highlight_mode)
    b = DocBuilder(doc, highlight_mode=highlight_mode, comments=comments)
    body = doc.element.body

    # 1. Update Cover & Lembar Pengesahan in-place
    for el in list(body):
        if p_style(el) == "Heading1" and p_text(el).lower() == "pendahuluan":
            break
        for p_el in el.iter(qn("w:p")):
            full = p_text(p_el)
            if "Proposal Tugas Akhir" in full:
                for t in p_el.iter(qn("w:t")):
                    if not t.text:
                        continue
                    if "Proposal Tugas Akhir" in t.text:
                        t.text = t.text.replace("Proposal Tugas Akhir", "Tugas Akhir")
                        if highlight_mode and t.getparent() is not None and t.getparent().tag == qn("w:r"):
                            set_run_highlight(t.getparent(), "yellow")
                    elif t.text.strip() == "Proposal":
                        t.text = ""
            if "20.. (tahun)" in full:
                for t in p_el.iter(qn("w:t")):
                    if t.text and "20.. (tahun)" in t.text:
                        t.text = t.text.replace("20.. (tahun)", "2026")
                        if highlight_mode and t.getparent() is not None and t.getparent().tag == qn("w:r"):
                            set_run_highlight(t.getparent(), "yellow")

    # 2. Locate exact original heading slots dynamically
    slots = locate_heading_slots(body)
    slot_map = {s["title"]: s for s in slots}

    def get_slot(prefix: str) -> dict:
        for s in slots:
            if s["title"].lower().startswith(prefix.lower()):
                return s
        raise KeyError(f"Slot not found in TA-2026.docx: {prefix!r}")

    # Helper to append a paragraph directly into Daftar Gambar
    s_dt = get_slot("Daftar Tabel")
    p_g4 = parse_xml(
        f'<w:p {nsdecls("w")}>'
        f'  <w:pPr><w:pStyle w:val="TableofFigures"/></w:pPr>'
        f'  <w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        f'  <w:r><w:instrText xml:space="preserve"> TOC \\h \\z \\c "Gambar 4." </w:instrText></w:r>'
        f'  <w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f'  <w:r><w:t>Perbarui field (Ctrl+A → F9) untuk memuat Gambar 4.1–4.30</w:t></w:r>'
        f'  <w:r><w:fldChar w:fldCharType="end"/></w:r>'
        f'</w:p>'
    )
    s_dt["el"].addprevious(p_g4)

    # Comment on Lembar Pengesahan
    comments.attach(get_slot("Lembar Pengesahan")["el"], "Sampul & Lembar Pengesahan: 'Proposal Tugas Akhir' → 'Tugas Akhir' dan '20.. (tahun)' → '2026'.")

    # 3. Abstrak & Abstract in-place
    def fill_abstract(slot_name: str, sec_key: str, kw_label: str):
        sl = get_slot(slot_name)
        pool = collect_orig_text_pool(sl)
        lines = secs["bab1"].get(sec_key, [])
        body_lines, kw_txt = [], ""
        for ln in lines:
            st = ln.strip()
            if not st or st == "---":
                continue
            if re.match(r"^\*?\*?(Kata Kunci|Keywords)\*?\*?:", st, flags=re.IGNORECASE):
                kw_txt = re.sub(r"^\*?\*?(Kata Kunci|Keywords)\*?\*?:\s*", "", st, flags=re.IGNORECASE).strip()
            else:
                body_lines.append(st)
        elems = [b.make_paragraph(" ".join(body_lines), tier=1, orig_pool=pool)._p]
        if kw_txt:
            p_kw = b.make_paragraph(f"**{kw_label}:** {kw_txt}", tier=1, orig_pool=pool, indent_cm=0.0, space_before=4.0)
            elems.append(p_kw._p)
        clear_and_fill_slot(sl, elems)
        comments.attach(sl["el"], f"{slot_name} diperbarui 1 paragraf sesuai implementasi aktual, hasil subsistem terukur, dan status Tahap 4 [TBD].")

    fill_abstract("Abstrak", "ABSTRAK", "Kata kunci")
    fill_abstract("Abstract", "ABSTRACT", "Keywords")

    # Insert 1-page Executive Change Summary before Abstrak (highlighted copy only)
    if highlight_mode:
        insert_change_summary_before(doc, b, get_slot("Abstrak")["el"])

    # -----------------------------------------------------------------------
    # BAB 1 (exact 6 existing Heading2 slots: 1.1 - 1.6, ZERO new subheadings)
    # -----------------------------------------------------------------------
    comments.attach(get_slot("Pendahuluan")["el"], "Bab 1 diperbarui in-place di dalam 6 subbab asli (1.1–1.6, tanpa subbab baru): menyelaraskan spesifikasi aktual (STM32H723ZET6 SKR Octopus Pro V1.1, NEMA 11, bare-metal superloop, 24V discrete PLC handshake, YOLO26n + PCA + homografi) dan sitasi [3], [4], [42].")
    for prefix, key, skip_t in [
        ("1.1.", "1.1", True),
        ("1.2.", "1.2", True),
        ("1.3.", "1.3", True),
        ("1.4.", "1.4", True),
        ("1.5.", "1.5", True),
    ]:
        sl = get_slot(prefix)
        pool = collect_orig_text_pool(sl)
        elems = b.render_lines(secs["bab1"].get(key, []), tier=1, orig_pool=pool, skip_images=True, skip_tables=skip_t)
        clear_and_fill_slot(sl, elems)
    # 1.6 WBS: keep Tabel 1.1 updated cleanly!
    sl_16 = get_slot("1.6.")
    pool_16 = collect_orig_text_pool(sl_16)
    elems_16 = b.render_lines(secs["bab1"].get("1.6", []), tier=1, orig_pool=pool_16, skip_images=True, skip_tables=False)
    clear_and_fill_slot(sl_16, elems_16)
    comments.attach(sl_16["el"], "Tabel WBS diperbarui sesuai pembagian tugas aktual (Husein: Vision, Moris: Firmware/Mekanik/Elektrikal/PLC, Audi: Dataset & Pengujian).")

    # -----------------------------------------------------------------------
    # BAB 2 (exact 16 existing H2 + 6 existing H3, ZERO new subheadings!)
    # -----------------------------------------------------------------------
    comments.attach(get_slot("Tinjauan Pustaka")["el"], "Bab 2 diperbarui in-place pada 16 subbab asli (2.1–2.16) dan 6 sub-subbab asli (2.3.1–2.3.2, 2.14.1–2.14.4). Foto perangkat keras asli (Gambar 2.1, 2.8, 2.9, 2.11) dipertahankan utuh; diagram YOLO26 (Gambar 2.5) dan foto papan pengendali (Gambar 2.6) diperbarui in-place; 5 diagram konseptual baru (Gambar 2.2–2.4, 2.7, 2.10) ditambahkan.")

    def fill_b2(slot_prefix: str, keys: list[str], keep_figs: bool = False, skip_tables: bool = False, skip_images: bool = True, img_tier: int | None = None, rename_to: str | None = None, comment: str | None = None, add_lines: list[str] | None = None):
        sl = get_slot(slot_prefix)
        pool = collect_orig_text_pool(sl)
        if rename_to:
            replace_heading_text(sl["el"], rename_to, highlight_mode, "yellow")
        lines = []
        for k in keys:
            lines.extend(secs["bab2"].get(k, []))
        if add_lines:
            lines.extend(add_lines)
        elems = b.render_lines(lines, tier=1, orig_pool=pool, skip_images=skip_images, skip_tables=skip_tables, img_tier=img_tier)
        clear_and_fill_slot(sl, elems, keep_orig_figs=keep_figs, builder=b)
        if comment:
            comments.attach(sl["el"], comment)
        return sl

    fill_b2("2.1 ", ["2.1"], keep_figs=True)
    fill_b2("2.2 ", ["2.2", "2.2.1", "2.2.2"], skip_images=False, img_tier=2, comment="Menambahkan penjelasan homografi 3×3 dan estimasi sudut kontinu PCA beserta diagram baru Gambar 2.2–2.4 langsung di dalam 2.2 (tanpa subbab baru).")
    fill_b2("2.3 ", ["2.3"])
    fill_b2("2.3.1", ["2.3.1"], keep_figs=False, skip_images=False, img_tier=1, comment="Diagram arsitektur YOLO26 (Gambar 2.5) diperbarui dengan diagram 300 DPI (menggantikan flowchart lama dengan salah ketik 'Ouput').")
    b.stats["figures_swapped"] += 1
    b.stats["figures_added"] -= 1
    fill_b2("2.3.2", ["2.3.2", "2.3.3"], comment="Memperbarui Tabel 2.1 dengan parameter aktual yolo26n dan menambahkan optimasi CUDA Graph FP32 (5,49×) di dalam 2.3.2.")
    fill_b2("2.4 ", ["2.4", "2.4.1", "2.4.2"])

    # 2.5 STM32F446RE -> STM32H723ZET6 + swap photo (Gambar 2.6) & add block diagram (Gambar 2.7)!
    fill_b2(
        "2.5 ", ["2.5"], keep_figs=False, skip_images=False, img_tier=1,
        rename_to="2.5 STM32H723ZET6 (SKR Octopus Pro V1.1)",
        comment="Subbab & foto papan (Gambar 2.6) diganti dari Nucleo-STM32F446RE ke STM32H723ZET6 pada BIGTREETECH SKR Octopus Pro V1.1, dilengkapi diagram blok arsitektur perangkat keras baru (Gambar 2.7).",
    )
    b.stats["figures_swapped"] += 1
    b.stats["figures_added"] -= 1

    fill_b2("2.6 ", ["2.6.3"], comment="Diperbarui untuk STM32H723ZET6: DMA1_Stream0/1 dipakai di profil motion_diagnostics, sedangkan xz_firmware memakai ISR RXNE.")
    fill_b2(
        "2.7 ", ["2.6.1", "2.6.2", "2.6.4"],
        add_lines=["Catatan implementasi: pada tahap perencanaan awal diusulkan FreeRTOS, namun implementasi final menggunakan arsitektur *bare-metal* C11 *superloop* deterministik dengan interupsi *hardware timer* dan *watchdog* `IWDG1` empat subsistem untuk kesederhanaan verifikasi waktu-nyata."],
        comment="Teori RTOS dipertahankan sebagai pembanding; implementasi aktual beralih ke bare-metal superloop + hardware timer + IWDG1.",
    )
    fill_b2("2.8 ", ["2.7.1", "2.7.2"], keep_figs=False, skip_images=False, img_tier=1, rename_to="2.8 Programmable Logic Controller Panasonic FP0H-C32T", comment="Foto PLC diperbarui ke unit Panasonic FP0H-C32T (AFP0HC32T) (Gambar 2.8); ditambahkan rincian interlock diskret 24 V terisolasi (PA0/PA3/PB0/PB11/PG11/PC5), M_VacSeen, dan pengungkapan PG15 belum terpasang.")
    b.stats["figures_swapped"] += 1
    b.stats["figures_added"] -= 1
    sl_29 = fill_b2("2.9 ", ["2.8", "2.8.1", "2.8.2"], keep_figs=True, comment="Foto AS5600 asli (Gambar 2.9) dipertahankan (typo caption A5600 → AS5600 diperbaiki); bus Z diperbarui I2C3 → I2C4, ditambah LUT Flash 256-bin & follow-check.")
    for e in sl_29["el"].getparent():
        if p_style(e) == "Caption" and "A5600" in p_text(e):
            fix_caption_typo(e, "A5600", "AS5600", highlight_mode)
    fill_b2("2.10 ", ["2.9", "2.9.1", "2.9.2", "2.9.3"], skip_images=False, img_tier=2, comment="Diperbarui dengan spesifikasi lengkap protokol biner UART 18 byte (0xAA 0x55, CRC16-CCITT-FALSE, respons D3 7E) dan diagram struktur frame baru (Gambar 2.10).")
    fill_b2("2.11 ", ["2.7.3"], comment="Menjelaskan Modbus TCP/IP [41] dan alasan tidak dipakai pada sistem akhir (diganti I/O diskret 24 V terisolasi).")
    fill_b2("2.12 ", ["2.10", "2.10.1", "2.10.2"], keep_figs=True, comment="Foto TMC2240 asli (Gambar 2.11) dipertahankan; memisahkan jalur konfigurasi SPI1 vs STEP/DIR hardware timer STM32H723 [35] dan StallGuard4 [16] vs back-EMF [53].")
    fill_b2("2.13 ", ["2.11", "2.11.1", "2.11.2", "2.11.3"], comment="Diperbarui ke konfigurasi aktual XZ + R (NEMA 11 36T:36T menggantikan micro-servo PWM) dan catatan T8×8 self-locking.")
    fill_b2("2.14 ", ["2.12"])
    fill_b2("2.14.1", ["2.12.1"], comment="Audit sitasi: memisahkan ISO 13050:2022 [30] dari kekakuan non-linear profil GT2 [59].")
    fill_b2("2.14.2", ["2.12.2"])
    fill_b2("2.14.3", ["2.12.3"])
    fill_b2("2.14.4", ["2.12.4"])
    fill_b2("2.15 ", ["2.13"], comment="Tabel studi literatur diperbarui dengan 18 referensi terverifikasi (metode & keterbatasan akurat).")
    fill_b2("2.16 ", ["2.14", "2.15", "2.16"], comment="Diperbarui dari audit sitasi (Jiang et al. [21] vs Fontana et al. [22]) dan merangkum pemetaan teori/status bukti di dalam 2.16 tanpa subbab baru.")

    # -----------------------------------------------------------------------
    # BAB 3 (exact 8 existing H2 + 44 existing H3, ZERO new subheadings!)
    # -----------------------------------------------------------------------
    comments.attach(get_slot("Metodologi Penelitian")["el"], "Bab 3 diperbarui in-place di dalam seluruh 8 H2 (3.1–3.8) dan 44 H3 (3.1.1–3.8.8) asli tanpa subbab baru. Gambar 3.2–3.5 asli dipertahankan; 3.1, 3.6, 3.7, 3.8–3.13 (CAD kinematika + 5 grafik perhitungan terverifikasi FEA CalculiX & RTT 500 Hz), dan 3.14 diperbarui in-place; gambar usang 3.7, 3.9, 3.16, 3.18–3.20 dihapus dengan komentar.")

    def fill_b3(slot_prefix: str, keys: list[str], keep_figs: bool = False, skip_tables: bool = False, rename_to: str | None = None, comment: str | None = None, swap_fig: tuple[str, str, float] | None = None, add_lines: list[str] | None = None):
        sl = get_slot(slot_prefix)
        pool = collect_orig_text_pool(sl)
        if rename_to:
            replace_heading_text(sl["el"], rename_to, highlight_mode, "yellow")
        lines = []
        for k in keys:
            lines.extend(secs["bab3"].get(k, []))
        if add_lines:
            lines.extend(add_lines)
        elems = b.render_lines(lines, tier=1, orig_pool=pool, skip_images=True, skip_tables=skip_tables)
        if swap_fig:
            rel_p, cap_t, pw = swap_fig
            elems.extend(b.make_figure((DRAFT_DIR / rel_p).resolve(), cap_t, tier=1, pref_w_cm=pw, comment=comment))
            b.stats["figures_swapped"] += 1
            b.stats["figures_added"] -= 1
            comment = None  # already attached on figure caption
        clear_and_fill_slot(sl, elems, keep_orig_figs=keep_figs, builder=b)
        if comment:
            comments.attach(sl["el"], comment)
        return sl

    # 3.1 Perancangan Penelitian
    fill_b3("3.1 ", ["3.1"], swap_fig=("figures/g3_1_vmodel.png", "Gambar 3.1 Alur penelitian berbasis model-V: tingkat perancangan (kiri) dipasangkan dengan tingkat verifikasi (kanan).", 10.0), comment="Gambar 3.1 diperbarui menjadi diagram alur penelitian berbasis model-V (VDI/VDE 2206 [57]).")
    fill_b3("3.1.1", ["3.1.1"])
    fill_b3("3.1.2", ["3.1.2", "3.1.3"], keep_figs=True)
    fill_b3("3.1.3", ["3.3.3"], keep_figs=True)
    fill_b3("3.1.4", ["3.1.4"])
    fill_b3("3.1.5", [], add_lines=["Integrasi subsistem menghubungkan *pipeline* penglihatan PC (kamera Hikrobot, `yolo26n`, PCA, homografi 3×3, *tracker* 4 arah), komunikasi UART 18 *byte* CRC16-CCITT ke STM32H723ZET6 (SKR Octopus Pro V1.1), dan *handshake* diskret 24 V terisolasi ke PLC Panasonic FP0H-C32T. Kualifikasi fisik sel terintegrasi (Tahap 4) masih berstatus `[TBD]`."])
    fill_b3("3.1.6", [], add_lines=["Seluruh data pengujian subsistem dianalisis secara kuantitatif (mean, median, $1\\sigma$, P95/P99, MAE, RMSE, INL) dan dibedakan secara tegas antara hasil terukur dan item terintegrasi yang belum diuji (`[TBD]`)."])

    # 3.2 Perancangan Akuisisi dan Pengelolaan Dataset
    fill_b3("3.2 ", ["3.2.1"], keep_figs=True, skip_tables=True)
    fill_b3("3.2.1", ["3.2.1"])
    fill_b3("3.2.2", ["3.2.2", "3.2.3"])
    fill_b3("3.2.3", ["3.2.4"], swap_fig=("figures/orig/g3_orig_capacitor_orientations.png", "Gambar 3.5 Contoh variasi orientasi kapasitor pada akuisisi dataset: (a) orientasi 90°, (b) orientasi 0°, dan (c) orientasi 60°.", 10.0))
    fill_b3("3.2.4", ["3.2.5"])
    fill_b3("3.2.5", [], add_lines=["Video diekstraksi pada laju 3–5 *frame* per detik dan *frame* duplikat dibuang berdasarkan kemiripan posisi, sudut, serta pencahayaan agar *dataset* tidak bias dan tidak tampak besar tetapi miskin variasi."])
    fill_b3("3.2.6", ["3.2.6"])
    fill_b3("3.2.7", [], add_lines=["Setiap citra layak diberi nama terstruktur berdasarkan kelas, ID objek, sudut, posisi, pencahayaan, sesi, dan nomor *frame* (contoh: `Polar-P01-A090-Tengah-Normal-S01-F001.jpg`), disertai *file* CSV metadata untuk penelusuran kondisi akuisisi."])
    fill_b3("3.2.8", ["3.2.7"])
    fill_b3("3.2.9", ["3.2.8"])
    fill_b3("3.2.10", [], add_lines=["Penyimpanan *dataset* dikelola terpisah dengan penomoran versi (`Dataset-v1.0`, `v1.1`, `v2.0`) dan dipisahkan per kategori (video mentah, *frame*, anotasi, *split*, metadata, data ditolak) beserta salinan cadangan."])
    fill_b3("3.2.11", [], add_lines=["Rekapitulasi mencakup jumlah video, *frame* terpilih, rasio *train/val/test*, serta distribusi sudut/kelas per sesi. Pemeriksaan ketertelusuran dilakukan melalui audit `AQ-01` sampai `AQ-03` (`[TBD]` pada Bab 4)."])
    fill_b3("3.2.12", ["3.2.9"], add_lines=["Skenario uji mencakup `Elco_Benar`, `Elco_Salah` (pose ortogonal dan diagonal kelipatan 45°), `Bukan_Kapasitor`, dan sabuk kosong (`Null`)."])
    fill_b3("3.2.13", [], add_lines=["Dataset uji generalisasi memakai kapasitor fisik yang belum pernah muncul pada *training* untuk menilai kemampuan generalisasi model terhadap variasi ukuran, warna selubung, dan orientasi."])

    # 3.3 Sistem Deteksi menggunakan YOLO26
    fill_b3("3.3 ", ["3.3.1"], swap_fig=("figures/g3_2_vision_pipeline.png", "Gambar 3.6 Arsitektur pipeline machine vision dari akuisisi kamera hingga pengiriman frame ke STM32.", 10.0), comment="Gambar 3.6 diperbarui menjadi diagram arsitektur pipeline machine vision aktual.")
    fill_b3("3.3.1", ["3.3.2"])
    fill_b3("3.3.2", ["3.3.4"])
    fill_b3("3.3.3", [], add_lines=["Ambang *confidence* desain final ditetapkan `--conf 0.55` setelah uji *soak* pada sabuk kosong menunjukkan 9/300 *frame* *blip* `Bukan_Kapasitor` pada `--conf 0.40` (Subbab 3.4.3 dan Bab 4)."])
    fill_b3("3.3.4", [], add_lines=["Pascapemrosesan memanggil `non_max_suppression` dengan *flag* `end2end` dinamis mengikuti *backend* model dan ambang tumpang tindih `--iou 0.45` bila NMS diperlukan."])
    fill_b3("3.3.5", ["3.3.5"])
    fill_b3("3.3.6", ["3.3.6"])

    # 3.4 Pengujian Machine Vision (fill empty Tabel 3.3 - 3.6!)
    fill_b3("3.4 ", ["3.7.1"], skip_tables=False)
    fill_b3("3.4.1", [], rename_to="3.4.1 Confusion Matrix", add_lines=[
        "Matriks konfusi (*confusion matrix*) memetakan prediksi terhadap label aktual menggunakan empat komponen: *True Positive* (TP), *False Positive* (FP), *False Negative* (FN), dan *True Negative* (TN). Pada pengujian *real-case* langsung, matriks diperluas menjadi empat kelas termasuk kondisi sabuk kosong (*Null*).",
    ])
    fill_b3("3.4.2", [], rename_to="3.4.2 Perhitungan Metrik Evaluasi", add_lines=[
        "$$\\text{Akurasi} = \\frac{TP+TN}{TP+TN+FP+FN},\\quad P = \\frac{TP}{TP+FP},\\quad R = \\frac{TP}{TP+FN} \\qquad (3.1)$$",
        "$$F_1 = \\frac{2PR}{P+R},\\qquad \\text{mAP} = \\frac{1}{N}\\sum_{i=1}^{N} AP_i \\qquad (3.2)$$",
        "dengan $P$ presisi, $R$ *recall*, $N$ jumlah kelas, dan $AP_i$ luas kurva *precision–recall* kelas ke-$i$.",
    ])
    fill_b3(
        "3.4.3", [],
        comment="Tabel 3.3–3.6 diisi hasil aktual evaluasi offline 2026-12-15 (mAP@0.5 test 94,89%, val 96,00%) dan kualifikasi kamera nyata 2026-12-19 (499/500 = 99,80%).",
        add_lines=[
            "Berikut rekapitulasi ringkas pengujian langsung `yolo26n` (10 skenario, 500 *frame*, `--conf 0.55`). Rincian lengkap tiap skenario dan gambar tersaji pada Bab 4.",
            "Table: Tabel 3.3 Hasil pengujian akurasi deteksi per kelas (uji langsung 500 frame).",
            "| No | Kelas | Jumlah Frame | Benar | Salah | Catatan |",
            "|:-:|:--|:-:|:-:|:-:|:--|",
            "| 1 | `Elco_Benar` | 50 | 50 | 0 | 100%, 0 *flip* |",
            "| 2 | `Elco_Salah` (7 pose) | 350 | 350 | 0 | 100%, 0 *flip* |",
            "| 3 | `Bukan_Kapasitor` | 50 | 50 | 0 | 100% |",
            "| 4 | `Null` (sabuk kosong) | 50 | 49 | 1 | 1 *blip* 55,1% |",
            "| | **Total** | **500** | **499** | **1** | **99,80%** |",
            "Table: Tabel 3.4 Hasil pengujian mAP *offline* dan metrik keseluruhan.",
            "| Parameter | Nilai |",
            "|:--|:--|",
            "| `mAP@0.5` (*offline* `conf = 0,50`, `IoU = 0,50`) | 94,89 % (*test*) · 96,00 % (*val*) |",
            "| `mAP@0.5:0.95` (*offline* `conf = 0,50`, `IoU = 0,50`) | 88,78 % (*test*) · 88,50 % (*val*) |",
            "| Akurasi langsung (500 *frame*, 10 skenario) | 99,80% (499/500) |",
            "| Re-kualifikasi 8 pose (ortogonal + diagonal) | 8/8 (100%) |",
            "| Latensi `CUDA Graph` FP32 | 10,30 ms (5,49× vs *eager*) |",
            "Table: Tabel 3.5 Hasil uji *throughput* sistem *real-time* (300 *frame* *soak test*).",
            "| Parameter | Hasil |",
            "|:--|:--|",
            "| *Throughput* *end-to-end* | 28,86 FPS (target ≥ 25 FPS) |",
            "| Paket USB hilang | 0 |",
            "| Paket 18 *byte* CRC16 valid (pengemasan) | 300/300 |",
            "Table: Tabel 3.6 *Confusion matrix* empat kelas uji langsung 500 *frame*.",
            "| Aktual \\ Prediksi | `Elco_Benar` | `Elco_Salah` | `Bukan_Kapasitor` | `Null` |",
            "|:--|:--:|:--:|:--:|:--:|",
            "| `Elco_Benar` | 50 | 0 | 0 | 0 |",
            "| `Elco_Salah` | 0 | 350 | 0 | 0 |",
            "| `Bukan_Kapasitor` | 0 | 0 | 50 | 0 |",
            "| `Null` | 0 | 0 | 1 | 49 |",
        ],
    )

    # 3.5 Perancangan Elektrikal dan Mekanikal
    fill_b3("3.5 ", [], comment="Gambar 3.7 lama (desain awal Nucleo/servo) dihapus karena digantikan Gambar 3.8 (elektrikal SKR) dan Gambar 3.10 (CAD redesain 36T:36T).", add_lines=["Perancangan elektrikal dan mekanikal diperbarui sepenuhnya mengikuti perangkat keras desain final: papan BIGTREETECH SKR Octopus Pro V1.1 (STM32H723ZET6), tiga driver TMC2240 (SPI1), dua encoder AS5600 (`I2C1` dan `I2C4`), serta struktur *T-gantry* redesain 16 bagian cetak PLA+ dengan sumbu R NEMA 11 rasio 1:1 (36T:36T)."])
    b.stats["figures_removed"] += 1
    fill_b3("3.5.1", ["3.4.1", "3.4.2", "3.4.3", "3.4.4", "3.4.5"], swap_fig=("figures/g3_3_electrical.png", "Gambar 3.8 Diagram elektrikal sistem SKR Octopus Pro V1.1 (STM32H723ZET6, TMC2240, AS5600, relai PLC 24 V).", 10.0), comment="Gambar 3.8 diperbarui & Gambar 3.9 lama dihapus; seluruh 6 tabel pin (Tabel 3.7–3.12) diperbarui dari STM32F446RE/SPI2/I2C3 ke STM32H723ZET6/SPI1/I2C4.")
    b.stats["figures_removed"] += 1
    # Replace old Gambar 3.10-3.15 in-place with CAD kinematics + 5 FEA/RTT-verified sizing plots; remove obsolete 3.16 (servo)!
    sl_352 = get_slot("3.5.2")
    b.stats["figures_removed"] += 1  # Gambar 3.16 (servo) removed
    lines_352 = []
    for k in ("3.5.1", "3.5.2", "3.5.3", "3.5.4", "3.5.5"):
        lines_352.extend(secs["bab3"].get(k, []))
    elems_352 = b.render_lines(lines_352, tier=1, orig_pool=collect_orig_text_pool(sl_352), skip_images=False, img_tier=1)
    # All 6 images rendered inside 3.5.2 replace legacy Gambar 3.10-3.15 in-place
    b.stats["figures_swapped"] += 6
    b.stats["figures_added"] -= 6
    for el in sl_352["content"]:
        if el.getparent() is not None:
            el.getparent().remove(el)
    insert_after(sl_352["el"], elems_352)
    comments.attach(sl_352["el"], "Gambar mekanikal & grafik justifikasi Bab 3 (6 gambar) diperbarui in-place: render CAD kinematika 3-sumbu (rakitan CAD desain final) + 5 grafik analitik terverifikasi (defleksi boom V-slot 2020 FEA CalculiX C3D10, rasio step–encoder M=128 & RTT Fase A2, pemetaan posisi Z/X + LUT, kurva torsi T8×8 + self-locking Fase A6, dan margin torsi NEMA 17 + RTT Fase A3), menggantikan 5 grafik proposal lama yang bertentangan; Gambar 3.16 (Rotasi Servo) dihapus karena digantikan NEMA 11 36T:36T.")

    # 3.6 Perancangan Sistem Pergerakan Manipulator XZ
    fill_b3("3.6 ", ["3.6.1"], comment="Gambar 3.17 diganti diagram FSM xz_firmware; Gambar 3.18–3.20 lama dihapus karena telah disatukan dalam FSM sekuens PICK.")
    fill_b3("3.6.1", ["3.6.2"], swap_fig=("figures/g3_4_fsm.png", "Gambar 3.17 Diagram keadaan (FSM) sekuens PICK pada xz_firmware dan status saluran Ready (PB11 / HE3− → X3).", 10.0))
    fill_b3("3.6.2", ["3.6.3"])
    fill_b3(
        "3.6.3",
        ["3.6.4"],
        swap_fig=(
            "figures/g3_16_plc_ladder_sequence.png",
            "Gambar 3.16 Diagram blok sekuens ladder 17-rung PLC Panasonic FP0H-C32T (continuous feed, interlock M_VacSeen, dan sortasi Silinder A/B).",
            10.0,
        ),
        comment="Ditambahkan diagram blok logika sekuens ladder 17-rung PLC Panasonic FP0H-C32T (Gambar 3.16) menggantikan uraian tekstual panjang.",
    )
    fill_b3("3.6.4", [], add_lines=["Reorientasi dilakukan sumbu R (motor *stepper* NEMA 11, rasio roda gigi lurus 36T:36T = 1:1, *open-loop* 71,11 µlangkah/°) secara kontinu pada rentang ±180°, menggantikan rancangan awal *servo* mikro PWM. Setelah penempatan pada bin PASS/REJECT, sumbu R di-*unwind* ke posisi nol pada `RETURN_STANDBY` agar selang vakum tidak terpuntir."])
    b.stats["figures_removed"] += 3  # Gambar 3.18-3.20 unified into 3.17

    # 3.7 Pengujian Elektrikal dan Mekanikal
    fill_b3("3.7 ", ["3.7.2"])
    fill_b3("3.7.1", ["3.7.3"])
    fill_b3("3.7.2", [], add_lines=["Pengujian kehilangan daya dilakukan melalui pemutusan arus koil (`HOLD` `CS_ACTUAL = 15` 5 detik → `OFF` `CS_ACTUAL = 0` 5 detik) pada rakitan aktual serta rencana pengujian beban 2 kg selama 30 detik (kriteria pergeseran Z ≤ 0,5 mm, acuan konseptual ISO 10218-1 [32], status `[TBD]`)."])
    fill_b3("3.7.3", [], add_lines=["*Homing* tanpa sensor StallGuard4 diuji pada tiga siklus dua ujung berturut-turut (Z `MAX→MIN` 12 mm/s, 600 mA; X `MIN→MAX` 60 mm/s, 500 mA) dengan perekaman SEGGER RTT kanal 1 (500 Hz) dan kalibrasi otomatis rasio *encoder*."])
    fill_b3("3.7.4", ["3.7.4", "3.7.5"])

    # 3.8 Pengujian Akuisisi Dataset dan Sistem Terintegrasi
    fill_b3("3.8 ", [], rename_to="3.8 Pengujian Akuisisi Dataset dan Sistem Terintegrasi")
    fill_b3("3.8.1", ["3.8.1"])
    fill_b3("3.8.2", ["3.7.6"], add_lines=["Status pelaksanaan: audit per-sesi `AQ-01` (`[TBD]` — dievaluasi terpisah dari *dataset* asli)."])
    fill_b3("3.8.3", [], add_lines=["Pemeriksaan kelengkapan metadata CSV dan format penamaan *file* (`AQ-02`) berstatus `[TBD]` dan harus diisi langsung dari *dataset* asli, bukan diperkirakan."])
    fill_b3("3.8.4", [], add_lines=["Verifikasi proporsi 80/10/10 dan pemisahan sesi (*data leakage* = 0%, `AQ-03`) berstatus `[TBD]`."])
    fill_b3("3.8.5", [], add_lines=[
        "Table: Tabel 3.17 Ringkasan pengujian komunikasi data antarperangkat (`INT-01`).",
        "| Jalur Komunikasi | Data / Perintah | Hasil Codec / Uji Meja | Status Tautan Langsung |",
        "|:--|:--|:--|:--|",
        "| PC → STM32 (`USART2`, 115200 8N1) | Paket 18 *byte* CRC16 (`PICK`/`STATUS`/`ABORT`/`HOME`) | 1.000/1.000 valid; 500/500 korup ditolak; 11,3 µs | `[TBD]` (`INT-01`) |",
        "| STM32 ↔ PLC Panasonic FP0H-C32T | Diskret 24 V (`PA0`/`PA3`/`PB0`/`PB11`→`X0`/`X4`/`X2`/`X3`, `Y004`→`PG11`) | Logika ladder 17 rung + `M_VacSeen` & simulasi SIL terverifikasi (6/6 skenario) | `[TBD]` (`INT-01`) |",
    ])
    fill_b3("3.8.6", [], add_lines=["Pengujian alur terintegrasi (`INT-02`: deteksi → konveyor berhenti → *pick-and-place* → konveyor jalan kembali) berstatus `[TBD]` sampai kualifikasi fisik Tahap 4 selesai. Hasil pengujian subsistem penglihatan langsung (499/500) disajikan pada Bab 4."])
    fill_b3("3.8.7", [], add_lines=["Pengujian waktu siklus terintegrasi (`INT-03`, target ≤ 2,5 detik) berstatus `[TBD]`. Sebagai pembanding, siklus gerak tiga sumbu tersimulasi tanpa penglihatan/PLC/vakum membutuhkan rata-rata 14,98 detik (Bab 4)."])
    fill_b3("3.8.8", ["3.8.2", "3.8.3"], add_lines=["Log kegagalan, remediasi, dan uji ulang aktual (air-gap AS5600 X, LUT Z pasca-rakit, pose diagonal YOLO26n, *flip* polaritas 180° ROI vertikal ketat, dan *blip* sabuk kosong) dirangkum lengkap pada Bab 4."])

    # -----------------------------------------------------------------------
    # BAB 4: Replace "Bab 4. Jadwal Pelaksanaan" with "Bab 4. Hasil dan Pembahasan"
    #        ZERO Heading2 / Heading3 subheadings! Bold lead-ins only!
    # -----------------------------------------------------------------------
    sl_b4 = get_slot("Bab 4.")
    replace_heading_text(sl_b4["el"], "Bab 4. Hasil dan Pembahasan", highlight_mode, "cyan")
    comments.attach(sl_b4["el"], "Menggantikan 'Bab 4. Jadwal Pelaksanaan' pada proposal awal menjadi 'Bab 4. Hasil dan Pembahasan' sesuai templat F-VI (tanpa menambah subbab Heading2/Heading3; menggunakan judul paragraf tebal).")

    b4_elems = []
    b4_sec = secs["bab4"]
    b4_groups = [
        ("Hasil Kualifikasi Sistem Machine Vision (2026-12-19)", ["4.1", "4.1.1", "4.1.2", "4.1.3", "4.1.4", "4.1.5", "4.1.6", "4.1.7", "4.1.8"]),
        ("Hasil Kalibrasi Encoder AS5600, LUT Flash, dan Konkurensi I²C (2026-12-08)", ["4.2", "4.2.1", "4.2.2", "4.2.3", "4.2.4"]),
        ("Hasil Diagnostik Gerak dan Termal Berbasis SEGGER RTT (2026-12-08 dan 2026-12-10)", ["4.3", "4.3.1", "4.3.2", "4.3.3", "4.3.4", "4.3.5", "4.3.6"]),
        ("Hasil Redesain CAD dan Studi FEA Prior vs. After (2026-12-21)", ["4.4", "4.4.1", "4.4.2", "4.4.3", "4.4.4"]),
        ("Simulasi Software-in-the-Loop (SIL)", ["4.5"]),
        ("[TBD] Pengujian Ulang Rakitan Redesain dan Integrasi Live End-to-End", ["4.6", "4.6.1", "4.6.2", "4.6.3", "4.6.4", "4.6.5", "4.6.6", "4.6.7"]),
        ("Rekapitulasi Status terhadap Target Perancangan", ["4.7"]),
    ]
    # Intro preamble of Bab 4
    b4_elems.extend(b.render_lines(b4_sec.get("BAB IV HASIL DAN PEMBAHASAN", []), tier=2, include_gambar4=True))
    for grp_title, grp_keys in b4_groups:
        b4_elems.append(b.make_bold_lead(grp_title, tier=2)._p)
        lines = []
        for k in grp_keys:
            lines.extend(b4_sec.get(k, []))
        b4_elems.extend(b.render_lines(lines, tier=2, include_gambar4=True))
    clear_and_fill_slot(sl_b4, b4_elems)

    # -----------------------------------------------------------------------
    # BAB 5: Insert "Bab 5. Kesimpulan dan Saran" right before Daftar Pustaka
    #        ZERO Heading2 / Heading3 subheadings! Bold lead-ins only!
    # -----------------------------------------------------------------------
    sl_dp = get_slot("Daftar Pustaka")
    h5 = doc.add_paragraph(style="Heading 1")
    h5.paragraph_format.page_break_before = True
    h5.paragraph_format.keep_with_next = True
    pPr5 = h5._p.get_or_add_pPr()
    _ppr_insert_ordered(pPr5, parse_xml(f'<w:numPr {nsdecls("w")}><w:numId w:val="0"/></w:numPr>'))
    if highlight_mode:
        style_paragraph_box(h5._p, HL_NEW_HDR, HL_NEW_BORDER)
    _emit_run(h5, "Bab 5. Kesimpulan dan Saran", None, False, False, None)
    comments.attach(h5._p, "Bab baru sesuai templat F-VI (tanpa subbab Heading2/Heading3): Kesimpulan menjawab 5 rumusan masalah secara jujur + status [TBD], dan 9 Saran prioritas.")

    b5_elems = [h5._p]
    b5_elems.append(b.make_bold_lead("Kesimpulan", tier=2)._p)
    b5_elems.extend(b.render_lines(secs["bab5"].get("5.1", []), tier=2))
    b5_elems.append(b.make_bold_lead("Saran", tier=2)._p)
    b5_elems.extend(b.render_lines(secs["bab5"].get("5.2", []), tier=2))
    for el in b5_elems:
        sl_dp["el"].addprevious(el)

    # -----------------------------------------------------------------------
    # DAFTAR PUSTAKA (update [1]-[23] in-place, add [24]-[62])
    # -----------------------------------------------------------------------
    orig_dp_pool = collect_orig_text_pool(sl_dp)
    dp_lines = [ln.strip() for ln in secs["bab5"].get("DAFTAR PUSTAKA", []) if re.match(r"^\[\d+\]", ln.strip())]
    dp_elems = []
    for ln in dp_lines:
        m_n = re.match(r"^\[(\d+)\]", ln)
        ref_n = int(m_n.group(1)) if m_n else 999
        r_tier = 2 if ref_n >= 24 else 1
        p_ref = b.make_paragraph(
            ln, tier=r_tier, orig_pool=orig_dp_pool, base_pt=8.5,
            indent_cm=-0.70, left_indent_cm=0.70, space_after=2.0,
            style_name="Bibliography",
        )
        dp_elems.append(p_ref._p)
        b.stats["refs"] += 1
    clear_and_fill_slot(sl_dp, dp_elems)
    comments.attach(sl_dp["el"], "Daftar Pustaka diperbarui dari 23 menjadi 62 referensi terverifikasi (audit sitasi selesai; [10] tanggal 'Dec. 2026' yang belum terkonfirmasi dihapus; [24]–[62] ditambahkan).")

    # -----------------------------------------------------------------------
    # BIODATA (copied layout from Raw Template F-VI) right before Lampiran
    # -----------------------------------------------------------------------
    sl_lamp = get_slot("Lampiran")
    hb = doc.add_paragraph(style="Heading 1")
    hb.paragraph_format.page_break_before = True
    hb.paragraph_format.keep_with_next = True
    _ppr_insert_ordered(hb._p.get_or_add_pPr(), parse_xml(f'<w:numPr {nsdecls("w")}><w:numId w:val="0"/></w:numPr>'))
    if highlight_mode:
        style_paragraph_box(hb._p, HL_NEW_HDR, HL_NEW_BORDER)
    _emit_run(hb, "Biodata", None, False, False, None)
    comments.attach(hb._p, "Ditambahkan sesuai bagian Biodata pada templat resmi F-VI untuk ketiga anggota tim.")
    bio_elems = [hb._p] + build_biodata_section(doc, b)
    for el in bio_elems:
        sl_lamp["el"].addprevious(el)

    refresh_seq_cached_numbers(body)
    doc.save(str(out_path))
    patch_docx_zip(out_path, comments)
    b.stats["comments"] = comments.count
    return b.stats


def main() -> None:
    texts = [p.read_text(encoding="utf-8") for p in CHAPTER_FILES.values()]
    build_omml_cache(texts)
    print(f"Compiled {len(OMML_CACHE)} native Word OMML equations via pandoc")

    secs = {k: parse_md_sections(p) for k, p in CHAPTER_FILES.items()}

    clean_stats = build_variant(OUT_CLEAN_DOCX, secs, highlight_mode=False)
    print(f"CLEAN:       {OUT_CLEAN_DOCX} ({OUT_CLEAN_DOCX.stat().st_size / 1e6:.2f} MB) | {clean_stats}")
    try:
        shutil.copy2(OUT_CLEAN_DOCX, OUT_V2_DOCX)
        print(f"V2 SYNCED:   {OUT_V2_DOCX}")
    except OSError as exc:
        print(f"V2 SKIPPED (file open/locked): {OUT_V2_DOCX} ({exc})")

    hl_stats = build_variant(OUT_HL_DOCX, secs, highlight_mode=True)
    print(f"HIGHLIGHTED: {OUT_HL_DOCX} ({OUT_HL_DOCX.stat().st_size / 1e6:.2f} MB) | {hl_stats}")


if __name__ == "__main__":
    main()
