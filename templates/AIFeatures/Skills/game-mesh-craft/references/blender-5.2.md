# Blender 5.2 LTS reference (headless mesh bakes)

5.x facts. They hold on any 5.x build: 5.2 LTS and 5.3 are near identical for this work. [owner rule]
[P] = proved by a local run of Blender 5.2.2 LTS (hash d13f752e3b9c, built 2026-09-15),
`--background --factory-startup`, 2026-10-18. [P53] = the same kind of run on Blender 5.3.0 (hash 02f0899d78e3,
built 2026-11-10), `--background --factory-startup --python-exit-code 1`, 2026-11-19, not re-run on 5.2.
Unmarked = from the 5.x docs in Sources.
A machine that lacks the Blender version a task needs: tell the owner to update it, and go on. Never stop on it. [owner rule]

## 1. Version

- 5.2 LTS out 2026-07-14. LTS support until July 2028 (two years of critical fixes).
- Patches: 5.2.2 (2026-09-15), 5.2.3 (2026-10-22). The [P] probes ran on 5.2.2; the API dump (`blender-5.2-api.md`) was re-run on 5.2.3 with the same tables. 4.5 LTS is still kept up next to it.
- 5.0 (2025-11-18): big break. bpy.props storage split from custom props, BGL gone, EEVEE id renamed,
  compositor tree API rewritten, legacy Action API gone, .blend header changed, compression on save
  on by default, names up to 255 bytes, Intel Mac and big-endian dropped, Collada removed,
  C++ FBX importer is the default, new logging system.
- 5.1 (2026-03-17): Python 3.13 (VFX Platform 2026), user site-packages no longer loaded by default,
  node tools need a re-save, faster ngon fill and booleans, GN volume grid and UV nodes.
- 5.2: GN Lists, Mesh Bevel node, attribute nodes, new GN modifier Python API,
  glTF meshopt export, `gpu.init()` for background mode.
- 5.3 (build 2026-11-10): Gaussian splat import from USD (`UsdVolParticleField3DGaussianSplat`) and glTF;
  glTF exporter fixes for custom props, vertex color and loose edges; a `PropertyGroup`'s default `name` is
  read-only. The notes name no splat export.
- [P53] The Steam build updates itself (a machine went from 5.2.x to 5.3.0 unasked). Read `$BLENDER --version`
  before a bake and before trusting a [P] row.

## 2. Python API breaks a bake script can hit

5.0
- `scene['cycles']` style dict access to bpy.props no longer works. `del obj['x']` → `obj.property_unset('x')`.
- bpy.props: `set` without `get` = error. `get` without `set` = read-only. New `options={'READ_ONLY'}`,
  new fast `get_transform` / `set_transform`.
- BGL module removed. `Image.bindcode` removed → `gpu.texture.from_image(image)`. Shaders from GLSL files removed.
- Render engine id `BLENDER_EEVEE_NEXT` → `BLENDER_EEVEE`. [P] `BLENDER_EEVEE_NEXT` is rejected in 5.2.2.
- `scene.eevee.gtao_distance` → `view_layer.eevee.ambient_occlusion_distance`. `use_gtao`, `gtao_quality` removed.
- Render pass names: `DiffCol` → `Diffuse Color`, `IndexMA` → `Material Index`, `Z` → `Depth`.
- `ImageFormatSettings.media_type` must be set before `file_format`.
- `material.use_nodes`, `world.use_nodes`, `scene.use_nodes`: deprecated, always True, setting does nothing, gone in 6.0.
- `scene.node_tree` removed → `scene.compositing_node_group`
  (`bpy.data.node_groups.new(name, "CompositorNodeTree")`, then add a Group Output node and sockets).
- Boolean solver `'FAST'` → `'FLOAT'` (modifier and operator).
- UV select: `MeshUVLoopLayer.vertex_selection` / `edge_selection`, `BMLoopUV.select` / `select_edge` removed.
  New shared attrs `.uv_select_vert`, `.uv_select_edge`, `.uv_select_face`. UV `pin` no longer made on read, use the `_ensure()` calls.
- Legacy Action API gone: `action.fcurves`, `action.groups`, `action.id_root`
  → channelbag via `bpy_extras.anim_utils.action_get_channelbag_for_slot(action, slot)`.
- mathutils buffer protocol: `Vector` etc. expose float32, not float64. Matrices to NumPy are non-contiguous.
- No longer public: `rna_info`, `rna_xml`, `bl_rna_utils`, `bpy_restrict_state`, `keyingsets_utils`, and other helper modules.
- `PointCache.compression` removed. `Scene.alembic_export` removed (use `bpy.ops.wm.alembic_export`).
- FBX import: Python `bpy.ops.import_scene.fbx` is legacy → C++ `bpy.ops.wm.fbx_import` (both in 5.2 API). Collada removed.
- New: `logging_set(True)` on the `temp_override` object logs which context members an op reads.
  `bpy.ops.render.render(frame_start=, frame_end=)`, `collection.exporters.new()/remove()/move()`.
- Log output format changed. `--verbose` → `--log-level`, `--debug-cycles` → `--log cycles`.

5.1
- Python 3.13. User site-packages not on sys.path by default. 5.1 notes name `--python-use-user-env`.
  5.2 manual lists only `--python-use-system-env` (PYTHONPATH + user site-packages).
- `GPUFrameBuffer.read_color` / `read_depth` raise `ValueError` out of bounds. Old node tool assets need a 5.1 re-save.

5.2
- GN modifier inputs, old → new:
  `mod["<id>"] = 5.0` → `mod.properties.inputs.<id>.value = 5.0`;
  `mod["<id>_use_attribute"] = True` → `mod.properties.inputs.<id>.type = "ATTRIBUTE"`;
  `mod["<id>_attribute_name"]` → `mod.properties.inputs.<id>.attribute_name` (outputs: `.properties.outputs.<id>.attribute_name`).
- Compare and Random Value node socket identifiers changed (notes give no names). Re-read ids, never hardcode.
- A mesh built from scratch in GN no longer takes the original object mesh name. IDProperty nesting capped at 1024.
- New: `gpu.init()` sets up the GPU module for background use, raises `SystemError` on fail. [P] present.
- New: slice step on arrays (`image.pixels[a:b:step]`), imbuf pixel buffer + context manager,
  `bpy.data.all_ids`, `Window.screenshot` pixel access.

Probe facts [P53]
- `mathutils.Vector((1,1,1,1)).normalized()` leaves w untouched (length 1.414). Normalize a 4D vector with
  `v / v.length`, or use `Quaternion.normalized()`.
- Bundled NumPy 2.3.4: `ndarray.ptp()` raises AttributeError. Use `np.ptp(a)`.
- A custom property set to `0.0` turns into an int on `ob["k"] = 1`. Write switches as floats (`1.0`).
- A modifier reference kept across `modifier_apply` or `modifiers.remove` reads `''` with no error.
  Collect names first, look modifiers up again by name.
- `bone.name = "x"` also renames the vertex group, constraint subtargets, driver bone targets and F-curve paths.
  A taken name silently becomes `x.001`: check for clashes first.
- Action slots: renaming the object keeps its slot bound; `action.copy()` keeps the slots; assigning an action
  to an object whose name matches no slot leaves `animation_data.action_slot` None and nothing moves.
  Set `action_slot` after every assign. `nla_tracks[..].strips.new(...)` picks a slot by itself.
- After `animation_data.action = a`, the next `view_layer.update()` re-applies its keys over values written in
  between; `scene.frame_set()` always does. Copy poses between actions with `fcurve.evaluate(frame)` and new keys.
- Quaternion keys with dot < 0 interpolate through near zero: two keys 20° apart on opposite signs gave a
  mid-frame quaternion of magnitude 0.087, a 180° flip. Flip the sign of a key when dot(prev, q) < 0 before keying.
- Default `AUTO_CLAMPED` handles are flat at a local extreme key: a strike or release key that must keep moving
  needs a next key in the same direction.
- Objects of a scene that is not the window scene: `matrix_world` stays stale after their parent moves
  (`view_layer.depsgraph` is None). Evaluate it: `with context.temp_override(scene=s, view_layer=s.view_layers[0]):
  dg = context.evaluated_depsgraph_get()`, then `ob.evaluated_get(dg).matrix_world`.

## 3. glTF 2.0 exporter in 5.2

- Shipped add-on `io_scene_gltf2`, core add-on, on by default. [P] version (5, 2, 40) in 5.2.2 and (5, 2, 41) in 5.2.3,
  generator string "Khronos glTF Blender I/O v5.2.41". Source branch `blender-v5.2-release`.
- `bpy.ops.export_scene.gltf(...)` options that matter, 5.2 defaults:
  - `export_format`: str, docs default `''`. Items `'GLB'`, `'GLTF_SEPARATE'`; `'GLTF_EMBEDDED'` only if the
    add-on pref `allow_embedded_format` is on. Always pass `export_format='GLB'`.
  - `use_selection=False`, `use_visible=False`, `use_renderable=False`, `use_active_collection=False`,
    `collection=''` (only that collection and its children), `at_collection_center=False`.
  - `export_apply=False`: apply modifiers (not armature). Blocks shape key export.
  - `export_yup=True`. `export_materials='EXPORT'` | `'PLACEHOLDER'` (keeps slot split, no material) | `'VIEWPORT'` | `'NONE'` (merges primitives).
  - `export_texcoords=True`, `export_normals=True`, `export_tangents=False`.
  - `export_attributes=False`: exports mesh attrs whose name starts with `_` (source also keeps `KHR_`).
    Name is uppercased (`_part` → `_PART`). EDGE domain skipped. FACE values copied to each corner.
    INT, INT8, BOOLEAN written as FLOAT accessors ("no signed int in glTF accessor"). [P] INT `_part` → componentType 5126.
  - `export_vertex_color='MATERIAL'` | `'ACTIVE'` | `'NAME'` | `'NONE'`; `export_all_vertex_colors=True`
    (if no material uses a color attr, a fake COLOR_0 is made). [P] mesh with one unused color attr: `MATERIAL` wrote COLOR_0 + COLOR_1, `ACTIVE` wrote COLOR_0.
  - Principled BSDF → glTF material, [P] export probe on 5.2.2, 2026-10-18:
    Alpha < 1 → `alphaMode BLEND` whether `surface_render_method` is `DITHERED` or `BLENDED`.
    Emission Strength 1 → `emissiveFactor` only; above 1 → adds `KHR_materials_emissive_strength`.
    Transmission Weight > 0 → `KHR_materials_transmission`. Default material (backface culling off) → `doubleSided: true`.
  - `export_draco_mesh_compression_enable=False`, `..._level=6` (0..10, above 6 not supported),
    quantization: position 14, normal 10, texcoord 12, color 10, generic 12.
  - `export_meshopt_compression_enable=False`, `export_meshopt_extension='EXT_meshopt_compression'` | `'KHR_meshopt_compression'` (new in 5.2).
  - `export_use_gltfpack=False` + `export_gltfpack_si` (simplify ratio), `_tc` (KTX2), `_vp/_vt/_vn/_vc` (bits). Needs an outside gltfpack: unverified for 5.2.
  - `export_animations=True` by default. Set False for static props.
  - `export_image_format='AUTO'` | `'JPEG'` | `'WEBP'` | `'NONE'`. `export_extras=False`, `export_cameras=False`,
    `export_lights=False`, `export_shared_accessors=False`, `use_mesh_edges=False`, `use_mesh_vertices=False`,
    `export_gn_mesh=False` (experimental), `export_gpu_instances=False`, `export_hierarchy_flatten_objs=False`,
    `will_save_settings=False`, `check_existing=True`, `export_loglevel=-1`.
- Axis (5.2 source, `blender/com/gltf2_blender_math.py`), applied when `export_yup=True`:
  location `(x, y, z)` → `(x, z, -y)`; quaternion `(w, x, y, z)` → `(w, x, z, -y)`; scale `(x, y, z)` → `(x, z, y)`.
  So Blender +Z up → glTF +Y up, Blender -Y forward → glTF +Z forward, Blender +X → glTF +X.
  The manual only says "+Y up".
- Export always triangulates. UV seams and flat edges split verts, so glTF vert count > Blender vert count.
  [P] 2026-10-20: a flat-shaded or bmesh-built mesh exported with `export_normals=True` splits every vert per face;
  re-imported it is a triangle soup. Set `use_smooth = True` on every polygon and pass `export_normals=False,
  export_texcoords=False` to keep verts welded (open boundary 0 on re-import).
- 5.x exporter changes: 5.0 maintenance for `use_nodes` removal. 5.1 lamp and KHR_animation_pointer fixes.
  5.2 meshopt (EXT + KHR), point cloud export, KHR_materials_iridescence + dispersion, official KHR
  primitive attributes, hooks can stop export, inline material when possible, nodes sorted by name.

FBX [P53]
- Import `anim_offset` defaults to 1.0 in both `import_scene.fbx` and `wm.fbx_import`: pass `anim_offset=0`
  when an import only checks frame numbers.
- Export defaults: `bake_anim_use_nla_strips=True`, `bake_anim_use_all_actions=True`, `use_custom_props=False`,
  `add_leaf_bones=True`, `mesh_smooth_type='OFF'`, `apply_scale_options='FBX_SCALE_NONE'`, `apply_unit_scale=True`,
  `use_mesh_modifiers=True`, `object_types` all, `axis_forward='-Z'`, `axis_up='Y'`. Pass every one of them in a bake.
- With `bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False`, every unmuted NLA track still bakes
  under the active action (an NLA Z move of 0→5 came out 0→4.83 in the take). Mute every track before export.
- Default export writes hidden objects (eye, `hide_viewport`, `hide_render`, objects in a hidden layer
  collection). Only an excluded collection stays out.
- `use_custom_props=True` fails the export (AssertionError) on an int-array custom property. Store custom props
  as strings or single numbers in any file an engine converts.

## 4. Modeling ops used in bakes

- Decimate (`'DECIMATE'`): `decimate_type` `'COLLAPSE'` (default) | `'UNSUBDIV'` | `'DISSOLVE'`.
  `ratio` 0..1 default 1.0 = ratio of triangles kept (collapse only). `use_collapse_triangulate=False`
  keeps tris made by collapse. `use_symmetry`, `iterations` (unsubdiv), `angle_limit` default 0.0872665 (planar),
  `delimit`, `face_count` read-only.
- Remesh (`'REMESH'`): `mode` `'BLOCKS'` | `'SMOOTH'` | `'SHARP'` | `'VOXEL'` (default). `voxel_size` default 0.1,
  object space. `adaptivity` default 0.0; >0 cuts faces, makes tris, turns off Fix Poles. `octree_depth` 1..24
  default 4 (non-voxel). `use_smooth_shade=False`, `use_remove_disconnected=True`.
- Triangulate (`'TRIANGULATE'`): `quad_method` default `'SHORTEST_DIAGONAL'` (`BEAUTY`, `FIXED`, `FIXED_ALTERNATE`,
  `SHORTEST_DIAGONAL`, `LONGEST_DIAGONAL`). `ngon_method` default `'BEAUTY'` (`BEAUTY`, `CLIP`).
  `min_vertices=4`. `keep_custom_normals=False` ("Fixed" keeps shading best).
- bmesh enums differ from the modifier:
  `bmesh.ops.triangulate(bm, faces=[], quad_method='BEAUTY', ngon_method='BEAUTY')`,
  quad `'BEAUTY'|'FIXED'|'ALTERNATE'|'SHORT_EDGE'|'LONG_EDGE'`, ngon `'BEAUTY'|'EAR_CLIP'`.
  Returns `edges`, `faces`, `face_map`, `face_map_double`.
- `bmesh.ops.holes_fill(bm, edges=[], sides=0)` → `{'faces'}`. `sides` = max hole size; bigger holes skipped.
  What `sides=0` does is not documented: pass a real cap.
- `bmesh.ops.create_icosphere(bm, subdivisions=0, radius=0, matrix=identity, calc_uvs=False)`.
- Also: `remove_doubles(bm, verts, use_connected=False, dist=0)`, `dissolve_degenerate(bm, dist, edges)`,
  `recalc_face_normals(bm, faces)`.
- `bpy.data.meshes.new_from_object(obj, *, preserve_all_data_layers=False, depsgraph=None)`:
  pass `obj.evaluated_get(depsgraph)` for the final mesh with all modifiers. `depsgraph` is required when
  `preserve_all_data_layers=True`. Remove the mesh after if only made for export.
  `Object.to_mesh(...)` is temp, owned by the object, free with `to_mesh_clear()`.
- `bpy.ops.object.modifier_apply(modifier=, single_user=, use_selected_objects=, ...)` needs context. Prefer `new_from_object`.
- 5.x modeling changes: 5.0 GN-based modifiers Array (old one = "Array (Legacy)"), Scatter on Surface,
  Instance on Elements, Randomize Instances, Curve to Tube, Geometry Input. Merge by Distance picks a
  stable target vert and has Centroid (on by default). 5.1 Apply Transform flips normals on negative
  scale (on by default), faster ngon fill, faster Exact boolean. 5.2 merge interpolates vertex custom
  data, LoopTools To Circle / Space / Flatten built in, Array rotation align improved.
- GN for mesh making: 5.0 volume grids (Mesh to SDF Grid, Points to SDF Grid, SDF Grid Boolean,
  SDF Grid Offset / Fillet / Mean / Median, Grid to Mesh, Voxelize Grid), Bundles, Closures, UV Tangent
  node, Random Value outputs changed, `id` is a plain attribute. 5.1 UV Unwrap gets Minimum Stretch (SLIM)
  and No Flip, Pack UV custom region, Cube Grid Topology, Grid Dilate & Erode, Clip Grid, Grid to Points.
  5.2 Mesh Bevel, Merge Points, Cluster by Distance, Cluster by Connected, Rename Attribute,
  Get Attribute Names, Transfer Attributes, Capture Attribute selection, Lists (Field to List,
  Get List Item, Filter List, Sort List), Set/Get Geometry Bundle, Get Geometry Component, GN on empties.
- [P53] `bmesh.ops.extrude_face_region` keeps the original faces: a cube top extrude gives 11 faces, one buried.
  Delete the originals (`bmesh.ops.delete(bm, geom=faces, context='FACES')`).
- [P53] `bmesh.ops.create_*(calc_uvs=True)` fills only an existing UV layer: call `bm.loops.layers.uv.new("UVMap")`
  first, or the mesh has no UV.
- [P53] Rounded box: `create_cube` + `bmesh.ops.bevel(geom=edges+verts, offset=w, affect='EDGES', profile=0.5,
  segments=n)` gives 26 / 54 / 98 faces at 1 / 2 / 3 segments.
- [P53] Bevel modifier `use_clamp_overlap=True` (default) lets the smallest edge in the object cap every bevel:
  a 0.04 m part held a 2 m part's 0.3 width to 0.02. Turn it off on mixed-size objects and limit by weight.
- [P53] `bpy.ops.object.shade_auto_smooth()` links the `Smooth by Angle` node group from the install's
  `datafiles/assets/nodes/geometry_nodes_essentials.blend`; the saved .blend keeps a library path into the install,
  which breaks on other machines and versions. Make it local before saving
  (`local = ng.make_local(); mod.node_group = local`). The modifier comes pinned last (`use_pin_to_last=True`):
  later modifiers land above it.
- [P53] `object.quadriflow_remesh(target_faces=n)` runs headless under `temp_override(active_object=, object=,
  selected_objects=, selected_editable_objects=)` (512 → 168 faces at target 200 in 0.06 s). It gives a coarse
  quad mesh and drops UVs: not a game retopo.

## 5. Headless / CLI

- `-b, --background`: no UI, audio off. `--factory-startup`: skip the user startup.blend.
- `--python-exit-code <0..255>`: exit code when a CLI Python script raises. 0 = off. Use `--python-exit-code 1`.
- `-P, --python <file>`, `--python-expr <code>`, `--python-text <name>`, `-c, --command` (implies background).
- `--` ends option parsing. Script reads its args after `"--"` in `sys.argv`. [P]
  [P53] They arrive untouched, `-0.28` included. The script folder is not on `sys.path`. `sys.executable` inside
  Blender is its bundled Python (`<install>/<ver>/python/bin/python3.13`): use it for tools when the machine has no Python.
- Args run in order. Put the .blend first, then `--python`. For renders set `-o` before `-f`.
- [P] Read-only check of a saved .blend: pass the .blend before `--python <script>` and call no save op.
- [P] `save_version = 0` (prefs) + `save_as_mainfile(compress=True)` on a new file leaves no `.blend1`.
  [P53] Factory `save_version` is 1: a re-save over an existing file writes `.blend1`, `copy=True` too.
- [P53] `bpy.data.is_dirty` stays False after Python data edits in background (a moved object, a new mesh). Save explicitly.
- [P53] Data with 0 users and no fake user is not written on save (meshes, actions, `copy=True` too).
  Give kept backups `use_fake_user = True`.
- [P53] `bpy.data.libraries.load(bpy.data.filepath)` raises `ValueError: Cannot load from the current blend file`.
  Copy the file to `bpy.app.tempdir` first. Use the same route to pull named objects back out of an autosave or a backup copy.
- [P53] Relative paths: a raw file copy of a .blend into another folder keeps `//tex.png`, which then points next
  to the copy and is missing. `save_as_mainfile(filepath=dst, copy=True, relative_remap=True)` rewrites it
  (`//../A/tex.png`). Analyse a .blend in place or copy it this way.
- [P53] A .blend saved in Edit Mode reopens headless in Edit Mode (`context.mode == 'EDIT_MESH'`): object operators
  fail poll (`select_all`). Leave it with `temp_override(active_object=ob, object=ob, selected_objects=[ob])` +
  `bpy.ops.object.mode_set(mode='OBJECT')`; set selection with `select_set` on data.
- `--addons a,b` enables add-ons on top of defaults. `--gpu-backend vulkan|metal|opengl`.
  `--log-level`, `--log "*"`, `-q`. `-E help` lists engines.
- Add-on dirs: bundled `<install>/5.2/scripts/addons_core/`, legacy user add-ons
  `<user>/5.2/scripts/addons/`, extension repos under `./extensions`. [P] on macOS:
  `.../Blender.app/Contents/Resources/5.2/scripts/addons_core` and `~/Library/Application Support/Blender/5.2/scripts/addons`.
  Extension module name = `bl_ext.<repo>.<name>`. Legacy add-ons still load.
- Enable one headless: `bpy.ops.preferences.addon_enable(module="name")` or `--addons name`.
  `addon_utils.enable(...)` has no 5.2 API page: unverified for 5.2 docs.
- [P53] `BLENDER_USER_RESOURCES` is honoured with `--factory-startup` (user scripts and the `blender_org` /
  `user_default` repos move under it), but the extension repo list resets to `blender_org`, `user_default`, `system`:
  enable an extension without `--factory-startup`, and patch an add-on in the path its traceback shows.
- Extension manifest `blender_version_max` is exclusive: the first version that is not supported
  (manual 5.2, Extensions > Getting started). A cap of `4.7.0` blocks every 5.x.
- Limits: ops read context, not args. Wrong context → `RuntimeError ... poll() failed, context is incorrect`.
  No window, area or region in background, so ops that need a 3D View fail. Use data API
  (bmesh, Mesh, modifiers, `new_from_object`). For ops: `bpy.context.temp_override(window=, screen=,
  area=, region=, **members)` such as `active_object=`, `selected_objects=`.

## Running many jobs

Parallel Blender jobs are an allowed choice (format: `choices.md`). [owner rule]
- Capped slots: 2 while the artist works on the machine, 4 when away, at most 2 GPU bakes at once (claimed by a lock folder), low priority  case: a machine the artist is using, GPU renders or bakes, a small GPU (6 GB)  benefit: nine Blender runs at once lagged the machine; a second Cycles job slowed a bake 4-5×  [2 repos]
- One background process per independent slice, no cap  case: CPU-only headless bakes on a machine nobody is using, many small jobs  benefit: the owner's speed rule; a 2-minute loop and 14 review videos ran split across processes  [owner rule]

Either way, each job writes its own output folder, and you stop only your own Blender process (find it by its script in the command line). The repo brief may lock one side.

Windows watchdog. The perl watchdog in `SKILL.md` §Blender 5.2 LTS is for macOS. On a Windows host run Blender through this PowerShell watchdog: it kills the process tree on timeout and exits 124. Not tested (written on macOS, never run on Windows): run it once on the host with a short timeout before relying on it.

```powershell
# powershell -File blender_watchdog.ps1 -Seconds 600 -Exe "<blender.exe>" -- --background --factory-startup <file.blend> --python-exit-code 1 --python <script> -- <args>
param([int]$Seconds = 600, [Parameter(Mandatory)][string]$Exe,
      [Parameter(ValueFromRemainingArguments)][string[]]$Rest)
$argLine = ($Rest | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' '
$p = Start-Process -FilePath $Exe -ArgumentList $argLine -NoNewWindow -PassThru
$null = $p.Handle   # keeps ExitCode readable after exit
if (-not $p.WaitForExit($Seconds * 1000)) {
  taskkill /PID $p.Id /T /F | Out-Null
  exit 124
}
$p.WaitForExit()
exit $p.ExitCode
```

- Run a delete only on an explicit scratch path, written out in full. Never build a delete path from a tool's install path: one cleanup built from the Blender path wiped a library folder with no recycle bin. [1 repo]

## 6. Render a check image headless

- Engines [P]: `'BLENDER_EEVEE'`, `'BLENDER_WORKBENCH'`, `'CYCLES'`. API page shows only `'BLENDER_EEVEE'` (engine list is filled at runtime).
- Read the real list: `try: scene.render.engine = "X"` / `except TypeError as e: print(e)`; the message lists the valid ids. [P]
- [P] Workbench and EEVEE both render to PNG in background on macOS:
  `scene.render.filepath = p; bpy.ops.render.render(write_still=True)`.
- Workbench look: `scene.display.shading` (View3DShading, read-only pointer). `type` default `'SOLID'`
  (`WIREFRAME`, `SOLID`, `MATERIAL`, `RENDERED`), `light` default `'STUDIO'`, `color_type` default `'MATERIAL'`,
  `show_xray`. `scene.display.render_aa` default `'8'`, `viewport_aa` default `'FXAA'`.
  [P] `light='FLAT'` + `color_type='TEXTURE'` renders the raw texture values (atlas read-back).
- EEVEE 5.x: id `BLENDER_EEVEE`, AO distance on the view layer, 5.2 removed Fast GI `Far Thickness`.
- Image format: set `media_type` before `file_format` (5.0).
- [P53] Default view transform is `AgX`, which washes flat palette colours. Set
  `scene.view_settings.view_transform = "Standard"` for colour checks. The static enum lists only `NONE`; the
  assignment works, and a wrong value's TypeError lists the valid ones (`Standard`, `ACES 1.3`, `ACES 2.0`,
  `Khronos PBR Neutral`, `AgX`, `Filmic`, `Filmic Log`, `False Color`, `Raw`).
- [P53] Workbench `color_type='TEXTURE'` reads the active image node through the active UV map: Mapping and UV Map
  nodes are ignored (a 0.5 offset showed red in Workbench, green in EEVEE). Render atlas-cell meshes in EEVEE, or bake the cell first.
- [P53] Armatures never render (an armature-only frame is empty). Show bones as temporary meshes.
- [P53] Default output is PNG `RGBA` (`film_transparent` False, alpha opaque). Drop alpha before RGB-only compositing.
- [P53] `render.filepath` without `//` resolves against the process working directory, not the .blend. Pass absolute paths.
- [P53] Images loaded from disk are cached: a PNG changed on disk reads stale until `image.reload()`. A packed image
  keeps its packed pixels until then; repack before saving.
- [P53] Images made by script (`images.new` + pixel writes) are not stored in the .blend: they reopen black.
  `image.save()` to a file (or `pack()`) before saving the .blend.
- [P53] Decode a reference video with no ffmpeg on the machine: `se = tmp_scene.sequence_editor_create()`,
  `se.strips.new_movie(name, path, channel=1, frame_start=1)`, then render the temp scene as a PNG animation.
  `se.sequences` is gone; an empty `strips` collection is falsy (test `is not None`). `file_format='FFMPEG'` is
  rejected until `media_type='VIDEO'` is set.

## 7. Mesh data

- `mesh.attributes.new(name, type, domain)`. Types: `FLOAT`, `INT`, `INT8`, `BOOLEAN`, `FLOAT2`, `FLOAT_VECTOR`,
  `FLOAT4` (5.2), `FLOAT_COLOR`, `BYTE_COLOR`, `QUATERNION`, `FLOAT4X4`, `STRING`, `INT16_2D`, `INT32_2D`.
  Mesh domains: `POINT`, `EDGE`, `FACE`, `CORNER`.
- INT FACE attr through an evaluated stack [P]: kept by Decimate COLLAPSE and Triangulate via `new_from_object`,
  same with `preserve_all_data_layers` False or True. Dropped by Remesh VOXEL. Re-transfer after voxel remesh
  (GN Transfer Attributes, 5.2).
- Normals: `mesh.normals_domain` read-only `'POINT'|'FACE'|'CORNER'`. `corner_normals`, `vertex_normals` read-only.
  `shade_flat()` sets `sharp_face` True, `shade_smooth()` removes `sharp_face`. `set_sharp_from_angle(angle=)`
  fills `sharp_edge`. `from_pydata(..., shade_flat=True)` makes flat faces by default.
  [P] `from_pydata` keeps the face winding as given: the normal follows the right-hand rule on the vertex order.
  Custom normals = `custom_normal` attribute (`INT16_2D`, CORNER); `normals_split_custom_set(...)` and
  `normals_split_custom_set_from_vertices(...)` write it. [P53] Removing the attribute clears them (`has_custom_normals` False).
  Free normals (object-space vectors) come from Set Mesh Normal node in Free mode.
- Auto smooth: `Mesh.use_auto_smooth` does not exist [P]. Use `bpy.ops.object.shade_auto_smooth(use_auto_smooth=True,
  angle=0.523599)` (adds the Smooth by Angle modifier), `bpy.ops.object.shade_smooth_by_angle(angle=, keep_sharp_edges=True)`,
  or no-context `mesh.set_sharp_from_angle(angle=)`.
- UV maps: `mesh.uv_layers`. Exporter reads them as FLOAT2 CORNER attributes (5.2 source).

## 8. New in 5.x for game assets

- glTF meshopt (EXT or KHR) export in 5.2. Check the loader reads the extension you pick.
  `_` attrs export as custom vertex data (see 3).
- GN Mesh Bevel, Merge Points / Cluster nodes, SDF grid boolean + offset + fillet + Grid to Mesh
  (voxel remesh inside GN), Transfer Attributes, Lists, UV Unwrap SLIM + No Flip (5.1).
- Smooth by Angle modifier = auto smooth. Stable Merge by Distance (5.0), custom data kept on merge (5.2).
- C++ FBX importer `bpy.ops.wm.fbx_import`; also `wm.obj_import`, `wm.stl_import`, `wm.ply_import` in 5.2 API.
- `gpu.init()` and imbuf pixel access for background check renders (5.2).

## 9. Probe facts from bakes

Tool facts only, each with date and evidence. A line names no game. Facts that sit in `SKILL.md` or in sections 1 to 8 are not repeated here.

- 2026-10-20  blender  `mesh.separate(type="LOOSE")` joins islands that share one vertex (a held item fused to a fist stays one part). To split by surface, flood faces across shared edges instead.  evidence: imported mesh split, 8 vs 10 parts
- 2026-09-19  blender  Iterating `collection.all_objects` while toggling `hide_viewport` crashes. Materialize to a list first.  evidence: crash seen in a live Blender session
- 2026-09-19  blender  Legacy add-ons symlinked into `~/Library/Application Support/Blender/5.2/scripts/addons/` enable headless with `addon_utils.enable("<name>", default_set=False, persistent=False)`; call the export with a scratch dir to test without touching shipped output.  evidence: add-on export test
- 2026-10-18  blender  bmesh: creating a face layer AFTER collecting BMFace refs invalidates them (`ReferenceError: BMesh data of type BMFace has been removed`). Create every layer first, tag faces right after each `from_mesh`.  evidence: 5.2.2 bake script
- 2026-10-18  blender  An int FACE attribute (`bm.faces.layers.int.new`) survives `bm.to_mesh` → `bmesh.from_mesh`; read it back with `.int.get(name)`.  evidence: 5.2.2 bake script
- 2026-10-18  blender  Decimate COLLAPSE misses the tri target by about 1 (ratio rounding). Budget a margin.  evidence: bake finding
- 2026-10-19  blender  `Mesh.materials.clear()` resets every polygon `material_index` to 0. To swap colors on a role-indexed mesh, assign slots in place: `mesh.materials[i] = mat`.  evidence: probe, Counter before/after
- 2026-10-20  tool  Count islands in an exported GLB only after `bmesh.ops.remove_doubles` (dist 1e-5): flat shading splits every vert per face, so without the weld each face reads as its own island.  evidence: island probe
- 2026-10-18  axes  glTF UV v is flipped against Blender (v_gltf = 1 - v_blender); u survives export.  evidence: export probe
- 2026-10-20  rig  Assigning a stock FBX action to a model's own rig ignores hips translation when hips, feet and forearms are connected bones (`use_connect`): disconnect them in edit mode on an unsaved copy. The imported action starts at Blender frame 1, so clip frame f = scene frame f+1.  evidence: probe, hips stayed at rest height with the bones connected; action `frame_range` (1, 27) for a 26-frame clip
- 2026-10-21  rig  Pose-bone matrices are armature space and the evaluated mesh is world space. On an imported FBX rig (object turned 90 deg on X) armature up is +Y and world up +Z: convert mesh points with `rig.matrix_world.inverted()` before projecting to screen.  evidence: probe, projected lengths were wrong until the conversion
- 2026-10-20  rig  Linear-blend skinning in numpy matches Blender's evaluated mesh to 1e-6 units, so per-frame overlap checks (BVH) can run outside the depsgraph in seconds.  evidence: numpy skin vs depsgraph diff
- 2026-10-20  render  A skinned model whose materials are assigned only in the engine renders flat in Workbench. Split the body by top bone group into coloured copies and render with `color_type='OBJECT'`: the parts read apart at once.  evidence: headless renders of a model with an atlas and no materials
- 2026-11-21  blender  `object.quadriflow_remesh` returns CANCELLED ("needs to be manifold…") on a Voxel Remesh result until it is welded (`bmesh.ops.remove_doubles`, dist ~2 % of the voxel) and, on a mesh about 0.1 m across, until it is scaled up (×100 held; scale back after). A clean primitive at 1 m passes as is.  evidence: 5.3.0 probes, sphere and metaball glove
- 2026-11-22  blender  `n is not keep` fails as a node identity test: each `node_tree.nodes` access returns a new Python wrapper, so a "remove every node except this one" loop also removes the kept node, and its old reference then raises `KeyError` on `outputs["Color"]`. Keep the datablock it holds (the image) and `nodes.clear()`, or compare by `name`.  evidence: 5.3.0 headless preview script
- 2026-10-19  axes  An object-level turn at export lands as a glTF node rotation ([0,1,0,~0]), not in the verts. Re-imported in Blender it sits on the object in QUATERNION mode (`rotation_euler` reads 0). Undo it with `Rot(pi) @ obj.matrix_world`; overwriting `matrix_world` flips the mesh.  evidence: GLB node rotation, re-import probe

## Sources

All verified (opened, page said it). 61 URLs.
Release notes, base https://developer.blender.org/docs/release_notes/ :
- 5.0/ 5.1/ 5.2/ 5.3/ (index pages, 4; the 5.3 index holds its Compatibility section)
- 5.3/pipeline_io/
- 5.0/python_api/ 5.1/python_api/ 5.2/python_api/
- 5.0/pipeline_io/ 5.1/pipeline_io/ 5.2/pipeline_io/
- 5.0/modeling/ 5.1/modeling/ 5.2/modeling/
- 5.0/geometry_nodes/ 5.1/geometry_nodes/ 5.2/geometry_nodes/
- 5.0/core/ 5.1/core/ 5.2/core/
- 5.0/eevee/ 5.1/eevee/ 5.2/eevee/ 5.2/rendering/
- https://www.blender.org/download/lts/
Manual, base https://docs.blender.org/manual/en/5.2/ :
- addons/scene_gltf2.html
- advanced/command_line/arguments.html, advanced/command_line/render.html
- advanced/extensions/addons.html, advanced/blender_directory_layout.html
- modeling/meshes/structure.html
- advanced/extensions/getting_started.html (`blender_version_max`)
API, base https://docs.blender.org/api/5.2/ :
- bpy.ops.export_scene.html, bpy.ops.import_scene.html, bpy.ops.wm.html, bpy.ops.object.html,
  bpy.ops.preferences.html, bpy.ops.html, info_gotchas_operators.html, gpu.html, bmesh.ops.html
- bpy.types.: Context, RenderSettings, View3DShading, SceneDisplay, DecimateModifier, RemeshModifier,
  TriangulateModifier, BlendDataMeshes, Object, Mesh, AttributeGroupMesh (each `.html`)
- bpy_types_enum_items/: shading_type_items, modifier_triangulate_quad_method_items,
  modifier_triangulate_ngon_method_items, attribute_type_items, attribute_domain_items (each `.html`)
glTF exporter source, base https://github.com/KhronosGroup/glTF-Blender-IO/blob/blender-v5.2-release/addons/io_scene_gltf2/ :
- __init__.py, blender/com/gltf2_blender_math.py, blender/com/conversion.py, blender/exp/primitive_extract.py
Local run [P]: Blender 5.2.2 LTS, `--background --factory-startup --python-exit-code 1`, probe scripts in scratch only.
Local run [P53]: Blender 5.3.0, same flags, under a process-group watchdog, 2026-11-19, probe scripts in scratch only.
Search-snippet only: none used.
