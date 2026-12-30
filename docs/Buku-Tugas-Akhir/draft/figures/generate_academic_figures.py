"""Render Bab II at 100 mm: fig-kit run generate_academic_figures.py (Python 3.12+)."""

import csv
import hashlib
import json
from binascii import crc_hqx
from contextlib import chdir
from math import cos, radians, sin, sqrt
from pathlib import Path
from statistics import mean
from typing import Literal, final

import figkit
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyArrowPatch, Polygon, Rectangle

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
RECORD = Path('docs/testing/records/vision_system_full_qualification_20261219')
STRESS = RECORD / 'phase6_tracker_homography_uart_stress.csv'
ANGLES = RECORD / 'phase5_360_angle_sweep_144.csv'
SUMMARY = RECORD / 'summary.json'
VISION = Path('VisionSystem/04_Source_Code/utils')
BOARD = Path('MotorControls/MotionFirmware/Apps/xz_firmware/Inc')
DPI = 300
WIDTH = 100 * 72 / 25.4
NAVY, INK, SLATE = '#1B365D', '#1E293B', '#475569'
BLUE, TEAL, AMBER, RED = '#1D5FA7', '#0D7A6D', '#B86B14', '#B42318'
LIGHT, ICE, MINT, SAND = '#F8FAFC', '#EEF4FC', '#EBF7F5', '#FDF4E7'
RULE, GREY, WHITE = '#CBD5E1', '#94A3B8', '#FFFFFF'
Point = tuple[float, float]


def samples(path: Path) -> list[dict[str, str]]:
    with (ROOT / path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def decimal(value: float, digits: int = 2) -> str:
    return f'{value:.{digits}f}'.replace('.', ',')


@final
class Plate:
    """Draw in print points, with the origin at the top left of the page."""

    def __init__(self, height: float):
        # figkit.save adds 0.03 inches of padding on each side of the axes.
        pad = 0.03 * 72
        self.fig = Figure(figsize=((WIDTH - 2 * pad) / 72, (height - 2 * pad) / 72),
                          dpi=DPI, facecolor=WHITE)
        self.canvas = FigureCanvasAgg(self.fig)
        self.ax = self.fig.add_axes((0, 0, 1, 1), xlim=(pad, WIDTH - pad), ylim=(height - pad, pad))
        self.ax.set_axis_off()

    def text(self, x: float, y: float, s: str, color: str = INK, *,
             size: float = 8.3, bold: bool = False,
             align: Literal['left', 'center', 'right'] = 'center') -> None:
        _ = self.ax.text(x, y, s, color=color, fontsize=size, fontfamily=['IBM Plex Sans', 'DejaVu Sans'],
                         fontweight='bold' if bold else 'normal', ha=align, va='center',
                         linespacing=1.25, zorder=3)

    def heading(self, y: float, title: str, detail: str = '') -> None:
        self.text(5, y, title, NAVY, size=9.5, align='left', bold=True)
        if detail:
            self.text(278, y, detail, SLATE, align='right')

    def box(self, x: float, y: float, w: float, h: float, fill: str = WHITE,
            edge: str = SLATE, lw: float = 0.65) -> None:
        _ = self.ax.add_patch(Rectangle((x, y), w, h, fc=fill, ec=edge, lw=lw))

    def dot(self, x: float, y: float, r: float, fill: str, edge: str = 'none') -> None:
        _ = self.ax.add_patch(Circle((x, y), r, fc=fill, ec=edge, lw=0.7))

    def line(self, *points: Point, color: str = SLATE, lw: float = 0.7,
             dashed: bool = False, fill: str = 'none') -> None:
        _ = self.ax.add_patch(Polygon(points, closed=fill != 'none', facecolor=fill,
                                      edgecolor=color, lw=lw, joinstyle='round',
                                      linestyle='--' if dashed else '-'))

    def rule(self, y: float) -> None:
        self.line((5, y), (278, y), color=RULE)

    def arrow(self, start: Point, end: Point, color: str = NAVY, *,
              both: bool = False, lw: float = 0.95) -> None:
        _ = self.ax.add_patch(FancyArrowPatch(start, end, arrowstyle='<|-|>' if both else '-|>',
                                              color=color, mutation_scale=7.8,
                                              shrinkA=0, shrinkB=0, lw=lw))

    def save(self, stem: str, source: Path, *references: Path) -> None:
        renderer = self.canvas.get_renderer()
        labels = self.ax.texts
        boxes = [text.get_window_extent(renderer) for text in labels]
        for i, box in enumerate(boxes):
            if not (self.fig.bbox.contains(box.x0, box.y0) and self.fig.bbox.contains(box.x1, box.y1)):
                raise ValueError(f'{stem}: clipped label {labels[i].get_text()}')
            for j in range(i):
                if box.overlaps(boxes[j]):
                    raise ValueError(f'{stem}: {labels[i].get_text()} / {labels[j].get_text()}')
        with chdir(ROOT):
            hashes = {p.as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in references}
            _ = figkit.save(self.fig, OUT / stem, formats=('pdf', 'png'), dpi=DPI,
                            source_data=source, metadata={'references_sha256': hashes})
        print(stem)


def polar(center: Point, radius: float, angle: float) -> Point:
    """Compass angle in the image plane: up is zero, clockwise is positive."""
    a = radians(angle)
    return center[0] + radius * sin(a), center[1] - radius * cos(a)


def arc(center: Point, radius: float, start: float, end: float) -> list[Point]:
    return [polar(center, radius, start + (end - start) * i / 64) for i in range(65)]


def capacitor(p: Plate) -> None:
    # The shorter lead meets the cathode stripe. Image v increases downwards.
    c = (78, 109)
    a = radians(-35)
    dx, dy = 1.28 * cos(a), 1.28 * sin(a)

    def local(x: float, y: float) -> Point:
        return c[0] + x * dx - y * dy, c[1] + x * dy + y * dx

    def sleeve(x1: float, x2: float, y1: float, y2: float, fill: str) -> None:
        p.line(local(x1, y1), local(x2, y1), local(x2, y2), local(x1, y2),
               color='none', fill=fill)

    for y, length in [(-7, 61), (7, 72)]:
        p.line(local(24, y), local(length, y), color=SLATE, lw=2.6)
        p.line(local(24, y - 0.4), local(length, y - 0.4), color=RULE, lw=0.8)
    p.line(*(local(x, y) for x, y in [(-39, -13), (-36, -17), (26, -17), (30, -13),
                                      (30, 13), (26, 17), (-36, 17), (-39, 13)]),
           fill=NAVY, color=INK)
    sleeve(-36, 26, -15, -13, '#42668D')
    sleeve(-36, 26, -12, -4, MINT)
    sleeve(-36, 26, 5, 11, '#284873')
    sleeve(-36, 26, 13, 16, '#142C4B')
    for x in (-30, -18, -6, 6, 18):
        sleeve(x, x + 6, -9, -7.3, TEAL)
    for x in (-36, 22, 26, 29):
        p.line(local(x, -15 if x != 29 else -13), local(x, 15 if x != 29 else 13),
               lw=1.2, color=GREY)
    p.line((78, 33), c, (163, 109), dashed=True, color=GREY)
    p.line(local(-53, 0), local(78, 0), lw=2.8, color=WHITE)
    p.arrow(local(-53, 0), local(78, 0), BLUE, lw=1.4)
    p.dot(*c, 2.7, WHITE, BLUE)
    curve = arc(c, 57, 0, 55)
    p.line(*curve[:-4], lw=3, color=WHITE)
    p.line(*curve[:-4], lw=1.3, color=TEAL)
    p.arrow(curve[-5], curve[-1], TEAL, lw=1.2)
    p.text(78, 25, '0°', TEAL, bold=True, size=10)
    p.text(111, 33, '+ψ = 55°', TEAL, bold=True, size=10)
    p.text(*local(86, 0), 'e₁', BLUE, bold=True, size=11)
    p.text(*local(61, -14), '−', NAVY, bold=True, size=11)
    p.text(*local(72, 14), '+', NAVY, bold=True, size=11)
    p.line((7, 78), (33, 78), local(-15, -8), lw=0.75)
    p.dot(*local(-15, -8), 1.8, TEAL)
    p.text(7, 70, 'Strip negatif', align='left', size=9)
    p.arrow((12, 27), (43, 27), lw=0.85)
    p.arrow((12, 27), (12, 50), lw=0.85)
    p.text(50, 27, 'u', NAVY, bold=True, size=9)
    p.text(21, 47, 'v', NAVY, bold=True, size=9)
    p.text(170, 109, 'u', SLATE, size=9)
    p.text(139, 122, 'θ = −35°', SLATE, size=9.5)
    p.line(*arc(c, 47, 55, 90), color=SLATE)


def grid(p: Plate, x: float, skew: bool) -> None:
    # Illustrative projective grid and its rectified counterpart, not a camera calibration.
    def point(i: int, j: int) -> Point:
        t = j / 4
        if skew:
            t = 0.65 * t / (1 - 0.35 * t)
        return x + (i - 2) * 18 * (0.65 + 0.35 * t if skew else 1), 31 + 64 * t

    p.line(point(0, 0), point(4, 0), point(4, 4), point(0, 4), fill=LIGHT, color=GREY)
    for i in range(1, 4):
        p.line(point(i, 0), point(i, 4), color=GREY, lw=0.65)
        p.line(point(0, i), point(4, i), color=GREY, lw=0.65)
    for i in range(5):
        for j in range(5):
            p.dot(*point(i, j), 1.25, NAVY)
    p.dot(*point(3, 1), 3.5, WHITE, TEAL)
    p.dot(*point(3, 1), 1.9, TEAL)


def homography() -> None:
    p = Plate(134)
    errors = [float(r['abs_err']) for r in samples(STRESS) if r['test_type'] == 'homography_3x3']
    rms = sqrt(mean(e * e for e in errors))
    for x, title, label, skew in [(44, 'Citra kamera', '(u, v) piksel', True),
                                  (239, 'Bidang konveyor', '(X, Y) mm', False)]:
        p.text(x, 14, title, NAVY, bold=True, size=9.4)
        grid(p, x, skew)
        p.text(x, 112, label, NAVY, bold=True, size=9.4)
    p.text(141.5, 44, 'H (3 × 3)', BLUE, bold=True, size=11)
    p.arrow((86, 59), (197, 59), BLUE, lw=1.5)
    p.text(141.5, 74, 'λ[X, Y, 1]ᵀ = H[u, v, 1]ᵀ', size=9)
    p.text(141.5, 105, f'RMS = {decimal(rms, 4)} mm', TEAL, bold=True, size=9.3)
    p.text(141.5, 119, f'Uji sintetis: {len(errors)} titik', SLATE)
    p.save('g2_1_homography_plane', STRESS)


def orientation() -> None:
    p = Plate(181)
    capacitor(p)
    for y, title, body in [
        (22, 'Acuan 0°', 'Kaki ke atas (BENAR).'),
        (57, 'Sumbu utama PCA', 'Dua arah: ±e₁.'),
        (92, 'taper_mass ≥ 1,45', 'Ujung dengan massa\npiksel lebih kecil\nmenunjukkan kaki.'),
        (148, 'Sudut kompas +ψ', 'Searah jarum jam (CW).'),
    ]:
        p.text(184, y, title, NAVY, bold=True, align='left', size=9.3)
        p.text(184, y + (26 if '\n' in body else 14), body, align='left', size=8.5)
    p.save('g2_2_elco_orientation_pca', VISION / 'angle_calculator.py')


def angle_comparison() -> None:
    p = Plate(170)
    sweep = [float(r['abs_err_deg']) for r in samples(ANGLES)]
    for x, discrete in [(71, True), (212, False)]:
        c = (x, 78)
        p.text(x, 12, '4 kelas diskret' if discrete else 'PCA kontinu [0°, 360°)',
               NAVY, bold=True, size=9.5)
        p.text(x, 30, '0°', SLATE)
        p.dot(*c, 38, WHITE, GREY)
        if discrete:
            p.line(c, *arc(c, 38, 45, 135), fill=SAND, color=AMBER)
            for angle in (0, 90, 180, 270):
                p.arrow(c, polar(c, 37, angle), AMBER if angle == 90 else SLATE, lw=1.2)
            for angle in (225, 315):
                p.line(c, polar(c, 38, angle), color=GREY, dashed=True)
            p.line(*arc(c, 25, 55, 90), color=AMBER, lw=1.2)
            p.text(x + 52, 78, '90°', INK, bold=True, size=9)
        else:
            for angle in range(0, 360, 10):
                p.line(polar(c, 32 if angle % 90 == 0 else 35, angle),
                       polar(c, 38, angle), lw=0.7, color=SLATE)
            p.line(c, polar(c, 32, 0), color=SLATE, dashed=True)
            p.line(*arc(c, 25, 0, 55), color=TEAL, lw=1.25)
        p.text(x + 45, 47, '55°', BLUE, bold=True, size=9)
        p.arrow(c, polar(c, 38, 55), BLUE, lw=1.6)
        p.dot(*c, 2.2, NAVY)
    p.text(71, 134, 'Batas kuantisasi ±45°', NAVY, bold=True, size=9.3)
    p.text(71, 153, '55° → 90° (error +35°)', size=9)
    p.text(212, 134, 'Target |error| ≤ 2,5°', TEAL, bold=True, size=9.3)
    p.text(212, 153, f'Maks. uji {decimal(max(sweep), 3)}° (n = {len(sweep)})', size=9)
    p.save('g2_3_angle_discretization_vs_pca', ANGLES, VISION / 'angle_calculator.py')


def yolo() -> None:
    p = Plate(230)
    p.heading(9, 'YOLO26n', 'Masukan RGB 640 × 640 × 3')
    p.line((163, 9), (120, 9), (120, 20), (63, 20), color=SLATE)
    p.arrow((63, 20), (63, 25), SLATE, lw=0.8)
    p.text(63, 32, 'Backbone CSPDarknet', NAVY, bold=True)
    p.text(203, 32, 'Fusi PAN-FPN', NAVY, bold=True)
    p.text(63, 43, 'C3k2 · SPPF · C2PSA', SLATE)
    p.text(160, 44, 'Top-down', BLUE)
    p.text(244, 44, 'Bottom-up', TEAL)
    # P3/8, P4/16, P5/32 (ultralytics/cfg/models/26/yolo26.yaml, layers 4/6/10).
    for i, size in enumerate((80, 40, 20)):
        y = 65 + i * 33
        half = 11 - 2.5 * i
        for d in (4, 2, 0):
            p.box(23 - half + d, y - half - d, 2 * half, 2 * half, ICE, BLUE, 0.65)
        for k in (-0.5, 0, 0.5):
            p.line((23 + k * half, y - half), (23 + k * half, y + half), color=GREY, lw=0.4)
            p.line((23 - half, y + k * half), (23 + half, y + k * half), color=GREY, lw=0.4)
        p.text(45, y, f'P{i + 3}', NAVY, bold=True, align='left')
        p.text(68, y, f'{size} × {size}', align='left')
        p.arrow((108, y), (137, y), SLATE, lw=0.8)
        p.box(138, y - 8, 44, 16, ICE, BLUE)
        p.text(160, y, 'P5' if i == 2 else 'Concat', BLUE, bold=True, size=8)
        p.arrow((183, y), (221, y), SLATE, lw=0.8)
        p.box(222, y - 8, 44, 16, MINT, TEAL)
        p.text(244, y, 'P3' if i == 0 else 'Concat', TEAL, bold=True, size=8)
        p.line((266, y), (275, y), color=NAVY)
        p.dot(275, y, 1.4, NAVY)
        if i != 2:
            p.arrow((23, y + half + 1), (23, y + 33 - half - 2.5), SLATE, lw=0.8)
            p.arrow((160, y + 24), (160, y + 9), BLUE)
            p.arrow((244, y + 9), (244, y + 24), TEAL)
            p.text(147, y + 16.5, '×2', BLUE, size=8)
            p.text(257, y + 16.5, '÷2', TEAL, size=8)
    p.line((275, 65), (275, 154), (70, 154), color=NAVY, lw=0.95)
    p.text(6, 154, 'Dual Head', NAVY, bold=True, align='left', size=9)
    p.dot(212, 154, 1.5, NAVY)
    for x, title, mode, detail, fill, color in [
        (70, 'Pelatihan', 'One-to-many · STAL', 'Makalah: MuSGD\nPenelitian ini: AdamW', LIGHT, NAVY),
        (212, 'Inferensi', 'One-to-one · end-to-end', 'Tanpa NMS dan DFL\nBounding box, skor, kelas', MINT, TEAL),
    ]:
        p.arrow((x, 154), (x, 166))
        p.box(x - 65, 167, 130, 57, fill, color)
        p.text(x, 178, title, color, bold=True, size=9.3)
        p.text(x, 191, mode)
        p.text(x, 210, detail, SLATE, size=8)
    p.save('g2_4_yolo26_architecture', VISION.parent / '1_train.py')


def controller() -> None:
    p = Plate(334)
    for x, name, detail in [(70, 'PC host', 'USART2 · PD5/PD6\natau USB-CDC · PA11/PA12'),
                            (213, 'SEGGER RTT', 'SWD · J72\nCh1 · 500 Hz (diagnostik)')]:
        p.box(x - 65, 4, 130, 40, LIGHT, GREY)
        p.text(x, 13, name, NAVY, size=9.3, bold=True)
        p.text(x, 31, detail)
    p.arrow((70, 45), (70, 58), both=True)
    p.arrow((213, 58), (213, 45))
    p.box(5, 59, 273, 49, ICE, NAVY, 0.9)
    # Schematic package, not a physical pin map.
    for i in range(8):
        offset = 69.5 + i * 4
        for a, b in ((10, 15), (45, 50)):
            p.line((a, offset), (b, offset), color=SLATE, lw=1.4)
            p.line((offset - 53.5, a + 53.5), (offset - 53.5, b + 53.5), color=SLATE, lw=1.4)
    p.box(15, 68.5, 30, 30, NAVY, INK)
    p.dot(18, 71.5, 1, WHITE)
    p.text(30, 84, 'M7', WHITE, size=10, bold=True)
    p.text(163, 70, 'SKR Octopus Pro V1.1', NAVY, size=10.5, bold=True)
    p.text(163, 84, 'STM32H723ZET6 · 400 MHz', NAVY, size=9, bold=True)
    p.text(163, 98, 'Flash 512 KB    /    RAM 564 KB')
    p.arrow((70, 109), (70, 121), BLUE, both=True)
    p.arrow((213, 109), (213, 121), TEAL, both=True)
    p.box(5, 122, 130, 74, ICE, BLUE)
    p.box(148, 122, 130, 74, MINT, TEAL)
    p.text(70, 133, '3 × TMC2240', BLUE, bold=True, size=9.4)
    p.text(70, 146, 'SPI1 + STEP/DIR')
    p.text(213, 133, '2 × AS5600', TEAL, bold=True, size=9.4)
    p.text(213, 146, '12 bit · alamat 0x36')
    for x in (5, 148):
        p.line((x + 6, 155), (x + 124, 155), color=RULE)
    for y, axis, socket, timer in [(163, 'X', 'MOTOR0', 'TIM5'), (176, 'Z', 'MOTOR1', 'TIM2'),
                                    (189, 'R', 'MOTOR2_1', 'TIM23')]:
        p.text(16, y, axis, BLUE, bold=True)
        p.text(26, y, timer, align='left')
        p.arrow((55, y), (66, y), BLUE, lw=0.75)
        p.text(72, y, socket, align='left')
    for y, axis, bus, pins in [(163, 'X', 'I²C1', 'PB8/PB9'), (176, 'Z', 'I²C4', 'PB6/PB7')]:
        p.text(159, y, axis, TEAL, bold=True)
        p.text(173, y, bus, align='left')
        p.arrow((202, y), (215, y), TEAL, both=True, lw=0.75)
        p.text(222, y, pins, align='left')
    p.text(213, 189, 'LUT 256 bin · Flash MCU', TEAL, bold=True)
    p.heading(210, 'Interlock PLC 24 V', 'Isolasi galvanik')
    p.rule(220)
    p.text(5, 230, 'STM32', NAVY, bold=True, align='left')
    p.text(144, 230, 'Relay 4 kanal', NAVY, bold=True)
    p.text(278, 230, 'Panasonic FP0H-C32T', NAVY, bold=True, align='right')
    p.box(102, 239, 84, 35, SAND, AMBER)
    for y, pin, channel, address in [(248, 'J64  HE3−/PB11', 'CH4', 'X3   Ready'),
                                     (265, 'J64  HE1−/PA3', 'CH2', 'X4   Vacuum')]:
        p.text(5, y, pin, align='left')
        p.arrow((75, y), (101, y), AMBER, lw=0.85)
        p.text(118, y, channel, NAVY, bold=True)
        p.line((136, y - 6), (136, y + 6), color=AMBER, dashed=True)
        p.line((142, y), (150, y), (168, y - 5), color=SLATE, lw=0.9)
        p.line((170, y), (180, y), color=SLATE)
        for x in (150, 170):
            p.dot(x, y, 1.15, WHITE, SLATE)
        p.arrow((187, y), (207, y), AMBER, lw=0.85)
        p.text(213, y, address, align='left')
    p.text(5, 287, 'J33/PG11', NAVY, bold=True, align='left')
    p.arrow((100, 287), (56, 287), SLATE)
    p.text(144, 287, 'Kontak kering')
    p.arrow((207, 287), (188, 287), SLATE)
    p.text(213, 287, 'Y004', NAVY, bold=True, align='left')
    p.rule(300)
    p.text(6, 316, 'E-Stop firmware', RED, bold=True, align='left', size=8)
    p.arrow((82, 316), (94, 316), RED)
    p.text(98, 316, 'J34/PG15', align='left')
    p.text(151, 316, 'Z-Probe', NAVY, bold=True, align='left')
    p.arrow((195, 316), (207, 316))
    p.text(213, 316, 'J40/PC5', align='left')
    p.save('g2_5_stm32_octopus_system', Path('docs/hardware/wiring.md'), BOARD / 'xz_board.h',
           Path('docs/testing/records/as5600_post_lut_verified_20261208/README.md'))


def uart() -> None:
    p = Plate(132)
    body = bytes.fromhex('AA 55 01 01 00 01 DC 05 E8 03 00 00 00 00')
    crc = crc_hqx(body, 0xFFFF)
    frame = body + crc.to_bytes(2, 'little') + b'\r\n'
    duration = decimal(1000 * len(frame) * 10 / 115200)
    p.heading(12, 'Frame PICK', f'Little-endian · 115.200 bit/s 8N1 · {duration} ms/frame')
    fields = [
        ('Sync', 2, ICE, NAVY), ('C', 1, LIGHT, SLATE), ('ID', 2, LIGHT, SLATE),
        ('K', 1, LIGHT, SLATE), ('X', 2, ICE, BLUE), ('Y', 2, ICE, BLUE),
        ('ψ', 2, MINT, TEAL), ('κ', 2, MINT, TEAL), ('CRC', 2, SAND, AMBER), ('Akhir', 2, ICE, NAVY),
    ]
    for i, byte in enumerate(frame):
        x = 14 + 15 * i
        p.text(x, 32, str(i), SLATE, size=8)
        p.box(x - 7.5, 60, 15, 18, WHITE, GREY, 0.5)
        p.text(x, 69, f'{byte:02X}', size=8.5)
    offset = 0
    for key, n, fill, edge in fields:
        p.box(6.5 + offset * 15, 40, n * 15, 20, fill, edge)
        p.text(6.5 + (offset + n / 2) * 15, 50, key, edge, bold=True, size=8.6)
        offset += n
    p.line((6.5, 81), (6.5, 87), (216.5, 87), (216.5, 81), color=AMBER, lw=0.9)
    p.arrow((216.5, 87), (231.5, 87), AMBER)
    p.text(111.5, 98, 'CRC16-CCITT-FALSE atas byte 0–13', NAVY, bold=True, size=9)
    p.text(231.5, 98, f'0x{crc:04X}', NAVY, bold=True, size=9)
    codec = json.loads((ROOT / SUMMARY).read_bytes())['phase6_tracker_homography_uart']['uart_18b_crc16']
    avg = decimal(codec['codec_latency_us']['mean'], 1)
    ok = f"{codec['roundtrip_passed']:,}/{codec['roundtrip_total']:,}".replace(',', '.')
    rejected = f"{codec['corruption_rejected']}/{codec['corruption_total']}"
    p.text(141.5, 119, f'Uji codec {avg} µs ({ok} valid, {rejected} rusak ditolak)', SLATE, size=8.6)
    p.save('g2_6_uart18_frame', SUMMARY, VISION / 'uart_protocol.py', BOARD / 'xz_protocol.h')


if __name__ == '__main__':
    # All six Bab 2 figures (g2_1..g2_6) are now maintained as 600 DPI LaTeX TikZ renders
    # (IEEE monochrome + slate-navy #1E3A5F / terracotta #A63A2B editorial palette).
    # Guarded so accidental re-runs do not overwrite the TikZ publication figures.
    raise SystemExit("Superseded by LaTeX TikZ renders; refusing to overwrite g2_1..g2_6 PNGs.")
