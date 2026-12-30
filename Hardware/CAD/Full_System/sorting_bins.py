"""Clip-on sorting bins, FrameASm mm. Nominal SIL fit, not a fabrication design."""

from __future__ import annotations

from copy import deepcopy
from typing import TYPE_CHECKING

from build123d import Axis, Color, Plane, Pos, Solid

if TYPE_CHECKING or __package__:
    from . import pneumatic_cylinders as pneumatics
else:
    import pneumatic_cylinders as pneumatics

LABELS = {'A': 'Bin A: Non-Capacitor Reject (Y001)', 'B': 'Bin B: Capacitor Sorted (Y002)'}
STATIONS = tuple((letter, LABELS[letter], x, color) for letter, _, x, color in pneumatics.STATIONS)

# The intermediate upright starts at X=-955: leave 1 mm beside Bin B.
WIDTH, DEPTH, WALL = 108.0, 150.0, 4.0
RADIUS = 8.0
# Capture the folded +Y ConvBeltPlate return between two pairs of short ears.
FRONT_Y = 270.0
FLANGE_BOTTOM, FLANGE_TOP = pneumatics.BOTTOM, pneumatics.TOP
TAB_DEPTH, TAB_WIDTH = 16.0, 12.0
ENTRY_WIDTH = WIDTH - 2 * (RADIUS + TAB_WIDTH)
ENTRY_Z = 12.5
BOTTOM_Z, TOP_Z = -32.5, FLANGE_TOP + WALL
FLOOR_Z, CENTER_Y = BOTTOM_Z + WALL, FRONT_Y + DEPTH / 2


def _tub() -> Solid:
    def shell_box(inset: float) -> Solid:
        box = Solid.make_box(WIDTH - 2 * inset, DEPTH - 2 * inset, TOP_Z - BOTTOM_Z,
                             Plane(origin=(-WIDTH / 2 + inset, FRONT_Y + inset, BOTTOM_Z + inset)))
        (rounded,) = box.fillet(RADIUS - inset, box.edges().filter_by(Axis.Z)).solids()
        return rounded

    # Round the entry corners where the low lip rises to meet the two ears.
    notch = Solid.make_box(ENTRY_WIDTH, WALL + 2, TOP_Z - ENTRY_Z + 1,
                           Plane(origin=(-ENTRY_WIDTH / 2, FRONT_Y - 1, ENTRY_Z)))
    notch = notch.fillet(RADIUS, notch.edges().filter_by(Axis.Y).group_by(Axis.Z)[0])
    tub = shell_box(0).cut(shell_box(WALL), notch)
    ears = []
    for x in (-ENTRY_WIDTH / 2 - TAB_WIDTH, ENTRY_WIDTH / 2):
        for z in (FLANGE_BOTTOM - WALL, FLANGE_TOP):
            tab = Solid.make_box(TAB_WIDTH, TAB_DEPTH, WALL, Plane(origin=(x, FRONT_Y - TAB_DEPTH, z)))
            ears.append(tab.fillet(3, tab.edges().filter_by(Axis.Z).group_by(Axis.Y)[0]))
    (body,) = tub.fuse(*ears).solids()
    rims = body.edges().group_by(Axis.Z)
    (finished,) = body.chamfer(0.6, None, [*rims[0], *rims[-1]]).solids()
    return finished


def stations() -> list[Solid]:
    template = _tub()
    result = []
    for letter, _, x, color in STATIONS:
        bin_part = deepcopy(template).moved(Pos(x, 0, 0))
        bin_part.label, bin_part.color = f'Bin{letter}', Color(color)
        result.append(bin_part)
    return result
