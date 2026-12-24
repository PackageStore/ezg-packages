"""qa_mesh.py - read-only automatic QA for a game 3D asset.

What it does: checks every mesh in a .glb / .gltf / .fbx / .obj / .blend file and prints a table,
  writes a CSV and gives PASS / WARN / FAIL per mesh. It never changes the scene.
  Per mesh: tris (after triangulation), n-gons, non-manifold edges, boundary edges (holes), loose
  vertices and edges, degenerate faces (area ~0), zero-length edges, inconsistent winding, whole mesh
  inside out (negative signed volume), unapplied or negative scale, empty material slots, missing UV,
  UV outside 0-1, texel density (px per m at the given texture size versus a target), more than 4
  bone influences, unnormalised weights.
  By default it measures the mesh AFTER modifiers (live bevel / array, the thing that is exported);
  --base measures the base mesh.
  --unity adds checks for a .blend that goes into a Unity Assets folder: SM_ / SK_ / COL_ names, one
  root, pivot at the bottom, cameras or lights that would be imported, unit scale 1, missing / packed /
  absolute-path images, procedural shader nodes, COL_ meshes over 255 tris, and a note on import
  settings when live modifiers make custom normals.
Inputs:  blender -b --factory-startup --python qa_mesh.py -- <file> [--out report.csv] [--texel 512] [--texres 1024] [--base] [--unity]
         --texres = real texture size of the asset; --texel = target texel density in px per m (512 default for mobile props).
Outputs: printed summary; <file>_qa.csv (or --out).
Tool:    Blender 5.2 LTS headless.
Origin:  an artist-built tool, redacted; comments translated to English.
"""
import sys, math, csv, os

import bpy, bmesh

EPS_AREA = 1e-10
EPS_LEN = 1e-6


def _tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def _uv_area_and_oob(bm, uv_layer):
    area = 0.0
    oob = 0
    total = 0
    for f in bm.faces:
        uvs = [l[uv_layer].uv for l in f.loops]
        for uv in uvs:
            total += 1
            if uv.x < -1e-4 or uv.x > 1 + 1e-4 or uv.y < -1e-4 or uv.y > 1 + 1e-4:
                oob += 1
        # UV polygon area (shoelace)
        a = 0.0
        for i in range(len(uvs)):
            u1, u2 = uvs[i], uvs[(i + 1) % len(uvs)]
            a += u1.x * u2.y - u2.x * u1.y
        area += abs(a) * 0.5
    return area, (oob / total if total else 0.0)


EVALUATED = True  # default: measure the mesh AFTER modifiers (what gets exported); --base for the base mesh


def qa_object(ob, texel_target=512, tex_res=1024):
    ev = None
    if EVALUATED and ob.modifiers:
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.to_mesh()
    else:
        me = ob.data
    r = {"name": ob.name, "issues": [], "mods": ",".join(m.type for m in ob.modifiers)}
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(ob.matrix_world)  # measure at real world size
    bm.faces.ensure_lookup_table()

    r["verts"] = len(bm.verts)
    r["tris"] = _tri_count(me)
    r["ngons"] = sum(1 for f in bm.faces if len(f.verts) > 4)
    # glb/fbx split vertices at UV seams and hard edges -> weld a copy to measure holes / manifold correctly
    bm_uv = bm.copy()
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    r["split_verts"] = r["verts"] - len(bm.verts)
    r["non_manifold_edges"] = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    r["boundary_edges"] = sum(1 for e in bm.edges if e.is_boundary)
    r["loose_verts"] = sum(1 for v in bm.verts if not v.link_edges)
    r["loose_edges"] = sum(1 for e in bm.edges if not e.link_faces)
    r["degenerate_faces"] = sum(1 for f in bm.faces if f.calc_area() < EPS_AREA)
    r["zero_edges"] = sum(1 for e in bm.edges if e.calc_length() < EPS_LEN)
    # inconsistent winding: two faces that share an edge walk it in the same direction
    inconsistent = 0
    for e in bm.edges:
        if len(e.link_faces) == 2:
            l1, l2 = e.link_loops[0], e.link_loops[1]
            if l1.vert == l2.vert:
                inconsistent += 1
    r["flipped_edges"] = inconsistent
    # whole mesh inside out: negative signed volume (only meaningful for closed meshes)
    vol = 0.0
    for f in bm.faces:
        vs = [v.co for v in f.verts]
        for i in range(1, len(vs) - 1): vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
    r["inside_out"] = vol < -1e-9 and r.get("boundary_edges", 0) == 0

    # transform
    loc, rot, sca = ob.matrix_world.decompose()
    r["scale"] = "%.3f,%.3f,%.3f" % tuple(sca)
    r["neg_scale"] = ob.matrix_world.determinant() < 0
    r["unapplied_scale"] = any(abs(s - 1) > 1e-3 for s in ob.scale)
    dims = ob.dimensions
    r["size_m"] = "%.2fx%.2fx%.2f" % tuple(dims)

    # material
    r["mat_slots"] = len(ob.material_slots)
    r["empty_slots"] = sum(1 for s in ob.material_slots if s.material is None)

    # UV + texel density
    uv_layer = bm_uv.loops.layers.uv.active
    r["uv"] = uv_layer is not None
    if uv_layer is not None:
        uv_area, oob = _uv_area_and_oob(bm_uv, uv_layer)
        surf = sum(f.calc_area() for f in bm_uv.faces)
        r["uv_oob_pct"] = round(oob * 100, 1)
        r["texel_px_m"] = round(math.sqrt(uv_area / surf) * tex_res, 1) if surf > 0 and uv_area > 0 else 0
    else:
        r["uv_oob_pct"] = None
        r["texel_px_m"] = None

    r["vgroups"] = len(ob.vertex_groups)
    if ob.vertex_groups:
        over4 = 0
        unnorm = 0
        for v in me.vertices:
            ws = [g.weight for g in v.groups if g.weight > 1e-4]
            if len(ws) > 4:
                over4 += 1
            if ws and abs(sum(ws) - 1) > 0.01:
                unnorm += 1
        r["verts_over4_infl"] = over4
        r["verts_unnormalized"] = unnorm
    bm.free()
    bm_uv.free()
    if ev is not None:
        ev.to_mesh_clear()

    # FAIL = really broken when exported to the game; WARN = needs a human look
    I = r["issues"]
    if r["non_manifold_edges"]: I.append(("FAIL", "non-manifold: %d edges" % r["non_manifold_edges"]))
    if r["flipped_edges"]: I.append(("FAIL", "normals disagree across %d edges" % r["flipped_edges"]))
    if r.get("inside_out"): I.append(("FAIL", "whole mesh inside out (negative volume): back-face culling hides it or shadows go wrong"))
    if r["degenerate_faces"]: I.append(("FAIL", "%d degenerate faces" % r["degenerate_faces"]))
    if r["neg_scale"]: I.append(("FAIL", "negative scale (flips normals on export)"))
    is_col = ob.name.startswith(("COL_", "UCX_", "UBX_"))  # colliders need no UV or material
    if not r["uv"] and not is_col: I.append(("FAIL", "no UV"))
    if r["empty_slots"] and not is_col: I.append(("FAIL", "%d empty material slots" % r["empty_slots"]))
    if r.get("verts_over4_infl"): I.append(("FAIL", "%d vertices with more than 4 bone influences" % r["verts_over4_infl"]))
    if r.get("verts_unnormalized"): I.append(("WARN", "%d vertices with unnormalised weights" % r["verts_unnormalized"]))
    if r["loose_verts"] or r["loose_edges"]: I.append(("WARN", "loose: %d vertices, %d edges" % (r["loose_verts"], r["loose_edges"])))
    if r["zero_edges"]: I.append(("WARN", "%d zero-length edges (duplicate vertices?)" % r["zero_edges"]))
    if r["boundary_edges"]: I.append(("WARN", "%d boundary edges (open; fine for cards and planes)" % r["boundary_edges"]))
    if r["ngons"]: I.append(("WARN", "%d n-gons (check triangulation)" % r["ngons"]))
    if r["unapplied_scale"]: I.append(("WARN", "scale not applied " + r["scale"]))
    if r["uv_oob_pct"]: I.append(("WARN", "%.1f%% UV outside 0-1 (fine if tiling)" % r["uv_oob_pct"]))
    if r["texel_px_m"] and (r["texel_px_m"] < texel_target * 0.5 or r["texel_px_m"] > texel_target * 2):
        I.append(("WARN", "texel %.0f px/m is off the target %d (at texture %d)" % (r["texel_px_m"], texel_target, tex_res)))
    r["status"] = "FAIL" if any(s == "FAIL" for s, _ in I) else ("WARN" if I else "PASS")
    return r


def qa_scene(objs=None, texel_target=512, tex_res=1024):
    objs = objs or [o for o in bpy.context.scene.objects if o.type == "MESH"]
    return [qa_object(o, texel_target, tex_res) for o in objs]


UNITY_PREFIX = ("SM_", "SK_", "COL_")


def qa_unity(unit_scale_ok=True):
    """Checks a .blend that will be dropped into a Unity Assets folder. Returns a list of (level, message).
    Unity runs Blender and its FBX exporter to import a .blend, so every object visible in the file
    (cameras, lights, test meshes too) ends up in the model asset."""
    out = []
    sc = bpy.context.scene
    us = sc.unit_settings
    if abs(us.scale_length - 1) > 1e-6:
        out.append(("FAIL", "unit scale_length=%.3f (must be 1: 1 Blender unit = 1 Unity metre)" % us.scale_length))
    objs = list(sc.objects)
    for o in objs:
        if o.type in ("CAMERA", "LIGHT"):
            out.append(("FAIL", "%s '%s' will be imported - delete it from the source file" % (o.type, o.name)))
        elif o.type not in ("MESH", "ARMATURE", "EMPTY"):
            out.append(("WARN", "object type %s '%s' (curve / text must be converted to mesh)" % (o.type, o.name)))
    roots = [o for o in objs if o.parent is None and o.type not in ("CAMERA", "LIGHT")]
    if len(roots) != 1:
        out.append(("WARN", "%d roots (%s) - use one clear root, e.g. <Name>_ROOT" % (len(roots), ", ".join(o.name for o in roots[:6]))))
    for o in objs:
        if o.type != "MESH":
            continue
        n = o.name
        skinned = any(m.type == "ARMATURE" for m in o.modifiers) or (o.parent and o.parent.type == "ARMATURE")
        if not n.startswith(UNITY_PREFIX):
            out.append(("WARN", "name '%s' has no SM_/SK_/COL_ prefix" % n))
        elif n.startswith("SM_") and skinned:
            out.append(("WARN", "'%s' has an armature -> should be SK_" % n))
        elif n.startswith("SK_") and not skinned:
            out.append(("WARN", "'%s' is SK_ but has no armature" % n))
        if n.startswith("COL_"):
            tris = _tri_count(o.data)
            if tris > 255:
                out.append(("WARN", "'%s' %d tris > 255 (convex MeshCollider limit) - use Box/Capsule or a lower mesh" % (n, tris)))
            if o.material_slots:
                out.append(("WARN", "'%s' collider has a material (not needed)" % n))
        if any(abs(a) > 1e-4 for a in o.rotation_euler) and not skinned and o.parent is None:
            out.append(("WARN", "'%s' rotation not applied %s" % (n, tuple(round(math.degrees(a), 1) for a in o.rotation_euler))))
        if o.parent is None and not n.startswith("COL_"):
            zs = [(o.matrix_world @ v.co).z for v in o.data.vertices]
            if zs:
                h = (min(zs) - o.matrix_world.translation.z)
                if abs(h) > 0.02:
                    out.append(("WARN", "'%s' pivot is %.2f m from the bottom (buildings / props: pivot at the foot or snap point)" % (n, -h)))
    live = [o.name for o in objs if any(m.type == "WEIGHTED_NORMAL" or (m.type == "BEVEL" and m.harden_normals) for m in getattr(o, "modifiers", []))]
    if live:
        out.append(("INFO", "live modifiers make custom normals (%s) -> Unity Model Import: Normals = Import (not Calculate), Tangents = Calculate Mikktspace" % ", ".join(live)))
    for img in bpy.data.images:
        if img.source != "FILE" or img.users == 0:
            continue
        if img.packed_file:
            out.append(("WARN", "image '%s' is PACKED in the .blend - Unity does not pick it up reliably; save it out next to the asset" % img.name))
            continue
        p = bpy.path.abspath(img.filepath)
        if not os.path.exists(p):
            out.append(("FAIL", "image '%s' file missing: %s" % (img.name, img.filepath)))
        elif not img.filepath.startswith("//"):
            out.append(("WARN", "image '%s' uses an absolute path %s - use a relative path in the project" % (img.name, img.filepath)))
    for m in bpy.data.materials:
        if m.users and m.use_nodes:
            if any(n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL", "TEX_IMAGE", "NORMAL_MAP", "UVMAP", "SEPARATE_COLOR", "MIX", "GROUP")
                   for n in m.node_tree.nodes):
                out.append(("WARN", "material '%s' has procedural nodes - Unity does not convert them; bake to textures and make a URP material" % m.name))
    return out


def _main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        print("usage: blender -b --factory-startup --python qa_mesh.py -- <file> [--out x.csv] [--texel N] [--texres N] [--base] [--unity]")
        return
    path = argv[0]
    out = argv[argv.index("--out") + 1] if "--out" in argv else os.path.splitext(path)[0] + "_qa.csv"
    texel = int(argv[argv.index("--texel") + 1]) if "--texel" in argv else 512
    texres = int(argv[argv.index("--texres") + 1]) if "--texres" in argv else 1024
    global EVALUATED
    EVALUATED = "--base" not in argv
    ext = os.path.splitext(path)[1].lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=path)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=path)
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=path)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=path)
    rows = qa_scene(texel_target=texel, tex_res=texres)
    keys = ["status", "name", "mods", "tris", "verts", "size_m", "mat_slots", "uv", "texel_px_m", "uv_oob_pct",
            "ngons", "non_manifold_edges", "boundary_edges", "flipped_edges", "degenerate_faces",
            "loose_verts", "zero_edges", "scale", "vgroups"]
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(keys + ["issues"])
        for r in rows:
            w.writerow([r.get(k) for k in keys] + ["; ".join("%s: %s" % i for i in r["issues"])])
    tot = sum(r["tris"] for r in rows)
    n = {s: sum(1 for r in rows if r["status"] == s) for s in ("PASS", "WARN", "FAIL")}
    print("\n=== QA %s: %d meshes, %d tris | PASS %d  WARN %d  FAIL %d ===" % (os.path.basename(path), len(rows), tot, n["PASS"], n["WARN"], n["FAIL"]))
    for r in sorted(rows, key=lambda r: ("FAIL", "WARN", "PASS").index(r["status"])):
        if r["issues"]:
            print("[%s] %s (%d tris): %s" % (r["status"], r["name"], r["tris"], " | ".join(m for _, m in r["issues"])))
    if "--unity" in argv:
        u = qa_unity()
        nf = sum(1 for s, _ in u if s == "FAIL")
        print("\n=== UNITY (.blend -> model asset -> prefab): %d FAIL, %d WARN ===" % (nf, sum(1 for s_, _ in u if s_ == "WARN")))
        for s, m in sorted(u, key=lambda x: x[0] != "FAIL"):
            print("[%s] %s" % (s, m))
        with open(out, "a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            for s, m in u:
                w.writerow([s, "UNITY"] + [""] * 17 + [m])
    print("CSV:", out)


if __name__ == "__main__":
    _main()
