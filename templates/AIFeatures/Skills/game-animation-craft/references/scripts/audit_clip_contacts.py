"""audit_clip_contacts.py
What it does: for every action on a multi-leg IK rig, prints one row of numbers:
  min IK influence, IK follow error, planted-foot slide (mm), leg stretch ratio, held prop lowest z, head lowest z.
  It first plays a "leaky" action (one that keys squash scale / IK off) so shared-channel leaks show up.
Inputs (edit at top): RIG, PROP object, MESH object, HEAD_GROUPS (vertex groups of head/jaws), LEGS (name parts),
  bone name patterns, LEAKY_ACTION.
Targets from the records: slide under 1 mm on planted frames, stretch at or under 1.0 (1.03 on push-off frames),
  prop and head above the floor.
Tool version: Blender 5.x. Run headless on a copy (it does not save), per game-mesh-craft §Blender 5.2 LTS:
  Blender --background --factory-startup <copy.blend> --python-exit-code 1 --python audit_clip_contacts.py
Rules: game-animation-craft lens 2 (no pass-through), lens 4 (planted feet), lens 9 (check table); limits in references/clip-checks.md §Check table.
Source: an artist's creature-animation skill, 2026-11; names made generic. Defaults fit a six-leg rig; set LEGS and the bone patterns for yours.
"""
import bpy

RIG = "creature_rig"
PROP = "Prop"
MESH = "creature_mesh"
HEAD_GROUPS = ("head", "jaw.L", "jaw.R")
LEGS = [(seg, side) for seg in ("front", "mid", "back") for side in "LR"]
IK_BONE = "ik_leg_{0}.{1}"
THIGH_BONE = "leg_{0}.{1}"
SHIN_BONE = "leg_{0}_shin.{1}"
LEAKY_ACTION = "victory"

r = bpy.data.objects[RIG]
P = r.pose.bones
sc = bpy.context.scene
prop = bpy.data.objects[PROP]
mesh = bpy.data.objects[MESH]
GN = [g.name for g in mesh.vertex_groups]
HEAD = [v.index for v in mesh.data.vertices
        if len(v.groups) and GN[max(v.groups, key=lambda g: g.weight).group] in HEAD_GROUPS]

cur = r.animation_data.action
fr = sc.frame_current
if LEAKY_ACTION in bpy.data.actions:
    r.animation_data.action = bpy.data.actions[LEAKY_ACTION]
    sc.frame_set(10)

out = []
for a in bpy.data.actions:
    if a.name == LEAKY_ACTION:
        continue
    r.animation_data.action = a
    N = int(a.frame_range[1])
    H = {l: [] for l in LEGS}
    ikerr = 0.0
    infl = 1.0
    stretch = 0.0
    prop_z = 9.0
    head_z = 9.0
    for f in range(0, N + 1):
        sc.frame_set(f)
        infl = min(infl, min(c.influence for pb in P for c in pb.constraints if pb.name.startswith("leg_")))
        for l in LEGS:
            ik = P[IK_BONE.format(*l)]
            sh = P[SHIN_BONE.format(*l)]
            th = P[THIGH_BONE.format(*l)]
            ikerr = max(ikerr, (sh.tail - ik.head).length)
            H[l].append((ik.head.copy(), (ik.head - th.head).length / (th.bone.length + sh.bone.length)))
        prop_z = min(prop_z, min((prop.matrix_world @ v.co).z for v in prop.data.vertices))
        if f % 2 == 0:
            dg = bpy.context.evaluated_depsgraph_get()
            me = mesh.evaluated_get(dg).to_mesh()
            M = mesh.matrix_world
            head_z = min(head_z, min((M @ me.vertices[i].co).z for i in HEAD))
            mesh.evaluated_get(dg).to_mesh_clear()
    slide = 0.0
    for l in LEGS:
        zmin = min(p.z for p, _ in H[l])
        for f in range(1, N + 1):
            if H[l][f][0].z < zmin + 0.002 and H[l][f - 1][0].z < zmin + 0.002:  # planted on both frames
                slide = max(slide, (H[l][f][0].xy - H[l][f - 1][0].xy).length)
                stretch = max(stretch, H[l][f][1])
    out.append((a.name, N, round(infl, 2), round(ikerr, 3), round(slide * 1000, 1),
                round(stretch, 3), round(prop_z, 3), round(head_z, 3)))

print("%-28s %4s %5s %7s %8s %8s %8s %7s" % ("action", "N", "infl", "ik_err", "slide_mm", "stretch", "prop_z", "head_z"))
for o in out:
    print("%-28s %4d %5.2f %7.3f %8.1f %8.3f %8.3f %7.3f" % o)
r.animation_data.action = cur
sc.frame_set(fr)
