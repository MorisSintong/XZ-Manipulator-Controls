"""Generate a 1:1 A4 landscape calibration sheet. Only PNG preview needs PyMuPDF."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from contextlib import AbstractContextManager
from importlib import import_module
from pathlib import Path
from typing import Protocol, runtime_checkable

MM_TO_PT = 72.0 / 25.4
PAGE_WIDTH = 297.0
PAGE_HEIGHT = 210.0
CX = PAGE_WIDTH / 2
CY = 98.0  # Reserve extra space above the grid for the bench notes and ruler.
DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "calibration_grid_a4.pdf"


def _xy(x: float, y: float) -> str:
    """Page coordinates in millimeters from the lower left, emitted in PDF points."""
    return f"{x * MM_TO_PT:.6f} {y * MM_TO_PT:.6f}"


def _line(x1: float, y1: float, x2: float, y2: float) -> str:
    return f"{_xy(x1, y1)} m {_xy(x2, y2)} l S"


def _text(x: float, y: float, value: str, font: str, size: float, *, vertical: bool = False) -> str:
    matrix = "0 1 -1 0" if vertical else "1 0 0 1"
    literal = value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return f"BT /{font} {size} Tf {matrix} {_xy(x, y)} Tm ({literal}) Tj ET"


def _mono_width(value: str, size: float) -> float:
    # Both standard PDF Courier faces advance 600/1000 em per glyph.
    return len(value) * 0.6 * size / MM_TO_PT


def _margins() -> list[str]:
    title = "XZ-MANIPULATOR HOMOGRAPHY CALIBRATION GRID (A4 LANDSCAPE, 1:1 SCALE)"
    bench = (
        "Nozzle X at P1 (X0): ______ mm   |   Spacer height (h_cap): ______ mm"
        "   |   Formula: X_machine = X0 + X_grid"
    )
    verify = "VERIFY WITH RULER: EXACTLY 100.0 mm (PRINT AT 100% / ACTUAL SIZE — DO NOT FIT TO PAGE)"
    command = (
        "uv run --project VisionSystem python VisionSystem/04_Source_Code/tools/"
        "interactive_homography.py --output VisionSystem/homography.json"
    )
    # Fixed captions use the standard Helvetica and Helvetica-Bold metrics.
    return [
        _text(47.25, 197, title, "Bold", 14),
        f"0.6 w {_xy(48.5, 184)} {_xy(200, 9)} re S",
        _text(60.72, 187.3, bench, "Regular", 10),
        _text(72.11, 179.2, verify, "Bold", 9),
        "0.8 w",
        _line(CX - 50, 175.5, CX + 50, 175.5),
        _line(CX - 50, 173.8, CX - 50, 177.2),
        _line(CX + 50, 173.8, CX + 50, 177.2),
        _line(274, CY - 25, 274, CY + 25),
        _line(272.3, CY - 25, 275.7, CY - 25),
        _line(272.3, CY + 25, 275.7, CY + 25),
        _text(280, CY - 14.2, "EXACTLY 50.0 mm", "Bold", 9, vertical=True),
        _line(48.5, 14.5, 117, 14.5),
        _text(120.61, 13.3, "+X (Manipulator Transverse, mm)", "Bold", 10),
        _line(180, 14.5, 245, 14.5),
        f"{_xy(245, 13.3)} m {_xy(248.5, 14.5)} l {_xy(245, 15.7)} l h f",
        _line(23, 28, 23, 69),
        _text(24.2, 72.37, "+Y (Conveyor Belt Travel, mm)", "Bold", 10, vertical=True),
        _line(23, 127, 23, 164.5),
        f"{_xy(21.8, 164.5)} m {_xy(23, 168)} l {_xy(24.2, 164.5)} l h f",
        _text(CX - _mono_width(command, 8) / 2, 7.5, command, "Mono", 8),
    ]


def _target(x: float, y: float) -> list[str]:
    # Four quarter-circle cubics. Knock out the grid under the ring and its white halo.
    k = 4 * (2**0.5 - 1) / 3
    radius = 4.0
    d = k * radius
    circle = (
        f"{_xy(x + radius, y)} m "
        f"{_xy(x + radius, y + d)} {_xy(x + d, y + radius)} {_xy(x, y + radius)} c "
        f"{_xy(x - d, y + radius)} {_xy(x - radius, y + d)} {_xy(x - radius, y)} c "
        f"{_xy(x - radius, y - d)} {_xy(x - d, y - radius)} {_xy(x, y - radius)} c "
        f"{_xy(x + d, y - radius)} {_xy(x + radius, y - d)} {_xy(x + radius, y)} c h"
    )
    return [
        f"1 g 1 G {2 * MM_TO_PT:.6f} w {circle} B",
        f"0 g 0 G {1.1 * MM_TO_PT:.6f} w {circle} S",
        f"{0.2 * MM_TO_PT:.6f} w",
        _line(x - 4, y, x + 4, y),
        _line(x, y - 4, x, y + 4),
    ]


def _sheet(width: int, height: int) -> bytes:
    left, bottom = CX - width / 2, CY - height / 2
    ops = _margins()
    styles = ((1, 5, 0.15, 0.82), (5, 10, 0.35, 0.58), (10, None, 0.65, 0.25))
    for step, coarser, weight, gray in styles:
        ops.append(f"{weight} w {gray} {gray} {gray} RG")
        for x in range(step, width, step):
            if coarser is None or x % coarser:
                ops.append(_line(left + x, bottom, left + x, bottom + height))
        for y in range(step, height, step):
            if coarser is None or y % coarser:
                ops.append(_line(left, bottom + y, left + width, bottom + y))
    ops.append(f"0 G 1 w {_xy(left, bottom)} {_xy(width, height)} re S")
    for x in range(0, width + 1, 10):
        ops.append(_text(left + x - _mono_width(str(x), 9) / 2, bottom - 8.3, str(x), "Mono", 9))
    for y in range(0, height + 1, 10):
        ops.append(_text(left - 6 - _mono_width(str(y), 9), bottom + y - 1, str(y), "Mono", 9))

    for row, gy in enumerate((0, height // 2, height)):
        for col, gx in enumerate((0, width // 2, width)):
            px, py = left + gx, bottom + gy
            ops.extend(_target(px, py))
            label = f"P{3 * row + col + 1} ({gx},{gy})"
            length = _mono_width(label, 8.5)
            tx = px + 5.5 if col < 2 else px - 5.5 - length
            if row == 1:
                # Keep the middle labels between grid lines, clear of the crosshair.
                ops.append(f"1 g {_xy(tx - 0.4, py + 0.3)} {_xy(length + 0.8, 4.4)} re f 0 g")
            ops.append(_text(tx, py + (1.6 if row else -3.5), label, "Point", 8.5))
    return ("\n".join(ops) + "\n").encode("cp1252")


def _pdf(content: bytes) -> bytes:
    """Write a one-page PDF 1.4 with a plain content stream and byte-offset xref."""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_xy(PAGE_WIDTH, PAGE_HEIGHT)}] "
            "/Resources << /Font << /Regular 5 0 R /Bold 6 0 R /Mono 7 0 R /Point 8 0 R >> >> "
            "/Contents 4 0 R >>"
        ).encode(),
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"endstream",
    ]
    for face in ("Helvetica", "Helvetica-Bold", "Courier", "Courier-Bold"):
        objects.append(
            f"<< /Type /Font /Subtype /Type1 /BaseFont /{face} /Encoding /WinAnsiEncoding >>".encode()
        )
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    xref = [b"0000000000 65535 f \n"]
    for number, obj in enumerate(objects, 1):
        xref.append(f"{len(pdf):010d} 00000 n \n".encode())
        pdf.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    start = len(pdf)
    pdf.extend(f"xref\n0 {len(xref)}\n".encode())
    pdf.extend(b"".join(xref))
    pdf.extend(f"trailer\n<< /Size {len(xref)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
    return bytes(pdf)


# Type only the optional renderer's preview interface; PDF creation needs no packages.
class _Pixmap(Protocol):
    def save(self, path: Path, /, *, output: str) -> None: ...


class _Page(Protocol):
    def get_pixmap(self, *, dpi: int) -> _Pixmap: ...


@runtime_checkable
class _Renderer(Protocol):
    def open(self, path: Path, /) -> AbstractContextManager[Sequence[_Page]]: ...


class _Options(argparse.Namespace):
    output: Path = DEFAULT_OUTPUT
    width_mm: int = 200
    height_mm: int = 140
    preview_png: Path | None = None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    _ = parser.add_argument("--output", type=Path, help="PDF path (default: VisionSystem/calibration_grid_a4.pdf)")
    _ = parser.add_argument("--width-mm", type=int, help="Even grid width, 110–220 mm (default: 200)")
    _ = parser.add_argument("--height-mm", type=int, help="Even grid height, 20–140 mm (default: 140)")
    _ = parser.add_argument("--preview-png", type=Path, help="Render a 144 dpi preview with optional PyMuPDF")
    args = parser.parse_args(namespace=_Options())
    if not 110 <= args.width_mm <= 220 or args.width_mm % 2:
        parser.error("--width-mm must be even and within 110–220 for label and axis clearance")
    if not 20 <= args.height_mm <= 140 or args.height_mm % 2:
        parser.error("--height-mm must be even and within 20–140 for target and header clearance")
    if args.preview_png and args.preview_png.resolve() == args.output.resolve():
        parser.error("--preview-png and --output must be different paths")
    _ = args.output.write_bytes(_pdf(_sheet(args.width_mm, args.height_mm)))
    if args.preview_png:
        try:
            renderer = import_module("pymupdf")
        except ModuleNotFoundError:
            parser.error("PDF written. For --preview-png, run with 'uv run --with pymupdf python ...'")
        if not isinstance(renderer, _Renderer):
            parser.error("The installed pymupdf module does not provide open()")
        with renderer.open(args.output) as doc:
            doc[0].get_pixmap(dpi=144).save(args.preview_png, output="png")


if __name__ == "__main__":
    main()
