"""pose: describe a pose with anatomical angles and IK targets, apply it to a Skeleton, check joint limits.

A pose is a dict. Every entry is optional; what is not given stays at rest.
  "Hips":       {"loc": [dx, dy, dz], "flex": deg, "side": deg, "twist": deg}   loc = armature-space offset
  "<Bone>":     {"flex": deg, "side": deg, "twist": deg}                          FK, anatomical (skeleton.py)
  "leg_L":      {"offset": [dx, dy, dz], "yaw": deg, "roll": deg, "pivot": "ankle"|"toe"|"heel",
                 "knee": [dx, dy, dz]}
      Legs are ALWAYS solved with IK unless "fk": true. offset = where the ankle goes relative to its rest
      position (0,0,0 = foot planted where it stands in the rest pose). The foot stays flat on the ground unless
      roll is given (positive = toes up). The knee points where the foot points (+ optional "knee" nudge).
  "arm_L":      {"target": [x, y, z] | "offset": [dx, dy, dz], "elbow": [dx, dy, dz]}  optional arm IK (wrist)
  "arm_L":      {"reach": [azimuth, elevation, extension]}   the wrist round the shoulder, in the frame of the chest
  "Prop_Axe":   {"aim": [x, y, z], "front": [x, y, z]}        a held prop's axis and front, armature space
                {"aim_c": [x, y, z], "front_c": [x, y, z]}    the same in the frame of the chest (as "reach"): a carried
                                                               weapon turns and leans with the body (rigkit/arcs.py)
Angles are degrees. Signs: flex > 0 = natural flexion; side > 0 = away from the body (arms up, legs apart)
or leaning to the character's right for spine/head; see skeleton.py.
Frames solved in order (Clip(ik="frame")) pass a `memo` dict: the elbow swivel and the forearm twist of each frame stay
near those of the frame before (ARM_TWIST_RATE, SWIVEL_RATE), so the arm cannot jump to the other solution between two
frames (on a floating axe the forearm twist went +20 -> -20 deg in one frame, a 41 deg pop).
"""
import math

from mathutils import Matrix, Vector

from . import common as C
from . import skeleton as SK

LEG_CHAINS = {"L": ("UpperLeg_L", "LowerLeg_L", "Foot_L", "Toes_L"), "R": ("UpperLeg_R", "LowerLeg_R", "Foot_R", "Toes_R")}
ARM_CHAINS = {"L": ("UpperArm_L", "LowerArm_L", "Hand_L"), "R": ("UpperArm_R", "LowerArm_R", "Hand_R")}
ANAT_KEYS = ("flex", "side", "twist")
AIM_KEYS = ("aim", "front", "aim_c", "front_c")
ARM_TWIST_RATE = 15.0   # deg a frame: the most a forearm twist changes between frames solved in order
SWIVEL_RATE = 24        # deg a frame: the most the elbow swivel changes between them


def is_bone_entry(k, sk):
    return k in sk.rest


def has_aim(e):
    return isinstance(e, dict) and ("aim" in e or "aim_c" in e)


def arm_frame(sk, hand):
    """Rotation (3x3) of the frame "reach" and "aim_c" are given in: the parent of the upper arm of the chain that ends
    in `hand` (it turns with the chest). Identity when there is no such chain."""
    lo = sk.parent.get(hand) if hand else None
    up = sk.parent.get(lo) if lo else None
    par = sk.parent.get(up) if up else None
    if not par:
        return Matrix.Identity(3)
    return (sk.pose[par].to_3x3() @ sk.rest[par].to_3x3().inverted()).to_quaternion().to_matrix()


def prop_aim(sk, bone, e):
    """(aim, front) of a prop entry in armature space: "aim" / "front" as given, or "aim_c" / "front_c" turned by the
    frame of the chest of the arm that holds it (arm_frame). Call after the body is posed."""
    if "aim" in e:
        return Vector(e["aim"]).normalized(), Vector(e.get("front", sk.axis(bone, 0)))
    R = arm_frame(sk, sk.parent.get(bone))
    front = R @ Vector(e["front_c"]) if "front_c" in e else sk.axis(bone, 0)
    return (R @ Vector(e["aim_c"])).normalized(), front


def _around(prev, lo, hi, rate, n=30):
    """Candidates within `rate` of `prev`, inside [lo, hi] (frames solved in order)."""
    a, b = max(lo, prev - rate), min(hi, prev + rate)
    if b < a:
        a = b = min(max(prev, lo), hi)
    return [a + (b - a) * i / float(n) for i in range(n + 1)]


def apply(sk, pose, report=None, memo=None):
    """Apply a pose dict to the skeleton (sk.reset() first). Returns sk. memo: see the module notes."""
    sk.reset()
    # 1. hips and every FK entry, parents before children (the skeleton order)
    for n in sk.order:
        e = pose.get(n)
        if not e:
            continue
        if any(k in e for k in ANAT_KEYS):
            sk.rot[n] = SK.anat_quat(e.get("flex", 0.0), e.get("side", 0.0), e.get("twist", 0.0), SK.side_sign(n))
        if "loc" in e:
            sk.fk()
            sk.set_loc(n, e["loc"])
        if "scale" in e:
            sk.scl[n] = Vector(e["scale"])
    sk.fk()
    # 2. arm IK (optional). "reach": [azimuth, elevation, extension] around the shoulder, in the frame of the
    #    parent of the upper arm (it turns with the chest): azimuth 0 = forward, +90 = out to the side, -90 = across
    #    the body, 180 = back; elevation +90 = up; extension = wrist distance / arm length. Interpolating these
    #    angles moves the hand on an arc around the shoulder (arcs principle) instead of a straight line.
    for side, (up, lo, hand) in ARM_CHAINS.items():
        e = pose.get("arm_" + side)
        if not e or up not in sk.rest:
            continue
        H = sk.head(up)
        sx = 1.0 if side == "L" else -1.0
        par = sk.parent[up]
        R_frame = (sk.pose[par].to_3x3() @ sk.rest[par].to_3x3().inverted()) if par else Matrix.Identity(3)
        L_arm = (sk.head(lo) - H).length + sk.length[lo]
        if "reach" in e:
            az, el, ext = e["reach"]
            az, el = az * C.D2R, el * C.D2R
            d = Vector((sx * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            T = H + R_frame @ d * (ext * L_arm)
        elif "target" in e:
            T = Vector(e["target"])
        else:
            rest_wrist = sk.rest[lo] @ Vector((0, sk.length[lo], 0))
            T = rest_wrist + Vector(e.get("offset", (0, 0, 0)))
        ev = Vector(e.get("elbow", (0.5, 0.45, -0.75)))  # out, back, down (left-side convention)
        pole = (H + T) * 0.5 + R_frame @ Vector((sx * ev.x, ev.y, ev.z)).normalized() * sk.length[up]
        sk.ik2(up, lo, T, pole, report, "arm_" + side)
        if hand in (pose or {}):
            h = pose[hand]
            sk.rot[hand] = SK.anat_quat(h.get("flex", 0), h.get("side", 0), h.get("twist", 0), SK.side_sign(hand))
            sk.fk()
    # 2b. aim a hand-held prop: {"Prop_Axe": {"aim": [x, y, z], "front": [x, y, z]}} = the prop's axis (grip ->
    #     head) and its front (blade edge / shield face), in armature space. The hand turns to make it so; the
    #     part of the turn that is a twist beyond the wrist limit goes to the forearm (like a twist bone).
    for n in sk.order:
        e = pose.get(n)
        if not has_aim(e):
            continue
        hand = sk.parent[n]
        fore = sk.parent[hand] if hand else None
        if hand is None:
            continue
        aim, front = prop_aim(sk, n, e)
        R_p = SK.frame(aim, front)
        R_rel = sk.rest_rel[n].to_3x3()
        R_h = R_p @ R_rel.inverted()
        # People turn the forearm (pronation / supination) so the wrist stays nearly straight: search the forearm
        # twist that points the prop best with the wrist as posed, then let the wrist take only the rest.
        flim = sk.meta.get(fore, {}).get("limits", {}).get("twist") if fore else None
        if fore and flim:
            ff, fs, ft0 = sk.get_anat(fore)
            hq = sk.rot[hand].copy()
            best, best_err = ft0, None
            prev = memo.get(n) if memo is not None else None
            cands = (range(int(flim[0]), int(flim[1]) + 1, 4) if prev is None
                     else _around(prev, flim[0], flim[1], ARM_TWIST_RATE))
            for tw in cands:
                sk.set_anat(fore, ff, fs, tw)
                sk.rot[hand] = hq
                sk.fk()
                R_now = sk.pose[hand].to_3x3() @ R_rel
                err = R_now.col[1].angle(aim, 3.14) + 0.35 * R_now.col[0].angle(R_p.col[0], 3.14)
                if best_err is None or err < best_err:
                    best, best_err = tw, err
            sk.set_anat(fore, ff, fs, best)
            if memo is not None:
                memo[n] = best
        sk.set_world_rot(hand, R_h)
    # 3. legs: IK with the foot flat unless told otherwise; "fk": 0..1 blends towards the FK angles of the
    #    UpperLeg / LowerLeg / Foot entries (animate it to hand a falling body over from IK to FK without a pop)
    for side, (up, lo, foot, _toes) in LEG_CHAINS.items():
        if up not in sk.rest or lo not in sk.rest:
            continue
        e = pose.get("leg_" + side, {})
        w = float(e.get("fk", 0.0)) if not isinstance(e.get("fk"), bool) else (1.0 if e["fk"] else 0.0)
        if w >= 0.999:
            continue
        chain = [b for b in (up, lo, foot) if b in sk.rest]
        fk_q = {b: sk.rot[b].copy() for b in chain}
        solve_leg(sk, side, e, report)
        if w > 1e-4:
            for b in chain:
                q = sk.rot[b]
                if q.dot(fk_q[b]) < 0:
                    q = -q
                sk.rot[b] = q.slerp(fk_q[b], w)
            sk.fk()
    return sk


def _limit_cost(sk, bones):
    """0 inside the limits, grows with the degrees outside them."""
    c = 0.0
    for b in bones:
        lim = sk.meta.get(b, {}).get("limits")
        if not lim:
            continue
        for k, v in zip(ANAT_KEYS, sk.get_anat(b)):
            if k in lim:
                lo, hi = lim[k]
                if v < lo:
                    c += (lo - v)
                elif v > hi:
                    c += (v - hi)
    return c


def _arm_scorer(sk, side, e, aim):
    """(score, forearm twist limits): score(swivel deg, forearm twist or None) -> (cost, twist, skeleton state) of the
    arm `side` reaching the goal `e` ("reach", "elbow") with its prop pointing along `aim` ({"aim", "front", "_bone"}),
    on the body as posed now (sk). Cost as solve_arm_goal: joint limits x10, bent wrist, twisted upper arm, twisted
    forearm, unnatural elbow (away from the "elbow" hint)."""
    up, lo, hand = ARM_CHAINS[side]
    sx = 1.0 if side == "L" else -1.0
    par = sk.parent[up]
    R_frame = (sk.pose[par].to_3x3() @ sk.rest[par].to_3x3().inverted()) if par else Matrix.Identity(3)
    H = sk.head(up)
    L1 = (sk.head(lo) - H).length
    L2 = sk.length[lo]
    az, el, ext = e["reach"]
    az_r, el_r = az * C.D2R, el * C.D2R
    d = Vector((sx * math.sin(az_r) * math.cos(el_r), -math.cos(az_r) * math.cos(el_r), math.sin(el_r)))
    T = H + R_frame @ d * (ext * (L1 + L2))
    u = (T - H).normalized()
    pref = R_frame @ Vector((sx * 0.45, 0.35, -0.8)).normalized()  # a relaxed elbow points down, a bit out and back
    if "elbow" in e:
        ev = Vector(e["elbow"])
        pref = R_frame @ Vector((sx * ev.x, ev.y, ev.z)).normalized()
    r1 = pref - u * pref.dot(u)
    if r1.length < 1e-6:
        r1 = u.orthogonal()
    r1.normalize()
    r2 = u.cross(r1)
    hand_fk = e.get("hand", {})
    q_hand = SK.anat_quat(hand_fk.get("flex", 0), hand_fk.get("side", 0), hand_fk.get("twist", 0), SK.side_sign(hand))
    flim = sk.meta.get(lo, {}).get("limits", {}).get("twist", (-90, 90))
    R_p = R_rel = None
    if aim is not None:
        R_p = SK.frame(aim["aim"], aim.get("front", (0, 0, 1)))
        R_rel = sk.rest_rel[aim["_bone"]].to_3x3()
    state0 = sk.copy_state()

    def score(psi_deg, tw):
        psi = psi_deg * C.D2R
        pole = H + u * (0.5 * (L1 + L2)) + (r1 * math.cos(psi) + r2 * math.sin(psi)) * L1
        sk.set_state(state0)
        sk.ik2(up, lo, T, pole)
        elbow_dir = (sk.head(lo) - H) - u * (sk.head(lo) - H).dot(u)
        nat = (1.0 - elbow_dir.normalized().dot(r1)) if elbow_dir.length > 1e-6 else 1.0
        ff, fs, ft0 = sk.get_anat(lo)
        tw = ft0 if (aim is None or tw is None) else tw
        sk.set_anat(lo, ff, fs, tw)
        if aim is not None:
            sk.set_world_rot(hand, R_p @ R_rel.inverted())
        else:
            sk.rot[hand] = q_hand
            sk.fk()
        hf, hs, _ = sk.get_anat(hand)
        ut = sk.get_anat(up)[2]
        cost = (10.0 * _limit_cost(sk, (up, lo, hand)) + (hf * hf + hs * hs) / 1600.0 + (ut / 60.0) ** 2 * 1.0
                + (tw / 90.0) ** 2 * 0.1 + 0.6 * nat)
        return cost, tw, sk.copy_state()
    return score, flim


def solve_arm_goal(sk, side, e, aim=None, report=None, memo=None):
    """Arm IK that respects the joints: the wrist goes to the reach target and a held prop points along `aim`.
    Searches the elbow swivel (rotation of the elbow around the shoulder-wrist line) and the forearm twist,
    keeping the one with no limit violation, the straightest wrist and the most natural elbow (down / out).
    Returns the anatomical FK angles of UpperArm / LowerArm / Hand so clips can interpolate them (arcs).
    memo (frames solved in order): the search stays within SWIVEL_RATE / ARM_TWIST_RATE of the solution of the frame
    before and pays for moving away from it; without a solution before it searches the whole grid, then finer round
    the best (a 12 / 10 deg grid solved on every frame shakes)."""
    up, lo, hand = ARM_CHAINS[side]
    score, flim = _arm_scorer(sk, side, e, aim)
    key = "arm_" + side
    prev = memo.get(key) if memo is not None else None

    def search(psis, twist_set, best):
        for psi_deg in psis:
            for tw in (twist_set(psi_deg) if aim is not None else [None]):
                cost, tw_, state = score(psi_deg, tw)
                if prev is not None:   # continuity: moving away from the frame before costs
                    cost += 0.3 * ((psi_deg - prev[0]) / SWIVEL_RATE) ** 2
                    if aim is not None:
                        cost += 0.3 * ((tw_ - prev[1]) / ARM_TWIST_RATE) ** 2
                if best is None or cost < best[0]:
                    best = (cost, psi_deg, tw_, state)
        return best

    if prev is None:
        best = search(range(-180, 180, 12), lambda _p: range(int(flim[0]), int(flim[1]) + 1, 10), None)
        if memo is not None:   # frames in order start from a fine solution, not from the grid
            p0, t0 = best[1], best[2]
            best = search(range(p0 - 12, p0 + 13, 2), lambda _p: _around(t0, flim[0], flim[1], 10.0, 20), best)
    else:
        best = search(range(int(round(prev[0])) - SWIVEL_RATE, int(round(prev[0])) + SWIVEL_RATE + 1, 2),
                      lambda _p: _around(prev[1], flim[0], flim[1], ARM_TWIST_RATE), None)
    if memo is not None:
        memo[key] = (best[1], best[2])
    sk.set_state(best[3])
    if report is not None and _limit_cost(sk, (up, lo, hand)) > 0.5:
        report.append(("ARM_LIMIT", "arm_" + side, round(_limit_cost(sk, (up, lo, hand)), 1)))
    out = {}
    for b in (up, lo, hand):
        f_, s_, t_ = sk.get_anat(b)
        out[b] = {"flex": round(f_, 2), "side": round(s_, 2), "twist": round(t_, 2)}
    return out


def solve_goals(sk, pose, report=None, memo=None):
    """Turn IK goals of a key pose ("arm_X" with "reach", "Prop_*" with "aim" / "aim_c") into FK angles.
    Clips call this once per key, then interpolate the FK angles (ik="key"): the hands travel on arcs round their
    joints and nothing pops between frames because the solver never picks a different solution mid-motion; but the
    head of a long prop cuts across between keys whenever the arm and the prop turn different ways (a straight chord,
    then a corner at the key). Clip(ik="frame") interpolates the goals instead and calls this on every frame, in order,
    with a memo (continuity: module notes). Legs stay IK (planted)."""
    goals = {k: v for k, v in pose.items() if k.startswith("arm_") and isinstance(v, dict) and "reach" in v}
    aims = {k: v for k, v in pose.items() if k.startswith("Prop_") and has_aim(v)}
    if not goals and not aims:
        return pose
    out = {k: v for k, v in pose.items() if k not in goals}
    apply(sk, {k: v for k, v in pose.items() if not k.startswith("arm_") and k not in aims}, report)
    for k, e in goals.items():
        side = k[-1]
        hand = ARM_CHAINS[side][2]
        aim = None
        for pn, pe in aims.items():
            if sk.parent.get(pn) == hand:
                if "aim" in pe:
                    aim = {"aim": pe["aim"], "front": pe.get("front", (0, 0, 1)), "_bone": pn}
                else:   # the body is posed: "aim_c" turns with the chest
                    R = arm_frame(sk, hand)
                    aim = {"aim": R @ Vector(pe["aim_c"]), "front": R @ Vector(pe.get("front_c", (0, 0, 1))),
                           "_bone": pn}
        fk = solve_arm_goal(sk, side, e, aim, report, memo)
        for b, ang in fk.items():
            out[b] = ang
        for pn in list(aims):
            if sk.parent.get(pn) == hand:
                out[pn] = {kk: vv for kk, vv in aims[pn].items() if kk not in AIM_KEYS}
                if not out[pn]:
                    del out[pn]
    return out


GRID_SWIVEL = 12   # deg: the grid the frames of a clip are scored on (solve_frames), as the per-key search
GRID_TWIST = 10
PATH_WEIGHT = 1.0  # cost of moving the swivel by SWIVEL_RATE (or the twist by ARM_TWIST_RATE) between two frames


def _goal_parts(sk, pose):
    """(arm goals {side: entry}, prop aims {side: aim dict}, body-only pose) of a pose with IK goals: the body is posed
    on sk (apply) so the aims given in the chest frame ("aim_c") can be turned into armature space."""
    goals = {k[-1]: v for k, v in pose.items() if k.startswith("arm_") and isinstance(v, dict) and "reach" in v}
    aims = {k: v for k, v in pose.items() if k.startswith("Prop_") and has_aim(v)}
    apply(sk, {k: v for k, v in pose.items() if not k.startswith("arm_") and k not in aims})
    out = {}
    for side in goals:
        hand = ARM_CHAINS[side][2]
        for pn, pe in aims.items():
            if sk.parent.get(pn) == hand:
                if "aim" in pe:
                    out[side] = {"aim": pe["aim"], "front": pe.get("front", (0, 0, 1)), "_bone": pn}
                else:
                    R = arm_frame(sk, hand)
                    out[side] = {"aim": R @ Vector(pe["aim_c"]), "front": R @ Vector(pe.get("front_c", (0, 0, 1))),
                                 "_bone": pn}
    return goals, out, aims


def solve_frames(sk, poses, report=None, loop=False):
    """The IK goals of a clip's frames (one pose per frame, in order: Clip ik="frame") turned into FK angles TOGETHER.
    For every arm, each frame's grid of elbow swivel x forearm twist is scored as solve_arm_goal scores one pose, and
    one path through the frames is picked (Viterbi) that minimises the scores plus PATH_WEIGHT x the squared moves
    between frames ((swivel / SWIVEL_RATE)^2 + (twist / ARM_TWIST_RATE)^2); each frame is then refined round that path,
    in order, near the frame before. Solved frame by frame instead (each near the one before, no look-ahead), a strike
    that swung the grip 130 deg in two frames left the arm behind on a poor branch: the wrist twisted 150 deg (limit
    60). loop: the last frame repeats the first (same goals) and takes its solution. Returns the poses as solve_goals."""
    import numpy as np
    n = len(poses)
    last = n - 1 if (loop and n > 1) else n
    sides = sorted({k[-1] for p in poses for k, v in p.items()
                    if k.startswith("arm_") and isinstance(v, dict) and "reach" in v})
    chosen = {s: [None] * n for s in sides}
    for s in sides:
        frames = [i for i in range(last) if isinstance(poses[i].get("arm_" + s), dict) and "reach" in poses[i]["arm_" + s]]
        if not frames:
            continue
        grid, costs = None, []
        for i in frames:
            goals, aims, _ = _goal_parts(sk, poses[i])
            score, flim = _arm_scorer(sk, s, goals[s], aims.get(s))
            if grid is None:
                tws = list(range(int(flim[0]), int(flim[1]) + 1, GRID_TWIST)) if aims.get(s) else [None]
                grid = [(p, t) for p in range(-180, 180, GRID_SWIVEL) for t in tws]
            costs.append(np.array([score(p, t)[0] for p, t in grid]))
        ps = np.array([p for p, _ in grid], dtype=float)
        ts = np.array([0.0 if t is None else t for _, t in grid])
        dp = (ps[:, None] - ps[None, :] + 180.0) % 360.0 - 180.0
        move = PATH_WEIGHT * ((dp / SWIVEL_RATE) ** 2 + ((ts[:, None] - ts[None, :]) / ARM_TWIST_RATE) ** 2)
        # the first and the last frame are pinned to the grid's best, which is the solution solve_goals gives a key:
        # a clip solved per frame then starts and ends on the arm of the clips solved per key (the idle: HUB_START /
        # END, and the blend of a state change, which interpolates the arm angles)
        pin0, pin1 = int(costs[0].argmin()), int(costs[-1].argmin())
        V = np.full(len(grid), np.inf)
        V[pin0] = costs[0][pin0]
        back = []
        for c in costs[1:]:
            M = V[:, None] + move
            back.append(M.argmin(0))
            V = M.min(0) + c
        k = pin1 if len(frames) > 1 else pin0
        path = [k]
        for b in reversed(back):
            k = int(b[k])
            path.append(k)
        path.reverse()
        prev = None
        for j, (i, k) in enumerate(zip(frames, path)):   # refine round the path, in order, near the frame before
            p0, t0 = grid[k]
            if j == 0 or j == len(frames) - 1:   # pinned (see above): exactly the per-key solution
                prev = (p0, 0.0 if t0 is None else t0)
                chosen[s][i] = (p0, t0)
                continue
            goals, aims, _ = _goal_parts(sk, poses[i])
            score, flim = _arm_scorer(sk, s, goals[s], aims.get(s))
            twist = (lambda _p: _around(t0, flim[0], flim[1], GRID_TWIST, 20)) if t0 is not None else (lambda _p: [None])
            best = None
            for pd in range(p0 - GRID_SWIVEL, p0 + GRID_SWIVEL + 1, 2):
                for tw in twist(pd):
                    cost, tw_, _ = score(pd, tw)
                    if prev is not None:
                        cost += PATH_WEIGHT * ((((pd - prev[0] + 180.0) % 360.0 - 180.0) / SWIVEL_RATE) ** 2
                                               + (((tw_ - prev[1]) / ARM_TWIST_RATE) ** 2 if t0 is not None else 0.0))
                    if best is None or cost < best[0]:
                        best = (cost, pd, tw_)
            prev = (best[1], best[2])
            chosen[s][i] = (best[1], best[2] if t0 is not None else None)
        if loop and n > 1:
            chosen[s][n - 1] = chosen[s][0]
    out = []
    for i, pose in enumerate(poses):
        goals, aims, props = _goal_parts(sk, pose)
        body = sk.copy_state()
        res = {k: v for k, v in pose.items() if not (k.startswith("arm_") and k[-1] in goals)}
        for s, e in goals.items():
            sk.set_state(body)
            score, _ = _arm_scorer(sk, s, e, aims.get(s))
            sol = chosen.get(s, [None] * n)[i]
            _, _, st = score(*sol) if sol is not None else score(0, None)
            sk.set_state(st)
            up, lo, hand = ARM_CHAINS[s]
            if report is not None and _limit_cost(sk, (up, lo, hand)) > 0.5:
                report.append(("ARM_LIMIT", "arm_" + s, round(_limit_cost(sk, (up, lo, hand)), 1)))
            for b in (up, lo, hand):
                f_, s_, t_ = sk.get_anat(b)
                res[b] = {"flex": round(f_, 2), "side": round(s_, 2), "twist": round(t_, 2)}
            for pn, pe in props.items():
                if sk.parent.get(pn) == hand:
                    rest_ = {kk: vv for kk, vv in pe.items() if kk not in AIM_KEYS}
                    if rest_:
                        res[pn] = rest_
                    else:
                        res.pop(pn, None)
        out.append(res)
    return out


def solve_leg(sk, side, e, report=None):
    up, lo, foot, toes = LEG_CHAINS[side]
    has_foot = foot in sk.rest
    ankle_rest = sk.rest[lo] @ Vector((0, sk.length[lo], 0))
    off = Vector(e.get("offset", (0, 0, 0)))
    yaw = e.get("yaw", 0.0) * C.D2R
    roll = e.get("roll", 0.0) * C.D2R
    Rz = Matrix.Rotation(yaw, 3, "Z")
    foot_rest3 = sk.rest[foot].to_3x3() if has_foot else Matrix.Identity(3)
    # foot orientation in the pose: rest orientation turned by yaw, then rolled about the foot's flex axis
    flex_axis = (Rz @ foot_rest3).col[0].normalized() if has_foot else Vector((1, 0, 0))
    Rroll = Matrix.Rotation(roll, 3, flex_axis)
    foot_R = Rroll @ Rz @ foot_rest3
    ankle = ankle_rest + off
    # pivot of the roll: -1 heel, 0 ankle, +1 toe (numeric so clips interpolate it; strings still accepted)
    pv = e.get("pivot", 0.0)
    pv = {"heel": -1.0, "ankle": 0.0, "toe": 1.0}.get(pv, pv) if isinstance(pv, str) else float(pv)
    if has_foot and roll != 0.0 and abs(pv) > 1e-4:
        L = sk.length[foot]
        sole = getattr(sk, "sole", {}).get(foot)
        if sole:
            # pivots on the real sole: the front-most and back-most of its lowest points (rest, world space)
            R0 = sk.rest[foot].to_3x3()
            world = [ankle_rest + R0 @ p for p in sole]
            fwd0 = (R0.col[1] * Vector((1, 1, 0))).normalized()
            toe_rest = max(world, key=lambda q: q.dot(fwd0))
            heel_rest = min(world, key=lambda q: q.dot(fwd0))
        else:
            toe_rest = sk.rest[foot] @ Vector((0, L, 0))
            heel_rest = ankle_rest + (ankle_rest - toe_rest) * 0.35
            heel_rest.z = min(heel_rest.z, toe_rest.z)
        piv_rest = ankle_rest.lerp(toe_rest, pv) if pv > 0 else ankle_rest.lerp(heel_rest, -pv)
        piv = Rz @ (piv_rest - ankle_rest) + ankle_rest + off
        ankle = piv + Rroll @ Rz @ (ankle_rest - piv_rest)
    # knee points along the foot direction (+ nudge)
    fwd = (foot_R.col[1] if has_foot else Vector((0, -1, 0))).copy()
    fwd.z = 0
    if fwd.length < 1e-6:
        fwd = Vector((0, -1, 0))
    fwd.normalize()
    H = sk.head(up)
    pole = (H + ankle) * 0.5 + fwd * (sk.length[up] + sk.length[lo]) + Vector(e.get("knee", (0, 0, 0)))
    sk.ik2(up, lo, ankle, pole, report, "leg_" + side)
    if has_foot:
        # "follow" 0..1: 0 = foot flat on the ground (world), 1 = foot hangs from the shin at its rest angle
        # (a lifted foot relaxes; keeping it flat under a folded knee over-bends the ankle)
        w = float(e.get("follow", 0.0))
        if w > 1e-4:
            q_flat = foot_R.to_quaternion()
            q_hang = (sk.pose[lo].to_3x3() @ sk.rest_rel[foot].to_3x3()).to_quaternion()
            if q_flat.dot(q_hang) < 0:
                q_hang = -q_hang
            foot_R = q_flat.slerp(q_hang, min(w, 1.0)).to_matrix()
        # ground clearance: a hanging foot under a folded knee points its toes into the floor (short legs do
        # this at 3-4 cm of lift); pitch it up around the ankle just enough to keep toes and heel above z = 0
        if w > 1e-4 or off.z > 0.002:
            A = sk.tail(lo)
            L = sk.length[foot]
            ax = foot_R.col[0].normalized()
            sole = getattr(sk, "sole", {}).get(foot)  # real sole points of the mesh, in the foot's rest frame
            if sole:
                R0 = sk.rest[foot].to_3x3()
                pts = [R0 @ p for p in sole]           # rest orientation, relative to the ankle
            def lowest(Rt):
                if sole:
                    Rd = Rt @ R0.inverted()
                    return min((A + Rd @ p).z for p in pts)
                return min((A + Rt.col[1] * L).z, (A - Rt.col[1] * (0.35 * L)).z)

            # only when the sole really goes into the floor; smallest pitch either way, 36 deg at most
            if lowest(foot_R) < -0.002:
                best = None
                for step in range(1, 13):
                    for sgn in (1.0, -1.0):
                        Rt = Matrix.Rotation(math.radians(3.0 * step * sgn), 3, ax) @ foot_R
                        lw = lowest(Rt)
                        if lw >= -0.002:
                            best = Rt
                            break
                        if best is None or lw > lowest(best):
                            best = Rt if best is None else best
                    if best is not None and lowest(best) >= -0.002:
                        break
                if best is not None and lowest(best) > lowest(foot_R):
                    foot_R = best
        sk.set_world_rot(foot, foot_R)
        if toes in sk.rest and "toes" in e:
            sk.set_anat(toes, e["toes"], 0, 0)
        # A flat foot under a knee that travels far forward over-bends the ankle. People lift the heel; that
        # helps long legs but makes SHORT legs worse (the ankle rises, the knee folds more, the shin tilts more:
        # measured on a chibi). So try a few heel lifts and keep the least bad one. Only when the pose did not
        # ask for its own roll.
        lim = sk.meta.get(foot, {}).get("limits", {}).get("flex")
        on_ground = off.z < 0.005 and float(e.get("follow", 0.0)) < 0.05
        if lim and on_ground and e.get("auto_heel", True) and not e.get("roll") and not e.get("_heel_pass"):
            flex = sk.get_anat(foot)[0]
            if flex > lim[1] - 2.0:
                best = (_limit_cost(sk, (up, lo, foot)), sk.copy_state())
                for r in (-6.0, -12.0, -18.0, -26.0):
                    e2 = dict(e)
                    e2.update({"roll": r, "pivot": "toe", "_heel_pass": True})
                    solve_leg(sk, side, e2, report)
                    c = _limit_cost(sk, (up, lo, foot))
                    if c < best[0] - 0.5:
                        best = (c, sk.copy_state())
                sk.set_state(best[1])


def limit_violations(sk, tol=1.0):
    """[(bone, axis, value, (lo, hi))] for every bone whose local rotation leaves its anatomical limits."""
    out = []
    for n in sk.order:
        lim = sk.meta.get(n, {}).get("limits")
        if not lim:
            continue
        vals = dict(zip(ANAT_KEYS, sk.get_anat(n)))
        for k in ANAT_KEYS:
            if k not in lim:
                continue
            lo, hi = lim[k]
            v = vals[k]
            if v < lo - tol or v > hi + tol:
                out.append((n, k, round(v, 1), (lo, hi)))
    return out


def merge(base, over):
    """Deep merge of two pose dicts (over wins)."""
    out = {}
    for k in set(base) | set(over):
        a, b = base.get(k), over.get(k)
        if isinstance(a, dict) and isinstance(b, dict):
            out[k] = merge(a, b)
        else:
            out[k] = b if b is not None else a
    return out


def mirror(pose):
    """Left <-> right mirrored pose (side/twist signs are handled by the mirrored bone frames)."""
    def swap(k):
        for a, b in (("_L", "_R"), ("_R", "_L")):
            if k.endswith(a):
                return k[: -len(a)] + b
        return k
    out = {}
    for k, v in pose.items():
        nk = swap(k)
        if isinstance(v, dict):
            v = dict(v)
            if "offset" in v:
                v["offset"] = [-v["offset"][0], v["offset"][1], v["offset"][2]]
            if "loc" in v:
                v["loc"] = [-v["loc"][0], v["loc"][1], v["loc"][2]]
            if nk in ("Hips", "Spine", "Chest", "UpperChest", "Neck", "Head") or not (k.endswith("_L") or k.endswith("_R")):
                for key in ("side", "twist", "yaw"):
                    if key in v:
                        v[key] = -v[key]
            elif "yaw" in v:
                v["yaw"] = -v["yaw"]
        out[nk] = v
    return out
