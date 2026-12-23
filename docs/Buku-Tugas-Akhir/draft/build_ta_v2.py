"""Build docs/Buku-Tugas-Akhir/draft/TA-2026-v2.docx by cloning TA-2026.docx 1:1.

Preserves Polibatam A5 (14.8 x 21.0 cm) page geometry, margins, cover page,
Lembar Pengesahan, Roman/Arabic section breaks, headers/footers, TOC/TOF/LOT
fields, and native Word styles while replacing Abstrak/Abstract and BAB I-V +
Daftar Pustaka from the verified Markdown drafts.
"""

from __future__ import annotations

import copy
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
DRAFT_DIR = REPO_ROOT / "docs" / "Buku-Tugas-Akhir" / "draft"
ORIG_DOCX = REPO_ROOT / "docs" / "Buku-Tugas-Akhir" / "TA-2026.docx"
OUT_DOCX = DRAFT_DIR / "TA-2026-v2.docx"

# Polibatam A5 printable width: 14.8 - (2.5 + 1.8) = 10.5 cm
TEXT_WIDTH_CM = 10.4
MAX_IMG_WIDTH_CM = 10.0
MAX_IMG_HEIGHT_CM = 12.2

CHAPTER_FILES = [
    DRAFT_DIR / "bab1_pendahuluan.md",
    DRAFT_DIR / "bab2_tinjauan_pustaka.md",
    DRAFT_DIR / "bab3_metodologi.md",
    DRAFT_DIR / "bab4_hasil_pembahasan.md",
    DRAFT_DIR / "bab5_kesimpulan_daftar_pustaka.md",
]

# LaTeX symbol replacements for clean readable A5 math text
LATEX_SUBS = [
    (r"\times", "×"),
    (r"\cdot", "·"),
    (r"\pm", "±"),
    (r"\leq", "≤"),
    (r"\le", "≤"),
    (r"\geq", "≥"),
    (r"\ge", "≥"),
    (r"\approx", "≈"),
    (r"\neq", "≠"),
    (r"\rightarrow", "→"),
    (r"\to", "→"),
    (r"\leftrightarrow", "↔"),
    (r"\degree", "°"),
    (r"^\circ", "°"),
    (r"\circ", "°"),
    (r"\mu", "µ"),
    (r"\sigma", "σ"),
    (r"\theta", "θ"),
    (r"\Delta", "Δ"),
    (r"\delta", "δ"),
    (r"\omega", "ω"),
    (r"\alpha", "α"),
    (r"\beta", "β"),
    (r"\gamma", "γ"),
    (r"\eta", "η"),
    (r"\nu", "ν"),
    (r"\rho", "ρ"),
    (r"\pi", "π"),
    (r"\tau", "τ"),
    (r"\phi", "φ"),
    (r"\sum", "Σ"),
    (r"\sqrt", "√"),
    (r"\infty", "∞"),
    (r"\,", " "),
    (r"\;", " "),
    (r"\qquad", "   "),
    (r"\quad", "  "),
    (r"\left", ""),
    (r"\right", ""),
    (r"\bigl", ""),
    (r"\bigr", ""),
    (r"\Bigl", ""),
    (r"\Bigr", ""),
    (r"\big", ""),
    (r"\Big", ""),
    (r"\cdot", "·"),
    (r"\dots", "…"),
    (r"\ldots", "…"),
    (r"\in", "∈"),
    (r"\approx", "≈"),
    (r"\equiv", "≡"),
    (r"\bar", ""),
    (r"\hat", ""),
    (r"\vec", ""),
    (r"\!", ""),
]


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
    """Convert inline/display LaTeX snippets to clean readable Unicode text."""
    s = expr.strip()
    # Unwrap \text{...}, \mathrm{...}, \mathbf{...}, \operatorname{...}
    for _ in range(3):
        for cmd in ("text", "mathrm", "mathbf", "mathit", "operatorname", "textbf", "underline"):
            s = re.sub(rf"\\{cmd}\{{([^{{}}]*)\}}", r"\1", s)
    s = _replace_fracs(s)
    # Replace \sqrt{x} -> √(x)
    s = re.sub(r"\\sqrt\{([^{}]+)\}", r"√(\1)", s)
    for old, new in LATEX_SUBS:
        s = s.replace(old, new)
    # Strip any residual backslash command prefix while keeping name (e.g., \sin -> sin)
    s = re.sub(r"\\([a-zA-Z]+)", r"\1", s)
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
OMML_CACHE: dict[str, etree._Element] = {}


def strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def split_equation_number(expr: str) -> tuple[str, str]:
    """Separate trailing \\tag{X.Y} or \\qquad \\text{(X.Y)} from display math body."""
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
    """Compile all unique LaTeX equations in one pandoc pass to native Word <m:oMath> XML."""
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

    md_lines = []
    for idx, expr in enumerate(unique_exprs):
        one_line = " ".join(expr.splitlines()).strip()
        md_lines.append(f"EQMARKER{idx} ${one_line}$")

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
    """Clone cached <m:oMath> and stamp Cambria Math size to match A5 Polibatam typography."""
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


def add_inline_runs(paragraph, text: str, base_pt: float | None = None, force_bold: bool = False) -> None:
    """Render Markdown bold, italic, inline code, native OMML inline math, and links."""
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    math_pt = base_pt if base_pt is not None else 9.0

    token_re = re.compile(r"((?<!\$)\$(?!\$)[^$\n]+?(?<!\$)\$(?!\$)|\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`\n]+`)")
    pos = 0
    for m in token_re.finditer(text):
        if m.start() > pos:
            r = paragraph.add_run(text[pos : m.start()])
            if base_pt:
                r.font.size = Pt(base_pt)
            if force_bold:
                r.bold = True
        tok = m.group(0)
        if tok.startswith("$") and tok.endswith("$"):
            expr = tok[1:-1].strip()
            omath = clone_omath(expr, font_pt=math_pt)
            if omath is not None:
                paragraph._p.append(omath)
            else:
                r = paragraph.add_run(clean_latex_expr(expr))
                r.italic = True
                if base_pt:
                    r.font.size = Pt(base_pt)
        elif tok.startswith("**") and tok.endswith("**"):
            r = paragraph.add_run(tok[2:-2])
            r.bold = True
            if base_pt:
                r.font.size = Pt(base_pt)
        elif tok.startswith("*") and tok.endswith("*"):
            r = paragraph.add_run(tok[1:-1])
            r.italic = True
            if force_bold:
                r.bold = True
            if base_pt:
                r.font.size = Pt(base_pt)
        elif tok.startswith("`") and tok.endswith("`"):
            r = paragraph.add_run(tok[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt((base_pt - 0.5) if base_pt else 8.0)
            if force_bold:
                r.bold = True
        pos = m.end()
    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        if base_pt:
            r.font.size = Pt(base_pt)
        if force_bold:
            r.bold = True


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top: int = 45, bottom: int = 45, left: int = 65, right: int = 65) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color: str = "666666", sz: str = "4") -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="CCCCCC"/>'
        f'  <w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="CCCCCC"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def compute_col_widths_cm(rows: list[list[str]], total_cm: float = TEXT_WIDTH_CM) -> list[float]:
    """Compute content-proportional column widths that fit strictly inside A5."""
    ncols = max(len(r) for r in rows)
    scores = []
    for c in range(ncols):
        lengths = []
        for r_idx, r in enumerate(rows):
            cell = r[c] if c < len(r) else ""
            # Strip markdown markers for width estimation
            plain = re.sub(r"[*`$]", "", cell).strip()
            w = len(plain)
            if r_idx == 0:
                w = max(w, 4)
            lengths.append(w)
        # Blend 75th percentile and header length so one outlier doesn't crush other cols
        lengths.sort()
        p75 = lengths[int(0.75 * (len(lengths) - 1))]
        hdr = lengths[0]
        score = max(p75, hdr * 0.9, 3.0)
        # Very short index columns (No, #, ID) stay compact
        if max(lengths) <= 4:
            score = 2.5
        scores.append(score**0.72)

    s_sum = sum(scores) or 1.0
    raw = [total_cm * (sc / s_sum) for sc in scores]
    # Enforce sensible minimum width per column
    min_w = 0.65 if ncols >= 6 else 0.85
    widths = [max(w, min_w) for w in raw]
    # Rescale back to exact total_cm
    scale = total_cm / sum(widths)
    return [w * scale for w in widths]


def add_styled_table(doc: Document, rows: list[list[str]]) -> None:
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
    set_table_borders(table)

    # Set explicit tblLayout fixed + total width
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
                set_cell_shading(cell, "E6EEF6")
            elif r_idx % 2 == 0:
                set_cell_shading(cell, "F9FBFD")

            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.left_indent = Cm(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            add_inline_runs(p, cell_text.strip(), base_pt=cell_pt, force_bold=(r_idx == 0))

    # Small spacer after table
    sp = doc.add_paragraph()
    sp.paragraph_format.first_line_indent = Cm(0)
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_figure(doc: Document, img_path: Path, caption: str) -> None:
    if not img_path.exists():
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.add_run(f"[Gambar tidak ditemukan: {img_path.name}]").italic = True
        return

    with Image.open(img_path) as im:
        w_px, h_px = im.size
    aspect = h_px / max(w_px, 1)
    width_cm = MAX_IMG_WIDTH_CM
    height_cm = width_cm * aspect
    if height_cm > MAX_IMG_HEIGHT_CM:
        height_cm = MAX_IMG_HEIGHT_CM
        width_cm = height_cm / aspect

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.first_line_indent = Cm(0)
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Cm(width_cm))

    if caption:
        add_seq_caption(doc, "Gambar", caption, keep_next=False)


def add_seq_caption(doc: Document, label: str, caption_text: str, keep_next: bool) -> None:
    """Emit TA-2026.docx-exact per-chapter SEQ caption (`Gambar 3. {SEQ Gambar_3. \\* ARABIC}`).

    Matches the exact `TOC \\h \\z \\c "Gambar X."` / `Tabel X.` field filters in
    TA-2026.docx so Ctrl+A -> F9 auto-populates Daftar Gambar & Daftar Tabel
    without flattening chapter-scoped numbering.
    """
    p = doc.add_paragraph(style="Caption")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(6 if keep_next else 2)
    p.paragraph_format.space_after = Pt(2 if keep_next else 6)
    p.paragraph_format.keep_with_next = keep_next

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

    fld_begin = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instr = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> SEQ {seq_name} \\* ARABIC </w:instrText>')
    fld_sep = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    fld_end = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')

    r1 = p.add_run()
    r1._r.append(fld_begin)
    r2 = p.add_run()
    r2._r.append(instr)
    r3 = p.add_run()
    r3._r.append(fld_sep)
    r_num = p.add_run(item_num)
    r_num.bold = True
    r_num.font.size = Pt(8.5)
    r4 = p.add_run()
    r4._r.append(fld_end)

    if rest:
        r_sp = p.add_run(" ")
        r_sp.font.size = Pt(8.5)
        add_inline_runs(p, rest, base_pt=8.5, force_bold=keep_next)


def add_code_block(doc: Document, code_lines: list[str]) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.rows[0].cells[0]
    cell.width = Cm(TEXT_WIDTH_CM)
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))
    set_cell_shading(cell, "F5F7FA")
    set_cell_margins(cell, top=55, bottom=55, left=80, right=80)
    set_table_borders(tbl, color="CBD5E1", sz="4")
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
    sp.paragraph_format.space_after = Pt(4)


def add_equation(doc: Document, expr: str) -> None:
    """Insert a native MS Word OMML display equation with right-aligned (X.Y) number."""
    body_expr, eq_num = split_equation_number(expr)
    omath = clone_omath(body_expr, font_pt=9.0)

    if eq_num:
        # Borderless 2-column A5 equation table: [centered OMML | right-aligned (X.Y)]
        tbl = doc.add_table(rows=1, cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        tblPr = tbl._tbl.tblPr
        tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
        tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{int(TEXT_WIDTH_CM * 567)}" w:type="dxa"/>'))
        tblPr.append(
            parse_xml(
                f'<w:tblBorders {nsdecls("w")}>'
                f'  <w:top w:val="none"/><w:bottom w:val="none"/>'
                f'  <w:left w:val="none"/><w:right w:val="none"/>'
                f'  <w:insideH w:val="none"/><w:insideV w:val="none"/>'
                f"</w:tblBorders>"
            )
        )
        tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

        eq_w, num_w = TEXT_WIDTH_CM - 1.25, 1.25
        c_eq, c_num = tbl.rows[0].cells[0], tbl.rows[0].cells[1]
        for cell, w_cm in ((c_eq, eq_w), (c_num, num_w)):
            cell.width = Cm(w_cm)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(w_cm * 567)}" w:type="dxa"/>'))
            set_cell_margins(cell, top=30, bottom=30, left=20, right=20)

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
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.0
    if omath is not None:
        omath_para = etree.Element(f"{{{OMML_NS}}}oMathPara")
        omath_para.append(omath)
        p._p.append(omath_para)
    else:
        r = p.add_run(clean_latex_expr(body_expr))
        r.italic = True
        r.font.size = Pt(9.0)


def parse_md_table(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = []
    i = start
    while i < len(lines):
        ln = lines[i].strip()
        if not ln.startswith("|"):
            break
        parts = [c.strip() for c in ln.strip("|").split("|")]
        # Skip separator row |---|---| or |:-:|---|
        if all(re.fullmatch(r":?-{1,}:?", c.replace(" ", "")) for c in parts if c):
            i += 1
            continue
        rows.append(parts)
        i += 1
    return rows, i


def clean_chapter_h1(title: str) -> tuple[str, bool]:
    """Strip 'BAB X ' prefix because TA-2026.docx Heading1 auto-numbers chapters.

    Returns (clean_title, disable_numbering).
    """
    t = title.strip()
    m = re.match(r"^BAB\s+[IVX0-9]+\s*[:.\-]?\s*(.+)$", t, flags=re.IGNORECASE)
    if m:
        # Title-case cleanly (matching 'Pendahuluan', 'Tinjauan Pustaka', etc.)
        inner = m.group(1).strip()
        if inner.isupper():
            inner = inner.title()
            for small in ("Dan", "Untuk", "Pada", "Di", "Ke", "Dari", "Yang", "Dengan", "Dalam"):
                inner = re.sub(rf"\b{small}\b", small.lower(), inner)
        return inner, False
    if "DAFTAR PUSTAKA" in t.upper():
        return "Daftar Pustaka", True
    return t, True


def extract_front_abstracts(bab1_text: str) -> tuple[str, str, str, str, str]:
    """Extract updated Abstrak, Kata Kunci, Abstract, Keywords, and BAB I onward."""
    text = strip_html_comments(bab1_text)
    # Find BAB I start
    m_bab1 = re.search(r"^#\s+BAB\s+I\b.*$", text, flags=re.MULTILINE | re.IGNORECASE)
    body_from_bab1 = text[m_bab1.start() :] if m_bab1 else text
    front = text[: m_bab1.start()] if m_bab1 else ""

    def grab_section(src: str, header: str) -> tuple[str, str]:
        m = re.search(rf"^#+\s+{header}\s*$(.*?)(?=^#+\s+|\Z)", src, flags=re.MULTILINE | re.DOTALL | re.IGNORECASE)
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


def render_markdown_into_doc(doc: Document, md_text: str, base_dir: Path) -> None:
    text = strip_html_comments(md_text)
    lines = text.splitlines()
    i = 0
    in_daftar_pustaka = False

    while i < len(lines):
        raw = lines[i]
        s = raw.strip()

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
            add_code_block(doc, code_lines)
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
            add_equation(doc, " ".join(eq_lines))
            continue

        # Headings
        if s.startswith("# "):
            title, disable_num = clean_chapter_h1(s[2:])
            in_daftar_pustaka = title.lower() == "daftar pustaka"
            p = doc.add_paragraph(style="Heading 1")
            p.paragraph_format.page_break_before = True
            p.paragraph_format.keep_with_next = True
            if disable_num:
                # Suppress automatic BAB numbering for Daftar Pustaka
                pPr = p._p.get_or_add_pPr()
                pPr.append(parse_xml(f'<w:numPr {nsdecls("w")}><w:numId w:val="0"/></w:numPr>'))
            p.add_run(title)
            i += 1
            continue

        if s.startswith("## "):
            p = doc.add_paragraph(style="Heading 2")
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Cm(0)
            add_inline_runs(p, s[3:].strip())
            i += 1
            continue

        if s.startswith("### "):
            p = doc.add_paragraph(style="Heading 3")
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Cm(0)
            add_inline_runs(p, s[4:].strip())
            i += 1
            continue

        if s.startswith("#### "):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            add_inline_runs(p, s[5:].strip(), base_pt=9.0, force_bold=True)
            i += 1
            continue

        # Markdown image ![alt](path) with optional Pandoc {width=...} attribute
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)(?:\{[^}]*\})?$", s)
        if m_img:
            alt, rel = m_img.group(1).strip(), m_img.group(2).strip()
            # Check if next non-empty line is an explicit *Gambar X.Y ...* caption
            cap = alt
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and re.match(r"^\*?\*?Gambar\s+\d", lines[j].strip(), flags=re.IGNORECASE):
                cap = re.sub(r"^\*+|\*+$", "", lines[j].strip()).strip()
                i = j + 1
            else:
                i += 1
            add_figure(doc, (base_dir / rel).resolve(), cap)
            continue

        # Markdown table
        if s.startswith("|"):
            rows, next_i = parse_md_table(lines, i)
            add_styled_table(doc, rows)
            i = next_i
            continue

        # Table caption line: Pandoc `Table: Tabel X.Y ...`, bold/italic `**Tabel X.Y ...**`, or plain `Tabel X.Y` before a | table
        s_tbl = re.sub(r"^Table:\s*", "", s, flags=re.IGNORECASE)
        is_explicit_tbl_cap = s.lower().startswith("table:") or bool(re.match(r"^(\*\*|\*)Tabel\s+\d+\.\d+", s_tbl, flags=re.IGNORECASE))
        if not is_explicit_tbl_cap and re.match(r"^Tabel\s+\d+\.\d+", s_tbl, flags=re.IGNORECASE):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            is_explicit_tbl_cap = j < len(lines) and lines[j].strip().startswith("|")
        if is_explicit_tbl_cap:
            cap_text = re.sub(r"^\*+|\*+$", "", s_tbl).strip()
            add_seq_caption(doc, "Tabel", cap_text, keep_next=True)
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
            add_inline_runs(p, " ".join(q_lines), base_pt=8.5)
            continue

        # Daftar Pustaka entry [1] ...
        if in_daftar_pustaka and re.match(r"^\[\d+\]", s):
            try:
                p = doc.add_paragraph(style="Bibliography")
            except KeyError:
                p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.7)
            p.paragraph_format.first_line_indent = Cm(-0.7)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.0
            add_inline_runs(p, s, base_pt=8.5)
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
            p.paragraph_format.left_indent = Cm(0.65)
            p.paragraph_format.first_line_indent = Cm(-0.40)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            if m_ul is not None:
                prefix = "•  "
                body = m_ul.group(1)
            else:
                assert m_ol is not None
                prefix = f"{m_ol.group(1)} "
                body = m_ol.group(2)
            add_inline_runs(p, prefix + body, base_pt=9.0)
            i += 1
            continue

        # Regular paragraph: merge consecutive non-special lines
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
                or (in_daftar_pustaka and re.match(r"^\[\d+\]", nxt))
            ):
                break
            para_lines.append(nxt)
            i += 1

        p = doc.add_paragraph()
        # Inherit Normal style (9 pt, justified, single-spaced) + Polibatam first-line indent
        p.paragraph_format.first_line_indent = Cm(0.75)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.0
        add_inline_runs(p, " ".join(para_lines))


def update_front_matter(doc: Document, abs_id: str, kw_id: str, abs_en: str, kw_en: str) -> None:
    """Update Cover title ('Proposal' -> 'Tugas Akhir') and Abstrak/Abstract in-place."""
    body = doc.element.body
    children = list(body)

    # Locate front matter indices before Heading1 'Pendahuluan'
    pend_idx = None
    abs_id_idx = None
    abs_en_idx = None
    di_idx = None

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

    # Update Cover & Lembar Pengesahan ("Proposal Tugas Akhir" split across runs inside txbxContent + year)
    for el in children[: (pend_idx or 100)]:
        for p_el in el.iter(qn("w:p")):
            full_txt = "".join(t.text or "" for t in p_el.iter(qn("w:t")))
            if "Proposal Tugas Akhir" in full_txt:
                for t in p_el.iter(qn("w:t")):
                    if not t.text:
                        continue
                    if "Proposal Tugas Akhir" in t.text:
                        t.text = t.text.replace("Proposal Tugas Akhir", "Tugas Akhir")
                    elif t.text.strip() == "Proposal":
                        t.text = ""
            if "20.. (tahun)" in full_txt:
                for t in p_el.iter(qn("w:t")):
                    if t.text and "20.. (tahun)" in t.text:
                        t.text = t.text.replace("20.. (tahun)", "2026")
        # Keep Daftar Gambar TOF fields for "Gambar 2." & "Gambar 3.", and clone a "Gambar 4." TOF field after "Gambar 3."
        for instr in list(el.iter(qn("w:instrText"))):
            if instr.text and '"Gambar 3."' in instr.text:
                p_g4 = copy.deepcopy(el)
                for instr4 in p_g4.iter(qn("w:instrText")):
                    if instr4.text and '"Gambar 3."' in instr4.text:
                        instr4.text = instr4.text.replace('"Gambar 3."', '"Gambar 4."')
                el.addnext(p_g4)
                break

    # Remove everything from Pendahuluan through just before final <w:sectPr>
    if pend_idx is None:
        raise RuntimeError("Could not locate Heading1 'Pendahuluan' in TA-2026.docx")

    to_remove = [el for el in children[pend_idx:] if el.tag != qn("w:sectPr")]
    for el in to_remove:
        body.remove(el)

    # Update Abstrak body text if found (replace paragraphs between Abstrak and Abstract)
    def replace_abstract_block(start_idx: int | None, end_idx: int | None, body_txt: str, kw_label: str, kw_txt: str):
        if start_idx is None or end_idx is None or not body_txt:
            return
        # Keep heading at start_idx, replace first non-empty paragraph after it, delete extra old body paras
        block = children[start_idx + 1 : end_idx]
        first_p = None
        for el in block:
            if el.tag == qn("w:p") and first_p is None:
                first_p = el
            else:
                if el.getparent() is body:
                    body.remove(el)
        if first_p is not None:
            # Clear old runs
            for r in list(first_p.findall(qn("w:r"))):
                first_p.remove(r)
            # Insert updated abstract run
            r_el = OxmlElement("w:r")
            t_el = OxmlElement("w:t")
            t_el.text = body_txt
            r_el.append(t_el)
            first_p.append(r_el)
            if kw_txt:
                p_kw = OxmlElement("w:p")
                pPr = OxmlElement("w:pPr")
                sp = OxmlElement("w:spacing")
                sp.set(qn("w:before"), "100")
                sp.set(qn("w:after"), "0")
                pPr.append(sp)
                p_kw.append(pPr)
                r1 = OxmlElement("w:r")
                rPr1 = OxmlElement("w:rPr")
                rPr1.append(OxmlElement("w:b"))
                r1.append(rPr1)
                t1 = OxmlElement("w:t")
                t1.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                t1.text = f"{kw_label}: "
                r1.append(t1)
                p_kw.append(r1)
                r2 = OxmlElement("w:r")
                t2 = OxmlElement("w:t")
                t2.text = kw_txt
                r2.append(t2)
                p_kw.append(r2)
                first_p.addnext(p_kw)

    replace_abstract_block(abs_id_idx, abs_en_idx, abs_id, "Kata Kunci", kw_id)
    replace_abstract_block(abs_en_idx, di_idx, abs_en, "Keywords", kw_en)


def main() -> None:
    chapter_texts = [p.read_text(encoding="utf-8") for p in CHAPTER_FILES]
    build_omml_cache(chapter_texts)
    print(f"Compiled {len(OMML_CACHE)} native Word OMML equations via pandoc")

    shutil.copy2(ORIG_DOCX, OUT_DOCX)
    doc = Document(str(OUT_DOCX))

    abs_id, kw_id, abs_en, kw_en, bab1_body = extract_front_abstracts(chapter_texts[0])
    update_front_matter(doc, abs_id, kw_id, abs_en, kw_en)

    # Render BAB I through BAB V + Daftar Pustaka cleanly onto cloned TA-2026.docx
    render_markdown_into_doc(doc, bab1_body, DRAFT_DIR)
    for chap_text in chapter_texts[1:]:
        render_markdown_into_doc(doc, chap_text, DRAFT_DIR)

    doc.save(str(OUT_DOCX))
    print(f"Built {OUT_DOCX} ({OUT_DOCX.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
