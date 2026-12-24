# optimize_mesh.py
# What it does: reduces tris and keeps form on one object.
#   - Locks the edges that define form: edges above the merge angle (natural creases), sharp edges,
#     UV seams, material borders, and bevel weight ONLY while a live Bevel modifier with limit=WEIGHT
#     exists (a weight left after the bevel was applied means nothing).
#   - Merges coplanar faces, drops collinear vertices, fixes normals, cuts concave n-gons along a
#     fixed axis of the face into quads.
#   - Measures tris before and after (also after modifiers), two-way surface deviation, signed volume
#     (flipped normals), and size. Keeps a hidden copy of the original in a collection "_ORIG_<name>".
# Inputs:  blender -b <in.blend> --factory-startup --python optimize_mesh.py -- <object> <out.blend> [merge_angle_deg=0.5] [quad|min]
#          quad = straight cuts into quads (adds vertices); min = fewest tris (triangulate, no new vertices).
# Outputs: <out.blend>; printed tris, deviation (m), volume and size.
# Tool:    Blender 5.2 LTS headless (bmesh, mathutils.bvhtree).
# Origin:  an artist-built tool, redacted; comments translated to English.
import bpy, bmesh, sys, math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index("--") + 1:]; NAME, OUT = a[0], a[1]; ANG = float(a[2]) if len(a) > 2 else 0.5
MODE = a[3] if len(a) > 3 else "quad"
src = bpy.data.objects[NAME]; dg = bpy.context.evaluated_depsgraph_get()
def ev_tri(o):
    m = o.evaluated_get(dg).to_mesh(); t = sum(len(p.vertices) - 2 for p in m.polygons); o.evaluated_get(dg).to_mesh_clear(); return t
def vol(me):
    b = bmesh.new(); b.from_mesh(me); v = sum(f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i + 1].co)) for f in b.faces for i in range(1, len(f.verts) - 1)) / 6; b.free(); return v
before_base = sum(len(p.vertices) - 2 for p in src.data.polygons); before_ev = ev_tri(src); vol0 = vol(src.data)
orig = src.copy(); orig.data = src.data.copy(); orig.name = NAME + "_ORIG"
c = bpy.data.collections.get("_ORIG_" + NAME) or bpy.data.collections.new("_ORIG_" + NAME)
if c.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(c)
c.objects.link(orig)

bev_w = any(m.type == "BEVEL" and m.limit_method == "WEIGHT" for m in src.modifiers)
bm = bmesh.new(); bm.from_mesh(src.data)
bw = bm.edges.layers.float.get("bevel_weight_edge")
lock = set(e for e in bm.edges if (not e.smooth) or (bev_w and bw and e[bw] > 0))
for e in lock: e.seam = True
seams0 = set(e for e in bm.edges if e.seam)
bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(ANG), use_dissolve_boundaries=False, verts=bm.verts,
                         edges=[e for e in bm.edges if e not in lock], delimit={"SEAM", "UV", "MATERIAL"})
for e in bm.edges:
    if e in lock: e.seam = False
bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
def colinear(v):
    if len(v.link_edges) != 2: return False
    e0, e1 = v.link_edges; p0, p1 = e0.other_vert(v).co, e1.other_vert(v).co
    return (v.co - p0).cross(p1 - v.co).length < 1e-7 * max(1e-6, (p1 - p0).length)
bmesh.ops.dissolve_verts(bm, verts=[v for v in bm.verts if colinear(v)])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)              # normals point out before testing concave corners

def straight_cuts(bm):
    """n-gon -> cut STRAIGHT along an AXIS of the face plane (not along an edge direction: on a curve
    that fans out). Vertices to cut from: concave corners, or collinear vertices that end another edge
    (T-junction). Pick the axis direction that goes INTO the face and is shortest."""
    from bmesh.geometry import intersect_face_point
    axes = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))]
    for _ in range(200):
        done = True
        for f in list(bm.faces):
            if len(f.verts) <= 4: continue
            n = f.normal; L = list(f.loops)
            ins = sorted(axes, key=lambda x: abs(x.dot(n)))[:2]          # the 2 axes that lie in the face
            dirs = [(x - n * x.dot(n)).normalized() for x in ins]; dirs += [-d for d in dirs]
            for i, l in enumerate(L):
                v = l.vert; a_ = L[i - 1].vert.co; b_ = L[(i + 1) % len(L)].vert.co
                e1_, e2_ = (v.co - a_), (b_ - v.co)
                turn = e1_.cross(e2_).dot(n) / max(1e-12, e1_.length * e2_.length)
                if not (turn < -1e-4 or (abs(turn) <= 1e-4 and len(v.link_edges) >= 3)): continue
                best = None
                for d in dirs:
                    if not intersect_face_point(f, v.co + d * 1e-4): continue      # must go into the face
                    for e in f.edges:
                        if v in e.verts: continue
                        p0, p1 = e.verts[0].co, e.verts[1].co; u = p1 - p0; den = d.cross(u).dot(n)
                        if abs(den) < 1e-12: continue
                        w = p0 - v.co; t = w.cross(u).dot(n) / den; s_ = w.cross(d).dot(n) / den
                        if t > 1e-6 and -1e-6 <= s_ <= 1 + 1e-6 and (best is None or t < best[0]): best = (t, e, s_)
                if not best: continue
                t, e, s_ = best
                nv = e.verts[0] if s_ < 1e-5 else e.verts[1] if s_ > 1 - 1e-5 else bmesh.utils.edge_split(e, e.verts[0], s_)[1]
                if nv in [x for x in v.link_edges for x in x.verts]: continue
                bmesh.ops.connect_verts(bm, verts=[v, nv]); done = False; break
            if not done: break
        if done: return
if MODE == "quad": straight_cuts(bm); bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
ng = [f for f in bm.faces if len(f.verts) > 4]
print("NGONS LEFT", [len(f.verts) for f in ng])
if ng: bmesh.ops.triangulate(bm, faces=ng, quad_method="BEAUTY", ngon_method="BEAUTY")
for _ in range(3):                                              # drop near-zero-area triangles (3 collinear vertices after the split)
    bad = [f for f in bm.faces if f.calc_area() < 1e-9]
    if not bad: break
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
    bad = [f for f in bm.faces if f.calc_area() < 1e-9]
    if bad: bmesh.ops.delete(bm, geom=bad, context="FACES_ONLY"); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
bm.to_mesh(src.data); bm.free(); src.data.update(); dg.update()
after_base = sum(len(p.vertices) - 2 for p in src.data.polygons); after_ev = ev_tri(src)

def samples(o):
    m = o.evaluated_get(dg).to_mesh(); b = bmesh.new(); b.from_mesh(m); b.transform(o.matrix_world); t = BVHTree.FromBMesh(b); P = []
    random.seed(1)
    for f in b.faces:
        k = min(80, max(2, int(f.calc_area() / 0.0004)))
        for _ in range(k):
            r1, r2 = random.random(), random.random()
            if r1 + r2 > 1: r1, r2 = 1 - r1, 1 - r2
            v = f.verts; P.append(v[0].co + (v[1].co - v[0].co) * r1 + (v[-1].co - v[0].co) * r2)
    b.free(); o.evaluated_get(dg).to_mesh_clear(); return t, P
c.hide_viewport = False; dg.update()
tA, PA = samples(orig); tB, PB = samples(src)
def dev(t, P):
    d = sorted(t.find_nearest(p)[3] for p in P); return d[-1], d[int(len(d) * 0.99)]
print("TRIS base %d -> %d | after modifiers %d -> %d | cut %.0f%%" % (before_base, after_base, before_ev, after_ev, 100 * (1 - after_ev / before_ev)))
print("DEVIATION orig->new max %.5f p99 %.5f | new->orig max %.5f p99 %.5f (m)" % (*dev(tB, PA), *dev(tA, PB)))
print("VOLUME %.4f -> %.4f | DIMS %s -> %s" % (vol0, vol(src.data), tuple(round(v, 4) for v in orig.dimensions), tuple(round(v, 4) for v in src.dimensions)))
c.hide_viewport = True; c.hide_render = True
bpy.ops.wm.save_as_mainfile(filepath=OUT)
