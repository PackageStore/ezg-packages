"""uv_cell_snap.py - snap faces whose UVs span more than one palette cell back into one cell.

What it does: for each selected mesh, finds faces whose UV spread is over 1e-4 (UV units), picks the
  palette colour that the face's good neighbours use (ties broken by how many of the face's corners
  already sit on that colour), and moves the whole face to a UV point already used by a good face of
  that colour. Prints the fixed count and ties. Pass "save" after "--" to save the file.
Scan first: faces with max(du, dv) > 2/2048 on a 2048 palette are stripe risks.
Inputs: selected mesh objects whose first material has one image texture node (the palette).
Run headless: blender -b file.blend --python uv_cell_snap.py -- save
Tool version: Blender 5.2.3 LTS, 2026-11-16. The artist's temp script, used on 4 props with
  before/after renders. Redacted: the hard-coded object names were replaced by the current selection
  (this one change was not re-run).
"""
import bpy, bmesh, collections, sys
SAVE = "save" in sys.argv
img=None
for name in [o.name for o in bpy.context.selected_objects if o.type == "MESH"]:
    o=bpy.data.objects[name]; me=o.data
    if img is None:
        for n in me.materials[0].node_tree.nodes:
            if n.type=='TEX_IMAGE': img=n.image
        W,H=img.size; px=list(img.pixels)
    def col(u,v):
        x=min(W-1,max(0,int(u*W))); y=min(H-1,max(0,int(v*H))); i=(y*W+x)*4
        return tuple(round(px[i+k]*255) for k in range(3))
    bm=bmesh.new(); bm.from_mesh(me); uvl=bm.loops.layers.uv.active
    info={}
    for f in bm.faces:
        us=[tuple(l[uvl].uv) for l in f.loops]
        spread=max(max(a[0] for a in us)-min(a[0] for a in us), max(a[1] for a in us)-min(a[1] for a in us))
        info[f.index]=(spread>1e-4, us)
    good_uv={}  # color -> uv point from good faces
    for f in bm.faces:
        bad,us=info[f.index]
        if not bad: good_uv.setdefault(col(*us[0]), us[0])
    fixed=0; ties=0
    for f in bm.faces:
        bad,us=info[f.index]
        if not bad: continue
        cnt=collections.Counter(col(*u) for u in us)
        nb=collections.Counter()
        for e in f.edges:
            for g in e.link_faces:
                if g is f: continue
                gb,gus=info[g.index]
                if not gb: nb[col(*gus[0])]+=1
        cands=list(cnt)
        best=max(cands,key=lambda c:(nb[c],cnt[c]))
        srt=sorted(cands,key=lambda c:(nb[c],cnt[c]),reverse=True)
        if len(srt)>1 and (nb[srt[0]],cnt[srt[0]])==(nb[srt[1]],cnt[srt[1]]): ties+=1
        target=good_uv.get(best) or next(u for u in us if col(*u)==best)
        for l in f.loops: l[uvl].uv=target
        fixed+=1
    bm.to_mesh(me); bm.free(); me.update()
    print("FIX",name,"fixed",fixed,"ties",ties)
if SAVE:
    bpy.ops.wm.save_mainfile()
    print("SAVED")
