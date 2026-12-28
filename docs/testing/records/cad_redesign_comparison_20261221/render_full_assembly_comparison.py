"""Assign build123d v0.14 colors & bd_materials, render studio PBR views via Blender 5.0,
and compose the Prior vs. After full-assembly comparison figure.

Run with the build123d v0.14 Python environment:
    python render_full_assembly_comparison.py
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import bd_materials as bm
from build123d import Color, Compound, Solid, export_gltf, export_step, import_step
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(__file__).resolve().parent
ROOT = OUT_DIR.parents[3]
CAD = ROOT / "Hardware/CAD"
BASE = CAD / "Archive/Baseline"
FRAME = CAD / "Production/Frame"
PRIOR_STEP = BASE / "baseline_full_asm.step"
AFTER_STEP = CAD / "Wiring_Parts/xz_manipulator_full_optimal.step"
AUDIT_PATH = FRAME / "baseline_audit.json"
OUT_FIG = OUT_DIR / "renders/compare_full_assembly.png"
LOGBOOK_FIG = ROOT / "docs/logbook/moris/figures/w10_cad_prior_after.png"
BLENDER_DEFAULT = Path(r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe")

# ---------------------------------------------------------------------------
# build123d v0.14 + bd_materials engineering material & color palette
# ---------------------------------------------------------------------------
MATS: dict[str, tuple[Color, object]] = {
    # Shared COTS hardware
    "alu_brushed": (
        Color("#CBD3DA"),
        bm.metals.aluminum(finish=bm.finishes.brushed()),
    ),
    "alu_bead": (
        Color("#BCC5CE"),
        bm.metals.aluminum(finish=bm.finishes.bead_blast()),
    ),
    "alu_dark_anodized": (
        Color("#3D4A58"),
        bm.metals.aluminum(finish=bm.finishes.anodize(Color("#3D4A58"))),
    ),
    "steel_machined": (
        Color("#9AA5B1"),
        bm.metals.stainless(finish=bm.finishes.brushed()),
    ),
    "steel_chrome": (
        Color("#D4DCE3"),
        bm.metals.alloy_steel(finish=bm.finishes.chrome()),
    ),
    "steel_dark": (
        Color("#3E4954"),
        bm.metals.alloy_steel(finish=bm.finishes.black_oxide()),
    ),
    "cast_zinc": (
        Color("#677380"),
        bm.metals.mild_steel(finish=bm.finishes.bead_blast()),
    ),
    "brass_machined": (
        Color("#D6A64F"),
        bm.metals.brass(finish=bm.finishes.brushed()),
    ),
    "nickel_magnet": (
        Color("#CFD7DF"),
        bm.metals.alloy_steel(finish=bm.finishes.nickel_plate()),
    ),
    "stepper_black": (
        Color("#222830"),
        bm.metals.mild_steel(
            finish=bm.finishes.powder_coat(Color("#222830"), bm.finishes.Sheen.MATTE)
        ),
    ),
    # Electronics, elastomers & industrial polymers
    "pcb_green": (
        Color("#147D54"),
        bm.plastics.fr4(color=Color("#147D54")),
    ),
    "ic_black": (
        Color("#1E232A"),
        bm.plastics.abs_(color=Color("#1E232A"), finish=bm.finishes.bead_blast()),
    ),
    "hiwin_green": (
        Color("#1A6E4E"),
        bm.plastics.pom(color=Color("#1A6E4E"), finish=bm.finishes.bead_blast()),
    ),
    "rubber_black": (
        Color("#21262D"),
        bm.plastics.rubber(color=Color("#21262D"), finish=bm.finishes.bead_blast()),
    ),
    "festo_blue": (
        Color("#1E80DF"),
        bm.plastics.tpu(color=Color("#1E80DF"), finish=bm.finishes.bead_blast()),
    ),
    "pu_cyan": (
        Color("#1FAEC0"),
        bm.plastics.tpu(color=Color("#1FAEC0")),
    ),
    # 3D-printed FDM PLA+ parts
    "fdm_prior_slate": (
        Color("#43586E"),
        bm.plastics.pla(
            color=Color("#43586E"), process=bm.processes.fdm(layer_height_mm=0.2)
        ),
    ),
    "fdm_prior_accent": (
        Color("#60778F"),
        bm.plastics.pla(
            color=Color("#60778F"), process=bm.processes.fdm(layer_height_mm=0.2)
        ),
    ),
    "fdm_after_teal": (
        Color("#0C5F70"),
        bm.plastics.pla(
            color=Color("#0C5F70"), process=bm.processes.fdm(layer_height_mm=0.2)
        ),
    ),
    "fdm_after_bright_teal": (
        Color("#1B8B97"),
        bm.plastics.pla(
            color=Color("#1B8B97"), process=bm.processes.fdm(layer_height_mm=0.2)
        ),
    ),
    "fdm_after_amber": (
        Color("#E69222"),
        bm.plastics.pla(
            color=Color("#E69222"), process=bm.processes.fdm(layer_height_mm=0.2)
        ),
    ),
    "fdm_after_copper": (
        Color("#D05323"),
        bm.plastics.pla(
            color=Color("#D05323"), process=bm.processes.fdm(layer_height_mm=0.2)
        ),
    ),
}


def apply_mat(solid: Solid, label: str, mat_key: str, *, prefix: bool) -> Solid:
    color, mat = MATS[mat_key]
    solid.label = f"{mat_key}__{label}" if prefix else label
    solid.color = color
    solid.material = mat
    return solid


def classify_stepper(solid: Solid, axis_x: bool) -> str:
    x, y, z = solid.bounding_box().size
    ax, u, v = (x, y, z) if axis_x else (z, x, y)
    if max(u, v) < 8.0 and ax > 30.0:
        return "steel_chrome"
    if max(u, v) < 8.0 and ax < 5.0:
        return "steel_machined"
    if ax > 20.0 and min(u, v) > 35.0:
        return "stepper_black"
    return "alu_bead"


def classify_as5600(solid: Solid, axis_x: bool) -> str:
    x, y, z = solid.bounding_box().size
    size = (y, z, x) if axis_x else (x, y, z)
    if min(size[:2]) > 20.0:
        return "pcb_green"
    if min(size[:2]) > 3.0:
        return "ic_black"
    return "steel_chrome"


def classify_coupler(solid: Solid) -> str:
    x, y, z = solid.bounding_box().size
    d = max(x, y)
    if d > 17.5 and z > 7.5:
        return "alu_brushed"
    if d > 17.5 and z > 4.0:
        return "alu_dark_anodized"
    if d > 17.0 and z <= 2.0:
        return "steel_chrome"
    if max(x, y, z) > 8.0:
        return "steel_dark"
    return "steel_machined"


def classify_hgh15(solid: Solid) -> str:
    _, y, z = solid.bounding_box().size
    vol = solid.volume
    if vol > 14000:
        return "steel_dark"
    if vol > 8000:
        return "hiwin_green"
    if y > 28.0 and z < 4.0:
        return "rubber_black"
    if 250 < vol < 300 and z > 8.0:
        return "brass_machined"
    return "steel_machined"


def classify_mgn12c(solid: Solid) -> str:
    vol = solid.volume
    if vol > 3000:
        return "steel_machined"
    if vol > 700:
        return "hiwin_green"
    if vol > 150:
        return "rubber_black"
    return "steel_dark"


def prior_mat_key(idx: int, solid: Solid, fname: str) -> str:
    if idx in (0, 3):
        return "nickel_magnet"
    if idx == 2:
        return classify_as5600(solid, axis_x=False)
    if idx == 8:
        return classify_as5600(solid, axis_x=True)
    if idx in (1, 6, 7, 9, 13, 22, 25):
        return "fdm_prior_slate"
    if idx in (4, 5):
        return "fdm_prior_accent"
    if idx == 10:
        return classify_mgn12c(solid)
    if idx in (11, 21, 26):
        return "steel_chrome" if idx == 21 else "steel_machined"
    if idx == 14:
        return classify_stepper(solid, axis_x=True)
    if idx == 20:
        return classify_stepper(solid, axis_x=False)
    if idx in (15, 16, 17, 27):
        return "alu_brushed" if idx in (15, 27) else "alu_bead"
    if idx == 18:
        return classify_coupler(solid)
    if idx == 19:
        return "brass_machined"
    if idx == 23:
        return classify_hgh15(solid)
    if idx == 24:
        return "cast_zinc"
    raise ValueError(f"Unhandled Prior idx={idx} {fname}")


def build_prior(*, prefix: bool = True, flat_for_glb: bool = True) -> Compound:
    """Attach colors & bd_materials to Prior baseline_full_asm.step.

    When flat_for_glb=False, preserves the 27-child top-level assembly tree
    matching baseline_audit.json while coloring every leaf solid.
    """
    with AUDIT_PATH.open(encoding="utf8") as f:
        audit = json.load(f)["parts"]
    non_empty = [r for r in audit if r["solids"] > 0]
    raw = import_step(PRIOR_STEP)
    if len(raw.children) != len(non_empty):
        raise RuntimeError(f"Prior STEP child count {len(raw.children)} != audit {len(non_empty)}")

    flat: list[Solid] = []
    grouped: list[Compound | Solid] = []
    for child, row in zip(raw.children, non_empty, strict=True):
        idx = row["idx"]
        stem = Path(row["file"]).stem
        solids = list(child.solids())
        colored_solids = [
            apply_mat(
                s,
                f"{idx:02d}-{stem}_{si}" if len(solids) > 1 else f"{idx:02d}-{stem}",
                prior_mat_key(idx, s, row["file"]),
                prefix=prefix,
            )
            for si, s in enumerate(solids, 1)
        ]
        flat.extend(colored_solids)
        if len(colored_solids) == 1:
            grouped.append(colored_solids[0])
        else:
            grouped.append(Compound(children=colored_solids, label=f"{idx:02d}-{stem}"))

    return Compound(
        children=flat if flat_for_glb else grouped,
        label="baseline_full_asm",
    )


def after_mat_key(name: str, solid: Solid) -> str:
    code = name.partition("-")[0]
    if name in (
        "ZGantry",
        "Z-StepperMount",
        "ZaxisTopMount",
        "X-StepperMount",
        "Encoder-Housing-z",
        "Encoder-Housing-x",
        "X-Idler-Housing",
        "Z-Limit",
    ):
        return "fdm_after_teal"
    if name == "X-Idler-Slider":
        return "fdm_after_bright_teal"
    if code in ("00", "03"):
        return "nickel_magnet"
    if code == "02":
        return classify_as5600(solid, axis_x=False)
    if code == "08":
        return classify_as5600(solid, axis_x=True)
    if code in ("11", "26"):
        return "steel_machined"
    if code == "21":
        return "steel_chrome"
    if code == "14":
        return classify_stepper(solid, axis_x=True)
    if code == "20":
        return classify_stepper(solid, axis_x=False)
    if code in ("15", "27"):
        return "alu_brushed"
    if code in ("16", "17"):
        return "alu_bead"
    if code == "18":
        return classify_coupler(solid)
    if code == "19":
        return "brass_machined"
    if code == "23":
        return classify_hgh15(solid)
    if code == "24":
        return "cast_zinc"
    if name == "Z-Limit Target face":
        return "festo_blue"
    if name == "Z-Limit LJ12A3":
        return "brass_machined"
    if name in ("Z-Limit Boot", "Z-Limit Cable"):
        return "rubber_black"
    if name.startswith("Z-Limit "):
        return "steel_machined"
    if (name.startswith("GT2 ") and "envelope" in name) or name == "GT2 idler 20T":
        return "alu_brushed"
    if name.startswith("GT2 "):
        return "rubber_black"
    if name.startswith("Idler "):
        return "brass_machined" if "nut" in name else "steel_dark"
    if name == "Optimal Bridge":
        return "fdm_after_teal"
    if name in ("Optimal Yoke", "Optimal Keeper", "Optimal Collet"):
        return "fdm_after_bright_teal"
    if name in ("Optimal Wheel", "Optimal Rack"):
        return "fdm_after_amber"
    if name == "Optimal Pinion":
        return "fdm_after_copper"
    if name == "Optimal MGN12H":
        return "steel_dark"
    if name.startswith("Optimal GT2"):
        return "rubber_black"
    if name in ("Optimal NEMA 0", "Optimal NEMA 2"):
        return "alu_bead"
    if name == "Optimal NEMA 1":
        return "stepper_black"
    if name == "Optimal Shaft":
        return "steel_chrome"
    if name.startswith("Optimal Inner"):
        return "steel_chrome"
    if name.startswith("Optimal Outer"):
        return "steel_machined"
    if name.startswith("Optimal Seal"):
        return "rubber_black"
    if name in ("Optimal MPCF", "Optimal Festo") or "insert" in name:
        return "brass_machined"
    if name in ("Optimal Release", "Optimal Bellows"):
        return "festo_blue"
    if name == "Optimal PU":
        return "pu_cyan"
    if name.startswith("Optimal "):
        return "steel_dark" if "nut" in name else "steel_chrome"
    raise ValueError(f"Unhandled After part: {name}")


def build_after(*, prefix: bool = True) -> Compound:
    raw = import_step(AFTER_STEP)
    out: list[Solid] = []
    for ci, child in enumerate(raw.children):
        name = child.label or f"part_{ci}"
        solids = list(child.solids())
        if len(solids) != 1:
            raise RuntimeError(f"Expected 1 solid for {name}, got {len(solids)}")
        s = solids[0]
        mk = after_mat_key(name, s)
        out.append(apply_mat(s, name, mk, prefix=prefix))
    return Compound(children=out, label="xz_manipulator_full_optimal")


def update_baseline_step() -> None:
    """Re-export baseline_full_asm.step with per-solid colors & names, verifying geometry."""
    orig = import_step(PRIOR_STEP)
    orig_solids, orig_vol = len(orig.solids()), orig.volume
    colored = build_prior(prefix=False, flat_for_glb=False)
    if len(colored.solids()) != orig_solids or abs(colored.volume - orig_vol) >= 1e-2:
        raise RuntimeError(
            f"Colored prior geometry mismatch: solids={len(colored.solids())}/{orig_solids}, "
            f"volume={colored.volume:.3f}/{orig_vol:.3f}"
        )
    fd, tmp_name = tempfile.mkstemp(
        dir=PRIOR_STEP.parent, prefix=f".{PRIOR_STEP.stem}-", suffix=".step"
    )
    os.close(fd)
    tmp_step = Path(tmp_name)
    try:
        if not export_step(colored, tmp_step):
            raise RuntimeError(f"Failed STEP export to {tmp_step}")
        check = import_step(tmp_step)
        if (
            len(check.children) != 27
            or len(check.solids()) != orig_solids
            or abs(check.volume - orig_vol) >= 0.05
        ):
            raise RuntimeError(
                f"STEP round-trip mismatch: children={len(check.children)}, "
                f"solids={len(check.solids())}/{orig_solids}, "
                f"volume={check.volume:.3f}/{orig_vol:.3f}"
            )
        os.replace(tmp_step, PRIOR_STEP)
    except BaseException:
        tmp_step.unlink(missing_ok=True)
        raise
    print(
        f"Updated {PRIOR_STEP.relative_to(ROOT)} with colors & labels "
        f"({len(check.children)} groups, {len(check.solids())} solids, "
        f"{PRIOR_STEP.stat().st_size / 1e6:.2f} MB)",
        flush=True,
    )


BLENDER_SCRIPT = r'''"""Headless Blender 5.0 Cycles (CUDA) studio renderer."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1 :]
GLB_PATH, OUT_PNG = Path(argv[0]), Path(argv[1])
RES_X, RES_Y = int(argv[2]), int(argv[3])


def hex_to_linear(hex_str: str):
    h = hex_str.lstrip("#")
    srgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (lin[0], lin[1], lin[2], 1.0)


MATERIAL_SPECS = {
    "alu_brushed": dict(color="#C4CFD9", metallic=0.91, roughness=0.25, kind="brushed_metal", aniso=0.40, bump=0.045, ao=0.34),
    "alu_bead": dict(color="#B4BFC9", metallic=0.87, roughness=0.36, kind="bead_metal", bump=0.050, ao=0.35),
    "alu_dark_anodized": dict(color="#2E3B48", metallic=0.88, roughness=0.28, kind="bead_metal", bump=0.030, ao=0.36),
    "steel_machined": dict(color="#96A3B0", metallic=0.95, roughness=0.22, kind="brushed_metal", aniso=0.28, bump=0.035, ao=0.35),
    "steel_chrome": dict(color="#CFD8E0", metallic=0.98, roughness=0.14, kind="polished_metal", bump=0.012, ao=0.30),
    "steel_dark": dict(color="#2C3540", metallic=0.78, roughness=0.35, kind="bead_metal", bump=0.035, ao=0.38),
    "cast_zinc": dict(color="#667380", metallic=0.76, roughness=0.44, kind="cast_metal", bump=0.075, ao=0.38),
    "brass_machined": dict(color="#DCAA44", metallic=0.96, roughness=0.23, kind="brushed_metal", aniso=0.32, bump=0.038, ao=0.34),
    "nickel_magnet": dict(color="#CBD4DC", metallic=0.97, roughness=0.16, kind="polished_metal", bump=0.012, ao=0.28),
    "stepper_black": dict(color="#1A2027", metallic=0.16, roughness=0.44, kind="powder_coat", bump=0.065, ao=0.42),
    "pcb_green": dict(color="#0F784D", metallic=0.04, roughness=0.24, coat=0.70, coat_rough=0.10, kind="pcb", bump=0.030, ao=0.34),
    "ic_black": dict(color="#181D23", metallic=0.0, roughness=0.48, kind="polymer", bump=0.030, ao=0.38),
    "hiwin_green": dict(color="#146F4B", metallic=0.0, roughness=0.35, coat=0.20, coat_rough=0.24, kind="polymer", bump=0.030, ao=0.36),
    "rubber_black": dict(color="#1A1F26", metallic=0.0, roughness=0.80, kind="rubber", bump=0.065, ao=0.42),
    "festo_blue": dict(color="#1272D8", metallic=0.0, roughness=0.38, coat=0.18, coat_rough=0.26, kind="polymer", bump=0.035, ao=0.34),
    "pu_cyan": dict(color="#15A4B8", metallic=0.0, roughness=0.20, coat=0.50, coat_rough=0.12, kind="polymer", bump=0.015, ao=0.28),
    "fdm_prior_slate": dict(color="#43586E", metallic=0.0, roughness=0.47, coat=0.10, coat_rough=0.38, kind="fdm", bump=0.048, ao=0.40),
    "fdm_prior_accent": dict(color="#60778F", metallic=0.0, roughness=0.47, coat=0.10, coat_rough=0.38, kind="fdm", bump=0.048, ao=0.40),
    "fdm_after_teal": dict(color="#0C5F70", metallic=0.0, roughness=0.45, coat=0.12, coat_rough=0.36, kind="fdm", bump=0.048, ao=0.40),
    "fdm_after_bright_teal": dict(color="#1B8B97", metallic=0.0, roughness=0.44, coat=0.14, coat_rough=0.34, kind="fdm", bump=0.048, ao=0.38),
    "fdm_after_amber": dict(color="#E69222", metallic=0.0, roughness=0.42, coat=0.15, coat_rough=0.32, kind="fdm", bump=0.042, ao=0.38),
    "fdm_after_copper": dict(color="#D05323", metallic=0.0, roughness=0.42, coat=0.15, coat_rough=0.32, kind="fdm", bump=0.042, ao=0.38),
}


def build_material(name: str, spec: dict, brush_axis: str = "Z"):
    mat = bpy.data.materials.new(name=f"Studio_{name}_{brush_axis}")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    base_col = hex_to_linear(spec["color"])
    bsdf.inputs["Metallic"].default_value = spec.get("metallic", 0.0)
    bsdf.inputs["Roughness"].default_value = spec.get("roughness", 0.4)
    if "coat" in spec:
        bsdf.inputs["Coat Weight"].default_value = spec["coat"]
        bsdf.inputs["Coat Roughness"].default_value = spec.get("coat_rough", 0.25)
    if "aniso" in spec:
        bsdf.inputs["Anisotropic"].default_value = spec["aniso"]

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    mapping = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(geom.outputs["Position"], mapping.inputs["Vector"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.022
    ao_ramp = nt.nodes.new("ShaderNodeMapRange")
    ao_ramp.inputs["From Min"].default_value = 0.12
    ao_ramp.inputs["From Max"].default_value = 1.0
    ao_ramp.inputs["To Min"].default_value = 1.0 - spec.get("ao", 0.34)
    ao_ramp.inputs["To Max"].default_value = 1.0
    nt.links.new(ao.outputs["AO"], ao_ramp.inputs["Value"])

    dark_col = (base_col[0] * 0.40, base_col[1] * 0.40, base_col[2] * 0.40, 1.0)
    kind = spec.get("kind", "polymer")
    bump_strength = spec.get("bump", 0.03)
    base_rough = spec.get("roughness", 0.4)

    if kind == "fdm":
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Z"
        wave.wave_profile = "SIN"
        wave.inputs["Scale"].default_value = 390.0
        wave.inputs["Distortion"].default_value = 1.0
        wave.inputs["Detail"].default_value = 2.0
        wave.inputs["Detail Scale"].default_value = 2.5
        nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])

        grain = nt.nodes.new("ShaderNodeTexNoise")
        grain.inputs["Scale"].default_value = 1100.0
        grain.inputs["Detail"].default_value = 6.0
        grain.inputs["Roughness"].default_value = 0.65
        nt.links.new(mapping.outputs["Vector"], grain.inputs["Vector"])

        m1 = nt.nodes.new("ShaderNodeMath")
        m1.operation = "MULTIPLY"
        m1.inputs[1].default_value = 0.58
        nt.links.new(wave.outputs["Fac"], m1.inputs[0])
        m2 = nt.nodes.new("ShaderNodeMath")
        m2.operation = "MULTIPLY"
        m2.inputs[1].default_value = 0.42
        nt.links.new(grain.outputs["Fac"], m2.inputs[0])
        comb = nt.nodes.new("ShaderNodeMath")
        comb.operation = "ADD"
        nt.links.new(m1.outputs["Value"], comb.inputs[0])
        nt.links.new(m2.outputs["Value"], comb.inputs[1])

        col_hi = tuple(min(1.0, c * 1.035) for c in base_col[:3]) + (1.0,)
        col_lo = tuple(c * 0.94 for c in base_col[:3]) + (1.0,)
        mix_fdm = nt.nodes.new("ShaderNodeMix")
        mix_fdm.data_type = "RGBA"
        mix_fdm.inputs["A"].default_value = col_lo
        mix_fdm.inputs["B"].default_value = col_hi
        nt.links.new(comb.outputs["Value"], mix_fdm.inputs["Factor"])

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.inputs["A"].default_value = dark_col
        nt.links.new(ao_ramp.outputs["Result"], mix_ao.inputs["Factor"])
        nt.links.new(mix_fdm.outputs["Result"], mix_ao.inputs["B"])
        nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

        rough_map = nt.nodes.new("ShaderNodeMapRange")
        rough_map.inputs["From Min"].default_value = 0.0
        rough_map.inputs["From Max"].default_value = 1.0
        rough_map.inputs["To Min"].default_value = max(0.24, base_rough - 0.06)
        rough_map.inputs["To Max"].default_value = min(0.85, base_rough + 0.08)
        nt.links.new(comb.outputs["Value"], rough_map.inputs["Value"])
        nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.00035
        nt.links.new(comb.outputs["Value"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    elif kind == "brushed_metal":
        scales = {"X": (1.6, 22.0, 22.0), "Y": (22.0, 1.6, 22.0), "Z": (22.0, 22.0, 1.6)}
        mapping.inputs["Scale"].default_value = scales[brush_axis]
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 240.0
        noise.inputs["Detail"].default_value = 8.0
        noise.inputs["Roughness"].default_value = 0.68
        nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

        col_hi = tuple(min(1.0, c * 1.05) for c in base_col[:3]) + (1.0,)
        col_lo = tuple(c * 0.90 for c in base_col[:3]) + (1.0,)
        mix_s = nt.nodes.new("ShaderNodeMix")
        mix_s.data_type = "RGBA"
        mix_s.inputs["A"].default_value = col_lo
        mix_s.inputs["B"].default_value = col_hi
        nt.links.new(noise.outputs["Fac"], mix_s.inputs["Factor"])

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.inputs["A"].default_value = dark_col
        nt.links.new(ao_ramp.outputs["Result"], mix_ao.inputs["Factor"])
        nt.links.new(mix_s.outputs["Result"], mix_ao.inputs["B"])
        nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

        rough_map = nt.nodes.new("ShaderNodeMapRange")
        rough_map.inputs["From Min"].default_value = 0.20
        rough_map.inputs["From Max"].default_value = 0.80
        rough_map.inputs["To Min"].default_value = max(0.10, base_rough - 0.07)
        rough_map.inputs["To Max"].default_value = min(0.65, base_rough + 0.09)
        nt.links.new(noise.outputs["Fac"], rough_map.inputs["Value"])
        nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.0003
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    else:
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.inputs["A"].default_value = dark_col
        mix_ao.inputs["B"].default_value = base_col
        nt.links.new(ao_ramp.outputs["Result"], mix_ao.inputs["Factor"])
        nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

        scales = {"bead_metal": 850.0, "cast_metal": 420.0, "powder_coat": 1050.0, "rubber": 1150.0, "pcb": 1600.0, "polished_metal": 700.0, "polymer": 850.0}
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scales.get(kind, 800.0)
        noise.inputs["Detail"].default_value = 7.0
        noise.inputs["Roughness"].default_value = 0.65
        nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

        rough_map = nt.nodes.new("ShaderNodeMapRange")
        rough_map.inputs["From Min"].default_value = 0.25
        rough_map.inputs["From Max"].default_value = 0.75
        rough_map.inputs["To Min"].default_value = max(0.08, base_rough - 0.05)
        rough_map.inputs["To Max"].default_value = min(0.92, base_rough + 0.06)
        nt.links.new(noise.outputs["Fac"], rough_map.inputs["Value"])
        nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.00035
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def setup_world():
    world = bpy.data.worlds.new("CAD_Studio_World")
    bpy.context.scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.62
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.36, 0.41, 0.47, 1.0)
    ramp.color_ramp.elements.new(0.42).color = (0.64, 0.69, 0.75, 1.0)
    ramp.color_ramp.elements.new(0.62).color = (1.0, 1.0, 1.0, 1.0)
    ramp.color_ramp.elements.new(0.76).color = (0.74, 0.79, 0.85, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.86, 0.90, 0.95, 1.0)
    map_z = nt.nodes.new("ShaderNodeMapRange")
    map_z.inputs["From Min"].default_value = -1.0
    map_z.inputs["From Max"].default_value = 1.0
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], map_z.inputs["Value"])
    nt.links.new(map_z.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_light(name, loc, target, energy, size, color):
    ld = bpy.data.lights.new(name=name, type="AREA")
    ld.energy, ld.shape, ld.size, ld.size_y, ld.color = energy, "RECTANGLE", size, size * 0.68, color
    obj = bpy.data.objects.new(name=name, object_data=ld)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (target - loc).normalized().to_track_quat("-Z", "Y").to_euler()


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("CUDA", "OPTIX"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(d.type == backend for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == backend
            scene.cycles.device = "GPU"
            break
    except Exception:
        pass
else:
    scene.cycles.device = "CPU"

scene.cycles.samples = 112
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.012
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
scene.cycles.max_bounces = 8
scene.render.resolution_x, scene.render.resolution_y = RES_X, RES_Y
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Punchy"
except Exception:
    scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = -0.45

bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))
mats = {}
for k, spec in MATERIAL_SPECS.items():
    if spec.get("kind") == "brushed_metal":
        for ax in ("X", "Y", "Z"):
            mats[(k, ax)] = build_material(k, spec, ax)
    else:
        m = build_material(k, spec, "Z")
        for ax in ("X", "Y", "Z"):
            mats[(k, ax)] = m

mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
depsgraph = bpy.context.evaluated_depsgraph_get()
for obj in mesh_objs:
    cands = [obj.name]
    p = obj.parent
    while p is not None:
        cands.append(p.name)
        p = p.parent
    key = next((c.split("__", 1)[0] for c in cands if "__" in c and c.split("__", 1)[0] in MATERIAL_SPECS), None)
    if key:
        eo = obj.evaluated_get(depsgraph)
        corners = [eo.matrix_world @ Vector(c) for c in eo.bound_box]
        spans = [max(c[i] for c in corners) - min(c[i] for c in corners) for i in range(3)]
        obj.data.materials.clear()
        obj.data.materials.append(mats[(key, "XYZ"[spans.index(max(spans))])])

all_pts = [o.evaluated_get(depsgraph).matrix_world @ Vector(c) for o in mesh_objs for c in o.evaluated_get(depsgraph).bound_box]
min_v = Vector([min(p[i] for p in all_pts) for i in range(3)])
max_v = Vector([max(p[i] for p in all_pts) for i in range(3)])
center, diag = (min_v + max_v) * 0.5, (max_v - min_v).length

look_dir = Vector((-1.0, -0.67, -0.48)).normalized()
cam_data = bpy.data.cameras.new("OrthoCam")
cam_data.type, cam_data.clip_start, cam_data.clip_end = "ORTHO", 0.01, diag * 20.0
cam_obj = bpy.data.objects.new("OrthoCam", cam_data)
bpy.context.collection.objects.link(cam_obj)
cam_obj.location = center - look_dir * (diag * 3.0)
cam_obj.rotation_euler = look_dir.to_track_quat("-Z", "Y").to_euler()
scene.camera = cam_obj

bpy.context.view_layer.update()
inv_cam = cam_obj.matrix_world.inverted()
xs, ys = [], []
for obj in mesh_objs:
    eo = obj.evaluated_get(depsgraph)
    m = inv_cam @ eo.matrix_world
    for v in eo.data.vertices:
        pt = m @ v.co
        xs.append(pt.x)
        ys.append(pt.y)
cam_obj.location = cam_obj.matrix_world @ Vector(((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5, 0.0))
cam_data.ortho_scale = max(max(xs) - min(xs), (max(ys) - min(ys)) * (RES_X / RES_Y)) * 1.07

setup_world()
cam_right = look_dir.cross(Vector((0, 0, 1))).normalized()
cam_up = cam_right.cross(look_dir).normalized()
cam_back = -look_dir
add_light("Key", center + (cam_back * 1.25 + cam_right * 1.05 + cam_up * 0.62) * diag, center, 120.0 * diag**2, 0.95 * diag, (1.0, 0.985, 0.96))
add_light("Fill", center + (cam_back * 0.95 - cam_right * 1.25 + cam_up * 0.15) * diag, center, 52.0 * diag**2, 1.35 * diag, (0.89, 0.95, 1.0))
add_light("Rim", center + (-cam_back * 0.85 - cam_right * 0.55 + cam_up * 1.15) * diag, center, 90.0 * diag**2, 0.85 * diag, (0.95, 0.98, 1.0))
add_light("Bounce", center + (cam_back * 0.70 + cam_right * 0.15 - cam_up * 1.05) * diag, center, 28.0 * diag**2, 1.4 * diag, (0.95, 0.97, 1.0))

scene.render.filepath = str(OUT_PNG)
bpy.ops.render.render(write_still=True)
'''


def compose_plate(prior_png: Path, after_png: Path, out_path: Path) -> None:
    """Compose crisp 2400x1500 Prior vs. After plate with material legend bar."""
    from matplotlib import get_data_path

    fonts = Path(get_data_path()) / "fonts/ttf"
    f_heading = ImageFont.truetype(str(fonts / "DejaVuSans-Bold.ttf"), 44)
    f_sub = ImageFont.truetype(str(fonts / "DejaVuSans.ttf"), 24)
    f_legend = ImageFont.truetype(str(fonts / "DejaVuSans.ttf"), 22)
    f_legend_b = ImageFont.truetype(str(fonts / "DejaVuSans-Bold.ttf"), 22)

    W, H = 2400, 1500
    page = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(page)

    headers = [
        ("Prior", "Baseline assembly", "#3F5368", prior_png),
        ("After", "Production 36T : 36T", "#0B5E6F", after_png),
    ]

    # Subtle center vertical divider rule between Prior & After panels
    draw.line((W // 2, 130, W // 2, 1315), fill="#E4EAEF", width=2)

    for j, (side, subtitle, color, png_path) in enumerate(headers):
        x0 = j * 1200 + 60
        panel_w = 1080
        draw.text((x0, 44), f"{side}   /   {subtitle}", font=f_heading, fill=color)
        draw.line((x0, 112, x0 + panel_w, 112), fill=color, width=5)

        with Image.open(png_path) as img:
            if img.mode != "RGBA":
                raise RuntimeError(f"Expected RGBA PNG, got {img.mode}: {png_path}")
            box = img.getbbox()
            if box is None:
                raise RuntimeError(f"Empty PNG image: {png_path}")
            crop = img.crop(box)
            # Generous viewport height & width with balanced optical centering
            crop.thumbnail((1040, 1150), Image.Resampling.LANCZOS)
            px = x0 + (panel_w - crop.width) // 2
            py = 136 + (1170 - crop.height) // 2
            page.paste(crop, (px, py), crop)

    # Subtle top border of footer / material swatch strip
    draw.line((60, 1338, W - 60, 1338), fill="#DCE3E9", width=2)

    # Material & finish legend strip
    swatches = [
        ("#C4CFD9", "Anodized Al"),
        ("#96A3B0", "Stainless / Chrome"),
        ("#DCAA44", "Machined Brass"),
        ("#222830", "Stepper / GT2"),
        ("#146F4B", "HIWIN / PCB"),
        ("#1272D8", "Festo Vacuum"),
        ("#43586E", "FDM PLA+ (Prior)"),
        ("#0C5F70", "FDM PLA+ (After)"),
        ("#E69222", "36T:36T Gears"),
    ]
    lx = 60
    ly = 1364
    draw.text((lx, ly), "Materials:", font=f_legend_b, fill="#2A3B4C")
    lx += 130
    for hex_c, label in swatches:
        draw.rounded_rectangle(
            (lx, ly + 4, lx + 22, ly + 26),
            radius=4,
            fill=hex_c,
            outline="#B8C4CE",
            width=1,
        )
        lx += 30
        draw.text((lx, ly), label, font=f_legend, fill="#3D4F60")
        bbox = draw.textbbox((0, 0), label, font=f_legend)
        lx += (bbox[2] - bbox[0]) + 32

    draw.text(
        (60, 1424),
        "Installed orientation   /   Orthographic views fitted independently, not to scale   ·   "
        "PBR materials via build123d 0.14 (bd_materials) & Blender Cycles",
        font=f_sub,
        fill="#536578",
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    page.save(out_path, dpi=(300, 300))
    print(f"Saved comparison figure: {out_path} ({W}x{H})", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--blender",
        type=Path,
        default=BLENDER_DEFAULT,
        help="Path to blender.exe (default: Blender 5.0)",
    )
    parser.add_argument(
        "--prior-png",
        type=Path,
        help="Reuse an existing rendered Prior RGBA PNG instead of re-rendering",
    )
    parser.add_argument(
        "--after-png",
        type=Path,
        help="Reuse an existing rendered After RGBA PNG instead of re-rendering",
    )
    parser.add_argument(
        "--update-baseline-step",
        action="store_true",
        help="Update Hardware/CAD/Archive/Baseline/baseline_full_asm.step with colors & names",
    )
    parser.add_argument(
        "--sync-logbook",
        action="store_true",
        help="Also copy the generated figure to docs/logbook/moris/figures/w10_cad_prior_after.png",
    )
    args = parser.parse_args()

    if args.update_baseline_step:
        update_baseline_step()

    if args.prior_png and args.after_png:
        compose_plate(args.prior_png, args.after_png, OUT_FIG)
    else:
        blender_exe = args.blender if args.blender.is_file() else shutil.which("blender")
        if not blender_exe:
            raise FileNotFoundError(f"Blender executable not found at {args.blender}")
        with tempfile.TemporaryDirectory(prefix="cad-pbr-render-") as tmp:
            work = Path(tmp)
            worker = work / "blender_worker.py"
            worker.write_text(BLENDER_SCRIPT, encoding="utf8")

            jobs: list[tuple[Path, Path]] = []
            prior_png = args.prior_png
            if prior_png is None:
                prior_glb = work / "prior_pbr.glb"
                prior_png = work / "prior.png"
                print("Exporting Prior PBR GLB via build123d + bd_materials...", flush=True)
                ok = export_gltf(
                    build_prior(prefix=True, flat_for_glb=True),
                    prior_glb,
                    binary=True,
                    linear_deflection=0.06,
                    angular_deflection=0.15,
                )
                if not ok:
                    raise RuntimeError(f"Failed GLB export: {prior_glb}")
                jobs.append((prior_glb, prior_png))

            after_png = args.after_png
            if after_png is None:
                after_glb = work / "after_pbr.glb"
                after_png = work / "after.png"
                print("Exporting After PBR GLB via build123d + bd_materials...", flush=True)
                ok = export_gltf(
                    build_after(prefix=True),
                    after_glb,
                    binary=True,
                    linear_deflection=0.06,
                    angular_deflection=0.15,
                )
                if not ok:
                    raise RuntimeError(f"Failed GLB export: {after_glb}")
                jobs.append((after_glb, after_png))

            for glb, png in jobs:
                subprocess.run(
                    [
                        str(blender_exe),
                        "-b",
                        "--python-exit-code",
                        "1",
                        "--python",
                        str(worker),
                        "--",
                        str(glb),
                        str(png),
                        "2200",
                        "2000",
                    ],
                    check=True,
                )
            compose_plate(prior_png, after_png, OUT_FIG)

    if args.sync_logbook:
        shutil.copy2(OUT_FIG, LOGBOOK_FIG)
        print(f"Synced logbook figure: {LOGBOOK_FIG}", flush=True)


if __name__ == "__main__":
    main()
