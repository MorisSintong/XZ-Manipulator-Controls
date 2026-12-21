"""F3D assembly underside and axial section with a motor screw section below."""

from __future__ import annotations

import sys
from pathlib import Path

from build123d import Axis
from build123d.topology.shape_core import Shape

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
from Hardware.CAD.Production.X_Carriage_Optimal import model as m
from Hardware.CAD.Production.X_Carriage_Optimal import render as r
from Hardware.CAD.Production.X_Carriage_Optimal.variants.model import DRIVES, Drive


def sections(parts: dict[str, Shape]) -> list[Shape]:
    axis = Axis((0, m.Y, 0), (0, 0, 1))
    half = m.box(-100, 100, -80, m.Y, -80, 100)
    # Second parallel plane passes through two actual mounting screw centres.
    # Its section is offset below the drive, without changing the scale.
    back = m.Y - m.HALF_PITCH
    detail = m.box(m.CD - 20, m.CD + 20, back - 1, back, -1.5, m.MOUNT + 3)
    result = []
    for name, part in parts.items():
        if name in ("MGN12", "2020", "GT2 left", "GT2 right"):
            continue
        item = part.rotate(axis, -m.MESH_ANGLE)
        for piece in item.intersect(half).solids():
            piece.color = part.color
            result.append(piece)
        if name.startswith(("NEMA", "Drive screw", "Pinion", "Bridge")):
            for piece in item.intersect(detail).solids():
                piece.color = part.color
                result.append(piece.translate((0, m.HALF_PITCH, -21)))
    return result


def main(d: Drive) -> None:
    r.DEST = d.folder / "renders"
    r.DEST.mkdir(parents=True, exist_ok=True)
    parts = d.assembly()
    r.boom_section(parts)
    r.view("asm_section", sections(parts), (16, m.Y, 12), (0, 1, 0.01), 80)
    r.view("asm_iso", list(parts.values()), (13, 6, 9), (0.33, 1, -0.94), 121)


if __name__ == "__main__":
    main(DRIVES[sys.argv[1]])
