# export_fbx_static.py
# What it does: makes image paths relative, saves the .blend, and exports a static FBX next to it
#               with the Unity static preset.
# Inputs:  the open .blend (run headless:  blender -b X.blend --factory-startup --python export_fbx_static.py)
# Outputs: X.fbx next to X.blend; prints "FBX <path>".
# Tool:    Blender 5.2 LTS headless; target Unity 6000.x.
# Origin:  an artist-built tool, redacted; comments translated to English.
# Note:    use_tspace needs triangles or quads; triangulate n-gons first or tangents break silently.
import bpy, os

bpy.ops.file.make_paths_relative(); bpy.ops.wm.save_mainfile()
out = bpy.path.abspath("//" + os.path.splitext(bpy.path.basename(bpy.data.filepath))[0] + ".fbx")
bpy.ops.export_scene.fbx(filepath=out, object_types={"MESH"}, apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True,
    axis_forward="-Z", axis_up="Y", use_triangles=True, use_tspace=True, add_leaf_bones=False, path_mode="RELATIVE")
print("FBX", out)
