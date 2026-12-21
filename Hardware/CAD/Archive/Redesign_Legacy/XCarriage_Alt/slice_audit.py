"""Run from workspace root as Hardware.CAD.Archive.Redesign_Legacy.XCarriage_Alt.slice_audit [part ...]."""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

OUT = Path(__file__).resolve().parent
PROFILES = Path("C:/Users/limbongmoris/Tools/OrcaSlicer/cli_defaults")
MACHINE, PROCESS, MATERIAL = [
    PROFILES / name
    for name in ("machine_04mm.json", "process_020mm.json", "filament_pla.json")
]


def parse(path: Path) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    spans = {}
    label = ""
    x = y = z = 0.0
    relative = False
    grams = seconds = None
    layers = 0
    with path.open(encoding="utf-8") as stream:
        for raw in stream:
            line = raw.strip()
            if line.startswith(";TYPE:"):
                label = line.removeprefix(";TYPE:")
            elif line.startswith(";Z:"):
                z = float(line[3:])
                layers += 1
            elif line.startswith("; total filament used [g] ="):
                grams = float(line.split("=")[1])
            elif line.startswith("; estimated printing time (normal mode) ="):
                time = line.split("=")[1].strip()
                seconds = sum(
                    int(n) * {"h": 3600, "m": 60, "s": 1}[u]
                    for n, u in re.findall(r"(\d+)([hms])", time)
                )
            elif line.startswith(("M82", "M83")):
                relative = line.startswith("M83")
            elif line.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
                words = {
                    a[0]: float(a[1:])
                    for a in line.partition(";")[0].split()[1:]
                    if a[0] in "XYE"
                }
                start = x, y
                x, y = words.get("X", x), words.get("Y", y)
                if words.get("E", 0) <= 0 or start == (x, y):
                    continue
                assert relative, "Expected M83 extrusion"
                counts[label] += 1
                if label not in ("Overhang wall", "Bridge"):
                    continue
                feature = spans.setdefault(label, {})
                layer = feature.setdefault(
                    str(z),
                    {"moves": 0, "max_move_mm": 0.0, "xy_bounds_mm": [x, y, x, y]},
                )
                layer["moves"] += 1
                layer["max_move_mm"] = max(
                    layer["max_move_mm"], round(math.dist(start, (x, y)), 4)
                )
                a, b, c, d = layer["xy_bounds_mm"]
                layer["xy_bounds_mm"] = [
                    min(a, x, start[0]),
                    min(b, y, start[1]),
                    max(c, x, start[0]),
                    max(d, y, start[1]),
                ]
    assert grams and seconds and layers and counts["Outer wall"]
    assert not any("Support" in label for label in counts)
    return {
        "filament_g": grams,
        "time_s": seconds,
        "layers": layers,
        "extruding_xy_moves": {"Overhang wall": 0, "Bridge": 0, **counts},
        "features_by_layer_z_mm": spans,
        "gcode_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def audit(stem: str) -> dict[str, Any]:
    ref = stem == "reference"
    step = (
        OUT.parent / "parts_print/X-Carriage_print.step"
        if ref
        else OUT / "parts_print" / f"{stem}_print.step"
    )
    stl = OUT.parent / "parts/X-Carriage.stl" if ref else OUT / f"{stem}.stl"
    with TemporaryDirectory(dir=OUT) as folder:
        subprocess.run(
            [
                PROFILES.parent / "orca-slicer.exe",
                "--slice",
                "0",
                "--load-settings",
                f"{MACHINE};{PROCESS}",
                "--load-filaments",
                str(MATERIAL),
                "--outputdir",
                folder,
                str(stl),
            ],
            check=True,
        )
        result = parse(Path(folder) / "plate_1.gcode")
    augura = subprocess.run(
        [
            "uv",
            "tool",
            "run",
            "--python",
            "3.12",
            "augura",
            "analyze",
            step,
            "--format",
            "json",
            "--exit-code",
        ],
        text=True,
        capture_output=True,
    )
    if not augura.stdout:
        raise RuntimeError(augura.stderr)
    findings = json.loads(augura.stdout)["findings"]
    result["augura"] = {
        s: sum(f["severity"] == s for f in findings) for s in ("error", "warning")
    }
    result["augura"]["findings"] = findings
    cad = subprocess.run(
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
            step,
            "--process",
            "printing",
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    if not cad.stdout:
        raise RuntimeError(cad.stderr)
    result["cad"] = json.loads(cad.stdout)["summary"]
    result["stl_sha256"] = hashlib.sha256(stl.read_bytes()).hexdigest()
    print(
        stem,
        result["filament_g"],
        result["time_s"],
        result["extruding_xy_moves"]["Overhang wall"],
        result["extruding_xy_moves"]["Bridge"],
        result["augura"],
        result["cad"],
        flush=True,
    )
    return result


if __name__ == "__main__":
    for name in sys.argv[1:] or [
        "reference",
        *sorted(p.stem for p in OUT.glob("*.stl")),
    ]:
        data = audit(name)
        (OUT / f"{name}_slice.json").write_text(
            json.dumps(data, indent=2), encoding="utf-8"
        )
