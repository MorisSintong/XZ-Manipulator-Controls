# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib==3.11.2", "numpy==2.5.5"]
# ///
"""Render the five A5 plates beside this file: uv run generate_academic_figures.py."""

from math import cos, radians, sin
from pathlib import Path
from typing import Literal, final

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyArrowPatch, Polygon, Rectangle

OUT = Path(__file__).resolve().parent
DPI = 300
# Draw in points at the actual 100 mm placement width. Oversample the PNG, not
# the layout: placing a 7.5-inch image at 10 cm would otherwise halve the type.
WIDTH = 100 * 72 / 25.4
SCALE = 7.5 * 72 / WIDTH
NAVY, INK, SLATE = "#1e3a5f", "#1e293b", "#334155"
BLUE, TEAL, AMBER = "#2563eb", "#0f766e", "#b45309"
LIGHT, ICE, MINT, SAND = "#f1f5f9", "#eaf2ff", "#e2f5f1", "#fff1dc"
RULE, WHITE = "#94a3b8", "#ffffff"
Point = tuple[float, float]


@final
class Plate:
    """Top-left origin; later shapes cover earlier ones, as on tracing paper."""

    def __init__(self, height: float):
        self.fig = Figure(figsize=(7.5, height * SCALE / 72), dpi=DPI, facecolor=WHITE)
        self.canvas = FigureCanvasAgg(self.fig)
        self.ax = self.fig.add_axes((0, 0, 1, 1), xlim=(0, WIDTH), ylim=(height, 0))
        self.ax.set_axis_off()

    def text(self, x: float, y: float, s: str, color: str = INK, *,
             size: float = 8.8, bold: bool = False,
             align: Literal['left', 'center', 'right'] = 'center') -> None:
        _ = self.ax.text(x, y, s, color=color, fontsize=size * SCALE, fontfamily='DejaVu Sans',
                         fontweight='bold' if bold else 'normal', ha=align, va='center',
                         linespacing=1.25, zorder=3)

    def box(self, x: float, y: float, w: float, h: float, fill: str = WHITE,
            edge: str = SLATE, lw: float = 0.65) -> None:
        _ = self.ax.add_patch(Rectangle((x, y), w, h, fc=fill, ec=edge, lw=lw * SCALE))

    def dot(self, x: float, y: float, r: float, fill: str, edge: str = 'none') -> None:
        _ = self.ax.add_patch(Circle((x, y), r, fc=fill, ec=edge, lw=0.7 * SCALE))

    def line(self, *points: Point, color: str = SLATE, lw: float = 0.7,
             dashed: bool = False, fill: str = 'none') -> None:
        _ = self.ax.add_patch(Polygon(points, closed=fill != 'none', facecolor=fill,
                                      edgecolor=color, lw=lw * SCALE, joinstyle='round',
                                      linestyle='--' if dashed else '-'))

    def arrow(self, start: Point, end: Point, color: str = NAVY, *,
              both: bool = False, lw: float = 0.95) -> None:
        _ = self.ax.add_patch(FancyArrowPatch(start, end, arrowstyle='<|-|>' if both else '-|>',
                                              color=color, mutation_scale=7.4 * SCALE,
                                              shrinkA=0, shrinkB=0, lw=lw * SCALE))

    def save(self, stem: str) -> None:
        renderer = self.canvas.get_renderer()
        labels = self.ax.texts
        boxes = [text.get_window_extent(renderer) for text in labels]
        for i, box in enumerate(boxes):
            if not (self.fig.bbox.contains(box.x0, box.y0) and self.fig.bbox.contains(box.x1, box.y1)):
                raise ValueError(f'{stem}: clipped label {labels[i].get_text()}')
            for j in range(i):
                if box.overlaps(boxes[j]):
                    raise ValueError(f'{stem}: {labels[i].get_text()} / {labels[j].get_text()}')
        self.canvas.print_png(OUT / f'{stem}.png')
        print(stem, self.canvas.get_width_height())


def arc(center: Point, radius: float, start: float, end: float) -> list[Point]:
    """Clockwise, measured from the right in the image plane."""
    angles = np.deg2rad(np.linspace(start, end, 65))
    return list(zip(center[0] + radius * np.cos(angles),
                    center[1] + radius * np.sin(angles), strict=True))


def orientation() -> None:
    p = Plate(326)
    # Bab II, equations 2.1–2.3: the centroid is mapped by H; PCA stays in image space.
    p.box(4, 4, 275, 140, 'none', RULE)
    p.arrow((15, 15), (62, 15))
    p.arrow((15, 15), (15, 55))
    p.text(69, 15, 'u', NAVY, bold=True)
    p.text(15, 62, 'v', NAVY, bold=True)
    p.text(35, 25, 'Citra', SLATE)
    c = (133, 80)
    a = radians(-35)

    def uv(s: float, t: float) -> Point:
        return c[0] + s * cos(a) - t * sin(a), c[1] + s * sin(a) + t * cos(a)

    # Sleeve, crimped base, negative stripe, and the unequal radial leads.
    for offset, length in [(-9, 70), (9, 83)]:
        p.line(uv(28, offset), uv(length, offset), color=SLATE, lw=2.1)
    p.line(*(uv(s, t) for s, t in [(-43, -17), (-40, -20), (26, -20), (32, -17),
                                     (32, 17), (26, 20), (-40, 20), (-43, 17)]),
           fill=NAVY, color=INK)
    p.line(uv(-41, -15), uv(30, -15), uv(30, -5), uv(-41, -5), fill=MINT, color=MINT)
    for s in (-32, -15, 2, 19):
        p.line(uv(s, -10), uv(s + 7, -10), color=NAVY, lw=1.6)
    for s in (-40, 24, 28):
        p.line(uv(s, -18), uv(s, 18), color=RULE, lw=0.9)
    p.line((77, 50), (87, 50), uv(-18, -10), color=TEAL)
    p.dot(*uv(-18, -10), 1.65, TEAL)
    p.text(73, 50, 'Garis\nkatoda', TEAL, align='right', bold=True)
    p.text(272, 16, 'Kaki Elco', NAVY, align='right', bold=True)
    p.text(272, 37, 'Massa piksel\nlebih kecil', align='right')
    p.line((221, 17), (196, 17), uv(69, -9))
    p.line((22, 123), (61, 123), uv(-35, 14))
    p.text(22, 133, 'Badan Elco', align='left')
    p.line(c, (133, 56), color=MINT, dashed=True)
    p.line((133, 56), (133, 13), color=TEAL, dashed=True)
    p.line(c, (167, 80), color=ICE, dashed=True)
    p.line((167, 80), (223, 80), color=SLATE, dashed=True)
    p.line(uv(-61, 0), uv(86, 0), color=BLUE, lw=1.25)
    p.arrow(uv(82, 0), uv(94, 0), BLUE, lw=1.25)
    p.dot(*c, 2.5, WHITE, BLUE)
    p.line(*arc(c, 45, -90, -35), color=TEAL, lw=1.1)
    p.line(*arc(c, 48, -35, 0), color=AMBER, lw=1.1)
    p.text(157, 30, 'ψ', TEAL, size=11, bold=True)
    p.text(189, 64, 'θ', AMBER, size=11, bold=True)
    p.text(271, 97, 'Sumbu utama PCA', BLUE, bold=True, align='right')
    p.text(271, 112, 'θ = −35° terhadap u', align='right')
    p.text(271, 128, 'ψ = 55° searah jarum jam', align='right')
    p.text(37, 162, 'Pusat Elco', NAVY, bold=True)
    p.text(37, 176, '(u, v) piksel')
    p.arrow((70, 169), (97, 169))
    p.box(99, 151, 83, 35, ICE, NAVY)
    p.text(140.5, 162, 'Homografi', NAVY, bold=True)
    p.text(140.5, 176, 'H  (3 × 3)')
    p.arrow((184, 169), (208, 169))
    p.text(244, 162, 'Konveyor', NAVY, bold=True)
    p.text(244, 176, '(X, Y) mm')
    p.line((4, 194), (279, 194), color=RULE)
    for x, label in [(68, 'Lama: 4 arah'), (214, 'Kontinu: [0°, 360°)')]:
        p.text(x, 205, label, NAVY, bold=True, size=9.2)
        center = (x, 251)
        p.dot(*center, 24, WHITE, RULE)
        for dx, dy, angle in [(0, -32, '0°'), (39, 0, '90°'), (0, 32, '180°'), (-41, 0, '270°')]:
            p.text(x + dx, 251 + dy, angle, SLATE)
        if x == 68:
            for dx, dy in [(0, -24), (24, 0), (0, 24), (-24, 0)]:
                p.arrow(center, (x + dx, 251 + dy), SLATE)
        else:
            p.line(center, *arc(center, 24, -105, -75), fill=MINT, color=TEAL)
            p.line(*arc(center, 24, -105, -75), color=TEAL, lw=2.5)
            p.arrow(center, (x + 24 * cos(a), 251 + 24 * sin(a)), BLUE, lw=1.4)
            p.text(224, 261, '55°', BLUE, bold=True)
        p.dot(*center, 1.35, NAVY)
    p.line((4, 295), (279, 295), color=RULE)
    p.text(68, 310, r'$\kappa = (\psi_{\mathrm{ref}} - \psi)\ \mathrm{mod}\ 360°$', NAVY, size=10)
    p.text(210, 310, r'$\psi_{\mathrm{ref}} = 0°$  ·  Toleransi ±15°', TEAL, bold=True)
    p.save('g2_1_elco_orientation_pca')


def yolo() -> None:
    p = Plate(310)
    p.text(5, 11, 'Ultralytics YOLO26n', NAVY, bold=True, size=10.5, align='left')
    p.text(278, 11, 'Masukan RGB 640 × 640', align='right')
    p.arrow((223, 19), (223, 31))
    p.box(5, 33, 273, 59, LIGHT)
    p.text(141.5, 45, 'Backbone  ·  CSPDarknet', NAVY, bold=True, size=9.5)
    for x, level, n in [(52, 'P3', 80), (141.5, 'P4', 40), (231, 'P5', 20)]:
        p.box(x - 37, 56, 74, 26, WHITE, NAVY)
        p.text(x, 69, f'{level}   {n} × {n}', NAVY, bold=True)
        p.arrow((x, 83), (x, 104), BLUE)
    p.box(5, 106, 273, 40, ICE, BLUE)
    p.text(141.5, 117, 'Neck  ·  PAN-FPN', NAVY, bold=True, size=9.5)
    p.text(141.5, 133, 'Fusi fitur dua arah')
    p.arrow((23, 133), (88, 133), BLUE, both=True)
    p.arrow((195, 133), (260, 133), BLUE, both=True)
    for x in (71, 212):
        p.arrow((x, 147), (x, 168))
    p.text(141.5, 158, 'Dual head', NAVY, bold=True)
    for x, title, mode, details, color, fill in [
        (71, 'Pelatihan', 'One-to-many', 'STAL  ·  MuSGD', NAVY, LIGHT),
        (212, 'Inferensi', 'One-to-one', 'Tanpa NMS dan DFL', TEAL, MINT),
    ]:
        p.box(x - 66, 170, 132, 47, fill, color)
        p.text(x, 180, title, color, bold=True, size=9.5)
        p.text(x, 194, mode)
        p.text(x, 207, details)
    p.text(71, 229, 'Optimasi model TA: AdamW', SLATE)
    p.arrow((212, 218), (212, 237), TEAL)
    p.line((5, 239), (278, 239), color=RULE)
    p.text(6, 250, 'Inferensi FP32 pada GTX 1660 Ti', NAVY, size=9.5, bold=True, align='left')
    for y, mode, ms, color in [(268, 'Eager', 56.53, SLATE), (285, 'CUDA Graph', 10.30, TEAL)]:
        p.text(6, y, mode, color, bold=True, align='left')
        p.box(78, y - 4, 139 * ms / 56.53, 8, color, 'none')
        p.text(277, y, f'{ms:.2f} ms'.replace('.', ','), color, align='right', bold=True)
    p.text(141.5, 299, 'CUDA Graph: 97,1 FPS  ·  Percepatan 5,49×', TEAL, bold=True)
    p.save('g2_2_yolo26_architecture')


def controller() -> None:
    p = Plate(330)
    for x, title, body in [(71, 'PC host', 'USART2 / USB-CDC\n18 byte · CRC16'),
                           (212, 'SEGGER RTT', 'Kanal 1 · 500 Hz\nTelemetri biner')]:
        p.box(x - 66, 4, 132, 46, LIGHT)
        p.text(x, 14, title, NAVY, bold=True, size=9.5)
        p.text(x, 33, body)
    p.arrow((71, 51), (71, 67), both=True)
    p.arrow((212, 67), (212, 51), TEAL)
    p.box(5, 68, 273, 83, WHITE, NAVY)
    p.box(5, 68, 273, 19, NAVY, NAVY)
    p.text(141.5, 77.5, 'SKR Octopus Pro V1.1  ·  STM32H723ZET6', WHITE, bold=True, size=9.5)
    p.text(141.5, 97, 'Arm Cortex-M7  ·  400 MHz')
    p.text(141.5, 110, 'Flash 512 KB  ·  RAM 564 KB')
    p.line((14, 119), (269, 119), color=RULE, lw=0.5)
    p.text(141.5, 128, 'Superloop kooperatif + ISR', NAVY, bold=True)
    p.text(141.5, 141, 'Watchdog 4 subsistem: SEQ, encoder, PLC, COMMS')
    p.arrow((71, 152), (71, 168), BLUE)
    p.arrow((212, 152), (212, 168), TEAL, both=True)
    for x, title, desc, fill, color in [
        (71, '3 × TMC2240', 'SPI1: konfigurasi\nSTEP/DIR: gerak\nSumbu X, Z, R', ICE, NAVY),
        (212, '2 × AS5600', 'I²C1 (X) · I²C4 (Z)\nResolusi 12 bit\nLUT Flash 256 bin', MINT, TEAL),
    ]:
        p.box(x - 66, 169, 132, 59, fill, color)
        p.text(x, 179, title, color, bold=True, size=9.5)
        p.text(x, 205, desc)
    p.text(5, 242, 'STM32', NAVY, bold=True, align='left')
    p.text(141, 242, 'Relai 24 V', AMBER, bold=True)
    p.text(278, 242, 'OMRON CP2E', NAVY, bold=True, align='right')
    p.line((5, 250), (278, 250), color=RULE)
    for y, pin, desc, plc in [(260, 'J64/HE0−', 'Ready', '0.05'), (274, 'J64/HE1−', 'Vakum', '0.06'),
                              (288, 'J33/PG11', 'Kontak kering', '100.01')]:
        p.text(6, y, pin, align='left')
        p.text(141, y, desc, AMBER)
        p.text(277, y, plc, align='right')
        for x1, x2 in [(51, 98), (184, 231)]:
            if pin == 'J33/PG11':
                x1, x2 = x2, x1
            p.arrow((x1, y), (x2, y), AMBER)
    p.text(141.5, 303, 'Isolasi galvanik  ·  HE2 dan HE3 cadangan', SLATE)
    p.line((5, 312), (278, 312), color=RULE)
    p.text(141.5, 321, 'E-Stop → PG15                 Z-probe → PC5', NAVY, bold=True)
    p.save('g2_3_stm32_octopus_system')


def uart() -> None:
    p = Plate(306)
    p.text(5, 11, 'UART  ·  18 byte', NAVY, size=10.5, bold=True, align='left')
    p.text(278, 11, '115.200 bit/s  ·  8N1  ·  little-endian', align='right')
    # Frame order: VisionSystem/04_Source_Code/utils/uart_protocol.py, Tabel 2.5.
    p.text(5, 30, 'Offset byte pada frame PICK', NAVY, align='left', bold=True)
    for i in range(18):
        x = 7 + i * 15
        p.text(x + 7.5, 45, str(i), SLATE, size=8.6)
    fields = [
        ('Sync', 'Sync', 2, '0xAA 0x55', ICE, NAVY),
        ('C', 'C · cmd', 1, 'PICK = 0x01', LIGHT, SLATE),
        ('ID', 'ID · obj_id', 2, 'ID objek', LIGHT, SLATE),
        ('K', 'K · class_id', 1, 'ID kelas', LIGHT, SLATE),
        ('X', 'X', 2, '0,1 mm', MINT, TEAL), ('Y', 'Y', 2, '0,1 mm', MINT, TEAL),
        ('ψ', 'ψ · angle', 2, '0,1°', MINT, TEAL), ('κ', 'κ · corr', 2, '0,1°', MINT, TEAL),
        ('CRC', 'CRC16', 2, 'Byte 0–13', SAND, AMBER),
        ('Akhir', 'Akhir · CR/LF', 2, '0x0D 0x0A', ICE, NAVY),
    ]
    p.line((7, 75), (7, 79), (217, 79), (217, 75), color=AMBER)
    p.text(112, 88, 'CRC16-CCITT-FALSE atas byte 0–13', AMBER)
    p.box(5, 100, 273, 17, NAVY, 'none')
    for x, text in [(45, 'Field'), (111, 'Offset'), (162, 'Byte'), (235, 'Isi / skala')]:
        p.text(x, 108.5, text, WHITE, bold=True)
    start = 0
    for i, (abbr, field, n, unit, fill, edge) in enumerate(fields):
        p.box(7 + start * 15, 52, n * 15, 19, fill, edge)
        p.text(7 + (start + n / 2) * 15, 61.5, abbr, edge, bold=True, size=8.6)
        y = 124 + 12.6 * i
        if i % 2 == 0:
            p.box(5, y - 6.3, 273, 12.6, LIGHT, 'none')
        p.text(10, y, field, align='left')
        p.text(111, y, str(start) if n == 1 else f'{start}–{start + n - 1}', NAVY, bold=True)
        p.text(162, y, str(n), SLATE)
        p.text(235, y, unit)
        start += n
    p.line((5, 245), (278, 245), color=RULE)
    p.text(141.5, 256, 'Waktu kirim: (18 × 10 bit) / 115.200 bit/s = 1,56 ms', NAVY, bold=True)
    p.text(141.5, 274, 'Uji codec PICK  ·  Rata-rata 11,3 µs', TEAL, bold=True, size=9.5)
    p.text(141.5, 291, '1.000/1.000 valid  ·  500/500 paket korup ditolak')
    p.save('g2_4_uart18_frame')


if __name__ == '__main__':
    orientation()
    yolo()
    controller()
    uart()
    # g3_4_kinematics_axes.png is rendered directly from the production STEP assembly
    # by generate_g3_4_cad_kinematics.py (run via Tools\build123d\Scripts\python.exe).
