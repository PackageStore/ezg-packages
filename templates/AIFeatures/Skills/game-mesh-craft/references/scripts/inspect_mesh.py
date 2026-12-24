"""inspect_mesh.py — headless mesh report for a .blend (read-only, writes only the report).

What it does:
  For every object: type, parent, location / rotation / scale / dimensions. For every mesh: vertex /
  face / loop counts, materials, UV layers, modifiers, non-manifold and boundary edges, number and sizes
  of loose islands, world bounding box. For ONE named character mesh it also prints height slices
  (every 2.5% of height: X clusters + Y range) and vertical slices along X (T-pose arms), to locate
  joints (hips, armpits, shoulders, neck, wrists) before placing bones, plus the head centroid in Y to
  tell which way the face points.
Inputs:
  blender -b <file.blend> --factory-startup --python inspect_mesh.py -- [<out.txt>] [<character object name>]
  Default character object name: "character".
Tool version:
  Blender 5.2 headless (2026-10). Uses only bmesh / object API that is the same in 4.5.
Redaction note:
  Copied from a game project; comments translated; the character object name became an argument.
  Logic unchanged.
"""
import sys

import bmesh
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out_path = argv[0] if argv else None
CHARACTER = argv[1] if len(argv) > 1 else "character"
lines = []


def log(s=""):
    lines.append(str(s))


def world_verts(obj):
    mw = obj.matrix_world
    return [mw @ v.co for v in obj.data.vertices]


def clusters_1d(values, gap):
    """Group 1D values into clusters; split where the gap is larger than `gap`."""
    if not values:
        return []
    values = sorted(values)
    out = [[values[0], values[0], 1]]
    for v in values[1:]:
        if v - out[-1][1] > gap:
            out.append([v, v, 1])
        else:
            out[-1][1] = v
            out[-1][2] += 1
    return out


log("Blender " + bpy.app.version_string + " file=" + bpy.data.filepath)
log("unit system=%s scale=%s" % (bpy.context.scene.unit_settings.system, bpy.context.scene.unit_settings.scale_length))
for obj in bpy.data.objects:
    log("OBJ %s type=%s parent=%s loc=%s rot=%s(%s) scale=%s dims=%s" % (
        obj.name, obj.type, obj.parent.name if obj.parent else "-", tuple(round(x, 4) for x in obj.location),
        tuple(round(x, 4) for x in obj.rotation_euler), obj.rotation_mode, tuple(round(x, 4) for x in obj.scale),
        tuple(round(x, 4) for x in obj.dimensions)))
    if obj.type != "MESH":
        continue
    me = obj.data
    log("   mesh verts=%d polys=%d loops=%d mats=%s uvs=%s mods=%s" % (
        len(me.vertices), len(me.polygons), len(me.loops), [m.name if m else None for m in me.materials],
        [uv.name for uv in me.uv_layers], [m.type for m in obj.modifiers]))
    bm = bmesh.new()
    bm.from_mesh(me)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    boundary = sum(1 for e in bm.edges if e.is_boundary)
    # count loose islands
    seen = set()
    islands = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack = [v]
        seen.add(v.index)
        count = 0
        while stack:
            cur = stack.pop()
            count += 1
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        islands.append(count)
    islands.sort(reverse=True)
    log("   non_manifold_edges=%d boundary_edges=%d islands=%d sizes=%s" % (
        non_manifold, boundary, len(islands), islands[:12]))
    bm.free()
    wv = world_verts(obj)
    mn = Vector((min(v.x for v in wv), min(v.y for v in wv), min(v.z for v in wv)))
    mx = Vector((max(v.x for v in wv), max(v.y for v in wv), max(v.z for v in wv)))
    log("   world min=%s max=%s" % (tuple(round(x, 4) for x in mn), tuple(round(x, 4) for x in mx)))

    if obj.name != CHARACTER:
        continue
    h = mx.z - mn.z
    log("   --- horizontal slices along Z (every 2.5%% of height): z | X clusters [min..max:n] | Y range")
    steps = 40
    for i in range(steps + 1):
        z0 = mn.z + h * (i - 0.5) / steps
        z1 = mn.z + h * (i + 0.5) / steps
        band = [v for v in wv if z0 <= v.z < z1]
        if not band:
            continue
        cl = clusters_1d([v.x for v in band], gap=h * 0.03)
        ys = [v.y for v in band]
        log("   z=%.3f (%.0f%%) X:%s  Y:[%.3f..%.3f]" % (
            (z0 + z1) / 2, 100.0 * i / steps, " ".join("[%.3f..%.3f:%d]" % (c[0], c[1], c[2]) for c in cl),
            min(ys), max(ys)))
    w = mx.x - mn.x
    log("   --- vertical slices along X (T-pose arms): x | Z range | Y range | n")
    for i in range(41):
        x0 = mn.x + w * (i - 0.5) / 40
        x1 = mn.x + w * (i + 0.5) / 40
        band = [v for v in wv if x0 <= v.x < x1]
        if not band:
            continue
        zc = clusters_1d([v.z for v in band], gap=h * 0.03)
        ys = [v.y for v in band]
        log("   x=%.3f Z:%s Y:[%.3f..%.3f] n=%d" % (
            (x0 + x1) / 2, " ".join("[%.3f..%.3f:%d]" % (c[0], c[1], c[2]) for c in zc), min(ys), max(ys),
            len(band)))
    # face direction: compare vertex mass of the head region toward +Y and -Y (faces bulge: eyes, nose)
    head = [v for v in wv if v.z > mn.z + h * 0.7]
    if head:
        cy = sum(v.y for v in head) / len(head)
        log("   head centroid y=%.4f  (y range %.3f..%.3f)" % (cy, min(v.y for v in head), max(v.y for v in head)))

text = "\n".join(lines)
print(text)
if out_path:
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
