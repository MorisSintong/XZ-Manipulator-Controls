"""Run the original per-part manifold and DFM tools on a variant package."""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
from Hardware.CAD.Production.X_Carriage_Optimal import mesh_study as mesh
from Hardware.CAD.Production.X_Carriage_Optimal import model as m
from Hardware.CAD.Production.X_Carriage_Optimal import verify as v
from Hardware.CAD.Production.X_Carriage_Optimal.variants.model import DRIVES


def main(folder: Path) -> None:
    m.PARTS = folder / "parts"
    mesh.REPORT = folder / "verification_report.json"
    with ThreadPoolExecutor(max_workers=3) as pool:
        augura = dict(zip(m.PRINT, pool.map(v.dfm, m.PRINT), strict=True))
    assert all(result["exit_code"] in (0, 1) for result in augura.values()), augura
    mesh.main()
    report = json.loads(mesh.REPORT.read_text(encoding="utf8"))
    report["augura"] = augura
    for name in m.PRINT:
        part = report["mesh_study"][name]
        assert part["manifold3d"]["watertight"]
        if name in ("Wheel", "Pinion"):
            assert part["cad_step_dfm"]["exit_code"] == 0, name
        else:
            assert part["cad_step_dfm"]["exit_code"] in (0, 1), name
    mesh.REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main(DRIVES[sys.argv[1]].folder)
