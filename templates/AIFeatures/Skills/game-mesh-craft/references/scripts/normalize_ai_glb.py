"""normalize_ai_glb.py — normalize an image-to-3D .glb (e.g. a Tripo export) before fitting or rigging.

What it does:
  Factory-empty scene, imports the .glb, joins all meshes into one object, applies transforms, rotates
  the mesh -90 degrees on Z so the model faces -Y, centres it in X/Y, puts the feet at z = 0, scales it
  to a target height, deletes every other object, then prints the bounding box, vertex / face counts,
  materials with their image sizes, and 41 height slices (X clusters + Y range) to locate joints.
  Saves the result as a .blend.
Inputs:
  blender -b --factory-startup --python normalize_ai_glb.py -- <in.glb> <out.blend> [height_m] [object_name]
  Defaults: height 1.8 m, object name "character".
  Check the facing direction on the first model of a new source: the -90 degree Z turn matched the
  exports seen in the records; another export may need a different turn.
Tool version:
  Blender 5.2.3 headless (2026-11).
Redaction note:
  Copied from a game project; the project's fixed height constant and object name became arguments;
  comments translated. Logic unchanged.
"""
import math
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = argv[0], argv[1]
H = float(argv[2]) if len(argv) > 2 else 1.8
NAME = argv[3] if len(argv) > 3 else "character"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
for o in bpy.data.objects:
    o.select_set(o in meshes)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
ob.parent = None
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
me = ob.data
me.transform(Matrix.Rotation(math.radians(-90), 4, 'Z'))
xs = [v.co for v in me.vertices]
mn = Vector([min(c[i] for c in xs) for i in range(3)])
mx = Vector([max(c[i] for c in xs) for i in range(3)])
s = H / (mx.z - mn.z)
me.transform(Matrix.Translation(Vector((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z))))
me.transform(Matrix.Scale(s, 4))
for o in list(bpy.data.objects):
    if o != ob:
        bpy.data.objects.remove(o)
ob.name = NAME
xs = [v.co for v in me.vertices]
print("BBOX", [round(min(c[i] for c in xs), 3) for i in range(3)], [round(max(c[i] for c in xs), 3) for i in range(3)],
      "verts", len(me.vertices), "faces", len(me.polygons))
print("MATS", [m.name for m in me.materials],
      [(n.image.name, n.image.size[:]) for m in me.materials for n in m.node_tree.nodes if n.type == 'TEX_IMAGE'])
# height slices
for zf in [i / 40 for i in range(41)]:
    z = zf * H
    band = [c for c in xs if abs(c.z - z) < H * 0.006]
    if not band:
        continue
    xsb = sorted(c.x for c in band)
    # cluster along x
    cl = [[xsb[0], xsb[0]]]
    for x in xsb[1:]:
        if x - cl[-1][1] > 0.03:
            cl.append([x, x])
        else:
            cl[-1][1] = x
    ys = [c.y for c in band]
    print(f"z={zf:.3f} ({z:.3f}) x-clusters", [(round(a, 3), round(b, 3)) for a, b in cl],
          "y", round(min(ys), 3), round(max(ys), 3))
bpy.ops.wm.save_as_mainfile(filepath=out)
