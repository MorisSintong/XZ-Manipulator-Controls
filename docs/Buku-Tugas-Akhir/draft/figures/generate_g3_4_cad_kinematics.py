"""Render Gambar 3.4 from the production STEP with build123d, PyVista, Matplotlib and Pillow."""

from functools import lru_cache
from math import atan2, cos, pi, sin
from pathlib import Path

import numpy as np
import pyvista as pv
from build123d import import_step
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
STEP = HERE.parents[3] / 'Hardware/CAD/Wiring_Parts/xz_manipulator_full_optimal.step'
WIDTH, HEIGHT = 2250, 2590
VIEW_HEIGHT = 1920
CAMERA = (1.0, -0.65, 0.38)
BLUE, TEAL, AMBER = '#195dc0', '#006f69', '#aa5200'
INK, RULE = '#1c3046', '#93a5b4'
AA = 2


@lru_cache
def font(size: int, bold: bool) -> ImageFont.FreeTypeFont:
    face = font_manager.FontProperties(family='DejaVu Sans', weight='bold' if bold else 'normal')
    return ImageFont.truetype(font_manager.findfont(face), AA * size)


def parameters(draw: ImageDraw.ImageDraw) -> None:
    rows = (
        ('X', BLUE, 'NEMA 17 · 52 N·cm · AS5600 I²C1',
         'GT2 20T · 40 mm/putaran · 640 µstep/mm'),
        ('Z', TEAL, 'NEMA 17 · 73 N·cm · AS5600 I²C4',
         'T8×8 4-start · 8 mm/putaran · 3.200 µstep/mm'),
        ('R', AMBER, 'NEMA 11 · X_Carriage_Optimal · 36T:36T (1:1)',
         '±180° kontinu · 64/9 µstep/0,1° · Vakum 150 ms'),
    )
    for i, (axis, color, drive, motion) in enumerate(rows):
        top = AA * (VIEW_HEIGHT + 220 * i)
        draw.line((AA * 30, top, AA * (WIDTH - 30), top), RULE, AA * 4)
        draw.text((AA * 112, top + AA * 108), axis, color, font(112, True), anchor='mm')
        draw.text((AA * 212, top + AA * 63), drive, INK, font(73, True), anchor='lm')
        draw.text((AA * 212, top + AA * 151), motion, INK, font(76, False), anchor='lm')


def finish(label: str) -> str:
    """Illustrative finishes distinguish the drives from the aluminium structure."""
    if label.startswith(('Optimal Wheel', 'Optimal Pinion')):
        return '#e7a340'
    if label.startswith(('14-6627T91_Stepper Motor 1', '20-6627T92_Stepper Motor 5',
                         'Optimal NEMA 1', 'Optimal Bellows', 'GT2 ', 'Optimal GT2')):
        return '#374357'
    if label.startswith(('Optimal Bridge', 'Optimal Yoke', 'Optimal Rack', 'Optimal Keeper',
                         'Optimal Collet')):
        return '#c67b31'
    if label.startswith(('X-', 'Encoder-Housing-x')):
        return '#487abe'
    if label.startswith(('Z', 'Encoder-Housing-z')):
        return '#368e8c'
    if label.startswith(('21-', '11-', '18-', '24-')):
        return '#8698ae'
    return '#c5cfd9'


def render() -> tuple[Image.Image, Image.Image]:
    # CAD +Y is the machine's X travel. Keep +Z upright in both projections.
    assembly = import_step(STEP)
    plot = pv.Plotter(off_screen=True, window_size=(WIDTH, VIEW_HEIGHT))
    plot.set_background('white')
    actors = []
    for part in assembly.children:
        vertices, faces = part.tessellate(0.035, 0.12)
        mesh = pv.PolyData.from_regular_faces(np.asarray([tuple(v) for v in vertices]), np.asarray(faces))
        actor = plot.add_mesh(mesh, color=finish(part.label), ambient=0.28, diffuse=0.75,
                              specular=0.17, specular_power=28, reset_camera=False)
        actors.append((part.label, actor))

    def view(eye, center, size, pixels_per_mm):
        plot.window_size = size
        plot.camera_position = (np.array(center) + 1200 * np.array(eye), center, (0, 0, 1))
        plot.enable_parallel_projection()
        plot.camera.parallel_scale = size[1] / (2 * pixels_per_mm)
        plot.reset_camera_clipping_range()
        plot.render()
        return Image.fromarray(plot.screenshot(return_img=True))

    overall = view(CAMERA, (63, 140, -47), (WIDTH, VIEW_HEIGHT), 3.54)
    # Only the downward-facing teeth are hidden from above. Show the same head
    # in place, looking up, with the rest of the manipulator isolated out.
    for name, actor in actors:
        actor.visibility = name.startswith('Optimal ') and not name.startswith('Optimal GT2')
    detail = view((1, -0.32, -0.87), (122, 81, 19), (780, 740), 7.6)
    plot.close()
    return overall, detail


def compose(overall: Image.Image, detail: Image.Image) -> None:
    page = Image.new('RGB', (WIDTH, HEIGHT), 'white')
    page.paste(overall)
    page.paste(detail, (1290, 1130))
    layer = Image.new('RGBA', (WIDTH * AA, HEIGHT * AA))
    draw = ImageDraw.Draw(layer)

    def label(text, x, y, color=INK, size=70):
        draw.text((x * AA, y * AA), text, color, font(size, color != INK), anchor='mm')

    def callout(text, center, tip, elbow, end):
        x, y = tip
        if page.getpixel(tip) == (255, 255, 255):
            raise ValueError(f'{text} misses the STEP surface at {tip}')
        points = [(u * AA, v * AA) for u, v in (tip, elbow, end)]
        for color, weight in [('white', 11), (INK, 5)]:
            draw.line(points, color, AA * weight, joint='curve')
        draw.circle((x * AA, y * AA), AA * 13, INK, 'white', AA * 4)
        label(text, *center)

    def motion(points, color, length=55):
        draw.line([(x * AA, y * AA) for x, y in points], color, AA * 15, joint='curve')
        for (x, y), (u, v) in [(points[0], points[1]), (points[-1], points[-2])]:
            angle = atan2(y - v, x - u)
            tip = (x + 23 * cos(angle), y + 23 * sin(angle))
            head = [(AA * tip[0], AA * tip[1])]
            for a in [angle + 0.48, angle - 0.48]:
                head.append((AA * (tip[0] - length * cos(a)), AA * (tip[1] - length * sin(a))))
            draw.polygon(head, color)

    callout('Dudukan atas', (280, 119), (574, 310), (450, 188), (268, 188))
    callout('Ulir T8×8', (1170, 148), (706, 208), (839, 148), (969, 148))
    callout('Motor X', (182, 628), (459, 774), (330, 700), (187, 700))
    callout('Motor Z', (1070, 1333), (744, 1297), (838, 1333), (901, 1333))
    callout('Profil 4040', (230, 1611), (557, 1690), (398, 1690), (222, 1690))
    callout('Profil 2020', (1870, 420), (1512, 623), (1592, 420), (1649, 420))
    callout('Idler X', (1999, 633), (1668, 630), (1810, 633), (1840, 633))
    callout('Sabuk GT2', (1150, 545), (915, 729), (987, 611), (1150, 611))
    callout('Kepala X', (1793, 808), (1158, 836), (1408, 808), (1592, 808))

    # Project the world +Y travel into screen coordinates, matching the tilted boom.
    dx, dy, dz = CAMERA
    slope = dy * dz / (dx * (dx**2 + dy**2 + dz**2)**0.5)
    motion([(826, 491), (1740, 491 + 914 * slope)], BLUE)
    label('Sumbu X', 1262, 283, BLUE, 85)
    motion([(278, 915), (278, 1395)], TEAL)
    label('Sumbu Z', 251, 1479, TEAL, 85)
    motion([(1140 + 128 * cos(a), 970 + 50 * sin(a)) for a in np.linspace(0, pi, 90)], AMBER, 43)
    label('Sumbu R', 1548, 936, AMBER, 85)

    label('Detail dari bawah', 1721, 1084)
    callout('Motor R', (1115, 1170), (1500, 1280), (1349, 1170), (1287, 1170))
    callout('Roda gigi', (1085, 1538), (1465, 1490), (1331, 1538), (1285, 1538))
    callout('Sambungan vakum', (1810, 1810), (1850, 1531), (2111, 1658), (2111, 1733))

    parameters(draw)
    notes = layer.resize(page.size, Image.Resampling.LANCZOS)
    page.paste(notes, mask=notes)
    page.save(HERE / 'g3_4_kinematics_axes.png', dpi=(300, 300))


def main() -> None:
    compose(*render())


if __name__ == '__main__':
    main()
