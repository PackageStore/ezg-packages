"""fix_shared_channels.py
What it does: channels animated by ANY action (for example squash scale, IK influence = 0 in an FK clip) stay on the rig
  when you switch to an action that does not key them. This gives every other action a constant key with the rest value:
  pose bone scale -> 1.0, leg IK / copy-rotation constraint influence -> 1.0 (FK clips that drive their own influences are skipped).
Inputs (edit at top): RIG name, LEG_PREFIX for bones whose IK constraints are switched.
Tool version: Blender 5.x layered actions (layers / strips / channelbags). Run headless on a copy (it saves that copy), per
  game-mesh-craft §Blender 5.2 LTS: Blender --background --factory-startup <copy.blend> --python-exit-code 1 --python fix_shared_channels.py
Rule: game-animation-craft lens 9 (key every channel any clip of the set keys).
Source: an artist's creature-animation skill, 2026-11; names made generic.
"""
import bpy

RIG = "creature_rig"
LEG_PREFIX = "leg_"

r = bpy.data.objects[RIG]
P = r.pose.bones
sc = bpy.context.scene


def fcs_of(a):
    return [fc for l in a.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves] if a.layers else []


ACTS = [a for a in bpy.data.actions if any(fc.data_path.startswith("pose.bones[") for fc in fcs_of(a))]
union = set()
for a in ACTS:
    for fc in fcs_of(a):
        if fc.data_path.endswith(".scale") or fc.data_path.endswith(".influence"):
            union.add((fc.data_path, fc.array_index))
CONS = [(pb.name, c.name) for pb in P for c in pb.constraints
        if c.type in ("IK", "COPY_ROTATION") and pb.name.startswith(LEG_PREFIX)]
for bn, cn in CONS:
    union.add(('pose.bones["%s"].constraints["%s"].influence' % (bn, cn), 0))

cur = r.animation_data.action
fr = sc.frame_current
rep = []
for a in ACTS:
    have = {(fc.data_path, fc.array_index) for fc in fcs_of(a)}
    fk = any("constraints" in p for p, i in have)  # an FK clip drives its own influences
    miss = [k for k in union if k not in have and not (fk and "constraints" in k[0])]
    if not miss:
        continue
    r.animation_data.action = a
    f0, f1 = a.frame_range
    for dp, ix in miss:
        fc = a.fcurve_ensure_for_datablock(r, dp, index=ix, group_name=dp.split('"')[1])
        for f in (f0, f1):
            k = fc.keyframe_points.insert(f, 1.0)
            k.interpolation = "CONSTANT"
        fc.update()
    rep.append((a.name, len(miss)))
r.animation_data.action = cur
sc.frame_set(fr)
print("constant rest keys added:", rep)
bpy.ops.wm.save_mainfile()
