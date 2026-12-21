"""Render the guide from the locked STEPs. Run with the build123d interpreter:
python -m Hardware.CAD.Archive.Redesign_Legacy.make_assembly_guide [stage numbers, e.g. 2 4]

Dimensions are in the assembly frame. Explosions are translations along joint
axes; independent details are framed separately so small hardware stays legible.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from functools import cache
from itertools import combinations, product
from math import cos, dist, pi, sin
from pathlib import Path
from shutil import which
from subprocess import run
from tempfile import TemporaryDirectory
from typing import ClassVar, TypedDict, cast, final

import numpy as np
from bd_warehouse.fastener import (
    HeatSetNut,
    HexHeadScrew,
    HexNut,
    LowProfileScrew,
    SocketHeadCapScrew,
)
from build123d import (
    Axis,
    Color,
    Compound,
    Plane,
    Solid,
    Vector,
    export_step,
    import_step,
)
from build123d.topology.shape_core import Shape
from PIL import Image, ImageDraw, ImageFont

from Hardware.CAD.Archive.Redesign_Legacy import theta_head_v2 as theta
from Hardware.CAD.Archive.Redesign_Legacy import xcarriage_v2 as car
from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import (
    box,
    place_stock,
    xhole,
    zhole,
)
from Hardware.CAD.Production.Frame import assembly_params as p
from Hardware.CAD.Production.Frame import encoders_v2 as enc
from Hardware.CAD.Production.Frame import xidler_v2 as idle
from Hardware.CAD.Production.Frame import xstepper_v2 as drive
from Hardware.CAD.Production.Frame import zstepper_v2 as base
from Hardware.CAD.Production.Frame import ztop_v2 as top


class Occurrence(TypedDict):
    idx: int
    file: str
    matrix: list[list[float]]
    is_custom: bool
    solids: int


OCCURRENCES = cast(list[Occurrence], json.loads(p.AUDIT.read_text(encoding='utf-8'))['parts'])
STOCK = {i['idx']: i for i in OCCURRENCES
         if (not i['is_custom'] or i['file'] == 'Z-Rod-Bearing.stp') and i['solids']}
PRINT, MOVING = (0.14, 0.56, 0.70), (0.88, 0.44, 0.16)
GREY, DARK, STEEL = (0.70, 0.72, 0.76), (0.16, 0.18, 0.22), (0.84, 0.87, 0.90)
BRASS, BRONZE, BOARD = (0.88, 0.66, 0.16), (0.76, 0.56, 0.24), (0.10, 0.47, 0.31)
XYZ = tuple[float, float, float]
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
NX, NY, NZ = (-1, 0, 0), (0, -1, 0), (0, 0, -1)
ZERO = (0, 0, 0)
SIZES = {3: 'M3-0.5', 4: 'M4-0.7', 5: 'M5-0.8', 6: 'M6-1'}


@cache
def stock(index: int) -> Shape:
    entry = STOCK[index]
    m = np.array(entry['matrix'])
    if index == 2:
        m[:3, 3] = (p.SCREW_X, 0, p.ENC_Z.pcb_face)
    elif index == 8:
        m[:3, 3] = (p.ENC_X.pcb_face, p.X_AXIS_Y, p.X_AXIS_Z)
    raw = import_step(p.source_step(entry['file']))
    mate = place_stock(raw, entry['file'], m)
    assert len(mate.solids()) == entry['solids'], entry['file']
    return mate


NutTable = dict[str, dict[str, str]]


def din934_table(data: object) -> NutTable:
    # ISO 4032 has the same flats here but its M5 is 4.7, not 4.0 mm high.
    table = cast(NutTable, data).copy()
    table[SIZES[5]] = {**table[SIZES[5]], 'iso4032:m': '4'}
    return table


class DIN934(HexNut):
    fastener_data: ClassVar[NutTable] = din934_table(HexNut.fastener_data)


class WaferScrew(LowProfileScrew):
    # Keep the catalogue socket proportions but use the audited wafer envelope.
    fastener_data: ClassVar[NutTable] = {
        SIZES[3]: {'OpenBuilds:dk': str(enc.WAFER_D), 'OpenBuilds:k': str(enc.WAFER_HEIGHT),
                   'OpenBuilds:s': '2', 'OpenBuilds:t': f'{enc.WAFER_HEIGHT * 2/3:.2f}',
                   'OpenBuilds:short': '6', 'OpenBuilds:long': '6'}
    }


@cache
def hardware(kind: str, size: int, length: float = 0) -> Shape:
    thread = SIZES[size]
    if kind == 'SHCS':
        obj = SocketHeadCapScrew(thread, length, fastener_type='iso4762', simple=True)
    elif kind == 'wafer':
        obj = WaferScrew(thread, length, fastener_type='OpenBuilds', simple=True)
        assert abs(obj.bounding_box().max.Z - enc.WAFER_HEIGHT) < 1e-5
        assert abs(obj.bounding_box().size.X - enc.WAFER_D) < 1e-5
    elif kind == 'bolt':
        obj = HexHeadScrew(thread, length, fastener_type='iso4017', simple=True)
    elif kind == 'nut':
        obj = DIN934(thread, fastener_type='iso4032', simple=True)
        assert abs(obj.bounding_box().size.Z - {3: 2.4, 4: 3.2, 5: 4}[size]) < 1e-5
    elif kind == 'insert':
        # bd-warehouse's constructor Literal predates this catalogue.
        assert 'M3-0.5-H3-D4.5' in HeatSetNut.sizes('AE-SamZhihui')
        insert = cast(Callable[..., HeatSetNut], HeatSetNut)
        obj = insert('M3-0.5-H3-D4.5', fastener_type='AE-SamZhihui', simple=True)
        assert abs(obj.bounding_box().size.Z - car.INSERT_LEN) < 1e-5
        assert abs(obj.bounding_box().size.X - enc.INSERT_OD) < 1e-5
    else:
        # Section envelopes, not purchasing drawings. Fit under the audited
        # 8.3 / 6.4 slot lips; flanks taper into the extrusion's sloping root.
        wide = kind == '4040'
        width, neck, depth, lip = (13, 7.6, 4, 2) if wide else (10, 5.6, 3.4, 1)
        half = width / 2
        body = box(-half, half, -half, half, -depth, 0)
        body = body.chamfer(depth - 1, None, body.faces().sort_by(Axis.Z)[0].edges().filter_by(Axis.Y))
        step = box(-neck / 2, neck / 2, -half, half, 0, lip)
        obj, = body.fuse(step).cut(zhole(0, 0, -depth-1, lip+1, size)).clean().solids()
    assert obj.is_valid and len(obj.solids()) == 1 and obj.volume > 0
    if length:
        assert abs(obj.bounding_box().min.Z + length) < 1e-5
    return obj


def wheel() -> Solid:
    # Twenty groove indications on the pitch envelope; not a cutter profile.
    a, b = idle.X - idle.HUB / 2, idle.X + idle.HUB / 2
    r = idle.PITCH / 2
    core = xhole(a, b, idle.Y, idle.Z, 2*r)
    grooves = [xhole(a-1, b+1, idle.Y+r*cos(t), idle.Z+r*sin(t), 2*car.HEIGHT)
               for t in (2*pi*i/20 for i in range(20))]
    rims = [xhole(u, u+idle.FLANGE, idle.Y, idle.Z, idle.OD) for u in (a, b-idle.FLANGE)]
    bore = xhole(a-1, b+1, idle.Y, idle.Z, idle.BORE)
    part, = core.cut(*grooves).fuse(*rims).cut(bore).clean().solids()
    envelope = pi/4 * ((idle.PITCH**2-idle.BORE**2)*idle.HUB
                       + (idle.OD**2-idle.PITCH**2)*2*idle.FLANGE)
    assert part.is_valid and 0.8*envelope < part.volume < envelope
    return part


@final
class View:
    def __init__(self, title: str, eye: XYZ, up: XYZ = Z):
        self.title = title
        self.eye = Vector(eye).normalized()
        self.right = Vector(up).cross(self.eye).normalized()
        self.up = self.eye.cross(self.right)
        self.parts: list[Shape] = []
        self.lines: list[tuple[XYZ, XYZ]] = []

    def add(self, obj: Shape, name: str, color: XYZ, shift: XYZ = ZERO) -> None:
        # Flatten supplier display trees so child face colors cannot override the key.
        part = Compound(obj.solids()).translate(shift)
        part.label, part.color = name, Color(*color)
        self.parts.append(part)

    def printed(self, name: str, shift: XYZ = ZERO) -> None:
        obj = import_step(p.part_root(name) / 'parts' / f'{name}.step')
        assert obj.is_valid and len(obj.solids()) == 1 and obj.volume > 0, name
        self.add(obj, name, MOVING if name in ('tabs', 'X-Idler-Slider') else PRINT, shift)

    def bought(self, index: int, shift: XYZ = ZERO, color: XYZ = GREY) -> None:
        self.add(stock(index), STOCK[index]['file'], color, shift)

    def section(self, index: int, start: float, end: float, shift: XYZ = ZERO) -> None:
        cut = (box(-30, 40, -30, 30, start, end) if index in (26, 27) else
               box(70, 110, start, end, 10, 40))
        piece = stock(index).intersect(cut)
        assert piece and len(piece.solids()) == 1
        self.add(piece.solids()[0], STOCK[index]['file'], GREY, shift)

    def fastening(self, at: XYZ, normal: XYZ, offset: float, size: int,
                  length: float = 0, kind: str = 'SHCS') -> None:
        # Local +Z points toward the head; for nuts it is the extrusion axis.
        obj = hardware(kind, size, length)
        origin = Vector(at) + Vector(normal)*offset
        plane = Plane(origin=origin, x_dir=Y if abs(normal[0]) else X, z_dir=normal)
        color = DARK if length else BRASS if kind == 'insert' else STEEL
        self.add(obj.moved(plane.location), f'{kind} M{size} {length or ""}', color)
        self.lines.append((at, (origin.X, origin.Y, origin.Z)))

    def check(self) -> None:
        bounds = [part.bounding_box() for part in self.parts]
        for i, j in combinations(range(len(bounds)), 2):
            a, b = bounds[i], bounds[j]
            if any(hi < lo for hi, lo in zip(a.max, b.min)) or any(hi < lo for hi, lo in zip(b.max, a.min)):
                continue
            u, v = self.parts[i], self.parts[j]
            overlap = u.intersect(v)
            volume = sum(s.volume for s in overlap.solids()) if overlap else 0
            assert volume <= p.INTERFERENCE_MM3, (u.label, v.label, volume)


def encoder(x_axis: bool) -> View:
    # Same axes as encoders_v2._mount: on X, (u,v,w) maps to (w,-v,u).
    cfg = p.ENC_X if x_axis else p.ENC_Z
    def world(u: float, v: float, w: float) -> XYZ:
        if x_axis:
            return w, p.X_AXIS_Y-v, p.X_AXIS_Z+u
        return p.SCREW_X+u, v, w

    v = View('Endbell  /  AS5600', (1.4, -1, 0.52) if x_axis else (0.52, 1, 1.4), X if x_axis else Z)
    across = Z if x_axis else X
    axial = X if x_axis else Z
    v.printed('Encoder-Housing-x' if x_axis else 'Encoder-Housing-z')
    lift, magnet_lift = 102, 166
    v.bought(8 if x_axis else 2, (lift, 0, 0) if x_axis else (0, 0, lift), BOARD)
    v.bought(3 if x_axis else 0, (magnet_lift, 0, 0) if x_axis else (0, 0, magnet_lift))
    v.lines.append((world(0, 0, cfg.pcb_face+lift), world(0, 0, cfg.magnet+magnet_lift)))
    for a, b in p.PCB_PADS:
        u, w = (-b, a) if x_axis else (a, b)
        if a*b > 0:
            v.lines.append((world(u, w, cfg.seat+enc.PIN_HEIGHT), world(u, w, cfg.seat+lift)))
        else:
            v.fastening(world(u, w, cfg.seat), axial, 62, 3, kind='insert')
            v.fastening(world(u, w, cfg.pcb_face), axial, lift+42, 3, enc.PCB_SCREW_LENGTH, 'wafer')
    v.fastening(world(enc.HEAD, enc.SCREW_Y, cfg.end+enc.SCREW_Z), across, 63, 3, 12)
    v.fastening(world(-enc.INSERT, enc.SCREW_Y, cfg.end+enc.SCREW_Z), across, -25, 3, kind='insert')
    return v


def z_base() -> list[View]:
    v = View('Column  /  Z drive', (0.53, -1, 0.39))
    v.section(27, -145, -104, (0, 0, -65))
    v.section(26, -145, -104, (0, 0, -65))
    v.printed('Z-StepperMount')
    v.bought(20, (0, 0, -141))
    v.bought(18, (0, 0, 44))
    v.add(zhole(p.SCREW_X, 0, 0, 30, 2*p.SCREW_R), '97783A180 section', GREY)
    v.lines.extend([((0, 0, -169), (0, 0, base.BED)), ((p.SCREW_X, 0, -205), (p.SCREW_X, 0, 0))])
    for s in p.SIGNS:
        direction = (0, s, 0)
        seat = (0, s*base.SEAT, p.CLAMP_Z)
        offset = 172 if s > 0 else 55
        v.fastening(seat, direction, offset, 4, kind='4040')
        v.fastening(seat, direction, offset+38, 4, 12)
    for u, w in p.MOTOR_HOLES:
        v.fastening((p.SCREW_X+u, w, base.BED), Z, 31, 3, 8)
    return [v, encoder(False)]


def z_top() -> list[View]:
    v = View('Column head  /  KFL08', (0.65, -1, 0.61))
    v.section(27, p.POST_TOP-50, p.POST_TOP, (0, 0, -53))
    v.section(26, p.RAIL_TOP-50, p.RAIL_TOP, (0, 0, -53))
    v.printed('ZaxisTopMount')
    v.bought(24, (0, 0, 40))
    v.add(zhole(p.SCREW_X, 0, 52, 90, 2*p.SCREW_R), '97783A180 section', GREY)
    v.lines.append(((p.SCREW_X, 0, 90), (p.SCREW_X, 0, p.CAP_TOP+40)))
    for x, y in p.POST_TAPS:
        v.fastening((x, y, p.POST_TOP-53), Z, 125, 6, 16)
    for y in p.BEARING_Y:
        v.fastening((top.FLANGE_X, y, top.LAND), Z, 94, 5, 15, 'bolt')
        v.fastening((top.FLANGE_X, y, top.LAND), NZ, 40, 5, kind='nut')
    return [v]


def gantry() -> list[View]:
    v = View('Saddle  /  T8 barrel down', (0.55, -1, 0.46))
    v.bought(23, (-53, 0, 0))
    v.printed('ZGantry')
    v.bought(19, (0, 0, -47), BRONZE)
    for y, z in p.HGH_HOLES:
        v.fastening((p.HGH_X-53, y, z), X, 103, 4, 8)
    for s in p.SIGNS:
        v.fastening((p.SCREW_X, s*p.T8_Y, p.T8_INSERT_FACE), Z, 39, 3, kind='insert')
        v.fastening((p.SCREW_X, s*p.T8_Y, p.T8_FACE-p.T8_THICKNESS), NZ, 78, 3, p.M3X10_LENGTH)
    e = View('Elbows  /  boom', (-0.55, -1, 0.55))
    e.section(15, -30, 43, (45, 0, 0))
    for s, idx in zip(p.SIGNS, (17, 16)):
        y = s*p.ELBOW_Y
        e.bought(idx)
        e.fastening((p.ELBOW_X, y, p.SHELF), NZ, 20, 5, kind='nut')
        e.fastening((p.ELBOW_X, y, p.SHELF), Z, 51, 5, 14)
        e.fastening((p.BOOM_X[0], y, idle.BOOM_Z), NX, 50, 5, 8)
        e.fastening((p.BOOM_X[0], y, idle.BOOM_Z), NX, -25, 5, kind='2020')
    d = View('Fork  /  X drive', (0.28, -1, 0.49))
    d.printed('X-StepperMount')
    d.bought(14, (-80, 0, 0))
    for z in p.TIE_Z:
        d.fastening((drive.REAR, p.TIE_Y, z), NX, 39, 3, 16)
        d.fastening((drive.SEAT, p.TIE_Y, z), X, 25, 3, kind='nut')
    for u, w in p.MOTOR_HOLES:
        d.fastening((p.X_FLANGE-80, drive.Y+u, drive.Z+w), X, 127, 3, 8)
    d.lines.append(((p.X_FLANGE-80, drive.Y, drive.Z), (drive.FACE, drive.Y, drive.Z)))
    return [v, e, d, encoder(True)]


def carriage() -> list[View]:
    v = View('MGN12H  /  belt lock', (0.28, -1, 0.56))
    v.section(15, 55, 136, (-97, 0, 0))
    v.section(11, 55, 136, (-72, 0, 0))
    v.bought(10, (-51, 0, 0))  # Supplier C envelope only, never its 15 mm screw pitch.
    v.printed('X-Carriage')
    for y, z in product(p.X_BLOCK_Y, p.X_BLOCK_Z):
        v.fastening((p.X_BLOCK_FACE, y, z), X, 91, 3, 6)
    for y in p.TAB_Y:
        v.printed('tabs', (0, y-p.TAB_Y[0], 61))
        for x in car.PILOT_X:
            origin = (x, y, car.STOP)
            v.fastening(origin, Z, 30, 3, kind='insert')
            v.fastening(origin, Z, 99, 3, p.M3X10_LENGTH)
    return [v]


def tensioner() -> list[View]:
    v = View('Boom tip  /  GT2 take-up', (-1, 0.60, 0.95))
    v.section(15, 221, idle.BOOM_END, (0, -134, 0))
    v.section(11, 221, idle.BOOM_END, (43, -134, 0))
    v.printed('X-Idler-Housing')
    pull = -91
    v.printed('X-Idler-Slider', (0, pull, 0))
    v.add(wheel(), 'GT2 20T', GREY, (0, pull, 43))
    y = idle.Y + pull
    v.lines.append(((idle.X, y, idle.Z), (idle.X, y, idle.Z+43)))
    for pos in idle.CLAMPS:
        at = (idle.COUNTER, pos, idle.BOOM_Z)
        v.fastening(at, NX, 40, 4, idle.CLAMP_LENGTH)
        v.fastening(at, NX, -64, 4, kind='2020')
    v.fastening((idle.X, y+idle.SEAT, idle.Z), NY, 54, 4, kind='nut')
    v.fastening((idle.X, y+idle.SEAT, idle.Z), Y, idle.END-(y+idle.SEAT)+43, 4, idle.TENSION_LENGTH)
    v.fastening((idle.SOCKET, y, idle.Z), NX, 55, 5, idle.AXLE_LENGTH)
    v.fastening((idle.RIGHT-idle.NUT_DEPTH, y, idle.Z), X, 33, 5, kind='nut')
    return [v]


def theta_head() -> list[View]:
    # Work in the head's datum: Z=0 at the deck underside, +X toward the motor.
    stock_parts = theta.hardware()
    prints = {name.removeprefix('Theta-'): theta.local(import_step(p.part_root(name) / 'parts' / f'{name}.step'))
              for name in p.THETA_BED_FACE}
    deck = View('X-Carriage v2  /  cartridge and six inserts', (0.92, -1, 0.34))
    deck.add(stock_parts['Carriage'], 'X-Carriage', PRINT)
    deck.add(prints['FillerPlate'], 'FillerPlate', PRINT, (0, 0, 16))
    deck.add(prints['Cartridge'], 'Cartridge', PRINT, (0, 0, -26))
    for x, y in theta.BOLTS:
        deck.fastening((x, y, -26), Z, 13, 3, kind='insert')
        deck.fastening((x, y, -26), Z, 71, 3, theta.CAP_SCREW)
    for x, y in theta.POSTS:
        deck.fastening((x, y, theta.BARREL_TOP-26), NZ, 16, 3, kind='insert')

    stack = View('Spindle gear  /  barrel, 2 × 6804 and retainer', (-0.45, -1, 0.35), (1, -0.45, 0))
    stack.add(prints['SpindleGear'], 'SpindleGear', MOVING, (0, 0, 51))
    stack.add(prints['Barrel'], 'Barrel', PRINT)
    for i, dz in enumerate((-29, -43)):
        for label, color in (('Inner', STEEL), ('Outer', GREY), ('Seals', DARK)):
            key = f'{label} {i}'
            stack.add(stock_parts[key], key, color, (0, 0, dz))
    stack.add(prints['Retainer'], 'Retainer', PRINT, (0, 0, -62))
    stack.lines.append(((0, 0, theta.GEAR_TOP+51), (0, 0, theta.RING_END-62)))
    for x, y in theta.POSTS:
        stack.fastening((x, y, theta.BARREL_TOP), NZ, 139+theta.BARREL_TOP, 3, theta.BARREL_SCREW)

    vacuum = View('Ø6 hose  /  hex clamp, MPCF 06-01 and VASB-15', (1, -0.55, 0.28), (0.55, 1, 0))
    vacuum.add(prints['HexClamp'], 'HexClamp', MOVING)
    blue = (0.15, 0.43, 0.78)
    for name, dz, color in (('PU', 24, (0.18, 0.71, 0.76)), ('MPCF', -42, BRONZE),
                            ('Release', -42, blue), ('Festo', -57, BRONZE), ('Bellows', -57, blue)):
        vacuum.add(stock_parts[name], name, color, (0, 0, dz))
    vacuum.lines.append(((0, 0, theta.SEAL-57), (0, 0, theta.DECK+24)))

    motor = View('HANPOSE 28HD1411  /  shaft and pinion', (1, -0.52, 0.33), (0.52, 1, 0))
    for i, color in enumerate((GREY, DARK, GREY)):
        motor.add(stock_parts[f'Motor {i}'], f'Motor {i}', color)
    motor.add(stock_parts['Shaft'], 'Shaft', STEEL)
    for i in range(4):
        screw = stock_parts[f'Motor screw {i}']
        motor.add(screw, 'M2.5 × 6', DARK, (0, 0, -21))
        center = screw.bounding_box().center()
        motor.lines.append(((center.X, center.Y, theta.DECK), (center.X, center.Y, -18)))
    motor.add(prints['Pinion'], 'Pinion', MOVING, (0, 0, -38))
    motor.lines.append(((theta.DISTANCE, 0, 0), (theta.DISTANCE, 0, theta.GEAR_END-38)))
    for view, key, dz in ((vacuum, 'Hex', 0), (motor, 'Pin', -38)):
        screw = stock_parts[key + ' screw']
        view.add(screw, key + ' screw', DARK, (0, -34, dz))
        view.add(stock_parts[key + ' nut'], key + ' nut', STEEL, (0, 22, dz))
        center = screw.bounding_box().center()
        view.lines.append(((center.X, -34, center.Z+dz), (center.X, 22, center.Z+dz)))
    return [deck, stack, vacuum, motor]


def coords(vec: Vector) -> str:
    return ','.join(str(n) for n in vec)


def render(view: View, frame: tuple[int, int]) -> Image.Image:
    """Rasterize transparent CAD, then place dashed axes behind the silhouettes."""
    view.check()
    assembly = Compound(children=view.parts, label=view.title)
    renderer = which('f3d')
    if not renderer:
        raise FileNotFoundError('f3d not found on PATH')
    with TemporaryDirectory() as tmp:
        model, output = Path(tmp)/'_tmp_view.step', Path(tmp)/'view.png'
        if not export_step(assembly, model):
            raise OSError(model)
        imported = import_step(model)
        assert len(imported.solids()) == len(assembly.solids())
        assert abs(imported.volume - assembly.volume) < 0.001 * assembly.volume
        print(view.title, len(view.parts), 'items,', len(imported.solids()), 'solids,',
              assembly.bounding_box().size, round(assembly.volume, 2), 'mm³', flush=True)
        _ = run([renderer, model.as_posix(), '--rendering-backend=osmesa', '--no-background',
             '--resolution=2000,1800', '--background-color=0.95,0.96,0.98',
             '--grid=false', '--axis=false', '--filename=false', '--verbose=error',
             '--camera-orthographic', '--camera-zoom-factor=0.85', f'--camera-view-up={coords(view.up)}',
             f'--camera-direction={coords(-view.eye)}', '--anti-aliasing=fxaa',
             '--light-intensity=1.35', '--ambient-occlusion', f'--output={output.as_posix()}'],
            check=True)
        with Image.open(output) as src:
            rect = src.getbbox()
            assert rect and rect[0] > 1 and rect[1] > 1 and rect[2] < src.width-1 and rect[3] < src.height-1
            image = src.crop(rect).convert('RGBA')
    image.thumbnail(frame, Image.Resampling.LANCZOS)
    basis = Plane(origin=ZERO, x_dir=view.right, z_dir=view.eye)
    limits = assembly.moved(basis.location.inverse()).bounding_box()
    def point(xyz: XYZ) -> tuple[float, float]:
        pt = Vector(xyz)
        return ((pt.dot(view.right)-limits.min.X)*image.width/limits.size.X,
                (limits.max.Y-pt.dot(view.up))*image.height/limits.size.Y)
    layer = Image.new('RGBA', (image.width*2, image.height*2))
    pen = ImageDraw.Draw(layer)
    for begin, end in view.lines:
        a, b = point(begin), point(end)
        length = dist(a, b)
        for pos in range(0, int(length), 10):
            segment = [tuple(2*(u+(v-u)*t/length) for u, v in zip(a, b))
                       for t in (pos, min(pos+5, length))]
            pen.line(segment, fill='#8297aa', width=2)
    plate = layer.resize(image.size, Image.Resampling.LANCZOS)
    plate.alpha_composite(image)
    return plate


STAGES = (
    ('z_base', z_base),
    ('z_top', z_top),
    ('z_gantry_x_drive', gantry),
    ('x_carriage_belt', carriage),
    ('x_idler', tensioner),
    ('theta_head', theta_head),
)


def main(stage: int) -> None:
    name, build = STAGES[stage-1]
    views = build()
    canvas = Image.new('RGB', (1400, 1050), '#f2f5fa')
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype('segoeuib.ttf', 22)
    w = 700 if len(views) > 1 else 1400
    h = 525 if len(views) > 2 else 1050
    for i, view in enumerate(views):
        x, y = (i % 2)*w, (i // 2)*h
        image = render(view, (w-64, h-100))
        canvas.paste(image, (x+(w-image.width)//2, y+24+(h-image.height)//2), image)
        draw.text((x+32, y+18), f'{stage}{chr(65+i) if len(views)>1 else ""}',
                  font=font, fill='#08778e')
        draw.text((x+80, y+18), view.title, font=font, fill='#26394d')
        if x:
            draw.line((x, y+24, x, y+h-24), fill='#c3d1dc')
        if y:
            draw.line((x+30, y, x+w-30, y), fill='#c3d1dc')
    guide = (p.LEGACY if stage in (4, 6) else p.ROOT) / 'guide'
    guide.mkdir(exist_ok=True)
    canvas.save(guide/f'stage{stage}_{name}_exploded.png')


if __name__ == '__main__':
    for number in map(int, sys.argv[1:] or range(1, len(STAGES)+1)):
        main(number)
