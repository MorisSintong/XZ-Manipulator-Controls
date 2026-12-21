"""Offscreen VTK plates from the saved part, original NX solids and nominal hardware."""

import runpy
from importlib import import_module
from pathlib import Path

vtk = import_module('vtk')
App = import_module('FreeCAD')
V = App.Vector
OUT = Path(__file__).resolve().parent
cad = runpy.run_path(str(OUT / 'z_stepper_mount.py'))
COLORS = {
    'Saddle': '008a93', 'Tower': 'b8c6cf', 'Rail': '657e90', 'Carriage': '36495d',
    'Motor': '303d51', 'Housing': 'd77c2d', 'AS5600': '309f74', 'Magnet': 'b2bdc6',
    'Screw': '738da3', 'Coupling': 'efaf43', 'Limit': '8c959b', 'Clamp': '27394e',
    'MotorBolt': '27394e', 'Nut': '8398a7', 'Flat': 'c1d1d8', 'Ring': 'b4c7d0',
}


def mesh(shape):
    pts, faces = shape.tessellate(0.035)
    xyz = vtk.vtkPoints()
    xyz.SetNumberOfPoints(len(pts))
    for i, p in enumerate(pts):
        xyz.SetPoint(i, tuple(p))
    cells = vtk.vtkCellArray()
    for tri in faces:
        cells.InsertNextCell(3, tri)
    data = vtk.vtkPolyData()
    data.SetPoints(xyz)
    data.SetPolys(cells)
    clean = vtk.vtkCleanPolyData()
    clean.SetInputData(data)
    clean.Update()
    return clean.GetOutput()


def section(data):
    # A few microns off the centre plane avoids coplanar seams of split cylinders.
    plane = vtk.vtkPlane()
    plane.SetNormal(0, 1, 0)
    plane.SetOrigin(0, 0.005, 0)
    planes = vtk.vtkPlaneCollection()
    planes.AddItem(plane)
    clip = vtk.vtkClipClosedSurface()
    clip.SetInputData(data)
    clip.SetClippingPlanes(planes)
    clip.GenerateFacesOn()
    clip.Update()
    return clip.GetOutput()


def actor(name, data, offset):
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputData(data)
    normals.SetFeatureAngle(35)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(normals.GetOutputPort())
    mapper.ScalarVisibilityOff()
    item = vtk.vtkActor()
    item.SetMapper(mapper)
    item.SetPosition(*offset)
    c = COLORS[name if name in COLORS else name.rstrip('0123456789')]
    p = item.GetProperty()
    p.SetColor(*(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)))
    p.SetAmbient(0.22)
    p.SetDiffuse(0.82)
    p.SetSpecular(0.19)
    p.SetSpecularPower(28)
    p.SetInterpolationToPhong()
    return item


def outline(data):
    edges = vtk.vtkFeatureEdges()
    edges.SetInputData(data)
    edges.SetFeatureAngle(28)
    edges.BoundaryEdgesOn()
    edges.FeatureEdgesOn()
    edges.ManifoldEdgesOff()
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(edges.GetOutputPort())
    mapper.ScalarVisibilityOff()
    mapper.SetResolveCoincidentTopologyToPolygonOffset()
    item = vtk.vtkActor()
    item.SetMapper(mapper)
    item.GetProperty().SetColor(0.01, 0.20, 0.24)
    item.GetProperty().SetLineWidth(1.45)
    return item


def exploded(name):
    if name.startswith(('Clamp', 'Ring', 'Nut')):
        side, _ = cad['STATIONS'][int(name[-1])]
        d = 48 if name.startswith('Clamp') else 23
        if name.startswith('Nut'):
            d = -7
        return (0, d * side, 0) if side else (d, 0, 0)
    if name.startswith(('MotorBolt', 'Flat')):
        return (0, 0, 28 if name.startswith('MotorBolt') else 11)
    # Pull the drive stack outboard so the exploded heel screw cannot enter it.
    return {'Tower': (-91, 0, 0), 'Rail': (-66, 0, 0), 'Coupling': (0, 0, 72),
            'Motor': (89, 0, -29), 'AS5600': (89, 0, -66), 'Magnet': (89, 0, -48),
            'Housing': (89, 0, -93)}.get(name, (0, 0, 0))


def view(win, solids, look, viewport=(0, 0, 1, 1), *, focus=None, explode=False):
    ren = vtk.vtkRenderer()
    ren.SetViewport(*viewport)
    ren.SetBackground(0.945, 0.96, 0.97)
    ren.SetBackground2(0.997, 0.998, 1.0)
    ren.GradientBackgroundOn()
    win.AddRenderer(ren)
    n = V(*look).normalize()
    right = V(0, 0, 1).cross(n).normalize()
    up = n.cross(right)
    lo = [float('inf')] * 2
    hi = [-float('inf')] * 2
    for name, data in solids.items():
        shift = exploded(name) if explode else (0, 0, 0)
        ren.AddActor(actor(name, data, shift))
        if name == 'Saddle':
            ren.AddActor(outline(data))
        if focus is None:
            for i in range(data.GetNumberOfPoints()):
                point = V(*data.GetPoint(i)) + V(*shift)
                for j, axis in enumerate((right, up)):
                    d = point.dot(axis)
                    lo[j] = min(lo[j], d)
                    hi[j] = max(hi[j], d)
    if focus is None:
        w, h = win.GetSize()
        ratio = h * (viewport[3] - viewport[1]) / (w * (viewport[2] - viewport[0]))
        scale = max((hi[0] - lo[0]) * ratio, hi[1] - lo[1]) * 0.555
        centre = right * ((hi[0] + lo[0]) / 2) + up * ((hi[1] + lo[1]) / 2)
    else:
        xyz, scale = focus
        centre = V(*xyz)
    cam = ren.GetActiveCamera()
    cam.ParallelProjectionOn()
    cam.SetViewUp(*tuple(up))
    cam.SetPosition(*tuple(centre + n * 800))
    cam.SetFocalPoint(*tuple(centre))
    cam.SetParallelScale(scale)
    ren.ResetCameraClippingRange()


def save(win, name):
    win.Render()
    capture = vtk.vtkWindowToImageFilter()
    capture.SetInput(win)
    capture.ReadFrontBufferOff()
    capture.Update()
    writer = vtk.vtkPNGWriter()
    writer.SetInputConnection(capture.GetOutputPort())
    writer.SetFileName(str(OUT / (name + '.png')))
    writer.Write()
    win.GetRenderers().RemoveAllItems()
    print('VIEW', name, flush=True)


def render():
    doc = App.openDocument(str(OUT / (cad['NAME'] + '.FCStd')))
    doc.recompute()
    cad['validate']('FCStd', doc.Saddle.Shape)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(True)
    win.SetMultiSamples(4)
    mount = {'Saddle': mesh(doc.Saddle.Shape)}
    win.SetSize(2048, 1344)
    view(win, mount, (1.05, -1.3, 0.93), (0, 0, 0.54, 1))
    view(win, mount, (-1.15, 0.78, -0.7), (0.54, 0, 1, 1))
    save(win, 'Mount')
    refs = cad['references']()
    hardware = {name: mesh(shape) for name, shape in cad['hardware']().items()}
    installed = {**mount, **hardware, **{name: mesh(s) for name, s in refs.items()}}
    win.SetSize(1920, 2048)
    view(win, installed, (0.68, -1, 0.36), (0, 0, 0.33, 1))
    view(win, installed, (1.33, -1, 0.61), (0.33, 0, 1, 1), focus=((31, 0, -123), 108))
    save(win, 'Assembly')
    detail = {name: section(data) for name, data in installed.items()
              if name not in ('Carriage', 'Limit') and data.GetBounds()[3] > 0.005}
    win.SetSize(1536, 2048)
    view(win, detail, (0, -1, 0), focus=((32, 0, -129), 83))
    save(win, 'Section')
    cut = cad['box'](-25, 40, -25, 25, -221, -48)
    loose = {**mount, **hardware}
    for name in ('Tower', 'Rail'):
        loose[name] = mesh(refs[name].common(cut))
    for name in ('Coupling', 'Motor', 'Magnet', 'AS5600', 'Housing'):
        loose[name] = installed[name]
    win.SetSize(1920, 2048)
    view(win, loose, (0.56, -1, 0.59), explode=True)
    save(win, 'Exploded')
    win.Finalize()


if __name__ == '__main__':
    render()
