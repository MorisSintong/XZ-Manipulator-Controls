"""Mounted hardware, section, Boolean fit audit and four-pose travel check."""

from __future__ import annotations

import json
import subprocess
from itertools import combinations, product
from pathlib import Path

from bd_warehouse.fastener import HexNut, SocketHeadCapScrew
from build123d import Axis, Color, Compound, Shape, export_step, import_step

from Hardware.CAD.Archive.Redesign_Legacy import theta_head_v2 as head
from Hardware.CAD.Archive.Redesign_Legacy import xcarriage_v2 as old
from Hardware.CAD.Archive.Redesign_Legacy.build_redesign import box, finish, xhole
from Hardware.CAD.Archive.Redesign_Legacy.XCarriage_Alt import (
    build_xcarriage_alt as alt,
)
from Hardware.CAD.Production.Frame import assembly_params as p

OUT = alt.OUT
F3D = Path(
    "C:/Users/limbongmoris/Tools/f3d/F3D-4.0.1-Windows-x86_64/bin/f3d-console.exe"
)


def label(part: Shape, name: str, color: str | Color | None) -> Shape:
    part.label, part.color = name, Color(color) if isinstance(color, str) else color
    return part


def printed():
    colors = {
        "XCarriage_Alt": head.TEAL,
        "Keeper": head.ORANGE,
        "Cartridge": head.DARK,
        "BearingCase": head.AQUA,
        "Retainer": head.TEAL,
        "Pinion": head.ORANGE,
        "SpindleGear": head.ORANGE,
        "HexClamp": head.DARK,
    }
    parts = {
        name: label(import_step(OUT / f"{name}.step").solids()[0], name, c)
        for name, c in colors.items()
    }
    parts["Keeper2"] = label(
        parts["Keeper"].translate((0, p.TAB_Y[1] - p.TAB_Y[0], 0)),
        "Keeper2",
        head.ORANGE,
    )
    return parts


def stock():
    # Reuse the locked bearing, valve, hose and motor envelopes in their exact
    # spindle frame. Only the fasteners and the stationary case interfaces change.
    stock = {
        k: v
        for k, v in head.hardware().items()
        if not k.startswith(
            (
                "Carriage",
                "Case screw",
                "Deck screw",
                "Pin screw",
                "Hex screw",
                "Pin nut",
                "Hex nut",
            )
        )
    }

    def put(name, shape, color=head.SILVER):
        stock[name] = label(shape, name, color)

    m8 = SocketHeadCapScrew("M3-0.5", 8)
    m10 = SocketHeadCapScrew("M3-0.5", 10)
    for i, (x, y) in enumerate(head.BOLTS):
        put(f"Deck bolt {i}", m8.translate((x, y, alt.THICK)))
    for i, (x, y) in enumerate(head.POSTS):
        put(
            f"Case bolt {i}",
            m10.rotate(Axis.X, 180).translate((x, y, head.BARREL_TOP - alt.EAR_H)),
        )
        a, b = head.polar(head.POST_PCD / 2, head.POST_ANGLES[i] + alt.RET_CLOCK)
        put(f"Ring bolt {i}", m8.rotate(Axis.X, 180).translate((a, b, head.RING_END)))
        put(
            f"Ring insert {i}",
            head.ring(
                head.INSERT, 3, head.RING_TOP, head.RING_TOP + head.INSERT_H
            ).translate((a, b, 0)),
            head.GOLD,
        )
    for name, x, z in [
        ("Pin", head.DISTANCE + head.PINCH_X, (head.HUB_TOP + head.GEAR_TOP) / 2),
        ("Hex", head.CLAMP_X, (head.COLLAR_TOP + head.COLLAR_END) / 2),
    ]:
        put(name + " screw", m10.rotate(Axis.X, 90).translate((x, -alt.CLAMP_GRIP, z)))
        put(
            name + " nut",
            HexNut("M3-0.5")
            .rotate(Axis.Z, 90)
            .rotate(Axis.X, -90)
            .translate((x, alt.CLAMP_GRIP, z)),
            head.STEEL,
        )
    fixed = {
        k: label(
            v.rotate(Axis.Z, head.ANGLE).translate((*p.SPINDLE, p.PAYLOAD_Z)),
            k,
            v.color,
        )
        for k, v in stock.items()
    }
    for i, (x, y) in enumerate(product(old.PILOT_X, p.TAB_Y)):
        fixed[f"Keeper bolt {i}"] = label(
            m10.translate((x, y, old.CAP_TOP)), f"Keeper bolt {i}", head.SILVER
        )
        fixed[f"Keeper insert {i}"] = label(
            head.ring(4.5, 3, old.STOP - 3, old.STOP).translate((x, y, 0)),
            f"Keeper insert {i}",
            head.GOLD,
        )
    for i, (y, z) in enumerate(
        product(p.X_BLOCK_Y, (p.X_BLOCK_Z[0], p.X_BLOCK_Z[0] + 20))
    ):
        fixed[f"Rail bolt {i}"] = label(
            m8.rotate(Axis.Y, 90).translate((alt.FRONT, y, z)),
            f"Rail bolt {i}",
            head.SILVER,
        )
    return fixed


def interfaces():
    mates = {}
    for item in old._mates():
        key = (
            "2020"
            if item.label.startswith("20x20")
            else ("rail" if item.label.startswith("MGN12 ") else "C-proxy")
        )
        mates[key] = item
    mid = sum(p.X_BLOCK_Y) / 2
    # The locked STEP is the 15 mm-pitch C. Test it AND a conservative long
    # block at the specified 20 mm pitch, without claiming a supplier H model.
    blank = box(
        p.X_BLOCK_MIN,
        p.X_BLOCK_FACE,
        mid - 22.7,
        mid + 22.7,
        p.X_BLOCK_TOP - 27,
        p.X_BLOCK_TOP,
    )
    tools = [
        xhole(102.5, 109, y, z, 3.0)
        for y, z in product(p.X_BLOCK_Y, (p.X_BLOCK_Z[0], p.X_BLOCK_Z[0] + 20))
    ]
    tools.append(box(97, 103.1, mid - 24, mid + 24, 20.3, 32.6))
    mates["H-envelope"] = label(
        finish(blank, [], tools), "MGN12H | 20 mm pitch envelope", head.SILVER
    )
    for k in ["ZGantry", "X-StepperMount", "X-Idler-Housing", "X-Idler-Slider"]:
        mates[k] = import_step(p.PARTS / f"{k}.step")
    return mates


def check_internal(parts):
    boxes = {k: v.bounding_box() for k, v in parts.items()}
    fits, collisions, tested = {}, {}, 0
    for a, b in combinations(parts, 2):
        ba, bb = boxes[a], boxes[b]
        if any(x <= y + 1e-6 for x, y in zip(ba.max, bb.min)) or any(
            x <= y + 1e-6 for x, y in zip(bb.max, ba.min)
        ):
            continue
        tested += 1
        v = head.overlap(parts[a], parts[b])
        if v <= p.INTERFERENCE_MM3:
            continue
        if "insert" in b and (
            (a == "Cartridge" and b.startswith(("Case", "Deck")))
            or (a == "BearingCase" and b.startswith("Ring"))
            or (a == "XCarriage_Alt" and b.startswith("Keeper"))
        ):
            fits[f"{a} / {b}"] = v
        else:
            collisions[f"{a} / {b}"] = v
    print(
        "Booleans", tested, "interference", collisions, "press fits", fits, flush=True
    )
    assert not collisions and len(fits) == 13
    return {
        "candidate_pairs": tested,
        "press_fit_volumes_mm3": fits,
        "interferences_mm3": collisions,
    }


def travel(parts, mates):
    # All locked neighbours share world dZ. Use relative transforms explicitly
    # so roundoff at common faces does not depend on the Z end of travel.
    result = {}
    for name, body in [
        ("alt", parts["XCarriage_Alt"]),
        ("reference", import_step(p.LEGACY / "parts/X-Carriage.step")),
    ]:
        moving = Compound(children=[body, parts["Keeper"], parts["Keeper2"]])
        poses = {}
        for dy, dz in product(p.X_TRAVEL_Y, p.Z_TRAVEL):
            shift = moving.translate((0, dy, dz))
            values = {}
            for key, fixture in mates.items():
                placed = fixture.translate(
                    (0, dy if key in ("H-envelope", "C-proxy") else 0, dz)
                )
                v = head.overlap(shift, placed)
                assert v <= p.INTERFERENCE_MM3, (key, dy, dz, v)
                values[key] = v
            poses[f"{dy},{dz}"] = values
        result[name] = poses
    # The gantry and idler housing both reach under the shelf in plan.
    # Test the entire swept return, including both keepers, against it.
    y0, y1 = alt.BED + min(p.X_TRAVEL_Y), alt.END + max(p.X_TRAVEL_Y)
    sweep = box(old.EDGE, 97.5, y0, y1, alt.SHELF, old.CAP_TOP + 3)
    assert head.overlap(sweep, mates["ZGantry"]) <= p.INTERFERENCE_MM3
    assert mates["X-StepperMount"].bounding_box().max.Y < y0
    assert head.overlap(sweep, mates["X-Idler-Housing"]) <= p.INTERFERENCE_MM3
    assert mates["X-Idler-Housing"].bounding_box().max.Z < alt.SHOULDER
    assert mates["X-Idler-Slider"].bounding_box().min.Y > y1
    return result


def render(
    key: str, source: Path, direction: str, zoom: float = 1.0, ortho: bool = False
):
    command = [
        F3D,
        "--grid=0",
        "--axis=0",
        "--filename=0",
        "--rendering-backend=osmesa",
        "--resolution=1280,960",
        "--up=+Z",
        "--camera-view-up=0,0,1",
        f"--camera-direction={direction}",
        f"--camera-zoom-factor={zoom}",
        "--background-color=#eef2f5",
        "--ambient-occlusion",
        "--light-intensity=1.2",
        f"--output={(OUT / key).as_posix()}.png",
        source.as_posix(),
    ]
    if ortho:
        command.insert(1, "--camera-orthographic")
    subprocess.run(command, check=True)


def scenes(parts, mates):
    basic = [parts[n] for n in ["XCarriage_Alt", "Keeper", "Keeper2"]]
    assert export_step(Compound(children=basic), OUT / "chassis.step")
    cropped = []
    for name in ("2020", "rail", "H-envelope"):
        part = mates[name]
        clip = box(70, 110, 40, 155, 0, 65)
        cropped.append(
            label(
                (part & clip).solids()[0],
                name,
                head.STEEL if name == "rail" else head.SILVER,
            )
        )
    assembly = Compound(children=[*parts.values(), *cropped])
    mounted = OUT / "xcarriage_alt_mated.step"
    assert export_step(assembly, mounted)
    section = []
    # Stepped cut through the first belt clamp and the paired rotary races.
    for key, v in parts.items():
        if key.startswith(("Motor", "Pin")) or key == "Shaft":
            continue
        depth = p.TAB_Y[0] if v.bounding_box().min.X < 108 else p.SPINDLE[1]
        if key == "XCarriage_Alt":
            cutter = box(60, 108, 25, p.TAB_Y[0], -95, 90).fuse(
                box(108, 200, 25, p.SPINDLE[1], -95, 90)
            )
        else:
            cutter = box(60, 200, 25, depth, -95, 90)
        cut = v.cut(cutter)
        if cut.solids():
            section.append(label(cut, key, v.color))
    assert export_step(Compound(children=section), OUT / "section.step")
    render("iso1", OUT / "chassis.step", "-1,-1.4,-0.85")
    render("iso2", OUT / "chassis.step", "1,1,-0.45")
    render("section", OUT / "section.step", "0.08,1,-0.06", 0.84, True)
    render("mated", mounted, "-1.2,1,-0.75", 1.10)
    render(
        "print_orientation",
        OUT / "parts_print/XCarriage_Alt_print.step",
        "-1,1,-0.75",
        1.05,
    )


if __name__ == "__main__":
    items = {**printed(), **stock()}
    context = interfaces()
    report = check_internal(items)
    report["travel_mm3"] = travel(items, context)
    # Other moving parts either stay outboard of every fixture throughout
    # travel, or are the four mounting bolts / keeper studs checked here.
    for key, item in items.items():
        if key in ("XCarriage_Alt", "Keeper", "Keeper2"):
            continue
        if key.startswith("Rail bolt"):
            assert head.overlap(item, context["H-envelope"]) <= p.INTERFERENCE_MM3
            assert item.bounding_box().min.X > context["rail"].bounding_box().max.X
        elif key.startswith("Keeper "):
            assert item.bounding_box().min.Z > alt.SHELF
            assert item.bounding_box().max.X < 97.5
        else:
            assert item.bounding_box().min.X > p.X_BLOCK_FACE, key
    (OUT / "fit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    scenes(items, context)
