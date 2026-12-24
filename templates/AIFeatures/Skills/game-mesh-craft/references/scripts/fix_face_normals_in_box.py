"""fix_face_normals_in_box.py — reset custom normals of a few faces to their surroundings (toon rim artefact fix).

What it does:
  Picks faces whose centre (world space) is inside a box and whose world normal z >= NZ (faces turned
  up). Shape and UVs are not changed; only custom split normals are set:
  - MODE=around (default): each corner of a picked face gets the area-weighted average normal of the
    NOT-picked faces that share that vertex — the faces shade like the surface around them.
  - MODE=flat: every corner of every picked face gets ONE shared normal = area-weighted average of the
    picked faces — the whole patch shades as one tone.
  Corners of other faces are kept. Without "save" it is a dry run that only prints the picked faces.
  Why: on a toon shader with a rim light, the two small inner walls of a V-shaped crease (steep faces
  turned up, normal ~(±0.7, 0, 0.7)) caught the full rim highlight and rendered near white, reading as
  a gap between two straps. Setting their normals from the surrounding surface shades them in the
  surface tone. Unity imports normals from the file (Normals: Import), so the fix carries over.
  Fix the SOURCE mesh, then regenerate any mesh built from it.
Inputs:
  blender -b <file.blend> --factory-startup --python fix_face_normals_in_box.py -- \
      OBJ=<mesh object> BOX=x0,x1,y0,y1,z0,z1 [NZ=0.5] [MODE=around|flat] [save]
  NZ=-1 = all faces in the box.
Tool version:
  Blender 5.2.3 headless (2026-11). Needs Mesh.corner_normals (Blender 4.1+).
Redaction note:
  Copied from a game project; the default object name, a character name and dates in the comment were
  removed; comments translated. Logic unchanged.
"""
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = dict(a.split("=", 1) for a in argv if "=" in a)
SAVE = "save" in argv
OBJ = opts["OBJ"]
BOX = [float(v) for v in opts["BOX"].split(",")]
NZ = float(opts.get("NZ", "0.5"))
MODE = opts.get("MODE", "around")
TAG = "[fix_face_normals]"


def main():
    o = bpy.data.objects.get(OBJ)
    if o is None or o.type != "MESH":
        print(TAG, "no mesh named", OBJ)
        return
    me = o.data
    mw = o.matrix_world
    rot = mw.to_3x3()
    x0, x1, y0, y1, z0, z1 = BOX
    picked = set()
    for p in me.polygons:
        c = mw @ p.center
        n = (rot @ p.normal).normalized()
        if x0 <= c.x <= x1 and y0 <= c.y <= y1 and z0 <= c.z <= z1 and n.z >= NZ:
            picked.add(p.index)
            print(TAG, f"face {p.index} centre {tuple(round(v, 3) for v in c)} normal {tuple(round(v, 2) for v in n)}")
    if not picked:
        print(TAG, "no face in BOX")
        return
    # vertex normal = area-weighted average of the not-picked faces around the vertex (mesh space)
    acc = {}
    for p in me.polygons:
        if p.index in picked:
            continue
        for vi in p.vertices:
            acc[vi] = acc.get(vi, Vector()) + p.normal * p.area
    corner = [Vector(n.vector) for n in me.corner_normals]
    flat = None
    if MODE == "flat":
        flat = sum((me.polygons[pi].normal * me.polygons[pi].area for pi in picked), Vector())
        print(TAG, "shared normal (world)", tuple(round(v, 2) for v in (rot @ flat).normalized()))
    changed = 0
    for pi in picked:
        p = me.polygons[pi]
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            n = flat if flat is not None else acc.get(vi)
            if n is None or n.length < 1e-9:
                continue
            corner[li] = n.normalized()
            changed += 1
    me.normals_split_custom_set([tuple(n) for n in corner])
    me.update()
    print(TAG, f"{OBJ}: reset {changed} corners of {len(picked)} faces")
    if SAVE:
        bpy.ops.wm.save_mainfile()
        print(TAG, "saved")


main()
