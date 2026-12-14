"""Offscreen FreeCADCmd / VTK drawings of the saved assembly. No hand-built stand-ins."""

import io
import runpy
from importlib import import_module
from pathlib import Path

App = import_module('FreeCAD')
Part = import_module('Part')
vtk = import_module('vtk')
Image = import_module('PIL.Image')
Draw = import_module('PIL.ImageDraw')
Font = import_module('PIL.ImageFont')
V = App.Vector
OUT = Path(__file__).resolve().parent
CAD = runpy.run_path(str(OUT / 'z_top_mount.py'))
BODY, CAP = CAD['BODY'], CAD['CAP']
INK, SUB, GREEN, PAPER = '#142f40', '#486075', '#00696e', '#f7fafb'
COLORS = {BODY: '009098', CAP: 'eea12b', 'Tower': 'cad6de', 'Rail': '7d93a4', 'Screw': '73879a',
          'Carriage': '31485f', 'Gantry': 'a4b5c1', 'T8Nut': 'ba7526', 'OuterRace': '405873',
          'InnerRace': '576c7d', 'Shields': 'ccd8e0', 'Nut': 'b47a2b', 'PostBolt': '374859',
          'CapBolt': '374859', 'CapWasher': 'a5b8c6', 'PostWasher': 'a5b8c6'}
RACES = ('OuterRace', 'InnerRace', 'Shields')


def color(code):
    return tuple(int(code[i:i + 2], 16) / 255 for i in (0, 2, 4))


def mesh(shape):
    pts, faces = shape.tessellate(0.028)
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


def crop(data, normal, origin):
    plane = vtk.vtkPlane()
    plane.SetNormal(*normal)
    plane.SetOrigin(*origin)
    planes = vtk.vtkPlaneCollection()
    planes.AddItem(plane)
    clip = vtk.vtkClipClosedSurface()
    clip.SetInputData(data)
    clip.SetClippingPlanes(planes)
    clip.GenerateFacesOn()
    clip.Update()
    return clip.GetOutput()


def actor(ren, data, shade, shift, *, edges=False):
    filt = vtk.vtkFeatureEdges() if edges else vtk.vtkPolyDataNormals()
    filt.SetInputData(data)
    filt.SetFeatureAngle(32)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(filt.GetOutputPort())
    mapper.ScalarVisibilityOff()
    item = vtk.vtkActor()
    item.SetMapper(mapper)
    item.SetPosition(*shift)
    prop = item.GetProperty()
    prop.SetColor(*color(shade))
    if edges:
        mapper.SetResolveCoincidentTopologyToPolygonOffset()
        prop.SetLineWidth(1.6)
        prop.LightingOff()
    else:
        prop.SetAmbient(0.28)
        prop.SetDiffuse(0.73)
        prop.SetSpecular(0.18)
        prop.SetSpecularPower(32)
        prop.SetInterpolationToPhong()
    ren.AddActor(item)


def plate(title, index, size=(2400, 1620)):
    image = Image.new('RGB', size, PAPER)
    label(image, (76, 48), title, 66, strong=True)
    label(image, (size[0] - 78, 76), f'XZ  /  Z TOP MOUNT      {index}  /  04', 30, fill=GREEN, anchor='rt', strong=True)
    Draw.Draw(image).line((76, 147, size[0] - 76, 147), '#afc4cf', 2)
    return image


def label(image, point, text, size, *, strong=False, fill=INK, anchor='lt'):
    font = Font.truetype('seguisb.ttf' if strong else 'segoeui.ttf', size)
    draw = Draw.Draw(image)
    x0, y0, x1, y1 = draw.textbbox(point, text, font=font, anchor=anchor)
    assert 0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height, text
    draw.text(point, text, font=font, fill=fill, anchor=anchor)


def view(win, image, area, solids, look, focus, scale, shifts=None):
    x, y, w, h = area
    win.SetSize(w, h)
    ren = vtk.vtkRenderer()
    ren.SetBackground(*color(PAPER[1:]))
    win.AddRenderer(ren)
    lights = vtk.vtkLightKit()
    lights.SetKeyLightAzimuth(-36)
    lights.SetKeyLightElevation(55)
    lights.SetKeyLightIntensity(0.83)
    lights.SetKeyToFillRatio(3.0)
    lights.AddLightsToRenderer(ren)
    for name, data in solids.items():
        shift = (shifts or {}).get(name, (0, 0, 0))
        kind = name.rstrip('0123456789')
        actor(ren, data, COLORS[kind], shift)
        if kind not in ('Screw', 'Carriage', 'T8Nut'):
            actor(ren, data, '18384a', shift, edges=True)
    n = V(*look).normalize()
    right = V(0, 0, 1).cross(n).normalize()
    up = n.cross(right)
    centre = V(*focus)
    camera = ren.GetActiveCamera()
    camera.ParallelProjectionOn()
    camera.SetViewUp(*tuple(up))
    camera.SetPosition(*tuple(centre + n * 800))
    camera.SetFocalPoint(*focus)
    camera.SetParallelScale(scale)
    ren.ResetCameraClippingRange()
    win.Render()
    capture = vtk.vtkWindowToImageFilter()
    capture.SetInput(win)
    capture.ReadFrontBufferOff()
    capture.Update()
    png = vtk.vtkPNGWriter()
    png.SetInputConnection(capture.GetOutputPort())
    png.WriteToMemoryOn()
    png.Write()
    tile = Image.open(io.BytesIO(bytes(png.GetResult())))
    image.paste(tile, (x, y))
    win.RemoveRenderer(ren)

    def project(pos):
        d = (V(*pos) - centre) * (h / (2 * scale))
        return round(x + w / 2 + d.dot(right)), round(y + h / 2 - d.dot(up))

    return project


def callout(image, p, side, y, title, note):
    draw = Draw.Draw(image)
    x, anchor = (76, 'lt') if side == 'L' else (image.width - 76, 'rt')
    end = 500 if side == 'L' else image.width - 500
    elbow = end + (65 if side == 'L' else -65)
    route = [(x, y), (end, y), (elbow, p[1]), p]
    draw.line(route, PAPER, 7)
    draw.line(route, '#425f73', 3)
    draw.circle(p, 9, GREEN, PAPER, 3)
    label(image, (x, y - 56), title, 37, strong=True, anchor=anchor)
    label(image, (x, y + 16), note, 30, fill=SUB, anchor=anchor)


def save(image, name):
    path = OUT / (name + '.png')
    image.save(path)
    with Image.open(path) as check:
        assert check.size == image.size and check.mode == 'RGB'
        check.verify()
    print('VIEW', name, image.size, flush=True)


def mount(win, data):
    image = plate('Body and retainer', '01')
    pair = {key: data[key] for key in (BODY, CAP)}
    view(win, image, (25, 170, 1370, 1260), pair, (0.55, -1, 0.82), (27, 0, 178), 54,
         {CAP: (0, 0, 33)})
    view(win, image, (1410, 165, 965, 670), {BODY: data[BODY]}, (-0.38, -1, -1.25), (27, 0, 164), 42)
    view(win, image, (1410, 850, 965, 550), {CAP: data[CAP]}, (0.8, -1, -1.6), (61, 0, 184), 22)
    label(image, (76, 1455), 'Twin 4.8 mm ribs and a Ø22.20 mm seat', 40, strong=True)
    label(image, (76, 1525), 'The cap lifts off without disturbing the four column screws.', 32, fill=SUB)
    label(image, (1450, 1455), 'Underside details', 40, strong=True)
    label(image, (1450, 1525), 'Rail vault, nut guides and outer-ring lip', 32, fill=SUB)
    save(image, 'Mount')


def assembly(win, data):
    image = plate('Upper travel', '02')
    view(win, image, (40, 170, 1125, 1235), data, (0.8, -1, 0.41), (31, 0, 148), 89)
    view(win, image, (1200, 170, 1160, 1235), data, (0.24, -1, -0.24), (29, 0, 144), 64)
    label(image, (76, 1450), 'Installed on the 4040 column', 40, strong=True)
    label(image, (76, 1520), 'Carriage, gantry and T8 nut raised 73.8 mm from the NX pose.', 31, fill=SUB)
    label(image, (1230, 1450), 'Clear at the top of travel', 40, strong=True)
    label(image, (1230, 1520), 'The carriage stops 1.94 mm below the mounting plane.', 31, fill=SUB)
    save(image, 'Assembly')


def sections(win, data, shapes):
    image = plate('Bearing and rail clearances', '03', (2400, 1920))
    # Stepped XZ section through both front M6 axes, then along Y=0. A thin
    # slice, rather than a half-space, keeps rear walls out of the clearance gaps.
    left = Part.makeBox(48.5, 0.04, 110, V(-30, -15.02, 125))
    right = Part.makeBox(70, 0.04, 110, V(18.5, -0.02, 125))
    front = Part.makeBox(60, 0.04, 110, V(-30, -15.02, 125))
    COLORS.update(Tower='99abb9', Shields='a8bace')
    cut = {}
    for key in (BODY, CAP, 'Tower', 'Rail', 'PostBolt0', 'PostBolt2', 'PostWasher0', 'PostWasher2', *RACES):
        tools = (front,) if key.startswith('Post') or key == 'Tower' else (left, right)
        slices = [shapes[key].common(tool) for tool in tools if shapes[key].BoundBox.intersect(tool.BoundBox)]
        cut[key] = mesh(Part.makeCompound(slices))
    cut['Screw'] = crop(data['Screw'], (0, 1, 0), (0, 0.005, 0))
    view(win, image, (65, 180, 2270, 1050), cut, (0, -1, 0), (26.5, 0, 164), 25.5)
    label(image, (85, 220), 'XZ   /   M6 row at Y = −15', 34, strong=True)
    label(image, (940, 220), 'Rail and screw at Y = 0', 34, strong=True)
    label(image, (85, 285), 'Column end at Z = 150 mm', 30, fill=SUB)
    yz = {key: mesh(shapes[key].common(Part.makeBox(0.04, 60, 48, V(27, -30, 134)))) for key in (BODY, 'Rail')}
    view(win, image, (65, 1260, 690, 490), yz, (1, 0, 0), (27, 0, 157), 14)
    view(win, image, (810, 1260, 780, 490), cut, (0, -1, 0), (61, 0, 177.4), 9.7)
    keys = (BODY, CAP, 'CapBolt0', 'Nut0', 'CapWasher0')
    trap = {key: mesh(shapes[key].common(Part.makeBox(0.04, 14, 46, V(60.98, -25, 148)))) for key in keys}
    view(win, image, (1640, 1260, 690, 490), trap, (1, 0, 0), (61, -17.5, 177), 15)
    for x, header, note in [(76, 'Rail vault · YZ', '1.50 mm per side; 1.40 mm above at spring'),
                            (830, '608ZZ · XZ', 'Contact on the outer ring only'),
                            (1650, 'M3 capture · YZ', 'Hex guide with sloping shoulders')]:
        label(image, (x, 1790), header, 34, strong=True)
        label(image, (x, 1850), note, 28, fill=SUB)
    save(image, 'Section')


def exploded(win, data):
    image = plate('Exploded assembly', '04', (2280, 2650))
    loose = {k: d for k, d in data.items() if k not in ('Carriage', 'Gantry', 'T8Nut')}
    for name, level in [('Tower', 117), ('Rail', 117), ('Screw', 177)]:
        loose[name] = crop(loose[name], (0, 0, 1), (0, 0, level))
    lifts = {'Tower': -53, 'Rail': -53, 'Screw': -108, 'PostBolt': 74, 'PostWasher': 32,
             'CapWasher': 83, 'CapBolt': 113, 'Nut': -45, CAP: 59, **dict.fromkeys(RACES, 33)}
    shifts = {k: (0, 0, lifts.get(k.rstrip('0123456789'), 0)) for k in loose}
    project = view(win, image, (40, 170, 2200, 2350), loose, (0.50, -1, 0.56), (27, 0, 183), 119, shifts)
    draw = Draw.Draw(image)

    def axis(x, y, bottom, top):
        a, b = project((x, y, bottom)), project((x, y, top))
        for j in range(b[1] + 6, a[1] - 5, 15):
            draw.line((a[0], j, a[0], min(j + 7, a[1] - 5)), '#8098a7', 2)

    for x, y in CAD['POST_HOLES']:
        axis(x, y, 169, 200)
        axis(x, y, 203, 214)
    for x, y in CAD['EARS']:
        axis(x, y, 246, 269)
        axis(x, y, 271, 279)
    for side, height, xyz, header, note in [
            ('L', 580, (-18, -15, 246), '4 × M6 × 30', 'Socket heads · 5 mm key'),
            ('L', 965, (-19, -15, 201), '4 × M6 washers', 'Ø12 × 1.6 mm'),
            ('L', 1390, (-20, -20, 159), 'ZTopBody', 'Ribbed bearing carrier'),
            ('L', 2040, (-12, -20, 88), '4040 column', 'Four tapped corner holes'),
            ('L', 2320, (32, -7, 75), '6709K302 rail', '3 mm above the column'),
            ('R', 330, (63, 17.5, 301), '2 × M3 × 20', 'Socket heads · 2.5 mm key'),
            ('R', 570, (64, 17.5, 270), '2 × M3 washers', 'Ø7 × 0.5 mm'),
            ('R', 830, (75, 5, 243), 'ZTopCap', 'Outer-ring retainer'),
            ('R', 1090, (71, 0, 210), '608ZZ bearing', '8 × 22 × 7 mm'),
            ('R', 1760, (63, 17.5, 124), '2 × M3 hex nuts', 'Insert from below'),
            ('R', 2160, (64, 0, 92), 'T8 leadscrew', 'Ø8 mm · X = 61 mm')]:
        callout(image, project(xyz), side, height, header, note)
    label(image, (76, 2560), 'Column, rail and leadscrew shortened for clarity. Dashed lines indicate fastener axes.', 31, fill=SUB)
    save(image, 'Exploded')


def render():
    doc = App.openDocument(str(OUT / (CAD['NAME'] + '.FCStd')))
    doc.recompute()
    shapes = {obj.Name: obj.Shape for obj in doc.Objects if obj.TypeId == 'Part::Feature'}
    data = {key: mesh(shape) for key, shape in shapes.items()}
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(True)
    win.SetMultiSamples(4)
    exploded(win, data)
    mount(win, data)
    assembly(win, data)
    sections(win, data, shapes)
    win.Finalize()


if __name__ == '__main__':
    render()
