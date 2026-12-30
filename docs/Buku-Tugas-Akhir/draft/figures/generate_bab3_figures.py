"""Bab III schematics for Polibatam A5. Run: fig-kit run generate_bab3_figures.py

Requires PyMuPDF and IBM Plex Sans (set PLEX_FONT_DIR for other font locations).
Layout uses PDF points at final print size. These are design diagrams, not test data.
"""

import os
from collections.abc import Callable
from itertools import pairwise
from math import hypot
from pathlib import Path

import pymupdf as pdf

OUT = Path(__file__).resolve().parent
FONTS = Path(os.environ.get("PLEX_FONT_DIR", Path.home() / "AppData/Local/Microsoft/Windows/Fonts"))
FACES = [pdf.Font(fontfile=str(FONTS / f"IBMPlexSans-{w}.ttf")) for w in ("Regular", "SemiBold")]
WIDTH = 100 * 72 / 25.4
MID = WIDTH / 2
NAVY, SLATE, RULE, WHITE = "1B365D", "475569", "CBD5E1", "FFFFFF"
BLUE, TEAL, AMBER, RED = "1D5FA7", "0D7A6D", "B86B14", "B42318"
ICE, MINT, SAND, ROSE = "EEF4FC", "EBF7F5", "FDF4E7", "FEF3F2"
Point = tuple[float, float]


def rgb(hexcode: str) -> tuple[float, ...]:
    return tuple(c / 255 for c in bytes.fromhex(hexcode))


class Diagram:
    def __init__(self, page: pdf.Page):
        self.page: pdf.Page = page
        for i, face in enumerate(FACES):
            page.insert_font(fontname=f"F{i}", fontbuffer=face.buffer)

    def text(self, x: float, y: float, value: str, size: float = 8.5, color: str = NAVY,
             bold: bool = False, align: str = "center", width: float = WIDTH) -> None:
        face = FACES[int(bold)]
        length = face.text_length(value, fontsize=1) * size
        start = x - length * {"left": 0, "center": 0.5, "right": 1}[align]
        if length > width or start < 2 or start + length > WIDTH - 2 or size < 8:
            raise ValueError(f"{value}: {length:.1f} pt in {width:.1f} pt, x = {start:.1f}")
        if not all(face.has_glyph(ord(c)) for c in value):
            raise ValueError(f"Missing glyph: {value}")
        self.page.insert_text((start, y + size * 0.34), value, fontsize=size,
                              fontname=f"F{int(bold)}", color=rgb(color))

    def box(self, x: float, y: float, w: float, h: float, fill: str,
            stroke: str | None = None, radius: float = 0) -> None:
        self.page.draw_rect((x, y, x + w, y + h), fill=rgb(fill), width=0.8,
                            color=rgb(stroke) if stroke else None, radius=radius or None)

    def dot(self, x: float, y: float, r: float, color: str, fill: str = WHITE) -> None:
        self.page.draw_circle((x, y), r, color=rgb(color), width=1, fill=rgb(fill))

    def line(self, *points: Point, color: str = SLATE, weight: float = 0.85,
             dashed: bool = False, arrow: bool = False, both: bool = False) -> None:
        self.page.draw_polyline(list(points), color=rgb(color), width=weight, lineJoin=1,
                                dashes="[3 2.3] 0" if dashed else None)
        if arrow or both:
            self.head(points[-2], points[-1], color)
        if both:
            self.head(points[1], points[0], color)

    def head(self, start: Point, tip: Point, color: str, scale: float = 1) -> None:
        x, y = tip
        dx, dy = x - start[0], y - start[1]
        d = hypot(dx, dy)
        a, b = scale * dx / d, scale * dy / d
        corners = [(x - 4.2 * a + i * 2.2 * b, y - 4.2 * b - i * 2.2 * a) for i in (-1, 1)]
        self.page.draw_polyline([tip, *corners], closePath=True, color=None, fill=rgb(color))


def vmodel(d: Diagram) -> None:
    # Bab III, Table 3.1 and sections 3.7–3.8. The right leg is a plan, not a pass claim.
    d.text(66, 11, "Perancangan & Dekomposisi", 9.1, BLUE, True)
    d.text(WIDTH - 66, 11, "Verifikasi & Kualifikasi", 9.1, TEAL, True)
    for x, ink in [(4, BLUE), (WIDTH - 129, TEAL)]:
        d.line((x, 21), (x + 125, 21), color=ink, weight=1.15)

    levels = [
        (84, 50, ("Kebutuhan sistem", "Studi literatur", "Bab I–II"),
         ("Sel terintegrasi", "INT-01..03", "Subbab 3.8")),
        (105, 107, ("Arsitektur sistem", "Vision, elektrikal,", "mekanikal, firmware, PLC"),
         ("Uji antarmuka", "UART/CDC · PB11/PG11", "PICK/STATUS/ABORT")),
        (126, 164, ("Rancangan subsistem", "Dataset, vision, mekanik,", "elektrikal dan gerak", "Subbab 3.2–3.6"),
         ("Kualifikasi subsistem", "Vision 7 fase · RTT A1–A6", "AS5600/LUT · AQ-01..03", "Subbab 3.7")),
    ]
    apex = (MID, 207)
    for right, ink in [(False, BLUE), (True, TEAL)]:
        leg = [(WIDTH - x if right else x, y) for x, y, _, _ in levels] + [apex]
        if right:
            leg.reverse()
        d.line(*leg, color=ink, weight=2)
        for p, q in pairwise(leg):
            d.head(p, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), ink, 1.65)
    for x, y, left, right in levels:
        d.line((x + 7, y), (WIDTH - x - 7, y), dashed=True, both=True)
        for center, position, lines, ink, tint in [
            (x / 2, x, left, BLUE, ICE), (WIDTH - x / 2, WIDTH - x, right, TEAL, MINT),
        ]:
            d.dot(position, y, 4, ink, tint)
            for i, value in enumerate(lines):
                d.text(center, y + (i - (len(lines) - 1) / 2) * 11.5, value,
                       8.6 if i == 0 else 8.1, NAVY if i == 0 else SLATE, i == 0, width=x - 8)
    d.box(MID - 77, 207, 154, 35, SAND, AMBER, 0.07)
    d.text(MID, 218, "Implementasi subsistem", 9.4, NAVY, True)
    d.text(MID, 231, "Redesain CAD & FEA PLA+", 8.8)


def pipeline(d: Diagram) -> None:
    # Table 3.8: default host policy, without --pick-pass. Only PICK enters the FIFO.
    def stage(n: int, y: float, title: str, main: str, detail: str) -> None:
        d.dot(14, y, 8, BLUE, ICE)
        d.text(14, y, str(n), 9.5, BLUE, True)
        d.text(29, y, title, 9.2, NAVY, True, "left", 58)
        d.text(93, y - 5.6, main, 8.7, NAVY, True, "left", 185)
        d.text(93, y + 6, detail, 8.25, SLATE, False, "left", 185)

    stages = [
        ("Akuisisi", "Hikrobot MV-CE050-30UC · MVS SDK", "1296 × 972 · BayerGR8 · binning 2×2 · 8 ms"),
        ("Deteksi", "YOLO26n · FP32 · CUDA Graph", "Input 640 px · confidence 0,55 · IoU 0,45"),
        ("Orientasi", "ROI → BG_DIFF/Otsu → PCA + taper_mass", "Sudut kompas CW · arah atas = 0°"),
        ("Tracking", "ConveyorTracker · one-shot", "Median sirkular · jendela 5 frame"),
    ]
    for i, row in enumerate(stages):
        y = 18 + 35 * i
        stage(i + 1, y, *row)
        d.line((14, y + 9), (14, y + 25), color=BLUE, arrow=True)
        d.line((29, y + 17.5), (WIDTH - 5, y + 17.5), color=RULE, weight=0.6)
    d.dot(14, 158, 8, BLUE, ICE)
    d.text(14, 158, "5", 9.5, BLUE, True)
    d.text(29, 158, "Keputusan QC", 9.2, NAVY, True, "left")
    d.text(WIDTH - 5, 158, "Saat objek melewati garis inspeksi", 8.25, SLATE, False, "right")

    lanes = [
        (MID - 93, TEAL, MINT, "Elco_Benar", "|dev| < 15°", "PASS", "Tanpa PICK"),
        (MID, AMBER, SAND, "Elco_Salah", "|dev| ≥ 15°", "PICK_REORIENT", "Koreksi sumbu R"),
        (MID + 93, RED, ROSE, "Bukan_Kapasitor", "Kelas 0", "PICK_REJECT", "Tanpa rotasi"),
    ]
    d.line((14, 167), (14, 174), (MID + 93, 174))
    for x, ink, fill, label, test, action, note in lanes:
        d.line((x, 174), (x, 185), arrow=True)
        d.box(x - 44, 185, 88, 61, fill, ink, 0.04)
        d.text(x, 195, label, 8.6, NAVY, True)
        d.text(x, 207, test, 8.2, SLATE)
        d.line((x - 36, 216), (x + 36, 216), color=ink, weight=0.55)
        d.text(x, 225, action, 8.7, NAVY if ink == AMBER else ink, True)
        d.text(x, 237, note, 8.2)
    d.line((MID + 93, 246), (MID + 93, 256), (14, 256), (14, 268), color=BLUE, arrow=True)
    d.line((MID, 246), (MID, 256), color=BLUE)
    d.dot(MID, 256, 1.2, BLUE, BLUE)
    stage(6, 278, "Posisi & FIFO", "Homografi 3×3 · piksel → mm", "FIFO host · maxlen = 16 · satu PICK saat READY")
    d.line((14, 287), (14, 304), color=BLUE, arrow=True)
    d.line((29, 296), (WIDTH - 5, 296), color=RULE, weight=0.6)
    stage(7, 314, "Frame UART", "18 B termasuk CRC16-CCITT · 115200 8N1", "USART2 atau USB-CDC → STM32H723")


def electrical(d: Diagram) -> None:
    # wiring.md sections 2–7: J64 is switched 24 V, not a 3.3 V pin header.
    # Only the relay signal paths are isolated; the board and input side share 0 V.
    d.box(4, 4, WIDTH - 8, 27, WHITE, NAVY, 0.07)
    d.text(36, 17, "PC host", 9.2, NAVY, True)
    d.line((64, 17), (90, 17), color=BLUE, both=True)
    d.text(182, 17, "USART2 · PD5/PD6  atau  USB-CDC", 9, NAVY, True)
    d.line((MID, 31), (MID, 42), color=BLUE, both=True)
    d.box(4, 42, WIDTH - 8, 93, ICE, BLUE)
    d.text(13, 53, "Logika 3,3 V", 9.2, BLUE, True, "left")
    d.text(WIDTH - 13, 53, "SKR Octopus Pro V1.1", 9, NAVY, True, "right")
    d.box(12, 66, 92, 60, WHITE, BLUE, 0.04)
    d.text(58, 84, "STM32H723ZET6", 9, NAVY, True)
    d.text(58, 98, "I2C1 / I2C4", 8.3)
    d.text(58, 110, "GPIO · SPI1", 8.3)
    for i, label in enumerate(("AS5600 X · I2C1 PB8/PB9", "AS5600 Z · I2C4 PB6/PB7",
                               "PC5 ← EL357C ← J40 · Probe Z 12 V", "E-Stop · J34/PG15 · aktif-LOW")):
        y = 72 + 16 * i
        d.line((121, y), (104, y), color=SLATE, arrow=True, both=i < 2)
        d.text(127, y, label, 8.5, RED if i == 3 else NAVY, i == 3, "left", 146)
    d.line((58, 126), (58, 149), color=BLUE, arrow=True)
    d.text(68, 142, "SPI1 · STEP/DIR/ENN", 8.1, NAVY, True, "left")
    d.box(4, 149, WIDTH - 8, 51, SAND, AMBER)
    d.text(13, 160, "Daya 24 V · MAIN POWER", 9, NAVY, True, "left")
    d.text(WIDTH - 13, 160, "3 × TMC2240", 9, NAVY, True, "right")
    for i, (socket, motor) in enumerate((("X · MOTOR0", "NEMA 17"), ("Z · MOTOR1", "NEMA 17"),
                                         ("R · MOTOR2_1", "NEMA 11"))):
        x = MID + (i - 1) * 90
        d.text(x, 175, socket, 8.7, NAVY, True)
        d.text(x, 188, motor, 8.4, SLATE)
        if i != 2:
            d.line((x + 45, 170), (x + 45, 193), color=AMBER, weight=0.5)

    d.text(MID, 211, "Batas isolasi galvanik", 8.7, SLATE, True)
    d.box(4, 221, 133, 67, SAND)
    d.box(4, 289, 133, 44, ICE)
    d.box(147, 221, WIDTH - 151, 112, SAND)
    d.line((MID, 218), (MID, 333), dashed=True)
    d.text(70.5, 231, "SKR · J64 HE0–HE3", 8.9, NAVY, True)
    d.text(213, 231, "PLC Panasonic FP0H-C32T · 24 V", 8.9, NAVY, True)
    d.text(70.5, 244, "Relai 4 kanal · 24 V · aktif-LOW", 8.1, SLATE)
    d.text(213, 244, "Kontak NO · input PLC", 8.1, SLATE)

    def relay(y: float, direction: int, ink: str) -> None:
        # Draw the coil and NO contact on opposite sides, never a wire through the barrier.
        def at(offset: float) -> float:
            return MID + direction * offset

        d.line((at(-36), y), (at(-22), y), color=ink, arrow=True)
        d.box(at(-16) - 5, y - 3, 10, 6, WHITE, ink)
        d.line((at(-10), y), (at(10), y), dashed=True, color=SLATE, weight=0.6)
        d.line((at(12), y), (at(20), y - 3.7), color=ink)
        d.line((at(21), y), (at(36), y), color=ink, arrow=True)
        for offset in (12, 21):
            d.dot(at(offset), y, 1.1, ink)

    for y, gpio, signal in [(258, "PB11 · HE3− · CH4", "X3 · Ready"), (270, "PA3 · HE1− · CH2", "X4 · Vakum")]:
        d.text(13, y, gpio, 8.5, NAVY, True, "left")
        relay(y, 1, TEAL)
        d.text(182, y, signal, 8.5, NAVY, True, "left")
    d.text(13, 281, "PA0·HE0− / PB0·HE2−", 8, SLATE, False, "left")
    d.text(182, 281, "X0 Cap · X2 NonCap", 8, SLATE, False, "left")
    d.line((147, 288), (WIDTH - 4, 288), color=WHITE, weight=1.5)
    d.text(70.5, 300, "Kontak kering · COM/NO", 8.4, NAVY, True)
    d.text(213, 300, "Relai panel (Y004)", 8.4, NAVY, True)
    d.text(13, 313, "J33/PG11", 8.6, BLUE, True, "left")
    relay(313, -1, BLUE)
    d.text(182, 313, "Output Y004", 8.5, NAVY, True, "left")
    d.text(13, 325, "LOW saat terhubung ke GND", 8, SLATE, False, "left")
    d.text(182, 325, "Objek siap", 8, SLATE, False, "left")


def fsm(d: Diagram) -> None:
    # xz_sequencer.c: live cycle, require_plc_trigger=true, dry_run=false.
    states = [
        ("READY", "PICK diterima"),
        ("MOVE_X_PICK", "X ke titik ambil"),
        ("WAIT_PLC", "PG11 LOW · 8 ms"),
        ("MOVE_Z_PICK_DOWN", "Z turun"),
        ("VACUUM_GRIP", "PA3 HIGH · 150 ms"),
        ("MOVE_Z_PICK_UP", "Z naik"),
        ("ROTATE_R", "Jika koreksi ≠ 0°"),
        ("MOVE_X_PLACE", "Bin PASS / REJECT"),
        ("MOVE_Z_PLACE_DOWN", "Z turun"),
        ("VACUUM_RELEASE", "PA3 LOW · 100 ms"),
        ("MOVE_Z_PLACE_UP", "Z naik"),
        ("RETURN_STANDBY", "Z aman, R balik, X siaga"),
    ]
    for y, height, status, ink, tint in [(4, 62, "PB11 = HIGH", TEAL, MINT), (68, 188, "PB11 = LOW", BLUE, ICE)]:
        d.box(4, y, 19, height, tint)
        length = FACES[1].text_length(status, fontsize=1) * 8.5
        d.page.insert_text((16.5, y + (height + length) / 2), status, fontsize=8.5,
                           color=rgb(ink), fontname="F1", rotate=90)
    for i, (state, note) in enumerate(states):
        y = 14 + 21 * i
        ink, tint = (TEAL, MINT) if i < 3 else (BLUE, ICE)
        d.box(42, y - 7.2, 115, 14.4, tint, ink, 0.16)
        d.text(99.5, y, state, 8.45, NAVY, True, width=109)
        d.text(165, y, note, 8.25, NAVY if i in (4, 9) else SLATE, i in (4, 9), "left", 96)
        if i < len(states) - 1:
            d.line((99.5, y + 7.5), (99.5, y + 13.4), arrow=True)
    d.line((42, 245), (31, 245), (31, 14), (42, 14), color=TEAL, arrow=True)
    d.line((157, 56), (162, 56), (162, 66.5), (275, 66.5), (275, 259),
           (99.5, 259), (99.5, 252.5), color=SLATE, dashed=True, arrow=True)
    timeout = "10 s tanpa pemicu → CANCELLED"
    length = FACES[1].text_length(timeout, fontsize=1) * 8.1
    d.box(268, 161 - length / 2 - 3, 13, length + 6, WHITE)
    d.page.insert_text((272, 161 - length / 2), timeout, rotate=270, fontname="F1",
                       fontsize=8.1, color=rgb(SLATE))
    d.text(MID, 268, "Dari semua state", 8.3, RED, True)
    d.line((MID, 274), (MID, 281), color=RED, arrow=True)
    d.box(4, 281, WIDTH - 8, 54, ROSE, RED, 0.045)
    d.text(MID, 290, "FAULT / ABORT", 9.2, RED, True)
    d.text(MID, 302, "Following Error, TMC fault atau CMD_ABORT → FAULT", 8.3)
    d.text(MID, 313, "E-Stop (PG15) → ESTOP → FAULT saat dilepas", 8.3)
    d.text(MID, 326, "ENN HIGH · PA3 LOW · PB11 LOW  |  Pemulihan: HOME", 8.3, NAVY, True)


def render(stem: str, height: float, draw: Callable[[Diagram], None]) -> None:
    with pdf.open() as doc:
        page = doc.new_page(width=WIDTH, height=height)
        draw(Diagram(page))
        doc.subset_fonts()
        doc.save(OUT / f"{stem}.pdf", garbage=4, deflate=True)
    with pdf.open(OUT / f"{stem}.pdf") as master:
        pixmap = master[0].get_pixmap(dpi=300)
        pixmap.save(OUT / f"{stem}.png")
        print(f"{stem}: 100 × {height * 25.4 / 72:.2f} mm, {pixmap.width} × {pixmap.height} px")


if __name__ == "__main__":
    # Superseded by 600 DPI LaTeX TikZ renders (IEEE monochrome + muted slate-blue):
    # g3_1_vmodel.png, g3_2_vision_pipeline.png, g3_3_electrical.png, g3_4_fsm.png.
    # Guarded so accidental re-runs do not overwrite the TikZ publication figures.
    raise SystemExit("Superseded by LaTeX TikZ renders; refusing to overwrite g3_1..g3_4 PNGs.")
