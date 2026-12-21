"""F3D/OSMesa views of the same solids used for export and fit testing."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from math import atan, degrees, hypot
from pathlib import Path
from shutil import which
from subprocess import run
from tempfile import TemporaryDirectory

from build123d import Axis, Color, Compound, export_gltf
from build123d.topology.shape_core import Shape

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from Hardware.CAD.Production.X_Carriage_Optimal import model as m

DEST = m.ARCHIVE / "renders"


def view(name: str, solids: list[Shape], target, eye, height: float) -> None:
    # Convert model (mm, Z up) to the glTF frame (m, Y up).
    def gltf(p):
        x, y, z = p
        return f"{x / 1000},{z / 1000},{-y / 1000}"

    scale = 5.0
    pos = [t + e * scale * height / hypot(*eye) for t, e in zip(target, eye)]
    exe = which("f3d")
    if not exe:
        raise FileNotFoundError("f3d")
    with TemporaryDirectory(dir=DEST) as tmp:
        path = Path(tmp) / "view.glb"
        if not export_gltf(
            Compound(children=solids), path, binary=True, linear_deflection=0.025
        ):
            raise OSError(path)
        run(
            [
                exe,
                "--no-config",
                "--rendering-backend=osmesa",
                "--resolution=1440,1080",
                "--up=+Y",
                "--axis=false",
                "--grid=false",
                "--filename=false",
                "--anti-aliasing=ssaa",
                "--verbose=warning",
                "--ambient-occlusion",
                "--background-color=#EDF2F4",
                "--light-intensity=8",
                "--camera-position=" + gltf(pos),
                "--camera-focal-point=" + gltf(target),
                f"--camera-view-angle={degrees(2 * atan(0.5 / scale))}",
                "--output=" + (DEST / (name + ".png")).as_posix(),
                path.as_posix(),
            ],
            check=True,
        )


def _transverse(parts: dict[str, Shape], name: str, cut: Shape) -> Iterator[Shape]:
    part = parts[name]
    color = Color("#FFE084") if name.startswith("Rack insert") else part.color
    if name == "Rack":
        # Show displaced plastic after heat setting, not two coplanar cut faces.
        part = part.cut(*(p for k, p in parts.items() if k.startswith("Rack insert")))
    for piece in part.intersect(cut).solids():
        piece.color = color
        yield piece


def section(parts: dict[str, Shape]) -> list[Shape]:
    half = m.box(-100, 100, -80, m.Y, -80, 100)
    pieces = []
    for name, part in parts.items():
        if name in ("MGN12", "2020", "GT2 left", "GT2 right"):
            continue
        part = part.rotate(Axis((0, m.Y, 0), (0, 0, 1)), -m.MESH_ANGLE)
        bb = part.bounding_box()
        if bb.min.Y >= m.Y:
            continue
        if bb.max.Y <= m.Y:
            pieces.append(part.translate((0, 0, 0)))
        else:
            for piece in part.intersect(half).solids():
                piece.color = part.color
                pieces.append(piece)
    # Two material sections beside the spindle at the same scale: through
    # a screw pair and belt tooth, then longitudinally through the channel.
    across = m.box(0, m.POST, m.BELT_Y - 12, m.BELT_Y + 12, m.RACK_LOW - 1, 60)
    along = m.box(-18, 18, m.BELT_Y - 4, m.BELT_Y, m.RACK_LOW - 1, 60)
    for name, part in parts.items():
        if not name.startswith(("Rack", "Yoke", "GT2")):
            continue
        for piece in _transverse(parts, name, across):
            pieces.append(
                piece.rotate(Axis.Z, 90).translate((-46 + m.BELT_Y, m.Y - m.POST, -10))
            )
        for piece in part.intersect(along).solids():
            piece.color = part.color
            pieces.append(piece.translate((-46, m.Y - m.BELT_Y, -37)))
    return pieces


def boom_section(parts: dict[str, Shape]) -> None:
    # Thin transverse slice through a post pair and a belt tooth. Keep the
    # upper 2020 wall in frame so the air gap is not hidden in projection.
    cut = m.box(m.POST - 1, m.POST, m.BELT_Y - 12, 12, m.MGN_Z, m.YOKE_TOP + 4)
    pieces = []
    for name in parts:
        if name.startswith(("Rack", "Yoke", "GT2", "2020", "MGN", "Bridge")):
            pieces.extend(_transverse(parts, name, cut))
    view(
        "boom_clearance", pieces, (m.POST, m.BELT_Y / 2, m.RACK_LOW + 2), (1, 0, 0), 38
    )


def explode(name: str) -> tuple[float, float, float]:
    if name.startswith(("NEMA", "Shaft")):
        return (45, 0, 22)
    if name.startswith("Drive"):
        return (45, 0, -18)
    if name.startswith("Pin"):
        return (45, 16 if "nut" in name else -16 if "bolt" in name else 0, -38)
    if name.startswith(("Inner", "Outer", "Seal")):
        return (-55, 0, 6 if name.endswith("0") else 15)
    if name.startswith("Keeper"):
        return (0, 0, 44 if "screw" in name else 17 if "insert" in name else 29)
    if name.startswith("Rack"):
        return (-8, -6, 62 if "screw" in name else 19 if "insert" in name else 8)
    if name.startswith("GT2"):
        return (-8, -6, 26)
    if name.startswith("MGN screw"):
        return (0, 18, 0)
    if name.startswith("Clamp"):
        return (-55, 15 if "bolt" in name else -15, 41)
    return {
        "Bridge": (0, 0, 0),
        "2020": (0, -50, 8),
        "MGN12": (0, -38, 8),
        "MGN12H": (0, -23, 8),
        "Yoke": (-8, -6, 40),
        "Collet": (-55, 0, 41),
        "Wheel": (-55, 0, -44),
        "MPCF": (-93, 0, -13),
        "Release": (-93, 0, -8),
        "PU": (-93, 0, 16),
        "Festo": (-93, 0, -27),
        "Bellows": (-93, 0, -34),
    }[name]


def main() -> None:
    DEST.mkdir(exist_ok=True)
    parts = m.assembly()
    positions = [(0, 0), (86, 0), (84, 52), (51, 85), (6, 86), (137, 55), (137, 5)]
    plate = [
        m.bed(n, parts[n]).translate((x, y, 0))
        for n, (x, y) in zip(m.PRINT, positions, strict=True)
    ]
    view("print_plate", plate, (80, 56, 8), (0.06, -0.58, 1.35), 145)
    view("asm_section", section(parts), (-5, 24, 13), (0.01, 1, 0.025), 101)
    boom_section(parts)
    view(
        "asm_exploded",
        [p.translate(explode(k)) for k, p in parts.items()],
        (0, 4, 38),
        (0.29, 1, 0.44),
        238,
    )
    view(
        "asm_iso",
        [p.translate((0, 0, 0)) for p in parts.values()],
        (8, 5, 15),
        (-0.67, 1, 0.63),
        138,
    )
    view("asm_rear_iso", list(parts.values()), (8, 3, 17), (0.65, -1, 1.25), 140)


if __name__ == "__main__":
    main()
