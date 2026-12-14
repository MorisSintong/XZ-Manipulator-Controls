"""Orthographic views from the saved FreeCAD document, using bundled VTK offscreen."""

from importlib import import_module
from pathlib import Path

App = import_module("FreeCAD")
vtk = import_module("vtk")
Part = import_module("Part")
OUT = Path(__file__).resolve().parent
COLORS = {
    "Carriage": "227380",
    "Rack": "2d5268",
    "OtherClamp": "ffba52",
    "BearingCup": "268d96",
    "LowerCup": "31737d",
    "CollarCover": "235767",
    "Gland": "3f98a6",
    "Manifold": "236673",
    "NippleCap": "3d94a2",
    "CupKey": "256675",
    "CupCage": "4294a0",
    "Nipple": "ffcf7b",
    "LowerLocknut": "9c5729",
    "UpperLocknut": "9c5729",
    "LowerFaceSeal": "ff3535",
    "UpperFaceSeal": "ff3535",
    "Seal": "e53738",
    "FestoBellows": "2781cf",
    "FestoPlug": "c39245",
    "FestoOL": "323b4d",
    "Pinion": "b0572a",
    "Spindle": "f2aa33",
    "PCF0601": "bf9346",
    "Tube": "46b6d2",
    "Vacuum": "5ce6ee",
    "Upper608": "a3b7c6",
    "Lower608": "a3b7c6",
    "StopCollar": "536578",
    "ThrustShim": "c7d8de",
    "InnerSpacer": "687a87",
    "NEMA11": "304052",
    "MotorShaft": "acc5d2",
    "MGN12H_Gauge": "5193a7",
    "Clamp": "ffba52",
    "NX_id12": "45788f",
    "NX_id18": "b0c2cd",
    "NX_id13": "698395",
    "NX_id17": "43556a",
}


def actor(name, shape):
    if not shape.Solids:
        return None
    points, triangles = shape.tessellate(0.035)
    xyz, cells = vtk.vtkPoints(), vtk.vtkCellArray()
    for p in points:
        xyz.InsertNextPoint(tuple(p))
    for t in triangles:
        cells.InsertNextCell(3, t)
    poly = vtk.vtkPolyData()
    poly.SetPoints(xyz)
    poly.SetPolys(cells)
    weld = vtk.vtkCleanPolyData()
    weld.SetInputData(poly)
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputConnection(weld.GetOutputPort())
    normals.SetFeatureAngle(35)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(normals.GetOutputPort())
    a = vtk.vtkActor()
    a.SetMapper(mapper)
    color = (
        "aebec8"
        if name.startswith("NX_")
        else ("d8a64b" if "Insert" in name else "38455a")
    )
    c = COLORS.get(name, color)
    prop = a.GetProperty()
    prop.SetColor(*(int(c[i : i + 2], 16) / 255 for i in (0, 2, 4)))
    prop.SetAmbient(0.19)
    prop.SetDiffuse(0.83)
    prop.SetSpecular(0.17)
    prop.SetSpecularPower(32)
    return a


def explode(name):
    # Separate the clamp on the left and align all cartridge layers on the right.
    if name.startswith("ClampBolt"):
        return (-55, -10, 63)
    if name in ("Clamp", "OtherClamp"):
        return (-55, -10, 45)
    if name.startswith("ClampInsert"):
        return (-55, -10, 25)
    if name == "Rack" or name.startswith("RackBolt"):
        return (-55, -10, 10)
    if name.startswith("TieBolt"):
        return (43, -26, 175)
    if name.startswith("KeyBolt"):
        return (43, -26, -132)
    if name.startswith("KeyInsert"):
        return (43, -26, -51)
    if name.startswith("MotorBolt"):
        return (0, 0, -8)
    if name in ("Pinion", "Grub", "Nut"):
        return (0, 24, -40)
    if name in ("NEMA11", "MotorShaft"):
        return (0, 15, 24)
    heights = {
        "Lower608": 5,
        "LowerCup": 14,
        "InnerSpacer": 25,
        "BearingCup": 33,
        "Upper608": 42,
        "ThrustShim": 49,
        "StopCollar": 54,
        "CollarCover": 70,
        "Gland": 76,
        "Seal": 82,
        "Manifold": 90,
        "UpperFaceSeal": 103,
        "UpperLocknut": 111,
        "NippleCap": 120,
        "Nipple": 135,
        "PCF0601": 151,
        "Tube": 165,
        "Spindle": -42,
        "LowerFaceSeal": -59,
        "CupCage": -70,
        "LowerLocknut": -82,
        "CupKey": -92,
        "FestoBellows": -113,
        "FestoPlug": -113,
        "FestoOL": -104,
    }
    if name in heights:
        return (43, -26, heights[name])
    return (0, 0, 0)


def render():
    doc = App.openDocument(str(OUT / "X_Carriage.FCStd"))
    doc.recompute()
    ren = vtk.vtkRenderer()
    ren.SetBackground(0.955, 0.965, 0.977)
    lights = vtk.vtkLightKit()
    lights.SetKeyLightAzimuth(-40)
    lights.SetKeyLightElevation(55)
    lights.SetKeyLightIntensity(0.91)
    lights.SetKeyToFillRatio(2)
    lights.AddLightsToRenderer(ren)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetMultiSamples(8)
    win.AddRenderer(ren)
    root = doc.Replacement.Placement.Base
    boom = {f"NX_id{i}" for i in (4, 8, 9, 13, 16, 17, 18, 19, 20, 25)}
    actors = {
        o.Name: a
        for o in doc.Objects
        if o.TypeId == "Part::Feature"
        and (not o.Name.startswith("NX_") or o.Name in boom)
        and (a := actor(o.Name, o.Shape)) is not None
    }
    for name, a in actors.items():
        if name in boom:
            a.SetPosition(*tuple(-root))
        ren.AddActor(a)
    axis = doc.Spindle.Shape.BoundBox.Center.x
    low, high = doc.FestoBellows.Shape.BoundBox.ZMin, doc.Tube.Shape.BoundBox.ZMax
    slab = Part.makeBox(17, 90, high - low + 2, App.Vector(axis - 17, -45, low - 1))
    cutaway = {}
    for obj in doc.Objects:
        if obj.Name not in actors or obj.Name in boom or obj.Name == "MGN12H_Gauge":
            continue
        if not slab.BoundBox.intersect(obj.Shape.BoundBox):
            continue
        cut = actor(obj.Name, obj.Shape.common(slab))
        if cut is not None:
            cutaway[obj.Name] = cut
            ren.AddActor(cut)
    # The cyan witness lies entirely within the bore; it is not a component.
    witness = Part.makeCylinder(
        1.45, high - low, App.Vector(axis, doc.Tube.Shape.BoundBox.Center.y, low)
    )
    flow = actor("Vacuum", witness.common(slab))
    assert flow is not None
    cutaway["Vacuum"] = flow
    ren.AddActor(flow)
    for title, view, w, h in [
        ("Carriage", (0.74, -1, 0.46), 1500, 1650),
        ("Exploded", (-0.7, -1, 0.52), 1650, 2000),
        ("Assembly", (1, -0.29, 0.51), 2048, 960),
        ("Section", (1, -0.10, 0.065), 1250, 1800),
    ]:
        for name, a in actors.items():
            show = (name not in boom and name != "MGN12H_Gauge") or title == "Assembly"
            if name not in boom:
                a.SetPosition(*(explode(name) if title == "Exploded" else (0, 0, 0)))
            a.SetVisibility(show and title != "Section")
        for a in cutaway.values():
            a.SetVisibility(title == "Section")
        win.SetSize(w, h)
        cam = ren.GetActiveCamera()
        cam.ParallelProjectionOn()
        n = App.Vector(*view).normalize()
        right = App.Vector(0, 0, 1).cross(n).normalize()
        up = n.cross(right)
        cam.SetViewUp(*tuple(up))
        pts = []
        for a in (cutaway if title == "Section" else actors).values():
            if not a.GetVisibility():
                continue
            a.GetMapper().Update()
            data = a.GetMapper().GetInput()
            offset = App.Vector(*a.GetPosition())
            pts.extend(
                App.Vector(*data.GetPoint(i)) + offset
                for i in range(data.GetNumberOfPoints())
            )
        centre = App.Vector()
        scale = 0.0
        for axis, ratio in ((up, 1), (right, h / w)):
            coords = [axis.dot(p) for p in pts]
            lo, hi = min(coords), max(coords)
            centre += axis * ((hi + lo) / 2)
            scale = max(scale, (hi - lo) * ratio * 0.56)
        cam.SetPosition(*tuple(centre + n * 600))
        cam.SetFocalPoint(*tuple(centre))
        cam.SetParallelScale(scale)
        ren.ResetCameraClippingRange()
        win.Render()
        capture = vtk.vtkWindowToImageFilter()
        capture.SetInput(win)
        capture.ReadFrontBufferOff()
        capture.Update()
        writer = vtk.vtkPNGWriter()
        writer.SetInputConnection(capture.GetOutputPort())
        writer.SetFileName(str(OUT / (title + ".png")))
        writer.Write()
        print("VIEW", title, flush=True)
    win.Finalize()


if __name__ == "__main__":
    render()
