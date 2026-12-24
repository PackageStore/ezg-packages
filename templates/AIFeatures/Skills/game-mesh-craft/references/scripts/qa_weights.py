# qa_weights.py
# What it does: read-only skin weight and bone hierarchy QA for one skinned mesh.
#   Hierarchy: exactly one root bone named "Root" that does not deform, no "_end" leaf bones, no
#   spaces / dots / namespaces in bone names, connected bones whose head sits on the parent tail.
#   Groups: deform bones with no vertex group, groups with no bone, empty groups, weights on
#   non-deform bones. Per vertex: unweighted, sum not 1, more than max_inf influences, values out of
#   0..1, tiny weights under 0.01. Leaks: vertices weighted to a bone but further than 2.5 x that
#   bone's limb radius. Islands: a bone's weight split into several separate patches. Steps: edges
#   whose weight jumps more than 0.5.
# Inputs:  module:  from qa_weights import qa; rep = qa(mesh_obj, armature_obj)
#          CLI:     blender -b X.blend --factory-startup --python qa_weights.py -- <mesh_name> <out.json> [max_inf=4]
# Outputs: <out.json> (lists cut to 20 items) and a printed summary with an error count.
# Tool:    Blender 5.2 LTS headless.
# Origin:  an artist-built tool, redacted; comments translated to English.
import bpy, bmesh, json, sys, math
from mathutils import Vector
from mathutils.geometry import intersect_point_line


def _seg_dist(p, h, t):
    q, f = intersect_point_line(p, h, t)
    f = min(1.0, max(0.0, f))
    return (p - (h + (t - h) * f)).length


def _components(idx_set, nb):
    seen = set(); comps = []
    for s in idx_set:
        if s in seen: continue
        stack = [s]; seen.add(s); c = 0
        while stack:
            v = stack.pop(); c += 1
            for n in nb[v]:
                if n in idx_set and n not in seen:
                    seen.add(n); stack.append(n)
        comps.append(c)
    return sorted(comps, reverse=True)


def qa(obj, arm, max_inf=4, k_leak=2.5, w_min=0.01, step=0.5, island_w=0.25, island_min=3):
    me = obj.data; mw = obj.matrix_world; aw = arm.matrix_world
    gname = {g.index: g.name for g in obj.vertex_groups}
    bones = arm.data.bones
    deform = {b.name for b in bones if b.use_deform}
    rep = {}
    # --- hierarchy ---
    h = []
    roots = [b.name for b in bones if b.parent is None]
    if roots != ["Root"]: h.append("roots=%s (need exactly 1 Root)" % roots)
    if "Root" in deform: h.append("Root deforms")
    h += ["leaf bone _end: %s" % b.name for b in bones if b.name.lower().endswith("_end")]
    h += ["name has space/dot/namespace: %s" % b.name for b in bones if any(c in b.name for c in " .:")]
    for b in bones:
        if b.use_connect and b.parent and (b.head_local - b.parent.tail_local).length > 1e-5:
            h.append("connected but head is off the parent tail: %s" % b.name)
    rep["hierarchy"] = h
    # --- group <-> bone ---
    groups = set(gname.values())
    rep["missing_group"] = sorted(deform - groups)
    rep["orphan_group"] = sorted(groups - deform)
    used = {g: 0 for g in groups}
    W = []
    for v in me.vertices:
        d = {}
        for x in v.groups:
            n = gname[x.group]
            if x.weight > 0: used[n] += 1
            d[n] = d.get(n, 0) + x.weight
        W.append(d)
    rep["empty_group"] = sorted(g for g, c in used.items() if c == 0)
    rep["non_deform_weighted"] = sorted(g for g, c in used.items() if c and g in {b.name for b in bones} - deform)
    # --- per vertex ---
    dw = [{g: w for g, w in d.items() if g in deform} for d in W]
    rep["unweighted"] = [i for i, d in enumerate(dw) if sum(d.values()) <= 0]
    rep["sum_bad"] = [i for i, d in enumerate(dw) if d and abs(sum(d.values()) - 1) > 1e-3]
    rep["over_inf"] = [i for i, d in enumerate(dw) if sum(1 for w in d.values() if w > 0) > max_inf]
    rep["invalid"] = [i for i, d in enumerate(W) if any(w < 0 or w > 1 for w in d.values())]
    rep["tiny"] = [i for i, d in enumerate(dw) if any(0 < w < w_min for w in d.values())]
    # --- leak: distance to the bone segment > k x the limb radius of that bone ---
    P = [mw @ v.co for v in me.vertices]
    seg = {b.name: (aw @ b.head_local, aw @ b.tail_local) for b in bones if b.name in deform}
    leak = {}; radius = {}
    for bn, (bh, bt) in seg.items():
        core = sorted(_seg_dist(P[i], bh, bt) for i, d in enumerate(dw) if d.get(bn, 0) > 0.8)
        if not core: core = sorted(_seg_dist(P[i], bh, bt) for i, d in enumerate(dw) if d.get(bn, 0) > 0.3)
        if not core: continue
        r = core[len(core) // 2]; radius[bn] = r
        lim = max(k_leak * r, r + 0.004)
        bad = [i for i, d in enumerate(dw) if d.get(bn, 0) > 0.05 and _seg_dist(P[i], bh, bt) > lim]
        if bad: leak[bn] = len(bad)
    rep["leak"] = leak
    # --- weight islands + step edges ---
    nb = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices; nb[a].append(b); nb[b].append(a)
    isl = {}
    for g in deform:
        s = {i for i, d in enumerate(dw) if d.get(g, 0) > island_w}
        if not s: continue
        comps = _components(s, nb)
        extra = [c for c in comps[1:] if c >= island_min]
        if extra: isl[g] = comps[:6]
    rep["islands"] = isl
    steps = {}; maxd = 0.0
    for e in me.edges:
        a, b = e.vertices
        for g in set(dw[a]) | set(dw[b]):
            dlt = abs(dw[a].get(g, 0) - dw[b].get(g, 0)); maxd = max(maxd, dlt)
            if dlt > step: steps[g] = steps.get(g, 0) + 1
    rep["step_edges"] = steps; rep["max_edge_dw"] = round(maxd, 3)
    rep["bone_radius_mm"] = {k: round(v * 1000, 1) for k, v in radius.items()}
    rep["n_verts"] = len(me.vertices)
    keys = ["hierarchy", "missing_group", "orphan_group", "empty_group", "non_deform_weighted", "unweighted", "sum_bad",
            "over_inf", "invalid", "tiny", "leak", "islands", "step_edges"]
    rep["summary"] = {k: (len(rep[k]) if isinstance(rep[k], (list, dict)) else rep[k]) for k in keys}
    rep["errors"] = sum(rep["summary"][k] for k in keys)
    return rep


if __name__ == "__main__" and "--" in sys.argv:
    a = sys.argv[sys.argv.index("--") + 1:]
    obj = bpy.data.objects[a[0]]
    arm = next(m.object for m in obj.modifiers if m.type == "ARMATURE")
    r = qa(obj, arm, max_inf=int(a[2]) if len(a) > 2 else 4)
    short = {k: (v[:20] if isinstance(v, list) else v) for k, v in r.items()}
    json.dump(short, open(a[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("QA_SUMMARY", json.dumps(r["summary"], ensure_ascii=False), "errors=", r["errors"])
