"""Generate baseline + competing structural prototypes for CalculiX FEA trade study.

Prototypes:
  1. ZGantry:
     - baseline_zgantry.step (raw ZGantry.stp in global assembly coords)
     - proto_zgantry_A_ribbed.step (Ribbed Open-Back Saddle, printable flat on X=48)
     - proto_zgantry_B_boxed.step (Closed Torsion-Box Bridge spanning over 2020 boom)
  2. Z-StepperMount (for floating Z stepper on 450mm 4040 column):
     - baseline_zstepper.step (raw Z-StepperMount.stp in global assembly coords)
     - proto_zstepper_A_2bolt.step (Tall Gusseted 3-Sided Wrap, keeps exact 2x M4 screws + T-slot ribs)
     - proto_zstepper_B_4bolt.step (Tall Gusseted 3-Sided Wrap, 4x M4 screws at two Z heights + T-slot ribs)
"""

from __future__ import annotations

from pathlib import Path

from build123d import (
    Align,
    Axis,
    Box,
    BuildPart,
    Cylinder,
    Locations,
    Mode,
    Part,
    Plane,
    export_step,
    import_step,
)

from Hardware.CAD.Production.Frame.audit_baseline import parse_stpx, transform_shape

CAD_DIR = Path(__file__).resolve().parents[1] / "Baseline"
PROTO_DIR = Path(__file__).resolve().parent / "prototypes"
PROTO_DIR.mkdir(parents=True, exist_ok=True)


def export_baselines():
    instances = parse_stpx(CAD_DIR / "FullAsm.stpx")
    by_file = {inst["file"]: inst for inst in instances}
    for fname, out_name in [
        ("ZGantry.stp", "baseline_zgantry.step"),
        ("Z-StepperMount.stp", "baseline_zstepper.step"),
    ]:
        raw = import_step(str(CAD_DIR / fname))
        moved = transform_shape(raw, by_file[fname]["matrix"])
        export_step(moved, str(PROTO_DIR / out_name))
        vol = sum(s.volume for s in moved.solids())
        print(f"{out_name:<30s} vol={vol:8.1f} mm^3  mass_PETG={vol*1.27e-3:5.1f}g  valid={moved.is_valid}")


def build_zgantry_candidate(boxed: bool) -> Part:
    """Build ZGantry candidate in global assembly coordinates.

    Frozen interfaces from FullAsm.stpx:
      - HGH15 (6709K12) front face: X = 48.00, 4x M4 at Y=+-13.00, Z=27.46 & 53.46
        Original grip under M4 head: 3.0mm (D=4.00, L=3.00 + D=8.00 c'bore L=3.00 -> X=48..54)
      - 2x Angle Bracket 2020: X=[54, 75], Y=[-30,-13] & [13,30], Z=[15.46, 36.46]
        Bottom leg bolt holes: D=4.80 (M5) at X=64.00, Y=+-21.50, Z=10.46..15.46
        (original ZGantry shelf Z=10.46..15.46, 5mm thick with 4mm M5 thread/insert boss)
      - T8 Screw nut: centered X=61.00, Y=0.00, Z=[8.96, 23.96]
        Flange sits in D=22.00 pocket at Z=10.46..13.96, 2x M3 (D=2.80) at Y=+-8.00, through D=10.30
      - 2020 boom: X=[75, 95], Y=[-30, 270], Z=[16.46, 36.46]
      - X-StepperMount tie-in: Y=-30 side, 2x M3 at X=51.00, Y=-24.50, Z=29.91 & 39.91
    """
    with BuildPart() as p:
        # 1. Main HGH15 backplate: X=48..54 (6mm thick, matching exact 3mm grip + 3mm c'bore!),
        #    Y=-30..30 (60mm), Z=10.46..68.00 (57.54mm tall, wraps full HGH15 block height)
        with Locations((51.0, 0.0, 39.23)):
            Box(6.0, 60.0, 57.54)

        # 2. Heavy bottom cantilever shelf supporting the 2x 2020 elbow brackets & T8 nut:
        #    X=48..75 (stops cleanly before 2020 boom at X=75), Y=-30..30, Z=10.46..15.46 (5.0mm)
        #    Plus downward stiffening keel under the shelf at Z=4.46..10.46 ONLY outside the T8 nut (|Y|>13)
        #    Wait: keep Z=10.46..15.46 at the M5 bolt holes so exact M5 screw grip (5.0mm) is preserved!
        with Locations((61.5, 0.0, 12.96)):
            Box(27.0, 60.0, 5.0)

        # 3. Thickened central T8 nut bridge & spine (X=48..74, Y=-12.5..12.5, Z=10.46..26.0)
        #    Clear of the two elbow brackets (which occupy Y=+-13..+-30, X=54..75, Z=15.46..36.46)
        with Locations((61.0, 0.0, 18.23)):
            Box(26.0, 25.0, 15.54)

        # 4. Upper cantilever stiffening ribs above the two elbow brackets (Z=37.0..68.0):
        #    Span X=54..74, flanking Y=-30..-22 and Y=+22..+30 (leaving center Y=-22..+22 open for HGH15 M4 hex key!)
        #    AND connecting down to the central spine around the elbow brackets!
        for sy in (-1, 1):
            # Side gusset wall outboard of the 2020 elbow brackets? Brackets go to Y=+-30,
            # so place full-height upper gussets above Z=37.0 at Y=+-26 (8mm thick)
            with Locations((64.0, sy * 26.0, 52.5)):
                Box(20.0, 8.0, 31.0)
            # Lower under-shelf keel ribs at Y=+-26, Z=4.46..10.46? Wait: keep clear of M5 bolt heads at Y=+-21.5!
            with Locations((61.5, sy * 28.0, 7.46)):
                Box(27.0, 4.0, 6.0)

        if boxed:
            # Candidate B: Closed Torsion-Box Bridge spanning across Y=-30..+30 above the 2020 boom (Z=37.5..48.5)
            # and tying both side gussets + backplate into a closed box over the elbow brackets!
            with Locations((64.0, 0.0, 43.0)):
                Box(20.0, 60.0, 11.0)
            # Front tie-web above the 2020 boom (X=74..86, Y=-30..30, Z=37.5..45.5) with clearance over Z=36.46 boom
            with Locations((80.0, 0.0, 41.5)):
                Box(12.0, 60.0, 8.0)

        # --- Subtract all frozen interfaces & fasteners ---
        # A. 4x M4 HGH15 holes (D=4.2 clearance, L=3.0 from X=48..51; D=8.2 c'bore from X=51..88 for tool access)
        for sy in (-13.0, 13.0):
            for sz in (27.46, 53.46):
                with Locations(Plane.YZ.offset(48.0) * Locations((sy, sz))):
                    Cylinder(2.1, 40.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
                with Locations(Plane.YZ.offset(51.0) * Locations((sy, sz))):
                    Cylinder(4.1, 40.0, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)

        # B. 2x M5 elbow bracket holes at X=64.0, Y=+-21.5, Z=10.46..15.46 (D=4.80 matching original)
        for sy in (-21.5, 21.5):
            with Locations((64.0, sy, 12.96)):
                Cylinder(2.4, 12.0, mode=Mode.SUBTRACT)

        # C. T8 leadscrew clearance & nut flange pocket centered at X=61.0, Y=0.0
        with Locations((61.0, 0.0, 35.0)):
            Cylinder(5.2, 70.0, mode=Mode.SUBTRACT)  # D=10.4 leadscrew through-bore
        with Locations((61.0, 0.0, 12.21)):
            Cylinder(11.1, 3.6, mode=Mode.SUBTRACT)  # D=22.2 T8 nut flange recess (Z=10.41..14.01)
        for sy in (-8.0, 8.0):
            with Locations((61.0, sy, 18.0)):
                Cylinder(1.4, 20.0, mode=Mode.SUBTRACT)  # 2x M3 T8 nut holes (D=2.8)

        # D. Clear exact envelope of the two 2020 elbow brackets (X=54..75, Y=+-13..+-30, Z=15.46..36.46)
        for sy in (-1, 1):
            with Locations((64.5, sy * 21.5, 25.96)):
                Box(21.5, 17.4, 21.4, mode=Mode.SUBTRACT)

    return p.part


def build_zstepper_candidate(four_bolts: bool) -> Part:
    """Build Z-StepperMount candidate for floating Z stepper on 450mm 4040 column.

    Frozen interfaces from FullAsm.stpx:
      - 4040 column: X=[-20, 20], Y=[-20, 20], Z=[-300, +150] (450mm tower)
      - Z stepper (6627T92): X=[39.8, 82.96], Y=[-21.2, 21.2], Z=[-150, -64.53]
        Motor top flange mates against Z-StepperMount bottom face at Z = -90.56 (mount Z=-90.56..-87.56 is 3mm?
        Wait: original Z-StepperMount has Z=[-120.56, -87.56], NEMA17 holes at Z=-89.06 L=3.0 -> motor sits BELOW Z=-90.56!)
        Let's keep exact NEMA17 top plate at Z=-90.56..-86.56 (4.0mm thick, or exact 3.0mm grip at Z=-90.56..-87.56!)
      - Original 2x M4 side bolts: X=0.0, Y=+-20.6, Z=-113.06 (grip 1.2mm + 2.0mm c'bore -> total wall 3.2mm at Y=+-20..+-23.2)
    """
    with BuildPart() as p:
        # 1. Tall 4-sided 4040 wrap collar: X=-24..24, Y=-24..24, Z=-132..-85.56 (46.4mm tall!)
        with Locations((0.0, 0.0, -108.78)):
            Box(48.0, 48.0, 46.44)
        # Subtract 4040 column envelope (X=-20.2..20.2, Y=-20.2..20.2)
        with Locations((0.0, 0.0, -108.78)):
            Box(40.4, 40.4, 52.0, mode=Mode.SUBTRACT)

        # 2. T-slot alignment ribs engaging the 4040 +-Y slots (7.6mm wide, extending from Y=+-21.0 inward to +-17.5)
        for sy in (-1, 1):
            with Locations((0.0, sy * 19.25, -108.78)):
                Box(7.6, 3.5, 46.44)

        # 3. Motor mounting shelf (exact 3.0mm grip at Z=-90.56..-87.56 so existing M3 motor screws work!)
        #    Spans X=20..84, Y=-23.2..23.2, Z=-90.56..-87.56
        with Locations((52.0, 0.0, -89.06)):
            Box(64.0, 46.4, 3.0)

        # 4. Deep triangular side gussets tying the motor shelf down to the 4040 wrap collar (Z=-132..-87.56)
        #    Flanking the motor body (motor is Y=-21.2..21.2, so gussets sit at Y=+-22.6..+-25.6, clearing motor!)
        #    WAIT: original Y max is +-23.2, let's place 4mm thick gussets at Y=+-23.5 (Y=+-21.5..+-25.5) clearing motor Y=+-21.2!
        for sy in (-1, 1):
            # Vertical side web from X=20..40 (between 4040 and motor front face X=39.8!)
            with Locations((30.0, sy * 22.0, -109.78)):
                Box(20.0, 4.0, 44.44)
            # Lower diagonal / stepped bracket shelf extending along motor side X=20..82, Z=-100..-87.56 outside Y=+-21.5
            with Locations((51.0, sy * 23.5, -93.56)):
                Box(62.0, 4.0, 12.0)

        # 5. Central back-wall stiffener between 4040 (+X=20) and motor (-X=39.8) -> X=20..38, Y=-18..18, Z=-132..-90.56
        #    (Leaving clearance for Z rail? Wait: Z rail is at X=20..35, Y=-7.5..7.5!! MUST CLEAR Z RAIL!)
        #    Aha!! Good catch! Z rail occupies X=20..35, Y=-7.5..7.5!
        #    So our stiffeners stay strictly OUTSIDE |Y| > 8.5 (at Y=+-15..+-24)!
        for sy in (-1, 1):
            with Locations((29.0, sy * 15.0, -109.78)):
                Box(18.0, 8.0, 44.44)

        # --- Subtract frozen clearances & fasteners ---
        # Clear Z rail envelope (X=20..36, Y=-8.5..8.5) completely!
        with Locations((28.0, 0.0, -108.78)):
            Box(16.0, 17.0, 52.0, mode=Mode.SUBTRACT)

        # NEMA 17 pilot bore (D=24.0) & 4x M3/M4 holes (D=4.31) at X=61+-15.5, Y=+-15.5
        with Locations((61.0, 0.0, -89.06)):
            Cylinder(12.0, 10.0, mode=Mode.SUBTRACT)
        for sx in (45.5, 76.5):
            for sy in (-15.5, 15.5):
                with Locations((sx, sy, -89.06)):
                    Cylinder(2.155, 10.0, mode=Mode.SUBTRACT)

        # Side M4 clamping holes (exact 1.5mm grip + c'bore matching original M4 screw length!)
        z_bolts = [-113.06, -93.06] if four_bolts else [-113.06]
        for zb in z_bolts:
            for sy in (-1, 1):
                c_thru = Cylinder(2.1, 12.0).rotate(Axis.X, 90).locate(Locations((0.0, sy * 20.0, zb)).locations[0])
                c_cb = Cylinder(4.1, 8.0).rotate(Axis.X, 90).locate(Locations((0.0, sy * 25.5, zb)).locations[0])
                p.part = p.part - c_thru - c_cb

    return p.part


def main():
    export_baselines()
    for name, fn in [
        ("proto_zgantry_A_ribbed.step", lambda: build_zgantry_candidate(boxed=False)),
        ("proto_zgantry_B_boxed.step", lambda: build_zgantry_candidate(boxed=True)),
        ("proto_zstepper_A_2bolt.step", lambda: build_zstepper_candidate(four_bolts=False)),
        ("proto_zstepper_B_4bolt.step", lambda: build_zstepper_candidate(four_bolts=True)),
    ]:
        part = fn()
        export_step(part, str(PROTO_DIR / name))
        vol = part.volume
        print(f"{name:<30s} vol={vol:8.1f} mm^3  mass_PETG={vol*1.27e-3:5.1f}g  solids={len(part.solids())} valid={part.is_valid}")


if __name__ == "__main__":
    main()
