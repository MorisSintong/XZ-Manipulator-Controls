"""Alternate module-1 drives. Coordinates follow the parent fabrication frame."""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, pi, radians, sin, sqrt
from pathlib import Path

from build123d import Axis, Face, Solid
from build123d.topology.shape_core import Shape
from py_gearworks import SpurGear

from Hardware.CAD.Production.X_Carriage_Optimal import model as m

ROOT = Path(__file__).resolve().parent
SHARED = tuple(n for n in m.PRINT if n not in ("Wheel", "Pinion"))
HEAD_H, HEAD_GAP = 2.5, 0.5
TOP = m.FLOOR - HEAD_H - HEAD_GAP
FACE = 3.0
ADDENDUM = 0.8  # two 0.4 mm extrusion widths at the tooth tips
PRESSURE = radians(20)
LOW = TOP - FACE
RELIEF_D = 25.2  # recess under the inverted Pinion; retain the original shaft clamp
FITTING = ("MPCF", "Festo", "Bellows", "Release", "PU")


@dataclass(frozen=True)
class Drive:
    name: str
    pinion: int

    @property
    def wheel(self) -> int:
        return round(2 * m.CD / m.MOD) - self.pinion

    @property
    def folder(self) -> Path:
        return (m.ARCHIVE if self.name == "ratio_overdrive" else ROOT) / self.name

    @property
    def contact_ratio(self) -> float:
        # Transverse line of action divided by base pitch at nominal centres.
        path = -m.CD * sin(PRESSURE)
        for teeth in (self.wheel, self.pinion):
            pitch = m.MOD * teeth / 2
            tip = pitch + m.MOD * ADDENDUM
            path += sqrt(tip**2 - (pitch * cos(PRESSURE)) ** 2)
        return path / (pi * m.MOD * cos(PRESSURE))

    def gear(self, pin: bool) -> Solid:
        # Phase by role, never by tooth count: the 36T pair needs two phases.
        teeth = self.pinion if pin else self.wheel
        profile = SpurGear(
            teeth,
            module=m.MOD,
            backlash=m.THIN,
            dedendum_coefficient=1.25,
            addendum_coefficient=ADDENDUM,
            pressure_angle=PRESSURE,
        )
        gear = Solid.extrude(Face(profile.build_boundary_wire()), (0, 0, FACE))
        angle = m.MESH_ANGLE + (180 / teeth if pin else 0)
        origin = (m.MX, m.MOTOR_Y, LOW) if pin else (0, m.Y, LOW)
        return gear.rotate(Axis.Z, angle).translate(origin)

    def assembly(self) -> dict[str, Shape]:
        parts = m.assembly()
        # Both hubs remain indexed to the original bearing and motor. Retain the
        # complete split lug below the root pinion face, including its teardrop.
        hub = parts["Pinion"].cut(m.tube(2 * m.CD, 0, m.FACE + 1, m.MX, m.MOTOR_Y))
        disc = self.gear(True).cut(
            m.tube(RELIEF_D, LOW - 1, 0, m.MX, m.MOTOR_Y),
            m.tube(m.PIN_BORE, LOW - 1, TOP + 1, m.MX, m.MOTOR_Y),
            m.lead(m.PIN_BORE, TOP, m.MX, m.MOTOR_Y, h=0.25),
        )
        pinion = m.one(disc.fuse(hub).clean())
        # Reuse the complete journal and its chamfer. The smaller root diameters
        # cannot carry the old lightening holes. Extend the land, not the seat.
        journal = parts["Wheel"].cut(m.tube(2 * m.CD, -1, m.RACE))
        shoulder = m.tube(m.LAND, TOP, m.RACE)
        wheel = m.one(
            self.gear(False)
            .fuse(shoulder)
            .cut(
                m.hexagon(m.SOCKET, LOW + m.WEB, m.RACE + 1),
                m.tube(10.2, LOW - 1, LOW + m.WEB + 1),
                m.lead(10.2, LOW, up=False),
            )
            .fuse(journal)
            .clean()
        )
        for name, part in (("Wheel", wheel), ("Pinion", pinion)):
            part.label, part.color = name, parts[name].color
            parts[name] = part
        # Keep the socket web and thread engagement unchanged. The collet,
        # bearings, motor shaft, pinch fastener and all support datums stay put.
        for name in FITTING:
            parts[name] = parts[name].translate((0, 0, LOW))
        return parts


DRIVES = {
    drive.name: drive
    for drive in (Drive("ratio_1_to_1", 36), Drive("ratio_overdrive", 40))
}
