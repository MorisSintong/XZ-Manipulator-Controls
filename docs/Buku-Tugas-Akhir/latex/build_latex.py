"""Build Polibatam A5 LaTeX thesis chapters from docs/Buku-Tugas-Akhir/draft/*.md.

Generates modular .tex files under docs/Buku-Tugas-Akhir/latex/chapters/
for compilation with Tectonic (XeTeX / OpenType).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

LATEX_DIR = Path(__file__).resolve().parent
DRAFT_DIR = LATEX_DIR.parent / "draft"
CH_DIR = LATEX_DIR / "chapters"

# ---------------------------------------------------------------------------
# LaTeX Escaping & Inline Markdown -> LaTeX
# ---------------------------------------------------------------------------

LATEX_TEXT_MAP = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

UNICODE_MATH_TO_TEX = {
    "×": r"\times ",
    "±": r"\pm ",
    "≤": r"\le ",
    "≥": r"\ge ",
    "≠": r"\ne ",
    "≈": r"\approx ",
    "°": r"^\circ",
    "µ": r"\mu ",
    "μ": r"\mu ",
    "σ": r"\sigma ",
    "θ": r"\theta ",
    "φ": r"\varphi ",
    "Δ": r"\Delta ",
    "Ω": r"\Omega ",
    "η": r"\eta ",
    "π": r"\pi ",
    "→": r"\rightarrow ",
    "↔": r"\leftrightarrow ",
    "−": "-",
    "–": "-",
}

# Characters that XeTeX + Calibri handles natively in text mode,
# plus a few rare symbols we convert to math/LaTeX commands.
UNICODE_TEXT_MAP = {
    "→": r"\texorpdfstring{$\rightarrow$}{->}",
    "↔": r"\texorpdfstring{$\leftrightarrow$}{<->}",
    "≤": r"\texorpdfstring{$\le$}{<=}",
    "≥": r"\texorpdfstring{$\ge$}{>=}",
    "≪": r"\texorpdfstring{$\ll$}{<<}",
    "≫": r"\texorpdfstring{$\gg$}{>>}",
    "≠": r"\texorpdfstring{$\ne$}{!=}",
    "≈": r"\texorpdfstring{$\approx$}{~}",
    "±": r"\texorpdfstring{$\pm$}{+/-}",
    "×": r"\texorpdfstring{$\times$}{x}",
    "·": r"\texorpdfstring{$\cdot$}{.}",
    "µ": r"\texorpdfstring{$\mu$}{u}",
    "μ": r"\texorpdfstring{$\mu$}{u}",
    "Ω": r"\texorpdfstring{$\Omega$}{Ohm}",
    "Δ": r"\texorpdfstring{$\Delta$}{Delta}",
    "σ": r"\texorpdfstring{$\sigma$}{sigma}",
    "θ": r"\texorpdfstring{$\theta$}{theta}",
    "φ": r"\texorpdfstring{$\varphi$}{phi}",
    "η": r"\texorpdfstring{$\eta$}{eta}",
    "π": r"\texorpdfstring{$\pi$}{pi}",
    "−": r"\texorpdfstring{$-$}{-}",
    "²": r"\texorpdfstring{\textsuperscript{2}}{2}",
    "³": r"\texorpdfstring{\textsuperscript{3}}{3}",
    "¹": r"\texorpdfstring{\textsuperscript{1}}{1}",
    "⁰": r"\texorpdfstring{\textsuperscript{0}}{0}",
    "⁴": r"\texorpdfstring{\textsuperscript{4}}{4}",
    "⁻": r"\texorpdfstring{\textsuperscript{-}}{-}",
    "✓": r"\texorpdfstring{$\checkmark$}{[ok]}",
    "✗": r"\texorpdfstring{$\times$}{[x]}",
    "⚠": r"\textbf{[!]}",
}


def escape_tex_text(text: str) -> str:
    """Escape LaTeX special chars in plain text and normalize tricky Unicode."""
    out: list[str] = []
    for ch in text:
        if ch in LATEX_TEXT_MAP:
            out.append(LATEX_TEXT_MAP[ch])
        elif ch in UNICODE_TEXT_MAP:
            out.append(UNICODE_TEXT_MAP[ch])
        else:
            out.append(ch)
    return "".join(out)


def clean_math_expr(expr: str) -> str:
    """Sanitize a LaTeX math expression for XeTeX/unicode-math."""
    s = " ".join(expr.strip().split())
    for k, v in UNICODE_MATH_TO_TEX.items():
        s = s.replace(k, v)
    # Remove \tag{...} if present inside inline/display math (handled separately)
    s = re.sub(r"\\tag\{[^}]*\}", "", s).strip()
    return s


# Tokenize inline markdown: code spans, inline math, markdown links, bold, italic, bare URLs
INLINE_RE = re.compile(
    r"(`[^`]+`)"
    r"|(\$(?!\s)(?:[^$\\]|\\.)+?(?<!\s)\$)"
    r"|(\[([^\]]+)\]\(([^)]+)\))"
    r"|(\*\*(?:\*[^*\s][^*]*?\*|(?!\*\*).)+?\*\*)"
    r"|(\*[^*\s][^*]*?\*)"
    r"|(https?://[^\s<>)\]]+)"
)


def md_inline_to_tex(text: str) -> str:
    """Convert inline Markdown + inline $math$ to clean LaTeX."""
    # Unescape markdown backslash escapes like \_ or \* before tokenizing
    out: list[str] = []
    pos = 0
    for m in INLINE_RE.finditer(text):
        if m.start() > pos:
            out.append(escape_tex_text(text[pos : m.start()]))
        if m.group(1):  # `code`
            code = m.group(1)[1:-1]
            # Use \texttt with escaped chars and allow breaks at _ / -
            esc = escape_tex_text(code).replace(r"\_", r"\_\allowbreak{}")
            esc = esc.replace("/", r"/\allowbreak{}")
            out.append(rf"\texttt{{{esc}}}")
        elif m.group(2):  # $math$
            inner = clean_math_expr(m.group(2)[1:-1])
            out.append(f"${inner}$")
        elif m.group(3):  # [label](url)
            lbl = md_inline_to_tex(m.group(4))
            url = m.group(5)
            if url.startswith(("http://", "https://")):
                out.append(rf"\href{{{url}}}{{{lbl}}}")
            else:
                out.append(lbl)
        elif m.group(6):  # **bold**
            inner = m.group(6)[2:-2]
            out.append(rf"\textbf{{{md_inline_to_tex(inner)}}}")
        elif m.group(7):  # *italic*
            inner = m.group(7)[1:-1]
            out.append(rf"\textit{{{md_inline_to_tex(inner)}}}")
        elif m.group(8):  # bare URL
            url = m.group(8).rstrip(".,;:")
            trail = m.group(8)[len(url) :]
            out.append(rf"\url{{{url}}}" + escape_tex_text(trail))
        pos = m.end()
    if pos < len(text):
        out.append(escape_tex_text(text[pos:]))
    return "".join(out)


# ---------------------------------------------------------------------------
# Block Parsers
# ---------------------------------------------------------------------------

def strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def parse_md_table(lines: list[str]) -> tuple[list[str], list[list[str]]]:
    rows: list[list[str]] = []
    for ln in lines:
        s = ln.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{1,}:?", c.replace(" ", "")) for c in cells):
            continue
        rows.append(cells)
    if not rows:
        return [], []
    return rows[0], rows[1:]


def compute_col_fracs(
    headers: list[str],
    rows: list[list[str]],
    char_pt: float,
    tabsep_pt: float,
) -> list[float]:
    """Compute column width fractions of \\linewidth (297.6 pt on A5) guaranteeing
    every column fits its longest unbreakable word without colliding into its neighbor."""
    ncols = len(headers)
    if ncols == 0:
        return []
    line_pt = 297.6  # 105 mm textwidth
    raw: list[float] = []
    min_pts: list[float] = []
    for c in range(ncols):
        vals = [headers[c]] + [r[c] if c < len(r) else "" for r in rows]
        clean_vals = [re.sub(r"[`*$]", "", v) for v in vals]
        lengths = [len(v) for v in clean_vals]
        p80 = sorted(lengths)[int(0.8 * (len(lengths) - 1))] if lengths else 5
        mx = max(lengths) if lengths else 5
        w = max(5.0, min(42.0, 0.65 * p80 + 0.35 * mx))
        # Narrow explicit index columns
        h_low = headers[c].strip().lower()
        if h_low in ("no", "no.", "#", "id", "bab"):
            w = min(w, 5.5)
        raw.append(w)

        # Compute minimum physical width for longest unbreakable token in this column
        max_tok_pt = 0.0
        for v_raw, v_clean in zip(vals, clean_vals):
            # Split at natural break opportunities (whitespace, /, _, -, punctuation)
            toks = [t for t in re.split(r"[\s/_,\-–—;()]+", v_clean) if t]
            if not toks:
                continue
            longest = max(len(t) for t in toks)
            # Bold headers and monospace `code` are slightly wider per char
            mult = 1.15 if "`" in v_raw or v_raw == headers[c] else 1.0
            tok_pt = min(longest, 16) * char_pt * mult
            if tok_pt > max_tok_pt:
                max_tok_pt = tok_pt
        min_pt = max(14.0, min(max_tok_pt + 2.0 * tabsep_pt + 2.5, 0.36 * line_pt))
        if h_low in ("no", "no.", "#", "id", "bab"):
            min_pt = min(min_pt, 18.0)
        min_pts.append(min_pt)

    sum_min = sum(min_pts)
    if sum_min >= line_pt:
        # Tight wide table: allocate purely proportional to minimum token needs
        return [m / sum_min for m in min_pts]

    # Distribute remaining slack proportionally to content weights
    slack = line_pt - sum_min
    w_sum = sum(raw) or 1.0
    pts = [min_pts[c] + slack * (raw[c] / w_sum) for c in range(ncols)]
    tot = sum(pts)
    return [p / tot for p in pts]


def render_table_tex(
    headers: list[str],
    rows: list[list[str]],
    caption: str | None,
) -> str:
    ncols = len(headers)
    if ncols == 0:
        return ""
    # Font size tuned to A5 105 mm width
    if ncols >= 7:
        fsize = r"\fontsize{6.2}{7.5}\selectfont\setlength{\tabcolsep}{2.2pt}"
        char_pt, tabsep_pt = 3.15, 2.2
    elif ncols >= 5:
        fsize = r"\fontsize{6.8}{8.3}\selectfont\setlength{\tabcolsep}{2.8pt}"
        char_pt, tabsep_pt = 3.45, 2.8
    else:
        fsize = r"\fontsize{7.5}{9.2}\selectfont\setlength{\tabcolsep}{3.5pt}"
        char_pt, tabsep_pt = 3.85, 3.5

    fracs = compute_col_fracs(headers, rows, char_pt, tabsep_pt)
    colspec = "".join(
        rf">{{\raggedright\arraybackslash\hspace{{0pt}}}}p{{\dimexpr {f:.4f}\linewidth - 2\tabcolsep\relax}}"
        for f in fracs
    )

    out: list[str] = [
        r"\begingroup",
        fsize,
        r"\setlength{\LTleft}{0pt}\setlength{\LTright}{0pt}",
        rf"\begin{{longtable}}{{{colspec}}}",
    ]
    if caption:
        # Strip leading "Tabel X.Y — " or "Tabel X.Y " because LaTeX adds it
        cap_clean = caption.strip()
        if cap_clean.startswith("**") and cap_clean.endswith("**"):
            cap_clean = cap_clean[2:-2].strip()
        cap_clean = re.sub(
            r"^\*\*?Tabel\s+\d+\.\d+\s*[\.\-–—:]?\s*\*\*?\s*", "", cap_clean
        )
        cap_clean = re.sub(r"^Tabel\s+\d+\.\d+\s*[\.\-–—:]?\s*", "", cap_clean)
        cap_clean = cap_clean.strip().rstrip(".")
        out.append(rf"\caption{{{md_inline_to_tex(cap_clean)}}}\\")
    out.append(r"\toprule")
    hdr_tex = " & ".join(rf"\textbf{{{md_inline_to_tex(h)}}}" for h in headers)
    out.append(rf"\rowcolor{{TableHeaderBg}} {hdr_tex} \\")
    out.append(r"\midrule")
    out.append(r"\endfirsthead")
    # Continuation header across page breaks
    if caption:
        out.append(
            rf"\multicolumn{{{ncols}}}{{l}}{{\footnotesize\textit{{(Lanjutan \tablename\ \thetable)}}}}\\"
        )
    out.append(r"\toprule")
    out.append(rf"\rowcolor{{TableHeaderBg}} {hdr_tex} \\")
    out.append(r"\midrule")
    out.append(r"\endhead")
    out.append(r"\midrule")
    out.append(
        rf"\multicolumn{{{ncols}}}{{r}}{{\scriptsize\textit{{Bersambung ke halaman berikutnya\dots}}}}\\"
    )
    out.append(r"\endfoot")
    out.append(r"\bottomrule")
    out.append(r"\endlastfoot")

    for r in rows:
        padded = [r[c] if c < len(r) else "" for c in range(ncols)]
        row_tex = " & ".join(md_inline_to_tex(cell) for cell in padded)
        out.append(rf"{row_tex} \\")

    out.append(r"\end{longtable}")
    out.append(r"\endgroup")
    out.append("")
    return "\n".join(out)


def render_figure_tex(img_rel: str, caption: str) -> str:
    # Resolve relative to DRAFT_DIR, then compute relative path from LATEX_DIR
    src_path = (DRAFT_DIR / img_rel).resolve()
    if not src_path.exists():
        return f"% MISSING IMAGE: {img_rel}\n"
    rel_from_latex = os.path.relpath(src_path, LATEX_DIR).replace("\\", "/")
    cap_clean = caption.strip()
    if cap_clean.startswith("**") and cap_clean.endswith("**"):
        cap_clean = cap_clean[2:-2].strip()
    cap_clean = re.sub(
        r"^\*\*?Gambar\s+\d+\.\d+\s*[\.\-–—:]?\s*\*\*?\s*", "", cap_clean
    )
    cap_clean = re.sub(r"^Gambar\s+\d+\.\d+\s*[\.\-–—:]?\s*", "", cap_clean)
    cap_clean = cap_clean.strip().rstrip(".")
    return (
        "\\begin{figure}[H]\n"
        "  \\centering\n"
        f"  \\includegraphics[max width=\\linewidth, max height=0.56\\textheight, keepaspectratio]{{{rel_from_latex}}}\n"
        f"  \\caption{{{md_inline_to_tex(cap_clean)}}}\n"
        "\\end{figure}\n\n"
    )


def render_display_math_tex(raw_math: str) -> str:
    """Emit a native LaTeX equation (numbered if \\tag{X.Y} present)."""
    has_tag = bool(re.search(r"\\tag\{[^}]+\}", raw_math))
    expr = clean_math_expr(raw_math)
    env = "equation" if has_tag else "equation*"
    # If wide (contains matrix or long expression), wrap with \fitmath to guarantee zero A5 overflow
    needs_fit = (
        "\\begin{bmatrix}" in expr
        or "\\begin{pmatrix}" in expr
        or len(expr) > 78
    )
    if needs_fit:
        return f"\\begin{{{env}}}\n  \\fitmath{{{expr}}}\n\\end{{{env}}}\n\n"
    return f"\\begin{{{env}}}\n  {expr}\n\\end{{{env}}}\n\n"


def convert_md_body_to_tex(md_text: str, is_bab5_with_bib: bool = False) -> tuple[str, str]:
    """Convert a chapter's Markdown body into LaTeX.

    Returns (chapter_tex, bibliography_tex).
    """
    md_text = strip_html_comments(md_text)
    lines = md_text.splitlines()
    out: list[str] = []
    bib_lines: list[str] = []
    in_bib = False

    i = 0
    n = len(lines)
    pending_table_caption: str | None = None
    in_itemize = False
    in_enumerate = False

    def close_lists() -> None:
        nonlocal in_itemize, in_enumerate
        if in_itemize:
            out.append(r"\end{itemize}" + "\n")
            in_itemize = False
        if in_enumerate:
            out.append(r"\end{enumerate}" + "\n")
            in_enumerate = False

    while i < n:
        ln = lines[i]
        s = ln.strip()

        # Skip horizontal rules
        if s == "---":
            close_lists()
            i += 1
            continue

        # Blank line: keep loose Markdown lists open if next non-blank line continues the same list
        if not s:
            if in_enumerate or in_itemize:
                j = i + 1
                while j < n and not lines[j].strip():
                    j += 1
                nxt = lines[j].strip() if j < n else ""
                if (in_enumerate and re.match(r"^\d+\.\s+", nxt)) or (
                    in_itemize and re.match(r"^[-*]\s+", nxt)
                ):
                    i += 1
                    continue
            close_lists()
            i += 1
            continue

        # Detect Daftar Pustaka split in bab5
        if is_bab5_with_bib and re.match(r"^#{1,2}\s+DAFTAR PUSTAKA", s, re.IGNORECASE):
            close_lists()
            in_bib = True
            i += 1
            continue

        if in_bib:
            bib_lines.append(ln)
            i += 1
            continue

        # Fenced code blocks -> lstlisting / verbatim-like small monospace box
        if s.startswith("```"):
            close_lists()
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing ```
            out.append(r"\begin{quote}\ttfamily\scriptsize\raggedright")
            for cl in code_lines:
                out.append(escape_tex_text(cl) + r"\\")
            out.append(r"\end{quote}" + "\n")
            continue

        # Display math $$...$$ (single or multi-line)
        if s.startswith("$$"):
            close_lists()
            if s.endswith("$$") and len(s) > 4:
                out.append(render_display_math_tex(s[2:-2]))
                i += 1
            else:
                math_buf = [s[2:]]
                i += 1
                while i < n and not lines[i].strip().endswith("$$"):
                    math_buf.append(lines[i])
                    i += 1
                if i < n:
                    math_buf.append(lines[i].strip()[:-2])
                    i += 1
                out.append(render_display_math_tex("\n".join(math_buf)))
            continue

        # Headings
        hm = re.match(r"^(#{1,4})\s+(.*)$", s)
        if hm:
            close_lists()
            lvl = len(hm.group(1))
            title = re.sub(r"\s*\{[^}]*\}\s*$", "", hm.group(2)).strip()
            # Strip leading "BAB X " or "X.Y " because LaTeX numbers chapters/sections
            if lvl == 1:
                t_clean = re.sub(
                    r"^BAB\s+[IVX0-9]+[\s:\.\-–—]*", "", title, flags=re.IGNORECASE
                ).strip()
                # Title-case ALL CAPS headings neatly while keeping acronyms
                if t_clean.isupper():
                    t_clean = t_clean.title().replace("Dan", "dan")
                out.append(rf"\chapter{{{md_inline_to_tex(t_clean)}}}" + "\n")
            elif lvl == 2:
                t_clean = re.sub(r"^\d+\.\d+\.?\s+", "", title).strip()
                out.append(rf"\section{{{md_inline_to_tex(t_clean)}}}" + "\n")
            elif lvl == 3:
                t_clean = re.sub(r"^\d+\.\d+\.\d+\.?\s+", "", title).strip()
                out.append(rf"\subsection{{{md_inline_to_tex(t_clean)}}}" + "\n")
            else:
                t_clean = re.sub(r"^\d+\.\d+\.\d+\.\d+\.?\s+", "", title).strip()
                out.append(rf"\subsubsection{{{md_inline_to_tex(t_clean)}}}" + "\n")
            i += 1
            continue

        # Pandoc-style `Table: **Tabel X.Y** ...` or standalone `**Tabel X.Y ...**` before a table
        if re.match(r"^(?:Table:\s*)?\*{0,2}Tabel\s+\d+\.\d+\b", s):
            close_lists()
            cap = re.sub(r"^Table:\s*", "", s).strip()
            # Look ahead to see if a markdown table follows within 3 lines
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            if j < n and lines[j].strip().startswith("|"):
                pending_table_caption = cap
                i += 1
                continue

        # Markdown Table
        if s.startswith("|"):
            close_lists()
            tbl_lines: list[str] = []
            while i < n and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i])
                i += 1
            # Also check if a `Table: ...` caption appears immediately AFTER the table
            if not pending_table_caption:
                j = i
                while j < n and not lines[j].strip():
                    j += 1
                if j < n and re.match(r"^Table:\s*", lines[j].strip()):
                    pending_table_caption = re.sub(
                        r"^Table:\s*", "", lines[j].strip()
                    ).strip()
                    i = j + 1
            headers, rows = parse_md_table(tbl_lines)
            out.append(render_table_tex(headers, rows, pending_table_caption))
            pending_table_caption = None
            continue

        # Image `![alt](path){...}`
        im = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)(?:\{[^}]*\})?\s*$", s)
        if im:
            close_lists()
            alt, img_rel = im.group(1).strip(), im.group(2).strip()
            cap = alt
            # Check if next non-empty line is `*Gambar X.Y ...*`
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            if j < n and re.match(r"^\*{1,2}Gambar\s+\d+\.\d+\b", lines[j].strip()):
                cap = lines[j].strip()
                i = j + 1
            else:
                i += 1
            out.append(render_figure_tex(img_rel, cap))
            continue

        # Standalone caption line for already-emitted figure (skip duplicates)
        if re.match(r"^\*{1,2}Gambar\s+\d+\.\d+\b", s):
            i += 1
            continue

        # Bullet list
        bm = re.match(r"^[-*]\s+(.*)$", s)
        if bm:
            if in_enumerate:
                out.append(r"\end{enumerate}" + "\n")
                in_enumerate = False
            if not in_itemize:
                out.append(r"\begin{itemize}")
                in_itemize = True
            out.append(rf"  \item {md_inline_to_tex(bm.group(1).strip())}")
            i += 1
            continue

        # Numbered list
        nm = re.match(r"^\d+\.\s+(.*)$", s)
        if nm:
            if in_itemize:
                out.append(r"\end{itemize}" + "\n")
                in_itemize = False
            if not in_enumerate:
                out.append(r"\begin{enumerate}")
                in_enumerate = True
            out.append(rf"  \item {md_inline_to_tex(nm.group(1).strip())}")
            i += 1
            continue

        # Blockquote `> ...`
        if s.startswith(">"):
            close_lists()
            q_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            q_text = " ".join(q_lines)
            out.append(
                r"\begin{quote}\footnotesize\itshape "
                + md_inline_to_tex(q_text)
                + r"\end{quote}"
                + "\n"
            )
            continue

        # Regular paragraph (merge consecutive plain lines)
        close_lists()
        para_lines = [s]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt == "---"
                or nxt.startswith(("#", "|", "![", "```", "$$", ">", "- ", "* "))
                or re.match(r"^\d+\.\s+", nxt)
                or re.match(r"^(?:Table:\s*)?\*{0,2}Tabel\s+\d+\.\d+\b", nxt)
            ):
                break
            para_lines.append(nxt)
            i += 1
        para_text = " ".join(para_lines)
        out.append(md_inline_to_tex(para_text) + "\n")

    close_lists()

    # Format Daftar Pustaka if present
    bib_tex = ""
    if bib_lines:
        entries: list[tuple[str, str]] = []
        cur_num: str | None = None
        cur_txt: list[str] = []
        for bl in bib_lines:
            bs = bl.strip()
            if not bs or bs == "---":
                continue
            em = re.match(r"^\[(\d+)\]\s+(.*)$", bs)
            if em:
                if cur_num is not None:
                    entries.append((cur_num, " ".join(cur_txt)))
                cur_num = em.group(1)
                cur_txt = [em.group(2)]
            elif cur_num is not None:
                cur_txt.append(bs)
        if cur_num is not None:
            entries.append((cur_num, " ".join(cur_txt)))

        b_out = [
            r"\clearpage",
            r"\phantomsection",
            r"\addcontentsline{toc}{chapter}{Daftar Pustaka}",
            r"\chapter*{Daftar Pustaka}",
            r"\begingroup\footnotesize\raggedright",
            r"\begin{list}{[\arabic{enumi}]}{\usecounter{enumi}\setlength{\leftmargin}{2.2em}\setlength{\labelwidth}{1.8em}\setlength{\labelsep}{0.4em}\setlength{\itemsep}{3pt}\setlength{\parsep}{0pt}}",
        ]
        for num, txt in entries:
            b_out.append(rf"  \item[{{\textnormal{{[{num}]}}}}] {md_inline_to_tex(txt)}")
        b_out.append(r"\end{list}")
        b_out.append(r"\endgroup")
        bib_tex = "\n".join(b_out) + "\n"

    return "\n".join(out), bib_tex


def extract_abstrak_and_bab1(bab1_md: str) -> tuple[str, str]:
    """Split bab1_pendahuluan.md into (abstrak_tex, bab1_only_md)."""
    bab1_md = strip_html_comments(bab1_md)
    m_bab1 = re.search(r"^#\s+BAB\s+I\b", bab1_md, flags=re.MULTILINE | re.IGNORECASE)
    if not m_bab1:
        return "", bab1_md

    front = bab1_md[: m_bab1.start()]
    body = bab1_md[m_bab1.start() :]

    # Extract Abstrak (ID) and Abstract (EN)
    m_id = re.search(
        r"^#{1,2}\s+ABSTRAK(?:\s*\{[^}]*\})?\s*\n(.*?)(?=^#{1,2}\s+ABSTRACT|\Z)",
        front,
        flags=re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    m_en = re.search(
        r"^#{1,2}\s+ABSTRACT(?:\s*\{[^}]*\})?\s*\n(.*?)(?=^#{1,2}\s+|\Z)",
        front,
        flags=re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )

    parts: list[str] = []
    if m_id:
        id_tex, _ = convert_md_body_to_tex(m_id.group(1))
        parts.append(
            "\\clearpage\n"
            "\\phantomsection\n"
            "\\addcontentsline{toc}{chapter}{Abstrak}\n"
            "\\begin{center}\n"
            "  {\\fontsize{13}{16}\\selectfont\\bfseries Abstrak\\par}\n"
            "  \\vspace{3mm}\n"
            "  {\\fontsize{10}{13}\\selectfont\\bfseries "
            "Integrasi \\textit{Computer Vision} dan Sistem Sortasi Konveyor untuk "
            "Pengendalian Kualitas (\\textit{Quality Control}) Komponen Kapasitor "
            "Berdasarkan Polaritas\\par}\n"
            "\\end{center}\n"
            "\\vspace{3mm}\n"
            + id_tex
        )
    if m_en:
        en_tex, _ = convert_md_body_to_tex(m_en.group(1))
        parts.append(
            "\\clearpage\n"
            "\\phantomsection\n"
            "\\addcontentsline{toc}{chapter}{Abstract}\n"
            "\\begin{otherlanguage}{english}\n"
            "\\begin{center}\n"
            "  {\\fontsize{13}{16}\\selectfont\\bfseries Abstract\\par}\n"
            "  \\vspace{3mm}\n"
            "  {\\fontsize{10}{13}\\selectfont\\bfseries "
            "Integration of Computer Vision and Conveyor Sorting Systems for "
            "Quality Control of Capacitor Components Based on Polarity\\par}\n"
            "\\end{center}\n"
            "\\vspace{3mm}\n"
            + en_tex
            + "\\end{otherlanguage}\n"
        )
    return "\n".join(parts), body


def main() -> None:
    CH_DIR.mkdir(parents=True, exist_ok=True)

    # Bab 1 + Abstrak/Abstract
    bab1_raw = (DRAFT_DIR / "bab1_pendahuluan.md").read_text(encoding="utf-8")
    abstrak_tex, bab1_md = extract_abstrak_and_bab1(bab1_raw)
    (CH_DIR / "abstrak.tex").write_text(abstrak_tex, encoding="utf-8")
    bab1_tex, _ = convert_md_body_to_tex(bab1_md)
    (CH_DIR / "bab1.tex").write_text(bab1_tex, encoding="utf-8")

    # Bab 2, 3, 4
    for src_name, dst_name in [
        ("bab2_tinjauan_pustaka.md", "bab2.tex"),
        ("bab3_metodologi.md", "bab3.tex"),
        ("bab4_hasil_pembahasan.md", "bab4.tex"),
    ]:
        raw = (DRAFT_DIR / src_name).read_text(encoding="utf-8")
        tex, _ = convert_md_body_to_tex(raw)
        (CH_DIR / dst_name).write_text(tex, encoding="utf-8")

    # Bab 5 + Daftar Pustaka
    bab5_raw = (DRAFT_DIR / "bab5_kesimpulan_daftar_pustaka.md").read_text(
        encoding="utf-8"
    )
    bab5_tex, bib_tex = convert_md_body_to_tex(bab5_raw, is_bab5_with_bib=True)
    (CH_DIR / "bab5.tex").write_text(bab5_tex, encoding="utf-8")
    (CH_DIR / "daftar_pustaka.tex").write_text(bib_tex, encoding="utf-8")

    print("Generated LaTeX chapters in:", CH_DIR)
    for f in sorted(CH_DIR.glob("*.tex")):
        print(f"  {f.name:22s} {f.stat().st_size:8d} bytes")


if __name__ == "__main__":
    main()
