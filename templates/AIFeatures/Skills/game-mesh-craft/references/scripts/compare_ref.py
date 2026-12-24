# compare_ref.py
# What it does: renders the model with EEVEE from the same view direction as a reference image and
#               writes one side-by-side sheet [reference | model] on a white background.
# Inputs:  blender -b <game.blend> --factory-startup --python compare_ref.py -- <ref.png> <out.png>
#              [dx dy dz] [focal_mm] [target_z] [distance_factor]
#          dx dy dz = view direction from the target (default -0.42 -1 0.38); focal default 70 mm.
# Outputs: <out.png> (sheet) and <out.png>.m.png (model render).
# Tool:    Blender 5.2 LTS headless (tries the EEVEE engine names of 4.2+ and 5.x).
# Origin:  an artist-built tool, redacted; comments translated to English.
import bpy, sys, math, numpy as np
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]; REF, OUT = a[0], a[1]
d = Vector(tuple(float(x) for x in a[2:5])) if len(a) >= 5 else Vector((-0.42, -1, 0.38))
focal = float(a[5]) if len(a) > 5 else 70; tz = float(a[6]) if len(a) > 6 else 0.12
sc = bpy.context.scene
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except TypeError: pass
ref = bpy.data.images.load(REF); RW0, RH0 = ref.size; K = max(1, math.ceil(480 / max(RW0, RH0)))   # small ref: upscale K times
RW, RH = RW0 * K, RH0 * K
sc.render.resolution_x, sc.render.resolution_y = RW, RH; sc.view_settings.view_transform = "Standard"; sc.render.film_transparent = True
w = sc.world or bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = 0.45
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 3.2; sun.data.angle = math.radians(25); sun.rotation_euler = (math.radians(40), 0, math.radians(-35))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = focal
o = next(x for x in sc.objects if x.type == "MESH")
bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; size = max((max(v[k] for v in bb) - min(v[k] for v in bb)) for k in range(3))
T = Vector((0, 0, tz)); dist = size * focal / 36 * (float(a[7]) if len(a) > 7 else 1.25)
cam.location = T + d.normalized() * dist; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = OUT + ".m.png"; bpy.ops.render.render(write_still=True)
m = bpy.data.images.load(OUT + ".m.png")
A = np.array(ref.pixels[:]).reshape(RH0, RW0, -1)[..., :4]; A = np.repeat(np.repeat(A, K, 0), K, 1); B = np.array(m.pixels[:]).reshape(RH, RW, 4)
if A.shape[2] == 3: A = np.concatenate([A, np.ones((RH, RW, 1))], 2)
A[..., :3] = A[..., :3] * A[..., 3:4] + (1 - A[..., 3:4]); A[..., 3] = 1     # transparent ref background -> white
B[..., :3] = B[..., :3] * B[..., 3:4] + (1 - B[..., 3:4]); B[..., 3] = 1     # model on white, like the ref
sheet = np.concatenate([A, np.ones((RH, 8, 4)) * 0.6, B], axis=1)
img = bpy.data.images.new("cmp", sheet.shape[1], RH); img.pixels.foreach_set(sheet.astype(np.float32).ravel())
img.filepath_raw = OUT; img.file_format = "PNG"; img.save(); print("CMP", OUT)
