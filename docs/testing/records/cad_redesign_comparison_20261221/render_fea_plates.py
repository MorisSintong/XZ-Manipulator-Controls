"""Re-solve the 16 matched fine meshes and render shared-scale static response plates."""

from __future__ import annotations

import argparse
import csv
import json
import math
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import matplotlib as mpl
import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize, PowerNorm
from matplotlib.figure import Figure

if TYPE_CHECKING or __package__:
    from . import run_comparison_study as study
else:
    import run_comparison_study as study

OUT = study.OUT / "fea_plates"
# One orthographic camera per pair: elevation and azimuth in world coordinates.
VIEWS = {
    "Prior_ZGantry": ("zgantry", "Z gantry", 24, 34),
    "Prior_Z-StepperMount": ("z_steppermount", "Z stepper mount", 29, -67),
    "Prior_ZaxisTopMount": ("zaxistopmount", "Z axis top mount", -40, -66),
    "Prior_X-StepperMount": ("x_steppermount", "X stepper mount", 25, 33),
    "Prior_Encoder-Housing-x": ("encoder_housing_x", "X encoder housing", 19, -22),
    "Prior_Encoder-Housing-z": ("encoder_housing_z", "Z encoder housing", 62, -35),
    "Prior_X-Carriage": ("x_carriage_saddle", "X carriage → saddle", 36, 37),
    "Prior_tabs": ("tabs_rack", "Two tabs → rack", 39, -32),
}


@dataclass
class Response:
    xyz: np.ndarray
    tri: np.ndarray
    stress: np.ndarray
    displacement: np.ndarray
    peak: float
    p99: float
    sf_z: float
    stiffness: float
    elements: int


def von_mises(tensors):
    xx, yy, zz, xy, xz, yz = tensors.T
    return np.sqrt(
        ((xx - yy) ** 2 + (yy - zz) ** 2 + (zz - xx) ** 2) / 2
        + 3 * (xy**2 + xz**2 + yz**2)
    )


def nodal_stress(path, count):
    # CalculiX FRD uses adjacent, fixed-width signed tensor components.
    tensors = np.full((count, 6), np.nan)
    with path.open() as frd:
        for line in frd:
            if line.startswith(" -4") and line.split()[1] == "STRESS":
                break
        for row in frd:
            if row.startswith(" -3"):
                break
            if row.startswith(" -1"):
                tensors[int(row[3:13]) - 1] = [
                    float(row[i : i + 12]) for i in range(13, 85, 12)
                ]
    if not np.isfinite(tensors).all():
        raise ValueError(f"Incomplete nodal stresses in {path}")
    return von_mises(tensors)


def response(job, row, fine, *, solve):
    path, folder, size = job
    name = path.stem.split("_", 1)[1]
    xyz, tets, tri, volume, _ = study.mesh(path, size)
    fixed, loads, _, reference = study.conditions(name, xyz, tri, study.physics())
    if solve:
        folder.mkdir()
        study.run_ccx(folder, path, volume, xyz, tets, fixed, loads, nodal_stress=True)

    with (folder / "job.dat").open() as data:
        u = study.field(data, "displacements", len(xyz))
        ip = study.field(data, "stresses", len(tets) * 4)
    if len(ip) != 4 * len(tets) or not np.array_equal(
        np.sort(u[:, 0]), np.arange(1, len(xyz) + 1)
    ):
        raise ValueError(f"Incomplete fields for {path.stem}")
    stress = nodal_stress(folder / "job.frd", len(xyz))
    displacement = np.empty(len(xyz))
    displacement[u[:, 0].astype(int) - 1] = np.linalg.norm(u[:, 1:4], axis=1) * 1000
    vm = von_mises(ip[:, 2:8])
    peak, p99 = float(vm.max()), float(np.percentile(vm, 99))
    sf_z = study.MATERIAL["Z_MPa"] / peak
    stiffness = reference / (displacement.max() / 1000)
    # The locked study reports Gauss-point stress, not extrapolated nodal stress.
    remeshed = (len(xyz), len(tets)) != (fine["nodes"], fine["elements"])
    if remeshed:
        print(f"{path.stem}: remeshed {fine['nodes']} → {len(xyz)} nodes; using live fields")
    for key, actual in {
        "h_mm": size,
        "nodes": len(xyz),
        "elements": len(tets),
        "fixed_nodes": fixed.sum(),
        "reference_N": reference,
        "peak_MPa": peak,
        "P99_MPa": p99,
        "max_um": displacement.max(),
        "stiffness_N_mm": stiffness,
        "SF_Z": sf_z,
    }.items():
        expected = fine[key]
        if float(row[key]) != expected:
            raise ValueError(f"{path.stem} {key}: CSV and JSON disagree")
        # Re-fusing the bonded STEP can change local triangulation. Keep the
        # requested mesh size and force exact, and reject >0.5% remesh drift.
        tolerance = 0.005 if remeshed and key not in ("h_mm", "reference_N") else 1e-10
        if not math.isclose(actual, expected, rel_tol=tolerance):
            raise ValueError(f"{path.stem} {key}: {actual} != {expected}")
    print(
        f"{path.stem}: nodal {stress.max():.6f} MPa; verified Gauss {peak:.6f} MPa, "
        f"P99 {p99:.6f} MPa, max {displacement.max():.6f} µm",
        flush=True,
    )
    return Response(xyz, tri, stress, displacement, peak, p99, sf_z, stiffness, len(tets))


def project(case, elev, azim):
    # Preserve every quadratic midside node; paint the far facets first.
    faces = case.tri[:, [[0, 3, 5], [3, 1, 4], [5, 4, 2], [3, 4, 5]]].reshape(-1, 3)
    el, az = np.radians([elev, azim])
    view = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    right = np.array([-np.sin(az), np.cos(az), 0])
    projected = case.xyz @ np.stack([right, np.cross(view, right), view]).T
    faces = faces[projected[faces, 2].mean(axis=1).argsort()]
    return projected[faces, :2], faces


def plate(view, prior, after):
    stem, title, elev, azim = view
    fig = Figure(figsize=(14, 12), facecolor="white")
    ink = "#152f40"

    def text(x, y, label, size, bold=False, align="left", color=ink):
        fig.text(
            x, y, label, fontsize=size, ha=align,
            weight="bold" if bold else "normal", color=color,
        )

    text(0.04, 0.955, f"{title}   /   Prior vs. After static response", 19, True)
    text(
        0.04, 0.925,
        f"PLA+   ·   {study.MATERIAL['E_MPa'] / 1000:.1f} GPa   ·   Fine mesh   /   "
        f"{prior.elements:,} → {after.elements:,} C3D10 elements",
        11,
    )
    text(
        0.96, 0.956,
        f"Stiffness   {prior.stiffness:,.2f} → {after.stiffness:,.2f} N/mm",
        13, True, "right",
    )
    text(
        0.96, 0.925, f"SF_Z   {prior.sf_z:.2f} → {after.sf_z:.2f}",
        12, True, "right", "#ae3a17" if after.sf_z < 1 else "#096e6a",
    )
    cases = (prior, after)
    meshes = [project(case, elev, azim) for case in cases]
    for row, (label, cmap, vmax) in enumerate([
        ("von Mises stress", "inferno", max(c.stress.max() for c in cases)),
        ("Displacement magnitude", "viridis", max(c.displacement.max() for c in cases)),
    ]):
        norm = Normalize(0, vmax) if row else PowerNorm(0.6, 0, vmax)
        y = 0.875 - row * 0.434
        for j, (case, (vertices, faces)) in enumerate(zip(cases, meshes, strict=True)):
            left = 0.04 + 0.485 * j
            side = "PRIOR" if not j else "AFTER"
            text(left, y, f"{side}   /   {label}", 14, True)
            if not row:
                field = case.stress
                caption = (
                    f"Nodal max  {field.max():.3f} MPa  ·  Gauss max  {case.peak:.3f} MPa"
                    f"  ·  P99  {case.p99:.3f} MPa  ·  SF_Z  {case.sf_z:.2f}"
                )
            else:
                field = case.displacement
                caption = (
                    f"Nodal max   {field.max():,.3f} µm     ·     Stiffness   {case.stiffness:,.2f} N/mm"
                )
            text(left, y - 0.027, caption, 10.5)
            ax = fig.add_axes((left, y - 0.333, 0.435, 0.294))
            ax.set_aspect("equal")
            ax.set_axis_off()
            colors = mpl.colormaps[cmap](norm(field[faces].mean(axis=1)))
            ax.add_collection(PolyCollection(
                vertices, facecolors=colors, edgecolors="face", linewidths=0.28,
            ))
            ax.autoscale_view()
            ax.margins(0.025)
        bar = fig.add_axes((0.062, y - 0.36, 0.876, 0.014))
        fig.colorbar(
            ScalarMappable(norm, cmap), cax=bar, orientation="horizontal",
            ticks=np.linspace(0, vmax, 6), format="%.3f",
        )
    text(
        0.04, 0.017,
        "Undeformed geometry   /   views fitted independently   /   shared scales: stress γ = 0.6, displacement linear"
        f"   /   SF_Z = {study.MATERIAL['Z_MPa']} MPa ÷ Gauss max",
        10,
    )
    fig.savefig(OUT / f"fea_{stem}.png", dpi=150)


def render(work, steps, *, solve=True):
    results = json.loads((study.OUT / "results.json").read_text(encoding="utf8"))
    with (study.OUT / "comparison_summary.csv").open(newline="", encoding="utf8") as f:
        rows = {r["model"]: r for r in csv.DictReader(f) if r["level"] == "fine"}
    jobs = {
        p.stem: (steps / p.name, d, h)
        for p, d, h in study.jobs(work)
        if d.name.endswith("_fine")
    }
    OUT.mkdir(exist_ok=True)
    for pair in results["pairs"]:
        cases = [
            response(jobs[tag], rows[tag], results["parts"][tag]["fine"], solve=solve)
            for tag in (pair["Prior"], pair["After"])
        ]
        plate(VIEWS[pair["Prior"]], *cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--study-work", type=Path,
        help="Read original STEP inputs from a retained comparison --keep-work directory",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="cad-fea-") as directory:
        work = Path(directory)
        if args.study_work:
            steps = args.study_work.resolve()
        else:
            study.geometry(work)
            steps = work
        render(work, steps)
