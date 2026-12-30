"""Tessellate the explicit wiring BOM and write a self-contained Three.js bundle.

Positions are millimetres, not glTF's customary metres. (X,Y,Z) CAD maps to
(X,Z,-Y), then the mesh is centred in X/Z and lowered onto Y=0. No extensions,
textures, external buffers or network resources are needed by GLTFLoader.
"""

import base64
import json
import struct
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pyvista as pv
from build123d import Compound, Location, import_step
from build123d.topology.shape_core import Shape
from OCP.OCP.IFSelect import IFSelect_RetDone
from OCP.OCP.STEPControl import STEPControl_Reader

from Hardware.CAD.Production.X_Carriage_Optimal.model import ASM

from .generate_wiring_parts import (
    BLACK,
    BRASS,
    CLEAR,
    GOLD,
    GRAPHITE,
    SILVER,
    SLATE,
    WHITE,
)

Mesh = tuple[int, np.ndarray, np.ndarray]
ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / 'docs/wiring-visualization/vendor/cad-models.js'
PARTS = 'Hardware/CAD/Wiring_Parts/'
SOURCES = {
    'skr_octopus_pro': ('Octopus Pro', 'Hardware/BIGTREETECH-OCTOPUS-Pro/3D/Octopus_Pro - beta.stp'),
    'tmc2240': ('TMC2240 V1.0', 'Hardware/BIGTREETECH-Stepper-Motor-Driver/TMC2240/3D/TMC2240_V1.0.step'),
    'as5600': ('AS5600 magnetic encoder', 'Hardware/CAD/COTS/AS5600_magnetic_encoder.stp'),
    'nema17': ('NEMA 17 stepper', 'Hardware/CAD/COTS/6627T91_Stepper Motor.stp'),
    'x_carriage_optimal': ('Optimal X-carriage', ASM.relative_to(ROOT).as_posix()),
    'relay_4ch_24v': ('Songle 24 V four-channel relay', PARTS+'relay_4ch_24v.step'),
    'omron_plc': ('OMRON CP1E', PARTS+'omron_plc_cp1e.step'),
    'spare_panel_relay': ('DIN panel relay', PARTS+'spare_panel_relay.step'),
    'm12_pnp_probe': ('M12 PNP proximity probe', PARTS+'m12_pnp_probe.step'),
    'psu_24v': ('LRS-350-24', PARTS+'psu_24v_lrs350.step'),
    'vacuum_valve': ('Vacuum solenoid valve', PARTS+'vacuum_solenoid_valve.step'),
    'estop_b1': ('B1 emergency stop', PARTS+'estop_b1_box.step'),
    'nucleo_f446re': ('NUCLEO-F446RE', PARTS+'nucleo_f446re.step'),
}


def material(rgb: int) -> dict[str, object]:
    srgb = [(rgb >> n & 255)/255 for n in (16, 8, 0)]
    linear = [v/12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4 for v in srgb]
    metal = rgb in (
        GOLD,
        BRASS,
        SILVER,
        0xC7D2DB,
        0x708297,
        0xCBD3DA,
        0xBCC5CE,
        0x9AA5B1,
        0xD4DCE3,
        0xD6A64F,
        0xCFD7DF,
        0x677380,
        0x3D4A58,
        0x3E4954,
    )
    pbr = {'baseColorFactor': [*linear, 0.32 if rgb == CLEAR else 1.0],
           'metallicFactor': 0.45 if metal else 0.03, 'roughnessFactor': 0.42 if metal else 0.68}
    return {'name': f'#{rgb:06x}', 'pbrMetallicRoughness': pbr,
            'alphaMode': 'BLEND' if rgb == CLEAR else 'OPAQUE'}


def vendor_color(key: str, extent: np.ndarray) -> int:
    """Assign finishes to vendor parts whose STEP solids lack per-part colors."""
    width, depth, height = extent
    short, long = sorted((width, depth))
    if key == 'nema17':
        return GRAPHITE if short > 40 and height > 20 else SILVER
    if key == 'as5600':
        return 0x145087 if short > 20 else BLACK if short > 3 else SILVER
    if key == 'tmc2240':
        if short > 14:
            return 0x243635
        return GOLD if height > 6 else BLACK if long > 3 else SILVER
    if short > 80:
        return 0x202B33
    if height > 4 and short < 1.5:
        return GOLD
    if height > 8 and short > 6 and long > 30:
        return 0x28624B
    if height > 6 and short > 4 and long < 17:
        return WHITE
    if height > 4 and long > 15:
        return BLACK
    if short > 3 and height < 4:
        return GRAPHITE
    return SILVER if short < 1.5 or height > 3 else SLATE


def tessellate(shape: Shape, angle: float) -> tuple[np.ndarray, np.ndarray]:
    vertices, faces = shape.tessellate(0.3, angle)
    return np.array([tuple(v) for v in vertices]), np.asarray(faces, dtype=np.int32)


def meshes(key: str, path: Path) -> Iterator[Mesh]:
    if key == 'x_carriage_optimal' or path.parent == Path(__file__).parent:
        # These are already colored assemblies with one level of children.
        for part in import_step(path).children:
            assert part.color
            rgb = int.from_bytes(bytes(round(c*255) for c in tuple(part.color)[:3]), 'big')
            yield rgb, *tessellate(part, 0.32)
        return

    # Transfer vendor geometry in one pass, retaining the world placement of
    # nested parts. Mesh each repeated component once in its local coordinates.
    reader = STEPControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.TransferRoots():
        raise ValueError(path)
    # Use shells, not just solids: the Octopus PCB is a standalone STEP shell.
    cache: dict[Shape, tuple[np.ndarray, np.ndarray]] = {}
    for shell in Compound(reader.OneShape()).shells():
        local = shell.located(Location())
        if local not in cache:
            cache[local] = tessellate(local, 0.4)
        vertices, faces = cache[local]
        if not len(faces):
            continue
        transform = shell.location.wrapped.Transformation()
        matrix = np.array([[transform.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])
        xyz = vertices @ matrix[:, :3].T + matrix[:, 3]
        yield vendor_color(key, np.ptp(xyz, axis=0)), xyz, faces


def indexed(key: str, path: Path) -> Iterator[Mesh]:
    groups: dict[int, list[tuple[np.ndarray, np.ndarray]]] = defaultdict(list)
    for rgb, vertices, faces in meshes(key, path):
        groups[rgb].append((vertices, faces))
    for rgb, pieces in groups.items():
        vertices = np.concatenate([v for v, _ in pieces])
        indices: list[np.ndarray] = []
        offset = 0
        for v, f in pieces:
            indices.append(f+offset)
            offset += len(v)
        # Weld shared CAD face boundaries. GLTFLoader uses flat shading when
        # normals are omitted, preserving sharp edges without duplicate normals.
        points, remap = np.unique(vertices.round(4), axis=0, return_inverse=True)
        faces = remap.reshape(-1)[np.concatenate(indices)]
        a, b, c = faces.T
        faces = faces[(a != b) & (b != c) & (a != c)]
        if len(faces):
            yield rgb, points[:, [0, 2, 1]] * [1, 1, -1], faces


def simplify(parts: list[Mesh]) -> list[Mesh]:
    # The Octopus STEP includes hundreds of thousands of triangles on tiny
    # electronic components. Keep small material groups, including the PCB,
    # untouched. Reduce dense groups separately so finishes never bleed.
    threshold = 12000
    dense = sum(len(f) for _, _, f in parts if len(f) > threshold)
    if dense <= 110000:
        return parts
    result: list[Mesh] = []
    for rgb, v, f in parts:
        if len(f) > threshold:
            mesh = pv.PolyData.from_regular_faces(v, f)
            reduced = mesh.decimate(target_reduction=1-110000/dense, volume_preservation=True)
            v, f = np.asarray(reduced.points), np.asarray(reduced.regular_faces)
        result.append((rgb, v, f))
    return result


def pack(key: str, source: str) -> tuple[bytes, list[float], int]:
    glb, size, triangles, _ = pack_meshes(key, simplify(list(indexed(key, ROOT / source))))
    return glb, size, triangles


def pack_meshes(key: str, parts: list[Mesh]) -> tuple[bytes, list[float], int, np.ndarray]:
    """Return the exact post-decimation Y-up origin too, for CAD-space anchors."""
    low = np.min([v.min(axis=0) for _, v, _ in parts], axis=0)
    high = np.max([v.max(axis=0) for _, v, _ in parts], axis=0)
    origin = (low+high)/2
    origin[1] = low[1]
    size = (high-low).round(4).tolist()
    binary = bytearray()
    views: list[dict[str, int]] = []
    accessors: list[dict[str, object]] = []
    primitives: list[dict[str, object]] = []
    materials: list[dict[str, object]] = []

    def accessor(data: np.ndarray, component: int, kind: str) -> int:
        binary.extend(bytes(-len(binary) % 4))
        views.append({'buffer': 0, 'byteOffset': len(binary), 'byteLength': data.nbytes,
                      'target': 34962 if kind == 'VEC3' else 34963})
        binary.extend(data.tobytes())
        record: dict[str, object] = {'bufferView': len(views)-1, 'componentType': component,
                  'count': len(data), 'type': kind}
        if kind == 'VEC3':
            record.update(min=data.min(axis=0).tolist(), max=data.max(axis=0).tolist())
        accessors.append(record)
        return len(accessors)-1

    for rgb, v, f in parts:
        pos = accessor((v-origin).astype('<f4'), 5126, 'VEC3')
        dtype, component = ('<u2', 5123) if len(v) < 65536 else ('<u4', 5125)
        idx = accessor(f.ravel().astype(dtype), component, 'SCALAR')
        primitives.append({'attributes': {'POSITION': pos}, 'indices': idx, 'material': len(materials)})
        materials.append(material(rgb))
    doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
           'nodes': [{'mesh': 0, 'name': key}], 'meshes': [{'primitives': primitives}],
           'accessors': accessors, 'bufferViews': views, 'materials': materials,
           'buffers': [{'byteLength': len(binary)}]}
    header = json.dumps(doc, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    binary.extend(bytes(-len(binary) % 4))
    glb = (struct.pack('<4sIII4s', b'glTF', 2, 28+len(header)+len(binary), len(header), b'JSON')
           + header + struct.pack('<I4s', len(binary), b'BIN\0') + binary)
    return glb, size, sum(len(f) for _, _, f in parts), origin


def main() -> None:
    models = {}
    for key, (label, source) in SOURCES.items():
        glb, size, triangles = pack(key, source)
        print(key, source, size, len(glb), triangles, flush=True)
        models[key] = {'glbBase64': base64.b64encode(glb).decode('ascii'), 'sizeMm': size,
                       'sourcePath': source, 'label': label}
    js = ('// Generated by Hardware/CAD/Wiring_Parts/pack_models.py. Y-up mm, X/Z centred, base Y=0.\n'
          'window.CAD_MODELS = '+json.dumps(models, separators=(',', ':'))+';\n')
    if len(js) > 8_000_000:
        raise ValueError(f'Bundle too large: {len(js)} bytes')
    OUTPUT.write_text(js, encoding='ascii', newline='\n')
    print(OUTPUT, len(js), 'bytes')


if __name__ == '__main__':
    main()
