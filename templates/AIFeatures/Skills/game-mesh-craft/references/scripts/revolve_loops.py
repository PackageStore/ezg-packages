# -*- coding: utf-8 -*-
"""revolve_loops.py - build round held items (or any revolved prop) as ONE edge-loop mesh in Blender.

What it does: a revolved body of 16 (or 20) sides, all quads, with triangle fans only at the 2 poles.
  Every attached detail (band, ridge, step, raised block, crown prongs, inset panel, bulge) is a loop or
  extrusion of the body itself. Separate pieces only for parts with a visible gap (spike, tube, floating
  ring, a gem copied from a sample). Colour = UV at the centre of one atlas cell.
  rev(prof, cols, hfn, rfn)   body from a profile [(r, h), ...]; hfn/rfn offset rings (step_fn, sq_fn,
                              tri_fn, tilt_fn) for square steps, zig-zags, tilts
  check_fold(prof, hfn, S)    call BEFORE rev(): step amplitude must stay below ring spacing
  raise_panel, blocks, prongs, bulge, torus, spike, tube, copy_island
  verify(name, others)        islands, open edges, non-manifold, quad ratio, poles, self-intersection, gaps
  preview(...), wire(...)     Workbench colour render and wireframe render (Standard view transform)
Conventions: object origin = the wrist / grip point, item points along -Y; heights h >= 0 become y = -h.
Inputs: a material with a palette or atlas texture; PAL / cell() give UV positions (replace with yours).
Load:
    SRC = open(PATH, encoding="utf-8").read(); GL = {}; exec(SRC, GL); bpy.app.driver_namespace["GL"] = GL
Tool version: Blender 5.2.x (2026-11). Run headless (`--background`), never in a GUI Blender. Written by an AI agent from the artist's
  35 hand-made items, kept as a repo skill and used in 4+ later sessions. Comments are in Vietnamese.
Redacted: game name, file names and atlas file names removed; class renamed; logic unchanged.
"""

import bpy, bmesh, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

TAU = 2 * math.pi

# ---------------------------------------------------------------- màu / UV
# Example gradient atlas (36 columns x 6 rows): (column, row, position in row 0..1). Replace with your atlas.
def P(col, row, f):
    return ((col + 0.5) / 36.0, (row + f) / 6.0)

PAL = {
    'red': P(0, 0, 0.85), 'red_dk': P(0, 0, 0.15),
    'orange': P(12, 1, 0.12), 'orange_lt': P(12, 1, 0.8), 'orange_dk': P(8, 5, 0.15), 'fire': P(7, 5, 0.95),
    'yellow': P(10, 2, 0.95), 'gold': P(8, 2, 0.95), 'gold_dk': P(4, 2, 0.6), 'gold_lt': P(12, 1, 0.95),
    'teal': P(0, 4, 0.05), 'teal_md': P(9, 5, 0.3), 'teal_dk': P(15, 4, 0.05), 'cyan': P(0, 4, 0.15),
    'glow': P(18, 5, 0.85), 'white': P(18, 5, 0.05),
    'silver': P(17, 3, 0.1), 'steel': P(17, 3, 0.55), 'steel_dk': P(17, 3, 0.95), 'gray': P(1, 1, 0.5),
    'gray_dk': P(17, 0, 0.25), 'black': P(6, 0, 0.2),
}

def cell(col, row):
    """Centre of a cell (column, row from the bottom) of a 4x4 atlas (4096 px, 1024 px cells)."""
    return ((col + 0.5) / 4.0, (row + 0.5) / 4.0)


def uv_of(c):
    return PAL[c] if isinstance(c, str) else c

# ---------------------------------------------------------------- lõi dựng
class RevolveMesh:
    """Một lưới đang dựng. Mọi hàm ghi vào self.bm; gọi finish() để ra object."""

    def __init__(self, sides=16):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.S = sides

    @classmethod
    def from_object(cls, name):
        """Open an existing mesh to add detail. Never touch an object in Edit Mode."""
        o = bpy.data.objects[name]
        if o.mode != 'OBJECT':
            raise RuntimeError(f"{name} đang ở {o.mode} — người dùng đang sửa, dừng lại và hỏi.")
        g = cls.__new__(cls)
        g.bm = bmesh.new(); g.bm.from_mesh(o.data)
        g.uv = g.bm.loops.layers.uv.active or g.bm.loops.layers.uv.new('UVMap')
        g.S = 16
        return g

    # --- mặt
    def face(self, verts, col):
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return None
        self.setc(f, col); f.smooth = True
        return f

    def setc(self, f, col):
        u = uv_of(col)
        for l in f.loops:
            l[self.uv].uv = u

    # --- thân tròn xoay
    def rev(self, prof, cols, hfn=None, rfn=None, phase=None):
        """
        prof: [(r, h), ...] từ cổ tay (h=0) lên đỉnh. r == 0 ở đầu/cuối = điểm cực (quạt tam giác).
        cols: màu cho ĐOẠN giữa vòng i và i+1 (list dài len(prof)-1, phần tử = tên màu / uv / hàm(i,j)).
        hfn(i,j) / rfn(i,j): lệch cao độ / nhân bán kính cho đỉnh j của vòng i → bậc vuông, zíc-zắc, nghiêng.
        Trả về (rings, faces): rings[i][j] đỉnh, faces[i][j] mặt giữa vòng i và i+1 ở cột j.
        """
        S = self.S
        rings = []
        for i, (r, h) in enumerate(prof):
            if r <= 1e-7:
                rings.append([self.bm.verts.new((0, -h, 0))]); continue
            ph = phase(i) if phase else 0.0
            ring = []
            for j in range(S):
                a = TAU * j / S + ph
                rr = r * (rfn(i, j) if rfn else 1.0)
                hh = h + (hfn(i, j) if hfn else 0.0)
                ring.append(self.bm.verts.new((math.cos(a) * rr, -hh, math.sin(a) * rr)))
            rings.append(ring)
        faces = []
        for i in range(len(rings) - 1):
            A, B = rings[i], rings[i + 1]
            c = cols[i] if i < len(cols) else cols[-1]
            row = []
            for j in range(S):
                cc = c(i, j) if callable(c) else c
                j2 = (j + 1) % S
                if len(A) == 1:   f = self.face([A[0], B[j2], B[j]], cc)
                elif len(B) == 1: f = self.face([A[j], A[j2], B[0]], cc)
                else:             f = self.face([A[j], A[j2], B[j2], B[j]], cc)
                row.append(f)
            faces.append(row)
        return rings, faces

    # --- chi tiết trên loop của thân
    def faces_at(self, faces, rows, cols):
        return [faces[i][j % self.S] for i in rows for j in cols if faces[i][j % self.S] is not None and faces[i][j % self.S].is_valid]

    def raise_panel(self, sel, inset=0.005, depth=0.006, col=None, rim_col=None):
        """Tấm nổi (depth>0) hoặc lõm (depth<0) trên một mảng mặt của thân — inset region, vẫn liền lưới."""
        r = bmesh.ops.inset_region(self.bm, faces=sel, thickness=inset, depth=depth, use_even_offset=True)
        if rim_col:
            for f in r['faces']: self.setc(f, rim_col)
        if col:
            for f in sel: self.setc(f, col)
        return sel, r['faces']

    def blocks(self, row_faces, cols, out=0.014, col=None):
        """Khối hộp nổi quanh một vòng (kiểu cổ tay găng cũ): đùn từng mặt của loop ra ngoài theo hướng bán kính."""
        sel = [row_faces[j % self.S] for j in cols]
        res = bmesh.ops.extrude_discrete_faces(self.bm, faces=sel)
        for f in res['faces']:
            c = f.calc_center_median(); n = Vector((c.x, 0, c.z)).normalized()
            for v in f.verts: v.co += n * out
            if col: self.setc(f, col)
        return res['faces']

    def prongs(self, row_faces, cols, height, taper=0.7, col='gold'):
        """
        Chấu / răng vương miện mọc từ loop vành: đùn mặt lên trên và thu nhỏ đầu.
        Hàng mặt phải NẰM NGANG hướng lên (mặt trên của vành / bậc: vòng dưới rộng hơn vòng trên, cao độ gần bằng).
        Đùn một mặt ĐỨNG lên trên là đùn trong chính mặt phẳng của nó → thành bên chéo nhau, thân tự cắt.
        """
        sel = [row_faces[j % self.S] for j in cols]
        self.bm.normal_update()
        for f in sel:
            if f.normal.y > -0.5:
                raise ValueError("prongs(): hàng mặt này không nằm ngang hướng lên — chọn hàng giữa vòng rộng và vòng hẹp cùng cao độ (vành/bậc)")
        res = bmesh.ops.extrude_discrete_faces(self.bm, faces=sel)
        for f in res['faces']:
            c = f.calc_center_median()
            for v in f.verts: v.co = c + (v.co - c) * taper + Vector((0, -height, 0))
            self.setc(f, col)
        return res['faces']

    def bulge(self, a_deg, hc, amp, sa_deg=30, sh=0.06, hmin=0.0, hmax=9.0):
        """Chỗ phồng (ngón cái, bướu) đẩy từ chính bề mặt thân — không thêm đỉnh."""
        a0 = math.radians(a_deg); sa = math.radians(sa_deg)
        for v in self.bm.verts:
            h = -v.co.y
            if h < hmin or h > hmax: continue
            r = math.hypot(v.co.x, v.co.z)
            if r < 1e-6: continue
            da = (math.atan2(v.co.z, v.co.x) - a0 + math.pi) % TAU - math.pi
            q = (da / sa) ** 2 + ((h - hc) / sh) ** 2
            if q >= 1: continue
            k = (r + amp * (1 - q) ** 0.6) / r
            v.co.x *= k; v.co.z *= k

    # --- mảnh rời (chỉ khi thật sự là bộ phận rời)
    def torus(self, R, r, h, col, sides=None, seg=6, M=None):
        """Vòng rời (vòng hào quang, vòng quấn) — để KHE với thân, kiểm bằng verify(gap)."""
        sides = sides or self.S; M = M or Matrix.Identity(4)
        grid = [[self.bm.verts.new(M @ Vector((math.cos(TAU * i / sides) * (R + r * math.cos(TAU * j / seg)),
                                               -h + r * math.sin(TAU * j / seg),
                                               math.sin(TAU * i / sides) * (R + r * math.cos(TAU * j / seg)))))
                 for j in range(seg)] for i in range(sides)]
        for i in range(sides):
            for j in range(seg):
                self.face([grid[i][j], grid[(i + 1) % sides][j], grid[(i + 1) % sides][(j + 1) % seg], grid[i][(j + 1) % seg]], col)

    def spike(self, base, direction, r, L, col, sides=5):
        """Gai chóp 5 cạnh như găng cũ (5 tam giác + đáy) — mảnh rời cắm vào thân."""
        base = Vector(base); d = Vector(direction).normalized()
        q = Vector((0, -1, 0)).rotation_difference(d)
        M = Matrix.Translation(base) @ q.to_matrix().to_4x4()
        ring = [self.bm.verts.new(M @ Vector((math.cos(TAU * k / sides) * r, 0, math.sin(TAU * k / sides) * r))) for k in range(sides)]
        tip = self.bm.verts.new(M @ Vector((0, -L, 0)))
        for k in range(sides): self.face([ring[k], ring[(k + 1) % sides], tip], col)
        self.face(list(reversed(ring)), col)

    def tube(self, pts, r, col, sides=8):
        """Ống đi theo chuỗi điểm (ăng-ten, cánh tay) — MỘT ống liền, tiết diện quét dọc đường."""
        T = [(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(len(pts))]
        N = T[0].cross(Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))).normalized()
        rings = []
        for i, p in enumerate(pts):
            t = T[i]; N = (N - t * N.dot(t)).normalized(); B = t.cross(N)
            rings.append([self.bm.verts.new(p + (N * math.cos(TAU * k / sides) + B * math.sin(TAU * k / sides)) * r) for k in range(sides)])
        for i in range(len(rings) - 1):
            A, Bv = rings[i], rings[i + 1]
            for k in range(sides): self.face([A[k], A[(k + 1) % sides], Bv[(k + 1) % sides], Bv[k]], col)
        self.face(list(reversed(rings[0])), col); self.face(rings[-1], col)
        return rings

    def copy_island(self, src_name, n_faces, center, direction, scale=1.0, recolor=None):
        """Copy one island (for example a 50-face gem) from another object, place it at center facing direction."""
        sb = bmesh.new(); sb.from_mesh(bpy.data.objects[src_name].data); suv = sb.loops.layers.uv.active
        isl = _islands(sb); src = [fs for fs in isl if len(fs) == n_faces]
        if not src: raise ValueError(f"{src_name} không có mảnh {n_faces} mặt")
        fs = src[0]; vs = list({v for f in fs for v in f.verts})
        c = sum((v.co for v in vs), Vector()) / len(vs)
        fwd_src = Vector((c.x, 0, c.z)).normalized()
        Bs = _basis(fwd_src); Bd = _basis(Vector(direction))
        idx = {v: i for i, v in enumerate(vs)}
        nv = [self.bm.verts.new(Vector(center) + Bd @ ((Bs.inverted() @ (v.co - c)) * scale)) for v in vs]
        for f in fs:
            nf = self.bm.faces.new([nv[idx[v]] for v in f.verts]); nf.smooth = True
            for l, sl in zip(nf.loops, f.loops):
                u = sl[suv].uv.copy()
                if recolor:
                    for old, new in recolor:
                        if (u - Vector(uv_of(old))).length < 0.01: u = Vector(uv_of(new))
                l[self.uv].uv = u
        sb.free()

    # --- ra object
    def finish(self, name, collection, material='color', smooth_angle=40, keep_transform=True):
        o = bpy.data.objects.get(name)
        if o is not None and o.mode != 'OBJECT':
            raise RuntimeError(f"{name} đang ở {o.mode} — người dùng đang sửa, dừng lại và hỏi.")
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-6)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me); self.bm.free()
        for p in me.polygons: p.use_smooth = True
        try: me.set_sharp_from_angle(angle=math.radians(smooth_angle))
        except Exception: pass
        me.materials.append(bpy.data.materials.get(material) or bpy.data.materials.new(material))
        coll = bpy.data.collections.get(collection)
        if coll is None:
            coll = bpy.data.collections.new(collection); bpy.context.scene.collection.children.link(coll)
        if o is None:
            o = bpy.data.objects.new(name, me); coll.objects.link(o)
        else:
            old = o.data; o.data = me
            if old.users == 0: bpy.data.meshes.remove(old)
        return o

# ---------------------------------------------------------------- hàm lệch vòng (hfn)
def step_fn(rows, amt, c0, c1):
    """Bậc vuông: các cột c0..c1 của các vòng `rows` nâng lên amt (viền vàng nhô ở mặt trước)."""
    rows = set(rows)
    return lambda i, j: (amt if (i in rows and c0 <= j <= c1) else 0.0)

def sq_fn(rows, amt, period=8, shift=0):
    """Răng vuông đều quanh vòng (zíc-zắc vuông): nửa chu kỳ lên, nửa chu kỳ xuống."""
    rows = set(rows); h = period // 2
    return lambda i, j: ((amt if ((j + shift) // h) % 2 == 0 else -amt) if i in rows else 0.0)

def tri_fn(rows, amt, flip=False):
    """Zíc-zắc tam giác chu kỳ 4 cột."""
    rows = set(rows); s = -1 if flip else 1
    return lambda i, j: (s * amt * (abs((j % 4) - 2) - 1) if i in rows else 0.0)

def tilt_fn(rows, amt, phase=0.0, S=16):
    """Nghiêng cả vòng (vòng quấn lệch)."""
    rows = set(rows)
    return lambda i, j: (amt * math.cos(TAU * j / S + phase) if i in rows else 0.0)

def combine(*fs):
    return lambda i, j: sum(f(i, j) for f in fs)

def check_fold(prof, hfn, S):
    """Mọi cột, vòng sau phải cao hơn vòng trước quanh chỗ có lệch — không thì lưới gập/thủng. Gọi TRƯỚC rev()."""
    for j in range(S):
        for i in range(2, len(prof) - 1):
            if hfn(i, j) != 0 or hfn(i - 1, j) != 0:
                if prof[i][1] + hfn(i, j) <= prof[i - 1][1] + hfn(i - 1, j):
                    raise ValueError(f"gập lưới ở cột {j}, vòng {i}: giãn cao độ hoặc giảm biên độ")

def ang_cols(a_deg, width_deg, S=16):
    """Các cột j nằm trong cung width_deg quanh góc a_deg (0° = +X, 90° = +Z)."""
    c = a_deg / 360 * S; w = width_deg / 360 * S / 2
    return [j for j in range(S) if abs(((j + 0.5) - c + S / 2) % S - S / 2) <= w]

def radial(a, r, h):
    return Vector((math.cos(a) * r, -h, math.sin(a) * r))

# ---------------------------------------------------------------- kiểm tra
def _islands(bm):
    bm.faces.ensure_lookup_table(); seen = set(); out = []
    for f in bm.faces:
        if f.index in seen: continue
        st = [f]; cur = []; seen.add(f.index)
        while st:
            x = st.pop(); cur.append(x)
            for e in x.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); st.append(g)
        out.append(cur)
    return sorted(out, key=len, reverse=True)

def _basis(f):
    f = f.normalized(); up = Vector((0, -1, 0)); r = up.cross(f).normalized(); u2 = f.cross(r)
    return Matrix((f, u2, r)).transposed()

def verify(name, others=(), self_intersect=True):
    """
    Soát lưới như người dùng soát: đảo, cạnh hở, cạnh lỗi, tỉ lệ quad, cực, tự cắt trong thân,
    khe tới object khác (vòng hào quang, vương miện đã tách). Trả dict + in ra.
    """
    o = bpy.data.objects[name]
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    isl = _islands(bm); main = isl[0]
    rep = {
        'tris': sum(len(f.verts) - 2 for f in bm.faces),
        'islands': [len(x) for x in isl[:8]],
        'boundary': sum(e.is_boundary for e in bm.edges),
        'nonmanifold': sum((not e.is_manifold) and not e.is_boundary for e in bm.edges),
        'quads_body': sum(1 for f in main if len(f.verts) == 4),
        'tris_body': sum(1 for f in main if len(f.verts) == 3),
        'ngons_body': sum(1 for f in main if len(f.verts) > 4),
        'poles': sum(1 for v in {v for f in main for v in f.verts} if len(v.link_edges) >= 6),
        'height': round(max(-v.co.y for v in bm.verts), 3),
        'width': round(max(v.co.x for v in bm.verts) - min(v.co.x for v in bm.verts), 3),
    }
    if self_intersect:
        sub = bmesh.new(); vm = {}
        for f in main:
            vs = [vm.setdefault(v, sub.verts.new(v.co)) for v in f.verts]
            try: sub.faces.new(vs)
            except ValueError: pass
        sub.faces.ensure_lookup_table(); t = BVHTree.FromBMesh(sub)
        rep['self_intersect'] = sum(1 for a, b in t.overlap(t) if a != b and not (set(sub.faces[a].verts) & set(sub.faces[b].verts))) // 2
        sub.free()
    gaps = {}
    for on in others:
        ob = bpy.data.objects[on]; hb = bmesh.new(); hb.from_mesh(ob.data)
        hb.transform(o.matrix_world.inverted() @ ob.matrix_world); th = BVHTree.FromBMesh(hb)
        gaps[on] = round(min(th.find_nearest(v.co)[3] for v in bm.verts), 4); hb.free()
    rep['gap_to'] = gaps
    bm.free()
    print(name, rep)
    return rep

def neighbours(name, radius=0.3):
    """Object nào đang đứng cùng chỗ (người dùng hay tách vương miện/vòng/sao ra object riêng cạnh thân)."""
    o = bpy.data.objects[name]
    return [x.name for x in bpy.context.scene.objects
            if x.type == 'MESH' and x is not o and (x.location - o.location).length < radius]

# ---------------------------------------------------------------- xem nhanh
def preview(names, path, spacing=0.45, res=(1400, 500), view=(-20, 10), rot=(-90, 0, 0), light='STUDIO'):
    """Render Workbench (màu texture, view transform Standard) để so với concept. rot=(-90,0,0) = dựng đứng."""
    import os
    sc = bpy.data.scenes.new('__preview'); objs = []
    for i, n in enumerate(names):
        src = bpy.data.objects[n]; ob = src.copy(); sc.collection.objects.link(ob)
        ob.rotation_mode = 'XYZ'; ob.rotation_euler = [math.radians(a) for a in rot]
        ob.location = (i * spacing, 0, 0); objs.append(ob)
    sc.view_layers[0].update()
    pts = [ob.matrix_world @ Vector(b) for ob in objs for b in ob.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = (mn + mx) / 2; yaw, pitch = view
    cd = bpy.data.cameras.new('__c'); cd.type = 'ORTHO'
    cd.ortho_scale = max(mx.x - mn.x, (mx.z - mn.z) * res[0] / res[1]) * 1.15
    cam = bpy.data.objects.new('__c', cd); sc.collection.objects.link(cam)
    d = Vector((math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)),
                -math.cos(math.radians(yaw)) * math.cos(math.radians(pitch)), math.sin(math.radians(pitch))))
    cam.location = ctr + d * 10; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); sc.camera = cam
    sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = light
    sc.display.shading.color_type = 'TEXTURE'; sc.display.shading.show_cavity = (light != 'FLAT')
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path; sc.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True, scene=sc.name)
    for ob in objs: bpy.data.objects.remove(ob)
    bpy.data.objects.remove(cam); bpy.data.cameras.remove(cd); bpy.data.scenes.remove(sc)
    return path

def wire(names, path, spacing=0.45, res=(1400, 500), view=(25, 15), rot=(-90, 0, 0)):
    """Render wireframe đè lên khối xám — để soát topology như người dùng soát."""
    sc = bpy.data.scenes.new('__preview'); objs = []
    for i, n in enumerate(names):
        src = bpy.data.objects[n]
        for k in range(2):
            ob = src.copy(); ob.data = src.data; sc.collection.objects.link(ob); ob.modifiers.clear()
            ob.rotation_mode = 'XYZ'; ob.rotation_euler = [math.radians(a) for a in rot]; ob.location = (i * spacing, 0, 0)
            if k == 1:
                m = ob.modifiers.new('w', 'WIREFRAME'); m.thickness = 0.0016; m.use_replace = True; m.use_even_offset = True
                ob.color = (0.05, 0.05, 0.05, 1)
            else:
                ob.color = (0.85, 0.85, 0.85, 1)
            objs.append(ob)
    sc.view_layers[0].update()
    pts = [ob.matrix_world @ Vector(b) for ob in objs for b in ob.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = (mn + mx) / 2; yaw, pitch = view
    cd = bpy.data.cameras.new('__c'); cd.type = 'ORTHO'
    cd.ortho_scale = max(mx.x - mn.x, (mx.z - mn.z) * res[0] / res[1]) * 1.12
    cam = bpy.data.objects.new('__c', cd); sc.collection.objects.link(cam)
    d = Vector((math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)),
                -math.cos(math.radians(yaw)) * math.cos(math.radians(pitch)), math.sin(math.radians(pitch))))
    cam.location = ctr + d * 10; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); sc.camera = cam
    sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'OBJECT'
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path; sc.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True, scene=sc.name)
    for ob in objs: bpy.data.objects.remove(ob)
    bpy.data.objects.remove(cam); bpy.data.cameras.remove(cd); bpy.data.scenes.remove(sc)
    return path

# ---------------------------------------------------------------- ví dụ: một găng A kiểu "cổ tay + thân trứng + vòm"
def example_A(name='_skill_example', collection='_skill_test'):
    g = RevolveMesh(16)
    prof = [(0, 0), (0.09, 0), (0.095, 0.006), (0.095, 0.022), (0.09, 0.026),      # đáy + viền cổ tay (2 vòng sát nhau = gờ sắc)
            (0.092, 0.05), (0.088, 0.054), (0.084, 0.07),                            # đai cổ tay
            (0.106, 0.1), (0.13, 0.14), (0.136, 0.2), (0.126, 0.25), (0.1, 0.285),   # thân trứng
            (0.096, 0.288), (0.096, 0.296), (0.08, 0.3),                             # bậc đỡ vòm
            (0.07, 0.31), (0.05, 0.325), (0.025, 0.336), (0, 0.34)]                 # vòm + cực đỉnh
    cols = ['steel_dk'] * 4 + ['white', 'white', 'steel_dk'] + ['teal'] * 5 + ['teal_dk', 'teal_dk', 'teal'] + ['glow'] * 4
    z = 5
    hfn = sq_fn([z, z + 1], 0.004, period=4)
    check_fold(prof, hfn, g.S)
    rings, faces = g.rev(prof, cols, hfn=hfn)
    g.blocks(faces[4], range(0, 16, 4), out=0.012)                       # khối nổi quanh đai cổ tay (hàng KHÁC hàng có hfn)
    g.raise_panel(g.faces_at(faces, [9], range(1, 5)), inset=0.006, depth=0.006, rim_col='gold', col='silver')
    g.prongs(faces[14], [0, 4, 8, 12], 0.05, taper=0.7, col='gold')     # chấu từ mặt NGANG của bậc (vòng 14 rộng → 15 hẹp)
    g.bulge(200, 0.17, 0.02, sa_deg=40, sh=0.07, hmin=0.1, hmax=0.26)   # ngón cái (xa tấm nổi)
    o = g.finish(name, collection)
    return o
