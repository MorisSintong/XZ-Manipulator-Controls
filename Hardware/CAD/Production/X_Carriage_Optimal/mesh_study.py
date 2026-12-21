"""Run after verify.py. Merge the isolated printing check and manifold topology."""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import manifold3d as mf
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from Hardware.CAD.Production.X_Carriage_Optimal import model as m

REPORT = m.ARCHIVE / "verification_report.json"


def inspect(name: str) -> tuple[str, dict[str, object]]:
    stem = m.part_stem(name)
    mesh = trimesh.load_mesh(stem.with_suffix(".stl"))
    solid = mf.Manifold(
        mf.Mesh(mesh.vertices.astype("float32"), mesh.faces.astype("uint32"))
    )
    chi = solid.num_vert() - solid.num_edge() + solid.num_tri()
    assert solid.status() == mf.Error.NoError and not solid.is_empty(), name
    assert chi == mesh.euler_number == 2 - 2 * solid.genus(), name
    assert abs(solid.volume() - mesh.volume) < 0.001, name
    proc = subprocess.run(
        [
            "uv",
            "tool",
            "run",
            "--python",
            "3.12",
            "--from",
            "cad[build123d,trimesh]",
            "cad",
            "step",
            "dfm",
            str(stem.with_suffix(".step")),
            "--process",
            "printing",
            "--technology",
            "fdm",
            "--nozzle",
            "0.4",
            "--layer-height",
            "0.2",
            "--angle-limit",
            "45",
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    if not proc.stdout or proc.returncode not in (0, 1, 3):
        raise RuntimeError(proc.stderr)
    print(
        name,
        solid.status(),
        chi,
        solid.genus(),
        "cad exit",
        proc.returncode,
        flush=True,
    )
    return name, {
        "manifold3d": {
            "status": str(solid.status()),
            "watertight": bool(mesh.is_watertight),
            "vertices": solid.num_vert(),
            "edges": solid.num_edge(),
            "triangles": solid.num_tri(),
            "euler": chi,
            "genus": solid.genus(),
            "volume_mm3": solid.volume(),
        },
        "cad_step_dfm": {
            "exit_code": proc.returncode,
            "result": json.loads(proc.stdout),
        },
    }


def main() -> None:
    names = json.loads(REPORT.read_text(encoding="utf-8"))["parts"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        records = dict(pool.map(inspect, names))
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    report["mesh_study"] = records
    report["print_review"] = {
        "Collet": "Projection is inside the convex hull of bed contacts: largest angular gap below 180 degrees. No support required.",
        "Rack": "Augura reports a local thin feature; this is distinct from the full tooth backing. Use variable-width/single-line tooth crests with a 0.4 mm nozzle. Check all teeth in preview and test actual belt engagement.",
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
