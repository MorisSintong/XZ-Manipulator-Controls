"""Orthographic installation, section and assembly views from the saved FreeCAD solids."""

import runpy
from importlib import import_module
from pathlib import Path

App = import_module("FreeCAD")
Part = import_module("Part")
vtk = import_module("vtk")
V = App.Vector
OUT = Path(__file__).resolve().parent
# Keep the v2 drawing's palette, surface normals and metal finishes.
V2 = runpy.run_path(str(OUT.parent / "X_Carriage" / "render.py"))
actor = V2["actor"]
V2["COLORS"].update(
    {
        "IdlerBody": "206677",
        "IdlerSlider": "e79435",
        "GT20": "bbceda",
        "Axle": "394963",
        "DrawScrew": "394963",
        "ThrustWasher": "95bacc",
        "DrawNut": "a6502c",
        "AxleNut": "a6502c",
        "Tnut1": "ab622f",
        "Tnut2": "ab622f",
        "MountWasher1": "a3bfcb",
        "MountWasher2": "a3bfcb",
        "BackShim": "3ba3ae",
        "FrontShim": "3ba3ae",
        "BackTrim": "81cad4",
        "FrontTrim": "81cad4",
        "TopRun": "283649",
        "BottomRun": "283649",
        "Wrap": "283649",
    }
)


def exploded(name):
    # Keep the axle stack co-linear and show the vertical entry of the draw nut.
    if name.startswith("MountScrew"):
        return V(-25, 0, 0)
    if name.startswith("MountWasher"):
        return V(-11, 0, 0)
    if name.startswith("Tnut"):
        return V(8, 0, 0)
    offsets = {
        "DrawScrew": (0, 44, 0),
        "ThrustWasher": (0, 10, 0),
        "IdlerSlider": (0, -17, 106),
        "DrawNut": (0, -17, 148),
        "GT20": (0, -98, 74),
        "BackShim": (-8, -98, 74),
        "FrontShim": (8, -98, 74),
        "BackTrim": (-15, -98, 74),
        "FrontTrim": (15, -98, 74),
        "Axle": (44, -98, 74),
        "AxleNut": (-19, -98, 74),
    }
    return V(*offsets.get(name, (0, 0, 0)))


def fit(renderer, visible, direction, vertical, aspect):
    camera = renderer.GetActiveCamera()
    normal = V(*direction).normalize()
    right = V(*vertical).cross(normal).normalize()
    up = normal.cross(right)
    camera.ParallelProjectionOn()
    camera.SetViewUp(*tuple(up))
    points = []
    for item in visible:
        item.GetMapper().Update()
        source = item.GetMapper().GetInput()
        offset = V(*item.GetPosition())
        points.extend(
            V(*source.GetPoint(i)) + offset for i in range(source.GetNumberOfPoints())
        )
    centre = V()
    scale = 0.0
    for axis, ratio in ((up, 1), (right, aspect)):
        coords = [axis.dot(p) for p in points]
        lo, hi = min(coords), max(coords)
        centre += axis * ((hi + lo) / 2)
        scale = max(scale, (hi - lo) * ratio * 0.55)
    camera.SetPosition(*tuple(centre + normal * 750))
    camera.SetFocalPoint(*tuple(centre))
    camera.SetParallelScale(scale)
    renderer.ResetCameraClippingRange()


def render():
    doc = App.openDocument(str(OUT / "X_Idler.FCStd"))
    doc.recompute()
    renderer = vtk.vtkRenderer()
    renderer.SetBackground(0.955, 0.965, 0.977)
    lights = vtk.vtkLightKit()
    lights.SetKeyLightAzimuth(-42)
    lights.SetKeyLightElevation(55)
    lights.SetKeyLightIntensity(0.93)
    lights.SetKeyToFillRatio(2)
    lights.AddLightsToRenderer(renderer)
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.SetMultiSamples(8)
    window.AddRenderer(renderer)
    module = {o.Name for o in [*doc.Mount.Group, *doc.TakeUp.Group]} - {"Wrap"}
    shapes = {
        o.Name: o.Shape
        for o in doc.Objects
        if o.TypeId in ("Part::Feature", "Part::Box")
    }
    solids = {name: actor(name, shape) for name, shape in shapes.items()}
    # Remove only the upper half. The horizontal cut contains BOTH screw axes;
    # clip the reference boom locally so the nut shoulders stay legible.
    pin = doc.GT20.Shape.BoundBox.Center
    b = doc.IdlerBody.Shape.BoundBox
    slab = Part.makeBox(
        b.XLength + 30,
        b.YLength + 18,
        pin.z - b.ZMin + 1,
        V(b.XMin - 15, b.YMin - 7, b.ZMin - 1),
    )
    section = {}
    for name in sorted(module | {"NX_id18", "NX_id13"}):
        cut = actor(name, shapes[name].common(slab))
        if cut is not None:
            section[name] = cut
    assert module <= section.keys()
    for name, direction, vertical, width, height in [
        ("Idler", (1, 0.76, 0.88), (0, 0, 1), 1680, 1210),
        ("Section", (0.08, -0.04, 1), (-1, 0, 0), 2000, 860),
        ("Exploded", (0.68, -0.08, 1), (0, 0, 1), 1900, 1340),
        ("Assembly", (1, 0.28, 0.57), (0, 0, 1), 2280, 950),
    ]:
        renderer.RemoveAllViewProps()
        views = section if name == "Section" else solids
        visible = []
        for key, image in views.items():
            if name in ("Idler", "Exploded") and key not in module:
                continue
            image.SetPosition(*tuple(exploded(key) if name == "Exploded" else V()))
            renderer.AddActor(image)
            visible.append(image)
        window.SetSize(width, height)
        fit(renderer, visible, direction, vertical, height / width)
        window.Render()
        capture = vtk.vtkWindowToImageFilter()
        capture.SetInput(window)
        capture.ReadFrontBufferOff()
        capture.Update()
        writer = vtk.vtkPNGWriter()
        writer.SetInputConnection(capture.GetOutputPort())
        writer.SetFileName(str(OUT / (name + ".png")))
        writer.Write()
        print("VIEW", name, flush=True)
    window.Finalize()


if __name__ == "__main__":
    render()
