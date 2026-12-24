# Blender 5.2 API facts (dump of build 5.2.3)

All of this: from a dump of build 5.2.3 LTS, 2026-11-10. First taken on 5.2.2 (2026-10-18); the 5.2.3 run gave the same tables, and only the build rows and the glTF add-on version changed. Facts, not guesses. Compare the Build table with `$BLENDER --version`: when they differ, re-run the dump (last section) before relying on a row.

## Build

| Key | Value |
| --- | --- |
| version_string | `5.2.3 LTS` |
| version | `(5, 2, 3)` |
| version_file | `(5, 2, 45)` |
| version_cycle | `release` |
| build_date / time | `2026-10-22` `01:31:22` |
| build_hash | `e13b728c6880` |
| build_branch | `blender-v5.2-release` |
| build_commit_date | `2026-10-21` |
| platform | Darwin |
| binary_path | `<Steam library>/steamapps/common/Blender/Blender.app/Contents/MacOS/Blender` |
| Python | 3.13.13 |
| numpy | 2.3.4 |
| factory-startup engine | `BLENDER_EEVEE` |

## glTF export props (`bpy.ops.export_scene.gltf`)

Add-on `io_scene_gltf2` 5.2.41. Draco and Meshopt libs both load. Headless GLB export + re-import of an 80-tri mesh: works (7100 bytes, 80 tris back).

Game bake rows:

| Prop | Type | Default | Enum / range | Note |
| --- | --- | --- | --- | --- |
| filepath | STRING | `''` | | ext fixed to `.glb` / `.gltf` by format |
| export_format | ENUM | `GLB` (index 0) | `GLB`, `GLTF_SEPARATE`, `GLTF_EMBEDDED` (only if add-on pref `allow_embedded_format`) | dynamic enum: RNA dump shows none, read from add-on source |
| check_existing | BOOLEAN | True | | |
| use_selection | BOOLEAN | False | | selected objects only |
| use_visible | BOOLEAN | False | | |
| use_renderable | BOOLEAN | False | | |
| use_active_collection | BOOLEAN | False | | |
| use_active_collection_with_nested | BOOLEAN | True | | |
| use_active_scene | BOOLEAN | False | | |
| collection | STRING | `''` | | export one collection (and children) |
| at_collection_center | BOOLEAN | False | | |
| export_apply | BOOLEAN | **False** | | apply modifiers; kills shape keys. Set True for a bake |
| export_yup | BOOLEAN | True | | +Y up |
| export_normals | BOOLEAN | True | | |
| export_texcoords | BOOLEAN | True | | |
| export_tangents | BOOLEAN | False | | |
| export_materials | ENUM | `EXPORT` | `EXPORT`, `PLACEHOLDER`, `VIEWPORT`, `NONE` | |
| export_image_format | ENUM | `AUTO` | `AUTO`, `JPEG`, `WEBP`, `NONE` | no `PNG` item; `AUTO` keeps PNG as PNG |
| export_image_quality | INT | 75 | 0..100 | |
| export_jpeg_quality | INT | 75 | 0..100 | |
| export_texture_dir | STRING | `''` | | |
| export_keep_originals | BOOLEAN | False | | |
| export_unused_images | BOOLEAN | False | | |
| export_vertex_color | ENUM | `MATERIAL` | `MATERIAL`, `ACTIVE`, `NAME`, `NONE` | replaces old `export_colors` |
| export_vertex_color_name | STRING | `'Color'` | | used with `NAME` |
| export_all_vertex_colors | BOOLEAN | True | | |
| export_active_vertex_color_when_no_material | BOOLEAN | True | | |
| export_attributes | BOOLEAN | False | | only attrs whose name starts with `_` |
| export_extras | BOOLEAN | False | | custom props → glTF extras |
| export_shared_accessors | BOOLEAN | False | | |
| export_gn_mesh | BOOLEAN | False | | GN instance meshes |
| use_mesh_edges | BOOLEAN | False | | loose edges as lines |
| use_mesh_vertices | BOOLEAN | False | | loose points |
| export_hierarchy_flatten_objs | BOOLEAN | False | | |
| export_hierarchy_full_collections | BOOLEAN | False | | |
| export_gpu_instances | BOOLEAN | False | | EXT_mesh_gpu_instancing |
| export_cameras | BOOLEAN | False | | |
| export_lights | BOOLEAN | False | | |
| export_animations | BOOLEAN | **True** | | set False for static props |
| export_skins | BOOLEAN | True | | |
| export_morph | BOOLEAN | True | | |
| export_draco_mesh_compression_enable | BOOLEAN | False | | level 6, pos 14, nrm 10, uv 12, col 10, generic 12 bits |
| export_meshopt_compression_enable | BOOLEAN | False | | new |
| export_meshopt_extension | ENUM | `EXT_meshopt_compression` | `EXT_meshopt_compression`, `KHR_meshopt_compression` | new |
| export_use_gltfpack | BOOLEAN | False | | needs gltfpack binary; `export_gltfpack_*` knobs |
| export_import_convert_lighting_mode | ENUM | `SPEC` | `SPEC`, `COMPAT`, `RAW` | |
| export_copyright | STRING | `''` | | |
| will_save_settings | BOOLEAN | False | | |
| export_loglevel | INT | -1 | | |

Rest, by name only:
`gltf_export_id`, `ui_tab`, `filter_glob`, `export_image_add_webp`, `export_image_webp_fallback`, `export_unused_textures`, `export_draco_mesh_compression_level`, `export_draco_position_quantization`, `export_draco_normal_quantization`, `export_draco_texcoord_quantization`, `export_draco_color_quantization`, `export_draco_generic_quantization`, `export_gltfpack_tc`, `export_gltfpack_tq`, `export_gltfpack_si`, `export_gltfpack_sa`, `export_gltfpack_slb`, `export_gltfpack_vp`, `export_gltfpack_vt`, `export_gltfpack_vn`, `export_gltfpack_vc`, `export_gltfpack_vpi`, `export_gltfpack_noq`, `export_gltfpack_kn`, `export_frame_range`, `export_frame_step`, `export_force_sampling`, `export_sampling_interpolation_fallback`, `export_pointer_animation`, `export_animation_mode` (`ACTIONS`, `ACTIVE_ACTIONS`, `BROADCAST`, `NLA_TRACKS`, `SCENE`), `export_nla_strips_merged_animation_name`, `export_def_bones`, `export_hierarchy_flatten_bones`, `export_armature_object_remove`, `export_leaf_bone`, `export_optimize_animation_size`, `export_optimize_animation_keep_anim_armature`, `export_optimize_animation_keep_anim_object`, `export_optimize_disable_viewport`, `export_negative_frame`, `export_anim_slide_to_zero`, `export_bake_animation`, `export_merge_animation`, `export_anim_single_armature`, `export_reset_pose_bones`, `export_current_frame`, `export_rest_position_armature`, `export_anim_scene_split_object`, `export_influence_nb`, `export_all_influences`, `export_morph_normal`, `export_morph_tangent`, `export_morph_animation`, `export_morph_reset_sk_data`, `export_try_sparse_sk`, `export_try_omit_sparse_sk`, `export_action_filter`, `export_convert_animation_pointer`, `export_nla_strips`, `export_original_specular`, `export_extra_animations`.

Old names that are GONE (passing them raises TypeError):

| Old name | Use now |
| --- | --- |
| `export_selected` | `use_selection` |
| `export_colors` | `export_vertex_color` enum |
| `export_texture_transform` | none |
| `export_materials_variants` | none |

## glTF import props (`bpy.ops.import_scene.gltf`)

| Prop | Type | Default | Enum |
| --- | --- | --- | --- |
| filepath | STRING | `''` | |
| merge_vertices | BOOLEAN | False | |
| import_shading | ENUM | `NORMALS` | `NORMALS`, `FLAT`, `SMOOTH` |
| import_scene_as_collection | BOOLEAN | **True** | new: scene lands in its own collection |
| import_select_created_objects | BOOLEAN | True | |
| import_merge_material_slots | BOOLEAN | True | |
| import_pack_images | BOOLEAN | True | |
| import_unused_materials | BOOLEAN | False | |
| import_scene_extras | BOOLEAN | True | |
| import_webp_texture | BOOLEAN | False | |
| import_point_as_pointcloud | BOOLEAN | False | |
| bone_heuristic | ENUM | `BLENDER` | `BLENDER`, `TEMPERANCE`, `FORTUNE` |
| guess_original_bind_pose | BOOLEAN | True | |
| export_import_convert_lighting_mode | ENUM | `SPEC` | `SPEC`, `COMPAT`, `RAW` |

Also: `filter_glob`, `directory`, `files`, `loglevel`, `disable_bone_shape`, `bone_shape_scale_factor`.

## Modifiers

83 types in `bpy.types.Modifier.bl_rna.properties['type'].enum_items`. Grease Pencil ones are `GREASE_PENCIL_*` in the same list. Mesh types: `DATA_TRANSFER`, `MESH_CACHE`, `MESH_SEQUENCE_CACHE`, `NORMAL_EDIT`, `WEIGHTED_NORMAL`, `UV_PROJECT`, `UV_WARP`, `VERTEX_WEIGHT_EDIT`, `VERTEX_WEIGHT_MIX`, `VERTEX_WEIGHT_PROXIMITY`, `ARRAY`, `BEVEL`, `BOOLEAN`, `BUILD`, `DECIMATE`, `EDGE_SPLIT`, `NODES`, `MASK`, `MIRROR`, `MESH_TO_VOLUME`, `MULTIRES`, `REMESH`, `SCREW`, `SKIN`, `SOLIDIFY`, `SUBSURF`, `TRIANGULATE`, `VOLUME_TO_MESH`, `WELD`, `WIREFRAME`, `ARMATURE`, `CAST`, `CURVE`, `DISPLACE`, `HOOK`, `LAPLACIANDEFORM`, `LATTICE`, `MESH_DEFORM`, `SHRINKWRAP`, `SIMPLE_DEFORM`, `SMOOTH`, `CORRECTIVE_SMOOTH`, `LAPLACIANSMOOTH`, `SURFACE_DEFORM`, `WARP`, `WAVE`, `VOLUME_DISPLACE`, `CLOTH`, `COLLISION`, `DYNAMIC_PAINT`, `EXPLODE`, `FLUID`, `OCEAN`, `PARTICLE_INSTANCE`, `PARTICLE_SYSTEM`, `SOFT_BODY`, `SURFACE`, `LINEART`.

**`SMOOTH_BY_ANGLE` is not a modifier type.** Smooth by angle = a `NODES` modifier named `Smooth by Angle` (node group `Smooth by Angle`), added by `bpy.ops.object.shade_auto_smooth()`.

DECIMATE (`DecimateModifier`):

| Prop | Type | Default | Enum / range |
| --- | --- | --- | --- |
| decimate_type | ENUM | `COLLAPSE` | `COLLAPSE`, `UNSUBDIV`, `DISSOLVE` |
| ratio | FLOAT | 1.0 | 0..1 (collapse) |
| iterations | INT | 0 | 0..32767 (unsubdiv) |
| angle_limit | FLOAT | 0.0873 (5°) | 0..π (dissolve) |
| use_collapse_triangulate | BOOLEAN | False | |
| use_symmetry | BOOLEAN | False | |
| symmetry_axis | ENUM | `X` | `X`, `Y`, `Z` |
| use_dissolve_boundaries | BOOLEAN | False | |
| delimit | ENUM flag | `{}` | `NORMAL`, `MATERIAL`, `SEAM`, `SHARP`, `UV` |
| vertex_group / invert_vertex_group / vertex_group_factor | | `''` / False / 1.0 | |
| face_count | INT | 0 | read-only result |

REMESH (`RemeshModifier`):

| Prop | Type | Default | Enum / range |
| --- | --- | --- | --- |
| mode | ENUM | `VOXEL` | `BLOCKS`, `SMOOTH`, `SHARP`, `VOXEL` |
| voxel_size | FLOAT | 0.1 | >0 |
| adaptivity | FLOAT | 0.0 | |
| octree_depth | INT | 4 | 1..24 |
| scale | FLOAT | 0.9 | 0..0.99 |
| sharpness | FLOAT | 1.0 | |
| threshold | FLOAT | 1.0 | 0..1 |
| use_remove_disconnected | BOOLEAN | True | |
| use_smooth_shade | BOOLEAN | False | |

TRIANGULATE (`TriangulateModifier`):

| Prop | Type | Default | Enum / range |
| --- | --- | --- | --- |
| quad_method | ENUM | `SHORTEST_DIAGONAL` | `BEAUTY`, `FIXED`, `FIXED_ALTERNATE`, `SHORTEST_DIAGONAL`, `LONGEST_DIAGONAL` |
| ngon_method | ENUM | `BEAUTY` | `BEAUTY`, `CLIP` |
| min_vertices | INT | 4 | 4.. |
| keep_custom_normals | BOOLEAN | False | |

WELD (`WeldModifier`):

| Prop | Type | Default | Enum / range |
| --- | --- | --- | --- |
| mode | ENUM | `ALL` | `ALL`, `CONNECTED` |
| merge_threshold | FLOAT | 0.001 | |
| loose_edges | BOOLEAN | False | |
| vertex_group / invert_vertex_group | | `''` / False | |

Base props on every modifier: `name`, `type`, `show_viewport`, `show_render`, `show_in_editmode`, `show_on_cage`, `show_expanded`, `is_active`, `use_pin_to_last`, `use_apply_on_spline`, `persistent_uid`, `execution_time`, `is_override_data`.

Apply headless, both work:

| Way | Result |
| --- | --- |
| `bpy.data.meshes.new_from_object(ob.evaluated_get(depsgraph))` | 320 → 80 polys at ratio 0.25 |
| `with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]): bpy.ops.object.modifier_apply(modifier=name)` | `{'FINISHED'}`, 80 polys |

## Render engines + Workbench enums

| Thing | Value |
| --- | --- |
| `RenderSettings.engine` static `enum_items` | `['BLENDER_EEVEE']` only. Lies: dynamic enum |
| real engines (from bad-assign TypeError) | `BLENDER_EEVEE`, `BLENDER_WORKBENCH`, `CYCLES` |
| `BLENDER_EEVEE_NEXT` | REJECTED. Gone; use `BLENDER_EEVEE` |

`View3DShading` (also `scene.display.shading`, same type):

| Prop | Type | Default | Enum |
| --- | --- | --- | --- |
| light | ENUM | `STUDIO` | `STUDIO`, `MATCAP`, `FLAT` |
| color_type | ENUM | `MATERIAL` | `MATERIAL`, `OBJECT`, `RANDOM`, `VERTEX`, `TEXTURE`, `SINGLE` |
| single_color | FLOAT[3] | (0.8, 0.8, 0.8) | |
| studio_light | ENUM | `DEFAULT` | dynamic; names from `preferences.studio_lights` (`Default`, `basic.sl`, `studio.sl`, `outdoor.sl`, `paint.sl`, `rim.sl`, `*.exr` matcaps …) |
| show_cavity | BOOLEAN | False | |
| cavity_type | ENUM | `SCREEN` | `WORLD`, `SCREEN`, `BOTH` |
| show_shadows | BOOLEAN | False | |
| show_specular_highlight | BOOLEAN | True | |
| background_type | ENUM | `THEME` | `THEME`, `WORLD`, `VIEWPORT` |
| show_xray / show_backface_culling / show_object_outline / use_dof | BOOLEAN | False | |
| type | ENUM | `SOLID` | `WIREFRAME`, `SOLID`, `MATERIAL`, `RENDERED` |
| wireframe_color_type | ENUM | `THEME` | `THEME`, `OBJECT`, `RANDOM` |

`SceneDisplay` props: `light_direction`, `shadow_shift`, `shadow_focus`, `matcap_ssao_distance`, `matcap_ssao_attenuation`, `matcap_ssao_samples`, `render_aa`, `viewport_aa`, `shading`.

## bmesh ops

83 ops: `average_vert_facedata`, `beautify_fill`, `bevel`, `bisect_edges`, `bisect_plane`, `bmesh_to_mesh`, `bridge_loops`, `circularize`, `collapse`, `collapse_uvs`, `connect_vert_pair`, `connect_verts`, `connect_verts_concave`, `connect_verts_nonplanar`, `contextual_create`, `convex_hull`, `create_circle`, `create_cone`, `create_cube`, `create_grid`, `create_icosphere`, `create_monkey`, `create_uvsphere`, `create_vert`, `delete`, `dissolve_degenerate`, `dissolve_edges`, `dissolve_faces`, `dissolve_limit`, `dissolve_verts`, `duplicate`, `edgeloop_fill`, `edgenet_fill`, `edgenet_prepare`, `extrude_discrete_faces`, `extrude_edge_only`, `extrude_face_region`, `extrude_vert_indiv`, `face_attribute_fill`, `find_doubles`, `flatten`, `flip_quad_tessellation`, `grid_fill`, `holes_fill`, `inset_individual`, `inset_region`, `join_triangles`, `mesh_to_bmesh`, `mirror`, `object_load_bmesh`, `offset_edgeloops`, `planar_faces`, `pointmerge`, `pointmerge_facedata`, `poke`, `recalc_face_normals`, `region_extend`, `remove_doubles`, `reverse_colors`, `reverse_faces`, `reverse_uvs`, `rotate`, `rotate_colors`, `rotate_edges`, `rotate_uvs`, `scale`, `smooth_laplacian_vert`, `smooth_vert`, `solidify`, `space_edge_loops_evenly`, `spin`, `split`, `split_edges`, `subdivide_edgering`, `subdivide_edges`, `symmetrize`, `transform`, `translate`, `triangle_fill`, `triangulate`, `unsubdivide`, `weld_verts`, `wireframe`.

Docstrings hold only the signature:

| Op | Signature | Returns |
| --- | --- | --- |
| holes_fill | `(bm, edges=[], sides=0)` | `faces` |
| triangulate | `(bm, faces=[], quad_method='BEAUTY', ngon_method='BEAUTY')` | `edges`, `faces`, `face_map`, `face_map_double` |
| create_icosphere | `(bm, subdivisions=0, radius=0.0, matrix=Matrix(), calc_uvs=False)` | `verts` |
| delete | `(bm, geom=[], context='VERTS')` | nothing |
| remove_doubles | `(bm, verts=[], use_connected=False, dist=0.0)` | nothing |
| dissolve_limit | `(bm, angle_limit=0.0, use_dissolve_boundaries=False, verts=[], edges=[], delimit={})` | `region` |

Enum values (from bad-value errors):

| Arg | Values |
| --- | --- |
| delete.context | `VERTS`, `EDGES`, `FACES_ONLY`, `EDGES_FACES`, `FACES`, `FACES_KEEP_BOUNDARY`, `TAGGED_ONLY` |
| triangulate.quad_method | `BEAUTY`, `FIXED`, `ALTERNATE`, `SHORT_EDGE`, `LONG_EDGE` |
| triangulate.ngon_method | `BEAUTY`, `EAR_CLIP` |
| dissolve_limit.delimit | `NORMAL`, `MATERIAL`, `SEAM`, `SHARP`, `UV` |

Trap: bmesh triangulate names differ from the TRIANGULATE modifier (`ALTERNATE` vs `FIXED_ALTERNATE`, `SHORT_EDGE` vs `SHORTEST_DIAGONAL`, `EAR_CLIP` vs `CLIP`). Default differs too: bmesh `BEAUTY`, modifier `SHORTEST_DIAGONAL`.

## Attributes round trip

Attribute `data_type`: `FLOAT`, `INT`, `BOOLEAN`, `FLOAT_VECTOR`, `FLOAT_COLOR`, `QUATERNION`, `FLOAT4X4`, `STRING`, `INT8`, `INT16_2D`, `INT32_2D`, `FLOAT2`, `FLOAT4`, `BYTE_COLOR`. Domain: `POINT`, `EDGE`, `FACE`, `CORNER`, `CURVE`, `INSTANCE`, `LAYER`.

bmesh layer kinds: faces `bool color float float_color float_vector int string`; loops same + `uv`; verts same + `deform shape skin`.

| Step | Result |
| --- | --- |
| `mesh.attributes.new("part", "INT", "FACE")` + `foreach_set("value", …)` | ok |
| `bm.from_mesh(me)`; `bm.faces.layers.int.get("part")` | **found**, values intact |
| `bmesh.ops.triangulate` | child tris copy the parent face value |
| `bm.to_mesh(me)` | `part` still `INT` / `FACE`, values intact |
| second `from_mesh` | still found |
| `bm.faces.layers.int.new(name)` → to_mesh | mesh attr `INT` / `FACE` |
| `bm.loops.layers.float_color.new(name)` → to_mesh | `FLOAT_COLOR` / `CORNER`, in `color_attributes` |
| `bm.loops.layers.color.new(name)` → to_mesh | `BYTE_COLOR` / `CORNER`, in `color_attributes` |
| `material_index` | no attr until some face uses a non-zero index |
| `create_cube` default | no UV layer (`calc_uvs=False`) |
| `mesh.vertex_colors` | still exists (legacy) |

Internal attrs seen: `position`, `.edge_verts`, `.corner_vert`, `.corner_edge`.

## Normals / shading

| Check | Result |
| --- | --- |
| `mesh.use_auto_smooth` | **gone** |
| `mesh.auto_smooth_angle` | **gone** |
| `mesh.calc_normals` / `calc_normals_split` / `free_normals_split` | **gone** |
| `mesh.normals_domain` | exists, read-only result: `POINT`, `FACE`, `CORNER` |
| `mesh.corner_normals` / `polygon_normals` / `vertex_normals` / `has_custom_normals` | exist |
| `mesh.shade_flat()` | exists. Writes `sharp_face` (BOOLEAN FACE) → domain `FACE` |
| `mesh.shade_smooth()` | exists. Drops `sharp_face` → domain `POINT` |
| `mesh.set_sharp_from_angle(angle=rad)` | exists. Writes `sharp_edge` → domain `CORNER` |
| `polygon.use_smooth = False` | still works, writes `sharp_face`, domain `FACE` |
| `polygon.use_smooth = True` on all | domain `POINT`, but `sharp_face` attr stays |
| `bpy.ops.object.shade_flat` | `keep_sharp_edges=True` |
| `bpy.ops.object.shade_smooth` | `keep_sharp_edges=True` |
| `bpy.ops.object.shade_smooth_by_angle` | `angle=0.5236`, `keep_sharp_edges=True` |
| `bpy.ops.object.shade_auto_smooth` | `use_auto_smooth=True`, `angle=0.5236`; adds `NODES` modifier `Smooth by Angle`; runs headless under `temp_override` |

Flat shading for a bake: `me.shade_flat()`. No op, no context needed.

## Images / numpy

| Check | Result |
| --- | --- |
| numpy | 2.3.4 bundled |
| `image.pixels.foreach_get(np.float32 buf)` headless | works |
| `foreach_set` + `image.update()` round trip | works (0.5 reads back 0.50196, 8-bit store) |
| `image.save()` PNG via `filepath_raw` + `file_format` | works |
| `Image.file_format` | `AVIF`, `JPEG`, `OPEN_EXR`, `PNG`, `WEBP`, `BMP`, `CINEON`, `DPX`, `IRIS`, `JPEG2000`, `HDR`, `TARGA`, `TARGA_RAW`, `TIFF`, `OPEN_EXR_MULTILAYER`, `FFMPEG` |

## Add-on paths

| Thing | Value |
| --- | --- |
| enabled at factory-startup | `bl_pkg`, `cycles`, `io_anim_bvh`, `io_curve_svg`, `io_mesh_uv_layout`, `io_scene_fbx`, `io_scene_gltf2`, `pose_library` |
| `addon_utils.paths()` | `…/Blender.app/Contents/Resources/5.2/scripts/addons_core`, `~/Library/Application Support/Blender/5.2/scripts/addons` |
| io_scene_gltf2 | `…/Blender.app/Contents/Resources/5.2/scripts/addons_core/io_scene_gltf2/__init__.py` |
| io_scene_gltf2 bl_info | name `glTF 2.0 format`, version `(5, 2, 41)`, blender `(5, 2, 0)` |
| Draco lib | `io_scene_gltf2/libbf_intern_draco_bridge.dylib` |
| Meshopt lib | `io_scene_gltf2/libbf_intern_meshopt_bridge.dylib` |
| `bpy.utils.script_paths()` | `…/Resources/5.2/scripts`, `~/Library/Application Support/Blender/5.2/scripts` |
| extension repos | `blender_org`, `user_default`, `system` (all on) |

## mathutils.bvhtree

Verified on build 5.2.2, 2026-10-19 (docstrings + a one-triangle hit test); not part of the dump.

| Call | Signature | Returns |
| --- | --- | --- |
| `BVHTree.FromPolygons` | `(vertices, polygons, *, all_triangles=False, epsilon=0.0)` classmethod | tree |
| `BVHTree.ray_cast` | `(origin, direction, distance=sys.float_info.max, /)` | `(location, normal, index, distance)`; all `None` on a miss |

## How to re-run this dump

Headless only. Never through blender-mcp. Every run goes through the process-group watchdog of `SKILL.md` §Blender 5.2 LTS (exit 124 = it fired; no Blender left running). Writes `probe.glb` + `probe.png` into `APIDUMP_OUT`, keep that a scratch dir.

```zsh
BLENDER="${BLENDER:?set BLENDER to the Blender binary}"
D=<scratch dir holding dump.py>
APIDUMP_OUT=$D perl -e '$SIG{ALRM}=sub{$SIG{TERM}="IGNORE"; kill "TERM",-$$; exit 124}; setpgrp(0,0); alarm 120; exit(system(@ARGV)>>8)' "$BLENDER" --background --factory-startup --python-exit-code 1 --python $D/dump.py > $D/dump.log 2>&1; echo "exit $?"
```

`dump.py`:

```python
import sys
import os
import bpy
import bmesh
import addon_utils

OUT = os.environ.get("APIDUMP_OUT", os.path.dirname(os.path.abspath(__file__)))


def emit(*a):
    print(*a, flush=True)


def head(t):
    emit("")
    emit("=== " + t + " ===")


def first_line(s):
    return (s or "").strip().split("\n")[0][:160]


def prop_default(p):
    t = p.type
    if t == "ENUM":
        return sorted(p.default_flag) if p.is_enum_flag else p.default
    if t in ("BOOLEAN", "INT", "FLOAT"):
        n = getattr(p, "array_length", 0)
        return tuple(p.default_array) if n else p.default
    if t == "STRING":
        return repr(p.default)
    if t in ("POINTER", "COLLECTION"):
        return p.fixed_type.identifier if p.fixed_type else ""
    return ""


def dump_props(rna, skip=()):
    for p in rna.properties:
        if p.identifier == "rna_type" or p.identifier in skip:
            continue
        line = "PROP | %s | %s | %s" % (p.identifier, p.type, prop_default(p))
        if p.type == "ENUM":
            items = [i.identifier for i in p.enum_items]
            line += " | enum=" + (",".join(items) if items else "<dynamic>")
        if p.type in ("INT", "FLOAT"):
            line += " | range=%s..%s" % (p.hard_min, p.hard_max)
        line += " | " + first_line(p.description)[:110]
        emit(line)


def enum_ids(struct, name):
    return [i.identifier for i in struct.bl_rna.properties[name].enum_items]


head("BUILD")
emit("version_string", bpy.app.version_string)
emit("version", bpy.app.version)
emit("version_file", bpy.app.version_file)
emit("version_cycle", bpy.app.version_cycle)
emit("build_date", bpy.app.build_date.decode())
emit("build_time", bpy.app.build_time.decode())
emit("build_hash", bpy.app.build_hash.decode())
emit("build_branch", bpy.app.build_branch.decode())
emit("build_commit_date", bpy.app.build_commit_date.decode())
emit("build_platform", bpy.app.build_platform.decode())
emit("binary_path", bpy.app.binary_path)
emit("python", sys.version.replace("\n", " "))
emit("background", bpy.app.background)

head("GLTF EXPORT PROPS")
dump_props(bpy.ops.export_scene.gltf.get_rna_type())

head("GLTF IMPORT PROPS")
dump_props(bpy.ops.import_scene.gltf.get_rna_type())

head("LEGACY 4.x NAMES CHECK (export)")
exp_ids = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
for n in [
    "export_selected", "use_selection", "use_visible", "use_renderable", "use_active_collection",
    "use_active_scene", "export_apply", "export_yup", "export_normals", "export_tangents",
    "export_texcoords", "export_colors", "export_vertex_color", "export_all_vertex_colors",
    "export_active_vertex_color_when_no_material", "export_attributes", "export_materials",
    "export_image_format", "export_jpeg_quality", "export_image_quality", "export_texture_dir",
    "export_keep_originals", "export_draco_mesh_compression_enable", "export_extras",
    "export_cameras", "export_lights", "export_import_convert_lighting_mode", "export_skins",
    "export_morph", "export_animations", "export_animation_mode", "export_force_sampling",
    "export_shared_accessors", "export_gpu_instances", "export_hierarchy_flatten_objs",
    "export_hierarchy_full_collections", "export_try_sparse_sk", "export_unused_images",
    "export_vertex_color_name", "export_loglevel", "export_original_specular", "export_gn_mesh",
    "export_frame_range", "export_current_frame", "export_def_bones", "export_leaf_bone",
    "export_optimize_animation_size", "export_reset_pose_bones", "export_nla_strips",
    "export_merge_animation", "export_pointer_animation", "export_texture_transform",
    "export_extra_animations", "export_materials_variants", "export_use_gltfpack",
    "export_format", "filepath", "check_existing", "will_save_settings", "use_mesh_edges",
    "use_mesh_vertices", "export_rest_position_armature", "export_sampling_interpolation_fallback",
]:
    emit("HAS" if n in exp_ids else "MISSING", n)

head("MODIFIER TYPES")
mod_types = enum_ids(bpy.types.Modifier, "type")
emit("count", len(mod_types))
emit(",".join(mod_types))

head("MODIFIER PROPS")
me = bpy.data.meshes.new("probe")
bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new("probe", me)
bpy.context.scene.collection.objects.link(ob)
base = {p.identifier for p in bpy.types.Modifier.bl_rna.properties}
emit("BASE_MODIFIER_PROPS", ",".join(sorted(base)))
for t in ["DECIMATE", "REMESH", "TRIANGULATE", "WELD", "SMOOTH_BY_ANGLE"]:
    if t not in mod_types:
        emit("MODTYPE", t, "NOT A MODIFIER TYPE")
        continue
    m = ob.modifiers.new(t.lower(), t)
    emit("MODTYPE", t, "class", type(m).__name__)
    dump_props(m.bl_rna, skip=base)
    ob.modifiers.remove(m)

head("MODIFIER APPLY HEADLESS")
v0 = len(ob.data.polygons)
m = ob.modifiers.new("dec", "DECIMATE")
m.ratio = 0.25
dg = bpy.context.evaluated_depsgraph_get()
ev = ob.evaluated_get(dg)
nm = bpy.data.meshes.new_from_object(ev)
emit("new_from_object polys", v0, "->", len(nm.polygons))
try:
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
        r = bpy.ops.object.modifier_apply(modifier="dec")
    emit("modifier_apply temp_override", r, "polys now", len(ob.data.polygons))
except Exception as e:
    emit("modifier_apply temp_override FAIL", repr(e)[:200])

head("RENDER ENGINES")
emit("static enum_items", enum_ids(bpy.types.RenderSettings, "engine"))
emit("current", bpy.context.scene.render.engine)
try:
    bpy.context.scene.render.engine = "__BAD__"
except TypeError as e:
    emit("assign error", str(e)[:400])
for eng in ["BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH", "CYCLES"]:
    try:
        bpy.context.scene.render.engine = eng
        emit("engine ok", eng, "->", bpy.context.scene.render.engine)
    except TypeError as e:
        emit("engine REJECT", eng, str(e)[:120])

head("WORKBENCH VIEW3DSHADING")
for n in ["light", "color_type", "single_color", "studio_light", "show_cavity", "cavity_type",
          "show_shadows", "show_specular_highlight", "background_type", "use_dof", "show_xray",
          "show_backface_culling", "show_object_outline", "type", "wireframe_color_type"]:
    if n in bpy.types.View3DShading.bl_rna.properties:
        p = bpy.types.View3DShading.bl_rna.properties[n]
        extra = ",".join(i.identifier for i in p.enum_items) if p.type == "ENUM" else ""
        emit("SHADING", n, p.type, prop_default(p), extra)
    else:
        emit("SHADING MISSING", n)
emit("scene.display.shading is", type(bpy.context.scene.display.shading).__name__)
emit("SceneDisplay props", ",".join(p.identifier for p in bpy.types.SceneDisplay.bl_rna.properties))
emit("workbench studio lights", [s.name for s in bpy.context.preferences.studio_lights][:40])

head("BMESH OPS")
names = [n for n in dir(bmesh.ops) if not n.startswith("_")]
emit("count", len(names))
emit(",".join(names))
for n in ["holes_fill", "triangulate", "create_icosphere", "delete", "remove_doubles", "dissolve_limit"]:
    f = getattr(bmesh.ops, n, None)
    if f is None:
        emit("OP MISSING", n)
        continue
    emit("OP", n, "|", " ".join(x.strip() for x in (f.__doc__ or "").strip().split("\n")))
eb = bmesh.new()
bmesh.ops.create_cube(eb, size=1.0)
for label, call in [
    ("delete.context", lambda: bmesh.ops.delete(eb, geom=[], context="__BAD__")),
    ("triangulate.quad_method", lambda: bmesh.ops.triangulate(eb, faces=[], quad_method="__BAD__")),
    ("triangulate.ngon_method", lambda: bmesh.ops.triangulate(eb, faces=[], ngon_method="__BAD__")),
    ("dissolve_limit.delimit", lambda: bmesh.ops.dissolve_limit(eb, edges=[], verts=[], delimit={"__BAD__"})),
]:
    try:
        call()
        emit("ENUM", label, "accepted bad value")
    except Exception as e:
        emit("ENUM", label, str(e)[:300])
eb.free()

head("ATTRIBUTES ROUND TRIP")
am = bpy.data.meshes.new("attr")
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bm.to_mesh(am)
bm.free()
emit("attr types", enum_ids(bpy.types.Attribute, "data_type"))
emit("attr domains", enum_ids(bpy.types.Attribute, "domain"))
a = am.attributes.new("part", "INT", "FACE")
a.data.foreach_set("value", [i * 10 for i in range(len(am.polygons))])
bm = bmesh.new()
bm.from_mesh(am)
emit("bm.faces.layers kinds", [k for k in dir(bm.faces.layers) if not k.startswith("_")])
emit("bm.loops.layers kinds", [k for k in dir(bm.loops.layers) if not k.startswith("_")])
emit("bm.verts.layers kinds", [k for k in dir(bm.verts.layers) if not k.startswith("_")])
lay = bm.faces.layers.int.get("part")
emit("from_mesh sees INT FACE 'part'", lay is not None)
if lay is not None:
    emit("values", [f[lay] for f in bm.faces])
    for f in bm.faces:
        f[lay] = f[lay] + 1
bmesh.ops.triangulate(bm, faces=bm.faces[:])
if lay is not None:
    emit("after triangulate values", [f[lay] for f in bm.faces])
bm.to_mesh(am)
bm.free()
b = am.attributes.get("part")
emit("to_mesh keeps 'part'", b is not None, b.data_type if b else None, b.domain if b else None)
if b:
    vals = [0] * len(am.polygons)
    b.data.foreach_get("value", vals)
    emit("mesh values", vals)
bm = bmesh.new()
bm.from_mesh(am)
lay2 = bm.faces.layers.int.get("part")
emit("second from_mesh sees it", lay2 is not None)
nl = bm.faces.layers.int.new("made_in_bm")
for i, f in enumerate(bm.faces):
    f[nl] = i
cl = bm.loops.layers.float_color.new("col_fc")
bl = bm.loops.layers.color.new("col_byte")
bm.to_mesh(am)
bm.free()
for n in ["made_in_bm", "col_fc", "col_byte", "sharp_face", "material_index", ".select_poly", "UVMap"]:
    x = am.attributes.get(n)
    emit("mesh attr", n, (x.data_type, x.domain) if x else None)
emit("all attrs", [(x.name, x.data_type, x.domain) for x in am.attributes])
emit("color_attributes", [(x.name, x.data_type, x.domain) for x in am.color_attributes])
emit("has vertex_colors", hasattr(am, "vertex_colors"))
emit("uv_layers", [u.name for u in am.uv_layers])

head("NORMALS / SHADING")
emit("mesh.use_auto_smooth exists", hasattr(am, "use_auto_smooth"))
emit("mesh.auto_smooth_angle exists", hasattr(am, "auto_smooth_angle"))
emit("mesh.normals_domain exists", hasattr(am, "normals_domain"))
if hasattr(am, "normals_domain"):
    emit("normals_domain value", am.normals_domain)
    emit("normals_domain enum", enum_ids(bpy.types.Mesh, "normals_domain"))
emit("mesh.calc_normals exists", hasattr(am, "calc_normals"))
emit("mesh.calc_normals_split exists", hasattr(am, "calc_normals_split"))
emit("mesh.free_normals_split exists", hasattr(am, "free_normals_split"))
emit("mesh.has_custom_normals exists", hasattr(am, "has_custom_normals"))
emit("mesh.corner_normals exists", hasattr(am, "corner_normals"))
emit("mesh.polygon_normals exists", hasattr(am, "polygon_normals"))
emit("mesh.vertex_normals exists", hasattr(am, "vertex_normals"))
emit("mesh.shade_flat exists", hasattr(am, "shade_flat"))
emit("mesh.shade_smooth exists", hasattr(am, "shade_smooth"))
emit("mesh.set_sharp_from_angle exists", hasattr(am, "set_sharp_from_angle"))
emit("polygon.use_smooth exists", "use_smooth" in bpy.types.MeshPolygon.bl_rna.properties)
for p in am.polygons:
    p.use_smooth = True
emit("after use_smooth=True sharp_face", am.attributes.get("sharp_face") is not None, am.normals_domain if hasattr(am, "normals_domain") else "")
for p in am.polygons:
    p.use_smooth = False
emit("after use_smooth=False sharp_face", am.attributes.get("sharp_face") is not None, am.normals_domain if hasattr(am, "normals_domain") else "")
if hasattr(am, "shade_smooth"):
    am.shade_smooth()
    emit("after mesh.shade_smooth() sharp_face", am.attributes.get("sharp_face") is not None, am.normals_domain)
if hasattr(am, "shade_flat"):
    am.shade_flat()
    emit("after mesh.shade_flat() sharp_face", am.attributes.get("sharp_face") is not None, am.normals_domain)
if hasattr(am, "set_sharp_from_angle"):
    am.shade_smooth()
    am.set_sharp_from_angle(angle=0.5236)
    emit("after set_sharp_from_angle(30deg) sharp_edge", am.attributes.get("sharp_edge") is not None, am.normals_domain)
for opn in ["shade_flat", "shade_smooth", "shade_auto_smooth", "shade_smooth_by_angle"]:
    op = getattr(bpy.ops.object, opn)
    try:
        rna = op.get_rna_type()
        emit("OP object." + opn, [(p.identifier, p.type, prop_default(p)) for p in rna.properties if p.identifier != "rna_type"])
    except Exception as e:
        emit("OP object." + opn, "MISSING", repr(e)[:100])
so = bpy.data.objects.new("sm", am)
bpy.context.scene.collection.objects.link(so)
try:
    with bpy.context.temp_override(object=so, active_object=so, selected_objects=[so], selected_editable_objects=[so]):
        r = bpy.ops.object.shade_auto_smooth()
    emit("shade_auto_smooth result", r, "mods", [(m.name, m.type, m.node_group.name if m.type == "NODES" and m.node_group else "") for m in so.modifiers])
except Exception as e:
    emit("shade_auto_smooth FAIL", repr(e)[:200])

head("IMAGES / NUMPY")
import numpy as np
emit("numpy", np.__version__)
img = bpy.data.images.new("probe", 4, 4, alpha=True)
buf = np.empty(4 * 4 * 4, dtype=np.float32)
try:
    img.pixels.foreach_get(buf)
    emit("pixels.foreach_get ok", buf.shape, float(buf[3]))
    buf[:] = 0.5
    img.pixels.foreach_set(buf)
    img.update()
    chk = np.empty_like(buf)
    img.pixels.foreach_get(chk)
    emit("foreach_set roundtrip", float(chk[0]))
except Exception as e:
    emit("pixels FAIL", repr(e)[:200])
img.filepath_raw = os.path.join(OUT, "probe.png")
img.file_format = "PNG"
try:
    img.save()
    emit("image.save png ok", os.path.getsize(img.filepath_raw))
except Exception as e:
    emit("image.save FAIL", repr(e)[:200])
emit("image file_format enum", enum_ids(bpy.types.Image, "file_format"))

head("ADDONS")
enabled = {m for m in bpy.context.preferences.addons.keys()}
emit("enabled addons", sorted(enabled))
emit("addon_utils.paths", addon_utils.paths())
for mod in addon_utils.modules():
    if "gltf" in mod.__name__:
        bi = getattr(mod, "bl_info", {})
        emit("module", mod.__name__, mod.__file__, "bl_info.version", bi.get("version"), "blender", bi.get("blender"))
try:
    import io_scene_gltf2
    emit("io_scene_gltf2 file", io_scene_gltf2.__file__)
    emit("io_scene_gltf2 bl_info", {k: io_scene_gltf2.bl_info.get(k) for k in ("name", "version", "blender", "category")})
except Exception as e:
    emit("io_scene_gltf2 import FAIL", repr(e)[:200])
emit("script_paths", bpy.utils.script_paths())
emit("extension repos", [(r.module, r.enabled) for r in bpy.context.preferences.extensions.repos])

head("GLTF HEADLESS EXPORT/IMPORT SMOKE")
for o in list(bpy.context.scene.objects):
    o.select_set(o.name == "probe")
glb = os.path.join(OUT, "probe.glb")
try:
    r = bpy.ops.export_scene.gltf(
        filepath=glb, export_format="GLB", use_selection=True, export_apply=True,
        export_yup=True, export_normals=True, export_texcoords=True, export_materials="EXPORT",
        export_animations=False, export_cameras=False, export_lights=False,
    )
    emit("export", r, os.path.getsize(glb))
except Exception as e:
    emit("export FAIL", repr(e)[:300])
try:
    before = set(bpy.data.objects.keys())
    r = bpy.ops.import_scene.gltf(filepath=glb)
    new = [n for n in bpy.data.objects.keys() if n not in before]
    emit("import", r, new, [len(bpy.data.objects[n].data.polygons) for n in new if bpy.data.objects[n].type == "MESH"])
except Exception as e:
    emit("import FAIL", repr(e)[:300])

head("DONE")
```
