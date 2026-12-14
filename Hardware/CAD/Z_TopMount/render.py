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
BODY = CAD['BODY']
INK, SUB, GREEN, PAPER = '#142f40', '#486075', '#00696e', '#f7fafb'
COLORS = {BODY: '009098', 'KFL08': 'eca539', 'Tower': 'cad6de', 'Rail': '7d93a4', 'Screw': '73879a',
          'Carriage': '31485f', 'Gantry': 'a4b5c1', 'T8Nut': 'ba7526', 'Nut': 'b47a2b',
          'PostBolt': '374859', 'FlangeBolt': '374859', 'FlangeWasher': 'a5b8c6', 'PostWasher': 'a5b8c6'}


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
        kind = name if name in COLORS else name.rstrip('0123456789')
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
    image = plate('One-piece KFL08 mount', '01')
    single = {BODY: data[BODY]}
    view(win, image, (25, 170, 1370, 1260), single, (0.55, -1, 0.93), (27, 0, 165), 56)
    view(win, image, (1410, 165, 965, 670), single, (-0.38, -1, -1.25), (27, 0, 164), 43)
    view(win, image, (1410, 850, 965, 550), {**single, 'KFL08': data['KFL08']},
         (0.7, -1, 1.15), (51, 0, 176), 32)
    label(image, (76, 1455), 'Twin 4.8 mm ribs and a flat flange seat', 40, strong=True)
    label(image, (76, 1525), 'Four Ø6.50 mm post holes and two Ø5.40 mm flange holes', 32, fill=SUB)
    label(image, (1450, 1455), 'Underside and bearing fit', 40, strong=True)
    label(image, (1450, 1525), 'Rail vault, M5 guides and original KFL08', 32, fill=SUB)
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
    COLORS['Tower'] = '99abb9'
    cut = {}
    for key in (BODY, 'KFL08', 'Tower', 'Rail', 'PostBolt0', 'PostBolt2', 'PostWasher0', 'PostWasher2'):
        tools = (front,) if key.startswith('Post') or key == 'Tower' else (left, right)
        slices = [shapes[key].common(tool) for tool in tools if shapes[key].BoundBox.intersect(tool.BoundBox)]
        cut[key] = mesh(Part.makeCompound(slices))
    cut['Screw'] = crop(data['Screw'], (0, 1, 0), (0, 0.005, 0))
    view(win, image, (65, 180, 2270, 1050), cut, (0, -1, 0), (26.5, 0, 168), 28.5)
    label(image, (85, 220), 'XZ   /   M6 row at Y = −15', 34, strong=True)
    label(image, (940, 220), 'Rail and screw at Y = 0', 34, strong=True)
    label(image, (85, 285), 'Column end at Z = 150 mm', 30, fill=SUB)
    yz = {key: mesh(shapes[key].common(Part.makeBox(0.04, 60, 48, V(27, -30, 134)))) for key in (BODY, 'Rail')}
    view(win, image, (65, 1260, 690, 490), yz, (1, 0, 0), (27, 0, 157), 15)
    keys = [k for k in data if k.startswith(('Flange', 'Nut')) or k in (BODY, 'KFL08')]
    plane = Part.makeBox(0.04, 58, 60, V(60.98, -29, 144))
    trap = {key: mesh(shapes[key].common(plane)) for key in keys}
    trap['Screw'] = crop(data['Screw'], (-1, 0, 0), (60.995, 0, 0))
    view(win, image, (810, 1260, 780, 490), trap, (1, 0, 0), (61, 0, 172), 24)
    view(win, image, (1640, 1260, 690, 490), trap, (1, 0, 0), (61, -18, 175), 17)
    for x, header, note in [(76, 'Rail vault · YZ', '1.50 mm per side; 1.40 mm above at spring'),
                            (830, 'KFL08 · YZ', '36 mm bolt pitch and Ø14 mm screw relief'),
                            (1650, 'M5 capture · YZ', '8.4 mm hex guide with a pitched shoulder')]:
        label(image, (x, 1790), header, 34, strong=True)
        label(image, (x, 1850), note, 28, fill=SUB)
    save(image, 'Section')


def exploded(win, data):
    image = plate('Exploded assembly', '04', (2280, 2650))
    loose = {k: d for k, d in data.items() if k not in ('Carriage', 'Gantry', 'T8Nut')}
    for name, level in [('Tower', 117), ('Rail', 117), ('Screw', 177)]:
        loose[name] = crop(loose[name], (0, 0, 1), (0, 0, level))
    lifts = {'Tower': -53, 'Rail': -53, 'Screw': -108, 'PostBolt': 74, 'PostWasher': 32,
             'FlangeWasher': 72, 'FlangeBolt': 110, 'Nut': -41, 'KFL08': 41}
    shifts = {k: (0, 0, lifts.get(k, lifts.get(k.rstrip('0123456789'), 0))) for k in loose}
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
        axis(x, y, 227, 256)
        axis(x, y, 259, 271)
    for side, height, xyz, header, note in [
            ('L', 580, (-18, -15, 246), '4 × M6 × 30', 'Socket heads · 5 mm key'),
            ('L', 965, (-19, -15, 201), '4 × M6 washers', 'Ø12 × 1.6 mm'),
            ('L', 1390, (-23, -22, 159), 'ZTopMount', 'One-piece printed mount'),
            ('L', 2040, (-12, -20, 88), '4040 column', 'Four tapped corner holes'),
            ('L', 2320, (32, -7, 75), '6709K302 rail', '3 mm above the column'),
            ('R', 330, (64, 18, 299), '2 × M5 × 25', 'Socket heads · 4 mm key'),
            ('R', 620, (64, 18, 258), '2 × M5 washers', 'Narrow · Ø8 × 1 mm'),
            ('R', 920, (73, 0, 227), 'KFL08 bearing', 'Original two-bolt flange'),
            ('R', 1760, (64, 18, 124), '2 × M5 hex nuts', 'Insert from below'),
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
