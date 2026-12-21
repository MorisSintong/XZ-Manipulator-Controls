"""Run from the repository root with -m Hardware.CAD.Wiring_Parts.build_full_manipulator_optimal.

The locked FullAsm and Optimal STEPs are both in world millimetres. This is an
installed wiring reference, not a set of new printable parts or a belt cut list.
"""

from __future__ import annotations

import base64
import json
from io import BytesIO
from math import isclose, sqrt
from pathlib import Path

import numpy as np
import trimesh
from build123d import (
    Axis,
    Color,
    Compound,
    Edge,
    Face,
    Solid,
    Wire,
    export_step,
    import_step,
)
from build123d.topology.shape_core import Shape

from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import box
from Hardware.CAD.Production.Frame import assembly_params as p
from Hardware.CAD.Production.Frame import zlimit_v2 as limit
from Hardware.CAD.Production.X_Carriage_Optimal import model as optimal

from . import pack_models
from .generate_wiring_parts import BLACK, BLUE, BRASS, GRAPHITE, GREEN, SILVER, SLATE

KEY = 'xz_manipulator_full_optimal'
STEP = Path(__file__).with_name(KEY + '.step')
OUTPUT = pack_models.OUTPUT.with_name('cad-manipulator.js')
STEEL = 0x708297
MOUNTS = {'ZGantry', 'Z-StepperMount', 'ZaxisTopMount', 'X-StepperMount',
          'Encoder-Housing-x', 'Encoder-Housing-z', 'X-Idler-Housing', 'X-Idler-Slider'}
# FullAsm occurrence numbers, not the order in the exported assembly. In
# particular, 10 (the 15 mm pitch MGN12C) is NOT the Optimal's MGN12H.
STOCK = {
    '00': SILVER, '02': GREEN, '03': SILVER, '08': GREEN, '11': STEEL,
    '14': SILVER, '15': SILVER, '16': SILVER, '17': SILVER, '18': SILVER,
    '19': BRASS, '20': SILVER, '21': STEEL, '23': STEEL, '24': GRAPHITE,
    '26': STEEL, '27': SILVER,
}


def occurrences(assembly: Compound) -> tuple[Shape, ...]:
    return assembly.children


def finish(occurrence: str, solid: Solid) -> int:
    if occurrence in ('02', '08', '14', '20'):
        x, y, z = solid.bounding_box().size
        # Restore the vendor's local board/motor direction before classifying.
        size = (y, z, x) if occurrence in ('08', '14') else (x, y, z)
        if occurrence in ('02', '08'):
            return GREEN if min(size[:2]) > 20 else BLACK if min(size[:2]) > 3 else SILVER
        return BLACK if min(size) > 20 else SILVER
    return STOCK[occurrence]


def belt_span(tail: Shape, pulley: Shape, sign: int) -> Solid:
    """Free backing tangent to a 20T envelope; retain the toothed ends in the rack."""
    bb = tail.bounding_box()
    start = bb.max.Y if sign > 0 else bb.min.Y
    x, top = bb.min.X, bb.max.Z
    _, y, z = pulley.bounding_box().center()
    # Nominal 12.73 pitch cylinder in the locked idler. The envelope is
    # solid up to the pitch surface, so draw only the backing outside it.
    r, thickness = 12.73 / 2, optimal.BACK - optimal.SQUEEZE
    run, rise = abs(y - start), top - thickness - z
    d2 = run**2 + rise**2
    tangent = sqrt(d2 - r**2)
    ny = sign * (rise * tangent - run * r) / d2
    nz = (rise * r + run * tangent) / d2

    def points(radius: float) -> list[tuple[float, float, float]]:
        return [(x, start, top - thickness + radius - r),
                (x, y + radius * ny, z + radius * nz),
                (x, y + sign * radius, z), (x, y, z - radius)]

    a, b, c, d = points(r)
    e, f, g, h = points(r + thickness)
    section = Wire([Edge.make_line(a, b), Edge.make_three_point_arc(b, c, d),
                    Edge.make_line(d, h), Edge.make_three_point_arc(h, g, f),
                    Edge.make_line(f, e), Edge.make_line(e, a)])
    return Solid.extrude(Face(section), (bb.size.X, 0, 0))


def check_clear(left: Shape, right: Shape) -> None:
    a, b = left.bounding_box(), right.bounding_box()
    if any(hi <= lo + 1e-6 for hi, lo in zip(a.max, b.min)) or any(
            hi <= lo + 1e-6 for hi, lo in zip(b.max, a.min)):
        return
    common = left.intersect(right)
    volume = sum(s.volume for s in common.solids()) if common else 0.0
    if volume > p.INTERFERENCE_MM3:
        raise ValueError(f'{left.label} vs {right.label}: {volume:.6f} mm³')


def build() -> tuple[Compound, dict[str, Shape]]:
    parts: list[Shape] = []
    refs: dict[str, Shape] = {}

    def add(name: str, shape: Shape, rgb: int | None = None) -> None:
        # Flatten nested vendor parts: pack_models reads one color per child.
        # Repeated fasteners can share a STEP product name, never discard one.
        if rgb is not None:
            shape.color = Color(f'#{rgb:06x}')
        shape.label = name
        parts.append(shape)

    frame = import_step(p.ROOT / 'redesign_full_asm.step')
    for item in occurrences(frame):
        name = item.label
        code = name.partition('-')[0]
        if name in MOUNTS:
            refs[name] = item
            add(name, item, SLATE if name == 'X-Idler-Slider' else GRAPHITE)
        elif code in STOCK:
            refs[code] = item
            for i, solid in enumerate(item.solids()):
                add(f'{name} {i+1}', solid, finish(code, solid))
    if not MOUNTS.union(STOCK).issubset(refs):
        raise ValueError('Missing FullAsm occurrences: ' + str(MOUNTS.union(STOCK) - refs.keys()))

    add('Z-Limit', import_step(p.PARTS / 'Z-Limit.step'), GRAPHITE)
    colors = {'Target face': BLUE, 'LJ12A3': BRASS, 'Boot': BLACK, 'Cable': BLACK}
    for name, item in {**limit._hardware(), **limit._sensor()}.items():
        add('Z-Limit ' + name, item, colors.get(name, SILVER))
        if name == 'Cable':
            refs[name] = item

    # Only the bought-in idler hardware: the mated preview also contains a
    # second boom, a short block and a different carriage at its travel stop.
    for item in occurrences(import_step(p.ROOT / 'xidler_v2_mated.step')):
        if item.label == 'GT2 20T envelope':
            refs['idler'] = item
            add('GT2 idler 20T', item, STEEL)
        elif item.label.startswith(('M4 ', 'M5 ')):
            add('Idler ' + item.label, item, BRASS if 'nut' in item.label else STEEL)
    idler = refs['idler']
    drive = idler.translate((0, p.X_AXIS_Y - idler.bounding_box().center().Y, 0))
    add('GT2 drive 20T envelope', drive, SILVER)

    # model.world() was applied at STEP export. Replace just the two short
    # fixture rails with the complete installed stock; no second rotation.
    assembly = occurrences(import_step(optimal.ASM))
    fixtures = {'2020', 'MGN12'}
    if sorted(item.label for item in assembly if item.label in fixtures) != sorted(fixtures):
        raise ValueError('Expected one short 2020 and one short MGN12 fixture')
    head = [item for item in assembly if item.label not in fixtures]
    for item in head:
        name = item.label
        refs[name] = item
        add('Optimal ' + name, item, BLACK if name == 'NEMA 1' else None)
    if len(head) != 51 or not set(optimal.PRINT).union({'PU', 'MGN12H'}).issubset(refs):
        raise ValueError('Optimal assembly inventory mismatch')
    print(f'{optimal.ASM}: {len(assembly)} occurrences, {len(head)} installed', flush=True)
    refs['carriage'] = Compound([s for s in head if not s.label.startswith('Optimal GT2')])
    left = belt_span(refs['GT2 right'], drive, -1)
    right = belt_span(refs['GT2 left'], idler, 1)
    bb = left.bounding_box()
    lower = box(bb.min.X, bb.max.X, p.X_AXIS_Y, idler.bounding_box().center().Y,
                bb.min.Z, bb.min.Z + optimal.BACK - optimal.SQUEEZE)
    for name, span in [('drive wrap', left), ('idler wrap', right), ('return', lower)]:
        add('GT2 ' + name, span, BLACK)
        for key in ('15', 'X-Idler-Housing', 'X-Idler-Slider', 'X-StepperMount', 'ZGantry'):
            check_clear(span, refs[key])

    block, bridge, rail, boom = (refs[k] for k in ('MGN12H', 'Bridge', '11', '15'))
    for item in head:
        for obstacle in (rail, boom, block):
            if obstacle is not item:
                check_clear(item, obstacle)
    contact = bridge.intersect(block, include_touched=True)
    area = sum(f.area for f in contact.faces()) if contact else 0.0
    gap = refs['Rack'].distance_to(boom)
    if area <= 0 or block.distance_to(rail) > 1e-5 or gap < 2.0:
        raise ValueError(f'Bad MGN12H seating: contact={area}, rack gap={gap}')
    print(f'MGN12H / Bridge contact {area:.3f} mm²; rack / boom gap {gap:.6f} mm', flush=True)
    return Compound(children=parts, label=KEY), refs


def anchors(refs: dict[str, Shape], origin: np.ndarray) -> dict[str, list[float]]:
    def socket(code: str, axis: Axis) -> tuple[float, ...]:
        faces = refs[code].faces().filter_by(axis)
        return tuple(max(faces, key=lambda f: f.center().dot(axis.direction)).bounding_box().center())

    # Centers of the four 2.54 mm I²C/power vias at the AS5600 solder face.
    u, v = -6.75, (3.525 - 4.095) / 2
    pu = refs['PU'].bounding_box()
    cable = refs['Cable'].bounding_box()
    # The supplied R motor is a 28 mm NEMA 11, not a 42 mm NEMA 17. Its
    # envelope has no plug geometry; use the exposed rear cap's center.
    rear = refs['NEMA 2'].bounding_box()
    world = {
        'xMotor': socket('14', Axis.Z), 'zMotor': socket('20', Axis.X),
        'rMotor': (rear.center().X, rear.center().Y, rear.max.Z),
        'xEncoder': (p.ENC_X.seat, p.X_AXIS_Y - u, p.X_AXIS_Z - v),
        'zEncoder': (p.SCREW_X + u, v, p.ENC_Z.seat),
        'zProbe': (cable.center().X, cable.max.Y, cable.center().Z),
        'vacuumHead': (pu.center().X, pu.center().Y, pu.max.Z),
        'xCarriageCenter': tuple(refs['carriage'].bounding_box().center()),
    }
    return {key: (np.array([x, z, -y]) - origin).round(4).tolist()
            for key, (x, y, z) in world.items()}


def main() -> None:
    model, refs = build()
    bounds = model.bounding_box()
    count, volume = len(model.solids()), model.volume
    if not model.is_valid or not export_step(model, STEP):
        raise ValueError('Invalid assembly or failed STEP export')
    loaded = import_step(STEP)
    if (not loaded.is_valid or len(loaded.solids()) != count
            or not isclose(loaded.volume, volume, rel_tol=1e-6)
            or not np.allclose(tuple(loaded.bounding_box().size), tuple(bounds.size), atol=1e-5)
            or any(c.label.lower().startswith(('theta-', 'x-carriage', 'tabs', '10-mgn12c'))
                   for c in occurrences(loaded))):
        raise ValueError('STEP round-trip or inventory mismatch')
    print(f'{STEP}: {count} valid solids, {volume:.3f} mm³, {bounds}', flush=True)
    source = STEP.relative_to(pack_models.ROOT).as_posix()
    parts = pack_models.simplify(list(pack_models.indexed(KEY, STEP)))
    glb, size, triangles, origin = pack_models.pack_meshes(KEY, parts)
    positions = anchors(refs, origin)
    scene = trimesh.load_scene(BytesIO(glb), file_type='glb', process=False)
    half_x, height, half_z = size[0] / 2, size[1], size[2] / 2
    expected = [[-half_x, 0, -half_z], [half_x, height, half_z]]
    if (len(glb) > 4_000_000 or not np.allclose(scene.bounds, expected, atol=0.001)
            # Tessellation and mesh reduction may shave the tips of curved surfaces.
            or not np.allclose(size, [bounds.size.X, bounds.size.Z, bounds.size.Y], atol=0.05)
            or sum(len(mesh.faces) for mesh in scene.geometry.values()) != triangles):
        raise ValueError(f'GLB mismatch: {len(glb)} bytes, {size}, {scene.bounds}')
    data = {'key': KEY, 'glbBase64': base64.b64encode(glb).decode('ascii'), 'sizeMm': size,
            'sourcePath': source, 'anchorsMm': positions}
    js = 'window.CAD_MANIPULATOR_MODEL = ' + json.dumps(data, separators=(',', ':')) + ';\n'
    _ = OUTPUT.write_text(js, encoding='ascii', newline='\n')
    print(f'{OUTPUT}: {len(glb)} bytes, {triangles} triangles, {size} mm, {len(scene.geometry)} materials')
    print(json.dumps(positions, indent=2))


if __name__ == '__main__':
    main()
