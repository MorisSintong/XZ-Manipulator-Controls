"""A3, third angle, millimetres. Run with build123d Python -B drawing.py."""

from __future__ import annotations

import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

import resvg_py
from build123d import ExportSVG, import_step

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from Hardware.CAD.Production.X_Carriage_Optimal import model as m

INK, DIM, GREY, AMBER = "#152f40", "#006875", "#4c626f", "#9b3e14"
OUT = m.ARCHIVE / "renders" / "technical_drawing.svg"
NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
page = ET.Element("svg", xmlns=NS, width="420mm", height="297mm", viewBox="0 0 420 297")


def view(task):
    eye, up, x, y = task
    assembly = import_step(m.ARCHIVE / m.ASM.name)
    visible = assembly.drawing_view(eye, up=up, look_at=(0, 0, 0)).visible
    svg = ExportSVG(line_color=INK, line_weight=0.24, fit_to_stroke=False, precision=4)
    svg.add_shape(visible)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "view.svg"
        svg.write(str(path))
        tree = ET.parse(path).getroot()
    group = ET.Element("g", transform=f"translate({x} {y})")
    group.extend(tree)
    return group


def line(x, y, u, v, color=GREY, w=0.18, dash="none"):
    ET.SubElement(
        page,
        "line",
        x1=str(x),
        y1=str(y),
        x2=str(u),
        y2=str(v),
        stroke=color,
        attrib={"stroke-width": str(w), "stroke-dasharray": dash},
    )


def label(x, y, s, size=3.6, color=INK, anchor="start", weight="normal", angle=0):
    ET.SubElement(
        page,
        "text",
        x=str(x),
        y=str(y),
        fill=color,
        transform=f"rotate({angle} {x} {y})",
        attrib={
            "font-family": "Arial, sans-serif",
            "font-size": str(size),
            "text-anchor": anchor,
            "font-weight": weight,
        },
    ).text = s


def dim(a, b, base_a, base_b, offset, txt, vertical=False):
    def point(u, v):
        return (v, u) if vertical else (u, v)

    for u, v, sign in ((a, base_a, 1), (b, base_b, -1)):
        ext = 1 if offset > v else -1
        line(*point(u, v + ext), *point(u, offset + ext * 1.5), DIM, 0.16)
        pts = [
            point(u, offset),
            point(u + sign * 2.5, offset - 0.48),
            point(u + sign * 2.5, offset + 0.48),
        ]
        ET.SubElement(
            page, "polygon", points=" ".join(f"{x},{y}" for x, y in pts), fill=DIM
        )
    line(*point(a, offset), *point(b, offset), DIM, 0.22)
    label(
        *point((a + b) / 2, offset - 1.35),
        txt,
        3.65,
        DIM,
        "middle",
        "bold",
        -90 if vertical else 0,
    )


def leader(x, y, u, v, end, s):
    line(x, y, u, v, DIM, 0.23)
    line(u, v, end, v, DIM, 0.23)
    ET.SubElement(page, "circle", cx=str(x), cy=str(y), r=".65", fill=DIM)
    label(end, v - 1.5, s, 3.55, DIM, "end" if end > u else "start", "bold")


def draw():
    report = json.loads((m.ARCHIVE / "verification_report.json").read_text())
    travel = report["world_travel"]
    face, cy, cz = m.WORLD
    belt = travel["belt_x_mm"]
    gap = travel["boom_gap_mm"]
    boom = travel["rack_bottom_z_mm"] - gap
    drop = travel["lip_below_prints_mm"]
    bb = import_step(m.ARCHIVE / m.ASM.name).bounding_box()
    # Front looks from +X, left from -Y. Top has +Y to the right and +X down.
    fx, sy, bz, ty = 225 - bb.min.Y, 47 - bb.min.X, 153 + bb.max.Z, 29 - bb.min.X
    ET.SubElement(page, "rect", x="0", y="0", width="420", height="297", fill="white")
    ET.SubElement(
        page,
        "rect",
        x="7",
        y="7",
        width="406",
        height="283",
        fill="none",
        stroke=INK,
        attrib={"stroke-width": ".45"},
    )
    tasks = [
        ((1, 0, 0), (0, 0, 1), fx, bz),
        ((0, -1, 0), (0, 0, 1), sy, bz),
        ((0, 0, 1), (-1, 0, 0), fx, ty),
    ]
    with ProcessPoolExecutor(max_workers=3) as pool:
        page.extend(pool.map(view, tasks))
    for x, y, name in [
        (18, 19, "01    /    Installed datums"),
        (201, 19, "02    /    Top"),
        (18, 143, "03    /    Left side"),
        (201, 143, "04    /    Front"),
    ]:
        label(x, y, name, 4.8, INK, weight="bold")
    line(18, 24, 177, 24, INK, 0.35)
    for i, (name, value) in enumerate(
        [
            ("GT2 belt centre", f"X  {belt:.1f}"),
            ("MGN12H mounting face", f"X  {face:.1f}"),
            ("2020 boom top", f"Z  {boom:.2f}"),
            ("Rack underside", f"Z  {travel['rack_bottom_z_mm']:.2f}"),
            ("Yoke crossing", f"Z  {travel['bridge_soffit_z_mm']:.2f}"),
            ("Rack to boom clearance", f"{gap:.2f}"),
            ("Spindle from block face", f"{m.Y:.1f}"),
            ("Motor from block face", f"{m.MOTOR_Y:.1f}"),
            ("Gear centres  /  module 1.0", f"{m.CD:.1f}"),
            ("Cup lip below pinion", f"{drop:.1f}"),
        ]
    ):
        y = 32 + 8.4 * i
        color = AMBER if i == 5 else INK
        label(18, y, name, 3.85, color)
        label(175, y, value, 3.85, color, "end", "bold")
        line(18, y + 2.5, 177, y + 2.5, "#b8c5c8", 0.16)
    label(
        18,
        119,
        f"4 × M3   /   X {belt - m.SPAN:.1f} and {belt + m.SPAN:.1f}   /   Y {cy - m.POST:.2f} and {cy + m.POST:.2f}",
        3.6,
        DIM,
    )
    label(18, 125, "The full pulley path is not verified by this view.", 3.6, GREY)
    # Top: mark true rotary axes, not addendum edges or projected spacing.
    for x, y in [(fx + cy, ty + face + m.Y), (fx + cy - m.MX, ty + face + m.MOTOR_Y)]:
        line(x - 5, y, x + 5, y, DIM, 0.25, "3 1 .6 1")
        line(x, y - 5, x, y + 5, DIM, 0.25, "3 1 .6 1")
    line(
        fx + cy - m.MX,
        ty + face + m.MOTOR_Y,
        fx + cy,
        ty + face + m.Y,
        DIM,
        0.28,
        "4 1 .6 1",
    )
    leader(
        fx + cy - m.MX / 2,
        ty + face + (m.MOTOR_Y + m.Y) / 2,
        277,
        123,
        236,
        f"{m.CD:.1f} centres",
    )
    label(236, 129, f"{m.WHEEL}T : {m.PINION}T   /   M{m.MOD:.1f}", 3.5, GREY)
    dim(
        ty + bb.min.X,
        ty + bb.max.X,
        fx + bb.max.Y,
        fx + cy + 4,
        381,
        f"{bb.size.X:.2f}",
        True,
    )
    leader(fx + bb.min.Y + 3, ty + belt, 216, 45, 188, f"X {belt:.1f}")
    leader(fx + cy + 21, ty + face, 351, 70, 366, f"X {face:.1f}")
    # End view: dimensions from the actual contact plane to both axes.
    block = sy + face
    for x, z0, z1 in [
        (block + m.Y, bb.min.Z, bb.max.Z),
        (block + m.MOTOR_Y, cz + m.PIN_BASE, cz + m.MOTOR_H + m.MOUNT),
    ]:
        line(x, bz - z1 - 2, x, bz - z0 + 2, DIM, 0.2, "5 1 .6 1")
    dim(
        block,
        block + m.MOTOR_Y,
        bz - 13,
        bz - (cz + m.PIN_BASE),
        251,
        f"{m.MOTOR_Y:.1f}",
    )
    dim(block, block + m.Y, bz - 13, bz - bb.min.Z, 261, f"{m.Y:.1f}")
    # Centre the callout in the air, not on the boom's top edge.
    leader(sy + belt, bz - boom - gap / 2, 40, 182, 17, f"{gap:.2f} gap")
    leader(
        sy + 99,
        bz - travel["bridge_soffit_z_mm"],
        56,
        154,
        20,
        f"Z {travel['bridge_soffit_z_mm']:.2f}",
    )
    leader(block + m.Y, bz - cz + 5, 135, 229, 170, "Spindle")
    leader(block + m.MOTOR_Y, bz - cz - m.MOUNT - 20, 145, 166, 172, "Motor")
    # Front: overall length and height refer to the installed STEP, not travel.
    dim(fx + bb.min.Y, fx + bb.max.Y, bz - 16.46, bz - 16.46, 258, f"{bb.size.Y:.1f}")
    dim(
        bz - bb.max.Z,
        bz - bb.min.Z,
        fx + cy + 3,
        fx + cy + 7.5,
        381,
        f"{bb.size.Z:.1f}",
        True,
    )
    dim(
        bz - (bb.min.Z + drop),
        bz - bb.min.Z,
        fx + cy - m.MX - 7,
        fx + cy - 7.5,
        235,
        f"{drop:.1f}",
        True,
    )
    leader(fx + bb.max.Y - 6, bz - boom, 352, 147, 370, f"Z {boom:.2f}")
    line(7, 266, 413, 266, INK, 0.45)
    for x in (185, 307, 363):
        line(x, 266, x, 290, INK, 0.3)
    label(14, 276, "X carriage   /   Over-boom GT2", 6.5, INK, weight="bold")
    label(
        14,
        285,
        "XZ manipulator     •     General arrangement     /     6804 vacuum spindle",
        3.6,
        GREY,
    )
    label(192, 275, "Installed envelope   /   X × Y × Z", 3.6, GREY)
    label(
        192,
        285,
        f"{bb.size.X:.2f} × {bb.size.Y:.1f} × {bb.size.Z:.1f} mm",
        5,
        INK,
        weight="bold",
    )
    label(314, 275, "Third angle", 3.8, INK, weight="bold")
    label(314, 285, "1:1   /   mm   /   A3", 3.6, GREY)
    label(369, 275, "XC–GA–03", 4.0, INK, weight="bold")
    label(369, 285, "Sheet 1 of 1", 3.6, GREY)
    ET.ElementTree(page).write(OUT, encoding="utf-8", xml_declaration=True)
    OUT.with_suffix(".png").write_bytes(
        resvg_py.svg_to_bytes(svg_path=str(OUT), dpi=150, background="white")
    )


if __name__ == "__main__":
    draw()
