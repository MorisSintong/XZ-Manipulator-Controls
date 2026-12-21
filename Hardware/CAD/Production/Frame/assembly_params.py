"""FullAsm world datums in mm. Y is the direction of X-carriage travel.

The audit supplies transforms for bought-in parts and grip stacks, not a screw
BOM. Keep existing screws; do not infer their overall lengths from a plate.
"""

from dataclasses import dataclass
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CAD = ROOT.parents[1]
BASELINE = CAD / 'Archive/Baseline'
LEGACY = CAD / 'Archive/Redesign_Legacy'
AUDIT = ROOT / 'baseline_audit.json'
PARTS = ROOT / 'parts'
PRINT_PARTS = ROOT / 'parts_print'
PLA_E_MPA = 3000.0
PLA_NU = 0.35
PLA_G_CM3 = 1.24
NOZZLE = 0.4
LAYER = 0.2
WALL = 4 * NOZZLE
FIT = 0.2
MAX_OVERHANG_DEG = 45
INTERFERENCE_MM3 = 1e-3
X_TRAVEL_Y = (-75.0, 125.0)
Z_TRAVEL = (-65.0, 70.0)
SIGNS = (-1, 1)


def source_step(name: str, cad: Path = CAD) -> Path:
    """Resolve AP242 basenames shared by the NX export and the recorded audit."""
    for directory in ('COTS', 'Archive/Baseline', 'COTS/Reference'):
        path = cad / directory / name
        if path.is_file():
            return path
    raise FileNotFoundError(f'{name} referenced by FullAsm.stpx not found under {cad}')


def part_root(name: str) -> Path:
    """The mixed donor uses both current frame and retired carriage prints."""
    return LEGACY if name in ('X-Carriage', 'tabs') or name.startswith('Theta-') else ROOT


@dataclass(frozen=True)
class Joint:
    """Per assembly. Grip precedes the head recess, viewed from the mate."""

    screw: str
    count: int
    diameter: float
    grip: float
    recess: float = 0.0
    depth: float = 0.0


HGH = Joint('M4', 4, 4, 3, 8, 3)
ELBOW = Joint('M5', 2, 4.8, 5)
NUT = Joint('M3 heat-set', 2, 3.3, 1.7, 4.0, 3.0)  # shank through shoulder, insert from +Z
M3X8_LENGTH, M3X8_MIN = 8.0, 7.7
M3X10_LENGTH, M3X10_MAX = 10.0, 10.3
TIE = Joint('M3 through fork', 2, 3, 6)
FORK = 3.0  # each cheek of the same two joints
CLAMP = Joint('M4 T-nut', 2, 4, 1.2, 8.2, 2.6)
Z_MOTOR = Joint('NEMA17', 4, 4.31, 3)
X_MOTOR = Joint('NEMA17', 4, 4.31, 4)
COLUMN = Joint('4040 end tap', 4, 5.9, 6)
BEARING = Joint('M5', 2, 5.2, 4)
BEARING_BASE = Joint('M5 direct', 2, 5, 3)
MGN = Joint('M3', 4, 3.5, 2, 6, 3)
PAYLOAD = Joint('M2.5', 4, 2.5, 2, 6, 3)
CUP = Joint('M3', 3, 3, 3)
BELT = Joint('M3 direct', 4, 3, 3)
TAB = Joint('M3', 4, 3.2, 5.0)
Z_REAR = Joint('M3', 4, 3.5, 1, 5.8, 5.4)
Z_REAR_STEP = (5.0, 3.6)  # intermediate counterbore before the Ø5.8 seat
X_REAR = Joint('M3', 4, 3.5, 0.8, 6, 5.4)
Z_BOARD = Joint('M3', 4, 3.5, 5.8)
X_BOARD = Joint('M3', 4, 3.5, 5.5)

# Fixed tower. The raw extrusion has a 300 mm profile; extend its lower end.
POST_R = 20.0
POST_BOTTOM, POST_TOP = -300.0, 150.0
POST_TAPS = tuple(product((-15.0, 15.0), repeat=2))
SLOT_R = 4.15 - FIT
SLOT_TIP = 17.8
RAIL_X = (20.0, 35.0)
RAIL_R = 7.5
RAIL_TOP = 153.0
RAIL_RELIEF = RAIL_R + 1.0
SCREW_X = 61.0
SCREW_R = 4.0
Z_FLANGE = -90.56
Z_PILOT = 24.0
COLLAR_R = 24.0
COLLAR_LOW, COLLAR_HIGH = -132.0, -85.56
CLAMP_Z = -113.06
CAP_TOP = POST_TOP + COLUMN.grip
BEARING_Y = (-18.0, 18.0)
SEAT_D, SEAT_H, BEARING_BORE = 22.1, 7.0, 10.0

# Use the unrounded AP242 contact height, not a rounded-down interference.
SHELF = 10.460157
ELBOW_Z = SHELF + ELBOW.grip
ELBOW_X, ELBOW_Y = 64.0, 21.5
T8_THICKNESS, T8_COLLAR = 3.5, 1.5
T8_FACE = SHELF + 18.5 + T8_THICKNESS  # flipped flange, long barrel down
T8_INSERT = T8_FACE + NUT.grip
T8_INSERT_FACE = T8_INSERT + NUT.depth
T8_TOP = T8_FACE + 6.0  # retain the full bridge section outside the two setting pockets
T8_FLANGE, T8_SHAFT, T8_BORE, T8_Y = 22.2, 10.4, 8.5, 8.0
HGH_X = 48.0
HGH_HALF = 17.0
HGH_HOLES = tuple(product((-13.0, 13.0), (27.46, 53.46)))
SADDLE_X = HGH_X + TIE.grip
SADDLE_R = 30.0
TIE_Y, TIE_Z = -24.5, (29.91, 39.91)
NEMA_R = 15.5
X_AXIS_Y, X_AXIS_Z = -53.20, 26.62
X_FLANGE, X_PILOT = 68.99, 23.0
BOOM_X = (75.0, 95.0)
BOOM_TOP = 36.46
X_RAIL_FACE = 103.0
X_BLOCK_MIN = 98.0
X_BLOCK_FACE, X_BLOCK_TOP = 108.0, 39.97
# Supplied mgn12c.stp has 15 mm pitch; specified 20 mm matches MGN12H.
X_BLOCK_PITCH_Y = 20.0
X_BLOCK_Y = (86.73, 86.73 + X_BLOCK_PITCH_Y)
X_BLOCK_Z = (16.46, 36.47)
PAYLOAD_Z = 2.96
DECK_TOP = PAYLOAD_Z + PAYLOAD.grip + PAYLOAD.depth
NEMA11 = (131.72, 119.41)
NEMA11_R = 11.5
NEMA11_D, NEMA11_BORE = 22.0, 6.0
SPINDLE = (151.40, 96.73)
SPINDLE_D, SPINDLE_BORE = 20.5, 8.5
CUP_HOLES = ((143.65, 96.73), (155.28, 90.02), (155.28, 103.44))
BELT_X = sum(BOOM_X) / 2
BELT_FLOOR = 36.8  # underside; keep material and screw ends above the boom
BELT_SEAT = BELT_FLOOR + BELT.grip
BELT_DEPTH, BELT_WIDTH, BELT_PITCH = 1.2, 6.2, 2.0
TAB_Y = (81.73, 111.73)
TAB_PITCH = 10.0
TAB_X = tuple(BELT_X + sign * TAB_PITCH / 2 for sign in SIGNS)

# PCB local +Z points towards the magnet. Exact axial seats preserved from user's original STEPs.
Z_MAGNET, X_MAGNET = -148.0, 21.981
Z_END, X_END = -150.0, 20.981
Z_SEAT_ORIG, X_SEAT_ORIG = -152.200, 18.481
IC_HEIGHT, PCB_THICKNESS = 1.9, 1.6
# Ø3.55 holes on a 16 mm square about the AS5600 package center.
PCB_PADS = tuple(product((-8.0, 8.0), repeat=2))
MOTOR_HOLES = tuple(product((-NEMA_R, NEMA_R), repeat=2))


@dataclass(frozen=True)
class Encoder:
    end: float
    magnet: float
    seat: float
    rear: Joint
    board: Joint

    @property
    def pcb_face(self) -> float:
        return self.seat + PCB_THICKNESS


ENC_Z = Encoder(Z_END, Z_MAGNET, Z_SEAT_ORIG, Z_REAR, Z_BOARD)
ENC_X = Encoder(X_END, X_MAGNET, X_SEAT_ORIG, X_REAR, X_BOARD)

# Outward face placed against bed; e.g. -X means build from low X to high X.
# Only installed designs belong here. Theta-FitCoupon is a bench gauge.
THETA_BED_FACE = {
    'Theta-Cartridge': '+Z',
    'Theta-FillerPlate': '+Z',
    'Theta-Barrel': '+Z',
    'Theta-Retainer': '-Z',
    'Theta-SpindleGear': '+Z',
    'Theta-HexClamp': '-Z',
    'Theta-Pinion': '-Z',
}
BED_FACE = {
    'ZGantry': '-X',
    'Z-StepperMount': '+Z',
    'ZaxisTopMount': '+Z',
    'X-StepperMount': '+Z',
    'X-Carriage': '-Y',
    'tabs': '+Z',
    'Encoder-Housing-z': '-Z',
    'Encoder-Housing-x': '-X',
    'X-Idler-Housing': '+Y',
    'X-Idler-Slider': '+Y',
    **THETA_BED_FACE,
}
