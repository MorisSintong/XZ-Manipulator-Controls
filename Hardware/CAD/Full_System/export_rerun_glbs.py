"""Split full_hardware_assembly.glb into static + animated sub-GLBs for Rerun 3D SIL.

Run with the build123d interpreter:
  C:/Users/limbongmoris/Tools/build123d/Scripts/python.exe Hardware/CAD/Full_System/export_rerun_glbs.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import trimesh

if TYPE_CHECKING or __package__:
    from . import pneumatic_cylinders as pneumatics
    from . import sorting_bins
    from .assemble_full_hardware import PICK, X_REF
else:
    import pneumatic_cylinders as pneumatics
    import sorting_bins
    from assemble_full_hardware import PICK, X_REF

HERE = Path(__file__).resolve().parent

SRC_GLB = HERE / "full_hardware_assembly.glb"
OUT_DIR = HERE / "rerun_glb"

# build123d export_gltf writes glTF Y-up ([X, Z, -Y]); Rerun Asset3D renders
# vertex coordinates verbatim inside ViewCoordinates.RIGHT_HAND_Z_UP.
# Rotate +90 deg about X so every exported sub-GLB is native FrameASm Z-up ([X, Y, Z]).
R_GLTF_TO_ZUP = np.array(
    [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ],
    dtype=np.float64,
)

BOOM_PREFIXES = (
    "ZGantry",
    "X-",
    "Encoder-Housing-x",
    "Idler ",
    "GT2 ",
    "03-",
    "08-",
    "11-",
    "14-",
    "15-",
    "16-",
    "17-",
    "19-",
    "23-",
)
LEADSCREW_PREFIXES = ("21-", "18-")
NOZZLE_ROT_NAMES = frozenset(
    {
        "Optimal Wheel",
        "Optimal Shaft",
        "Optimal Collet",
        "Optimal Bellows",
        "Optimal Inner 0",
        "Optimal Inner 1",
    }
)
PINION_ROT_NAMES = frozenset({"Optimal Pinion"})


def classify(geom_name: str) -> str:
    if geom_name.startswith("CylA Piston "):
        return "cyl_a_piston"
    if geom_name.startswith("CylB Piston "):
        return "cyl_b_piston"
    if geom_name in NOZZLE_ROT_NAMES:
        return "r_nozzle"
    if geom_name in PINION_ROT_NAMES:
        return "r_pinion"
    if geom_name.startswith("Optimal "):
        return "x_saddle"
    if geom_name.startswith(BOOM_PREFIXES):
        return "z_boom"
    if geom_name.startswith(LEADSCREW_PREFIXES):
        return "z_leadscrew"
    return "static_system"


def bin_targets(static: list[tuple[str, trimesh.Trimesh]]) -> dict[str, dict[str, object]]:
    """Measure the lowest upward plane, excluding the projecting flange tabs."""
    targets = {}
    for letter, label, x_mm, _ in sorting_bins.STATIONS:
        (mesh,) = (m for name, m in static if name == f"Bin{letter}")
        upward = mesh.triangles[mesh.face_normals[:, 2] > 0.999999]
        z = upward[:, :, 2].min()
        floor = upward[np.abs(upward[:, :, 2] - z).max(axis=1) < 1e-7]
        lo, hi = floor.min(axis=(0, 1)), floor.max(axis=(0, 1))
        x, y, _ = (lo + hi) / 2
        np.testing.assert_allclose(
            [x, y, z], np.array([x_mm, sorting_bins.CENTER_Y, sorting_bins.FLOOR_Z]) / 1000,
            atol=1e-7, rtol=0,
        )
        targets[f"bin_{letter.lower()}"] = {
            "label": label,
            "x_m": round(float(x), 6),
            "y_center_m": round(float(y), 6),
            "floor_z_m": round(float(z), 6),
            "entry_y_m": round(float(lo[1]), 6),
        }
    return targets


def main() -> None:
    if not SRC_GLB.is_file():
        raise FileNotFoundError(f"Missing {SRC_GLB}; run assemble_full_hardware.py first.")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    scene = trimesh.load_scene(SRC_GLB, process=False)

    buckets: dict[str, list[tuple[str, trimesh.Trimesh]]] = {
        "static_system": [],
        "z_leadscrew": [],
        "z_boom": [],
        "x_saddle": [],
        "r_pinion": [],
        "r_nozzle": [],
        "cyl_a_piston": [],
        "cyl_b_piston": [],
    }
    bellows_bounds: np.ndarray | None = None
    belt_bounds: np.ndarray | None = None
    paddles: dict[str, np.ndarray] = {}

    for node_name in scene.graph.nodes_geometry:
        xform, geom_name = scene.graph[node_name]
        if not isinstance(geom_name, str):
            continue
        geom = scene.geometry[geom_name]
        if not isinstance(geom, trimesh.Trimesh):
            continue
        mesh = geom.copy()
        mesh.apply_transform(R_GLTF_TO_ZUP @ xform)
        if geom_name == "Optimal Bellows":
            bellows_bounds = mesh.bounds.copy()
        elif geom_name == "ConvBelt":
            belt_bounds = mesh.bounds.copy()
        elif geom_name.endswith(" Piston paddle"):
            paddles[geom_name] = mesh.bounds
        name = geom_name if geom_name.startswith("Bin") else node_name
        buckets[classify(geom_name)].append((name, mesh))

    assert bellows_bounds is not None and belt_bounds is not None
    bins = bin_targets(buckets["static_system"])
    # The piston assets retain their absolute retracted positions. Round only
    # sub-micron GLB tessellation noise; reject drift from the mechanical datums.
    cylinders: dict[str, object] = {
        "belt_speed_mps": 0.16,
        "sensor2_x_m": round(float(bellows_bounds[:, 0].mean()), 6),
    }
    for letter, label, x_mm, _ in pneumatics.STATIONS:
        key = f"cyl_{letter.lower()}"
        if len(buckets[key + "_piston"]) != 7:
            raise ValueError(f"Incomplete {label} piston group")
        bounds = paddles[f"Cyl{letter} Piston paddle"]
        x, face_y, z = (round(float(v), 6) for v in (
            bounds[:, 0].mean(), bounds[1, 1], bounds[:, 2].mean()
        ))
        np.testing.assert_allclose(
            [x, face_y, z],
            np.array([x_mm, pneumatics.PADDLE_FACE, pneumatics.AXIS_Z]) / 1000,
            atol=1e-7, rtol=0,
        )
        cylinders[key] = {
            "label": label,
            "x_m": x,
            "push_axis": [0.0, 1.0, 0.0],
            "stroke_m": pneumatics.STROKE / 1000,
            "paddle_face_y_retracted_m": face_y,
            "paddle_z_center_m": z,
        }
    # Measure exact rotation pivots in FrameASm Z-up coordinates (meters).
    # For r_nozzle, lock X/Y to the exact Optimal Bellows suction-cup axis.
    pivots: dict[str, np.ndarray] = {}
    for key in ("z_leadscrew", "r_pinion", "r_nozzle"):
        pts = np.vstack([m.bounds for _, m in buckets[key]])
        ctr = 0.5 * (pts.min(axis=0) + pts.max(axis=0))
        if key == "r_nozzle":
            ctr[0] = 0.5 * (bellows_bounds[0, 0] + bellows_bounds[1, 0])
            ctr[1] = 0.5 * (bellows_bounds[0, 1] + bellows_bounds[1, 1])
        pivots[key] = ctr
        # Recenter rotating meshes around their local pivot so Rerun Transform3D spins cleanly
        for _, m in buckets[key]:
            m.apply_translation(-ctr)

    for key, items in buckets.items():
        sub = trimesh.Scene()
        for name, m in items:
            sub.add_geometry(m, node_name=name, geom_name=name)
        out_path = OUT_DIR / f"{key}.glb"
        sub.export(out_path)
        print(f"Wrote {out_path.name}: {len(items)} meshes ({out_path.stat().st_size / 1024:.1f} KiB)")

    # Nozzle tip center in FrameASm Z-up: X/Y center, min Z (lowest suction lip)
    nozzle_tip = np.array(
        [
            0.5 * (bellows_bounds[0, 0] + bellows_bounds[1, 0]),
            0.5 * (bellows_bounds[0, 1] + bellows_bounds[1, 1]),
            bellows_bounds[0, 2],
        ]
    )
    belt_top_z_m = float(belt_bounds[1, 2])
    z_ref_mm = round(float(PICK) - (float(nozzle_tip[2]) - belt_top_z_m) * 1000.0, 6)

    meta = {
        "frame": "FrameASm Z-up meters",
        "pivots_m": {k: [float(c) for c in v] for k, v in pivots.items()},
        "nozzle_tip_ref_m": [float(c) for c in nozzle_tip],
        "belt_bounds_m": {
            "min": [float(c) for c in belt_bounds[0]],
            "max": [float(c) for c in belt_bounds[1]],
        },
        "x_ref_mm": float(X_REF),
        "z_ref_mm": z_ref_mm,
        "pneumatic_cylinders": cylinders,
        "sorting_bins": bins,
    }
    (OUT_DIR / "pivots.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Wrote pivots.json:", json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
