# ai_texture.py
# What it does: UV-guided texture painting with an image generator, in two Blender passes.
#   guide: draws the current (code-painted) texture only inside the UV islands on a flat grey
#          background -> uv_guide.png, plus uv_mask.png and uv_guide_info.txt (UV coverage).
#   (between the passes, outside this script) give uv_guide.png as the reference image to an image
#          generator: one image per call, 1:1, 1K; save the result as ai.png.
#   apply: cuts the generated image back by the UV islands, locks the large colour areas to the guide
#          colours (lock 0 = keep AI colours; 1 = force guide colours and keep only AI detail), keeps the
#          old alpha, bleeds edges outward by <pad> px, overwrites the mesh texture (the old one is
#          kept as *_code.png), saves the .blend and writes a quick preview.
# Inputs:  blender -b --factory-startup SM_X.blend --python ai_texture.py -- guide <out_dir> [size=1024]
#          blender -b --factory-startup SM_X.blend --python ai_texture.py -- apply <ai.png> <out_dir> [lock=0.45] [pad=6]
# Outputs: see above; ai_preview.png = two 3/4 views + the texture.
# Tool:    Blender 5.2 LTS headless + numpy; any image generator that takes a reference image.
# Origin:  an artist-built tool, redacted; comments translated to English.
#          (game_mesh, tex_node, img_np, coverage, box, save_png, dilate) are reusable on their own.
import bpy, sys, os, math
import numpy as np


def game_mesh():
    ms = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("SM_")] or \
         [o for o in bpy.data.objects if o.type == "MESH"]
    if not ms: raise SystemExit("no mesh found")
    return max(ms, key=lambda o: len(o.data.polygons))


def tex_node(o):
    for m in o.data.materials:
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and "BaseColor" in n.image.name: return m, n
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image: return m, n
    return None, None


def img_np(im, size):
    """Blender image -> array (size, size, 4); row 0 = bottom of the image (v = 0)."""
    if im.size[0] != size or im.size[1] != size: im = im.copy(); im.scale(size, size)
    a = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(a)
    return a.reshape(size, size, 4)


def coverage(me, size):
    """Mask of the pixels inside UV islands (rasterise the UV triangles)."""
    cov = np.zeros((size, size), bool); uv = me.uv_layers.active.data; me.calc_loop_triangles()
    for t in me.loop_triangles:
        q = [(uv[l].uv.x * size, uv[l].uv.y * size) for l in t.loops]
        (x0, y0), (x1, y1), (x2, y2) = q
        xa, xb = int(max(0, math.floor(min(x0, x1, x2)))), int(min(size - 1, math.ceil(max(x0, x1, x2))))
        ya, yb = int(max(0, math.floor(min(y0, y1, y2)))), int(min(size - 1, math.ceil(max(y0, y1, y2))))
        d = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if xb < xa or yb < ya or abs(d) < 1e-12: continue
        X, Y = np.meshgrid(np.arange(xa, xb + 1) + 0.5, np.arange(ya, yb + 1) + 0.5)
        a = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / d; b = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / d
        m = (a >= -0.02) & (b >= -0.02) & (1 - a - b >= -0.02)
        cov[ya:yb + 1, xa:xb + 1] |= m
    return cov


def box(a, r):
    """Separable box blur (cumsum); a: HxW or HxWxC."""
    for ax in (0, 1):
        c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge"), axis=ax)
        n = a.shape[ax]
        a = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax) - np.take(c, np.arange(0, n), axis=ax)) / (2 * r + 1)
    return a


def mbox(a, cov, r):
    """Blur only inside the UV islands (normalised convolution), so background colour does not bleed in."""
    w = box(cov.astype(np.float32), r) + 1e-4
    return box(a * (cov[..., None] if a.ndim == 3 else cov), r) / (w[..., None] if a.ndim == 3 else w)


def save_png(arr, path, alpha=True):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(os.path.basename(path), w, h, alpha=alpha)
    im.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).ravel())
    im.filepath_raw = path; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)


def dilate(img, cov, pad):
    H, W = cov.shape                                       # pad with 0 so np.roll does not wrap top <-> bottom
    img = np.pad(img, ((pad, pad), (pad, pad), (0, 0))); cov = np.pad(cov, pad)
    cov = cov.copy()
    for _ in range(pad):
        empty = ~cov
        if not empty.any(): break
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.roll(img, (dy, dx), (0, 1)); sc = np.roll(cov, (dy, dx), (0, 1)); f = empty & sc
            img[f] = sh[f]; cov |= f; empty = ~cov
    return img[pad:pad + H, pad:pad + W], cov[pad:pad + H, pad:pad + W]


def main():
    A = sys.argv[sys.argv.index("--") + 1:]; MODE = A[0]
    o = game_mesh(); me = o.data
    M, N = tex_node(o)
    if N is None: raise SystemExit("mesh has no texture yet - export the game mesh first")
    TEX = N.image.size[0]

    if MODE == "guide":
        out = A[1]; S = int(A[2]) if len(A) > 2 else 1024; os.makedirs(out, exist_ok=True)
        base = img_np(N.image, S); cov = coverage(me, S)
        g = np.empty((S, S, 4), np.float32); g[:] = (0.5, 0.5, 0.5, 1.0)       # flat grey = area the AI must not paint
        g[cov, :3] = base[cov, :3]
        save_png(g, os.path.join(out, "uv_guide.png"))
        mk = np.zeros((S, S, 4), np.float32); mk[..., 3] = 1; mk[cov, :3] = 1
        save_png(mk, os.path.join(out, "uv_mask.png"))
        with open(os.path.join(out, "uv_guide_info.txt"), "w", encoding="utf-8") as f:
            f.write("mesh=%s tex=%d guide=%d uv_coverage=%.1f%%\n" % (o.name, TEX, S, 100 * cov.mean()))
        print("GUIDE", out, "tex", TEX, "coverage %.1f%%" % (100 * cov.mean()))

    elif MODE == "apply":
        ai_path, out = A[1], A[2]; lock = float(A[3]) if len(A) > 3 else 0.45; pad = int(A[4]) if len(A) > 4 else 6
        os.makedirs(out, exist_ok=True); S = TEX
        ai = img_np(bpy.data.images.load(os.path.abspath(ai_path)), S)
        rel = N.image.filepath; src = bpy.path.abspath(rel); bak = src[:-4] + "_code.png"
        old = img_np(bpy.data.images.load(bak), S) if os.path.exists(bak) else img_np(N.image, S)   # always lock to the original code texture
        cov = coverage(me, S)
        res = ai.copy()
        if lock > 0:                                                           # lock large colour areas to the guide colours
            r = max(2, S // 64)
            ratio = np.clip((mbox(old[..., :3], cov, r) + 0.02) / (mbox(ai[..., :3], cov, r) + 0.02), 0.25, 4.0)
            res[..., :3] = np.clip(ai[..., :3] * ratio ** lock, 0, 1)
        has_a = old[..., 3].min() < 0.99
        res[..., 3] = old[..., 3] if has_a else 1.0
        res[~cov] = 0; res, c2 = dilate(res, cov, pad)
        if not has_a: res[..., 3] = 1.0
        if not os.path.exists(bak):
            import shutil; shutil.copyfile(src, bak)
        N.image.pixels.foreach_set(res.ravel()); N.image.filepath_raw = src; N.image.file_format = "PNG"; N.image.save()
        N.image.filepath = rel                                   # keep the relative path for the engine import
        bpy.ops.wm.save_mainfile()
        # ---- quick preview: Workbench with texture colour, two 3/4 views (front and back) + the texture
        from mathutils import Vector
        sc = bpy.context.scene; sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"
        sc.display.shading.color_type = "TEXTURE"; sc.render.resolution_x = sc.render.resolution_y = 512
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; ctr = sum(bb, Vector()) / 8
        rad = max((v - ctr).length for v in bb)
        cam = bpy.data.objects.new("cam_ai", bpy.data.cameras.new("cam_ai")); sc.collection.objects.link(cam); sc.camera = cam
        shots = []
        for i, d in enumerate((Vector((-0.6, -1, 0.45)), Vector((0.7, 1, 0.5)))):
            cam.location = ctr + d.normalized() * rad * 3.2
            cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
            p = os.path.join(out, "_ai_prev%d.png" % i); sc.render.filepath = p; bpy.ops.render.render(write_still=True); shots.append(p)
        ims = [img_np(bpy.data.images.load(p), 512) for p in shots]
        save_png(np.concatenate(ims + [img_np(N.image, 512)], 1), os.path.join(out, "ai_preview.png"))
        for p in shots: os.remove(p)
        print("APPLY ok lock=%.2f -> %s ; preview %s" % (lock, src, os.path.join(out, "ai_preview.png")))


if __name__ == "__main__":
    main()
