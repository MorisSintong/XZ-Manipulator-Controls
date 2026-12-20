"""Generate colored, millimetre STEP references for the offline wiring viewer.

These are visual, nominal COTS envelopes, not fabrication drawings, drill
patterns, or supplier-certified interfaces. XY is the mounting plane; Z points
out of the panel. Run with the build123d environment, then from the repo root
run `python -m Hardware.CAD.Wiring_Parts.pack_models` in the same environment.
"""

from collections.abc import Callable
from itertools import combinations, product
from math import isclose
from pathlib import Path

from bd_warehouse.fastener import HexNut
from bd_warehouse.thread import IsoThread
from build123d import (
    Axis,
    Color,
    Compound,
    Plane,
    Pos,
    Solid,
    export_step,
    fillet,
    import_step,
)
from build123d.topology.shape_core import Shape

HERE = Path(__file__).resolve().parent
BLACK, GRAPHITE, SLATE, SILVER, WHITE = 0x22272D, 0x39414A, 0x596775, 0xBFC9D0, 0xEDEEE8
BRASS, GOLD, BLUE, NAVY, GREEN = 0xC49853, 0xE7BB61, 0x1971CA, 0x164284, 0x117958
RED, AMBER, LIME, YELLOW, CLEAR = 0xDA252A, 0xFF9525, 0x8ED347, 0xFFCE17, 0xB0D2E2
PCB, PITCH = 1.6, 2.54


def box(x: float, y: float, z: float, w: float, d: float, h: float, r: float = 0) -> Shape:
    block = Solid.make_box(w, d, h, Plane((x, y, z)))
    return fillet(block.edges().filter_by(Axis.Z), r) if r else block


def cyl(x: float, y: float, z: float, r: float, h: float) -> Solid:
    return Solid.make_cylinder(r, h, Plane((x, y, z)))


class Assembly:
    def __init__(self) -> None:
        self.parts: list[Shape] = []

    def add(self, name: str, color: int, shape: Shape) -> None:
        shape.label = name
        shape.color = Color(color)
        self.parts.append(shape)

    def screw(self, x: float, y: float, z: float, r: float = 1.7) -> None:
        # Only the exposed slotted contact face; no hidden fastener shanks.
        self.add('Contact', SILVER, cyl(x, y, z, r, 0.9).cut(
            box(x-r, y-0.25, z+0.5, 2*r, 0.5, 1)))

    def pins(self, name: str, x: float, y: float, nx: int, ny: int) -> None:
        self.add(name, BLACK, box(x, y, PCB, nx*PITCH, ny*PITCH, 2.5))
        for i, j in product(range(nx), range(ny)):
            self.add('Pin', GOLD, box(x+(i+0.5)*PITCH-0.32, y+(j+0.5)*PITCH-0.32,
                                      PCB+2.5, 0.64, 0.64, 6))

    def terminals(self, x: float, y: float, z: float, n: int, pitch: float,
                  depth: float, height: float, color: int, rear: bool = False) -> None:
        block = box(x, y, z, n*pitch, depth, height, 0.45)
        holes: list[Shape] = []
        for i in range(n):
            center = x+(i+0.5)*pitch
            holes.extend([cyl(center, y+depth/2, z+height-1.5, 2, 2),
                          box(center-1.7, y+depth-4 if rear else y-1, z+1.7, 3.4, 5, 3.8)])
            self.screw(center, y+depth/2, z+height-1.5)
        self.add('Wire terminals', color, block.cut(*holes))


def relay(a: Assembly) -> None:
    board = box(0, 0, 0, 73, 50, PCB, 2).cut(*[
        cyl(x, y, -1, 1.6, 4) for x, y in product((3, 70), (3, 47))])
    a.add('Relay PCB', NAVY, board)
    for i in range(4):
        x = 11.75 + i*16.5
        a.terminals(x-7.62, 0.5, PCB, 3, 5.08, 9, 10, BLUE)
        a.add('Songle 24V', BLUE, box(x-7.7, 11, PCB, 15.4, 19, 17.4, 0.9))
        a.add('Optocoupler', BLACK, box(x-2.6, 34, PCB, 5.2, 6, 3.5, 0.35))
        for j in (0, 1):
            for side in (-1, 1):
                a.add('Lead', SILVER, box(x+side*3.1-0.5, 35.4+j*PITCH, PCB, 1, 0.6, 1))
        a.add('Status', RED, box(x+4.3, 34, PCB, 1.6, 3, 1.2))
        a.add('Driver', GRAPHITE, box(x-6.5, 33, PCB, 2, 4, 2))
    a.pins('Inputs', 8, 45, 6, 1)
    a.pins('JD-VCC', 56, 45, 3, 1)


def plc(a: Assembly) -> None:
    a.add('DIN foot', BLACK, box(3, 4, 0, 80, 82, 6, 1))
    a.add('CP1E base', GRAPHITE, box(0, 0, 6, 86, 90, 43, 2))
    for rear in (False, True):
        a.terminals(4, 76 if rear else 1, 49, 12, 6.5, 13, 15, BLACK, rear)
        a.add('Guard lip', SLATE, box(2, 74 if rear else 14, 49, 82, 2, 19))
    body = box(0, 16, 49, 86, 58, 32, 1.8)
    vents = [box(x, y, 72, 1.8, 8, 10) for x, y in product(range(5, 83, 4), (19, 63))]
    a.add('Ventilated housing', GRAPHITE, body.cut(*vents))
    a.add('I/O display', BLACK, box(4, 31, 81, 52, 29, 3, 1))
    for i, j in product(range(10), range(2)):
        a.add('I/O LED', AMBER if j else LIME, box(7+i*4.7, 35+j*7, 84, 2.3, 2, 1))
    a.add('Model stripe', BLUE, box(6, 53, 84, 48, 4, 0.5))
    a.add('Peripheral cover', SLATE, box(58, 31, 81, 24, 29, 4, 1))


def panel_relay(a: Assembly) -> None:
    a.add('DIN latch', SLATE, box(3, 2, 0, 22, 68, 5, 1))
    a.add('Socket', BLACK, box(0, 0, 5, 28, 72, 15, 1.5))
    for rear in (False, True):
        a.terminals(1, 60 if rear else 0, 20, 4, 6.5, 12, 10, GRAPHITE, rear)
    a.add('Relay base', NAVY, box(2, 16, 20, 24, 40, 5, 1))
    shell = box(2, 16, 25, 24, 40, 31, 1.5).cut(box(3, 17, 24, 22, 38, 31, 0.6))
    a.add('Transparent cover', CLEAR, shell)
    a.add('Bobbin', BLACK, cyl(14, 30, 25, 10, 3))
    a.add('Coil', 0xAE602D, cyl(14, 30, 28, 9, 19))
    a.add('Armature', SILVER, box(6, 23, 47, 16, 25, 2))
    for x in (6, 12, 18):
        a.add('Contact blade', BRASS, box(x, 48, 25, 3, 1, 24))
    a.add('Test flag', AMBER, box(9, 26, 49, 10, 9, 5))


def probe(a: Assembly) -> None:
    length = 42
    thread = IsoThread(12, 1, length, interference=0, end_finishes=('square', 'square'))
    # Avoid coincident B-spline/cylinder faces at the cosmetic thread root.
    a.add('M12x1 brass barrel', BRASS, cyl(0, 0, 12, thread.min_radius-0.01, length))
    a.add('M12x1 thread', BRASS, Pos(Z=12)*thread)
    # The library's simple ISO4035 envelope omits the internal thread.
    for z in (22, 33):
        nut = HexNut('M12-1.75', 'iso4035', simple=True).cut(cyl(0, 0, -1, 6.05, 9))
        a.add('Thin locknut', SILVER, Pos(Z=z)*nut)
    a.add('Sensing face', BLUE, cyl(0, 0, 54, 6, 6))
    a.add('Indicator', AMBER, cyl(0, 0, 10, 5.8, 2))
    a.add('Cable gland', BLACK, cyl(0, 0, 4, 5.4, 6))
    a.add('Strain relief', GRAPHITE, cyl(0, 0, 0, 3.4, 4))


def psu(a: Assembly) -> None:
    a.add('Chassis', SILVER, box(0, 0, 0, 215, 115, 1))
    a.add('PCB', GREEN, box(4, 3, 1, 207, 109, 2))
    for y in (0, 114):
        a.add('Side wall', SILVER, box(0, y, 1, 215, 1, 28))
    for x in (0, 194):
        wall = box(x, 1, 3, 1, 113, 26)
        a.add('Louvres', SILVER, wall.cut(*[
            box(x-1, y, 6, 3, 3, 18) for y in range(5, 110, 6)]))
    # The fan is visible through the concentric runs of ventilation holes.
    a.add('Fan', GRAPHITE, cyl(56, 57.5, 3, 43, 25))
    a.add('Fan hub', BLACK, cyl(56, 57.5, 28, 16, 0.8))
    lid = box(0, 0, 29, 195, 115, 1)
    vents = [cyl(x, y, 28, 2.7, 3) for x, y in product(range(8, 190, 8), range(6, 112, 8))
             if 16**2 < (x-56)**2+(y-57.5)**2 < 44**2 or x >= 160]
    a.add('Perforated lid', SILVER, lid.cut(*vents))
    a.add('Ratings plate', WHITE, box(110, 22, 30, 43, 69, 0.1))
    a.add('Barrier base', BLACK, box(196, 9, 3, 18, 91, 9))
    for i in range(10):
        a.add('Divider', BLACK, box(196, 9+i*10, 12, 18, 1, 12))
        if i < 9:
            y = 14.5+i*10
            a.add('Terminal lug', BRASS, box(198, y-4, 12, 14, 8, 1))
            a.screw(205, y, 13, 3.5)
    a.add('DC OK', LIME, cyl(203, 106, 3, 2.5, 10))


def valve(a: Assembly) -> None:
    body = box(0, 0, 0, 42, 22, 25, 1.3)
    for x in (8, 21, 34):
        body = body.cut(Solid.make_cylinder(4, 12, Plane((x, -1, 12), z_dir=(0, 1, 0))))
        port = Solid.make_cylinder(5, 2, Plane((x, 0, 12), z_dir=(0, 1, 0)))
        body = body.cut(port)
        a.add('Port seat', BRASS, port.cut(Solid.make_cylinder(
            4, 4, Plane((x, -1, 12), z_dir=(0, 1, 0)))))
    a.add('Manifold', SILVER, body)
    a.add('Spool collar', BRASS, box(42, 2, 3, 3, 18, 19, 1))
    a.add('Coil', BLACK, box(45, 0, 1, 21, 22, 26, 2))
    a.add('DIN plug', GRAPHITE, box(46, 1, 27, 19, 20, 20, 2))
    a.screw(55.5, 11, 47, 2.3)
    a.add('Cable entry', BLACK, Solid.make_cylinder(6, 10, Plane((36, 11, 37), z_dir=(1, 0, 0))))
    a.add('Manual override', RED, cyl(9, 11, 25, 3, 3))


def estop(a: Assembly) -> None:
    a.add('Enclosure', GRAPHITE, box(0, 0, 0, 68, 68, 35, 5))
    a.add('Lid', YELLOW, box(0, 0, 35, 68, 68, 10, 5))
    for x, y in product((6, 62), repeat=2):
        a.screw(x, y, 45, 2.5)
    a.add('Bezel', BLACK, cyl(34, 34, 45, 17, 5))
    a.add('Plunger', RED, cyl(34, 34, 50, 12, 12))
    cap = cyl(34, 34, 62, 20, 16)
    a.add('Mushroom', RED, fillet(cap.edges().filter_by(Axis.Z, reverse=True), 3))


def nucleo(a: Assembly) -> None:
    board = box(0, 0, 0, 70, 82.5, PCB, 1.4)
    board = board.cut(*[cyl(x, y, -1, 1.6, 4) for x, y in product((3, 67), (3, 79))],
                      *[box(x, 58, -1, 16, 1, 4) for x in (5, 27, 49)])
    a.add('MB1136', WHITE, board)
    for x in (4, 60.92):
        a.pins('Morpho', x, 7, 2, 19)
    for x, y, n in ((12, 8, 6), (12, 26, 8), (55, 5, 8), (55, 27, 10)):
        socket = box(x, y, PCB, PITCH, n*PITCH, 8.5)
        holes = [box(x+0.65, y+i*PITCH+0.65, 8, 1.24, 1.24, 3) for i in range(n)]
        a.add('Arduino socket', BLACK, socket.cut(*holes))
    a.add('F446RE LQFP64', BLACK, box(30, 24, PCB, 10, 10, 1.5, 0.4))
    for i in range(16):
        for side in (-1, 1):
            a.add('MCU pad', SILVER, box(34.5+side*5.5, 25.1+0.5*i, PCB, 1, 0.25, 0.4))
            a.add('MCU pad', SILVER, box(31.1+0.5*i, 28.5+side*5.5, PCB, 0.25, 1, 0.4))
    a.add('ST-LINK', GRAPHITE, box(30, 65, PCB, 8, 8, 1.6))
    a.add('Mini-B shell', SILVER, box(11, 73.5, PCB, 8, 9, 4.3, 0.45).cut(
        box(11.6, 75, 2.2, 6.8, 8, 3.1)))
    a.add('USB tongue', BLACK, box(12.5, 75, 3, 5, 6, 1))
    a.pins('CN4 SWD', 43, 68, 6, 1)
    a.pins('CN2', 21, 61, 2, 2)
    for x, color in ((22, BLUE), (47, BLACK)):
        a.add('Switch', SILVER, box(x-3, 45, PCB, 6, 6, 3))
        a.add('Button', color, cyl(x, 48, 4.6, 2, 3))
    for y, color in ((33, LIME), (37, RED), (41, AMBER)):
        a.add('LED', color, box(20, y, PCB, 3, 1.5, 1))
    a.add('Power jumper', BLACK, box(40, 10, PCB, 5, 2.5, 10.4))


# Source stem, generator, nominal STEP XYZ extents (mm), volume estimate (mm³).
PARTS: dict[str, tuple[Callable[[Assembly], None], tuple[float, float, float], float]] = {
    'relay_4ch_24v': (relay, (73, 50, 19), 32000),
    'omron_plc_cp1e': (plc, (86, 90, 85), 565000),
    'spare_panel_relay': (panel_relay, (28, 72, 56), 52000),
    'm12_pnp_probe': (probe, (19*2/3**0.5, 19, 60), 7500),
    'psu_24v_lrs350': (psu, (215, 115, 30.1), 285000),
    'vacuum_solenoid_valve': (valve, (66, 22, 47.9), 42000),
    'estop_b1_box': (estop, (68, 68, 78), 235000),
    'nucleo_f446re': (nucleo, (70, 82.5, 12), 14500),
}


def generate(name: str) -> None:
    build, size, volume = PARTS[name]
    assembly = Assembly()
    build(assembly)
    model = Compound(label=name, children=assembly.parts)
    path = HERE / f'{name}.step'
    assert model.is_valid
    if not export_step(model, path):
        raise OSError(f'Failed to export {path}')
    loaded = import_step(path)
    solids = loaded.solids()
    bounds = loaded.bounding_box()
    print(name, 'valid:', loaded.is_valid, 'solids:', len(solids), 'mm:', bounds.size,
          'mm³:', round(loaded.volume, 3), flush=True)
    assert loaded.is_valid and len(solids) == len(model.solids())
    assert all(isclose(x, y, abs_tol=0.01) for x, y in zip(bounds.size, size, strict=True))
    assert isclose(loaded.volume, volume, rel_tol=0.15)
    assert isclose(loaded.volume, model.volume, rel_tol=1e-4)
    boxes = [(s, s.bounding_box()) for s in solids]
    for (left, lb), (right, rb) in combinations(boxes, 2):
        if all(min(b, d)-max(a, c) > 1e-5 for a, b, c, d in zip(lb.min, lb.max, rb.min, rb.max)):
            overlap = sum(piece.volume for piece in (left & right).solids())
            assert overlap <= 1e-3, (lb, rb, overlap)


if __name__ == '__main__':
    for stem in PARTS:
        generate(stem)
