"""Run freecadcmd Hardware/CAD/SKR_Enclosure/render.py after enclosure.py."""

import runpy
import sys
from collections import defaultdict
from importlib import import_module
from pathlib import Path

App = import_module('FreeCAD')
Part = import_module('Part')
vtk = import_module('vtk')
Image = import_module('PIL.Image')
ImageDraw = import_module('PIL.ImageDraw')
ImageFont = import_module('PIL.ImageFont')
V = App.Vector
OUT = Path(__file__).resolve().parent
CAD = runpy.run_path(str(OUT / 'enclosure.py'))
STYLE = runpy.run_path(str(OUT.parent / 'X_Carriage' / 'render.py'))
actor = STYLE['actor']
COLORS = STYLE['COLORS']
COLORS.update(Tray='275265', Hood='33929b', Board='125042', Driver='cd463e', Power='ec9a29',
              Port='bdcfda', Header='c0ccd1', IC='273547', Contacts='dcaf54', Stack='da8530')
PAPER = '#f4f6f9'
INK, MUTED, TEAL = '#163449', '#405b6d', '#126674'
OFFSETS = {'LidScrew': 355, 'LidWasher': 315, 'Hood': 265, 'PCBScrew': 220,
           'PCBWasher': 196, 'Board': 139, 'LidInsert': 61, 'Tray': 0,
           'PCBInsert': -56, 'FrameScrew': 67, 'FrameWasher': 43, 'FrameNut': -29}


def board_shapes(board):
    # The BTT outline is an open shell containing four artwork circles. Use a
    # drilled display skin at its measured thickness; retain the actual devices.
    outline, devices = board.childShapes()
    b = outline.BoundBox
    plate = CAD['rounded'](b.XMin, b.YMin, b.ZMin, b.XLength, b.YLength, b.ZLength, 2)
    for x, y in CAD['MOUNTS']:
        plate = plate.cut(CAD['pin'](x, y, b.ZMin - 1, 1.6, b.ZLength + 2))
    shapes = {'Board': plate}
    buckets = defaultdict(list)
    for device in devices.childShapes():
        if device.ShapeType == 'Shell':
            continue
        bounds = device.BoundBox
        if bounds.YLength > 75 or (bounds.XLength > 39 and bounds.YLength < 11):
            color = 'Power'
        elif bounds.XMax > 159 and bounds.YLength > 6:
            color = 'Port'
        elif 15 < bounds.XLength < 16 and bounds.YMin > 69 and bounds.YLength > 20:
            color = 'Driver'
        elif bounds.ZLength > 7 and (bounds.XMin < 17 or bounds.YMin > 92):
            color = 'Header'
        else:
            color = 'IC'
        for solid in device.Solids:
            b = solid.BoundBox
            small_pin = min(b.XLength, b.YLength) < 1.1 and b.ZLength > 2.8
            buckets['Contacts' if small_pin else color].append(solid)
    for color, pieces in buckets.items():
        shapes[color] = Part.makeCompound(pieces)
    return shapes


def hardware_shapes(doc):
    shapes = {'Tray': doc.Tray.Shape, 'Hood': doc.Hood.Shape}
    for group in (doc.LidHardware, doc.PCBHardware, doc.FrameHardware):
        for obj in group.Group:
            name = obj.Name
            shapes[name] = obj.Shape
            if 'Nut' in name:
                COLORS[name] = 'b56a3d'
            elif 'Washer' in name:
                COLORS[name] = 'ede1c8' if name.startswith('PCB') else 'b5cbd9'
            elif 'Insert' in name:
                COLORS[name] = 'ecaa36'
            else:
                COLORS[name] = '30394c'
    return shapes


def axes(renderer):
    """World-space dashed leaders: hidden portions stop at the solid surfaces."""
    points, segments = vtk.vtkPoints(), vtk.vtkCellArray()
    for family, start, end in [('BOSSES', 31, OFFSETS['LidScrew'] + 50),
                               ('MOUNTS', OFFSETS['PCBInsert'] + 2, OFFSETS['PCBScrew'] + 12),
                               ('EARS', OFFSETS['FrameNut'] - 3, OFFSETS['FrameScrew'] + 7)]:
        for x, y in CAD[family]:
            for z in range(start, end, 4):
                a = points.InsertNextPoint(x, y, z)
                b = points.InsertNextPoint(x, y, z + 2.2)
                segments.InsertNextCell(2, (a, b))
    lines = vtk.vtkPolyData()
    lines.SetPoints(points)
    lines.SetLines(segments)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(lines)
    item = vtk.vtkActor()
    item.SetMapper(mapper)
    item.GetProperty().SetColor(0.32, 0.49, 0.56)
    item.GetProperty().SetLineWidth(2)
    item.GetProperty().LightingOff()
    renderer.AddActor(item)


def capture(window, renderer, actors, size, direction, exploded=False):
    renderer.RemoveAllViewProps()
    window.SetSize(*size)
    camera = renderer.GetActiveCamera()
    normal = V(*direction).normalize()
    right = V(0, 0, 1).cross(normal).normalize()
    up = normal.cross(right)
    camera.ParallelProjectionOn()
    camera.SetViewUp(*tuple(up))
    extents = [[float('inf'), -float('inf')] for _ in range(2)]
    for name, item in actors.items():
        z = OFFSETS.get(name.rstrip('0123456789'), OFFSETS['Board']) if exploded else 0
        item.SetPosition(0, 0, z)
        renderer.AddActor(item)
        item.GetMapper().Update()
        data = item.GetMapper().GetInput()
        # Work on the native VTK point array; a PCB has many small parts.
        points = import_module('vtk.util.numpy_support').vtk_to_numpy(data.GetPoints().GetData())
        for axis, bounds in zip((right, up), extents):
            values = points @ tuple(axis)
            bounds[0] = min(bounds[0], float(values.min()) + axis.z * z)
            bounds[1] = max(bounds[1], float(values.max()) + axis.z * z)
    if exploded:
        axes(renderer)
    centre = V()
    pitch = 0
    for axis, (lo, hi), length in zip((right, up), extents, size):
        centre += axis * ((hi + lo) / 2)
        pitch = max(pitch, (hi - lo) / length)
    pitch *= 1.08
    camera.SetPosition(*tuple(centre + normal * 850))
    camera.SetFocalPoint(*tuple(centre))
    camera.SetParallelScale(size[1] * pitch / 2)
    renderer.ResetCameraClippingRange()
    window.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(window)
    grab.ReadFrontBufferOff()
    grab.Update()
    pixels = grab.GetOutput().GetPointData().GetScalars()
    image = Image.frombytes('RGB', size, memoryview(pixels).tobytes()).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

    def project(point):
        delta = V(*point) - centre
        return round(size[0] / 2 + right.dot(delta) / pitch), round(size[1] / 2 - up.dot(delta) / pitch)

    return image, project


def text(draw, pos, message, size, color=INK, bold=False, anchor='lm'):
    font = ImageFont.truetype('segoeuib.ttf' if bold else 'segoeui.ttf', size)
    bounds = draw.textbbox(pos, message, font=font, anchor=anchor)
    assert bounds[0] >= 0 and bounds[2] < draw.im.size[0], (message, bounds)
    draw.text(pos, message, font=font, fill=color, anchor=anchor)


def exploded_sheet(image, project):
    width, height = image.size
    sheet = Image.new('RGB', (width + 800, height + 240), PAPER)
    sheet.paste(image, (0, 160))
    draw = ImageDraw.Draw(sheet)
    text(draw, (64, 76), 'Octopus Pro   /   Enclosure assembly', 62, bold=True)
    text(draw, (width + 738, 85), 'ASSEMBLY ORDER   01  →  08', 31, TEAL, True, 'rm')
    draw.line((64, 155, width + 736, 155), fill=TEAL, width=4)
    # Coordinates are picked on the visible right-hand stack, not on the page.
    x, y = CAD['BOSSES'][-1]
    a, b = CAD['MOUNTS'][-1]
    u, v = CAD['EARS'][-1]
    rows = [
        (8, (x, y, OFFSETS['LidScrew'] + 52), 'Close the hood', '4 × M3 × 25   /   4 × Ø7 washers', 'Tighten in a cross pattern.'),
        (7, (164, 90, OFFSETS['Hood'] + 43), 'Register the hood', 'Align all four locating pins.', 'Keep cables clear of the split.'),
        (6, (a, b, OFFSETS['PCBScrew'] + 13), 'Secure the PCB', '3 × M3 × 12   /   1 × M3 × 14 nylon', 'Use the relieved spacer at M9.'),
        (5, (159, 80, OFFSETS['Board'] + 13), 'Seat the Octopus Pro', 'Ports to the right, motors at rear.', 'Check J84 before clamping.'),
        (3, (x, y, OFFSETS['LidInsert'] + 29), 'Set the lid inserts', '4 × M3 brass, Ø4.6 × 5.7', 'Press down flush into the pins.'),
        (4, (u, v, OFFSETS['FrameScrew'] + 8), 'Mount to the panel', '4 × M5 × 12, washers and nuts', 'Use a 1.5 mm panel below the ears.'),
        (1, (164, 80, 16), 'Prepare the tray', 'Print the gauge first, then both shells.', 'Remove burrs and check the ports.'),
        (2, (a, b, OFFSETS['PCBInsert'] + 3), 'Set the PCB inserts', '4 × M3 brass, Ø4.6 × 5.7', 'Press up flush from the underside.'),
    ]
    for index, (step, point, title, detail, note) in enumerate(rows):
        sx, sy = project(point)
        sy += 160
        cy = 303 + index * ((height - 302) // 7)
        cx = width + 33
        draw.line([(sx, sy), (width - 46, sy), (cx - 32, cy)], fill='#597b8a', width=3)
        draw.ellipse((sx - 7, sy - 7, sx + 7, sy + 7), fill=INK, outline=PAPER, width=2)
        draw.ellipse((cx - 35, cy - 35, cx + 35, cy + 35), fill=TEAL)
        text(draw, (cx, cy - 2), f'{step:02}', 32, PAPER, True, 'mm')
        text(draw, (cx + 61, cy - 3), title, 40, bold=True)
        text(draw, (cx + 62, cy + 64), detail, 33, MUTED)
        text(draw, (cx + 62, cy + 111), note, 33, MUTED)
    return sheet


def section_sheet(window, renderer, shapes):
    """Three local parallel section planes, each through the actual axis in question."""
    sheet = Image.new('RGB', (2400, 1500), PAPER)
    draw = ImageDraw.Draw(sheet)
    text(draw, (55, 70), 'Octopus Pro   /   Fit sections', 57, bold=True)
    text(draw, (2340, 73), 'LOCAL CUTS     /     mm', 30, TEAL, True, 'rm')
    draw.line((55, 135, 2340, 135), fill=TEAL, width=4)
    cuts = [
        (CAD['BOSSES'][0], 15, 20, 35, ['Tray', 'Hood', 'LidScrew1', 'LidWasher1', 'LidInsert1'],
         'A    Lid boss', '5.70 engagement   /   0.80 past insert', 'Ø7.6 pin in Ø8.4 seat • 0.40 axial play'),
        (CAD['MOUNTS'][1], 15, -1, 18, ['Tray', 'Board', 'PCBScrew2', 'PCBWasher2', 'PCBInsert2'],
         'B    PCB standoff', '5.27 engagement   /   0.43 tip recess', 'Beta PCB • 0.732 skin on an 8.0 post'),
        ((CAD['DRIVERS'][1], CAD['DRIVER_Y']), 33, 10, 43, ['Hood', 'Board', 'Stack'],
         'C    Driver allowance', '6.20 clear   /   28.0 installed stack', 'Orange = envelope above 1.60 PCB'),
    ]
    for i, ((x, y), w, bottom, height, names, title, detail, note) in enumerate(cuts):
        tool = CAD['box'](x - w / 2, y, bottom, w, 3, height)
        local = {}
        for name in names:
            if name == 'Stack':
                part = CAD['box'](x - 7.62, y, CAD['TOP'], 15.24, 3, CAD['STACK'])
            elif name == 'Board' and i == 2:
                part = CAD['box'](x - w / 2, y, CAD['BOARD_Z'], w, 3, CAD['PCB_T'])
            else:
                part = shapes[name].common(tool)
                if name == 'Tray':
                    # In the section, show the displaced polymer after hot insertion.
                    part = part.cut(shapes['LidInsert1' if i == 0 else 'PCBInsert2'])
            local[name] = actor(name, part)
            assert local[name] is not None, name
        image, project = capture(window, renderer, local, (740, 980), (0.065, -1, 0.08))
        left = 30 + i * 800
        sheet.paste(image, (left, 245))
        if i == 2:
            for z in (CAD['CEILING'], CAD['TOP'] + CAD['STACK']):
                px, py = project((x + 11, y, z))
                draw.line((left + px - 55, 245 + py, left + px + 56, 245 + py), fill=INK, width=3)
            px, hi = project((x + 11, y, CAD['CEILING']))
            _, lo = project((x + 11, y, CAD['TOP'] + CAD['STACK']))
            draw.line((left + px, 245 + hi, left + px, 245 + lo), fill=INK, width=3)
            text(draw, (left + px + 10, 245 + (hi + lo) // 2), '6.2', 33, bold=True)
        text(draw, (left + 370, 196), title, 42, TEAL, True, 'mm')
        text(draw, (left + 370, 1300), detail, 35, INK, True, 'mm')
        text(draw, (left + 370, 1364), note, 32, MUTED, False, 'mm')
    return sheet


def render():
    doc = App.openDocument(str(OUT / 'XZ_Octopus.FCStd'))
    doc.recompute()
    shapes = hardware_shapes(doc) | board_shapes(doc.OctopusPro.Shape)
    actors = {name: actor(name, shape) for name, shape in shapes.items()}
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
    for title, size, direction in [('Assembly', (2140, 1580), (0.62, -1, 0.91)),
                                   ('Board', (2140, 1670), (0.31, -1, 1.88)),
                                   ('Exploded', (1810, 3520), (0.61, -1, 0.32))]:
        visible = {n: a for n, a in actors.items() if title != 'Board' or
                   not n.startswith(('Hood', 'LidScrew', 'LidWasher'))}
        image, project = capture(window, renderer, visible, size, direction, title == 'Exploded')
        if title == 'Exploded':
            image = exploded_sheet(image, project)
        image.save(OUT / (title + '.png'))
        print('VIEW', title, image.size, flush=True)
    section_sheet(window, renderer, shapes).save(OUT / 'Section.png')
    print('VIEW Section', flush=True)
    window.Finalize()


if __name__ == '__main__' or (__name__ == Path(__file__).stem and
                              any(Path(arg).resolve() == Path(__file__).resolve() for arg in sys.argv[1:])):
    render()
