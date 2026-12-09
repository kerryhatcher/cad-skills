# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["cadquery==2.8.0"]
# ///
import argparse
import hashlib
import json
from pathlib import Path
import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface

parser = argparse.ArgumentParser()
parser.add_argument('source', type=Path)
parser.add_argument('output', type=Path)
parser.add_argument('--check-fit', action='store_true')
args = parser.parse_args()
source = args.source
root = args.output
root.mkdir(parents=True, exist_ok=True)
assembly = cq.Assembly.load(str(source / 'aa-tray.xbf')).toCompound()
connector = min(assembly.Solids(), key=lambda s: s.BoundingBox().xlen)
face = max((f for f in connector.Faces() if f.geomType() == 'CYLINDER'), key=lambda f: f.BoundingBox().zlen)
axis = BRepAdaptor_Surface(face.wrapped).Cylinder().Location()
connector = connector.translate((-axis.X(), -axis.Y(), 3.7))
tray = cq.importers.importStep(str(source / 'aa.step')).val()
if args.check_fit:
    for angle, height in [(0, 25), (0, 6), (0, 3), (0, 0), (10, 0), (20, 0), (30, 0), (40, 0), (45, 0), (45, 5)]:
        part = connector.rotate((0, 0, 0), (0, 0, 1), -angle).translate((0, 0, height))
        volume = tray.intersect(part).Volume()
        print(f'turn={angle} degrees, lift={height} mm, overlap={volume:.8f} mm³', flush=True)
        if angle == 45 and height == 5:
            assert volume > 1
        else:
            assert volume < 1e-5
for name, solid in [('tray', tray), ('connector', connector)]:
    assert solid.isValid() and len(solid.Solids()) == 1
    cq.exporters.export(solid, str(root / (name + '.stl')), tolerance=0.04, angularTolerance=0.08)
    box = solid.BoundingBox()
    print(name, 'volume', solid.Volume(), 'bounds', box.xmin, box.xmax, box.ymin, box.ymax, box.zmin, box.zmax, flush=True)
print('axis', axis.X(), axis.Y(), axis.Z(), flush=True)
for path in [source / 'aa-tray.xbf', source / 'aa.step']:
    print(path.name, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
